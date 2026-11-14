# -*- coding: utf-8 -*-
"""labelImg 1.8.6 类别颜色自定义 (暗图高可见).

问题: 框颜色由类别名的 SHA256 哈希直接生成 RGB, 不可控不可选,
      暗环境下常出现灰暗/浅淡色, 不易分辨.

修复:
  1. ~/.labelimg_label_colors.json 保存 "类别 -> RGB" 自定义映射;
  2. 所有取色点改走 get_label_color()/get_label_fill_color():
     有自定义色则用 (边框不透明, 填充半透明), 否则回退原哈希色;
  3. "查看"菜单新增 "类别颜色..." 对话框:
     - 点击色块用取色器改色
     - 一键高亮配色: 按高可见调色板顺序给所有类别分配亮色
     - 恢复默认: 删除自定义, 回到哈希色
     - 确定后立即应用到画面上的所有框并持久保存

用法:
    python labelimg_label_color_patch.py            # 打补丁 (可重复运行)
    python labelimg_label_color_patch.py --restore  # 还原两个原始文件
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
UTILS = Path(_ARG_TARGET) if _ARG_TARGET else _REPO_ROOT / "libs/utils.py"
MAIN = Path(_ARG_TARGET) if _ARG_TARGET else _REPO_ROOT / "labelImg.py"
MARK = "# <<< label-color patch >>>"

# ---------------------------------------------------------------- utils.py
A_GEN_COLOR = """\
def generate_color_by_text(text):
    s = ustr(text)
    hash_code = int(hashlib.sha256(s.encode('utf-8')).hexdigest(), 16)
    r = int((hash_code / 255) % 255)
    g = int((hash_code / 65025) % 255)
    b = int((hash_code / 16581375) % 255)
    return QColor(r, g, b, 100)
"""

P_GEN_COLOR = A_GEN_COLOR + '''

# <<< label-color patch >>> begin
import os
import json as _json
from PyQt5.QtGui import QColor as _QColor

LABEL_COLOR_FILE = os.path.join(os.path.expanduser('~'), '.labelimg_label_colors.json')

# 高可见调色板: 暗背景/深色车窗上足够醒目的亮色
HIGH_VIS_PALETTE = [
    (255, 64, 64), (255, 215, 0), (0, 255, 255), (0, 255, 128),
    (255, 128, 0), (255, 0, 255), (80, 180, 255), (255, 255, 0),
    (160, 255, 160), (200, 120, 255),
]

_label_color_map = None


def load_label_colors():
    global _label_color_map
    _label_color_map = {}
    try:
        with open(LABEL_COLOR_FILE, 'r', encoding='utf-8') as _f:
            raw = _json.load(_f)
        for _k, _v in raw.items():
            _label_color_map[ustr(_k)] = [int(_c) for _c in list(_v)[:3]]
    except Exception:
        pass
    return _label_color_map


def get_label_colors():
    if _label_color_map is None:
        load_label_colors()
    return _label_color_map


def save_label_colors(mapping):
    global _label_color_map
    _label_color_map = dict(mapping)
    with open(LABEL_COLOR_FILE, 'w', encoding='utf-8') as _f:
        _json.dump({ustr(_k): list(_v)[:3] for _k, _v in mapping.items()},
                   _f, ensure_ascii=False, indent=2)


def get_label_color(label):
    """User-picked per-label color (opaque) or fall back to hash color."""
    _rgb = get_label_colors().get(ustr(label))
    if _rgb:
        return _QColor(_rgb[0], _rgb[1], _rgb[2], 255)
    return generate_color_by_text(label)


def get_label_fill_color(label):
    _rgb = get_label_colors().get(ustr(label))
    if _rgb:
        return _QColor(_rgb[0], _rgb[1], _rgb[2], 100)
    return generate_color_by_text(label)
# <<< label-color patch >>> end
'''

# ---------------------------------------------------------------- labelImg.py
# 6 处取色点 + 菜单 + 对话框方法
A_EDIT_LABEL = """\
            item.setText(text)
            item.setBackground(generate_color_by_text(text))
"""
P_EDIT_LABEL = """\
            item.setText(text)
            item.setBackground(get_label_color(text))
"""

A_ADD_LABEL = """\
        item.setCheckState(Qt.Checked)
        item.setBackground(generate_color_by_text(shape.label))
