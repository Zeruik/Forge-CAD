# Read-only v15 source and two-slot overlay · 只读原档与双槽变更

> Historical experiment / 早期实验记录 · The limits below describe this tool at that stage. For the current development editor and full JSON workflow, see [Paired channels](Paired.md). 下文仅描述当时的实验工具，当前开发版操作与完整历史请参阅[双槽编辑](Paired.md)。

**Isolated experiment, based on 3cefb71.** The desktop editor still supports one round recess. No production history, recovery slot, package format or receipt has changed. The input is the synthetic 200 × 150 × 24 mm organizer with its pocket, two bores, window and right-hand −35.5° recess. The active design must equal this exact fixture. Different valid earlier histories are allowed. Changing even the source cursor requires the matching original bytes.

**独立候选，基于 3cefb71。** 正式编辑器仍限一条圆端槽。工程格式、恢复槽、安装包及收据均未修改。仅接受指定合成托盘的完整 v15 历史，活动修订必须精确等于带收纳仓、双孔、矩形窗和右侧 −35.5° 槽的 200 × 150 × 24 mm 样例。可有不同的旧修订。每份变更仅配对创建时的原始字节，移动源游标也会失配。

![Qt offscreen · preview before detaching B / Qt 离屏，解除联动预览](images/slot-bridge.png)

## Try the candidate · 操作

Use the existing development environment from this candidate's root. Choose new output names. Only use the supplied synthetic fixture. The first command creates an ordinary full v15 document. Each panel writes a separate overlay once. Always retain both files.

在本候选根目录使用已有开发环境，输出均选新名称。仅用合成样例。首条命令创建普通完整 v15 文档，每次面板会话只写一份独立变更。务必同时保留原件与变更文件。

```sh
python -B -m tools.slot_bridge old.json --fixture
python -B -m tools.slot_panel old.json pending.json
python -B -m tools.slot_panel old.json final.json --edits pending.json
python -B -m tools.slot_bridge old.json --edits final.json --export pair
python -B -m unittest tests.test_slot_bridge -v
```

1. Choose mirror, enter 50 for A and preview. The right bore blocks it. Preview 31 and cancel. The source remains at X 170.
2. Mirror again with A at 31. Preview and keep. A and B are at 169 and 31. Detach, set B to 34, preview, keep, undo and save changes.
3. Reopen the overlay, redo, set A to 32, preview, keep and save separately. B stays at 34. Export the active snapshot. STEP and STL contain no history.

1. 选镜像，A 输入 50，预览指向右孔冲突。改 31，预览并取消。原槽仍在 X 170。
2. 再次镜像，A 输入 31，预览并保留。此时 A、B 分别在 169 和 31。解除联动，B 改 34，预览、保留、撤销、另存变更。
3. 重新打开并重做，改 A 为 32，预览并保留，另存新变更。B 仍在 34。导出仅限活动版本，STEP、STL 不带历史。

## Graph and rollback · 参数图与回退

`lab.slot-bridge/1` references the SHA-256 of the complete original including redo. It stores its own cursor, 1–32 rows and a checksum. Hashes detect mismatches, not authorship. The initial row is fixed. Every revision including redo must solve before opening. Preview returns a new value. Cancel discards only that value. A committed edit after undo replaces only the overlay's redo tail. File creation uses the existing atomic, no-replace writer. To revert, reopen the untouched original. No overlay is applied automatically.

独立格式引用整份原档的 SHA-256，含重做分支，自带游标、1–32 条记录与校验值。校验值仅检测差异，不证明作者。首行固定，加载前逐行检查含重做的全部约束。预览产生新值，取消丢弃预览。撤销后确认新修改仅替换变更文件的重做尾部。沿用原子且禁止覆盖的写入方式。回退直接打开原件，不自动套用任何变更。

| Identity / 身份 | Driver / 驱动 | Effect / 影响 |
|---|---|---|
| A · tie_channel | Original directed right side E2 / 原有向右边 | X = 200 − inset, −35.5° |
| B · companion = null | Absent / 无副槽 | Single original tool / 原单槽 |
| B · companion = mirror | Reflect A at X 100 / 中线镜像 | X = 200 − A.X, +35.5° |
| B · dimension string | Left side E4 / 左边独立内偏 | X = inset, +35.5° |

