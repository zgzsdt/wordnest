# -*- coding: utf-8 -*-
"""遍历 dictcn 包私有目录（根即 /data）"""
from vhd_read import VHDReader
from ext4fs import Ext4FS

r = VHDReader(r"D:\Program Files\Tencent\Androws\Image\data.vhd")
fs = Ext4FS(r, fs_offset=512)
PKG = "cn.dictcn.android.digitize.wys_lwddgjyycd_8027"

ino = fs.resolve("/data/" + PKG)
print("包目录 ino:", ino, flush=True)
if ino:
    raw = fs.get_inode(ino)
    fs.walk_dir(raw, "/data/" + PKG, depth=0, maxdepth=6)