"""
P_ADD_LABEL = """\
        item.setCheckState(Qt.Checked)
        item.setBackground(get_label_color(shape.label))
"""

A_LOAD_LINE = """\
            if line_color:
                shape.line_color = QColor(*line_color)
            else:
                shape.line_color = generate_color_by_text(label)
"""
P_LOAD_LINE = """\
            if line_color:
                shape.line_color = QColor(*line_color)
            else:
                shape.line_color = get_label_color(label)
"""

A_LOAD_FILL = """\
            if fill_color:
                shape.fill_color = QColor(*fill_color)
            else:
                shape.fill_color = generate_color_by_text(label)
"""
P_LOAD_FILL = """\
            if fill_color:
                shape.fill_color = QColor(*fill_color)
            else:
                shape.fill_color = get_label_fill_color(label)
"""

A_ITEM_CHANGED = """\
            shape.label = item.text()
            shape.line_color = generate_color_by_text(shape.label)
"""
P_ITEM_CHANGED = """\
            shape.label = item.text()
            shape.line_color = get_label_color(shape.label)
"""

A_NEW_SHAPE = """\
            generate_color = generate_color_by_text(text)
            shape = self.canvas.set_last_label(text, generate_color, generate_color)
"""
P_NEW_SHAPE = """\
            generate_color = get_label_color(text)
            shape = self.canvas.set_last_label(text, generate_color, get_label_fill_color(text))
"""

A_MENUS = """\
        self.menus = Struct(
            file=self.menu(get_str('menu_file')),
            edit=self.menu(get_str('menu_edit')),
            view=self.menu(get_str('menu_view')),
            help=self.menu(get_str('menu_help')),
            recentFiles=QMenu(get_str('menu_openRecent')),
            labelList=label_menu)
"""
P_MENUS = A_MENUS + """
        # <<< label-color patch >>> menu entry
        self.label_color_action = QAction(u'类别颜色...', self)
        self.label_color_action.triggered.connect(self.open_label_color_dialog)
        self.menus.view.addAction(self.label_color_action)
"""

A_ADD_LABEL_DEF = """\
    def add_label(self, shape):
