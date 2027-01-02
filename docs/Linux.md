# Forge 0.2.0.dev18+f1912.2 · Linux

**Unreleased Linux x86-64 build / Linux x86-64 开发构建** · `Forge-0.2.0.dev18+f1912.2-Linux-x86_64.tar.gz`

[CI for 01ce819](https://github.com/Zeruik/Forge-CAD/actions/runs/53174734639) tested a separate installation prefix and rollback to 0.1.0 on Ubuntu 24.04. No archive was retained. Use a trusted local build. 此次 CI 验证了独立目录安装及回退至 0.1.0，未留存压缩包。请使用可信本地构建。

**Recovery / 恢复** · F1912 uses project-v2-f1912-s1 and features.v16.f1912-s1. Close all writers first. Save DEV17 ordinary projects from their original editor. For feature history use gui --feature-copies → DEV17 and save each valid slot including pending to separate JSON files. No automatic migration.

请先关闭其他写入会话。DEV17 普通工程请在原版另存。组合历史通过 gui --feature-copies 选 DEV17，逐份另存有效档，含待处理档。无自动迁移。安装目录不同的兼容版本仍可能共用恢复档。

**[Before changing versions](Switching.md)** · Save each ordinary history to a new .forge file. RC12 and dev16 share older recovery. Open the copy privately before retiring either installation.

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


TechABJ · [zeruik@qq.com](mailto:zeruik@qq.com) · [English](#english)

## 中文

适用于 Linux x86-64、CPython 3.12、glibc 2.34 及以上。请用普通账号操作，安装器不调用 sudo，不改系统 Python、PATH 或文件关联。目标目录需要允许执行程序，建议为安装副本预留 1 GiB，另留约 160 MiB 存放依赖包。图形界面还需要可用的桌面会话和系统动态库，详见 [Qt 的 Linux 运行要求](https://doc.qt.io/qt-6/linux-requirements.html)。

### 1. 核对发行包并准备依赖

先将 Linux 压缩包的 SHA-256 与该次构建的可信记录核对，解压至全新目录，在包含 `install.py` 的目录中操作。此版未签名。包内的 `SHA256SUMS` 能发现文件损坏，不能单独证明发布人身份。保持 `install.py`、`requirements.lock`、`forge_cad-0.2.0.dev18+f1912.2-py3-none-any.whl` 和 `SHA256SUMS` 同目录、原样不动。只使用随附的 Forge wheel。

```sh
sha256sum --check SHA256SUMS
```

**仅以下下载步骤需要联网。** 可以在另一台相同平台、装有 pip 的 Linux 电脑执行，再将整个 `wheelhouse` 目录复制到离线电脑。四个依赖均使用锁文件限定的版本与 SHA-256。命令只下载二进制 wheel，所有传递依赖都在锁内。参见 [pip download](https://pip.pypa.io/en/stable/cli/pip_download/) 和 [pip 配置隔离](https://pip.pypa.io/en/stable/topics/configuration/)。

```sh
PIP_CONFIG_FILE=/dev/null python3.12 -I -m pip --isolated --disable-pip-version-check --no-cache-dir \
  download --index-url https://pypi.org/simple --require-hashes --only-binary=:all: \
  --no-deps --dest ./wheelhouse --requirement requirements.lock
```

### 2. 离线安装并启动

以下示例把程序装入尚不存在的自选目录。`check` 检查五个归档的摘要、包名、版本、平台和文件清单。`install` 再按 [wheel 的 RECORD 规范](https://packaging.python.org/en/latest/specifications/binary-distribution-format/) 回读解包文件，通过后发布安装目录。离线电脑上的安装器只需要 Python 标准库。省略 `--wheelhouse` 时，它从脚本旁的 `wheelhouse` 读取。

```sh
prefix="$HOME/Apps/Forge 0.2.0.dev18+f1912.2"
python3.12 -I -B install.py check --wheelhouse ./wheelhouse
python3.12 -I -B install.py install --prefix "$prefix" --wheelhouse ./wheelhouse
python3.12 -I -B "$prefix/manage.py" verify
"$prefix/bin/forge-cad" --version
"$prefix/bin/forge-cad" plan "支架 长度 110 mm"
"$prefix/bin/forge-cad" gui --language zh
```

省略 `--prefix` 时，默认目录是 `${XDG_DATA_HOME:-$HOME/.local/share}/forge-cad/versions/0.2.0.dev18+f1912.2`。应用菜单和登录自启默认均关闭。需要其中一项时，在**首次** `install` 命令后追加 `--menu` 或 `--autostart`。两者可单独选择。带桌面选项的安装路径请避开 `%` 和 `=`。没有图形桌面时可以用 `--version`、`plan` 和 `build`。`plan` 只提出参数方案，实际实体和导出还需 `build` 或图形界面的建模操作。

### 3. 核验、回退和卸载

升级时另选空闲路径，旧版保留。先关闭旧实例，在新版本中用 `gui --private` 和工程副本试用。回退时关闭新版，直接运行旧版的 `bin/forge-cad`。程序版本可并存，不同版本可能共用 Qt 会话数据。升级前另存重要工程，程序回退不会逆转已保存的文件。

关闭待卸载副本，使用安装时的用户和 XDG 环境。`manage.py` 会定位自己所属的副本，无需保留下载目录。也可以使用原版 `install.py verify --prefix "$prefix"` 或 `install.py uninstall --prefix "$prefix"`，均通过 `python3.12 -I -B` 运行。

```sh
python3.12 -I -B "$prefix/manage.py" verify
python3.12 -I -B "$prefix/manage.py" uninstall
```

- 注册信息绑定安装脚本、版本和目录。校验能报告已改动或缺失的文件。若清单与注册摘要不符，先确认使用了原来的脚本、目录和 XDG 设置。不要手工放宽校验。
- 卸载只移除清单中内容和权限未变的文件及相应空目录。改过的库或快捷方式、未登记内容、用户工程、恢复记录和下载的 wheel 均保留。程序目录中如仍有文件，请自行检查后另选新路径重装。
- 缺包、摘要错误、目标已存在时停止安装。不要用新文件覆盖旧目录。普通取消会清理暂存内容。若断电或强制终止留下临时目录或登记项，请先核对其归属，再选择新目录重试。

## English

Forge targets Linux x86-64 with CPython 3.12 and glibc 2.34 or later. Run as an ordinary user. No sudo, changes to system Python, PATH edits or file associations are required. Allow 1 GiB for a copy on an executable filesystem plus approximately 160 MiB for downloaded wheels. The GUI requires a working desktop session and shared libraries. See [Qt's Linux runtime requirements](https://doc.qt.io/qt-6/linux-requirements.html).

### 1. Verify the release and prepare the wheels

Check the SHA-256 of the Linux archive against a trusted record for that exact build before unpacking it into a fresh directory. This build is unsigned. An internal checksum list alone cannot authenticate the publisher. Work in the extracted directory containing `install.py`. Keep the original script, `requirements.lock`, `forge_cad-0.2.0.dev18+f1912.2-py3-none-any.whl` and `SHA256SUMS` together. Use the bundled Forge wheel.

```sh
sha256sum --check SHA256SUMS
```

**Only the following download needs a network connection.** Run it on a matching Linux system with pip, then transfer the complete `wheelhouse` to the offline system. All four dependencies, including indirect dependencies, are in the lock. The command accepts only wheels with matching hashes. See [pip download](https://pip.pypa.io/en/stable/cli/pip_download/) and [pip configuration](https://pip.pypa.io/en/stable/topics/configuration/).

```sh
PIP_CONFIG_FILE=/dev/null python3.12 -I -m pip --isolated --disable-pip-version-check --no-cache-dir \
  download --index-url https://pypi.org/simple --require-hashes --only-binary=:all: \
  --no-deps --dest ./wheelhouse --requirement requirements.lock
```

### 2. Install offline and launch

Use an unused destination. `check` verifies archive hashes, names, versions, platform tags and file lists. `install` also reads back extracted bytes against the [wheel RECORD format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/) before publishing the new directory. The installer itself uses the Python standard library. Its default wheelhouse is beside the script.

```sh
prefix="$HOME/Apps/Forge 0.2.0.dev18+f1912.2"
python3.12 -I -B install.py check --wheelhouse ./wheelhouse
python3.12 -I -B install.py install --prefix "$prefix" --wheelhouse ./wheelhouse
python3.12 -I -B "$prefix/manage.py" verify
"$prefix/bin/forge-cad" --version
"$prefix/bin/forge-cad" plan "bracket length 110 mm"
"$prefix/bin/forge-cad" gui --language en
```

Without `--prefix`, installation uses `${XDG_DATA_HOME:-$HOME/.local/share}/forge-cad/versions/0.2.0.dev18+f1912.2`. The application menu and login autostart are both off by default. Add `--menu` or `--autostart` to the initial `install` command to opt into either or both. Avoid `%` and `=` in paths when requesting desktop entries. Without a desktop, use `--version`, `plan` and `build`. A plan proposes parameters. Use `build` or the workbench to produce geometry.

### 3. Verify, roll back and uninstall

Use a new prefix for each upgrade. Close the old instance, try the new one with `gui --private` and a copy of your project, and keep the previous launcher until satisfied. For rollback, close the new version and use the old `bin/forge-cad`. Parallel copies can share Qt session data. Rolling back the program leaves saved files as they are.

Close the selected copy first. Keep the installation user's original XDG settings. Its own `manage.py` infers the prefix and works without the downloaded release. Alternatively, run the original installer with `python3.12 -I -B install.py verify --prefix "$prefix"` or the corresponding `uninstall` command.

```sh
python3.12 -I -B "$prefix/manage.py" verify
python3.12 -I -B "$prefix/manage.py" uninstall
```

- Each registration is bound to the installer, version and destination. Verification reports changed or missing entries. If the manifest and registration disagree, check the original script and XDG locations before trying again.
- Removal only targets registered files with unchanged content and permissions and their empty directories. Changed libraries, edited shortcuts, unregistered content, projects, session recovery and the downloaded wheels remain. Review leftovers and use a fresh path for a new install.
- Existing targets, missing wheels and hash mismatches stop installation. Normal cancellation cleans the staging area. A power loss or forced termination can leave staging files or registrations. Check their ownership and retry with a fresh prefix.

## 路径与可复核范围 / Paths and test scope

| 用途 / Purpose | 位置 / Location |
| --- | --- |
| 程序与第三方库 / Program and libraries | `<prefix>/packages/` |
| 启动及维护 / Launch and maintenance | `<prefix>/bin/forge-cad`, `<prefix>/manage.py` |
| 文件清单 / Manifest | `<prefix>/.forge-install.json` |
| 登记摘要 / Registration digest | `${XDG_STATE_HOME:-$HOME/.local/state}/forge-cad/installations/` |
| 可选菜单 / Optional menu | `${XDG_DATA_HOME:-$HOME/.local/share}/applications/` |
| 可选自启 / Optional autostart | `${XDG_CONFIG_HOME:-$HOME/.config}/autostart/` |
| 桌面会话 / Desktop session | [Qt AppLocalDataLocation](https://doc.qt.io/qt-6/qstandardpaths.html) · TechABJ / Forge |

采用 [XDG 基础目录](https://specifications.freedesktop.org/basedir/latest/)、[桌面入口](https://specifications.freedesktop.org/desktop-entry/latest/exec-variables.html)和[登录自启](https://specifications.freedesktop.org/autostart/latest/)约定。These links describe XDG directories, desktop entry quoting and autostart. Relative XDG values fall back to the defaults.

源码目录中的轻量回归使用真实应用 wheel 和只含元数据的测试依赖，覆盖命令行启动、异常回退、桌面文件生成和卸载保留。图形会话、真实自启、原生库和实体建模需另行实测。

From a source checkout, run the following lightweight regression. It uses the actual application wheel with metadata-only dependency fixtures. It tests CLI startup, failed installation recovery, desktop file creation and safe removal. Native CAD, actual desktop login, X11 and Wayland sessions require separate acceptance.

```sh
python3.12 -I -B -S tests/test_linux_install.py -v
```

### Empty cache · 空缓存

If offline preflight reports missing wheels, copy all listed filenames from the locked Linux wheelhouse and repeat the check. The installer does not fetch packages or run a global installation.

离线预检列出缺失文件时，请从按锁文件准备的 Linux 缓存中补齐全部所列文件，再执行检查。安装器不会联网补包或全局安装。
