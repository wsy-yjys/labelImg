# -*- coding: utf-8 -*-
"""labelImg 1.8.6 角点颜色跟随所属框颜色.

问题: 所有 shape 的 4 个顶点(控制点)统一填充类级绿色
      Shape.vertex_fill_color, 多类别框叠在一起时角点无法区分归属.

修复: draw_vertex() 中普通顶点改用本框的边框颜色
      (未选中 -> line_color, 即各 label 各自的颜色;
       选中   -> select_line_color, 与选中态边框一致).
      悬停高亮的顶点保持红色 (h_vertex_fill_color) 不变, 保留操作反馈.

用法:
    python labelimg_vertex_color_patch.py            # 打补丁 (可重复运行)
    python labelimg_vertex_color_patch.py --restore  # 还原原始文件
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
TARGET = Path(_ARG_TARGET) if _ARG_TARGET else _REPO_ROOT / "libs/shape.py"
BACKUP = TARGET.with_suffix(".py.bak")
MARK = "# <<< vertex-color patch >>>"

A_DRAW_VERTEX = """\
        if self._highlight_index is not None:
            self.vertex_fill_color = self.h_vertex_fill_color
        else:
            self.vertex_fill_color = Shape.vertex_fill_color
"""

P_DRAW_VERTEX = """\
        if self._highlight_index is not None:
            self.vertex_fill_color = self.h_vertex_fill_color
        else:
            # <<< vertex-color patch >>> begin
            # follow this shape's border color instead of the global green,
            # so vertices of different labels are distinguishable
            self.vertex_fill_color = (self.select_line_color if self.selected
                                      else self.line_color)
            # <<< vertex-color patch >>> end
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

    n = src.count(A_DRAW_VERTEX)
    if n != 1:
        print("ERROR: anchor matched %d times (expect 1) - version mismatch?" % n)
        sys.exit(2)

    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
        print("backup saved: %s" % BACKUP)

    src = src.replace(A_DRAW_VERTEX, P_DRAW_VERTEX)
    TARGET.write_text(src, encoding="utf-8")
    py_compile.compile(str(TARGET), doraise=True)
    print("patched OK: %s" % TARGET)
    print("restart labelImg; vertices now share each box's color")


if __name__ == "__main__":
    if "--restore" in sys.argv:
        restore()
    else:
        patch()