"""

P_DIALOG_METHOD = '''\
    # <<< label-color patch >>> begin
    def open_label_color_dialog(self, _value=False):
        """Per-label color picker, saved to ~/.labelimg_label_colors.json."""
        labels = []
        seen = set()
        for shape in self.canvas.shapes:
            name = ustr(shape.label)
            if name and name not in seen:
                seen.add(name)
                labels.append(name)
        for name in self.label_hist:
            if ustr(name) not in seen:
                seen.add(ustr(name))
                labels.append(ustr(name))

        dlg = QDialog(self)
        dlg.setWindowTitle(u'类别颜色（点击色块修改；暗图建议「一键高亮配色」）')
        dlg.resize(380, 160 + 26 * max(len(labels), 1))
        lay = QVBoxLayout(dlg)
        table = QTableWidget(len(labels), 2, dlg)
        table.setHorizontalHeaderLabels([u'类别', u'颜色（点击色块修改）'])
        table.horizontalHeader().setStretchLastSection(True)
        table.verticalHeader().setVisible(False)
        table.setColumnWidth(0, 150)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        current = dict(get_label_colors())

        def refresh_rows():
            for row, name in enumerate(labels):
                table.setItem(row, 0, QTableWidgetItem(name))
                rgb = current.get(name)
                shown = QColor(*rgb) if rgb else generate_color_by_text(name)
                color_item = QTableWidgetItem(u'' if rgb else u'默认(哈希)')
                color_item.setBackground(shown)
                table.setItem(row, 1, color_item)

        def on_cell_clicked(row, col):
            if col != 1:
                return
            name = labels[row]
            rgb = current.get(name)
            init = QColor(*rgb) if rgb else generate_color_by_text(name)
            picked = QColorDialog.getColor(init, dlg, u'选择颜色 - %s' % name)
            if picked.isValid():
                current[name] = [picked.red(), picked.green(), picked.blue()]
                refresh_rows()

        def apply_high_vis():
            for i, name in enumerate(labels):
                r, g, b = HIGH_VIS_PALETTE[i % len(HIGH_VIS_PALETTE)]
                current[name] = [r, g, b]
            refresh_rows()

        def reset_defaults():
            for name in labels:
                current.pop(name, None)
            refresh_rows()

        refresh_rows()
        table.cellClicked.connect(on_cell_clicked)
        lay.addWidget(table)

        btns = QHBoxLayout()
        btn_high = QPushButton(u'一键高亮配色')
        btn_reset = QPushButton(u'恢复默认')
        btn_ok = QPushButton(u'确定')
        btn_cancel = QPushButton(u'取消')
        btn_high.clicked.connect(apply_high_vis)
        btn_reset.clicked.connect(reset_defaults)
        btn_ok.clicked.connect(dlg.accept)
        btn_cancel.clicked.connect(dlg.reject)
        for b in (btn_high, btn_reset):
            btns.addWidget(b)
        btns.addStretch(1)
        btns.addWidget(btn_ok)
        btns.addWidget(btn_cancel)
        lay.addLayout(btns)

        if dlg.exec_() == QDialog.Accepted:
            save_label_colors(current)
            for shape in self.canvas.shapes:
                name = ustr(shape.label)
                if name:
                    shape.line_color = get_label_color(name)
                    shape.fill_color = get_label_fill_color(name)
            for i in range(self.label_list.count()):
                item = self.label_list.item(i)
                rgb = current.get(ustr(item.text()))
                if rgb:
                    item.setBackground(QColor(*rgb))
            self.canvas.update()
    # <<< label-color patch >>> end

    def add_label(self, shape):
'''

REPLACEMENTS_MAIN = [
    ("A_EDIT_LABEL", A_EDIT_LABEL, P_EDIT_LABEL),
    ("A_ADD_LABEL", A_ADD_LABEL, P_ADD_LABEL),
    ("A_LOAD_LINE", A_LOAD_LINE, P_LOAD_LINE),
    ("A_LOAD_FILL", A_LOAD_FILL, P_LOAD_FILL),
    ("A_ITEM_CHANGED", A_ITEM_CHANGED, P_ITEM_CHANGED),
    ("A_NEW_SHAPE", A_NEW_SHAPE, P_NEW_SHAPE),
    ("A_MENUS", A_MENUS, P_MENUS),
    ("A_ADD_LABEL_DEF", A_ADD_LABEL_DEF, P_DIALOG_METHOD),
]


def restore_file(target):
    backup = target.with_suffix(".py.bak")
    if backup.exists():
        shutil.copy2(backup, target)
        print("restored from backup: %s" % target)
    else:
        print("no backup found: %s" % backup)
        sys.exit(1)


def main():
    if "--restore" in sys.argv:
        restore_file(UTILS)
        restore_file(MAIN)
        return

    # --- utils.py: append helpers after generate_color_by_text
    src = UTILS.read_text(encoding="utf-8")
    if MARK not in src:
        if src.count(A_GEN_COLOR) != 1:
            print("ERROR [utils.py]: generate_color_by_text anchor mismatch")
            sys.exit(2)
        backup = UTILS.with_suffix(".py.bak")
        if not backup.exists():
            shutil.copy2(UTILS, backup)
            print("backup saved: %s" % backup)
        UTILS.write_text(src.replace(A_GEN_COLOR, P_GEN_COLOR), encoding="utf-8")
        py_compile.compile(str(UTILS), doraise=True)
        print("patched OK: %s" % UTILS)
    else:
        print("utils.py: already patched, skip")

    # --- labelImg.py: 8 replacements
    src = MAIN.read_text(encoding="utf-8")
    if MARK in src:
        print("labelImg.py: already patched, skip")
        return
    backup = MAIN.with_suffix(".py.bak")
    if not backup.exists():
        shutil.copy2(MAIN, backup)
        print("backup saved: %s" % backup)
    for tag, old, new in REPLACEMENTS_MAIN:
        n = src.count(old)
        if n != 1:
            print("ERROR [labelImg.py/%s]: anchor matched %d times (expect 1)" % (tag, n))
            sys.exit(2)
        src = src.replace(old, new)
    MAIN.write_text(src, encoding="utf-8")
    py_compile.compile(str(MAIN), doraise=True)
    print("patched OK: %s" % MAIN)
    print("restart labelImg; use 查看 -> 类别颜色... to pick colors")


if __name__ == "__main__":
    main()
