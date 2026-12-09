# -*- coding: utf-8 -*-
"""先看包目录一级结构，再定向深挖"""
import struct
from vhd_read import VHDReader
from ext4fs import Ext4FS

r = VHDReader(r"D:\Program Files\Tencent\Androws\Image\data.vhd")
fs = Ext4FS(r, fs_offset=512)
PKG = "cn.dictcn.android.digitize.wys_lwddgjyycd_8027"
ino = fs.resolve("/data/" + PKG)
print("包目录 ino:", ino, flush=True)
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
        craw = fs.get_inode(cino)
        mode = struct.unpack("<H", craw[0:2])[0]
        sz = fs.inode_size_field(craw)
        kind = "DIR" if (mode & 0xF000) == 0x4000 else "FILE"
        print("%s  %-30s ino=%d size=%d" % (kind, name, cino, sz), flush=True)
    off += rec_len
