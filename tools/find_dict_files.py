# -*- coding: utf-8 -*-
"""在 dictcn 包目录里找词库文件（跳过 cache，找大文件/db/dat/idx）"""
import struct
from vhd_read import VHDReader
from ext4fs import Ext4FS

r = VHDReader(r"D:\Program Files\Tencent\Androws\Image\data.vhd")
fs = Ext4FS(r, fs_offset=512)
PKG = "cn.dictcn.android.digitize.wys_lwddgjyycd_8027"
ino = fs.resolve("/data/" + PKG)

FMT_DIR = 0x4000

def walk(ino, path, depth, hits):
    raw = fs.get_inode(ino)
    data = fs.read_file(raw)
    off = 0
    while off < len(data):
        rec_len = struct.unpack("<H", data[off+4:off+6])[0]
        name_len = data[off+6]
        name = data[off+8:off+8+name_len].decode("utf-8", "ignore")
        cino = struct.unpack("<I", data[off:off+4])[0]
        if rec_len == 0: break
        if cino and name not in (".",".."):
            full = path + "/" + name
            craw = fs.get_inode(cino)
            mode = struct.unpack("<H", craw[0:2])[0]
            if (mode & 0xF000) == FMT_DIR:
                if name in ("cache", "code_cache", "app_webview", "WebView", "Crashpad"):
                    continue
                if depth < 6:
                    walk(cino, full, depth+1, hits)
            else:
                size = fs.inode_size_field(craw)
                low = name.lower()
                interesting = (size > 100*1024 or
                    low.endswith((".db", ".sqlite", ".dat", ".idx", ".dict", ".json", ".txt", ".bin")))
                if interesting:
                    hits.append((full, size))
        off += rec_len

hits = []
walk(ino, "/data/" + PKG, 0, hits)
hits.sort(key=lambda x: -x[1])
print("== 可疑词库文件（按大小排序）==", flush=True)
for p, s in hits[:60]:
    print("%10d  %s" % (s, p), flush=True)
print("共 %d 个" % len(hits), flush=True)
