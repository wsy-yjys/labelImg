# -*- coding: utf-8 -*-
"""labelImg 1.8.6 加 Ctrl+Z 撤销 (undo) 功能.

labelimg 官方没有 undo. 本补丁实现快照式撤销栈:
  - 每次形状集发生"提交型变化"后压入快照 (label, points, line/fill color,
    difficult 的纯数据元组, 与 load_labels 输入同格式)
  - Ctrl+Z 弹出当前快照, 恢复上一个 -> 撤销最近一次编辑
  - 切换图片 / 打开标注文件时栈重置 (undo 不跨图)
  - 搜索框 / 默认标签输入框内按 Ctrl+Z 仍为文本撤销 (自动转发)

v1 覆盖操作: 新画框、删除框、复制框、修改标签、修改线条/填充颜色.
v2 修拖动: canvas.shapeMoved 实际是拖动过程中**每帧**触发 (顶点/整框
      拖动 mouseMoveEvent 里 emit), v1 把它当"拖动结束"直接压栈 ->
      拖一次框产生几十个快照, Ctrl+Z 要按很多下. v2 改为: shapeMoved
      只置 _move_pending 标志, 事件过滤器监听 canvas 的鼠标释放,
      松开时压一次快照 -> 一次拖动 = 一步撤销. 方向键微调 (move_one_pixel
      也 emit) 顺带受益: 连续微调合并为一步.

用法:
    python labelimg_undo_patch.py            # 打补丁/自动升级 v1->v2
    python labelimg_undo_patch.py --restore  # 还原原始文件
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
MARK = "# <<< undo patch >>>"

# ------------------------------------------------------------- anchors
A_INIT = """\
        self.zoom_widget = ZoomWidget()
        self.color_dialog = ColorDialog(parent=self)
"""

A_MOVE_SIGNAL = """\
        self.canvas.shapeMoved.connect(self.set_dirty)
"""

A_METHODS = """\
    def set_dirty(self):
        self.dirty = True
        self.actions.save.setEnabled(True)
"""

A_NEW_SHAPE = """\
            if text not in self.label_hist:
                self.label_hist.append(text)
"""

A_EDIT_LABEL = """\
        text = self.label_dialog.pop_up(item.text())
        if text is not None:
            item.setText(text)
            item.setBackground(get_label_color(text))
            self.set_dirty()
            self.update_combo_box()
"""

A_DELETE = """\
    def delete_selected_shape(self):
        self.remove_label(self.canvas.delete_selected())
        self.set_dirty()
"""

A_COPY = """\
    def copy_shape(self):
        self.canvas.end_move(copy=True)
        self.add_label(self.canvas.selected_shape)
        self.set_dirty()
"""

A_LINE_COLOR = """\
            self.canvas.selected_shape.line_color = color
            self.canvas.update()
            self.set_dirty()
"""

A_FILL_COLOR = """\
            self.canvas.selected_shape.fill_color = color
            self.canvas.update()
            self.set_dirty()
"""

A_LOAD_LABELS_TAIL = """\
        self.update_combo_box()
        self.canvas.load_shapes(s)
"""

# ------------------------------------------------------------- patches
P_INIT = """\
        # <<< undo patch >>> begin
        self._undo_stack = []
        self._undo_restoring = False
        self._move_pending = False
        self.undo_shortcut = QShortcut(QKeySequence("Ctrl+Z"), self)
        self.undo_shortcut.activated.connect(self._undo_step)
        # <<< undo patch >>> end
        self.zoom_widget = ZoomWidget()
        self.color_dialog = ColorDialog(parent=self)
"""

P_MOVE_SIGNAL = """\
        self.canvas.shapeMoved.connect(self.set_dirty)
        # <<< undo patch >>> v2: shapeMoved fires per-frame while dragging;
        # mark pending, push a single snapshot on mouse release
        self.canvas.shapeMoved.connect(self._on_shape_moved)
        self.canvas.installEventFilter(self)
