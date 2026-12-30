# -*- coding: utf-8 -*-
"""labelImg 1.8.6 修复: 用 Open(单张)/最近文件 打开时, 上次目录记不住.

问题: restore-dirs / restore-last-file 补丁都依赖 closeEvent 写入
      lastOpenDir. 但 self.last_open_dir 只在 Open Dir 路径被赋值
      (open_dir_dialog / import_dir_images). 用 Open 打开单张图、或从
      "最近打开"进入时, 它始终是 None, closeEvent 于是写入 '' --
      下次启动 `if self.last_open_dir and os.path.isdir(...)` 不成立,
      整个恢复块被跳过: 目录、标签目录、上次看到哪张, 一起失效.
      (savedir / lastOpenFile 其实都记住了, 只缺这一项.)

修复: closeEvent 里 last_open_dir 为空时, 用当前正在看的图片所在目录
      兜底. 图片目录与标签目录不同 (YOLO 常见布局) 也不影响, 因为
      savedir 是单独记录的.

用法:
    python labelimg_restore_dir_fallback_patch.py [--target <labelImg.py>]
    python labelimg_restore_dir_fallback_patch.py --restore [--target ...]
"""
import py_compile
import shutil
import sys
from pathlib import Path

_ARG_TARGET = (sys.argv[sys.argv.index("--target") + 1]
               if "--target" in sys.argv else None)
_REPO_ROOT = Path(__file__).resolve().parents[1]
TARGET = Path(_ARG_TARGET) if _ARG_TARGET else _REPO_ROOT / "labelImg.py"
BACKUP = TARGET.with_suffix(".py.bak")
MARK = "# <<< restore-dir-fallback patch >>>"

OLD = """        if self.last_open_dir and os.path.exists(self.last_open_dir):
            settings[SETTING_LAST_OPEN_DIR] = self.last_open_dir
        else:
            settings[SETTING_LAST_OPEN_DIR] = ''
"""
NEW = """        if self.last_open_dir and os.path.exists(self.last_open_dir):
            settings[SETTING_LAST_OPEN_DIR] = self.last_open_dir
        else:
            settings[SETTING_LAST_OPEN_DIR] = ''
        # <<< restore-dir-fallback patch >>> opened via Open / recent file:
        # last_open_dir was never set, so derive it from the image being viewed
        if not settings[SETTING_LAST_OPEN_DIR] and self.file_path:
            _d = os.path.dirname(ustr(self.file_path))
            if os.path.isdir(_d):
                settings[SETTING_LAST_OPEN_DIR] = _d
"""


def patch():
    src = TARGET.read_text(encoding="utf-8")
    if MARK in src:
        print("already patched:", TARGET)
        return
    if OLD not in src:
        sys.exit("ERROR: closeEvent lastOpenDir block not found in %s" % TARGET)
    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
    TARGET.write_text(src.replace(OLD, NEW), encoding="utf-8")
    py_compile.compile(str(TARGET), doraise=True)
    print("patched:", TARGET)


def restore():
    src = TARGET.read_text(encoding="utf-8")
    if MARK not in src:
        print("not patched:", TARGET)
        return
    TARGET.write_text(src.replace(NEW, OLD), encoding="utf-8")
    py_compile.compile(str(TARGET), doraise=True)
    print("restored:", TARGET)


if __name__ == "__main__":
    restore() if "--restore" in sys.argv else patch()
