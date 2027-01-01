# Feature editor · 组合特征

**Development only / 开发构建** · [Paired channels / 双槽编辑](Paired.md). Keep separate full JSON originals. 请分开保存各版本完整 JSON。下方 RC12 说明对应已发布版本。

## Compare finite dimension edits · 对比有限尺寸试改

The local candidate adds a read-only CLI for two native designs or full histories with active rectangular feature revisions v1–4. Keep your originals. Start with the supplied `examples/tray.features.json` and a second copy. In the editor you can select the array and replace a symmetric pitch with its current number in the second copy. Keep the preview and save the history to a new JSON file. In both designs, check the field names under `fields`. Save a separate UTF-8 file called `edits.json` with these contents.

本地候选可只读对比两份原生设计或完整历史。当前修订须为 v1–4 矩形板件。保留原件。例如打开 `examples/tray.features.json` 的副本，选中孔阵列，将一个等边距公式改成其当前数值。确认预览，另存完整历史到新文件。核对两边 `fields` 中的字段名，单独保存下列 UTF-8 文件 `edits.json`。

```json
{"format":"forge.edit-probes/1","cases":[
  {"id":"longer","set":{"length":"13 cm"}},
  {"id":"both","set":{"length":136,"width":"88 mm"}}
]}
```

```sh
forge-cad features probe examples/tray.features.json --against second.json --edits edits.json
```

Each case starts from the two original active revisions. All lengths in one case change together. Use 1–24 cases and 1–8 independent lengths per case, within 16 KiB. Use a unique ID matching `[a-z][a-z0-9_]{0,31}`. A number means mm. Use strings for units. Edit the inputs to a formula or wall reference. Attempts to replace a linked output, write the same driver twice, use an unknown field or skip an invalid redo revision stop the comparison. No file is written.

每组从双方原始当前修订重新开始，组内尺寸同时修改。文件上限 16 KiB，接受 1 至 24 组，每组 1 至 8 个独立长度。标识须唯一，符合 `[a-z][a-z0-9_]{0,31}`。数字按毫米解释，有单位时用字符串。请改公式或边距引用的独立输入。覆盖关联输出、重复写同一驱动量、未知字段或无效重做记录都会阻止试改。命令不写文件。

| Exit / 退出码 | Meaning / 含义 |
| --- | --- |
| 0 | At least one effective change, all cases accepted and matched. 至少一组实际改变，全部通过且有序操作相同。 |
| 1 | Different initial operations, different operations after an edit, or only one side accepted. 起始或试改后的操作不同，或只有一边允许编辑。 |
| 2 | Invalid request or unreadable input. 请求或输入无效。 |
| 3 | No informative joint change, or some cases failed on both sides. 未观察到双方有效变化，或部分输入两边都拒绝。 |

Check `baseline` for file, history, active definition and operation identity. Follow `first_difference` and the case's `first_operation` (zero-based) or `issue` to locate a discrepancy. Compare `changed_dimensions`, bore centers and `direct_dependencies`. Operation order and IDs count. Matching samples cannot prove global equivalence. This analysis never rebuilds solids. Verify actual exports separately.

在 `baseline` 中分别核对文件、历史、当前定义及有序操作。用 `first_difference` 找到第一处差异，再看该组的 `first_operation`（从零计）或 `issue`。对照 `changed_dimensions`、孔位及 `direct_dependencies`。操作顺序和标识也参与比较。有限命中无法证明全局等价。此步骤不重建实体，需另行检查真实导出。

A catalogue constraint can limit an intermediate parameter before any cut moves. For an independent input edit, a derived failure identifies the driver and its direct inputs. The UI lists up to three related feature fields. The CLI includes all such fields and their driver keys in `issue.driver.bound_fields`. A link describes a dependency, not the existence of a physical feature from the catalogue part. If you change the formula itself, the old links cannot explain a proposed graph.

中间参数可能先触发驱动模型的约束。修改独立输入时，派生量报错会标出驱动名和直接输入。界面最多列出三个相关字段，命令行在 `issue.driver.bound_fields` 中保留完整字段与驱动量对照。比如 `bracket.height` 可间接影响孔位，板件本身无需有立板。改变公式时不会用旧引用解释新关系。

With a right or top wall reference, pitch limits hold the last bore on that axis fixed. Limits assume unchanged host, count, other edits and diameter. Other features can narrow the usable range. 右边或上边约束固定该方向的末孔。孔距提示假定宿主、孔数、孔径及其余输入不变。其他特征可能进一步缩小可用范围。

## Check a native history before editing · 编辑前核对原生历史

**Local development candidate.** Start with a separate full JSON backup. Choose **Open copy** in the feature editor. When a conversion is needed, select each marked row to inspect its stored and proposed values. Cancel leaves the current work unchanged. **Open in memory** creates no file. **Review history…** lets you inspect a past or redo revision without moving the cursor. Use **Save as** with a fresh JSON name to preserve the current timeline. Reopen that file before handing it off.

**本地开发候选。** 请先单独备份完整 JSON。在组合特征中点**打开副本**。需要转换时，逐条点选有标记的修订，核对原值和拟转换的值。取消会保留当前工作。**在内存中打开**不会创建文件。用**核对历史…**查看撤销或重做分支，当前修订保持不动。用**另存为**选择新 JSON 文件名，重开复核后再交接。

```sh
forge-cad features review tray.json
forge-cad features review tray.json --reviewed SOURCE_SHA256 -o tray.native.json
forge-cad features review tray.json --against tray.native.json
```

Replace `SOURCE_SHA256` with `source_sha256` from the first command. The second command checks those exact bytes again and reads the newly written copy back. It refuses existing names and recognized recovery filenames. If publication is unconfirmed, keep both files and inspect the copy before retrying. Comparison checks the entire canonical sequence and zero-based cursor. Exit codes are 0 for a match, 1 for a different valid history and 2 for a rejected input or operation. `identical_input` separately checks file bytes. Input digests identify reviewed data and provide no signature. Revision numbers shown in the report start at 1. Change paths use zero-based array indices.

把第一条命令返回的 `source_sha256` 填到第二条命令的 `SOURCE_SHA256`。另存前会复核原件字节，写后会回读副本。拒绝覆盖现有文件或使用已知恢复文件名。若提示副本未确认，请保留两份文件，先检查结果再试。对照检查全部规范化修订和从 0 开始的游标。退出码 0 表示一致，1 表示有效历史不同，2 表示输入或操作被拒绝。另用 `identical_input` 核对原始字节。摘要用于识别已核对内容，不提供签名。报告中的修订编号从 1 开始，变更路径里的数组下标从 0 开始。

| Check / 核对项 | Meaning / 含义 |
|---|---|
| `migration` | On opening, a prototype v1 equal-margin layout becomes v2. A schema-1 driver receives explicit imported sources and no formulas. Equivalent numeric spellings can change. Any other conversion is refused. / 早期 v1 等边距布局转为 v2。第 1 版参数图会补全导入来源和空公式表。数值相等时写法可能变化。拒绝其他转换。 |
| `changes`, `same_operations` | Compare adjacent revisions. The same cut can be driven by another directed edge, a different expression, or independent B instead of mirrored B. Inspect the segment, offset and rule. E numbers belong to one revision. / 比较相邻修订。即使切除操作相同，定向边、公式、B 槽独立或镜像关系也可能改变。请核对边段、内偏与方程。E 编号仅对当次修订有效。 |
| `--against` | Compare matching revision positions in two files, including hidden redo, sources and formulas. A single design contributes only one revision. No historical reconstruction. / 对照两份文件的对应修订，包含重做、来源和公式。单份设计只含一条修订，无法推回既往历史。 |
| Recovery / 恢复 | An unsupported nested version in either recovery slot blocks rotation. Check the startup message for the restored source. Save separately and keep both slots. Clearing local history explicitly removes recovery records. / 任一恢复槽含不支持的内部图版本时会阻止轮换。请看启动提示确认恢复来源，单独另存并保留两个槽。手动确认清除本机记录会删除恢复快照。 |

The check is local and validates design data through feature v16. A new edit after undo replaces redo. At the 32-revision limit a new edit at the end retires the oldest row. Keep the source. Rebuild and inspect exported geometry separately. ZIP, STEP and STL omit editing history. RC12 reads at most v13.

核对在本地进行，支持至特征 v16。撤销后确认新编辑会替换重做记录。满 32 条时在末尾新增修订会移除最早一条。请保留原件，并另行重建核验几何。ZIP、STEP 和 STL 不含编辑历史。RC12 最高支持 v13。

## Local candidate · RC12 editable history / 本地候选 · RC12 可编辑历史

**English.** Save a full JSON backup first. After applying or cancelling a preview, choose **RC12 history…** in the feature editor and pick an unused JSON name outside recovery. The command below checks the same data. It never runs the old application. Open the new file with **Open copy** in RC12, check undo and redo before editing, then save edits under another name. The compatibility copy does not mark pending work saved or rotate a recovery slot.

**中文。** 先用“另存为”备份完整 JSON。确认或取消预览后，在组合特征编辑器点 **RC12 完整历史…**，在恢复目录外选择未使用的 JSON 文件名。下方命令执行相同检查，无需启动旧程序。随后用 RC12“打开副本”，先核对撤销与重做，再编辑并另存新文件。兼容副本不会把当前编辑标为已保存，也不会轮转恢复记录。

```sh
forge-cad features rc12-copy organizer.json -o organizer.rc12.json
```

| All retained revisions / 所有保留的修订 | Decision / 处理 |
|---|---|
| v1–v4 · parameters, arrays, centering and offsets / 参数、阵列、居中及边距 | Preserve driver formulas, provenance, identities and bindings / 保留驱动公式、来源、标识及引用 |
| v5–v10 · tapered and orthogonal profiles, directed edges, equations, twin ports / 双斜边、正交轮廓、定向边、方程及双圆 | Keep native revisions and constraints / 保留原生修订及约束 |
| v11–v13 · window and single square or round channel / 矩形窗和单条方端或圆端槽 | Check the RC12 vertical tip calculation too. Borderline values can disagree due to floating-point order / 竖槽额外按 RC12 运算顺序检查槽端，浮点临界值可能有差异 |
| v14 fixed slope, v15 angle or v16 independent/mirrored pair / v14 固定斜率、v15 角度、v16 独立或镜像双槽 | Refuse the entire copy, even in undo or redo. Keep the newer JSON / 即使仅存在于撤销或重做中，也拒绝整个副本，保留新版 JSON |
| Bad checksum, invalid references or unknown format / 校验失败、引用失效或未知格式 | Refuse. Return to the originating editor and last valid backup / 拒绝，回到原编辑器和上次有效备份 |

