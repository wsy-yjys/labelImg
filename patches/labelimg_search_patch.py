# -*- coding: utf-8 -*-
"""给 labelImg 1.8.6 加「按文件名搜索」功能.

效果:
  - 文件列表 (File List) 面板顶部出现搜索框
  - 输入名称片段实时过滤 (不区分大小写, 子串匹配)
  - 回车: 跳转并加载过滤后可见的第一张图
  - Ctrl+F: 随时聚焦搜索框
  - 清空搜索框恢复全部文件

用法:
    python labelimg_search_patch.py            # 打补丁 (可重复运行, 已打则跳过)
    python labelimg_search_patch.py --restore  # 从 .bak 还原原始文件

仅针对 labelImg 1.8.6 (2021 年后未再发版, 锚点稳定).
首次打补丁自动备份 labelImg.py -> labelImg.py.bak.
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
MARK = "# <<< search patch >>>"

# ---------------------------------------------------------------- anchors
A_UI = """\
        file_list_layout = QVBoxLayout()
        file_list_layout.setContentsMargins(0, 0, 0, 0)
        file_list_layout.addWidget(self.file_list_widget)
"""

A_POPULATE = """\
        for imgPath in self.m_img_list:
            item = QListWidgetItem(imgPath)
            self.file_list_widget.addItem(item)
"""

A_DOUBLE_CLICK = """\
    def file_item_double_clicked(self, item=None):
        self.cur_img_idx = self.m_img_list.index(ustr(item.text()))
        filename = self.m_img_list[self.cur_img_idx]
        if filename:
            self.load_file(filename)
"""

# ---------------------------------------------------------------- patches
P_UI = """\
        file_list_layout = QVBoxLayout()
        file_list_layout.setContentsMargins(0, 0, 0, 0)
        # <<< search patch >>> begin: search box above file list
        self.file_search_edit = QLineEdit()
        self.file_search_edit.setPlaceholderText(u'按文件名搜索 (Ctrl+F, 回车跳转)')
        self.file_search_edit.setClearButtonEnabled(True)
        self.file_search_edit.textChanged.connect(self.apply_file_list_filter)
        self.file_search_edit.returnPressed.connect(self.file_search_jump)
        file_list_layout.addWidget(self.file_search_edit)
        self.file_search_shortcut = QShortcut(QKeySequence("Ctrl+F"), self)
        self.file_search_shortcut.activated.connect(self.focus_file_search)
        # <<< search patch >>> end
        file_list_layout.addWidget(self.file_list_widget)
"""

P_POPULATE = """\
        for imgPath in self.m_img_list:
            item = QListWidgetItem(imgPath)
            self.file_list_widget.addItem(item)
        # <<< search patch >>> re-apply filter after repopulating the list
        self.apply_file_list_filter(self.file_search_edit.text())
"""

P_METHODS = A_DOUBLE_CLICK + """
    # <<< search patch >>> begin
    def apply_file_list_filter(self, text):
        \"\"\"Filter the file list by substring (case-insensitive).\"\"\"
        text = ustr(text).strip().lower()
        for i in range(self.file_list_widget.count()):
            item = self.file_list_widget.item(i)
            item.setHidden(bool(text) and text not in ustr(item.text()).lower())

    def file_search_jump(self):
        \"\"\"Enter: load the first visible file in the filtered list.\"\"\"
        for i in range(self.file_list_widget.count()):
            if not self.file_list_widget.item(i).isHidden():
                self.file_list_widget.setCurrentRow(i)
                self.file_item_double_clicked(self.file_list_widget.item(i))
                return

    def focus_file_search(self):
        \"\"\"Ctrl+F: show the file dock and focus the search box.\"\"\"
        self.file_dock.show()
        self.file_dock.raise_()
        self.file_search_edit.setFocus()
        self.file_search_edit.selectAll()
    # <<< search patch >>> end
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

    for name, anchor in [("A_UI", A_UI), ("A_POPULATE", A_POPULATE),
                         ("A_DOUBLE_CLICK", A_DOUBLE_CLICK)]:
        if src.count(anchor) != 1:
            print("ERROR: anchor %s matched %d times (expect 1) - "
                  "labelImg version mismatch?" % (name, src.count(anchor)))
            sys.exit(2)

    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
        print("backup saved: %s" % BACKUP)

    src = src.replace(A_UI, P_UI)
    src = src.replace(A_POPULATE, P_POPULATE)
    src = src.replace(A_DOUBLE_CLICK, P_METHODS)

    TARGET.write_text(src, encoding="utf-8")
    py_compile.compile(str(TARGET), doraise=True)
    print("patched OK: %s" % TARGET)
    print("restart labelImg to take effect; Ctrl+F to focus the search box")


if __name__ == "__main__":
    if "--restore" in sys.argv:
        restore()
    else:
        patch()
