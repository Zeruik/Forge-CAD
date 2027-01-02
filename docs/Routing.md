# Cable plate · 理线板

RC12 · Cable box and change impact. Preview which cuts move when a rim changes, choose a segment when splitting, and inspect the equations before keeping the revision. One blind channel can have square or round ends horizontally, or round ends vertically. RC11 reads through v11 and rejects histories containing v12 or v13 even in redo. Close the other editor and keep separate full JSON originals for v8–v13. Open Copy is in memory until saved. Undo cannot downgrade history. ZIP, STEP and STL omit it. RC12 feature recovery is separate. Its ordinary workbench shares recovery with dev16. Unsigned local evaluation preview.

RC12 · 理线盒与变更影响。修改边界时预览各开口的移动，拆边时选择继承段，确认前核对驱动方程。仅一条盲槽，可选水平或竖向圆端，保留水平方端。RC11 最高读 v11，含 v12、v13 重做记录的历史也会拒绝。关闭另一编辑器，分别保留 v8 至 v13 的完整 JSON 原件。打开副本后未保存仅在内存，撤销不能降级。ZIP、STEP、STL 不含编辑历史。RC12 的特征恢复槽独立，普通工程与 dev16 共用恢复目录。未签名，仅限本地评估。

RC11 and RC12 starter for a synthetic desktop cable plate. The rectangular window passes through the plate. The amber channel has a flat bottom and square ends. Choose either or both. The existing two mounting holes stay fixed.

RC11 和 RC12 桌面理线板示例使用合成尺寸。矩形窗贯穿全板，橙色盲槽为直线、平底、方端。可单选或组合，两处安装孔位置保持不变。

![Qt offscreen editing / Qt 离屏编辑](images/cable-routing.png)

## Round ends · 圆端盲槽（RC12）

RC12 adds a single horizontal blind channel with semicircular ends. The published RC11 supports square ends only. Keep v8–v11 originals. Use a fresh JSON name for v12 and close the other editor first. The previous horizontal-only build used a separate v12 slot. RC11 rejects a v12 history even when only redo contains the rounded cut. Switching back to square ends changes the active design only. A geometry ZIP does not preserve undo history.

RC12 支持一条水平、平底、两端为半圆的盲槽。已发行 RC11 仅支持方端。关闭另一编辑器，保留 v8 至 v11 原件，v12 请另存完整 JSON。此前仅支持水平槽的开发版使用 v12 恢复槽。即使只有重做分支含圆端，RC11 仍拒绝整份 v12 历史。切回方端只改变当前设计。几何 ZIP 不保留撤销记录。

![Round channel on the desktop tray, Qt offscreen / 桌面收纳盒圆端槽，Qt 离屏](images/round-channel.png)

1. Choose **New cable box**. Select the outline and open **Window / blind channel**. Change **Ends** to **Round**. Preview and keep. The end radius is 3 mm. Undo and redo.
2. Under **Twin circular ports**, set row 2 to `R - L = 76` and keep. Return to the channel. Try 24 mm depth, 95.5 mm width or 44 mm rise one at a time. Reset each invalid value before continuing.
3. Enter 14 mm extension per end, 10 mm width, 24 mm rise and 6 mm depth. Preview, cancel, then repeat and keep. The centers are (53,128) and (147,128), radius 5, floor Z = 18 mm. Save the JSON, reopen and export.

1. **新建理线盒**，选中轮廓，进入**矩形窗 / 平底盲槽**。将**端部**改成**圆端**，预览并保留。初始半径 3 mm，试用撤销与重做。
2. 在**双圆开口**将第 2 行改为 `R - L = 76` 并保留。返回盲槽，分别尝试槽深 24、槽宽 95.5、上移量 44。每次先恢复原值再试下一项。
3. 两端各延伸 14，槽宽 10，上移量 24，深度 6。预览后取消，再重复并保留。圆心为 (53,128) 和 (147,128)，半径 5，槽底 Z = 18 mm。另存完整 JSON，重开并导出。

```sh
python -m forge features outline examples/cable-box.features.json --routing examples/cable-box.round.json -o round.json
python -m forge features plan round.json
python -m forge features build round.json -o round.zip
python -m forge features check round.zip --against round.json
```