The history version is the highest feature version across the timeline. Undo only moves the cursor. A new edit after undo replaces redo. At most 32 retained revisions transfer. A standalone design has one revision. Reformatting JSON may change file bytes. If opening changed a stored value, type, formula spelling or schema, review a separate normal save and reopen that file before trying again. The copy checks all revisions and reads back the saved bytes. If verification fails, keep the source and inspect any new file. STEP, STL, ZIP and frozen RC2/RC3 copies cannot restore history.

历史版本取所有修订中的最高特征版本。撤销只移动游标，撤销后另做修改会取代重做分支。最多保留 32 个修订，单份设计只含一个修订。JSON 排版变化可能改变文件字节。打开时如果改写了值、数值类型、公式写法或版本，先常规另存，核对并重开新文件后再试。兼容另存逐个检查修订并回读落盘字节。若未能确认写入，请保留原件并检查新文件。STEP、STL、ZIP 和冻结的 RC2/RC3 副本均无法恢复历史。

### Earlier releases / 既有发行

RC12 · [Cable box and change impact](Routing.md). Preview which cuts move when a rim changes, choose a segment when splitting, and inspect the equations before keeping the revision. One blind channel can have square or round ends horizontally, or round ends vertically. RC11 reads through v11 and rejects histories containing v12 or v13 even in redo. Close the other editor and keep separate full JSON originals for v8–v13. Open Copy is in memory until saved. Undo cannot downgrade history. ZIP, STEP and STL omit it. RC12 feature recovery is separate. Its ordinary workbench shares recovery with dev16. Unsigned local evaluation preview.

RC12 · [理线盒与变更影响](Routing.md)。修改边界时预览各开口的移动，拆边时选择继承段，确认前核对驱动方程。仅一条盲槽，可选水平或竖向圆端，保留水平方端。RC11 最高读 v11，含 v12、v13 重做记录的历史也会拒绝。关闭另一编辑器，分别保留 v8 至 v13 的完整 JSON 原件。打开副本后未保存仅在内存，撤销不能降级。ZIP、STEP、STL 不含编辑历史。RC12 的特征恢复槽独立，普通工程与 dev16 共用恢复目录。未签名，仅限本地评估。

RC11 · [New cable box](Routing.md). Edit linked circles, a through window and a square-ended blind channel beside the storage pocket. Open copy works in memory. Save v8–v11 originals separately as full JSON before switching editors. RC10 reads up to v9. Undo retains redo and cannot downgrade a file. ZIP, STEP and STL omit the timeline. RC11 has its own recovery slot.

RC11 · [新建理线盒](Routing.md)。收纳仓旁可联动编辑双圆、贯穿窗和方端盲槽。打开副本仅载入内存，切换前请分别另存 v8 至 v11 完整 JSON 原件。RC10 最高读取 v9，撤销仍保留重做记录，无法降级。ZIP、STEP、STL 不保留编辑历史。RC11 使用独立恢复槽。

**RC10 ⇄ RC9** · Close the other editor. Save a complete RC9 JSON backup first. Open a copy, then save under a new name. RC10 can read v8. RC9 cannot read v9, even when only redo contains a solved sketch. Recovery slots are separate. History is local JSON and needs no QR code, account or network. ZIP, STEP and STL omit undo history. Follow the [two-slot plate walkthrough](Sketch.md).

**RC10 与 RC9 切换** · 先另存完整 RC9 JSON 并关闭另一编辑器。打开副本只读入内存，请用新名称另存。RC10 可以读取 v8。RC9 无法打开 v9，即使只在重做分支含尺寸草图。恢复槽独立。本地 JSON 历史不依赖二维码、账号或联网。ZIP、STEP、STL 不含撤销历史。参见[双槽板实操](Sketch.md)。

Forge 0.2.0.dev18+f1912.2. The 0.1.0 installer does not include this editor.
Forge 0.2.0.dev18+f1912.2。0.1.0 安装包不包含此编辑器。

## Two locating edges · 双定位边（RC9）

Open [jaws.features.json](../examples/jaws.features.json). This 180 × 108 mm fixture has a 48 mm opening. Select **outline → Edit orthogonal sketch**. Assign the right wall E4 to A and the left wall E6 to B, preview and commit. In the feature form set extrusion height to 10 mm, then change cut1 to four columns, 36 mm pitch and Ø8 mm.

打开[夹具工程](../examples/jaws.features.json)。板件为 180 × 108 mm，开口宽 48 mm。在 **outline → 编辑正交草图** 中将右壁 E4 设为 A，左壁 E6 设为 B，预览并确认。在特征参数表中把拉伸高度设为 10 mm，再将 cut1 改为四列、孔距 36 mm、孔径 8 mm。

Use the A and B buttons below the drawing to jump between edges. Set **B to 96 mm**. The previous A at 84 mm now crosses the slot and preview is disabled. In the same dialog set **A to 144 mm**. Preview and commit once. The opening moves 60 mm right without changing its width. Entering A first gives the same result. Undo restores both walls together.

点图下方的 A、B 按钮可跳到对应边。先把 **B 设为 96 mm**，此时越过了原来位于 84 mm 的 A，轮廓自交，无法预览。留在同一个窗口中把 **A 设为 144 mm**，再预览并确认一次。开口整体向右平移 60 mm，宽度保持不变。先输入 A 也能得到相同结果。一次撤销会同时恢复两壁。

Insert a notch on A. The split retires A on commit. Select the new floor E6 at X = 156 mm and explicitly assign A again, or cancel. B now appears at E10 and keeps its identity at X = 96 mm. If a merge consumes both references, reassign both. The editor never chooses a nearest replacement.

在 A 上插入凹口。提交拆分时旧 A 失效。请选中 X = 156 mm 的新底边 E6，重新指定为 A，或取消。B 变为 E10，仍在 X = 96 mm，身份不变。合并若涉及两条定位边，两者都需重选。编辑器不会按距离猜测替代边。

![Qt offscreen · B retained after splitting A / Qt 离屏实测，拆分 A 后 B 保持](images/jaws.png)

```sh
python -m forge features plan examples/jaws.features.json
python -m forge features outline examples/jaws.features.json --mark-stop E4_REF -o one.json
python -m forge features plan one.json
python -m forge features outline one.json --mark-guide E6_REF -o two.json
python -m forge features plan two.json
python -m forge features outline two.json --move-pair GUIDE_REF 96 STOP_REF 144 -o moved.json
python -m forge features build moved.json -o moved.zip
python -m forge features check moved.zip --against moved.json
```

Replace E4_REF and E6_REF with the full current `ref` from the plan immediately above each command. Use `guide_ref` for B and `stop_ref` for A from two.json. The CLI example moves the walls only. Use the GUI history after editing the array to include those changes. The two references identify directed segments of one orthogonal sketch. They do not constrain bore offsets or name solid faces. Assigning B creates v8. Keep complete JSON under a new name, including redo. Recovery uses a separate v8 slot. RC8 reads the original v6 example, RC7 does not. Neither reads v7/v8 history. ZIP omits history.

E4_REF、E6_REF 分别替换为上一步输出中对应边的完整 `ref`。在 two.json 的结果中，B 用 `guide_ref`，A 用 `stop_ref`。此命令行示例只移动两壁；若需要包含阵列变化，请使用从界面修改阵列后保存的历史。两条引用仅标识同一正交草图中的有向边，不约束孔位，也不标识实体面。指定 B 后使用 v8。请另存包含重做分支的完整 JSON，恢复位置按 v8 隔离。原始 v6 样例可由 RC8 打开，RC7 无法打开。两者都不能读取 v7/v8 历史。ZIP 不含历史。

## Bench stop · 台面夹具定位边（RC9）

Open [bench.features.json](../examples/bench.features.json) in the feature editor. On the orthogonal sketch pick the upper notch floor E5, then **Set selected edge as stop → Preview solid** and commit. Increase the cut1 array from three to four columns. Insert a notch on E2 and commit. Save and reopen. The stop now appears at E9 with the same identity. Enter 74 mm to move the stop down 8 mm. Splitting the stop itself blocks preview until you select a new edge or cancel. Select the new middle floor E11 at 62 mm to replace the stop. Undo restores the old reference and redo restores the replacement.

在组合特征中打开[台面夹具](../examples/bench.features.json)。编辑正交草图，点选顶部凹口底边 E5，选择 **将选中边设为定位边 → 预览实体** 并确认。将 cut1 阵列从三列改成四列。在 E2 插入凹口并确认。保存后重开，原定位边变成 E9，身份不变。输入 74 mm，将定位边下移 8 mm。若在定位边上再开凹口，必须重选或取消。将高度为 62 mm 的新底边 E11 设为定位边后确认。撤销恢复旧引用，重做恢复新引用。

![Qt offscreen · reselected stop / Qt 离屏重选定位边](images/bench-stop.png)

```sh
python -m forge features plan examples/bench.features.json
python -m forge features outline examples/bench.features.json --mark-stop REF -o marked.json
python -m forge features plan marked.json
python -m forge features outline marked.json --move-edge STOP_REF 74 -o moved.json
```

Replace REF with the current E5 `ref` from `revision_edges`. Replace STOP_REF with the entire new `stop_ref` from the second plan. Every assignment creates a new identity. This single-stop example uses v7. Adding B upgrades it to v8. A revision ref expires on design edits. A stop survives ordinary size edits, array changes and insertions elsewhere. Splitting, merging or deleting its span never chooses a nearby replacement. Whole-loop replacement is blocked. This is a sketch selection, not a B-rep face ID or hole constraint. Hole offsets still use the bounding rectangle.

将 REF 换成首次 `revision_edges` 中 E5 的完整 `ref`，将 STOP_REF 换成第二次输出的完整 `stop_ref`。每次指定都会生成新身份。此例仅指定 A，使用 v7；增加 B 后升级到 v8。设计改变后普通引用失效，定位边可随常规尺寸修改、阵列变更及其他位置的凹口编辑保留。分裂、合并或移除定位边时不会自动匹配邻边。禁止整圈替换。定位边仅用于草图选择，不标识实体面，也不驱动孔位。孔边距仍以外接矩形为准。

