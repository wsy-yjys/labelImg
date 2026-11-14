from math import sqrt
from libs.ustr import ustr
import hashlib
import re
import sys

try:
    from PyQt5.QtGui import *
    from PyQt5.QtCore import *
    from PyQt5.QtWidgets import *
    QT5 = True
except ImportError:
    from PyQt4.QtGui import *
    from PyQt4.QtCore import *
    QT5 = False


def new_icon(icon):
    return QIcon(':/' + icon)


def new_button(text, icon=None, slot=None):
    b = QPushButton(text)
    if icon is not None:
        b.setIcon(new_icon(icon))
    if slot is not None:
        b.clicked.connect(slot)
    return b


def new_action(parent, text, slot=None, shortcut=None, icon=None,
               tip=None, checkable=False, enabled=True):
    """Create a new action and assign callbacks, shortcuts, etc."""
    a = QAction(text, parent)
    if icon is not None:
        a.setIcon(new_icon(icon))
    if shortcut is not None:
        if isinstance(shortcut, (list, tuple)):
            a.setShortcuts(shortcut)
        else:
            a.setShortcut(shortcut)
    if tip is not None:
        a.setToolTip(tip)
        a.setStatusTip(tip)
    if slot is not None:
        a.triggered.connect(slot)
    if checkable:
        a.setCheckable(True)
    a.setEnabled(enabled)
    return a


def add_actions(widget, actions):
    for action in actions:
        if action is None:
            widget.addSeparator()
        elif isinstance(action, QMenu):
            widget.addMenu(action)
        else:
            widget.addAction(action)


def label_validator():
    return QRegExpValidator(QRegExp(r'^[^ \t].+'), None)


class Struct(object):

    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


def distance(p):
    return sqrt(p.x() * p.x() + p.y() * p.y())


def format_shortcut(text):
    mod, key = text.split('+', 1)
    return '<b>%s</b>+<b>%s</b>' % (mod, key)


def generate_color_by_text(text):
    s = ustr(text)
    hash_code = int(hashlib.sha256(s.encode('utf-8')).hexdigest(), 16)
    r = int((hash_code / 255) % 255)
    g = int((hash_code / 65025) % 255)
    b = int((hash_code / 16581375) % 255)
    return QColor(r, g, b, 100)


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


def have_qstring():
    """p3/qt5 get rid of QString wrapper as py3 has native unicode str type"""
    return not (sys.version_info.major >= 3 or QT_VERSION_STR.startswith('5.'))


def util_qt_strlistclass():
    return QStringList if have_qstring() else list


def natural_sort(list, key=lambda s:s):
    """
    Sort the list into natural alphanumeric order.
    """
    def get_alphanum_key_func(key):
        convert = lambda text: int(text) if text.isdigit() else text
        return lambda s: [convert(c) for c in re.split('([0-9]+)', key(s))]
    sort_key = get_alphanum_key_func(key)
    list.sort(key=sort_key)


# QT4 has a trimmed method, in QT5 this is called strip
if QT5:
    def trimmed(text):
        return text.strip()
else:
    def trimmed(text):
        return text.trimmed()
