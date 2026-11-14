# -*- coding: utf-8 -*-
"""labelImg 1.8.6 文件列表当前图行高亮 + 自动跟随.

问题: 官方在 load_file 里只对当前图的列表项 setSelected(True):
  - 不设 currentRow, 不滚动, 200 张图的列表里当前行往往在视口外;
  - selected 高亮受样式影响不明显, 截图中看不出当前是哪张.

修复 (load_file 的 highlight 段):
  1. 当前行加持久黄色背景 (切换时清掉旧行背景);
  2. setCurrentRow(index);
  3. scrollToItem(PositionAtCenter) -- 切图后列表自动滚动跟随.

覆盖所有切图路径: 双击列表项 / 上一张下一张 / 搜索回车跳转 /
启动恢复上次那张图 (全部最终走 load_file).

用法:
    python labelimg_filelist_hilite_patch.py            # 打补丁 (可重复运行)
    python labelimg_filelist_hilite_patch.py --restore  # 还原原始文件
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
MARK = "# <<< filelist-hilite patch >>>"

A_HIGHLIGHT = """\
        # Tzutalin 20160906 : Add file list and dock to move faster
        # Highlight the file item
        if unicode_file_path and self.file_list_widget.count() > 0:
            if unicode_file_path in self.m_img_list:
                index = self.m_img_list.index(unicode_file_path)
                file_widget_item = self.file_list_widget.item(index)
                file_widget_item.setSelected(True)
            else:
                self.file_list_widget.clear()
                self.m_img_list.clear()
"""

P_HIGHLIGHT = """\
        # Tzutalin 20160906 : Add file list and dock to move faster
        # Highlight the file item
        if unicode_file_path and self.file_list_widget.count() > 0:
            if unicode_file_path in self.m_img_list:
                index = self.m_img_list.index(unicode_file_path)
                file_widget_item = self.file_list_widget.item(index)
                file_widget_item.setSelected(True)
                # <<< filelist-hilite patch >>> begin
                # make the current row stand out and keep it in view:
                # persistent row background + current row + auto scroll
                if getattr(self, '_hilite_file_row', None) != index:
                    old_row = getattr(self, '_hilite_file_row', None)
                    if old_row is not None and old_row < self.file_list_widget.count():
                        old_item = self.file_list_widget.item(old_row)
                        if old_item is not None:
                            old_item.setBackground(QBrush())
                    file_widget_item.setBackground(QColor(255, 235, 59, 180))
                    self._hilite_file_row = index
                self.file_list_widget.setCurrentRow(index)
                self.file_list_widget.scrollToItem(
                    file_widget_item, QAbstractItemView.PositionAtCenter)
                # <<< filelist-hilite patch >>> end
            else:
                self.file_list_widget.clear()
                self.m_img_list.clear()
                self._hilite_file_row = None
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
    n = src.count(A_HIGHLIGHT)
    if n != 1:
        print("ERROR: anchor matched %d times (expect 1) - version mismatch?" % n)
        sys.exit(2)
    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
        print("backup saved: %s" % BACKUP)
    src = src.replace(A_HIGHLIGHT, P_HIGHLIGHT)
    TARGET.write_text(src, encoding="utf-8")
    py_compile.compile(str(TARGET), doraise=True)
    print("patched OK: %s" % TARGET)
    print("the current image's row is now highlighted and auto-scrolled")


if __name__ == "__main__":
    if "--restore" in sys.argv:
        restore()
    else:
        patch()