The [request](../examples/cable-box.round.json) is pinned to the original box. Replace the revision when editing another state. To retain the channel on a v12 edit, explicitly set `channel.ends` to `round` or `square`. The same `tie_channel` follows the L/R roles. Width b sets radius b/2. Total length A = R−L+2×extension. The straight span A−b, remaining floor and web must each be at least 1 mm. Removed volume is depth × [(A−b)b + πb²/4]. Clearance uses distance to the center segment minus radius. This is a drawing constraint, without structural validation.

[请求文件](../examples/cable-box.round.json) 对应原始盒体。编辑其他状态前须更新 revision。v12 修改时保留槽必须显式指定 `channel.ends` 为 `round` 或 `square`。同一 `tie_channel` 始终引用左右圆心。槽宽 b 决定半径 b/2，总长 A = R−L+两倍延伸量。直段 A−b、剩余底厚和间隙均至少 1 mm。去除体积为槽深 × [(A−b)b + πb²/4]。按中心线段距离减半径计算间隙，仅用于几何约束。

An independent binary STL reader checks both half-rims at two heights, tangent lines, generators and volume. A 3 mm shift changes the measured rims despite identical analytic volume. The v12 bundle check also inspects the slot in the STL. It does not rebuild STEP. Gmsh STEP readback uses the OCCT family. Sloping slots, general sketch solving and persistent solid-face naming are outside this scope.

独立二进制 STL 读回检查上下两层半圆边界、相切直边、母线和体积。平移 3 mm 的错件解析体积相同，边界测量仍可识别。v12 验包也会检查 STL 槽壁，不重新构建 STEP。Gmsh 的 STEP 回读仍共用 OCCT 家族。未支持斜槽、通用求解或任意实体面持久命名。

## Desktop cable box / 桌面理线盒

In the feature editor, click **New cable box**. This starts a single 200 × 150 × 24 mm solid with a front storage pocket and a solid rear strip. The blue floor is 4 mm above the base. White areas pass through, and the amber channel has a floor. The same starter is available as [editable JSON](../examples/cable-box.features.json).

在组合特征编辑器点**新建理线盒**。单体尺寸为 200 × 150 × 24 mm，前部收纳仓的蓝色底面距底板下表面 4 mm，后部为实心理线区。白色代表贯穿，橙色为有底的直槽。也可打开[可编辑示例](../examples/cable-box.features.json)。

![Restored cuts in Qt offscreen / 离屏 Qt 恢复两处开口](images/cable-box.png)

1. Select the outline. Under **Twin circular ports**, set row 2 to `R - L = 76`. Preview and keep. The two centers move to (62,104) and (138,104).
2. Under **Window / blind channel**, try a window drop of 34. The window would enter pocket `cut1`. Set drop to 25 and length to 46. Set channel extension to 14 per end and depth to 6. Preview and cancel once, repeat and keep.
3. Uncheck the window, preview and keep. Then uncheck the channel and keep. Undo and redo. Save a new full JSON, open it and recheck both groups. The dialog proposes the last dimensions for each group from earlier retained revisions of the same port pair. Verify before keeping. Deleting the pair ends inheritance. Redo-only revisions are ignored. A single design without such history only has defaults.
4. Export the restored design. Its window starts at (77,73,0) and measures 46 × 12 × 24. The channel starts at (48,124,18) and measures 104 × 6 × 6. The storage pocket starts at (8,8,4) and measures 184 × 56 × 20. All coordinates are in mm.

1. 选轮廓，进入**双圆开口**，将第 2 行改为 `R - L = 76`，预览并保留。圆心移至 (62,104) 和 (138,104)。
2. 进入**矩形窗 / 平底盲槽**，窗口下移量填 34，观察与收纳仓 `cut1` 的冲突。下移量改 25，长度改 46。槽两端各延伸 14，深度 6。先预览取消，再重复并保留。
3. 取消勾选矩形窗，预览保留。再关闭盲槽并保留。撤销、重做，另存完整 JSON，重开后重新勾选两组。程序从当前分支仍保留的早期修订中分别取回上次尺寸，确认数值再保留。删除双圆会中断继承。不会使用重做分支。单独设计没有这些历史时只能使用默认值。
4. 重新导出。窗口起点 (77,73,0)，尺寸 46 × 12 × 24。槽起点 (48,124,18)，尺寸 104 × 6 × 6。仓起点 (8,8,4)，尺寸 184 × 56 × 20。单位均为 mm。

