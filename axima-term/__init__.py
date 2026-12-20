# -*- coding: utf-8 -*-
"""Axima Term — 暗色极简终端机元件库 / Dark minimal terminal component library.

导出渲染工具与权限确认菜单，供 Axima 系列 CLI 共用视觉与手感。
Exports rendering utilities and the permission confirmation menu shared by
the Axima CLI family.

用法 / Usage::

    from axima_term import diff_view, stream_print, status_bar, color, confirm_menu
"""
try:  # 作为包导入（目录被重命名/复制到合法包名时）/ Imported as a package
    from .render import color, diff_view, stream_print, status_bar
    from .prompt import (
        ALLOW_ONCE, ALWAYS, DEFAULT_CHOICES, DENY, confirm_menu,
    )
    from . import theme
except ImportError:  # 目录直接加入 sys.path 时 / Directory added directly to sys.path
    from render import color, diff_view, stream_print, status_bar
    from prompt import (
        ALLOW_ONCE, ALWAYS, DEFAULT_CHOICES, DENY, confirm_menu,
    )
    import theme

__all__ = [
    "color", "diff_view", "stream_print", "status_bar",
    "confirm_menu", "theme",
    "ALLOW_ONCE", "DENY", "ALWAYS", "DEFAULT_CHOICES",
]

__version__ = "0.1.0"
