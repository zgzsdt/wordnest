# -*- coding: utf-8 -*-
"""调试 /data 目录扫描"""
import struct
from vhd_read import VHDReader
from ext4fs import Ext4FS

r = VHDReader(r"D:\Program Files\Tencent\Androws\Image\data.vhd")
fs = Ext4FS(r, fs_offset=512)
dino = fs.find_dir(2, "data")
print("/data ino:", dino, flush=True)
raw = fs.get_inode(dino)
print("目录大小:", fs.inode_size_field(raw), flush=True)
data = fs.read_file(raw)
print("读到数据:", len(data), "bytes", flush=True)
names = []
for cino, name, ft in fs._iter_dir(data):
    names.append(name)
print("扫描到 %d 个条目" % len(names), flush=True)
print("前 30:", names[:30], flush=True)
print("含 app:", [n for n in names if n.startswith("app")], flush=True)
print("含 dictcn:", [n for n in names if "dictcn" in n], flush=True)