**Keep the originals.** Open copy loads a working document into memory. Automatic recovery does not create a named backup. Save As to a fresh JSON path for each of RC9 v8, RC10 v9 and RC11 v10/v11 and RC12 v12/v13. Undo leaves redo in history and cannot downgrade the file. ZIP, STEP and STL cannot restore the editable timeline.

**保留原件。** 打开副本只把工作文档载入内存。自动恢复不能代替具名备份。RC9 v8、RC10 v9、RC11 v10/v11 和 RC12 v12/v13 的完整历史应分别另存为新 JSON。撤销仍留有重做记录，无法降级。ZIP、STEP、STL 均不能恢复完整编辑历史。

### Measurement / 测量

The final analytic volume is 200×150×24 − 184×56×20 − 46×12×24 − 104×6×6 − 225π×24 = 479963.399671 mm³. Independent binary STL measurements found 479973.862221 mm³ due to faceting. Moving the front pocket 3 mm right preserves both volumes but fails the corner check at (8,8,4). A separate Gmsh process read STEP with the same OCCT kernel family. The workflow uses synthetic geometry and Qt offscreen.

最终解析体积为 479963.399671 mm³。独立解析二进制 STL 得到 479973.862221 mm³，存在三角近似误差。前仓右移 3 mm 后两种体积均不变，但角点 (8,8,4) 检查能拒绝错件。Gmsh 在单独进程回读 STEP，仍共用 OCCT 内核家族。只验证合成几何和 Qt 离屏操作。

## Cable plate / 理线板操作

1. Create a fresh pair with the first command below. In the feature editor load `pair.json`, select the outline, then **Window / blind channel**. The two groups can be toggled separately. Clearing both on an existing layout previews removal.
2. Enter a depth of 8 mm on the 8 mm plate. Preview is blocked. Restore 3 mm. Try a window drop of 8 mm to see the conflict with `port_left`. Restore 27 mm. Preview the solid and cancel, then preview again and commit.
3. Edit sketch rows 2 and 5 to `E2 = 21 cm` and `E3 - E5 = 20`. Edit port rows 2–5 to `R - L = 62`, `Y - E5 = -34`, `DL = 26`, `DR = 18`. Commit each preview.
4. Set window length, width, drop to 40, 14, 26. Set channel extension per end, width, rise and depth to 12, 8, 24, 4. Check the coordinates below. Undo, redo, save a fresh full JSON, reopen and export.

1. 用下方第一条命令生成新文件。在组合特征编辑器打开 `pair.json`，选择轮廓，进入**矩形窗 / 平底盲槽**。两组可独立勾选，已有开口时全不选可预览移除。
2. 在 8 mm 厚板上输入槽深 8，预览应禁用。改回 3，再将窗口中心下移量设为 8，观察与左圆的冲突。恢复 27，预览实体后取消，再预览并确认。
3. 按英文步骤 3 的方程分别修改草图第 2、5 行和双圆第 2 至 5 行，每次预览后确认。
4. 将矩形窗长度、宽度、下移量设为 40、14、26。将盲槽每端延伸、宽度、上移量、深度设为 12、8、24、4。核对下表，再撤销、重做、另存完整 JSON、重开并导出。

| mm | Initial / 初始 | Edited / 修改后 |
|---|---|---|
| L, R, Y | 66, 114, 48 | 74, 136, 46 |
| Window XYZ + size / 窗起点及尺寸 | (73,15,0) 34×12×8 | (85,13,0) 40×14×8 |
| Channel XYZ + size / 槽起点及尺寸 | (56,68,5) 68×6×3 | (62,66,4) 86×8×4 |

## CLI

```sh
python -m forge features outline examples/desk.features.json --ports examples/desk.ports.json -o pair.json
python -m forge features outline pair.json --routing examples/desk.routing.json -o routed.json
python -m forge features plan routed.json
python -m forge features build routed.json -o routed.zip
python -m forge features check routed.zip --against routed.json
```

