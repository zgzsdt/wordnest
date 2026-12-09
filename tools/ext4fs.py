# -*- coding: utf-8 -*-
"""极简 ext4 只读解析器：基于 VHDReader 的虚拟磁盘访问。
支持 superblock / GDT(64bit) / inode / extent tree / 目录遍历 / 文件导出。
"""
import struct
from vhd_read import VHDReader

EXT4_MAGIC = 0xEF53
FMT_DIR = 0x4000
FMT_FILE = 0x8000


class Ext4FS:
    def __init__(self, reader, fs_offset=512):
        self.r = reader
        self.base = fs_offset
        sb = self._read_raw(fs_offset + 1024, 1024)
        assert struct.unpack("<H", sb[0x38:0x3A])[0] == EXT4_MAGIC, "不是 ext4"
        self.block_size = 1024 << struct.unpack("<I", sb[0x18:0x1C])[0]
        self.blocks_per_group = struct.unpack("<I", sb[0x20:0x24])[0]
        self.inodes_per_group = struct.unpack("<I", sb[0x28:0x2C])[0]
        self.inode_size = struct.unpack("<H", sb[0x58:0x5A])[0]
        self.first_data_block = struct.unpack("<I", sb[0x14:0x18])[0]
        incompat = struct.unpack("<I", sb[0x60:0x64])[0]
        self.has_extents = bool(incompat & 0x40)
        self.is_64bit = bool(incompat & 0x80)
        self.desc_size = struct.unpack("<H", sb[0xFE:0x100])[0] if self.is_64bit else 32
        blocks_count = struct.unpack("<I", sb[0x04:0x08])[0]
        if self.is_64bit:
            blocks_count += struct.unpack("<I", sb[0x150:0x154])[0] << 32
        self.blocks_count = blocks_count
        self.group_count = (blocks_count + self.blocks_per_group - 1) // self.blocks_per_group
        print("ext4: block=%d inode_size=%d groups=%d extents=%s 64bit=%s" % (
            self.block_size, self.inode_size, self.group_count,
            self.has_extents, self.is_64bit), flush=True)

    def _read_raw(self, off, length):
        out = bytearray()
        while len(out) < length:
            lba = off // 512
            inner = off % 512
            chunk = self.r.read_lba(lba)
            take = min(512 - inner, length - len(out))
            out += chunk[inner:inner + take]
            off += take
        return bytes(out)

    def read_block(self, block_no):
        return self._read_raw(self.base + block_no * self.block_size, self.block_size)

    def gdt_entry(self, group):
        gdt_block = self.first_data_block + 1
        off = self.base + gdt_block * self.block_size + group * self.desc_size
        d = self._read_raw(off, self.desc_size)
        inode_table_lo = struct.unpack("<I", d[0x08:0x0C])[0]
        inode_table_hi = struct.unpack("<I", d[0x28:0x2C])[0] if self.is_64bit else 0
        return (inode_table_hi << 32) | inode_table_lo

    def get_inode(self, ino):
        group = (ino - 1) // self.inodes_per_group
        idx = (ino - 1) % self.inodes_per_group
        table = self.gdt_entry(group)
        off = self.base + table * self.block_size + idx * self.inode_size
        raw = self._read_raw(off, self.inode_size)
        return raw

    def inode_size_field(self, raw):
        lo = struct.unpack("<I", raw[0x04:0x08])[0]
        hi = struct.unpack("<H", raw[0x6C:0x6E])[0] if self.inode_size > 128 else 0
        return (hi << 32) | lo

    def data_blocks(self, raw):
        """返回 [(逻辑块号, 物理块号)]（支持 extent tree；非 extent 只支持 12 直接块）"""
        mode = struct.unpack("<H", raw[0x00:0x02])[0]
        iblock = raw[0x28:0x28 + 60]
        if self.has_extents:
            magic = struct.unpack("<H", iblock[0:2])[0]
            if magic == 0xF30A:
                out = []
                entries = struct.unpack("<H", iblock[2:4])[0]
                depth = struct.unpack("<H", iblock[6:8])[0]
                nodes = [(iblock, depth)]
                while nodes:
                    node, d = nodes.pop()
                    n_entries = struct.unpack("<H", node[2:4])[0]
                    for i in range(n_entries):
                        e = node[12 + i * 12: 12 + i * 12 + 12]
                        if d > 0:
                            child_block = struct.unpack("<I", e[4:8])[0] | (struct.unpack("<H", e[8:10])[0] << 32)
                            child = self.read_block(child_block)
                            nodes.append((child, d - 1))
                        else:
                            lb = struct.unpack("<I", e[0:4])[0]
                            ln = struct.unpack("<H", e[4:6])[0] or 32768
                            phy = struct.unpack("<I", e[8:12])[0] | (struct.unpack("<H", e[6:8])[0] << 32)
                            for k in range(ln):
                                out.append((lb + k, phy + k))
                return out
        # 12 个直接块
        out = []
        for i in range(12):
            b = struct.unpack("<I", iblock[i * 4: i * 4 + 4])[0]
            if b:
                out.append((i, b))
        return out

    def read_file(self, raw, max_size=None):
        size = self.inode_size_field(raw)
        if max_size and size > max_size:
            size = max_size
        out = bytearray()
        blocks = self.data_blocks(raw)
        for lb, phy in blocks:
            if len(out) >= size:
                break
            data = self.read_block(phy)
            out += data
        return bytes(out[:size])

    def walk_dir(self, raw, path, depth=0, maxdepth=5):
        mode = struct.unpack("<H", raw[0:2])[0]
        if (mode & 0xF000) != FMT_DIR:
            return
        data = self.read_file(raw)
        for ino, name, ftype in self._iter_dir(data):
            child = self.get_inode(ino)
            cmode = struct.unpack("<H", child[0:2])[0]
            csize = self.inode_size_field(child)
            full = path + "/" + name
            if (cmode & 0xF000) == FMT_DIR:
                print("D  %-60s (ino %d)" % (full, ino), flush=True)
                if depth < maxdepth:
                    self.walk_dir(child, full, depth + 1, maxdepth)
            else:
                print("F  %-60s %d bytes" % (full, csize), flush=True)

    def _iter_dir(self, data):
        """按 dirent 扫描目录数据；htree index 块自动跳过（容错跳到块边界）"""
        off = 0
        n = len(data)
        while off < n:
            ino = struct.unpack("<I", data[off:off + 4])[0]
            rec_len = struct.unpack("<H", data[off + 4:off + 6])[0]
            name_len = data[off + 6]
            # htree index 块或损坏数据：跳到下一个 4K 块边界
            if rec_len < 8 or rec_len > n - off or name_len > rec_len - 8:
                off = (off // self.block_size + 1) * self.block_size
                if off >= n:
                    break
                continue
            ftype = data[off + 7]
            name = data[off + 8: off + 8 + name_len].decode("utf-8", "ignore")
            if rec_len == 0:
                break
            if ino and name not in (".", ".."):
                yield ino, name, ftype
            off += rec_len

    def find_dir(self, ino, name):
        raw = self.get_inode(ino)
        data = self.read_file(raw)
        for cino, nm, ft in self._iter_dir(data):
            if nm == name and cino:
                return cino
        return None

    def resolve(self, path):
        """按 /data/data/pkg/files/x 解析，返回 inode 号"""
        ino = 2  # 根目录
        for part in [p for p in path.split("/") if p]:
            ino = self.find_dir(ino, part)
            if ino is None:
                return None
        return ino

    def export_file(self, ino, out_path):
        raw = self.get_inode(ino)
        data = self.read_file(raw)
        with open(out_path, "wb") as f:
            f.write(data)
        print("导出完成:", out_path, len(data), "bytes", flush=True)


if __name__ == "__main__":
    r = VHDReader(r"D:\Program Files\Tencent\Androws\Image\data.vhd")
    fs = Ext4FS(r, fs_offset=512)
    PKG = "cn.dictcn.android.digitize.wys_lwddgjyycd_8027"
    for p in ["/data/data/" + PKG, "/data/user/0/" + PKG,
              "/data/media/0/Android/data/" + PKG, "/media/0/Android/data/" + PKG]:
        ino = fs.resolve(p)
        if ino:
            print("== 命中:", p, "ino", ino, flush=True)
            raw = fs.get_inode(ino)
            fs.walk_dir(raw, p, depth=0, maxdepth=4)
            break
    else:
        print("包目录未找到，列出根目录前 30 项", flush=True)
        raw = fs.get_inode(2)
        data = fs.read_file(raw)
        off = 0
        n = 0
        while off < len(data) and n < 30:
            rec_len = struct.unpack("<H", data[off + 4:off + 6])[0]
            name_len = data[off + 6]
            name = data[off + 8: off + 8 + name_len].decode("utf-8", "ignore")
            ino = struct.unpack("<I", data[off:off + 4])[0]
            if rec_len == 0:
                break
            if ino and name not in (".", ".."):
                print("  根目录:", name, flush=True)
                n += 1
            off += rec_len
