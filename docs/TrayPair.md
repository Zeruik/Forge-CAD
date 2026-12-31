# Two pencil recesses · 双槽文具托盘

> Historical experiment / 早期实验记录 · The limits below describe this tool at that stage. For the current development editor and full JSON workflow, see [Paired channels](Paired.md). 下文仅描述当时的实验工具，当前开发版操作与完整历史请参阅[双槽编辑](Paired.md)。

**Development experiment only.** Run from the repository root in the existing desktop environment. The installed editor still supports one round recess. The experiment uses its own top view, synthetic snapshots and low-level OCCT operations. It has no Forge project importer, autosave, production receipt or unattended recovery.

**仅开发原型。** 在已有桌面开发环境中从仓库根目录运行。正式编辑器仍限一条圆端槽。原型使用独立顶视图、合成快照和底层 OCCT 操作。未接入 Forge 工程导入、自动保存、正式收据或异常恢复。

![Qt offscreen after detaching the orange slot · 解除镜像后的 Qt 离屏预览](images/tray-pair.png)

## Reproduce · 复验

Use fresh output names. Save writes the named file once. Restart with another output to keep editing. Only open snapshots produced by this experiment.

使用新输出名称。另存只写一次，再编辑时换新输出文件。仅打开本实验产生的快照。

```sh
python -B -m tools.tray_bench first.tray.json
python -B -m tools.tray_bench second.tray.json --open first.tray.json
python -B -m tools.tray_bench tray-export --open second.tray.json --export
python -B -m tools.tray_pair tray-controls
python -B -S -m tools.tray_measure tray-controls
python -B -m unittest tests.test_tray_pair -v
```

1. Set the teal right inset to 100 and preview. The slots cross, so Keep stays disabled. Set width 216 and inset 52. Preview shows X 164 and 52. Cancel returns to 200 and 48.
2. Repeat the valid edit and keep. Uncheck mirror. Set orange left inset to 45 and keep. Undo and save the first snapshot. Reopen, redo and save the second. Export the second snapshot.
3. Expect centres (164,60) and (45,60) mm. The linked result at X 52 and detached result at X 45 have the same volume. Compare coordinates.

1. 青槽右侧内偏改为 100，预览时两槽交叉，禁止保留。改为托盘宽 216、内偏 52，预览显示 X 164 与 52。取消后回到宽 200、内偏 48。
2. 再次输入有效值并保留。取消镜像，橙槽左侧内偏改为 45，保留后撤销并另存首份快照。重开、重做、另存第二份，再从命令行导出。
3. 两槽中心应为 (164,60) 与 (45,60) mm。联动时 X 52 和拆分后 X 45 体积相同，须核对坐标。

## Graph contract · 图约定

The tray is W × 120 × 24 mm. The right edge drives pen X = W − inset. The only link allowed is pencil ← mirror(pen, tray.mid_x). Reflection gives X′ = W − X and θ′ = −θ measured left to right. Y, length, radius and depth follow the pen. A width change alone moves the right slot and the mirror axis. The reflected left slot stays at the same inset. Changing the right inset while linked drives both. Detaching materializes the current left-side reference and dimensions. It retains no dependency on the pen. Relinking explicitly replaces independent values on Keep. Cancel preserves the whole timeline.

托盘为 W × 120 × 24 mm。青槽 pen 的 X 由右边减内偏确定。只允许橙槽 pencil 引用 pen 与托盘中线。镜像后 X′ = W − X，从左到右读的角度 θ′ = −θ，Y、总长、半径和深度继承。只改板宽时右槽和中线移动，左槽内偏保持。联动时改右内偏会同时改变两槽。解除镜像将当前尺寸和左侧边引用写为独立驱动。重新勾选镜像并保留会明确替换独立值，取消保持原历史。

The bench edits W, the two insets and the link. The independent dimension case in code also changes Y, length, radius, depth and angle. Each end centre must clear all four walls by R + 1 mm. A proper crossing has zero spine distance. Otherwise minimize the four endpoint-to-segment distances, including parallel and collinear cases. Subtract both radii. Require a 1 mm web and floor. No automatic shifting. These are geometric rules only.

界面编辑 W、两侧内偏与联动。代码中的独立样例还改变 Y、长度、半径、深度和角度。两端心到四边均须至少 R + 1 mm。轴段内部交叉时距离为零，其余取四次端点至有限线段距离的最小值，覆盖平行和共线。扣除两半径后至少留 1 mm，底厚也至少 1 mm。冲突拒绝，不自动挪槽。仅为几何约定。

## Evidence and integration boundary · 验证与集成边界

The STL reader groups floor loops by connectivity, recovers the tangents and arc radii, then matches an unordered pair against independent dimensions. It assumes this tray and two long straight spans. Controls shift both slots by 3 mm or reverse one angle. Both retain analytic volume. STEP import via Gmsh shares the OCCT family. No general solver, arbitrary-face identity or physical validation.

STL 读取器按连通性区分同深槽底，恢复切线与圆弧半径，再与独立给出的两组尺寸无序匹配。只用于本托盘与两条长直段槽。两槽各平移 3 mm 或单槽反向都保持解析体积。Gmsh 的 STEP 导入同属 OCCT。未验证通用求解、任意实体面身份或物理安全。

Production currently reserves tie_channel, unpacks one tool in kernel._check_channel, reads the last operation in routing and features, and shares one channel datum in impact. Integration requires per-ID operations and datum lineage, a one-to-one STEP cap assignment with ambiguity rejection, per-slot STL matching, versioned history and an isolated recovery slot. Preserve separate original v8–v15 JSON files. Experiment JSON and exported geometry cannot replace them.

正式路径限定 tie_channel，内核只解包一刀，routing 和 features 从末项取槽，影响图共用一个槽基准。接入前需按 ID 建立操作和基准继承，STEP 四个端面必须一一匹配且歧义拒绝，按槽验 STL，另设历史版本和恢复槽。分开保留 v8–v15 原始完整 JSON。原型快照与几何导出均不能代替原件。