The routing request replaces the entire set. Copy the current plan's revision and supply the desired groups as in the sample. For removal send only revision and `"remove": true`. Both centers use (L+R)/2. Window Y is Y−drop, channel Y is Y+rise, channel length is R−L+2×extension. Each enabled group needs all of its positive length strings. No free coordinates or second length driver for the channel. Keep 1 mm clearance and floor, with length greater than width for the channel. Remove dependent cuts before deleting the pair.

请求按当前 plan 的 revision 整组替换，仅保留需要的组。全部移除只提交 revision 与 `"remove": true`。两者中心 X 为 (L+R)/2，窗口中心 Y 为圆心高度减下移量，槽中心 Y 为圆心高度加上移量。槽长为 R−L+两倍延伸量。所有启用尺寸都要填正长度字符串，不能另填坐标或槽长。间隙和槽底至少 1 mm，槽长大于槽宽。先移除关联开口才能删除双圆。

Keep v9 and v10 originals. Save v11 separately even after undo because redo may contain routing. RC11 uses its own recovery slot. ZIP contains only the active design. RC10 cannot open v10 or v11. These are fixed semantic roles on a dimensioned orthogonal plate. In RC11, rounded slots, arbitrary face naming, general sketch solving and structural validation are outside this workflow.

保留 v9、v10 原件。撤销后仍可能含 v11 重做记录，务必另存完整 JSON。RC11 使用独立恢复槽。ZIP 只含当前设计。RC10 无法打开 v10、v11。这里只支持标注尺寸的正交板上固定角色的组合，RC11 未实现圆端槽、任意实体面持久命名、通用草图求解或结构验证。

## Vertical pencil recess · 竖向笔槽（RC12）

![Vertical channel with E2 selected, Qt offscreen / 竖槽选中 E2，Qt 离屏](images/vertical-channel.png)

Open the cable box, select its outline and edit cable routing. Choose **Vertical · round**, then select E2 at X 200. Set inward distance 20, centre Y 106, total length 60, width 8 and depth 5 mm. Preview and commit. Change the sketch rule to `E2 = 216`. The centre moves from X 180 to 196 while Y stays fixed. Try offset 78 to see the right port conflict. Change to 22, Y 108, length 64, width 10 and depth 6. Cancel the solid preview to keep the previous state, or commit to obtain the illustrated result.

打开理线盒，选中轮廓，进入理线开口。选择**竖直 · 圆端**，选 X 为 200 的 E2。内偏至轴线 20，中心 Y 106，总长 60，宽 8，深 5 mm。预览并确认。草图改为 `E2 = 216` 后，中心 X 从 180 跟到 196，Y 不变。试填偏距 78 可看到右圆冲突。改为偏距 22、Y 108、长 64、宽 10、深 6。取消实体预览会保留原状态，确认则得到图中结果。

```sh
python -m forge features outline examples/cable-box.features.json --routing examples/cable-box.vertical.json -o side.json
python -m forge features plan side.json
python -m forge features build side.json -o side.zip
python -m forge features check side.zip --against side.json
```

The [request](../examples/cable-box.vertical.json) produces the first step. Use the current plan revision and its vertical edge reference for each new request. One channel replaces the previous channel. The two placement inputs are inward X distance and absolute Y. The axis is fixed to 90°, and radius is half the width. Together with tip-to-tip length, width and depth this fully defines the recess. Allow at least 1 mm for straight span, floor, wall gaps and both projected end margins. An upward edge offsets left, a downward edge right. The stored reference includes the profile and directed endpoints. A split follows only the explicitly retained segment. A missing or too-short segment blocks the change. Reselect before merging away a reference. The reference defines a coordinate, without promising continuous material between the edge and slot.

[请求文件](../examples/cable-box.vertical.json)生成第一步。再编辑须使用当前修订和对应竖边引用。仅有一条槽，新方向替换原槽。位置由向内的 X 距离和绝对 Y 决定，方向固定 90°，半径为宽度的一半。给出两端总长、宽和深后无剩余自由度。直段、底厚、周围间隙和两端在基准边投影内的余量均至少 1 mm。上行边向左偏，下行边向右偏。保存轮廓和有向端点，拆分仅继承明确保留段。段消失或过短时拒绝修改，合并前请先重选。基准只定义坐标，不保证槽与基准之间全为实体。

