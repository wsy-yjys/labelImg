# -*- coding: utf-8 -*-
"""labelImg 1.8.6 按 ESC 退出画框模式.

问题: 按 W 进入画框状态后, ESC 无法退出:
  - canvas.keyPressEvent 的 ESC 分支只在 self.current 非空时清掉已画
    的点, 从不把画布切回编辑模式;
  - MainWindow.keyPressEvent 只处理 Ctrl, 完全不管 ESC;
  - 标准模式下更没有"编辑"按钮可点, 用户被卡在画框状态,
    只能画一个框提交 (或按 W 重新画) 才能脱身.

修复: MainWindow.keyPressEvent 加 ESC 分支 —— 处于画框模式时:
  1. 丢弃画到一半的点 (current=None + drawingPolygon(False))
  2. canvas.set_editing(True) 切回编辑模式, restore_cursor 恢复光标
  3. 同步按钮状态 (标准模式: create 可用; 专家模式: toggle_draw_mode)

注意: 标签对话框等弹窗打开时 ESC 仍由对话框自己处理 (模态拦截,
不受影响); 搜索框聚焦时 canvas 不在画框模式, 也不受影响.

用法:
    python labelimg_esc_exit_patch.py            # 打补丁 (可重复运行)
    python labelimg_esc_exit_patch.py --restore  # 还原原始文件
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
MARK = "# <<< esc-exit-drawing patch >>>"

A_KEYPRESS = """\
    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Control:
            # Draw rectangle if Ctrl is pressed
            self.canvas.set_drawing_shape_to_square(True)
"""

P_KEYPRESS = """\
    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Control:
            # Draw rectangle if Ctrl is pressed
            self.canvas.set_drawing_shape_to_square(True)
        # <<< esc-exit-drawing patch >>> begin
        elif event.key() == Qt.Key_Escape and self.canvas.isEnabled() and self.canvas.drawing():
            # leave box-drawing mode: discard half-drawn points, restore the
            # cursor and switch the canvas back to editing
            self.canvas.current = None
            self.canvas.drawingPolygon.emit(False)
            self.canvas.update()
            self.canvas.set_editing(True)
            self.canvas.restore_cursor()
            if self.advanced():
                self.toggle_draw_mode(True)
            else:
                self.actions.create.setEnabled(True)
        # <<< esc-exit-drawing patch >>> end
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

    n = src.count(A_KEYPRESS)
    if n != 1:
        print("ERROR: anchor matched %d times (expect 1) - version mismatch?" % n)
        sys.exit(2)

    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
        print("backup saved: %s" % BACKUP)

    src = src.replace(A_KEYPRESS, P_KEYPRESS)
    TARGET.write_text(src, encoding="utf-8")
    py_compile.compile(str(TARGET), doraise=True)
    print("patched OK: %s" % TARGET)
    print("restart labelImg; ESC now leaves the box-drawing mode")


if __name__ == "__main__":
    if "--restore" in sys.argv:
        restore()
    else:
        patch()
