# Forge · F19.6 · 保全与分发核验 / History and distribution check

本分支只增加验收程序。固定产品为 [446c188](https://github.com/Zeruik/Forge-CAD/tree/446c188f61e2c1e48c70b7623aef4035f17db3dd)（0.2.0.dev16，未签名），原版为 [RC12](https://github.com/Zeruik/Forge-CAD/releases/tag/v0.2.0rc12)（ae07f4d）。两版均按 [现有许可](../LICENSE) 评估。本页没有发布安装器，也没有改变任一软件版本。

This QA branch adds probes only. Its unsigned product is [446c188](https://github.com/Zeruik/Forge-CAD/tree/446c188f61e2c1e48c70b7623aef4035f17db3dd) (0.2.0.dev16). The baseline is the published [RC12](https://github.com/Zeruik/Forge-CAD/releases/tag/v0.2.0rc12) (ae07f4d). The existing [evaluation license](../LICENSE) applies. No installation artifacts are published here.

## 换版本前 / Before switching

1. 在旧工作台中将普通工程另存为新的 `.forge`，在特征编辑器中另存完整历史 `.json`。分别在原版重开核对撤销和重做列表后，关闭旧版。用不同目录保存每一代副本。普通保存允许经确认覆盖，默认选「否」。特征另存要求新文件名。
2. 新版本装入独立目录。先在副本上改参数，取消预览核查原值，再确认、撤销、重做并另存。仅打开副本不能替代显式备份。RC12 打开特征副本会更新本版恢复槽，开发候选不会。
3. 普通工作台在同一配置目录共用 `session.forge` 和 `previous.forge`。特征恢复按 v13 和 v16 分开。不要依靠普通自动恢复文件隔离版本。两版在遇到未来的未知普通记录时均可能用前一代覆盖当前文件，发生恢复写入失败也可能直接退出。先保存独立副本，验证可读后再退出或切换。不要在仅有的工程上试验。
4. 仍为 v13 的编辑结果可交回 RC12。只要重做分支含双槽，完整历史仍为 v16，即使当前画面只有一道竖槽。RC12 会拒绝它。回退要用另存的 v13 工程。特征导出 ZIP 只含活动设计，普通工程 ZIP 中的 `design.forge` 则含该工程的时间线。STEP、STL 都不保存可编辑历史。

1. In the old installation save a new `.forge` for an ordinary project and a full `.json` for feature history. Reopen each in its original editor and check the undo and redo rows. Close that version and keep separate copies by version. Ordinary Save offers replacement with No selected. Feature Save As requires a new name.
2. Install into another directory. Edit a copy, cancel the preview, then commit, undo, redo and save under a new name. Opening a copy alone creates no backup. RC12 rotates its own feature slots on open. The candidate leaves them alone until editing.
3. In one profile, ordinary versions share `session.forge` and `previous.forge`. The v13 and v16 feature slots are separate. An unsupported future ordinary snapshot can be overwritten by fallback in either version. A failed recovery write can also leave an edit without a close warning. Save separately and verify the file before closing. Use disposable copies only.
4. RC12 accepts the edited v13 project. A v16 row retained in redo still requires the newer editor. Use the earlier v13 file to roll back. A feature ZIP contains only the active design. The ordinary project's ZIP includes its timeline in `design.forge`. Neither STEP nor STL carries editable history.

## 合成场景 / Synthetic cases

| 工程 / Design | 原版 / RC12 | 候选 / Candidate | 反例 / Control |
|---|---|---|---|
| 普通角板 / Angle sample | 旧 JSON，长度 96 → 104 mm，厚 6，孔距公式算出 60 → 68 / Legacy JSON, length 96 → 104, thickness 6, derived pitch 60 → 68 | 长 120，厚 7，孔距 82，四行历史 / Length 120, thickness 7, pitch 82, four revisions | 孔距改成 80，体积不变 / Pitch 80 with unchanged volume |
| 理线托盘 / Cable tray | 200 × 150 × 24 mm，右偏距 24，竖槽深 6 / Right inset 24, vertical slot depth 6 | 长 212，深 8 的 v13 单槽，再联动镜像 ±52°、R4、总长 54 的 v16 双槽 / Length 212, depth 8 single v13, then two mirrored v16 slots ±52°, R4, length 54 | 内偏改成 22，两槽等体积外移 / Inset 22 moves both outward with unchanged volume |

普通孔距为 `length - 2 * thickness - 3 * hole`。支架体积为 `L t (56 + 64 − t) − 4 π 4² t`。托盘体积为 `24 (150 L − 34 × 12 − 225 π) − 184 × 56 × 20 − n d (46 × 8 + 16 π)`，n 代表槽数，d 代表深度。单位均为 mm 和 mm³。仅用于软件核验。

The pitch is `length - 2 * thickness - 3 * hole`. The two volume formulas above use L for length, t for thickness, d for slot depth and n for slot count. All dimensions are in mm and volumes in mm³. These non-functional models exercise software only.

## 如何复核 / Reproduce

在有 CPython 3.12 x86-64、glibc ≥ 2.34、Qt 系统库的独立 Linux 常规用户环境，从全新验收检出根目录运行以下命令。预先下载依赖和原版需要网络。校验阶段只使用本地文件。脚本不会复用已有输出目录。

Run from a fresh checkout of this QA branch on a disposable non-root Linux host with CPython 3.12 x86-64, glibc ≥ 2.34 and the Qt system libraries. Fetching locked inputs and the original RC12 package requires a connection. The installation and editing checks use the prepared files. A pre-existing output directory stops the run.

```sh
python3 -I -B -m pip --isolated download --only-binary=:all: --require-hashes --no-deps --dest wheelhouse --index-url https://pypi.org/simple -r requirements.lock
python3 -I -B -S tools/distribution_probe.py --independent-linux
(cd '.work/fg-history/设计 cases' && python3 -I -B -S ../../../tools/distribution_geometry.py)
```

现有只读工作流也能从 `verify/history-distribution` 手工触发。测试以两个独立索引从同一 Git 对象库检出 239 个产品文件，核对文件字节与整树 `69e7197615994541b85d5b9f0b44800baed37ed6`。分别使用干净路径和新进程构建，比对 wheel、tar 和适用的 Windows 文件。Windows 要求 [已锁定的编译器](Verification.md)。系统开发编译器不提供同样保证。每个平台的两次构建共用同一主机和工具链。以日志中的实际 SHA-256 为准。

The existing read-only workflow can also be manually dispatched on `verify/history-distribution`. Two fresh Git indices materialize the 239 product files from the same object store. Each checkout is checked against the tree ID above and the corresponding blob bytes. Builds run in different directories and processes on the same host and toolchain. Compare the wheels, Linux archives and applicable Windows artifacts. Windows reproducibility requires the [pinned compiler](Verification.md). The ordinary Framework developer build has different guarantees. Use actual logged SHA-256 values.

- 仅 Linux 子进程树在可用时经系统 libseccomp 拒绝新建 IPv4/IPv6 套接字，安装前、安装后及卸载后均实测。Windows 只要求显式离线缓存。两者均不证明物理断网。依赖缺失、损坏、占用目标、交叉卸载应拒绝。保留独立工程和安装目录内额外写入的合成文件。
- The Linux process tree denies new IPv4/IPv6 sockets with the host's libseccomp when available and tests denial before, during and after installation. Windows uses the explicit cache option only. Physical disconnection is outside scope. Missing and corrupted caches, occupied targets and cross-version removal must fail. Separate files and a synthetic project beside each installation must survive removal.
- Qt 使用 QTest 驱动实际控件和 Qt 文件对话框。日志标明 windows、Xvfb 下的 xcb 或 offscreen。均无实体显示器验收。STEP 内置回读共用 OCCT。外部校验工具只用标准库检查这两类线段、圆弧、平面和柱面构成的实体，按有向边和散度定理计算体积，并检查三角网格连通性、方向、孔环和槽底切线。不能用于任意 STEP 文件。
- Qt uses QTest with actual widgets and Qt file dialogs. Logs identify windows, xcb under Xvfb or offscreen. None proves physical display use. Forge's internal STEP readback shares OCCT with the writer. The separate standard-library checker walks face boundaries and integrates volume for only the line/arc, plane/cylinder subset used here. It also checks mesh connectivity, winding, bore rims and slot-floor tangents. It is not a general STEP reader.

TechABJ · zeruik@qq.com
