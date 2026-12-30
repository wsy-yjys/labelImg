# -*- coding: utf-8 -*-
"""labelImg 1.8.6 只有一个框的图片切换过去时自动选中该框.

问题: 复核时每张图只有一个目标框, 切换过去后还要用鼠标再点一下才能拖动 /
      用方向键微调, 大批量复核时每张都多点一次.

修复: load_labels() 把标签装进画布后, 若画布上恰好只有一个 shape, 直接
      canvas.select_shape(it). 走的是和鼠标点击同一条选中路径, 因此标签列表
      同步高亮、删除/复制按钮启用; 不会把文件标成已修改.
      多个框的图片行为不变 (不自动选).

用法:
    python labelimg_autoselect_single_patch.py [--target <labelImg.py>]   # 打补丁 (可重复运行)
    python labelimg_autoselect_single_patch.py --restore [--target ...]  # 还原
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
MARK = "# <<< autoselect-single patch >>>"

OLD = """        self.canvas.load_shapes(s)
        # <<< undo patch >>> fresh undo history whenever labels are reloaded
        self._undo_reset()
"""
NEW = """        self.canvas.load_shapes(s)
        # <<< autoselect-single patch >>> one box on this image: select it so the
        # reviewer can drag / nudge straight away without clicking first
        if len(self.canvas.shapes) == 1:
            self.canvas.select_shape(self.canvas.shapes[0])
        # <<< undo patch >>> fresh undo history whenever labels are reloaded
        self._undo_reset()
"""


def patch():
    src = TARGET.read_text(encoding="utf-8")
    if MARK in src:
        print("already patched:", TARGET)
        return
    if OLD not in src:
        sys.exit("ERROR: load_shapes block not found in %s" % TARGET)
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
