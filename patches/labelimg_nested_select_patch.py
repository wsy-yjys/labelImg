# -*- coding: utf-8 -*-
"""labelImg 1.8.6 嵌套框选中优化 (v3).

问题: 小框套在大框里时, 点击总选中大框, 必须删掉大框才能选中小框.
根因: canvas.select_shape_point() 按 "创建倒序取第一个包含点击点的框",
      排序靠后的框(后画的/标注文件里靠后的)永远遮住先画的.

v1: 点击选中改为 "包含候选中面积最小优先"; 同点再点轮换.
v2: 轮换 "同点" 阈值从图像坐标 2px 改为 2.0/self.scale (屏幕像素口径),
    否则图片缩小显示时两次点击永远进不了同一个 "图像 2px" 圆,
    轮换永不触发.
v3: hover 高亮(mouseMoveEvent)的包含分支也有同样的倒序 bug -- 光标/
    tooltip/半透明填充高亮全指向列表靠后的框. 改为与点击同规则:
    悬停时高亮 "包含鼠标位置的最小框" (大框>小框>更小框时: 移到最内层
    高亮最内层, 移到中间层区域高亮中间层, 移到大框独有区域高亮大框).
    顶点命中分支(拖角点)保持原行为.

用法:
    python labelimg_nested_select_patch.py            # 打补丁/自动逐级升级
    python labelimg_nested_select_patch.py --restore  # 还原原始文件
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
TARGET = Path(_ARG_TARGET) if _ARG_TARGET else _REPO_ROOT / "libs/canvas.py"
BACKUP = TARGET.with_suffix(".py.bak")
MARK = "# <<< nested-select patch >>>"

A_OLD = """\
    def select_shape_point(self, point):
        \"\"\"Select the first shape created which contains this point.\"\"\"
        self.de_select_shape()
        if self.selected_vertex():  # A vertex is marked for selection.
            index, shape = self.h_vertex, self.h_shape
            shape.highlight_vertex(index, shape.MOVE_VERTEX)
            self.select_shape(shape)
            return self.h_vertex
        for shape in reversed(self.shapes):
            if self.isVisible(shape) and shape.contains_point(point):
                self.select_shape(shape)
                self.calculate_offsets(shape, point)
                return self.selected_shape
        return None
"""

P_NEW = """\
    def select_shape_point(self, point):
        \"\"\"Select the smallest shape containing this point; clicking the
        same spot again cycles through the stacked candidates.\"\"\"
        prev_selected = self.selected_shape
        self.de_select_shape()
        if self.selected_vertex():  # A vertex is marked for selection.
            index, shape = self.h_vertex, self.h_shape
            shape.highlight_vertex(index, shape.MOVE_VERTEX)
            self.select_shape(shape)
            return self.h_vertex
        # <<< nested-select patch >>> begin
        # old behavior: first hit in reversed creation order, so a box later
        # in the list always shadowed the boxes it encloses
        candidates = [s for s in self.shapes
                      if self.isVisible(s) and s.contains_point(point)]
        if not candidates:
            return None
        candidates.sort(key=lambda s: s.bounding_rect().width()
                        * s.bounding_rect().height())
        index = 0
        prev_pos = getattr(self, '_cycle_click_pos', None)
        # v2: threshold in *screen* pixels -- divide the 2px by the current
        # zoom so the cycle still triggers when the image is scaled down
        same_spot = (prev_pos is not None
                     and (prev_pos - point).manhattanLength()
                     <= 2.0 / self.scale)
        if same_spot and prev_selected in candidates:
            index = (candidates.index(prev_selected) + 1) % len(candidates)
        self._cycle_click_pos = point
        shape = candidates[index]
        self.select_shape(shape)
        self.calculate_offsets(shape, point)
        return self.selected_shape
        # <<< nested-select patch >>> end
"""

# ---- stage v1 -> v2: screen-pixel cycle threshold -------------------------
A_V1 = """\
        same_spot = (prev_pos is not None
                     and (prev_pos - point).manhattanLength() <= 2.0)
"""

P_V2 = """\
        # v2: threshold in *screen* pixels -- divide the 2px by the current
        # zoom so the cycle still triggers when the image is scaled down
        same_spot = (prev_pos is not None
                     and (prev_pos - point).manhattanLength()
                     <= 2.0 / self.scale)