Keep the original v6 file. RC8 opens the starting sketch. RC7 rejects it. Neither opens a history containing v7, including redo. Save complete JSON separately. RC9 uses a separate v8 recovery slot. No frozen compatibility copy can preserve this stop.

请保留原 v6 工程。RC8 能打开起始草图，RC7 不能。含 v7 的历史即使仅在重做分支也无法用 RC7 或 RC8 打开。请另存完整 JSON。RC9使用独立的 v8 恢复位置。冻结副本不能保留定位边。

## Two-access fixture · 双向让位夹具 (RC8)

Open [clearance.features.json](../examples/clearance.features.json) in the feature editor. Select **outline → Edit orthogonal sketch**. Pick E3, insert a notch and enter `5.4 cm` on its floor. At 52 mm the edge touches bore cut3. At 53 mm exactly 1 mm remains. Preview the solid and commit. Reopen the sketch, insert a notch on E2 and set its floor to X = 110 mm. At X = 95 mm the notches intersect. Cancel the sketch or discard the solid preview to keep the last committed state. Save the full JSON, reopen and move E4 to 118 mm to narrow the side opening.

在组合特征中打开[夹具](../examples/clearance.features.json)，选择 **outline → 编辑正交草图**。选 E3，插入凹口，把底边设为 `5.4 cm`。52 mm 会碰到 cut3，53 mm 恰好留出 1 mm。预览实体并确认。再次编辑，在 E2 插入凹口，把底边设为 X = 110 mm。若改成 95 mm，两凹口会相交。取消草图或放弃实体预览可保留已提交状态。另存完整 JSON，重开后把 E4 移到 118 mm 可缩小侧面开口。

![Qt offscreen · two access cuts · 双向让位草图离屏实测](images/outline.png)

```sh
python -m forge features outline examples/clearance.features.json --loop examples/clearance.top.json -o top.json
python -m forge features outline top.json --loop examples/clearance.side.json -o side.json
python -m forge features build side.json -o side.zip
python -m forge features check side.zip --against side.json
```

- One counterclockwise outer loop. In `points_mm` repeat the first XY pair at the end. Alternate horizontal and vertical segments, 4–20 total. Coordinates are 0–600 mm with both minima zero and spans ≥8 mm. Keep each edge, gap between non-neighbors and web around cuts ≥1 mm. No curves, diagonal segments, internal loops or general constraint solving.
- 单个逆时针外环，`points_mm` 末尾重复首点。4–20 条水平、垂直边交替。坐标 0–600 mm，两轴最小值均为零，跨度均至少 8 mm。边长、非邻边间距、切除余量均至少 1 mm。不支持曲线、斜线、内环或通用约束求解。
- Each edit sets an absolute X or Y, moving both endpoints. The desktop inserts a 12 mm deep notch in the middle third. Use the CLI for other valid loops. Edge numbers follow traversal order and can change after insertion. Hole offsets follow the bounding rectangle. Shared or driven rectangle sizes block conversion.
- 每条边用绝对 X 或 Y 同时移动两端。界面在边的中间三分之一插入深 12 mm 的凹口，其他合法轮廓可用命令行输入。边号按遍历顺序排列，插入后会变化。孔边距以外接矩形为准。长宽共享或受驱动的矩形不能转换。
- Save full v6 history separately, even after undo with redo pending. RC7 cannot read v6. Keep original RC7 and v5 files. Recovery uses a new v6 slot per app version. No older-format snapshot for an active orthogonal sketch. STEP/STL and ZIP omit edit history.
- 含 v6 的历史请完整另存，即使已撤销到旧形状。RC7 无法读取 v6。保留 RC7 和 v5 原件，恢复文件使用按应用版本隔离的 v6 位置。当前正交草图无法导出旧版兼容副本。STEP、STL 和 ZIP 均不含编辑历史。

### Edit a specific edge · 指定边修改

Run `python -m forge features plan side.json`. Find E4 in `revision_edges`, check its endpoints, then replace REF below with its entire `ref`. The reference is scoped to the canonical design. After any design change, select a fresh reference. Undoing to the identical design restores its validity. A bare edge number cannot be used. No persistent topological naming is implied.

运行 `python -m forge features plan side.json`，在 `revision_edges` 中核对 E4 的端点，用完整 `ref` 替换下面的 REF。设计内容变化后旧引用失效，必须重新选择。撤销到完全相同的设计后可复用。仅写边号无效。此功能不提供跨改形的持久拓扑命名。

```sh
python -m forge features outline side.json --move-edge REF 118 -o access.json
```

## Six-sided locating plate · 双斜边定位板 (RC8)

Open the [rectangular starting plate](../examples/saddle.features.json) in Feature editor. Select **outline → Trim right corners**. Enter the lower X and Y setbacks, then the upper X and Y setbacks. X runs left from the right edge. Y runs inward from the bottom or top. The four dimensions describe a convex six-sided base extruded along Z. Each setback and each remaining straight edge must be at least 1 mm.

Try **42, 30, 26, 26 mm**. The lower slope crosses hole cut3. The editor marks the affected hole on the last confirmed model. Change the dimensions to **32, 24, 20, 30 mm**, rebuild and confirm. Save a new JSON. Undo, save again, reopen and redo. Edit the setbacks to **38, 26, 26, 26 mm**, then change length and width to **156 × 92 mm**. The two right-hand holes move to (136, 20) and (136, 72) mm. The pocket stays at its original location. Wall offsets refer to the bounding rectangle. Clearance to each slope is checked separately using perpendicular distance.

打开[矩形起始板](../examples/saddle.features.json)，在组合特征中选择 **outline → 设置右侧双斜边**。依次填写右下和右上的水平、垂直退距。X 从右边向左，Y 从下边或上边向内。四个尺寸定义凸六边形底面，沿 Z 轴拉伸。各退距和剩余直边均至少为 1 mm。

先试 **42、30、26、26 mm**。下斜边会切入 cut3，界面在上次确认的模型上标出该孔。改为 **32、24、20、30 mm**，重建确认后另存 JSON。撤销后再保存，重开并重做。把四个退距改为 **38、26、26、26 mm**，再将长宽调整为 **156 × 92 mm**。右侧两孔移至 (136, 20) 和 (136, 72) mm，凹腔位置不变。边距以外接矩形为基准，另按垂距检查孔和凹腔到两条斜边的余量。

![Qt offscreen · Four-hole locating plate with adjustable setbacks / 双斜边定位板](images/taper.png)

```sh
python -m forge features taper examples/saddle.features.json --setbacks 32 24 20 30 -o first.json
python -m forge features taper first.json --setbacks 38 26 26 26 -o trimmed.json
python -m forge features build trimmed.json -o trimmed.zip
python -m forge features check trimmed.zip
```

Keep the original JSON. Any history containing this profile, even in redo, requires v5. RC7 rejects it. The editor refuses to flatten a tapered profile to an old rectangle. STEP and STL preserve the active shape without its editable history. RC8 saves feature checkpoints in a versioned v6 slot. Open a saved JSON to migrate from v4. After recovery, save a full copy before switching documents. This constrained sketch supports only two right-side slopes. The clearances are geometric checks only.

保留原 JSON。即使仅重做历史中含此轮廓，整份历史仍需 v5，RC7 会拒绝。编辑器拒绝将双斜边误存为旧版矩形。STEP 和 STL 只传递当前形状，不含编辑历史。RC8 的组合特征恢复文件按版本单独保存，从 v4 迁移时请主动打开原先另存的 JSON，恢复后先备份完整历史再切换文档。当前支持右侧两条斜边，余量检查仅针对几何。

**RC7 ⇄ RC8** · Before switching, close the other editor and save full feature JSON under a new name. RC8 has its own versioned v6 feature recovery slot. Open an explicit copy of your RC7 file. RC7 rejects histories containing v5 or v6, even in redo. Return to the original RC7 backup. A frozen copy loses history and cannot represent an active shaped profile. ZIP, STEP and STL are current exports only.

**RC7 与 RC8 切换** · 先另存完整特征历史 JSON，关闭另一编辑器。RC8 使用按版本独立的 v6 特征恢复位置，请手动打开 RC7 文件副本。即使仅重做分支含 v5/v6，RC7 也会拒绝。回退时使用原 RC7 备份。冻结副本丢失历史，也无法表示当前双斜边或正交草图。ZIP、STEP、STL 仅导出当前版本。

**RC6 → RC7 → RC6.** Save full JSON history under a new name before switching. Close the other editor. Separate installation folders can share the same v4 recovery slot under one profile. Open a copy. RC6 reads the shared fields but lacks group controls and conflict previews. Editing one diameter there may resize other features. Roll back with the original RC6 backup. An RC3 copy freezes wall and center positions and omits history. Shared diameter fields remain shared. ZIP stores only one revision.

**切换 RC6 与 RC7 前**，另存完整 JSON 历史并关闭另一编辑器。即使分目录安装，同一用户配置仍可能共用 v4 恢复位置。请在副本中编辑。RC6 能读取共用尺寸字段，但没有孔径组控件和联动预判，修改一个直径可能影响其他特征。回退请用原 RC6 备份。RC3 副本冻结边距和居中坐标，不含历史，共用孔径仍联动。ZIP 只保留当前版本。

RC7 feature receipts list shared local diameter fields, feature IDs and sizes in millimetres. Checking a ZIP compares these claims with the active design. Older receipts may lack this list. These consistency checks cannot authenticate the author.

RC7 组合特征收据列出联动字段、特征编号和毫米尺寸。检查 ZIP 时以当前设计核对，旧收据可能没有此清单。一致性检查无法认证作者身份。

## Check a link before rebuilding · 联动前检查 (RC7)

Open the [alignment plate](../examples/alignment.features.json). Select **cut2 → Share with cut1**. Both rows would collide at Ø12. The markers identify the affected holes on the last confirmed shape. The full group can reach Ø9 because both radii change together at 10 mm center spacing with a 1 mm gap. Changing only cut2 against a fixed Ø12 neighbor would allow just Ø6.

In the shared diameter field under the selector enter **0.8 cm**. Rebuild and confirm. One undo restores both the old grouping and sizes. The separate cut3 keeps Ø4 and stays 18 mm from the right edge as the plate grows. A blank field adopts the target diameter. Make any position or pitch changes separately. Rebuild still validates the full design.

