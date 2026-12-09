# -*- coding: utf-8 -*-
"""动态 VHD 读取器：解析 BAT 表，把逻辑扇区映射到物理文件偏移（只读）"""
import struct, os

class VHDReader:
    def __init__(self, path):
        self.f = open(path, "rb", buffering=0)
        size = os.path.getsize(path)
        # dynamic header @ 512
        self.f.seek(512)
        dh = self.f.read(1024)
        assert dh[:8] == b"cxsparse", "非动态 VHD"
        self.data_off = struct.unpack(">Q", dh[8:16])[0]
        self.table_off = struct.unpack(">Q", dh[16:24])[0]
        self.max_entries = struct.unpack(">I", dh[28:32])[0]
        self.block_size = struct.unpack(">I", dh[32:36])[0]
        # footer 在最后 512 字节
        self.f.seek(-512, os.SEEK_END)
        foot = self.f.read(512)
        self.virtual_size = struct.unpack(">Q", foot[40:48])[0]
        # 读 BAT
        self.f.seek(self.table_off)
        bat_raw = self.f.read(self.max_entries * 4)
        self.bat = struct.unpack(">%dI" % self.max_entries, bat_raw)
        self.sectors_per_block = self.block_size // 512
        self._cache = {}
        print("dynamic vhd: virtual=%d MB, block=%d KB, entries=%d, data_off=%d" % (
            self.virtual_size // 1048576, self.block_size // 1024,
            self.max_entries, self.data_off), flush=True)

    def _get_block(self, bi):
        """读整个 2MB 分配块并缓存（LRU）"""
        if bi in self._cache:
            return self._cache[bi]
        phys = self.bat[bi]
        if phys == 0xFFFFFFFF:
            return None
        self.f.seek(phys * 512)
        data = self.f.read(self.block_size)
        if len(self._cache) > 64:
            self._cache.pop(next(iter(self._cache)))
        self._cache[bi] = data
        return data

    def read_lba(self, lba, count=1):
        out = bytearray()
        while count > 0:
            bi = lba // self.sectors_per_block
            inner = (lba % self.sectors_per_block) * 512
            blk = self._get_block(bi)
            if blk is None:
                out += b"\x00" * 512
            else:
                out += blk[inner:inner + 512]
            lba += 1
            count -= 1
        return bytes(out)

    def probe(self, offset, length=4096):
        """从虚拟字节偏移 offset 读数据"""
        out = bytearray()
        cur = offset
        while len(out) < length:
            lba = cur // 512
            inner = cur % 512
            chunk = self.read_lba(lba)
            take = min(512 - inner, length - len(out))
            out += chunk[inner:inner+take]
            cur += take
        return bytes(out)

if __name__ == "__main__":
    r = VHDReader(r"D:\Program Files\Tencent\Androws\Image\data.vhd")
    # 找 MBR / GPT / ext4 / f2fs
    for off in [0, 512, 1024, 1048576]:
        b = r.probe(off, 4096)
        tag = ""
        if off == 0 and b[510:512] == b"\x55\xaa":
            tag = "MBR 分区表"
        if b[0:8] == b"EFI PART":
            tag = "GPT 分区表"
        if b[1024+56:1024+58] == b"\x53\xef":
            tag = "ext4 superblock"
        if b[1024:1028] == b"\x10\x20\xf5\xf2":
            tag = "f2fs superblock"
        print("offset=%d %s | 前16字节: %s" % (off, tag, b[:16].hex(" ")), flush=True)
