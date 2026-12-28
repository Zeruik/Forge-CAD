# Forge 0.1.0 · Verification / 验收记录

[Measured values and file digests / 实测数据与文件摘要](verification.json) · [Rendering / 视口](Rendering.md) · [Privacy / 隐私](Privacy.md)

All models were synthetic. Times below were measured on one shared Windows 11 x64 laptop and its Ubuntu 24.04.5 x86-64 WSL2 guest. They include scheduling variation. No physical device, structural simulation or operator productivity study was involved.

全部零件均为合成样例。以下是同一台 Windows 11 x64 工作本及其 Ubuntu 24.04.5 x86-64 WSL2 虚拟环境上的实测，受主机负载影响。未进行实机、结构仿真或人工生产率试验。

## Geometry / 几何

Each accepted build requires one valid closed solid. Check the analytic and measured volume (relative 1e−8 or absolute 1e−6 mm³), bounds (1e−5 mm), bore geometry and material probes. Repeat after STEP readback. The binary STL must be connected, consistently oriented and closed, within 0.05% by volume and 0.0101 mm by bounds. These are software comparison thresholds, without implications for machining tolerances.

每次重建均要求单个闭合有效实体。校核解析和实测体积、包围盒、孔段及材料采样点，STEP 回读后再核对。二进制 STL 须连通、闭合且方向一致。上列限差只用于软件比对，不代表加工精度。Windows 25 次扫描中 STL 最大相对体积偏差 0.034032%，最大包围盒偏差约 0.0000071 mm。

An independent Windows Gmsh 5.0.0 process reopened the actual STEP and STL files. Its STEP importer also uses OCCT. It found one solid per sample. The STL comparison recomputed signed volume and required two uses per undirected edge. / 独立 Gmsh 进程回读实际文件。STEP 仍依赖 OCCT，属于跨工具核验。每个样件读出一个实体，网格重算有向体积并核对每条无向边出现两次。

|Default / 默认件|STEP mm³|STL mm³|Facets / 面片|
|---|---:|---:|---:|
|Bracket / 支架|64457.628421|64458.753132|1380|
|Enclosure / 外壳|75738.442149|75734.833981|2732|
|Fixture / 夹具|160187.557911|160191.828114|2084|

Six Windows/Linux pairs (three defaults and three edits) matched on STEP bytes, vertex sets, oriented boundaries of axis-aligned planar regions, remaining oriented triangles and recomputed volume. Only three STL pairs matched byte for byte. One reordered records and two triangulated planar faces differently. Use the strict comparison when file identity matters. The comparison cannot establish arbitrary solid equivalence.

两端三组默认和三组修改件的 STEP 字节、顶点集合、轴向平面有向边界、其余有向三角形与重算体积一致。只有三组 STL 字节完全一致，一组记录顺序不同，两组平面细分不同。严格模式用于逐字节比较。该工具不能证明任意实体等价。

## Desktop workflow / 工作流

Qt 6.12.1 offscreen at 1360 × 850. Four paired runs per part on each OS, alternating the first route. Times are median milliseconds from the first valid edit click through rebuild, export, disk read and ZIP verification. Each direct edit replaced three fields. Each request required review and approval. Negative tests, reopening and undo were checked separately. Both systems completed 24/24 attempts, each with invalid-unit rejection, recovery, save, reopen and undo. Within each system the 12 pairs produced identical project, STEP, STL, receipt and ZIP bytes.

每个系统、每种样件各做四组交替测试。表中为有效编辑首次点击到 ZIP 落盘读回的中位毫秒数。手工路径改三个参数，指令路径输入一句并审批。每端 24 次均通过，另测错误单位拦截、恢复、重开和撤销。同一系统内 12 组工程、STEP、STL、回执、ZIP 逐字节一致。自动事件不含真人阅读和打字时间，未与外部商业 CAD 进行人工效率对比。

|Part / 零件|Windows fields / 手改|Windows rules / 指令|Linux fields / 手改|Linux rules / 指令|
|---|---:|---:|---:|---:|
|Bracket / 支架|266.170|258.378|440.894|449.029|
|Enclosure / 外壳|472.733|437.155|563.106|583.562|
|Fixture / 夹具|361.360|368.015|549.567|618.043|

Import to first verified repaint was 3.755 s on Windows and 6.240 s on Linux in these runs. A separate loaded Windows run took over 36 s. UI and worker lifetime peaks were 123.75 / 218.00 MiB and 120.25 / 266.95 MiB respectively. Do not sum independent peaks. / 这两轮从导入到首件绘制分别为 3.755 和 6.240 秒。高负载时另一次 Windows 测试超过 36 秒。界面与建模进程的峰值分别独立记录，不可相加当作同时占用。