打开[五孔定位板](../examples/alignment.features.json)，选 **cut2 → 联动至 cut1**。若沿用 Ø12，两排孔都会相交。视口在已确认的模型上圈出冲突孔。两列中心距为 10 mm，需保留 1 mm 间隙。如果相邻孔固定为 Ø12，单改 cut2 最多只能用 Ø6。联动后两侧半径一起变化，上限变为 Ø9。

在下拉框下方的联动直径栏填 **0.8 cm**，重建后确认。一次撤销即可还原分组和尺寸。原组留下的 cut3 保持 Ø4，板长变化后仍距右边 18 mm。留空则沿用目标孔径。孔位和间距需单独编辑，重建时仍会校验完整设计。

![Qt offscreen · 两排孔同时冲突，定位孔保留 / two conflicts and one unchanged datum](images/link-limit.png)

```sh
python -m forge features diameter examples/alignment.features.json --inspect-link cut2 cut1
python -m forge features diameter examples/alignment.features.json --join-at cut2 cut1 "8 mm" -o joined.json
python -m forge features build joined.json -o joined.zip
```

The first command reads the active revision only. Exit 1 means conflicts were found, as expected here. Exit 0 means the fixed-center check passed. The next command saves one validated edit to a new file.

首条命令只读当前版本，发现冲突时退出码为 1，本例即如此。退出码 0 表示通过固定孔位预检。第二条命令将通过重建校验的联动改径作为一次编辑另存。

## Linked diameters · 跨仓孔径联动 (RC7)

Open [the two-compartment organizer](../examples/organizer.features.json) in the feature editor. The floors are 6 and 8 mm thick. Select the three-hole array `cut4`, scroll to **Diameter group**, choose **Share with cut3**, rebuild and confirm. Only the selected feature joins the other group. A matching number alone leaves the holes independent.

Save the JSON and reopen it. On `cut3`, try **9.001 mm**. The first two holes in the right compartment are 10 mm apart. The editor requires 1 mm between holes, so 9 mm is the largest shared diameter at these positions. Markers show the limiting pair on the last confirmed geometry. Type **0.8 cm** in the same field, preview seven Ø8 holes and confirm. The separate Ø6 hole stays unchanged. Choose **Make independent** on `cut4`, confirm, then change it to 5 mm in a separate edit. Undo twice to restore the link. Save as JSON to keep the revision history. The ZIP contains the active revision only.

打开[双仓收纳盒](../examples/organizer.features.json)，左右仓底厚分别为 6 和 8 mm。选中三孔阵列 `cut4`，向下滚动到**孔径组**，选**联动至 cut3**，重建预览并确认。只有选中的特征加入目标组，数值相同的独立孔仍可单独编辑。

保存 JSON 并重开。在左仓 `cut3` 输入 **9.001 mm**。右仓前两孔中心距为 10 mm，编辑器要求至少保留 1 mm 间隔，因此当前上限为 9 mm。标记显示在上次确认的几何上。直接改填 **0.8 cm**，预览七个 Ø8 孔后确认，独立的 Ø6 孔保持原样。在 `cut4` 选择**解除孔径联动**并确认，再单独改为 5 mm。撤销两次可恢复联动。保存 JSON 保留历史，ZIP 只含当前版本。

![Qt offscreen • 左仓修改时标出右仓限制孔](images/diameter-limit.png)

```sh
python -m forge features diameter examples/organizer.features.json --share cut4 cut3 -o linked.json
python -m forge features diameter linked.json --size cut4 "8 mm" -o matched.json
python -m forge features build matched.json -o matched.zip
python -m forge features diameter matched.json --detach cut4 -o separate.json
python -m forge features diameter separate.json --size cut4 5 -o split.json
```

Use new output names. Linking reuses the local diameter field. Dimensions driven by the parameter graph or reused for position or spacing are excluded. The displayed limit assumes fixed centers and hosts. It is a modeling rule only. Keep full JSON backups before switching versions. A frozen compatibility copy omits history.

输出请用新文件名。联动复用局部孔径字段，排除参数图驱动或兼作位置、间距等用途的尺寸。上限以孔位和宿主不变为前提，仅用于几何检查。切换版本前请单独备份完整 JSON，冻结兼容副本会丢失历史。

![Feature editor with a linked six-hole array and an extra hole / 六孔阵列与独立孔](images/feature-editor.png)

Run `python -m forge gui` and choose **Feature editor** below the part library.
The editor uses a separate document. The workbench part stays open. Use **Open**
inside this editor for a feature JSON file or a saved feature history.

运行 `python -m forge gui`，在零件库下选择 **组合特征**。特征编辑器使用独立文档，
原工作台零件保持打开。请从编辑器内 **打开** 特征 JSON 或保存过的特征历史。

1. Choose **Case**. Set the mount array X count to 3 and X pitch to `4 cm`. Keep the preview.
   Click the inner sketch (`inside`) and set `thickness` to `0.4 cm`.
   Rebuild and compare the volume and the STEP/STL readbacks. Cancel restores the last
   confirmed solid. Repeat and keep the revision. Height becomes 50 mm and the shared
   X/Y offset becomes 16 mm. Select the array to see its driving formula.
2. Select `well`, add a hole and keep the centered 4 mm diameter. Repeating the
   same cut is rejected. Select **Top** to inspect the layout or click a face to
   select its operation. Undo and redo rebuild the requested revision.
3. **Save as** writes up to 32 revisions to a new JSON file. **Export ZIP** contains
   only the active feature document, STEP, STL and receipt. Use a new filename.
   Save an independent copy before changing documents.

1. 选择 **壳体**，将 mount 的 X 数量改为 3、X 孔距改为 `4 cm`，保留预览。
   点选内侧草图 `inside`，把 `thickness` 改为 `0.4 cm`。重建后
   比较前后体积和 STEP/STL 回读。取消会恢复最后确认的实体。再次修改并保留版本，
   高度变为 50 mm，X/Y 共用偏移变为 16 mm。选中孔阵列可查看驱动公式。
2. 选中 `well`，增加一个直径 4 mm 的中心孔并保留版本。重复添加同位置的孔会被拒绝。
   俯视图便于检查孔位，点选模型表面可反查特征。撤销和重做都会重新建模。
3. **另存为** 将最多 32 个版本写入新的 JSON 文件。**导出 ZIP** 只保存当前特征文档、
   STEP、STL 和收据。使用新文件名。切换工程前请另存独立副本。

Only ƒ fields accept driver formulas. Clear a formula to freeze its value. Hole
coordinates are absolute from the lower-left corner of the stock. Initial positions
use the selected target. Existing cuts or thin walls can still prevent a new cut.
Edit X and Y counts directly. An axis with a count of one needs no pitch.
When expanding that axis, enter a new pitch. Each axis supports 1–6 positions,
each array requires two or more holes and the whole part allows up to 16 holes.

仅 ƒ 字段支持驱动公式。清空公式可冻结已求解值。孔位从基体左下角计算绝对坐标，
初始值按所选目标区域生成。已有切除或薄壁仍可能导致冲突。可以直接修改 X 与 Y 数量。
单排方向无需孔距，再扩展时需输入新孔距。每轴 1 至 6 个位置，每组至少两个孔，全件最多 16 孔。

## Seven-hole tray fixture · 七孔托盘夹具

![Tray after six confirmed edits in Qt offscreen / Qt 离屏实测，六次确认后的托盘夹具](images/tray.png)

RC5 uses the same v3 format and recovery filenames as RC4. Save your full history under a new name
before switching. Run only one editor against the same profile. RC4 can rebuild the results but lacks
the new editing controls. The example is synthetic and carries no strength or manufacturing rating.

RC5 沿用 RC4 的 v3 格式及恢复文件名。切换前请将完整历史另存为新文件，同一配置下只打开一个编辑器。
RC4 可重建结果，未提供新增编辑控件。示例为合成模型，未验证强度或加工适用性。

1. Open [tray.features.json](../examples/tray.features.json) in **Feature editor**. Select
   `well` and **Remove pocket, keep holes**. The seven holes now pass through 16 mm.
2. Select the extrusion. Set `driver.thickness` to `0.4 cm`. The formula still drives the
   plate height to 18 mm even though the original wall is gone.
3. Add a pocket at (10, 9) mm with length 70, width 62 and depth 8 mm. Check **Keep enclosed holes**.
   Only four mounting holes fit. Change length to 100 mm and keep the new pocket. The seven bores
   now pass through a 10 mm floor. Their previous host-relative constraints are frozen.
4. On `mount`, select equal margins for both pitches and keep. On `lift`, center both axes and keep.
   These two edits restore constraints explicitly, with no immediate movement.
5. Select `sketch1`, enable **Move holes with pocket** and set (X, Y, length, width) to (14, 7, 102, 64) mm.
   Cancel once, repeat and keep. Check the center at (65, 39) mm. Undo, save as a new JSON, reopen
   and redo. **Export ZIP** saves only the active revision and its geometry.

1. 在 **组合特征** 打开 [tray.features.json](../examples/tray.features.json)。选 `well`，
   点 **移除凹腔，保留孔位**，保留预览。七孔现在贯穿 16 mm 基板。
2. 选中拉伸，将 `driver.thickness` 改成 `0.4 cm`。旧腔壁已移除，原公式仍会把板高调整至 18 mm。
3. 添加凹腔，起点 (10, 9) mm，长 70、宽 62、深 8 mm，勾选 **保留腔内已有孔**。
   只有四个安装孔符合条件。将长度改为 100 mm 再保留，七个孔贯穿 10 mm 腔底，旧宿主上的相对约束已冻结。
4. 选 `mount`，两轴孔距均选 **两端等边距**，保留。选 `lift`，两轴均选 **在宿主内居中**，保留。
   这两次修改显式恢复约束，此时孔位不动。
5. 选 `sketch1`，勾选 **随凹腔移动孔**，将 X、Y、长、宽改为 14、7、102、64 mm。
   先取消，再重复并保留。核对中心为 (65, 39) mm。撤销、另存 JSON、重开并重做。
   **导出 ZIP** 只保存当前修订与几何。

## Recovery · 恢复