Slot IDs are scoped to this source, independent of build or face order. Both retain Y 108, R5, length 60 and depth 6. Only the insets and dependency are editable. A and B stay in their respective halves. The original compiler checks each cut separately against the original host and fixed obstacles. The pair additionally checks the 1 mm material gap between finite spines after subtracting both radii. The view shows a plan preview, not a live 3D rebuild. Rebuild uses the CLI. There is no crash recovery or arbitrary edge editing in this candidate.

身份限于这份源文件，不按建模顺序或面顺序推断。Y 108、R5、总长 60、深 6 固定。只允许改内偏及联动关系，两中心不可越过中线。正式编译器分别检查各槽与原宿主、固定障碍物的关系，再检查有限轴段距离减去双半径至少 1 mm。面板提供顶视预览，实体重建在命令行执行。未接异常自动恢复或任意改边。

## Production inventory at 3cefb71 · 正式路径迁移清单

| Location under forge/ | Existing assumption / 当前绑定 | Required before integration / 接入条件 |
|---|---|---|
| features.py:31,408 · plugins.py:35 | Version dispatch ends at v15 / 格式白名单 | Separate negotiated design and routing versions / 设计与布槽分别版本化 |
| feature_history.py:22–35,569–650 · feature_editor.py:321,461,1006 | Maximum history version includes redo, v15 checkpoint, compatibility prompts / 重做、恢复、提示 | Preserve v8–v15 original JSON, separate future recovery and rollback, no lossy copy / 保全原件，隔离恢复，拒绝有损另存 |
| routing.py:38–215,292 · __main__.py:59,100–109 | One channel role, one datum hash per profile, prior size suggestion and replace-all CLI / 单角色、单基准、整组替换 | Revision-bound operations by slot ID, explicit tombstones and no stale defaults / 按槽与修订更新，显式删除，避免旧值复活 |
| sketch_linear.py:149 · splice.py:122 · splice_editor.py:32,117 | One datum remapped on resize and splice / 单边继承 | Validate every affected link atomically, require reselect on disappearing segments / 全依赖原子验证，失效重选 |
| feature_editor.py:610,832 · routing_editor.py:132–162 · outline_editor.py:43 | One form, last tool, one highlight / 单表单、末项、高亮 | Select by stable ID and distinguish linked, detached and invalid states / 按身份选择与显示状态 |
| impact.py:72–99 · impact_editor.py:49 | Shared channel dimensions and preferred tie_channel row / 共用驱动与首行 | Compare graph links even if geometry unchanged / 几何不变时也须显示拆分关系 |
| kernel.py:89,303,488 · inspector.py:178 · viewport.py:196,396 | Reserved ID, singleton unpack, half-cylinder display / 唯一操作和半柱面 | Group native faces by provenance and require unique exchange assignment / 原生归属加交换面唯一匹配 |
| features.py:561,575–600 · routing.py:219 | Two ends, final operation and one STL rim pair / 末项与单对槽壁 | Per-ID receipt, all rims and coverage checks for unknown extras / 逐槽收据、全轮廓覆盖并拒多余面 |

The candidate tests reverse cut and face order, missing, duplicated and near-coincident caps, wrong native ownership, equal-volume displaced cuts, corrupt redo, a different source with the same active geometry and refusal to overwrite. STEP is reimported via shared OCCT. The separate STL oracle uses the two disjoint fixture halves and checks bores, pocket, window, centres, angles, radii, depth, length and net volume. It cannot establish arbitrary topology identity. Next require a graph-native compiler and impact diff for changed references, then complete mixed-depth ring assignment and checkpoint fault tests before any merge.

候选测试覆盖交换刀序与面序、缺失、重复、近重合端面、错误归属、等体积错位、重做损坏、同活动几何不同原档及拒绝覆盖。STEP 共用 OCCT 回读。独立 STL 检查仅利用该样例的左右分区，并核对孔、仓、窗、中心、方向、半径、深度、全长与净体积。不能据此推断任意拓扑身份。下一步先实现直接编译多槽图与依赖变化比较，再补混合深度全轮廓分配和恢复故障测试，完成前不合并。
