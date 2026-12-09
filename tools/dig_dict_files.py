# -*- coding: utf-8 -*-
"""深挖 files/no_backup/databases/app_flutter，找词库文件"""
import struct
from vhd_read import VHDReader
from ext4fs import Ext4FS

r = VHDReader(r"D:\Program Files\Tencent\Androws\Image\data.vhd")
fs = Ext4FS(r, fs_offset=512)
PKG = "cn.dictcn.android.digitize.wys_lwddgjyycd_8027"
BASE = "/data/" + PKG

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
            if (mode & 0xF000) == 0x4000:
                if depth < 5:
                    walk(cino, full, depth+1, hits)
            else:
                sz = fs.inode_size_field(craw)
                hits.append((full, sz))
        off += rec_len

for sub in ["files", "no_backup", "databases", "shared_prefs", "app_flutter"]:
    sino = fs.find_dir(fs.resolve(BASE), sub)
    if not sino:
        print("== %s 不存在" % sub, flush=True)
        continue
    print("== %s ==" % sub, flush=True)
    hits = []
    walk(sino, BASE + "/" + sub, 0, hits)
    hits.sort(key=lambda x: -x[1])
    for p, s in hits[:30]:
        print("%12d  %s" % (s, p), flush=True)
    print("   (共 %d 个文件)" % len(hits), flush=True)
