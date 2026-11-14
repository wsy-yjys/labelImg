labelImg (定制版 / customized)
===============================

基于 `HumanSignal/labelImg <https://github.com/HumanSignal/labelImg>`_ **v1.8.6**（官方最后版本，2021 年起停更）的深度定制版。
在不动摇原有标注流程的前提下，围绕"长时间、大批量复核标注"场景做了 **13 项功能增强 + 7 处问题修复**。

验证环境：Windows 11 + Python 3.9 + PyQt5 5.15。

.. contents:: 目录

新功能
------

- **文件名搜索**：``Ctrl+F`` 实时过滤文件列表（不区分大小写子串匹配），回车跳转加载目标图——按复核清单逐张定位不用翻页
- **中文界面**：启用官方内置但从未生效的 zh-CN 语言资源
- **角点配色**：4 个角点颜色跟随所属框边框色，多类别嵌套时角点归属一眼可辨
- **启动恢复**：自动载入上次的图片目录 / 标签目录 / classes.txt，换数据集后免手动重选
- **类别配色**：颜色映射持久化（``~/.labelimg_label_colors.json``），"查看"菜单提供配色对话框与一键高亮配色
- **Ctrl+L 类别级改色**：给选中框所在类别设色、同类全部框即刷；右键两个取色入口同逻辑
- **嵌套框选中**：点击选面积最小的框；同一位置再点在堆叠候选间轮换（小→大→小…）
- **Ctrl+Z 撤销**：快照式 30 步，覆盖画框/删框/复制/拖动/改标签/改色；输入框内自动转发为文本撤销
- **恢复上次那张图**：正常关闭时记录，启动自动跳回正在复核的那张
- **文件列表高亮**：当前图所在行黄色背景 + 自动滚动居中跟随，200 张的列表里不再迷路
- **右键编辑标签可选列表**：弹窗内从类别列表点选（点击填入、双击确认），不再只能手打
- **ESC 退出画框模式**：丢弃画到一半的点并切回编辑模式，不再被卡在画框状态
- **hover 高亮跟随**：悬停高亮"包含鼠标位置的最小框"，与点击选中同一规则，所见即所得

问题修复
--------

- **中文界面永远英文**：中文 Windows 的 ``locale.getlocale()`` 返回 ``'Chinese (Simplified)_China'``，拼不出内置 ``:/strings-zh-CN`` 资源路径；回退 ``getdefaultlocale()`` 后命中
- **嵌套轮换永不触发**："同点"阈值按图像坐标算，图片缩放显示时屏幕 1px 手抖 = 多倍图像 px；改为屏幕像素口径 ``2.0 / scale``
- **hover 与点击不一致**：悬停高亮按创建倒序取第一个命中（大框挡小框），与点击修复前的 bug 同源；改为与点击同规则
- **撤销一次拖动要按很多下**：``shapeMoved`` 实为拖动过程中每帧触发而非结束信号；改为鼠标释放时压一次快照
- **新画框实心纯色**：``set_last_label`` 把 alpha 255 线色误传 fill 参数；fill 改传专用填充色（alpha 100）
- **切图自动选中最后框**：去掉切换图片后的自动选中，避免误操作
- **改标签不落盘**：``edit_label`` 只改 UI item 不同步 ``shape.label``，保存与撤销都看不到修改；补数据层同步

补丁脚本
--------

所有改动同时以幂等脚本形式放在 ``patches/``（默认作用于本仓库源码；也可 ``python xxx_patch.py --target <你安装的文件路径>`` 给自己的 labelImg 1.8.6 打补丁，``--restore`` 还原）：

.. code:: text

    labelimg_search_patch.py             文件名搜索（Ctrl+F）
    labelimg_i18n_patch.py               中文界面
    labelimg_vertex_color_patch.py       角点颜色跟随框色
    labelimg_restore_dirs_patch.py       启动恢复上次目录
    labelimg_label_color_patch.py        类别颜色自定义
    labelimg_ctrll_category_patch.py     Ctrl+L 类别级改色
    labelimg_nested_select_patch.py      嵌套框选中（分阶段：v1 选中→v2 轮换阈值→v3 hover）
    labelimg_undo_patch.py               Ctrl+Z 撤销（分阶段：v1 基础→v2 单次拖动一步）
    labelimg_restore_last_file_patch.py  恢复上次查看的那张图
    labelimg_filelist_hilite_patch.py    文件列表当前行高亮
    labelimg_edit_label_list_patch.py    右键编辑标签可选列表
    labelimg_esc_exit_patch.py           ESC 退出画框模式

改动源码文件：``labelImg.py``、``libs/canvas.py``、``libs/shape.py``、``libs/stringBundle.py``、``libs/utils.py``。

安装
----

方式一：直接用本仓库源码

.. code:: bash

    conda create -n labelimg python=3.9 -y
    conda activate labelimg
    pip install pyqt5 lxml
    python labelImg.py

方式二：pip 安装官方版后用补丁脚本

.. code:: bash

    pip install labelimg          # 1.8.6
    python patches/labelimg_search_patch.py --target <site-packages 下对应文件>
    # ... 按需打其余补丁

原版说明
--------

labelImg 是一个经典的图像标注工具（VOC / YOLO / CreateML 格式），原 README 见 `HumanSignal/labelImg <https://github.com/HumanSignal/labelImg>`_。
