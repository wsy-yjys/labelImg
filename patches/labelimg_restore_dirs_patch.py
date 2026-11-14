# -*- coding: utf-8 -*-
"""labelImg 1.8.6 启动时自动恢复上次的图片目录/标签目录.

现状:
  - 关闭时 closeEvent 已把 lastOpenDir / savedir 写入 ~/.labelImgSettings.pkl
  - 启动时 savedir 已被恢复 (labelImg.py init 内置);
    但 lastOpenDir 只读进 self.last_open_dir 变量, 从不自动加载图片列表.

修复: __init__ 末尾, 若命令行没有传入路径, 则:
  1. import_dir_images(lastOpenDir)  -> 恢复上次的图片目录
  2. 若保存目录下存在 classes.txt   -> 顺带加载类别列表 (YOLO 工作流)

注意: 命令行显式传参时优先用参数 (与官方行为一致, 不受本补丁影响).
因此桌面快捷方式应清空固定参数, 才能让"自动恢复"接管.

用法:
    python labelimg_restore_dirs_patch.py            # 打补丁 (可重复运行)
    python labelimg_restore_dirs_patch.py --restore  # 还原原始文件
"""
import shutil
import sys
import py_compile
from pathlib import Path


# target file: pass --target <file> to patch a custom install;
# default resolves inside this source tree (repo root = parent of patches/)
import sys as _sys
_ARG_TARGET = (_sys.argv[_sys.argv.index("--target") + 1]
                if "--target" in _sys.argv else None)
_REPO_ROOT = Path(__file__).resolve().parents[1]
TARGET = Path(_ARG_TARGET) if _ARG_TARGET else _REPO_ROOT / "labelImg.py"
BACKUP = TARGET.with_suffix(".py.bak")
MARK = "# <<< restore-last-dirs patch >>>"

A_INIT_TAIL = """\
        # Open Dir if default file
        if self.file_path and os.path.isdir(self.file_path):
            self.open_dir_dialog(dir_path=self.file_path, silent=True)
"""

P_INIT_TAIL = """\
        # <<< restore-last-dirs patch >>> begin
        # No path given on the command line: restore the last opened image
        # dir (recorded by closeEvent) plus classes.txt from the save dir.
        if not self.file_path and self.last_open_dir and os.path.isdir(ustr(self.last_open_dir)):
            self.queue_event(partial(self.import_dir_images, ustr(self.last_open_dir)))
            if self.default_save_dir:
                cls_file = os.path.join(ustr(self.default_save_dir), 'classes.txt')
                if os.path.exists(cls_file):
                    self.load_predefined_classes(cls_file)
        # <<< restore-last-dirs patch >>> end

        # Open Dir if default file
        if self.file_path and os.path.isdir(self.file_path):
            self.open_dir_dialog(dir_path=self.file_path, silent=True)
"""


def restore():
    if BACKUP.exists():
        shutil.copy2(BACKUP, TARGET)
        print("restored from backup: %s" % TARGET)
    else:
        print("no backup found: %s" % BACKUP)
        sys.exit(1)


def patch():
    src = TARGET.read_text(encoding="utf-8")
    if MARK in src:
        print("already patched, nothing to do")
        return

    n = src.count(A_INIT_TAIL)
    if n != 1:
        print("ERROR: anchor matched %d times (expect 1) - version mismatch?" % n)
        sys.exit(2)

    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
        print("backup saved: %s" % BACKUP)

    src = src.replace(A_INIT_TAIL, P_INIT_TAIL)
    TARGET.write_text(src, encoding="utf-8")
    py_compile.compile(str(TARGET), doraise=True)
    print("patched OK: %s" % TARGET)
    print("labelImg will now reopen the last image dir & save dir on startup")


if __name__ == "__main__":
    if "--restore" in sys.argv:
        restore()
    else:
        patch()