The final two cap centres are (194, 81) and (194, 135), R5, floor Z18. The separate STL reader checks both rims, tangents, depth, ports, cuts and volume. A 3 mm translation has the same volume. STEP readback shares OCCT. This is a constrained orthogonal feature, without free rotation, arbitrary face naming or physical validation.

最终端心 (194, 81) 和 (194, 135)，R5，底 Z18。独立 STL 读取器检查上下弧、切线、深度、双圆、开口和体积。平移 3 mm 的错件体积相同。STEP 回读共用 OCCT。本功能限正交方向，不提供任意旋转、通用实体面命名或实物验证。

Keep separate full JSON originals for v8 through v12. RC12 uses its own v13 recovery slot. Save a new JSON even after opening a copy. Undo retains redo and cannot downgrade a v13 history for v12 or RC11. Geometry exports omit history.

v8 到 v12 各自保留完整 JSON 原件。RC12 使用独立 v13 恢复槽。打开副本后仍需另存新 JSON。撤销保留重做记录，不能将 v13 历史降级给 v12 或 RC11。几何导出不含历史。

## Review the impact before keeping a revision · 确认前核对变更影响

In a cable layout, click **Impact** beside the view controls. Open it again during a rebuilt preview. Compare each cut with the confirmed revision, then return to cancel or keep. The Sources tabs show the sketch rules, driving equations and named inputs. Use the same two full JSON files at the command line.

在理线盒视图控制旁打开**变更影响**。重建预览后再打开，对照已确认版本，返回后取消或保留。来源页列出草图规则、参与求解的双圆方程和开口输入。命令行可直接使用两份完整历史的活动修订。

```sh
python -m forge features plan side.json --impact grown-side.json
```

1. Save the first vertical example as `side.json`. Change E2 from 200 to 216 mm. Before confirming, check that the slot follows by 16 mm, the two ports and window by 8 mm and the pocket by zero. Keep and save as `grown-side.json`. Apply the final dimensions above.
2. Split E2 inward at 24 mm, width 10 and depth 5. The first segment is too short. Explicitly inherit the last segment. The slot reference becomes E6. The listed cuts retain their geometry even though the **outer outline changes**. Cancel to discard the notch or keep it to continue.
3. In routing, select E8 on the left. Only the slot moves, from X 194 to X 22. Check before keeping. A missing segment requires returning to a valid revision and explicitly selecting a surviving edge.

![Qt offscreen · inherited edge](images/impact-en.png)

1. 将首步竖槽另存为 `side.json`。把 E2 从 200 改至 216 mm，确认前检查槽移动 16 mm，双圆和窗各移动 8 mm，仓不动。保留后另存为 `grown-side.json`，再按上文调到最终尺寸。
2. 从 E2 起点偏移 24 mm，向内开宽 10、深 5 mm 的凹口。前段过短，请明确选择后段继承。竖槽改引 E6。此时**外轮廓已变**，表内各开口几何不变。可取消凹口，也可保留后继续。
3. 在理线开口中重新选择左壁 E8。只有竖槽从 X 194 移至 X 22。确认前核对，若原边已消失，退回有效修订再明确选取保留边。

![Qt 离屏 · 加宽预览](images/impact-zh.png)

Brackets give exact coefficients of resolved edge coordinates for the paired ports and linked cuts, holding the other coordinates fixed. They can cancel. Changing pitch alone does not move a centred window. Read the actual values for simultaneous edits. Pocket rows identify immediate dimension fields. This report covers the named cuts only. It does not certify the outer profile, unrelated holes or exported solids. The two Qt offscreen views use saved synthetic revisions.

方括号给出其余边坐标固定时，双圆及关联开口对已求解边坐标的精确系数。贡献可抵消，例如只改孔距时，居中窗不移动。多项同时改动时应核对实际前后值。收纳仓列出直接尺寸字段。报告只覆盖所列开口，外轮廓、其他孔和导出实体须分别检查。两张图由保存的合成修订在 Qt 离屏视图中生成。

