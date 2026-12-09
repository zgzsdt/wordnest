# -*- coding: utf-8 -*-
"""导出海词朗文词库文件到本地分析目录"""
import struct
from vhd_read import VHDReader
from ext4fs import Ext4FS

r = VHDReader(r"D:\Program Files\Tencent\Androws\Image\data.vhd")
fs = Ext4FS(r, fs_offset=512)
PKG = "cn.dictcn.android.digitize.wys_lwddgjyycd_8027"
BASE = "/data/" + PKG
files_ino = fs.find_dir(fs.resolve(BASE), "files")
data_ino = fs.find_dir(files_ino, "data")
db_ino = fs.find_dir(files_ino, "database")

targets = [
    ("data", "wys_lwddgjyycd_8221.dict"),
    ("data", "wys_lwddgjyycd_8221.index"),
    ("data", "wys_lwddgjyycd_8221.bianxi"),
    ("data", "wys_lwddgjyycd_8221.sugg"),
    ("data", "wys_lwddgjyycd_8221.fulu"),
    ("database", "haidii_hub.db"),
]
outdir = r"C:\Users\27916\Desktop\求职\第一个项目——英语单词\_lw_extracted"
import os
os.makedirs(outdir, exist_ok=True)
for sub, name in targets:
    parent = data_ino if sub == "data" else db_ino
    ino = fs.find_dir(parent, name)
    if not ino:
        print("未找到:", name, flush=True)
        continue
    raw = fs.get_inode(ino)
    data = fs.read_file(raw)
    outp = os.path.join(outdir, name)
    with open(outp, "wb") as f:
        f.write(data)
    print("导出:", name, len(data), "bytes ->", outp, flush=True)
