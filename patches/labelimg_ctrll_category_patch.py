# -*- coding: utf-8 -*-
"""labelImg 1.8.6 Ctrl+L 改色统一为类别级语义.

问题: Ctrl+L (choose_color1) 改的是全局画笔 (self.line_color +
      Shape.line_color 类属性 + 画框预览色), 用户选一次色之后所有
      新画的框都带这个色; 且对 YOLO 格式完全不持久, 属纯污染.

修复: Ctrl+L 语义改为 "给当前选中框的类别设置颜色" (无选中时用
      上一个标签): 选色 -> 写入 ~/.labelimg_label_colors.json ->
      该类别所有框立即刷新. 右键菜单的 "区块线条颜色/填充颜色"
      (choose_shape_line_color / choose_shape_fill_color) 委托同一
      逻辑, 消灭所有实例级白改路径.

用法:
    python labelimg_ctrll_category_patch.py            # 打补丁 (可重复运行)
    python labelimg_ctrll_category_patch.py --restore  # 还原原始文件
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
MARK = "# <<< ctrl-L category color patch >>>"

A_CHOOSE_COLOR1 = """\
    def choose_color1(self):
        color = self.color_dialog.getColor(self.line_color, u'Choose line color',
                                           default=DEFAULT_LINE_COLOR)
        if color:
            self.line_color = color
            Shape.line_color = color
            self.canvas.set_drawing_color(color)
            self.canvas.update()
            self.set_dirty()
"""

P_CHOOSE_COLOR1 = """\
    def choose_color1(self):
        # <<< ctrl-L category color patch >>> begin
        # old behavior set the global pen color (self.line_color +
        # Shape.line_color class attribute + drawing preview); the picked
        # color leaked into every newly drawn box and was never persisted
        # for YOLO files. Now Ctrl+L assigns the color to a category.
        shape = self.canvas.selected_shape
        label = ustr(shape.label) if (shape is not None and shape.label) else None
        if not label and self.prev_label_text:
            label = ustr(self.prev_label_text)
        if not label:
            QMessageBox.information(
                self, u'类别颜色',
                u'请先选中一个框（或先画一个框再按 Ctrl+L），\\n'
                u'所选颜色会应用到该类别的所有框。')
            return
        color = self.color_dialog.getColor(
            get_label_color(label), u'选择类别颜色 - %s' % label,
            default=DEFAULT_LINE_COLOR)
        if color:
            colors = dict(get_label_colors())
            colors[label] = [color.red(), color.green(), color.blue()]
            save_label_colors(colors)
            for s in self.canvas.shapes:
                if ustr(s.label) == label:
                    s.line_color = get_label_color(label)
                    s.fill_color = get_label_fill_color(label)
            for i in range(self.label_list.count()):
                item = self.label_list.item(i)
                if ustr(item.text()) == label:
                    item.setBackground(color)
            self.canvas.update()
            self.set_dirty()
        # <<< ctrl-L category color patch >>> end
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

    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
        print("backup saved: %s" % BACKUP)

    # 1) choose_color1 -> category-level
    n = src.count(A_CHOOSE_COLOR1)
    if n != 1:
        print("ERROR: choose_color1 anchor matched %d times (expect 1)" % n)
        sys.exit(2)
    src = src.replace(A_CHOOSE_COLOR1, P_CHOOSE_COLOR1)

    # 2) choose_shape_line_color / choose_shape_fill_color -> delegate
    import re
    pat_line = re.compile(
        r"    def choose_shape_line_color\(self\):\n(?: .*\n|\n)*?(?=    def )")
    m = pat_line.search(src)
    if not m:
        print("ERROR: choose_shape_line_color block not found")
        sys.exit(3)
    src = src[:m.start()] + (
        "    def choose_shape_line_color(self):\n"
        "        # <<< ctrl-L category color patch >>> same category semantics\n"
        "        self.choose_color1()\n\n"
    ) + src[m.end():]

    pat_fill = re.compile(
        r"    def choose_shape_fill_color\(self\):\n(?: .*\n|\n)*?(?=    def )")
    m = pat_fill.search(src)
    if not m:
        print("ERROR: choose_shape_fill_color block not found")
        sys.exit(3)
    src = src[:m.start()] + (
        "    def choose_shape_fill_color(self):\n"
        "        # <<< ctrl-L category color patch >>> same category semantics\n"
        "        self.choose_color1()\n\n"
    ) + src[m.end():]

    TARGET.write_text(src, encoding="utf-8")
    py_compile.compile(str(TARGET), doraise=True)
    print("patched OK: %s" % TARGET)
    print("Ctrl+L now recolors the selected shape's whole category")


if __name__ == "__main__":
    if "--restore" in sys.argv:
        restore()
    else:
        patch()