## One inclined recess · 单条斜向笔槽（v14）

![Qt offscreen · inclined pencil recess / Qt 离屏斜槽预览](images/inclined.png)

Open **New cable box**, select the outline and edit routing. Choose **Inclined 3:4**, then E2 at X 200. Enter inward offset 30, centre Y 108, tip-to-tip length 60, width 10 and depth 6 mm. Preview and cancel once. Preview again and keep. Save a fresh full JSON. Change to **3:-4** and open **Impact** before keeping. The end-centre displacement changes from (30, 40) to (30, −40) mm while volume and the 40 × 50 mm envelope stay fixed. Check the direction before exporting.

打开**新建理线盒**，选中轮廓并编辑理线开口。选**斜向 3:4** 和 X 为 200 的 E2，输入内偏距 30、中心 Y 108、总长 60、宽 10、深 6 mm。先预览并取消，再预览并确认，另存完整 JSON。改选 **3:-4** 后打开**变更影响**。两端圆心的位移从 (30, 40) 变成 (30, −40) mm，体积和 40 × 50 mm 外接范围都不变。导出前请核对方向。

```sh
python -m forge features outline examples/cable-box.features.json --routing examples/cable-box.inclined.json -o rise.json
python -m forge features plan rise.json
python -m forge features build rise.json -o rise.zip
python -m forge features check rise.zip --against rise.json
```

To edit again, use the new plan's revision and directed edge ref in a copy of the [request](../examples/cable-box.inclined.json). For v14 use `axis = inclined` with `slope` set to the string `3:4` or `3:-4`. Each direction runs left to right. Missing sign selection, extra angle inputs, square ends, stale references or a disappearing segment block the edit. Retain a long enough segment explicitly or cancel and reselect before merging.

继续编辑时请复制[请求文件](../examples/cable-box.inclined.json)，更新为本次修订及对应的有向边引用。v14 指定 `axis = inclined`，`slope` 字符串只能为 `3:4` 或 `3:-4`，统一从左向右读。方向缺失、重复给角度、方端、失效引用或基准段消失都会阻止提交。拆边须明确保留足够长的段，合并前可取消并重新选边。

**Constraint model.** A planar capsule needs five continuous values (centre X and Y, angle, length, width) plus cut depth. The directed vertical datum and inward distance fix X. Y is absolute. A 3-to-4 magnitude alone admits two mirror solutions. The selected sign fixes the final direction, leaving zero continuous freedom when the dimensions are valid. The unit vector is (3, ±4)/5. End centres are the centre plus and minus half of (length − width) times this vector. The example gives (155, 88) and (185, 128), R5, floor Z18. Local tool dimensions are rotated about the centre. The receipt's xyz_lwd_mm reports the world envelope.

**约束模型。** 平面槽有中心 X、Y、角度、长、宽五个连续量，另加切深。有向竖边与内偏距确定 X，Y 为绝对值。只给方向比的绝对值有两个镜像解，指定符号并给齐合法尺寸后连续自由度为零。单位方向向量为 (3, ±4)/5，端心为中心加减 (总长 − 宽度) 的一半乘该向量。样例端心为 (155, 88)、(185, 128)，R5，底面 Z18。建模使用绕中心旋转的局部尺寸，收据 xyz_lwd_mm 记录世界坐标外接范围。

Straight span, floor thickness, projected end margins and material gaps must each reach 1 mm. Clearance is measured from the finite centre segment to the outline, bores and rectangles with radii subtracted. The independent STL reader recovers the axis from the floor tangents and checks both rims and depth. STEP readback shares OCCT. This subset supports one recess on a dimensioned orthogonal cable layout. No free angle, general sketch solver or structural validation.

直段、底厚、沿基准边的投影端距和实体间隙均须至少 1 mm。净距按有限轴段到轮廓、圆孔和矩形的最短距离扣除相应半径。独立 STL 读取器从槽底切线恢复方向，并核对上下弧和深度。STEP 回读共享 OCCT。此子集仅支持正交理线盒上的一条笔槽，不支持任意角度、通用草图求解或结构验证。