"""

# ---- stage v2 -> v3: hover highlights the smallest containing box --------
A_HOVER = """\
        self.setToolTip("Image")
        for shape in reversed([s for s in self.shapes if self.isVisible(s)]):
            # Look for a nearby vertex to highlight. If that fails,
            # check if we happen to be inside a shape.
            index = shape.nearest_vertex(pos, self.epsilon)
            if index is not None:
                if self.selected_vertex():
                    self.h_shape.highlight_clear()
                self.h_vertex, self.h_shape = index, shape
                shape.highlight_vertex(index, shape.MOVE_VERTEX)
                self.override_cursor(CURSOR_POINT)
                self.setToolTip("Click & drag to move point")
                self.setStatusTip(self.toolTip())
                self.update()
                break
            elif shape.contains_point(pos):
                if self.selected_vertex():
                    self.h_shape.highlight_clear()
                self.h_vertex, self.h_shape = None, shape
                self.setToolTip(
                    "Click & drag to move shape '%s'" % shape.label)
                self.setStatusTip(self.toolTip())
                self.override_cursor(CURSOR_GRAB)
                self.update()

                # Display annotation width and height while hovering inside
                point1 = self.h_shape[1]
                point3 = self.h_shape[3]
                current_width = abs(point1.x() - point3.x())
                current_height = abs(point1.y() - point3.y())
                self.parent().window().label_coordinates.setText(
                        'Width: %d, Height: %d / X: %d; Y: %d' % (current_width, current_height, pos.x(), pos.y()))
                break
        else:  # Nothing found, clear highlights, reset state.
            if self.h_shape:
                self.h_shape.highlight_clear()
                self.update()
            self.h_vertex, self.h_shape = None, None
            self.override_cursor(CURSOR_DEFAULT)
"""

P_HOVER = """\
        self.setToolTip("Image")
        # <<< nested-select v3 patch >>> begin
        # vertex hits keep the original order (corner-drag behavior);
        # the "inside a shape" branch now prefers the smallest containing
        # box, so the hover highlight matches what a click would select
        visible = [s for s in self.shapes if self.isVisible(s)]
        for shape in reversed(visible):
            # Look for a nearby vertex to highlight.
            index = shape.nearest_vertex(pos, self.epsilon)
            if index is not None:
                if self.selected_vertex():
                    self.h_shape.highlight_clear()
                self.h_vertex, self.h_shape = index, shape
                shape.highlight_vertex(index, shape.MOVE_VERTEX)
                self.override_cursor(CURSOR_POINT)
                self.setToolTip("Click & drag to move point")
                self.setStatusTip(self.toolTip())
                self.update()
                break
        else:
            # No vertex nearby: among all shapes containing the cursor,
            # highlight (fill) the smallest one -- same rule as clicking
            inside = [s for s in visible if s.contains_point(pos)]
            if inside:
                inside.sort(key=lambda s: s.bounding_rect().width()
                            * s.bounding_rect().height())
                shape = inside[0]
                if self.selected_vertex():
                    self.h_shape.highlight_clear()
                self.h_vertex, self.h_shape = None, shape
                self.setToolTip(
                    "Click & drag to move shape '%s'" % shape.label)
                self.setStatusTip(self.toolTip())
                self.override_cursor(CURSOR_GRAB)
                self.update()

                # Display annotation width and height while hovering inside
                point1 = self.h_shape[1]
                point3 = self.h_shape[3]
                current_width = abs(point1.x() - point3.x())
                current_height = abs(point1.y() - point3.y())
                self.parent().window().label_coordinates.setText(
                        'Width: %d, Height: %d / X: %d; Y: %d' % (current_width, current_height, pos.x(), pos.y()))
            else:  # Nothing found, clear highlights, reset state.
                if self.h_shape:
                    self.h_shape.highlight_clear()
                    self.update()
                self.h_vertex, self.h_shape = None, None
                self.override_cursor(CURSOR_DEFAULT)
        # <<< nested-select v3 patch >>> end
"""

# applied in order; each stage is skipped if its output marker is present
STAGES = [
    ("v1->v2 (screen-pixel cycle threshold)", "2.0 / self.scale", A_V1, P_V2),
    ("v2->v3 (hover highlights smallest box)", "nested-select v3 patch", A_HOVER, P_HOVER),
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

    # stage 0: fresh install (no patch at all)
    if MARK not in src:
        n = src.count(A_OLD)
        if n != 1:
            print("ERROR: anchor matched %d times (expect 1) - version mismatch?" % n)
            sys.exit(2)
        if not BACKUP.exists():
            shutil.copy2(TARGET, BACKUP)
            print("backup saved: %s" % BACKUP)
        src = src.replace(A_OLD, P_NEW)
        TARGET.write_text(src, encoding="utf-8")
        py_compile.compile(str(TARGET), doraise=True)
        print("patched OK (v2 baseline): %s" % TARGET)
        src = TARGET.read_text(encoding="utf-8")

    # later stages: upgrade one by one
    changed = False
    for name, done_marker, anchor, patched in STAGES:
        if done_marker in src:
            print("stage already applied: %s" % name)
            continue
        n = src.count(anchor)
        if n != 1:
            print("ERROR: stage %s anchor matched %d times (expect 1)" % (name, n))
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