"""

P_METHODS = """\
    # <<< undo patch >>> begin: snapshot-based undo (Ctrl+Z)
    def _snapshot_shapes(self):
        snap = []
        for sh in self.canvas.shapes:
            pts = [(p.x(), p.y()) for p in sh.points]
            lc = sh.line_color.getRgb() if sh.line_color else None
            fc = sh.fill_color.getRgb() if sh.fill_color else None
            snap.append((ustr(sh.label), pts, lc, fc, bool(sh.difficult)))
        return snap

    def _undo_push(self):
        if self._undo_restoring:
            return
        snap = self._snapshot_shapes()
        if self._undo_stack and self._undo_stack[-1] == snap:
            return
        self._undo_stack.append(snap)
        if len(self._undo_stack) > 30:
            self._undo_stack.pop(0)

    def _undo_reset(self):
        if self._undo_restoring:
            return
        self._undo_stack = [self._snapshot_shapes()]

    def _undo_step(self):
        # Ctrl+Z inside a text edit should undo text, not shapes
        focus = QApplication.focusWidget()
        if isinstance(focus, QLineEdit):
            focus.undo()
            return
        if len(self._undo_stack) < 2:
            self.statusBar().showMessage(u'没有可撤销的操作')
            return
        self._undo_stack.pop()
        snap = self._undo_stack[-1]
        self._undo_restoring = True
        try:
            self.label_list.clear()
            self.items_to_shapes = {}
            self.shapes_to_items = {}
            self.canvas.shapes = []
            self.load_labels(snap)
            for action in self.actions.onShapesPresent:
                action.setEnabled(not self.no_shapes())
        finally:
            self._undo_restoring = False
        self.set_dirty()
        self.paint_canvas()
        self.statusBar().showMessage(u'已撤销 (还可撤销 %d 步)' % (len(self._undo_stack) - 1))

    def _on_shape_moved(self):
        # v2: shapeMoved fires every mouse-move frame during a drag;
        # remember it and push a single snapshot on mouse release
        self._move_pending = True

    def eventFilter(self, obj, event):
        if obj is self.canvas and event.type() == QEvent.MouseButtonRelease \
                and getattr(self, '_move_pending', False):
            self._move_pending = False
            self._undo_push()
        return QMainWindow.eventFilter(self, obj, event)
    # <<< undo patch >>> end

    def set_dirty(self):
        self.dirty = True
        self.actions.save.setEnabled(True)
"""

P_NEW_SHAPE = """\
            if text not in self.label_hist:
                self.label_hist.append(text)
            # <<< undo patch >>> snapshot after a new box is committed
            self._undo_push()
"""

P_EDIT_LABEL = """\
        text = self.label_dialog.pop_up(item.text())
        if text is not None:
            item.setText(text)
            item.setBackground(get_label_color(text))
            # <<< undo patch >>> keep shape.label in sync so snapshots see it
            _shape = self.items_to_shapes.get(item)
            if _shape is not None and _shape.label != text:
                _shape.label = text
                _shape.line_color = get_label_color(text)
            self.set_dirty()
            self.update_combo_box()
            # <<< undo patch >>> snapshot after a label edit
            self._undo_push()
"""

P_DELETE = """\
    def delete_selected_shape(self):
        self.remove_label(self.canvas.delete_selected())
        self.set_dirty()
        # <<< undo patch >>> snapshot after a shape is deleted
        self._undo_push()
"""

P_COPY = """\
    def copy_shape(self):
        self.canvas.end_move(copy=True)
        self.add_label(self.canvas.selected_shape)
        self.set_dirty()
        # <<< undo patch >>> snapshot after a shape is duplicated
        self._undo_push()
"""

P_LINE_COLOR = """\
            self.canvas.selected_shape.line_color = color
            self.canvas.update()
            self.set_dirty()
            # <<< undo patch >>> snapshot after line color change
            self._undo_push()
"""

P_FILL_COLOR = """\
            self.canvas.selected_shape.fill_color = color
            self.canvas.update()
            self.set_dirty()
            # <<< undo patch >>> snapshot after fill color change
            self._undo_push()
"""

P_LOAD_LABELS_TAIL = """\
        self.update_combo_box()
        self.canvas.load_shapes(s)
        # <<< undo patch >>> fresh undo history whenever labels are reloaded
        self._undo_reset()
