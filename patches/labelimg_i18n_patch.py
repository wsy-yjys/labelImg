# -*- coding: utf-8 -*-
"""启用 labelImg 1.8.6 内置中文界面.

问题: labelimg 自带中文语言资源 (: /strings-zh-CN, 编译在 resources.py 里),
但中文 Windows 上 locale.getlocale() 返回 'Chinese (Simplified)_China',
按其 fallback 拼路径只会得到 :/strings-Chinese-... (不存在), 于是永远
回退到默认英文资源.

修复: get_bundle() 里若拼不出 zh 资源, 回退到 locale.getdefaultlocale()
(返回 POSIX 风格 'zh_CN'), 即可命中 :/strings-zh-CN.

用法:
    python labelimg_i18n_patch.py            # 打补丁 (可重复运行)
    python labelimg_i18n_patch.py --restore  # 还原原始文件

若想强制英文界面, 设环境变量 LANG=en 后启动 labelImg 即可.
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
TARGET = Path(_ARG_TARGET) if _ARG_TARGET else _REPO_ROOT / "libs/stringBundle.py"
BACKUP = TARGET.with_suffix(".py.bak")
MARK = "# <<< zh-CN patch >>>"

A_GET_BUNDLE = """\
        if locale_str is None:
            try:
                locale_str = locale.getlocale()[0] if locale.getlocale() and len(
                    locale.getlocale()) > 0 else os.getenv('LANG')
            except:
                print('Invalid locale')
                locale_str = 'en'

        return StringBundle(cls.__create_key, locale_str)
"""

P_GET_BUNDLE = """\
        if locale_str is None:
            try:
                locale_str = locale.getlocale()[0] if locale.getlocale() and len(
                    locale.getlocale()) > 0 else os.getenv('LANG')
            except:
                print('Invalid locale')
                locale_str = 'en'

        # <<< zh-CN patch >>> begin
        # Windows 中文系统上 locale.getlocale() 返回 'Chinese (Simplified)_China',
        # 拼不出 :/strings-zh-CN 资源路径, 导致界面永远英文.
        # 回退到 POSIX 风格的 getdefaultlocale() (如 'zh_CN') 即可命中中文资源.
        if 'zh' not in ustr(locale_str).lower():
            posix = None
            try:
                posix = locale.getdefaultlocale()[0]
            except Exception:
                pass
            if posix and 'zh' in ustr(posix).lower():
                locale_str = posix
        # <<< zh-CN patch >>> end

        return StringBundle(cls.__create_key, locale_str)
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

    if src.count(A_GET_BUNDLE) != 1:
        print("ERROR: anchor matched %d times (expect 1) - version mismatch?"
              % src.count(A_GET_BUNDLE))
        sys.exit(2)

    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
        print("backup saved: %s" % BACKUP)

    src = src.replace(A_GET_BUNDLE, P_GET_BUNDLE)
    TARGET.write_text(src, encoding="utf-8")
    py_compile.compile(str(TARGET), doraise=True)
    print("patched OK: %s" % TARGET)
    print("restart labelImg to see the Chinese UI")


if __name__ == "__main__":
    if "--restore" in sys.argv:
        restore()
    else:
        patch()