## Platform coverage / 平台边界

- Windows 11 x64 · Standard user, clean non-system volume, portable and regular installs, offline cache, HTTPS download, 90-character path, Chinese and spaces, missing/truncated packages, occupied target, hidden WinForms controls at 125%, cancel/retry, verification, modified file retention, forged manifest refusal and removal. Qt tests used programmatic user input. / 非管理员进程实测安装、取消、重启、拒绝篡改及保留改动文件。未改变主机默认程序、桌面或自启设置。
- Linux · WSL2 under a non-root account, isolated XDG folders, real installed launcher, 3,081 registered files verified, user project retained after removal. X11 ran on Xvfb with local XCB libraries and Noto CJK. Wayland ran a hidden self-test only. The offscreen workflow also ran in a network namespace with only loopback. / 独立 Linux 用户环境实测安装、启动、卸载、虚拟 X11 交互及独立网络命名空间离线操作。Wayland 仅测隐藏窗口自检。
- Recovery · Both OSes exercised abrupt application termination, restart, a concurrent private window, corrupt snapshot fallback, cancelling and approving local history removal, and reopening saved work. The first interruption left uncommitted files. After correcting worker cleanup the repeated interrupted run left no geometry in scratch. / 两端均测中断重启、并发隐私窗口、损坏快照回退与清理确认。首次中断发现残留，修复后复测未遗留临时模型。
- Pending / 待验 · Windows 10, Windows ARM64, bare-metal Ubuntu, Debian, Fedora, domestic Linux distributions, Linux ARM64, full Wayland interaction, system reboot, hardware GPU matrices, VRAM and power. Desktop registration and foreign software compatibility require separate isolated testing. No general hardware qualification.

## Repeat / 复验

From the tagged source with locked dependencies, use fresh output directories. / 在对应源码根目录使用已锁定依赖和新的输出目录。

```sh
python -B -m unittest discover -v
python -B -m tests.test_kernel --sweep
python -B tools/acceptance.py --out out/ui --faults --lang zh
python -B tools/recovery_acceptance.py --out out/restart
python -B tools/workflow_bench.py --out out/bench --repeats 4
python -B tools/viewport_bench.py --generate --dpr 1
python -I -B -S tools/compare_exports.py out/ui/bracket.zip out/ui/bracket.zip --strict
```

For a cross-system check replace the second path with the other system's export. For Windows setup tests use a fresh directory and the five files described in [Windows](Windows.md). The coexistence test uses a synthetic foreign folder and two copies of the same new release to exercise order and rollback. It never runs an older product or edits real protocols. / 跨系统核对请把第二个路径换为另一端的导出。共存测试使用模拟旧产品目录及本版的两份真实安装副本，核对安装顺序与平行回退，未运行旧产品或更改真实协议。

```powershell
python -I -B tools/windows_tree.py dist/packages
python -I -B tools/windows_acceptance.py --out out/lifecycle --cache dist/packages
python -I -B tools/coexist.py dist/Forge-0.1.0-Setup-x64.exe dist/packages out/coexist
```

Build with CPython 3.12. The release compiler archive is [Microsoft.Net.Compilers.Toolset 4.14.0](https://www.nuget.org/packages/Microsoft.Net.Compilers.Toolset/4.14.0). The Windows builder checks its pinned SHA-256. Without it the local Framework compiler produces a development build. / 使用 CPython 3.12 构建。正式安装器构建使用锁定的微软编译器归档，默认系统编译器仅用于开发。

```sh
python -I -B packaging/forge_build.py
python -I -B tools/linux_build.py
python -I -B tools/windows_build.py --compiler-archive compiler.nupkg
```

## Coexistence / 共存

The Windows installer uses the stable product key TechABJ.ForgeCAD. An isolated synthetic 3.1.0 folder, simulated protocol and uninstall records, update source and project were unchanged after both installation orders. Existing targets were refused (3), foreign removal was refused (4), a second candidate was installed and removed, and the first copy restarted successfully. The installed product and test runner used the same release. No real legacy installation or OS registration was inspected.

新版独立标识 TechABJ.ForgeCAD。实测两种安装顺序，模拟旧程序、项目、更新源、协议和卸载记录均未改变。占用目录返回 3，拒绝卸载外部程序返回 4。并行安装并卸载候选后原副本成功重启。同版双副本测试尚不能说明不同发行版本间迁移或真实旧程序兼容性。
