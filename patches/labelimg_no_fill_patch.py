# -*- coding: utf-8 -*-
"""labelImg 1.8.6 选中/悬停/拖动时不再填充框内部.

问题: canvas.py 在重绘时执行
          shape.fill = shape.selected or shape == self.h_shape
      选中、悬停、拖动中的框整块被半透明色填充, 盖住框内目标
      (红外小目标复核时尤其影响判断).

修复: 永远不填充, 只保留边框高亮(选中/悬停仍是加亮的边框色)和角点.
      工具栏"填充色"按钮仍可点, 但不再有任何视觉效果.

用法:
    python labelimg_no_fill_patch.py [--target <libs/canvas.py>]   # 打补丁 (可重复运行)
    python labelimg_no_fill_patch.py --restore [--target ...]      # 还原
"""
import py_compile
import shutil
import sys
from pathlib import Path

_ARG_TARGET = (sys.argv[sys.argv.index("--target") + 1]
               if "--target" in sys.argv else None)
_REPO_ROOT = Path(__file__).resolve().parents[1]
TARGET = Path(_ARG_TARGET) if _ARG_TARGET else _REPO_ROOT / "libs/canvas.py"
BACKUP = TARGET.with_suffix(".py.bak")
MARK = "# <<< no-fill patch >>>"

OLD = "                shape.fill = shape.selected or shape == self.h_shape\n"
NEW = MARK + "\n                shape.fill = False  # never fill: keep the box outline only\n"


def patch():
    src = TARGET.read_text(encoding="utf-8")
    if MARK in src:
        print("already patched:", TARGET)
        return
    if OLD not in src:
        sys.exit("ERROR: fill assignment line not found in %s" % TARGET)
    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
    TARGET.write_text(src.replace(OLD, NEW), encoding="utf-8")
    py_compile.compile(str(TARGET), doraise=True)
    print("patched:", TARGET, "(backup:", BACKUP.name + ")")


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