After a confirmed edit, undo, redo or explicit document switch, the editor keeps two
local generations. Drafts and unconfirmed previews never replace them. Reopening the
editor rebuilds the active revision and retains the redo cursor. If the latest file
is invalid, review the fallback and save it separately. Private and secondary
windows without a session lock have no checkpoints. **Tasks → Clear local history** also clears
these snapshots. Recovery files are local and unencrypted.

确认修改、撤销、重做或明确切换文档后，编辑器保留两代本地快照。草稿和未确认的预览不会写入。
重新进入时会重建当前版本并保留重做位置。最新文件无效时，请核对回退内容并另存。
隐私模式和未取得会话锁的并发窗口不写快照。**任务记录 → 清除本机恢复记录** 亦会清除这些快照。
恢复文件在本地以明文保存。

## Reproduce · 复现

`python -I -B tools/feature_acceptance.py --out out/features --lang zh` exercises
native Qt widgets offscreen with a fresh folder. On Windows, the seven-hole case
above measured 108704.141623 mm³ in STEP and 108704.469611 mm³ in STL (2408 facets)
using Gmsh 5.0.0. The CLI commands below use the original four-hole example.

上述命令使用全新目录进行 Qt 原生控件离屏交互。Windows 上的七孔壳体用 Gmsh 5.0.0
回读得到 STEP 体积 108704.141623 mm³、STL 体积 108704.469611 mm³，网格共 2408 面。
下方命令行示例使用原始四孔壳体。


```sh
python -m forge features plan examples/plate.features.json
python -m forge features build examples/plate.features.json -o plate.zip
python -m forge features check plate.zip
python -m forge features build examples/case.features.json -o case.zip
python -m forge features check case.zip
```

The plate has a pocket, four array holes and a central through hole in the floor.
Try changing `fields.bore.mm` from 6 to 8 in a copy and build to a fresh ZIP.
The case uses a validated v2 driver. Recompute its dependent fields with
`graph.edit` when changing wall thickness. Stale solved dimensions are rejected.

夹具板包含凹腔、四个阵列孔及腔底中心通孔。可在副本中把 `fields.bore.mm` 从 6 改到 8，
再另存新 ZIP。壳体通过 v2 参数图驱动。修改壁厚时用 `graph.edit` 重算驱动图，
过期的派生尺寸会被拒绝。

One rectangular extrusion, up to three disjoint top pockets and 16 vertical holes.
The 1 mm minimum web is a geometry constraint only. The worker reads STEP and STL
back before publication. The host compares area, volume, centroid, bounds and bore
geometry. The separate check command only verifies bundle consistency.

支持一个矩形拉伸体、最多三个互不相交的顶面凹腔和 16 个竖直孔。1 mm 最小余量只用于几何约束。
工作进程回读 STEP 和 STL，主程序复核面积、体积、重心、边界及孔几何。
单独的 check 命令只检查归档一致性。

## Windows x64 readback · 回读实测

Gmsh 5.0.0 reopened the exports in a separate process. Both STEP readers use OCCT.
No load, fit or hardware safety tests. 独立进程回读，两种 STEP 读取器均使用 OCCT。
未验证载荷、装配或实物安全。

| Sample / 样例 | STEP mm³ | STL mm³ | Facets / 三角面 |
| --- | ---: | ---: | ---: |
| Plate / 夹具板 | 58577.522204 | 58578.401110 | 2408 |
| Case / 壳体 | 71717.203553 | 71717.344094 | 1388 |

## Array conflicts · 阵列冲突

In the example case, change the mounting array to three columns. The original 92 mm pitch places the third column outside the pocket. With the first centre at 14 mm, the pocket ending at 117 mm and a 4 mm hole, the X pitch must be 5–50 mm. Enter **4 cm**, rebuild, check the six bores and keep the revision. These limits cover spacing and edges only. Other cuts can still conflict.

把样例壳体的安装孔改成三列，原孔距 92 mm 会让第三列越过腔壁。首孔中心为 14 mm，凹腔止于 117 mm，孔径为 4 mm。按 1 mm 几何余量，X 孔距下限为 5 mm，上限为 (117 − 14 − 2 − 1) ÷ 2 = 50 mm。输入 **4 cm**，重建预览并核对六个孔后再保留。其他切口仍须单独检查。若没有可用孔距，请调整首孔、孔径或列数。

## Equal end margins · 两端等边距

Forge 0.2.0.dev18+f1912.2. Keep a separate file. RC2 cannot read the new constraint or history containing it.

1. Open **Case**, choose the mounting array and click **Equal end margins** beneath X pitch. Rebuild and keep the revision.
2. Select the outline and enter **10 cm** for length. Rebuild once. The X centres move from 14 and 106 mm to 14 and 86 mm. Y stays at 14 and 66 mm.
3. Undo or redo the edit. Save and reopen. **Freeze** replaces the constraint with its current numeric pitch after confirmation. The original 100 × 80 × 40 mm result is in [the example](../examples/symmetric.features.json).

RC3 新功能。请另存新文件，RC2 无法读取新约束或含该约束的历史。

打开**壳体**，选择安装孔阵列，在 X 孔距下点击**两端等边距**，重建并保留。选择轮廓，将长度改为 **10 cm**。重建后，X 孔中心从 14、106 mm 变为 14、86 mm，Y 保持 14、66 mm。可撤销、重做和保存重开。点击**冻结**并确认后，孔距固定为当前数值。可打开上方示例核对。

For a dedicated local pitch, `{"layout":"symmetric"}` uses (host span − twice the first centre offset from the host edge) / (count − 1). Each axis is independent. A single row or column removes that axis's pitch. Shared dimensions and formula drivers keep their original bindings. Other edge and collision checks still apply.

独立局部孔距按（宿主跨度 − 2 × 首孔中心距宿主起边的距离）÷（该轴孔数 − 1）求解。两轴独立。某轴减为一个孔时移除该轴孔距。共享尺寸和公式驱动保留原绑定，仍检查边界和碰撞。

## Reopening a design in RC2 · 在 RC2 中回退

**Save as** first to keep the complete history. Choose **RC2 copy**, review the warning and select a new JSON filename. The copy contains one revision. Equal margins become fixed pitches at the current dimensions. Other formulas remain editable. Resizing the copy will no longer recenter those holes. The editor keeps the original open. Exporting the copy does not mark it saved.

先用**另存为**保存完整历史。点击 **RC2 副本**，确认提示并指定新 JSON 文件名。副本只有当前修订，等边距冻结为当前孔距，其他公式仍可编辑。以后修改副本外形，孔位不会自动重新居中。导出不切换工程，也不将原工程标为已保存。

```sh
python -m forge features rc2-copy examples/symmetric.features.json -o fixed.json
```

- Version 1 designs from RC2 remain readable. Equal margins use `forge.features/2`. In RC3, a history containing any v2 revision, including redo, uses `forge.feature-history/2`. Freezing a field inside the original leaves its prior revisions intact. Older experimental v1 layouts migrate in memory after validation.
- RC2 can report “Invalid feature history or checksum” for v2. Open the **copy** in RC2. Never overwrite the original. RC3 rejects unknown versions. Its recovery files use the separate `features.v2.*` names. To transfer an RC2 session, save it from RC2 and open that file here.
- RC2 的版本 1 工程仍可读。等边距采用版本 2，在 RC3 中只要历史里含有版本 2 修订（包括可重做的修订），历史就使用版本 2。冻结原件中的单个字段仍会保留旧修订。早期开发版误标版本 1 的等边距工程经校验后在内存中迁移。
- RC2 打开新版时可能提示“特征历史或校验值无效”，请改用兼容副本。RC3 拒绝未知版本，恢复文件单独使用 `features.v2.*`。若要迁移旧会话，请先在 RC2 中另存，再从这里打开。

## Move a fixture pocket with its holes · 凹腔与孔一起平移

**New in RC4.** Open [the locating fixture](../examples/nest.features.json).
Select sketch `outline_seat`, check **Move holes with pocket**, and set X to **6 cm** and Y to **30 mm**.
Rebuild, inspect the preview, then cancel or keep. The central lift hole moves from (37, 40) to
(85, 50) mm with the four mounting holes. The plate datum stays at (130, 40) mm.
Save the history to a fresh JSON file to retain undo and redo.

**RC4 新功能。** 打开上方定位夹具示例，选中草图 `outline_seat`，
勾选 **随凹腔移动孔**，将 X 改成 **6 cm**，Y 改成 **30 mm**。重建预览后取消或保留。
中央顶出孔从 (37, 40) 移到 (85, 50) mm，四个安装孔一起平移。基体定位孔仍在 (130, 40) mm。
请另存 JSON 历史以保留撤销与重做。

Each move is one edit. Only origins of holes and arrays targeting this pocket shift by the sketch
displacement. No permanent constraint is added. Check the box again for another move.
Unchecked edits keep independent coordinates fixed. RC4 requires separate resizing. Inset sketches, shared or
driver-bound coordinates on the moving axis cannot be translated together. At Y = 30 mm,
X = 76 mm leaves the minimum geometric gap of 1 mm to the datum bore. X = 77 mm fails.
These checks do not establish mechanical safety.

每次平移只生成一条修订。按凹腔标识查找所属孔和阵列，给孔心和阵列起点加上相同位移。
操作不添加永久约束，下次平移需重新勾选。不勾选时独立孔坐标保持不变。RC4 需单独修改长宽。
不支持等距内缩草图，平移轴的坐标必须为独立局部尺寸。Y 为 30 mm 时，X 为 76 mm
恰好距定位孔边缘 1 mm，X 为 77 mm 时拒绝。几何间隙检查不能证明机械安全。

```sh
python -m forge features plan examples/nest.features.json --move-pocket seat "6 cm" 30
python -m forge features build examples/nest.features.json --move-pocket seat 60 30 -o moved.zip
python -m forge features check moved.zip
```

Use the **pocket ID** and the **absolute lower-left coordinates**. The CLI takes a feature design,
not a history. Plan is analytical only. Build exports the new revision to a fresh ZIP and leaves
the input unchanged. Check verifies archive integrity only.

命令行使用**凹腔标识**和**左下角绝对坐标**，输入单份特征设计。plan 仅作解析检查，
build 重建后写入新 ZIP，输入文件不变。check 仅验证归档完整性。

## Keep a hole centered as a pocket changes size · 调整凹腔尺寸时保持孔居中

