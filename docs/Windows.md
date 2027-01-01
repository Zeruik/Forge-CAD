> **0.2.0.dev18+f1912.2** is a Linux candidate. No corresponding Windows installer has been validated. Do not rename a previous setup executable or use it to overwrite an existing installation.
>
> **0.2.0.dev18+f1912.2** 是 Linux 候选，尚未验证对应的 Windows 安装器。不要改名复用旧安装包，也不要覆盖已有安装。

> Historical Windows instructions only. No Windows build in this Linux candidate. 仅供查阅历史 Windows 说明，本候选仅构建 Linux 包。

# Windows · Forge 0.2.0.dev17+f198.2

**[Before changing versions](Switching.md)** · Save each ordinary history to a new .forge file. RC12 and dev16 share older recovery. Open the copy privately before retiring either installation.

**[换版前另存](Switching.md)** · RC12 与 dev16 共用旧的普通工程恢复目录。请逐一另存到新的 .forge 文件，再用旧版隐私会话核对。

The Windows procedure is a test plan for this candidate. No native Windows installer was validated here. / 本候选的 Windows 步骤仅为验收计划，尚未在原生 Windows 核验安装包。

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


[English](#english) · [中文指南](Guide.zh-CN.md) · [Linux](Linux.md)

## 中文

适用目标为 Windows x64 和 .NET Framework 4.8。已在 Windows 11 非管理员进程和非系统盘实测。Windows 10 与 ARM64 仍待单独核验。无需系统 Python，无需改注册表安全设置、全局 PATH 或安装显卡驱动。

### 安装与卸载

![简体中文安装向导，目录框已清空](images/setup-zh.png)

1. 使用本地受信任的候选构建及其校验清单，核对 `Forge-0.2.0.dev17+f198.2-Setup-x64.exe` 和 `SHA256SUMS`。在该目录执行 `Get-FileHash -Algorithm SHA256 .\Forge-0.2.0.dev17+f198.2-Setup-x64.exe`，逐字核对完整摘要。**程序未签名**。摘要可发现文件变化，不能单独证明来源。不要关闭系统保护。如果组织策略要求签名，请停止安装。
2. 启动安装器，选择尚不存在的本地目录。可以选非系统盘，支持中文和空格。此版将完整目标路径限制为 100 字符，避免运行库子目录超出系统限制。给程序和暂存留出至少 1 GiB。安装器把五个经过锁定的原始发行文件下载到本机并校验，合计约 145 MB。
3. 便携模式将会话数据留在安装目录的 `user-data`，关闭 Windows 集成。普通模式的恢复数据位于当前用户的本机应用数据目录下 `TechABJ\ForgeCAD`。程序由 `app`、`packages` 和 `runtime` 分开保存。选择的工程保存位置与程序无关。请将正式工程另存到个人工程目录。
4. 桌面、开始菜单、登录时启动和添加到 .forge 打开方式均为可选项，默认关闭。只作用于当前用户，不抢占默认打开程序。请保留这份安装器，可重新运行原安装器，在「管理已有版本或卸载」中选择原目录，核验安装、修改选项或卸载。
5. 启动 `Forge.exe`。使用 `--zh` 或 `--en` 指定语言，`--private` 关闭恢复和任务记录。也可将一个受信任的绝对路径 `.forge` 文件传给启动器。
6. 卸载前关闭该版本。默认仅删除清单登记且内容未改变的文件。工程、额外文件、改过的文件和恢复数据会保留。只有在维护界面明确勾选清理并确认后才会额外清除恢复快照和任务记录。普通安装之间可能共用记录。

### 离线部署

在一台联网机器上使用已核实的同版本源码和 Python 3.12，在仓库根运行以下命令。把整个 `packages` 目录和同版本安装器一起复制到离线电脑。离线安装无需预装 Python。

```powershell
python -I -B tools/cache_runtime.py dist/packages
python -I -B tools/cache_runtime.py dist/packages --verify
```

勾选「离线安装」。目录必须包含锁文件 `packaging/windows/runtime.lock.json` 指定的五个原始文件，保留各自的许可和文件名。不要解压或混用 Linux wheel。仅在符合上游许可时再分发依赖。

### 升级和故障处理

当前采用手动校验、并行安装。升级前保存工程副本，保留旧版。将新版本装进新目录，用隐私模式打开副本。核验重建、导出和回读。失败时保留原版和原工程，关闭新版后再运行旧版。程序回退不会改写已保存的工程。只从[正式发行渠道](https://github.com/Zeruik/Forge-CAD/releases)手动检查新版本。当前没有后台更新服务或自动脚本。

网络失败可重试或改用离线安装。校验失败请重新获取损坏的文件。如果显示等待 Windows 释放文件，请等安装完成或用「取消」。若最终失败，请核对权限和空间，换用新路径。强制断电可能留下独立暂存目录。不要依据名称批量删除任何目录。短暂文件占用可能影响卸载，关闭程序后再核验。详见[恢复与隐私](Privacy.md)。

## English

![Setup with the destination field cleared](images/setup-en.png)

Target Windows x64 with .NET Framework 4.8. The recorded host ran Windows 11 as a standard user on a secondary volume. Windows 10 and ARM64 are unverified. No system Python or graphics driver installation is required.

1. Use the locally built candidate `Forge-0.2.0.dev17+f198.2-Setup-x64.exe` and `SHA256SUMS`. Compare the full SHA-256 using `Get-FileHash -Algorithm SHA256 .\Forge-0.2.0.dev17+f198.2-Setup-x64.exe`. The program is **unsigned**. A digest detects changes, without establishing who published it. Respect system and organizational signing requirements.
2. Choose a fresh local directory of up to 100 characters. Non-system drives, spaces and Chinese names work in the recorded test. Allow at least 1 GiB for staging and installation. Setup verifies five pinned upstream archives, about 145 MB.
3. **Portable** stores recovery in `user-data` inside the chosen directory and disables desktop integration. Standard installs use `TechABJ\ForgeCAD` under the current user's local application data directory. Program, runtime and packages stay separate. Save your own projects in a separate folder.
4. Desktop shortcut, Start menu, sign-in launch and **Open With** for `.forge` are all off by default. They apply to the current user. Open With leaves the default handler alone. Keep and reopen the exact setup file and choose **Manage or uninstall** to verify, change these options or uninstall.
5. Launch `Forge.exe` with optional `--private`, `--en`, `--zh` or a trusted absolute `.forge` file name. The CLI lives in the installation under `runtime\python.exe -I -B -X utf8 -m forge`.
6. Close the app before uninstalling. Only unchanged registered files are removed. Unknown files, modified files, projects and recovery data remain. Removing recovery and task data requires a separate checkbox and confirmation in the maintenance form. Non-portable versions may share the same data.

**Offline** · On a connected computer with the matching source checkout and Python 3.12, run both PowerShell commands above. Copy the complete `packages` directory beside the matching setup executable and choose **Offline**. Use the five unchanged files in the Windows lock. The destination needs no Python installation. Keep upstream terms in mind before redistributing any dependency.

**Upgrade and rollback** · Save separate project copies. Install into a fresh directory. Open the copies privately and test a rebuild and exchange before retiring the old version. To roll back, close the new app and launch the old executable with an original project. Keep a backup of recovery data if needed. This version uses manual [release checks](https://github.com/Zeruik/Forge-CAD/releases). No background updater runs.

**Troubleshooting** · A missing or damaged archive needs a fresh download. Network errors can be retried offline. Temporary file holds may delay finalization. Wait for setup or use **Cancel**. If installation fails, check permissions and space, then retry with a fresh target. Abrupt power loss can leave a staging directory. Avoid wildcard cleanup.

### Scripted checks / 脚本核对

The following PowerShell example asks you to supply two absolute paths. Use an unused target. No system integration is applied in quiet mode. / 以下示例输入两个绝对路径，目标需为尚未使用的位置。静默模式不会创建系统集成。

```powershell
$target = Read-Host 'Fresh installation directory'
$cache = Read-Host 'Offline packages directory'
$setup = (Resolve-Path -LiteralPath .\Forge-0.2.0.dev17+f198.2-Setup-x64.exe).Path
$job = Start-Process -FilePath $setup -ArgumentList @('--quiet','--target',('"'+$target+'"'),'--offline',('"'+$cache+'"'),'--portable') -Wait -PassThru
$job.ExitCode
```

|Exit / 返回|Meaning / 含义|
|---|---|
|0|Complete / 成功|
|2, 3|Syntax error or unavailable destination / 参数错误或目标不合要求|
|4, 5, 6, 7|Integrity failure, missing package, network error or runtime check failure / 校验失败、缺包、网络或运行库异常|
|8, 11|Maintenance error or modified/missing registered files / 维护失败或发现改动和缺失|
|≥1000|Installation stage × 1000 plus the last three digits of the OS status / 阶段号乘 1000 加系统状态末三位|

Use `--verify <target>` on the matching setup for a read-only file check. `--remove <target>` uninstalls without a dialog and retains data. `Forge.exe --self-test` privately builds and paints a sample then exits. / 同版本安装器参数 `--verify <目标>` 仅核验安装清单。`--remove <目标>` 会直接卸载并保留用户数据。运行 `Forge.exe --self-test` 可在隐私会话中建模、绘制并退出。

### Cache recovery · 缓存恢复

Run the cache helper with **--verify** to list missing and mismatched files without downloading. Move damaged files aside yourself. On a connected machine, run the same command without **--verify**. It reuses checked files. A short transfer can resume within the same run. After a restart only fully verified archives are reused. The helper installs nothing globally.

使用 **--verify** 可离线列出所有缺失或不匹配的文件。先移走损坏文件，再在联网电脑上去掉 **--verify** 重试。同一次运行可尝试续传，重启后仅复用已完整校验的归档。工具不会全局安装软件。
