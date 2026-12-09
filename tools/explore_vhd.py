# -*- coding: utf-8 -*-
"""只读遍历应用宝模拟器 data.vhd（裸 ext4），找朗文词典 App 数据目录"""
import pytsk3

VHD = r"D:\Program Files\Tencent\Androws\Image\data.vhd"
PKG = "cn.dictcn.android.digitize.wys_lwddgjyycd_8027"

def main():
    img = pytsk3.Img_Info(VHD)
    print("镜像打开成功，大小:", img.get_size(), flush=True)
    fs = None
    off = None
    for off in [0, 512, 4096, 65536, 1048576]:
        try:
            fs = pytsk3.FS_Info(img, offset=off)
            print("offset=%d 识别成功，类型: %s" % (off, fs.info.ftype), flush=True)
            break
        except Exception as e:
            print("offset=%d 失败: %s" % (off, str(e)[:80]), flush=True)
    if fs is None:
        print("未找到可识别文件系统", flush=True)
        return
    # 找 App 数据目录
    for path in ["/data/data/" + PKG, "/data/user/0/" + PKG,
                 "/media/0/Android/data/" + PKG, "/sdcard/Android/data/" + PKG,
                 "/data/media/0/Android/data/" + PKG]:
        try:
            d = fs.open_dir(path)
            print("命中目录:", path, flush=True)
            walk(fs, d, path, 0)
        except Exception:
            pass

def walk(fs, d, path, depth, maxdepth=4):
    try:
        for f in d:
            name = f.info.name.name.decode("utf-8", "ignore")
            if name in (".", ".."):
                continue
            fp = path + "/" + name
            meta = f.info.meta
            if meta and meta.type == pytsk3.TSK_FS_META_TYPE_DIR:
                if depth < maxdepth:
                    walk(fs, f.as_directory(), fp, depth+1)
            else:
                sz = meta.size if meta else 0
                print("    %-70s %d" % (fp[-72:], sz), flush=True)
    except Exception as e:
        print("  遍历异常:", e, flush=True)

if __name__ == "__main__":
    main()