**New in RC4.** Open [the fixture](../examples/nest.features.json) in the feature editor.
Select hole `lift`. Choose **Center in host** for X and Y, rebuild and keep. The geometry initially looks
identical. Select sketch `outline_seat` and change length and width. Rebuild, inspect the preview and
keep the edit. **Freeze** on one axis retains that coordinate as a number while the other axis can
continue tracking the pocket. Use **Save as** to preserve the full history in a new JSON file.

**RC4 新功能。** 在组合特征编辑器中打开[定位夹具](../examples/nest.features.json)，选择单孔
`lift`，分别点击 X、Y 下的 **在宿主内居中**，重建并保留。初始形状相同，但约束已改变。
选草图 `outline_seat`，改长宽并重建，检查预览后再保留。点击某轴的**冻结**可以固定该坐标，
另一轴仍可随凹腔变化。用**另存为**将完整历史保存到新 JSON 文件。

| Pocket / 凹腔 (mm) | Lift center / 顶出孔心 (mm) | Plate datum / 基体定位孔 (mm) |
| --- | --- | --- |
| 50 × 40 | (37, 40) | (130, 40) |
| 70 × 50 | (47, 45) | (130, 40) |
| 90 × 60 | (57, 50) | (130, 40) |

The pocket starts at (12, 20). Each linked coordinate is the host origin plus half its span.
Only a dedicated local X or Y field of a single hole may use `{"layout":"center"}`.
The host is the referenced extrusion or pocket. Translation keeps the link. Shared coordinates,
formula drivers and array origins cannot be rebound. At 120 × 40 mm the pocket intersects
`datum`. The editor rejects that change and retains the last confirmed revision.

凹腔起点为 (12, 20)。每个联动坐标等于宿主起点加该轴跨度的一半。宿主由基体或凹腔标识指定。
仅支持单孔的独立局部 X 或 Y 字段。随凹腔平移会保留居中约束。共享坐标、公式驱动及阵列原点
不支持此绑定。改成 120 × 40 mm 时，凹腔与 `datum` 冲突，编辑器拒绝修改并保留上次确认的版本。

```sh
python -m forge features plan examples/nest.features.json --center-hole lift
python -m forge features build examples/nest.features.json --center-hole lift -o centered.zip
python -m forge features check centered.zip
python -m forge features rc3-copy center-history.json -o for-rc3.json
```

The first two commands bind both axes in memory. Check compares the receipt coordinates with
the design and verifies file hashes. It does not reimport geometry. The last command assumes
you saved your history as `center-history.json`. Use unused output names.

前两条命令在内存中绑定两轴。check 从设计重算居中坐标、核对收据和文件摘要，不重新导入几何。
最后一条命令假定已另存历史为 `center-history.json`。输出需使用新文件名。

**Compatibility.** V1 and v2 inputs keep their original semantics. Centering requires
`forge.features/3`. Any v3 revision, even in redo, requires `forge.feature-history/3`.
RC3 rejects v3. RC4 keeps recovery in `features.v3.*` and leaves earlier slots
untouched. Save previous sessions from their original version before switching. On a v3 revision
**RC3 copy** exports just the current design, freezes centering and retains equal-margin arrays.
The CLI command `rc2-copy` also freezes array pitches. Neither copy contains undo or redo history
or marks your original as saved.

**兼容与回退。** 旧 v1、v2 文件保持原语义。居中使用 v3，即使只有可重做的修订包含 v3，也会保存
为 v3 历史。RC3 拒绝读取 v3。RC4 单独使用 `features.v3.*` 恢复文件，不改旧恢复槽。换版本前请
先在原版另存会话。当前修订为 v3 时，**RC3 副本**只复制当前设计，冻结居中坐标并保留等边距。
命令行 `rc2-copy` 还会冻结孔距。两种副本均无撤销和重做历史，也不会把原件标为已保存。

### Test the pattern · 检查阵列

![Eight-hole fixture with the center selected in offscreen Qt / Qt 离屏实测，八孔夹具已选中顶出孔](images/nest-eight.png)

With the 90 × 60 mm pocket and `lift` centered on both axes, select `mount`. Keep two rows,
set three columns, rebuild and keep. Six mounting holes, the lift hole and the datum make eight.
Try three rows. The middle hole would overlap `lift`. Cancel, undo, save under a new name,
reopen and redo to recover eight holes.

在 90 × 60 mm 凹腔中，确认 `lift` 两轴均居中，再选 `mount`。保留两行，改为三列，重建并保留。
六个安装孔、顶出孔和定位孔合计八孔。再试三行，阵列中间孔会与顶出孔重合。取消修改，撤销上一步，
另存新文件，重开并重做，可恢复八孔。

Feature ZIP checks compare declared operations, constraints and measurements with the solved design,
including the bore count and binary STL record count. They do not establish who created a file or
prove the geometry of a substituted STEP file. Rebuild from a trusted design to verify geometry.

组合特征 ZIP 会按求解结果核对操作序列、约束、尺寸、孔数，并比对 STL 文件的面数。
这些检查不能认证文件来源，也不能证明被替换的 STEP 几何正确。验证几何请从可信设计重建。

## Move and resize in one revision · 一次调整凹腔位置与长宽

**New in RC5 · RC5 新功能**

![Seven bores follow the pocket while the datum stays fixed, Qt offscreen / Qt 离屏预览，七孔随腔移动，定位孔不变](images/pocket-fit.png)

Start with the eight-hole pattern above and select the `outline_seat` sketch.
Check **Move holes with pocket**. Set X to `4.8 cm`, Y to `8`, length to `74` and width
to `72` mm. Rebuild once. Moving the old pocket there first would cut into the datum.
Changing both dimensions at the old origin first would cross the plate boundary.
The editor validates the final sketch and its holes together.

从上面的八孔夹具开始，选择 `outline_seat` 草图，勾选 **随凹腔移动孔**。X 输入 `4.8 cm`，
Y 输入 `8`，长 `74`、宽 `72` mm。只需重建一次。按旧尺寸先平移会碰到定位孔，
在原位先改长宽又会越过板边。编辑器将最终草图和依赖孔作为一个整体检查。

- The six Ø4 holes now use X = 56, 85, 114 and Y = 16, 72 mm. The centered Ø8 lift hole moves
  to (85, 44). The Ø6 datum stays at (130, 40). Try X = 52.001 mm. The datum conflict
  blocks the preview without changing the confirmed history.
- Keep the revision, then try (42, 12) with size 80 × 60 mm. The lift follows to (82, 42).
  Undo twice, save the history under a new name, reopen and redo twice.
- 六个 Ø4 孔采用 X = 56、85、114 和 Y = 16、72 mm。居中的 Ø8 顶出孔移动到 (85, 44)，
  Ø6 定位孔仍在 (130, 40)。试将 X 改为 52.001 mm，定位孔冲突会阻止预览，已确认历史保持不变。
- 保留修改后，再试起点 (42, 12)、长宽 80 × 60 mm。顶出孔随之移到 (82, 42)。
  撤销两次，将历史另存为新文件，重新打开后重做两次。

Independent coordinates move by the change in origin. Existing center and equal-margin bindings
solve against the new rectangle. Fixed pitches stay fixed. Shared and driver-bound dimensions
cannot be overwritten by this operation. Undo restores the entire prior sketch and all its holes.

独立坐标随原点平移，已有居中和等边距约束按新矩形重算，固定孔距保持不变。
联动编辑不会覆盖共享或公式驱动尺寸。撤销可恢复整个草图及相关孔位。

Save the original eight-hole ZIP’s `design.forge` as `eight.json`. Use the pocket ID in the CLI.
将原八孔夹具 ZIP 中的 `design.forge` 另存为 `eight.json`，命令行使用凹腔标识。

```text
python -m forge features build eight.json --fit-pocket seat 48 8 74 72 -o fit.zip
```

Windows Qt offscreen and CLI exports matched the three-edit route (shorten, move, widen).
Gmsh 5.0.0 in a separate process read one STEP solid of 111246.601837 mm³ and a closed
2748-triangle STL of 111247.334047 mm³ from each. Both STEP readers use OCCT.

Windows Qt 离屏与命令行导出结果均与分三次修改（缩短、平移、加宽）一致。独立进程 Gmsh 5.0.0
分别回读出单个 STEP 实体 111246.601837 mm³ 和含 2748 个三角面的闭合 STL 111247.334047 mm³。
两个 STEP 读取器均使用 OCCT。

## Replace a fixture pocket and keep the holes · 更换凹腔并保留孔位

**New in RC5.** RC4 can open the resulting designs and histories.
RC4 lacks these editing controls. Save a separate history before switching builds.

**RC5 新功能。** RC4 能读取下列操作生成的设计与历史，RC4 尚无这些编辑按钮。
切换程序前请另存一份完整历史。

![Seven highlighted bores in the removal preview, Qt offscreen / Qt 离屏实测，移除凹腔预览中的七个高亮孔](images/pocket-transfer.png)

1. Start from the eight-hole fixture above. Select `seat` and choose **Remove pocket, keep holes**.
   Ordinary removal lists the dependent features and stops. The preview highlights the seven holes
   that will pass through 10 mm of stock instead of the 4 mm floor. Cancel once, then repeat and keep.
2. Add a pocket at (8, 16) mm, 60 × 64 mm, depth 4 mm. Check **Keep enclosed holes**.
   Only four of the six mounting holes fit. Keep both rows intact by changing the length to
   `9.8 cm`. Rebuild, check the seven highlighted bores and keep the revision.
3. Select the new pocket and set its depth to 7 mm. The seven bores now cross a 3 mm floor.
   The datum still passes through 10 mm. Undo, save as a new history, reopen and redo.

1. 从上面的八孔夹具开始，选中 `seat`，点击 **移除凹腔，保留孔位**。普通移除会列出依赖特征并停止。
   高亮的七个孔将从贯穿 4 mm 腔底变为贯穿 10 mm 基板。先取消，再重复操作并保留。
2. 添加凹腔，起点为 (8, 16) mm，长宽为 60 × 64 mm，深度为 4 mm。勾选 **保留腔内已有孔**。
   此时六个安装孔只有四个符合边距要求。将长度改为 `9.8 cm`，重建后核对七个高亮孔，再保留版本。
3. 选中新凹腔，把深度改成 7 mm。七个孔贯穿 3 mm 腔底，外侧定位孔仍贯穿 10 mm。撤销，另存历史，
   重开并重做。

