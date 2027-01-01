# 用 Forge 0.2.0.dev18+f1912.2 做一个零件

**[换版前另存](Switching.md)** · RC12 与 dev16 共用旧的普通工程恢复目录。请逐一另存到新的 .forge 文件，再用旧版隐私会话核对。

**Development only / 开发构建** · [Paired channels / 双槽编辑](Paired.md). Keep separate full JSON originals. 请分开保存各版本完整 JSON。下方 RC12 说明对应已发布版本。

RC12 · [Cable box and change impact](Routing.md). Preview which cuts move when a rim changes, choose a segment when splitting, and inspect the equations before keeping the revision. One blind channel can have square or round ends horizontally, or round ends vertically. RC11 reads through v11 and rejects histories containing v12 or v13 even in redo. Close the other editor and keep separate full JSON originals for v8–v13. Open Copy is in memory until saved. Undo cannot downgrade history. ZIP, STEP and STL omit it. RC12 feature recovery is separate. Its ordinary workbench shares recovery with dev16. Unsigned local evaluation preview.

RC12 · [理线盒与变更影响](Routing.md)。修改边界时预览各开口的移动，拆边时选择继承段，确认前核对驱动方程。仅一条盲槽，可选水平或竖向圆端，保留水平方端。RC11 最高读 v11，含 v12、v13 重做记录的历史也会拒绝。关闭另一编辑器，分别保留 v8 至 v13 的完整 JSON 原件。打开副本后未保存仅在内存，撤销不能降级。ZIP、STEP、STL 不含编辑历史。RC12 的特征恢复槽独立，普通工程与 dev16 共用恢复目录。未签名，仅限本地评估。

RC11 · [New cable box](Routing.md). Edit linked circles, a through window and a square-ended blind channel beside the storage pocket. Open copy works in memory. Save v8–v11 originals separately as full JSON before switching editors. RC10 reads up to v9. Undo retains redo and cannot downgrade a file. ZIP, STEP and STL omit the timeline. RC11 has its own recovery slot.

RC11 · [新建理线盒](Routing.md)。收纳仓旁可联动编辑双圆、贯穿窗和方端盲槽。打开副本仅载入内存，切换前请分别另存 v8 至 v11 完整 JSON 原件。RC10 最高读取 v9，撤销仍保留重做记录，无法降级。ZIP、STEP、STL 不保留编辑历史。RC11 使用独立恢复槽。

**RC10 ⇄ RC9** · Close the other editor. Save a complete RC9 JSON backup first. Open a copy, then save under a new name. RC10 can read v8. RC9 cannot read v9, even when only redo contains a solved sketch. Recovery slots are separate. History is local JSON and needs no QR code, account or network. ZIP, STEP and STL omit undo history. Follow the [two-slot plate walkthrough](Sketch.md).

**RC10 与 RC9 切换** · 先另存完整 RC9 JSON 并关闭另一编辑器。打开副本只读入内存，请用新名称另存。RC10 可以读取 v8。RC9 无法打开 v9，即使只在重做分支含尺寸草图。恢复槽独立。本地 JSON 历史不依赖二维码、账号或联网。ZIP、STEP、STL 不含撤销历史。参见[双槽板实操](Sketch.md)。

**RC9 ⇄ RC8/7** · Save full JSON separately before switching. Close the other editor. Open copy reads into memory. Keep the original backup. RC9 uses its own v8 recovery slot. RC7 and RC8 reject history containing v7 or v8, even in redo. An active orthogonal sketch has no frozen RC3 copy. ZIP, STEP and STL cannot restore undo history.

**RC9 与 RC8/7 切换** · 先分版本另存完整 JSON，关闭另一编辑器。打开副本只读入内存，务必保留原版备份。RC9 使用独立 v8 恢复槽。即使仅重做分支含 v7 或 v8，RC7 和 RC8 也会拒绝。当前正交轮廓不能冻结为 RC3 副本。ZIP、STEP、STL 均不能恢复撤销历史。

**RC7 ⇄ RC8** · Before switching, close the other editor and save full feature JSON under a new name. RC8 has its own versioned v6 feature recovery slot. Open an explicit copy of your RC7 file. RC7 rejects histories containing v5 or v6, even in redo. Return to the original RC7 backup. A frozen copy loses history and cannot represent an active shaped profile. ZIP, STEP and STL are current exports only.

**RC7 与 RC8 切换** · 先另存完整特征历史 JSON，关闭另一编辑器。RC8 使用按版本独立的 v6 特征恢复位置，请手动打开 RC7 文件副本。即使仅重做分支含 v5/v6，RC7 也会拒绝。回退时使用原 RC7 备份。冻结副本丢失历史，也无法表示当前双斜边或正交草图。ZIP、STEP、STL 仅导出当前版本。

**RC6 → RC7 → RC6.** Save full JSON history under a new name before switching. Close the other editor. Separate installation folders can share the same v4 recovery slot under one profile. Open a copy. RC6 reads the shared fields but lacks group controls and conflict previews. Editing one diameter there may resize other features. Roll back with the original RC6 backup. An RC3 copy freezes wall and center positions and omits history. Shared diameter fields remain shared. ZIP stores only one revision.

**切换 RC6 与 RC7 前**，另存完整 JSON 历史并关闭另一编辑器。即使分目录安装，同一用户配置仍可能共用 v4 恢复位置。请在副本中编辑。RC6 能读取共用尺寸字段，但没有孔径组控件和联动预判，修改一个直径可能影响其他特征。回退请用原 RC6 备份。RC3 副本冻结边距和居中坐标，不含历史，共用孔径仍联动。ZIP 只保留当前版本。


