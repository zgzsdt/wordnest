# -*- coding: utf-8 -*-
"""诊断：遍历 /data 下找到 dictcn 包私有目录"""
from vhd_read import VHDReader
from ext4fs import Ext4FS

r = VHDReader(r"D:\Program Files\Tencent\Androws\Image\data.vhd")
fs = Ext4FS(r, fs_offset=512)

# 根目录下有什么
print("== 根目录 ==", flush=True)
root = fs.get_inode(2)
data = fs.read_file(root)
import struct
off = 0
names = []
while off < len(data):
    rec_len = struct.unpack("<H", data[off+4:off+6])[0]
    name_len = data[off+6]
    name = data[off+8:off+8+name_len].decode("utf-8", "ignore")
    ino = struct.unpack("<I", data[off:off+4])[0]
    if rec_len == 0: break
    if ino and name not in (".",".."): names.append(name)
    off += rec_len
print(" ", names, flush=True)

for p in ["/data", "/data/data", "/data/user", "/data/user/0", "/data/app",
          "/data/local/tmp", "/storage/emulated/0"]:
    ino = fs.resolve(p)
    print(p, "-> ino", ino, flush=True)

# 直接找 dictcn
dino = fs.resolve("/data")
if dino:
    raw = fs.get_inode(dino)
    data = fs.read_file(raw)
    off = 0
    found = []
    while off < len(data):
        rec_len = struct.unpack("<H", data[off+4:off+6])[0]
        name_len = data[off+6]
        name = data[off+8:off+8+name_len].decode("utf-8", "ignore")
        ino = struct.unpack("<I", data[off:off+4])[0]
        if rec_len == 0: break
        if ino and name not in (".",".."): found.append(name)
        off += rec_len
    print("/data 下:", found, flush=True)
    dd = fs.find_dir(dino, "data")
    print("/data/data ino:", dd, flush=True)
    if dd:
        raw = fs.get_inode(dd)
        data = fs.read_file(raw)
        off = 0
        hit = []
        while off < len(data):
            rec_len = struct.unpack("<H", data[off+4:off+6])[0]
            name_len = data[off+6]
            name = data[off+8:off+8+name_len].decode("utf-8", "ignore")
            ino = struct.unpack("<I", data[off:off+4])[0]
            if rec_len == 0: break
            if ino and ("dict" in name or "lwdd" in name): hit.append((name, ino))
            off += rec_len
        print("/data/data 里 dictcn 相关:", hit, flush=True)