Each confirmed transfer makes one revision. Hole IDs, array indices, XY and diameters stay fixed
during transfer. Centering and equal margins on transferred features freeze at their solved
coordinates and pitches. Undo restores the bindings. Other hosts and driver formulas are preserved.
A pocket must accept at least one complete group. Leave 1 mm between hole edges and pocket walls on
either side, and at least 1 mm of floor. These are geometric limits only.

每次确认转移只新增一个修订。转移当下，孔标识、阵列行列编号、XY 和孔径不变。转移特征的居中与
等边距会冻结为当前坐标和孔距，撤销可恢复原约束。其他宿主及公式驱动保留。接收孔位时至少要包含
一组完整的孔。腔内外的孔边距腔壁均须至少 1 mm，底厚至少 1 mm。这些限制仅用于几何判断。

### Follow a formula after removal · 移除后继续编辑公式

In **Case**, remove `well` while keeping its holes. Select the extrusion or array. The
`driver.thickness` input is still available because both height and offset depend on it.
Enter `0.4 cm` to get a 50 mm plate with the first hole at (16, 16) mm. Entering `=height`
instead creates a cycle and leaves the confirmed revision intact.

在 **壳体** 中移除 `well` 并保留孔位。选中拉伸或阵列，仍可修改高度和孔位偏移共同依赖的
`driver.thickness`。输入 `0.4 cm`，板高变为 50 mm，首孔位于 (16, 16) mm。
若输入 `=height`，界面会指出循环引用，已确认版本保持不变。

### CLI and geometry checks · 命令行与几何核对

Use the active `design.forge` from a feature ZIP as input. For the eight-hole example, save
that file as `eight.json`, then save the design from `through.zip` as `flat.json` in a fresh folder.
The ZIP holds one design. Keep the history JSON separately for undo.

从八孔夹具导出的 ZIP 中取出 `design.forge`，在新目录中另存为 `eight.json`。执行第一条命令后，
将 `through.zip` 中的设计另存为 `flat.json`。ZIP 只含当前设计，另存历史 JSON 才能撤销。

```text
python -m forge features build eight.json --release-pocket seat -o through.zip
python -m forge features build flat.json --adopt-pocket 8 16 98 64 4 -o reseated.zip
```

Gmsh 5.0.0 reopened the Windows Qt offscreen exports in a separate process. The STEP readers
share OCCT. Each part had one solid, eight cylindrical bores and 16 STL end rings. The six
Ø4 axes use X = 20, 57, 94 and Y = 28, 72 mm. The Ø8 axis is at (57, 50) and Ø6 at (130, 40) mm.

Windows Qt 离屏导出后，用独立进程的 Gmsh 5.0.0 实际回读。两条 STEP 路径共用 OCCT。
每件含一个实体、八个圆柱孔及十六个 STL 端环。六个 Ø4 孔采用 X = 20、57、94 与 Y = 28、72 mm。
Ø8 孔位于 (57, 50) mm，Ø6 定位孔位于 (130, 40) mm。

| Pocket depth / 腔深 (mm) | STEP (mm³) | STL (mm³) | STL triangles / 三角面 |
| ---: | ---: | ---: | ---: |
| 0 | 142460.619600 | 142462.054673 | 2732 |
| 4 | 117875.274424 | 117876.240928 | 2748 |
| 7 | 99436.265543 | 99436.880619 | 2748 |

## Compare an export against the open revision · 与当前修订对照

**New in RC6.** Open the trusted feature JSON in **Feature editor**.
Confirm or cancel any preview, then choose **Compare ZIP** beside the camera controls.
Select a previously exported feature ZIP. The editor reuses the confirmed build and leaves both
files, the history cursor and recovery state intact. A red target shows where the current model
expects a bore whose STL rim is missing or changed. Orbit or zoom to separate close markers.
IDs such as `cut2__r1c3` identify a feature, row and column in the reference revision.
They do not depend on OCCT face numbering. After resizing an array, verify the position too.

**RC6 新功能。** 在**组合特征**中打开可信的工程 JSON，确认或取消预览，
再点视角按钮旁的**对照 ZIP**，选择以前的组合特征导出包。对照复用已确认的重建结果，
保留两份文件、历史位置和恢复快照。红色靶标表示当前模型中应有的孔口，导入包的 STL
在该处缺少相应轮廓或轮廓有变化。可旋转或缩放查看密集标记。`cut2__r1c3` 表示参照修订中
特征 cut2 的第 1 行第 3 列。定位使用特征及行列编号，不依赖 OCCT 面序号。阵列数量变化后也应核对坐标。

![Qt offscreen, four moved bores on the locator / Qt 离屏实测，定位夹具的四个移位孔](images/compare-fixture.png)

Reproduce in a new output folder with the development environment. The test creates synthetic
parts and intentionally mismatched ZIPs. Keep them separate from production exports.
在开发环境中用新目录复现。此验收会生成合成零件和故意错配的 ZIP，请与正式交付件分开。

```text
python -I -B tools/feature_acceptance.py --compare --out out/locator
python -m forge features check out/locator/guide-c.zip --against out/locator/guide-history.json
python -m forge features check out/locator/guide-b.zip --against out/locator/guide-history.json
```

With `--against`, the CLI rebuilds the separate reference JSON at its saved cursor.
C returns 0. B returns 1 with four affected hole IDs in `changed_stl_rims`.
An invalid file or failed build returns 2. Plain `features check` checks internal integrity only.
Comparison checks the active design, exact STEP bytes and stored STL coordinates, oriented
surface boundaries, topology and signed volume. Triangle record order and a change of diagonal
inside an axis-aligned planar patch can pass. STEP is never executed or loaded into a CAD
reader from this ZIP. A byte difference alone does not prove a shape change. No markers means
no missing reference rim was localized. Always check the overall result. This does not verify
authorship, arbitrary CAD equivalence, load capacity or fitness for manufacture.

加 `--against` 时，命令行重建独立参照 JSON 中保存的活动修订。C 返回 0，B 返回 1，
`changed_stl_rims` 列出四处孔位。文件无效或重建失败返回 2。单用 `features check` 只查包内
完整性。对照检查活动设计、STEP 字节、STL 存储坐标、有向表面边界、拓扑和有符号体积。
三角面记录重排、坐标轴对齐平面内部换对角线均可通过。对照时不调用 CAD 内核解析外部包内的
STEP。单纯字节差异不能证明形状变化。没有靶标仅表示未定位到缺失的参照孔口，仍需查看总结果。
本检查不认证作者，也不判定任意 CAD 等价性、承载或制造适用性。

| Revision / 修订 | Ø6 XY (mm) | Ø4 array X (mm) / 阵列 X | STEP (mm³) | STL (mm³) |
| --- | --- | --- | ---: | ---: |
| A | 67, 39 | 20, 54, 88 | 119550.672648 | 119551.569002 |
| B | 68, 39 | 20, 54, 88 | 119550.672648 | 119551.569002 |
| C | 68, 39 | 22, 54, 86 | 119550.672648 | 119551.569002 |

Windows Qt offscreen exports reopened in Gmsh 5.0.0 in a separate process. Both STEP readers
use OCCT. Each solid measured 144 × 84 × 12 mm with six Ø4 bores at Y = 22 and 58,
one Ø6 bore through the 7 mm floor, and a full-depth Ø5 datum at (120, 41).
All three closed STL meshes had 2,748 triangles and 16 verified end rings.

Windows Qt 离屏导出后用独立进程的 Gmsh 5.0.0 回读。两条 STEP 路径均使用 OCCT。
每件为 144 × 84 × 12 mm 的单实体，六个 Ø4 孔分布在 Y = 22 和 58 mm，两排孔和 Ø6 孔穿透
7 mm 底板，(120, 41) mm 处 Ø5 定位孔贯穿全厚。三份闭合 STL 各有 2,748 个三角面，均核验了 16 个端环。

## Resize between opposing locator rows · 保持两侧定位孔边距

**RC6.** Select the pocket's explicit rectangle in **Feature editor**.
Check **Move holes with pocket**. Each eligible group follows the left and bottom edges by default.
Check **Right** or **Top** beside a group ID to follow the opposite wall on that axis.
Change the position and size together, preview and confirm. One undo restores the entire edit.
These choices apply to this edit only. The resulting coordinates are saved. Existing centering
and equal-margin axes remain automatic. Shared or formula-driven dimensions cannot be moved
implicitly. The CLI retains its original left/bottom behavior.

**RC6。** 在**组合特征**中选择有明确位置和尺寸的凹腔矩形草图，
勾选**随凹腔移动孔**。默认跟随左边和下边。在相应孔组标识旁选**右边**或**上边**，
再同时调整位置与长宽，预览后确认。一次撤销即可恢复整次修改。选边仅对本次编辑生效，
工程保存调整后的坐标。已有居中、等边距轴自动求解。联动不会隐式修改共用或公式驱动的坐标。
命令行仍按原来的左边和下边规则移动。

Run `python -I -B tools/feature_acceptance.py --edges --out out/cradle` in a fresh directory.
Open `cradle.json`, follow the right and top edges for cut3, then set X, Y, length and width
to 18, 14, 80 and 64 mm. Both rows keep 10 mm horizontal margins. The left pair keeps equal
vertical margins. The right pair keeps its 48 mm pitch and 12 mm top margin. A length of 24 mm
causes a collision. Cancel it to keep the original revision.

用上述命令在新目录生成夹具。打开 `cradle.json`，让 cut3 跟随右边和上边，
把 X、Y、长、宽改为 18、14、80、64 mm。左右两排分别距侧壁 10 mm，左排上下等距，
右排保持 48 mm 孔距和 12 mm 上边距。若长度改为 24 mm，两排孔会冲突，可取消并保留原修订。

## Persistent wall offsets · 持续边距

Open [the holder](../examples/holder.features.json). Change sketch1 length from 104 to 108 mm.
The last column moves from X = 112 to 116 mm, 12 mm from the right wall. Undo returns it to 112.
打开[定位夹具](../examples/holder.features.json)，将 sketch1 长度从 104 改为 108 mm。
末列孔从 X = 112 移到 116 mm，距右边仍为 12 mm。撤销后回到 112 mm。

**RC6, feature format v4.** In the feature editor select an existing
hole or array. Enter one of the expressions below in its local coordinate field and confirm
the preview. The offset runs from the wall to the **center** of the first or last hole along
that axis. All lengths accept units. A plain number replaces the link. Clearing the expression
freezes the current coordinate. Keep the complete JSON history in a new file before switching
versions. Recovery now uses separate v4 slots and leaves old v3 sessions untouched.

