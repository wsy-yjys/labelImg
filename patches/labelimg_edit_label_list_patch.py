# -*- coding: utf-8 -*-
"""labelImg 1.8.6 右键编辑标签时可从列表点选.

问题: 右键标签 -> "编辑" 弹出的对话框只有一个文本输入框, 只能手打;
      而画新框时的对话框带可选列表. 根因: 启动时 label_dialog 用空的
      label_hist 创建, load_predefined_classes 之后 hist 才有 classes.txt
      内容, 但已创建的对话框不会更新; 只有 new_shape 会重建对话框,
      edit_label 复用旧实例 -> 永远是裸输入框.

修复: edit_label 每次弹窗前重建 LabelDialog, 列表 = label_hist
      (含 classes.txt 全量) + 当前图已用标签, 原标签排最前.
      点击填入、双击直接确定, 仍可手输新标签.

用法:
    python labelimg_edit_label_list_patch.py            # 打补丁 (可重复运行)
    python labelimg_edit_label_list_patch.py --restore  # 还原原始文件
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
MARK = "# <<< label-edit-list patch >>>"

A_EDIT_LABEL = """\
    def edit_label(self):
        if not self.canvas.editing():
            return
        item = self.current_item()
        if not item:
            return
        text = self.label_dialog.pop_up(item.text())
"""

P_EDIT_LABEL = """\
    def edit_label(self):
        if not self.canvas.editing():
            return
        item = self.current_item()
        if not item:
            return
        # <<< label-edit-list patch >>> begin
        # old: self.label_dialog was created at startup with an empty
        # label_hist, so editing showed a bare text input with no pickable
        # list; rebuild it each time from classes.txt/history
        candidates = []
        seen = set()
        for name in list(self.label_hist):
            if name and name not in seen:
                seen.add(name)
                candidates.append(name)
        for shape in self.canvas.shapes:
            name = ustr(shape.label)
            if name and name not in seen:
                seen.add(name)
                candidates.append(name)
        if ustr(item.text()) not in seen:
            candidates.insert(0, ustr(item.text()))
        self.label_dialog = LabelDialog(parent=self, list_item=candidates)
        # <<< label-edit-list patch >>> end
        text = self.label_dialog.pop_up(item.text())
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
    n = src.count(A_EDIT_LABEL)
    if n != 1:
        print("ERROR: anchor matched %d times (expect 1) - version mismatch?" % n)
        sys.exit(2)
    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
        print("backup saved: %s" % BACKUP)
    TARGET.write_text(src.replace(A_EDIT_LABEL, P_EDIT_LABEL), encoding="utf-8")
    py_compile.compile(str(TARGET), doraise=True)
    print("patched OK: %s" % TARGET)
    print("right-click edit now shows a pickable list from classes.txt")


if __name__ == "__main__":
    if "--restore" in sys.argv:
        restore()
    else:
        patch()
