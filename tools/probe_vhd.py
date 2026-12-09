# -*- coding: utf-8 -*-
"""读 fixed vhd 头部，判断数据区文件系统类型"""
import struct, os

VHD = r"D:\Program Files\Tencent\Androws\Image\data.vhd"
f = open(VHD, "rb", buffering=0)
# footer 在最后 512 字节
f.seek(-512, os.SEEK_END)
foot = f.read(512)
cookie = foot[:8]
data_offset = struct.unpack(">Q", foot[16:24])[0]  # data offset (big endian)
cur_size = struct.unpack(">Q", foot[40:48])[0]
f.close()
print("footer cookie:", cookie, "data_offset:", data_offset, "cur_size:", cur_size)

f = open(VHD, "rb", buffering=0)
off = data_offset
for name, o, magic, ml in [
    ("super@1024", off + 1024, None, None),
]:
    pass
f.seek(off + 1024)
blk = f.read(4096)
print("offset %d 前64字节hex:" % (off + 1024), blk[:64].hex(" "))
# 判型
if blk[56:58] == b"\x53\xef":
    print("== ext4 文件系统 ==")
elif blk[0:4] == b"\x10\x20\xf5\xf2":
    print("== f2fs 文件系统 ==")
elif blk[0:4] == b"\xe2\xe1\xf5\xe0":
    print("== erofs ==")
else:
    print("未知类型，扫描前 8MB 找 superblock magic")
    f.seek(off)
    window = f.read(8 * 1024 * 1024)
    for i in range(0, len(window) - 4, 512):
        m4 = window[i:i+4]
        if m4 == b"\x53\xef" and i >= 1024 + 52 and i <= 1024 + 60:
            print("发现 ext4 magic @", i)
            break
    else:
        idx = window.find(b"\x10\x20\xf5\xf2")
        print("f2fs magic @", idx if idx >= 0 else -1)
        idx2 = window.find(b"\x53\xef")
        print("ef53 @", idx2 if idx2 >= 0 else -1)
f.close()