**RC6，组合特征格式 v4。** 选择已有单孔或阵列，在独立的坐标字段输入下列表达式，
预览并确认。边距从宿主边算到该轴的首孔或末孔**中心**。支持带单位输入。输入数字可替换绑定，
清空表达式则冻结当前坐标。换版本前将完整历史另存为新的 JSON。新编辑器使用独立的 v4 恢复文件，
保留旧 v3 会话，请从另存的历史打开旧设计。

| Axis / 轴 | Expression / 输入 | Distance / 距离 |
| --- | --- | --- |
| X | `=left 10` | Left to first center / 左边到首孔中心 |
| X | `=right 1.2 cm` | Right to last center / 右边到末孔中心 |
| Y | `=bottom 12` | Bottom to first center / 下边到首孔中心 |
| Y | `=top 9` | Top to last center / 上边到末孔中心 |

The link stores the host and group IDs, wall and offset. For a right link, the solver subtracts
the offset and (columns − 1) × pitch from the right wall X. Top works the same way for rows.
A symmetric pitch would depend on that same first coordinate. Freeze that pitch before
linking the far wall. A stale ID, wrong axis, collision or insufficient clearance rejects the edit.
Transferring a group to another host freezes its layout. The receipt records solved links under
`wall_offsets`. The one-edit **Move holes with pocket** controls skip linked axes.

工程保存宿主与孔组标识、边和距离。右边绑定的首孔 X 等于右边坐标减去边距，再减去
（列数 − 1）× 孔距；上边按行数同理。等边距孔距又取决于首孔坐标，同轴绑定远边前应先冻结孔距。
标识失效、轴向错误、碰撞或边距不足会拒绝修改。转移到另一宿主将冻结布局。收据的
`wall_offsets` 记录求解后的关系。单次“随凹腔移动孔”操作跳过已有持续绑定的轴。

RC5 rejects v4 histories. **RC3 copy** produces a separate active revision with wall offsets
and centering frozen and equal-margin pitch preserved. It omits undo and redo.
RC5 拒绝 v4 历史。**RC3 副本**只导出活动修订，冻结边距与居中，保留等边距孔距，不包含撤销和重做历史。

Run in a fresh folder. The last command checks the exported STL coordinates and volume without
using the Forge solver or a CAD reader. / 在新目录复现，最后一条命令独立检查 STL 孔位与体积。

```text
python -I -B tools/feature_acceptance.py --walls --out out/walls
python -m forge features build out/walls/holder-final.json -o out/walls/rebuilt.zip
python -I -B -S tools/wall_readback.py out/walls
```

## Transfer the opening and the hole row together · 同步移动开口与孔阵列

**RC9.** Keep the original full JSON from each version. The released RC8 reads this [v6 fixture](../examples/transfer.features.json). RC7 cannot open it. Neither reads v7 or v8 histories, including a v8 redo branch. Close the other editor before switching. RC9 uses a separate versioned v8 recovery slot. Roll back by opening your original backup. A frozen copy drops history and cannot represent an active orthogonal profile. A ZIP contains only the selected revision.

**RC9。** 请分版本另存完整历史 JSON。RC8 可读[原始 v6 夹具](../examples/transfer.features.json)，RC7 无法读取。两者均拒绝 v7 和 v8 历史，即使只有重做分支包含 v8。切换前关闭另一编辑器。RC9 使用独立的 v8 版本恢复槽。回退时打开旧版原始备份。冻结副本丢失历史，也无法表示当前正交轮廓。ZIP 只包含当前版本。

1. Open the fixture and edit the orthogonal sketch. Set E4 (right wall) to A and E6 (left wall) to B. Preview, commit and save as `transfer-start.json`.
2. Reopen the sketch. Enter **A = 144, B = 96** in mm. The opening now cuts into the first hole. Moving the row first would also fail because the old opening occupies the new hole positions.
3. In the same dialog choose **Include row · cut1**. Enter **X 14, Y 84, pitch 22, count 4**. Check the four Ø8 holes to the left of the opening. Preview and cancel once. Repeat and commit. Undo restores both walls and the original three holes in one step. Save under a fresh name, reopen and redo.
4. To test lost references, remove the opening at its floor E5. Preview stays disabled until you explicitly assign A then B to distinct edges. Cancel to keep the original.

1. 打开夹具，编辑正交草图。把右壁 E4 设为 A，左壁 E6 设为 B。预览、确认，另存为 `transfer-start.json`。
2. 再次编辑草图，输入 **A = 144、B = 96 mm**。新开口与第一孔冲突。先移动孔阵列也会失败，原开口占用了新孔位。
3. 在同一窗口选择 **同步修改单排孔 · cut1**，填写 **X 14、Y 84、孔距 22、列数 4**。核对开口左侧四个 Ø8 孔。先预览并取消，再重复并确认。一次撤销即可恢复两壁及原来的三个孔。另存新文件，重开后重做。
4. 选择底边 E5 移除凹口，检查失效提示。依次为 A、B 明确选择两条不同的替代边，完成前无法预览。取消可保留原件。

![Joint edit · 联合编辑，Qt offscreen](images/transfer.png)
![Both references lost · 两条引用失效，Qt offscreen](images/reassign.png)

Run the plan first. Substitute the full `guide_ref` for B_ID and `stop_ref` for A_ID. Use fresh output names. The joint edit supports one existing base row with 2–6 columns and unshared literal X, Y and pitch. Only directed orthogonal sketch edges are tracked. The row keeps its own dimensions after the edit. No automatic following or persistent solid-face naming is provided.

先运行 plan，用当前完整的 `guide_ref` 替换 B_ID，`stop_ref` 替换 A_ID。输出请用新文件名。联合修改只支持底板上已有的单排 2 至 6 列孔，X、Y、孔距须为独立直接数值。引用只追踪正交草图有向边。提交后孔位仍有自己的尺寸，不会自动跟随槽壁，也不提供通用实体面命名。

```sh
python -m forge features plan transfer-start.json
python -m forge features outline transfer-start.json --fit-row B_ID 96 A_ID 144 cut1 14 84 22 4 -o transfer-final.json
python -m forge features build transfer-final.json -o transfer-final.zip
python -m forge features check transfer-final.zip --against transfer-final.json
```

The independent STL check reads both exported stages from the same folder. It checks the opening at X 96–144 mm and the final through holes at X 14, 36, 58, 80 and Y 84 mm. Shifting all four by 2 mm leaves volume unchanged but fails the coordinate check. Separate Gmsh STEP import shares the OCCT kernel. Screenshots show Qt offscreen.

独立 STL 核验从同目录读取两阶段的 ZIP，核对最终开口 X 96–144 mm 和四个通孔中心 X 14、36、58、80，Y 84 mm。整排平移 2 mm 后体积不变，坐标检查仍会拒绝。Gmsh 单独导入 STEP，与 Forge 共用 OCCT 内核。截图来自 Qt 离屏运行。

```sh
python -I -B tools/feature_acceptance.py --transfer --out out/transfer
python -I -B -S tools/wall_readback.py out/transfer --transfer
```

## Keep an editable rollback · 保留可编辑的回退路径

**RC9.** Before switching versions, save full JSON under a fresh name and close the editor. Keep one backup per version. **Open copy** loads a working copy in memory. It does not create a backup on disk. Save As refuses existing files. Opening another file can replace this editor’s recovery checkpoint.

**RC9。** 切换版本前，请用新文件名另存完整 JSON，关闭编辑器。各版本分别保留备份。**打开副本** 将文件读入内存，不会自动创建磁盘备份。另存时若文件已存在会拒绝写入。打开其他文件可能替换当前版本的恢复快照。

| Plate history / 板件历史 | RC7 | RC8 | RC9 |
| --- | --- | --- | --- |
| v4 · 14 mm stock / 14 mm 板厚 | ✓ | ✓ | ✓ |
| v6 · top notch / 顶部凹口 | — | ✓ | ✓ |
| v8 · two directed edges / 双定位边 | — | — | ✓ |
| v8 · undo to v6 with redo / 撤销回 v6，仍可重做 | — | — | ✓ |

A dash means the reader does not support the full history. The version beside the tree covers **all revisions**, including redo. Undo changes the cursor and keeps later revisions in the file. If RC7 or RC8 suggests exporting a compatible copy, return to the matching saved JSON instead. The active orthogonal plate cannot be flattened to an RC3 copy. STEP, STL and the active ZIP cannot restore the edit sequence.

横线表示无法读取完整历史。特征树旁的版本取决于**所有修订**，包括重做分支。撤销只改变当前位置，之后的修订仍在文件里。即使 RC7 或 RC8 建议导出兼容副本，也请回到对应版本的原始 JSON。当前正交板件无法冻结为 RC3 副本，STEP、STL 和当前 ZIP 均无法恢复编辑过程。

![Undo to revision three of four. The file still requires v8. 撤销至第 3 步后仍需 v8。Qt offscreen](images/history-undo.png)

To reproduce with [the plate](../examples/clearance.features.json), change extrusion height from 12 to 14 mm in RC7. In RC8, open a copy and insert a notch on E3 of the rectangle. Save the 48 × 12 mm notch at X 48–96. In RC9, open a copy, mark E4 and E6 as A and B, then set them to 102 and 54 mm in one preview. Undo, save, reopen and redo. The shifted opening has the same volume. Check both wall coordinates.

使用[板件样例](../examples/clearance.features.json)复现。RC7 将拉伸高度从 12 改至 14 mm。RC8 打开副本，在矩形 E3 插入凹口，确认尺寸 48 × 12 mm、X 位置 48–96 mm 后另存。RC9 打开副本，在一次预览中把 E4、E6 设为 A、B，分别移到 102、54 mm。撤销、另存、重开并重做。开口平移后体积相同，请核对两面槽壁的位置。

## RC10 · Dimensioned notches / 约束开口

[Sketch dimensions / 草图尺寸约束](Sketch.md) adds a fixed orthogonal loop with simultaneous linear constraints. Save a separate v9 history and keep the original RC9 JSON. RC9 reads through v8 only.

固定正交轮廓可联立求解位置、间距、对齐和对称。请另存 v9 完整历史并保留原始 RC9 JSON。RC9 最高读取 v8。
