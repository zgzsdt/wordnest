# -*- coding: utf-8 -*-
"""从 vhd 导出朗文词典 App 的 APK，检查 assets 里是否有明文词书数据"""
import struct
from vhd_read import VHDReader
from ext4fs import Ext4FS

r = VHDReader(r"D:\Program Files\Tencent\Androws\Image\data.vhd")
fs = Ext4FS(r, fs_offset=512)

# 多个候选路径：/app（根下）、/data/app
targets = []
for base in ["/app", "/data/app"]:
    app_ino = fs.resolve(base)
    print(base, "ino:", app_ino, flush=True)
    if not app_ino:
        continue
    raw = fs.get_inode(app_ino)
    data = fs.read_file(raw)
    for cino, name, ft in fs._iter_dir(data):
        if "dictcn" in name:
            targets.append((base + "/" + name, cino))
    print("匹配目录:", targets, flush=True)
    if targets:
        break

for name, ino in targets:
    craw = fs.get_inode(ino)
    mode = struct.unpack("<H", craw[0:2])[0]
    if (mode & 0xF000) != 0x4000:
        continue
    # 目录里找 apk
    d = fs.read_file(craw)
    for fno, fn, ft in fs._iter_dir(d):
        if fn.endswith(".apk"):
            fraw = fs.get_inode(fno)
            sz = fs.inode_size_field(fraw)
            print("找到 APK:", fn, sz, "bytes", flush=True)
            apk = fs.read_file(fraw)
            outp = r"C:\Users\27916\Desktop\求职\第一个项目——英语单词\_lw_extracted\app.apk"
            with open(outp, "wb") as f:
                f.write(apk)
            print("已导出:", outp, flush=True)