[English](Guide.md) · [Windows](Windows.md) · [Linux](Linux.md) · [项目主页](../README.zh-CN.md)

## 从支架开始

1. 等默认支架建模完成。它的外形是 96 × 56 × 64 mm。点孔内壁查看圆柱面，点左侧「底板通孔 1」定位建模特征。
2. 按 **Ctrl+K**，输入 `L型支架110*60*70，安装孔直径8`，点「预览指令」。核对板厚和孔距。需要调整就点「返回修改」，确认后点「确认并建模」。
3. 点视图中的长度标签，输入 `11.5 cm`，点「应用并重建」。长度应变成 115 mm。再把宽度填成 `100 kg`，确认系统拦截了错误单位，点「还原」恢复当前版本的尺寸。
4. 点「检查」。比较解析、实体、STEP 和网格体积。网格以平面近似圆柱，STL 体积允许有小量偏差。绿色结果仅对应列明的几何检查。
5. 按 **Ctrl+Z** 回到上一版本，再按 **Ctrl+Y** 重做。也可以点「版本历史」中的任一项重新建模。从较早版本继续修改会替换它后面的重做分支。要同时保留两条路线，请先另存副本。
6. 按 **Ctrl+S**，选一个新的 `.forge` 文件。需要交付时按 **Ctrl+E**，选「核验交付包」。用 **Ctrl+O** 重新打开刚才保存的工程，查看当前版本能否重建。

![固定定位夹具与可编辑参数](images/fixture-zh.png)

## 可以直接试的指令

|用途|指令|
|---|---|
|新建开口外壳|`开口外壳 120×80×40 mm，壁厚 3 mm，孔径 4 mm`|
|新建带安装柱的外壳|`做一个带 4 个安装孔的外壳，柱外径 12 mm，柱高 10 mm`|
|新建夹具|`定位夹具，开口 60 mm，钳口厚度 16 mm`|
|修改当前支架|`把孔径改为 6 毫米`|
|在现有尺寸上增加|`宽度增加 5 毫米`|

指定新零件时以该类零件的默认值开始。只想改当前件，请只写要修改的字段。三段尺寸依次代表长、宽、高。参数框内无单位的数字按毫米解释。支持毫米、厘米、米、微米和英寸，可以输入 `1/4 in`。同一尺寸出现矛盾的赋值、未知词或错误单位会被拒绝。可以从「示例」插入指令，再逐项核对。

|零件|核对重点|
|---|---|
|L 形支架|两板共用板厚和孔距。通孔必须落在板内，并与折角留出间距。|
|开口外壳|壁厚也控制底板厚度。四个安装柱按孔中心边距定位，柱高从底板内侧算起。注意柱壁和柱到壳壁的间距。|
|定位夹具|两个固定钳口、六个孔。开口代表几何间隙，不模拟夹紧行程和夹紧力。|

## 视角与尺寸

拖动旋转，按住 Shift 拖动或用中键、右键拖动平移。滚轮缩放，双击适合窗口。视图获得焦点后可用 **F** 适合窗口、**I** 回到轴测、方向键旋转、**+ / −** 缩放。视角菜单提供高角度、前视、俯视和右视。尺寸开关控制三个外形标注。可在着色、带轮廓着色和线框之间切换。属性栏从模型数据读取尺寸，缩放不会改变尺寸。

## 保存和交付

|格式|内容|
|---|---|
|`.forge`|最多 64 个版本和当前版本位置。打开工程时也接受独立的版本化零件 JSON。|
|`.step`|当前实体，供 CAD 软件交换。参数编辑仍需保留原工程。|
|`.stl`|二进制三角网格。接收端请按毫米解释。|
|`.json` 回执|几何检查、间距、特征编号和摘要。与输入用的零件 JSON 用途不同。|
|`.zip`|包含 `design.forge`、`model.step`、`model.stl` 和 `receipt.json`。分享前请核对全部历史。|

可运行 `forge-cad check bracket.zip` 核对包内摘要。该命令不解压、不重建、不认证签发者，也不作安全鉴定。要复现形体，请从可信交付包把 `design.forge` 取到空目录，打开、核对尺寸后重新建模。STEP 头中的 1970 年时间戳是为了便于复现实验而固定的值。

## 常见问题

- **指令被拒**　先用示例。把鼠标停在参数框上可看单项范围，多参数组合仍要满足孔距、板厚、间隙等约束。
- **等待过久**　首次加载几何库会花些时间。可点「取消」检查上次有效模型，再点「重试」。独立建模进程的任务上限为 150 秒，超时或崩溃时保留上一版本。
- **文件写入失败**　换到可写的本地目录并使用新文件名，成功前保持窗口打开。图形界面覆盖前会询问，命令行拒绝覆盖。
- **实验工作台提示自动恢复暂停**　用保存和「另存上一代…」将两份工程分别保存到恢复目录之外的不同新文件。核对两份历史后重启。换版前请先完成[恢复步骤](RecoveryGuard.md)。RC12 和原 dev16 安装包都无法处理待恢复记录。
- **未恢复上次工程**　检查是否有另一个实例、是否为隐私会话、是否换了便携目录。正常启动会依次尝试最近两份有效快照。遇到中断记录或快照损坏会提示核对。详见[本机数据](Privacy.md)。
- **界面空白或缺字**　先核验安装文件。Linux 需有对应 Qt 平台库和中文字库，例如 Noto Sans CJK。命令行建模无需桌面。无桌面时可运行 `QT_QPA_PLATFORM=offscreen forge-cad gui --self-test` 做隐私自检。

更多实测和适用范围见[验收记录](Verification.md)。报告问题时可附版本、系统、出错步骤和最小合成样件，避免附私人文件和原始任务记录。
