# Forge

**离线参数化机械设计工作台** · 0.2.0.dev18+f1912.2 · [English](README.md)

**[换版前另存](docs/Switching.md)** · RC12 与 dev16 共用旧的普通工程恢复目录。请逐一另存到新的 .forge 文件，再用旧版隐私会话核对。

用中文或英文描述零件，核对尺寸后确认建模。点三维视图里的尺寸标签就能改参数。每次成功重建都会得到实体、回读过的 STEP、核验过的 STL 和可保存的检查回执。

**开发版仅提供源码。** [01ce819 的 CI](https://github.com/Zeruik/Forge-CAD/actions/runs/53174734639) 已在 Windows x64 和 Ubuntu x86-64 通过，未保留安装包。下载请选 [0.1.0 桌面预览](https://github.com/Zeruik/Forge-CAD/releases/tag/v0.1.0)或 [RC12 预发行版](https://github.com/Zeruik/Forge-CAD/releases/tag/v0.2.0rc12)。两者均不包含下述双槽功能。

**未发行开发构建。** [双槽操作指南](docs/Paired.md)适用于已标注尺寸的双圆正交板。请保留各版本原档。只要重做中还有双槽，RC12 和 v15 均无法读取这份 v16 历史。

**[0.2.0rc12 候选版](https://github.com/Zeruik/Forge-CAD/releases/tag/v0.2.0rc12)。** [组合特征与恢复](docs/Features.md) · [公式驱动](docs/Graph.md)。下方下载链接与安装包名仅指已发布的 0.1.0。

RC12 · [理线盒与变更影响](docs/Routing.md)。修改边界时预览各开口的移动，拆边时选择继承段，确认前核对驱动方程。仅一条盲槽，可选水平或竖向圆端，保留水平方端。RC11 最高读 v11，含 v12、v13 重做记录的历史也会拒绝。关闭另一编辑器，分别保留 v8 至 v13 的完整 JSON 原件。打开副本后未保存仅在内存，撤销不能降级。ZIP、STEP、STL 不含编辑历史。RC12 的特征恢复槽独立，普通工程与 dev16 共用恢复目录。未签名，仅限本地评估。

![Impact / 变更影响](docs/images/impact-zh.png)

RC11 · [新建理线盒](docs/Routing.md)。收纳仓旁可联动编辑双圆、贯穿窗和方端盲槽。打开副本仅载入内存，切换前请分别另存 v8 至 v11 完整 JSON 原件。RC10 最高读取 v9，撤销仍保留重做记录，无法降级。ZIP、STEP、STL 不保留编辑历史。RC11 使用独立恢复槽。

![Cable box / 理线盒](docs/images/cable-box.png)

RC10 · [双槽定位板草图](docs/Sketch.md)。联立设置宽度与对称关系，拆边开口，明确指定继承约束的边，再合回原边。请保留 RC9 原始 JSON。撤销后若重做中含 v9，RC9 仍无法打开。

![Notch preview / 拆边预览](docs/images/sketch-splice.png)

RC9 · [同步移动开口与孔阵列](docs/Features.md#transfer-the-opening-and-the-hole-row-together--同步移动开口与孔阵列)，预览最终布局，一步撤销。请保留 RC7/8 完整 JSON。即使只在重做分支保留 v7/v8，两版也无法打开。

![Joint edit / 联合编辑](docs/images/transfer.png)

RC8 · [编辑双向让位夹具或双斜边定位板](docs/Features.md)，确认前检查实体预览。请单独保留 RC7 备份，RC7 无法读取 v5/v6 历史。

![Orthogonal sketch / 正交草图](docs/images/outline.png)

RC7 新增跨特征等径联动、拆分与冲突预判。在组合特征中打开[五孔定位板](examples/alignment.features.json)，将 cut2 联动至 cut1，在联动直径栏输入 8 mm。换版前关闭另一编辑器，另存完整 JSON。RC6 与 RC7 可能共用 v4 恢复位置。

![Forge 中已核验的 L 形支架、尺寸标签、特征树和参数栏](docs/images/bracket-zh.png)

[下载 0.1.0](https://github.com/Zeruik/Forge-CAD/releases/tag/v0.1.0) · [Windows 安装](docs/Windows.md) · [Linux 安装](docs/Linux.md) · [使用指南](docs/Guide.zh-CN.md) · [实测记录](docs/Verification.md)

## 做出第一个零件

1. 打开 **Forge**。首次启动需要加载几何库，等状态栏显示「实体有效」。
2. 输入 `做一个 L 形支架，长 110 mm，孔距 72 mm，孔径 8 mm`。点「预览指令」，核对每个参数后点「确认并建模」。
3. 点长度标签，或在「参数」里把长度改成 `115 mm`。点「应用并重建」，再到「检查」查看孔段、体积、间距和文件回读结果。
4. 用 **Ctrl+S** 保存可编辑工程。需要一起交付 STEP、STL 和 JSON 回执时，选「导出 → 核验交付包」。ZIP 含保留的全部版本，包括已撤销的更改。

当前离线规划器采用有限、确定性的双语规则。内置三类普通零件，分别是两板各两孔的 L 形支架、四安装柱开口外壳、六孔固定定位夹具。要修改当前件，可输入 `宽度增加 5 毫米`。明确新建零件时从默认尺寸开始。无法解释的描述或相互冲突的尺寸会给出提示。

## 安装 0.1.0 桌面预览版

- **Windows x64** · 用发行页校验清单核对 `Forge-0.1.0-Setup-x64.exe`，以普通用户身份运行，选择新建的本地目录。安装器从 Python.org 和 PyPI 下载并校验约 145 MB，也能使用预先准备的离线包。可选便携模式或当前用户的桌面集成。[查看 Windows 说明](docs/Windows.md)
- **Linux x86-64** · 解压 `Forge-0.1.0-Linux-x86_64.tar.gz`，在同平台联网机器上备好四个已锁定的 wheel。安装器使用 CPython 3.12 和 glibc 2.34 以上环境，可离线安装到用户目录。[查看 Linux 说明](docs/Linux.md)
- **源码运行** · 在 x86-64 的 CPython 3.12 独立虚拟环境中安装锁定依赖，在仓库根目录执行以下命令。中文界面需要可用的中文字库。

```sh
python -m pip install --only-binary=:all: --require-hashes -r requirements.lock
python -m forge gui --private
python -m forge plan "支架，长度 110 mm，宽度 60 mm" -o proposal.json
python -m forge build proposal.json -o bracket.zip
python -m forge check bracket.zip
```

请先检查提议，再执行建模命令。输出文件名须未被占用。建模时进行实体和文件回读检查，最后的命令只核对交付包完整性。发行文件未签名。

## 适用范围

建模进程通过 OCP 调用 Open CASCADE。Forge 自行实现了工程格式、参数约束、规划与审批、版本、任务管理、CPU 视口和证据格式。安装后可断网使用，不依赖 GPU、模型账号或 API 密钥。

通过核验表示实体和文件满足列明的几何检查。当前未做力学仿真、承载认证、机床控制和实物试验。夹具钳口固定。首版暂不支持把任意外部 STEP 或 STL 恢复为参数工程、通用草图、装配或任意外部插件。

- [使用方法、快捷键和恢复](docs/Guide.zh-CN.md)
- [几何、故障、工作流与平台实测](docs/Verification.md)
- [架构](docs/Architecture.md) · [渲染与性能](docs/Rendering.md) · [本机数据](docs/Privacy.md) · [版本记录](CHANGELOG.md)

**Forge · TechABJ 个人项目** · [zeruik@qq.com](mailto:zeruik@qq.com) · 使用 AI 辅助开发。原创部分按 [LICENSE](LICENSE) 提供本地评估。第三方组件分别保留原许可，见 [NOTICE](NOTICE) 和[软件清单](sbom.cdx.json)。
