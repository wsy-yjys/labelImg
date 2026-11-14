# -*- coding: utf-8 -*-
"""labelImg 1.8.6 启动时恢复上次正在查看的那张图像.

问题: restore_dirs 补丁恢复了图片目录/标签目录, 但载入后总是显示目录里
      第一张图. 官方 closeEvent 对目录模式刻意清空 SETTING_FILENAME
      (注释: "If it loads images from dir, don't load it at the beginning"),
      所以"上次看到哪张"从未被记录.

修复:
  1. closeEvent 用新键 'lastOpenFile' 记录当前 file_path (不动官方键).
  2. restore_dirs 补丁的启动块改为调用 restore_last_session():
     先 import_dir_images(上次目录), 再跳到 lastOpenFile 那张
     (按 normpath 精确匹配; 不在列表中则回落到第一张, 不报错).
     cur_img_idx 同步设置, 之后按 D/A 仍从那张图继续前后翻.

注意: lastOpenFile 只在**正常关闭**(点右上角 X / 菜单退出, 走 closeEvent)
      时写入; 任务管理器强杀/taskkill /F 不写. 强杀后下次回落到第一张.

用法:
    python labelimg_restore_last_file_patch.py            # 打补丁 (可重复运行)
    python labelimg_restore_last_file_patch.py --restore  # 还原原始文件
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
MARK = "# <<< restore-last-file patch >>>"

# 前置依赖: restore_dirs 补丁的启动块 (需先打 labelimg_restore_dirs_patch.py)
A_RESTORE_BLOCK = """\
        if not self.file_path and self.last_open_dir and os.path.isdir(ustr(self.last_open_dir)):
            self.queue_event(partial(self.import_dir_images, ustr(self.last_open_dir)))
"""

P_RESTORE_BLOCK = """\
        if not self.file_path and self.last_open_dir and os.path.isdir(ustr(self.last_open_dir)):
            # <<< restore-last-file patch >>> also jump back to the last viewed image
            _last_file = ustr(settings.get('lastOpenFile', '')) or None
            self.queue_event(partial(self.restore_last_session,
                                     ustr(self.last_open_dir), _last_file))
"""

A_CLOSE_EVENT = """\
        if self.last_open_dir and os.path.exists(self.last_open_dir):
            settings[SETTING_LAST_OPEN_DIR] = self.last_open_dir
        else:
            settings[SETTING_LAST_OPEN_DIR] = ''
"""

P_CLOSE_EVENT = """\
        if self.last_open_dir and os.path.exists(self.last_open_dir):
            settings[SETTING_LAST_OPEN_DIR] = self.last_open_dir
        else:
            settings[SETTING_LAST_OPEN_DIR] = ''
        # <<< restore-last-file patch >>> remember the image being viewed
        # (official code wipes SETTING_FILENAME in dir mode on purpose)
        settings['lastOpenFile'] = ustr(self.file_path) if self.file_path else ''
"""

A_METHODS = """\
    def set_dirty(self):
        self.dirty = True
        self.actions.save.setEnabled(True)
"""

P_METHODS = """\
    # <<< restore-last-file patch >>> begin
    def restore_last_session(self, dir_path, file_path=None):
        \"\"\"Reopen the last dir, then jump to the image viewed last time.\"\"\"
        self.import_dir_images(dir_path)
        if not file_path:
            return
        norm = os.path.normpath(ustr(file_path))
        for i, p in enumerate(self.m_img_list):
            if os.path.normpath(ustr(p)) == norm:
                self.cur_img_idx = i
                self.load_file(ustr(p))
                return
    # <<< restore-last-file patch >>> end

    def set_dirty(self):
        self.dirty = True
        self.actions.save.setEnabled(True)
"""

ANCHORS = [
    ("A_RESTORE_BLOCK (requires labelimg_restore_dirs_patch.py applied first)",
     A_RESTORE_BLOCK, P_RESTORE_BLOCK),
    ("A_CLOSE_EVENT", A_CLOSE_EVENT, P_CLOSE_EVENT),
    ("A_METHODS", A_METHODS, P_METHODS),
]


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

    for name, anchor, _ in ANCHORS:
        n = src.count(anchor)
        if n != 1:
            print("ERROR: anchor %s matched %d times (expect 1)" % (name, n))
            sys.exit(2)

    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
        print("backup saved: %s" % BACKUP)

    for name, anchor, patched in ANCHORS:
        src = src.replace(anchor, patched)

    TARGET.write_text(src, encoding="utf-8")
    py_compile.compile(str(TARGET), doraise=True)
    print("patched OK: %s" % TARGET)
    print("close labelImg normally (the X button) once to record the current image")


if __name__ == "__main__":
    if "--restore" in sys.argv:
        restore()
    else:
        patch()
