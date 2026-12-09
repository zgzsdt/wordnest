# -*- coding: utf-8 -*-
"""遍历 /app 混淆目录找朗文词典的 base.apk"""
import struct, os, zipfile
from vhd_read import VHDReader
from ext4fs import Ext4FS

r = VHDReader(r"D:\Program Files\Tencent\Androws\Image\data.vhd")
fs = Ext4FS(r, fs_offset=512)
app_ino = fs.resolve("/app")
outdir = r"C:\Users\27916\Desktop\求职\第一个项目——英语单词\_lw_extracted"
os.makedirs(outdir, exist_ok=True)

d = fs.read_file(fs.get_inode(app_ino))
for dno, dname, ft in fs._iter_dir(d):
    sub = fs.read_file(fs.get_inode(dno))
    for fno, fn, ft2 in fs._iter_dir(sub):
        if fn.endswith(".apk"):
            fraw = fs.get_inode(fno)
            sz = fs.inode_size_field(fraw)
            print("发现 APK: /app/%s/%s (%d bytes)" % (dname, fn, sz), flush=True)
            apk = fs.read_file(fraw)
            outp = os.path.join(outdir, "app_" + dname[:12] + ".apk")
            with open(outp, "wb") as f:
                f.write(apk)
            # 判断是否含 dictcn
            hit = b"cn.dictcn" in apk[:6*1024*1024] or b"lwdd" in apk[:6*1024*1024]
            print("   -> %s 含dictcn标志: %s" % (outp, hit), flush=True)
            if hit:
                # 用 zipfile 验证并重命名
                try:
                    z = zipfile.ZipFile(outp)
                    names = z.namelist()
                    print("   APK 内部条目数:", len(names), flush=True)
                    print("   assets 前 20:", [n for n in names if n.startswith("assets/")][:20], flush=True)
                except Exception as e:
                    print("   zip 解析失败:", e, flush=True)
                break