"""

ANCHORS = [
    ("A_INIT", A_INIT, P_INIT),
    ("A_MOVE_SIGNAL", A_MOVE_SIGNAL, P_MOVE_SIGNAL),
    ("A_METHODS", A_METHODS, P_METHODS),
    ("A_NEW_SHAPE", A_NEW_SHAPE, P_NEW_SHAPE),
    ("A_EDIT_LABEL", A_EDIT_LABEL, P_EDIT_LABEL),
    ("A_DELETE", A_DELETE, P_DELETE),
    ("A_COPY", A_COPY, P_COPY),
    ("A_LINE_COLOR", A_LINE_COLOR, P_LINE_COLOR),
    ("A_FILL_COLOR", A_FILL_COLOR, P_FILL_COLOR),
    ("A_LOAD_LABELS_TAIL", A_LOAD_LABELS_TAIL, P_LOAD_LABELS_TAIL),
]

# ---- stage v1 -> v2: one snapshot per drag, not per frame ---------------
A_V1_SIGNAL = """\
        self.canvas.shapeMoved.connect(self.set_dirty)
        # <<< undo patch >>> snapshot after a move/resize finishes
        self.canvas.shapeMoved.connect(self._undo_push)
"""

P_V2_SIGNAL = """\
        self.canvas.shapeMoved.connect(self.set_dirty)
        # <<< undo patch >>> v2: shapeMoved fires per-frame while dragging;
        # mark pending, push a single snapshot on mouse release
        self.canvas.shapeMoved.connect(self._on_shape_moved)
        self.canvas.installEventFilter(self)
"""

A_V1_METHODS_TAIL = """\
        self.statusBar().showMessage(u'已撤销 (还可撤销 %d 步)' % (len(self._undo_stack) - 1))
    # <<< undo patch >>> end
"""

P_V2_METHODS_TAIL = """\
        self.statusBar().showMessage(u'已撤销 (还可撤销 %d 步)' % (len(self._undo_stack) - 1))

    def _on_shape_moved(self):
        # v2: shapeMoved fires every mouse-move frame during a drag;
        # remember it and push a single snapshot on mouse release
        self._move_pending = True

    def eventFilter(self, obj, event):
        if obj is self.canvas and event.type() == QEvent.MouseButtonRelease \
                and getattr(self, '_move_pending', False):
            self._move_pending = False
            self._undo_push()
        return QMainWindow.eventFilter(self, obj, event)
    # <<< undo patch >>> end
"""

STAGES = [
    ("v1->v2 (single snapshot per drag)", "installEventFilter",
     [("signal hookup", A_V1_SIGNAL, P_V2_SIGNAL),
      ("helper methods", A_V1_METHODS_TAIL, P_V2_METHODS_TAIL)]),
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

    # stage 0: fresh install
    if MARK not in src:
        for name, anchor, _ in ANCHORS:
            n = src.count(anchor)
            if n != 1:
                print("ERROR: anchor %s matched %d times (expect 1)" % (name, n))
                sys.exit(2)
        if not BACKUP.exists():
            shutil.copy2(TARGET, BACKUP)
            print("backup saved: %s" % BACKUP)
        for _, anchor, patched in ANCHORS:
            src = src.replace(anchor, patched)
        TARGET.write_text(src, encoding="utf-8")
        py_compile.compile(str(TARGET), doraise=True)
        print("patched OK (v2 baseline): %s" % TARGET)
        return

    # upgrade stages
    changed = False
    for name, done_marker, replacements in STAGES:
        if done_marker in src:
            print("stage already applied: %s" % name)
            continue
        for sub, anchor, patched in replacements:
            n = src.count(anchor)
            if n != 1:
                print("ERROR: stage %s (%s) anchor matched %d times (expect 1)"
                      % (name, sub, n))
                sys.exit(3)
            src = src.replace(anchor, patched)
        changed = True
        print("stage applied: %s" % name)

    if changed:
        TARGET.write_text(src, encoding="utf-8")
        py_compile.compile(str(TARGET), doraise=True)
        print("all stages OK, restart labelImg")


if __name__ == "__main__":
    if "--restore" in sys.argv:
        restore()
    else:
        patch()