**History v14.** RC13 uses the F1912 feature recovery slot. Keep full v8–v13 JSON originals. RC12 rejects v14 even if only redo contains the inclined slot. Open Copy remains in memory until saved. Undo cannot downgrade history. Geometry exports omit history.

**v14 历史。** RC13 使用 F1912 组合特征恢复槽。请保留 v8 至 v13 各自的完整 JSON 原件。仅重做分支含斜槽时 RC12 也拒绝 v14。打开副本未保存时仅在内存，撤销不能降级，几何导出不含编辑历史。

## Edit a bounded angle · 编辑受限角度（v15）

![Qt offscreen · 35.5 degree cable recess / Qt 离屏理线盒角度预览](images/degrees.png)

Keep a separate copy of the complete history first. In the same cable box, select **Angle from +X** and keep E2, offset 30, Y 108, length 60, width 10 and depth 6 mm. Type **35.5**. The upper end moves right. Cancel the solid preview and check that the previous revision remains active. Preview again and keep it. Try **80**, undo, then enter **-35.5** to slope down toward the right. Save a new JSON before opening a copy. Compare the drawing and signed ΔY in Impact. Both mirror images remove the same volume.

先另存完整历史。在上述理线盒中选择 **从 +X 量角**，保留 E2、内偏 30、中心 Y 108、总长 60、宽 10、深 6 mm。输入 **35.5**，右端升高。取消实体预览，检查仍为原修订。再次预览并保留，试改 **80**，撤销后输入 **-35.5**，右端下降。另存新 JSON 后再打开副本。两种镜像切除的体积相同，请核对图形与影响面板中 ΔY 的符号。

**Domain.** Enter 10 through 80 degrees in either direction at 0.1° resolution. Positive rises toward the right. No wrapping, clamping or rounding. For horizontal and vertical cuts use their own controls. A 10° angle at the original offset places the cut too close to the rim. Try offset 32 and Y 117. An inward offset of 55 at 35.5° and Y 108 overlaps the right port. The selected edge drives X only. Changing angle keeps the centre, straight span L − 2R, radius and floor fixed. With u = (cos θ, sin θ), cap centres are C ± (L/2 − R)u. Projected size on either axis i is 2R + (L − 2R)|uᵢ|. Recheck the full segment and both ends after every edit. The direction is dimension-driven with no remaining continuous freedom.

**范围。** 角度绝对值 10 至 80 度，步进 0.1°，正值向右上。拒绝越界或多余小数位，不折返、不截断。水平和竖直使用各自的选项。原偏距改成 10° 会侵入边缘留量，可改内偏 32、中心 Y 117。35.5°、Y 108、内偏 55 会与右孔冲突。所选竖边仅驱动 X。转角保持中心 C、直段 L − 2R、半径 R 与底厚。单位方向 u = (cos θ, sin θ)，两端心为 C ± (L/2 − R)u，各轴投影尺寸为 2R + (L − 2R)|uᵢ|。每次修改均检查整条轴段和两端。尺寸给齐后连续自由度为零。

Copy the [routing request](../examples/cable-box.inclined.json) and replace only the slope string with `35.5deg`, `-35.5deg` or `80.0deg` for the original cable box. Use exactly one decimal digit and no plus sign. Update revision and edge together for subsequent CLI edits. The ratio 3:4 remains exact in v14. Converting it to 53.1° changes geometry. RC13 uses the F1912 feature slot for v15 too. Prior editors reject v15 even when undo leaves an angle only in redo. Keep complete v8–v14 JSON files separately. Opening a copy is in memory until saved. STEP and STL contain no history.

对原理线盒复制[请求](../examples/cable-box.inclined.json)，仅把 slope 字符串替换为 `35.5deg`、`-35.5deg` 或 `80.0deg`，恰好一位小数且不写正号。后续命令行编辑同时更新修订与边引用。旧 v14 精确保留比例 3:4，换成 53.1° 会改变几何。RC13 读取 v15 也使用 F1912 组合特征恢复槽。即使角度仅在重做分支，旧编辑器也拒绝 v15。请分别保存 v8 至 v14 完整 JSON 原件。打开副本未保存时仅在内存。STEP 和 STL 不含历史。
