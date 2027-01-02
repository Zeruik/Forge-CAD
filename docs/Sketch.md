# Orthogonal dimension graph · 正交草图尺寸图

RC10 · F16.1 and F16.2. RC9 edits individual coordinates directly. Changing a plate span leaves its notches in place. A directed dependency tree could calculate a distance from a fixed side, but two unknown walls sharing a width and a midpoint form simultaneous equations. An iterative nonlinear solver would require initial guesses, convergence rules and a larger test surface. This editor instead solves a bounded linear system. It keeps the existing outline and solid checks.

RC10 · F16.1 与 F16.2。RC9 直接修改边坐标，改变板宽时凹口不会自动保持对称。单向依赖树适合从基准边推算间距，但共用一个宽度和中线的两条未知边需要联立求解。非线性迭代需要初值和收敛策略。这里选择有界线性系统，沿用原有轮廓和实体检查。

## Contract · 约定

One variable per directed edge (X on vertical edges, Y on horizontal edges), 4–20 edges, 0–40 equations. Horizontal and vertical directions already enforce parallelism and perpendicularity. One equation per line. Use edges of the same axis within an equation. No expression evaluation.

每条有向边对应一个变量，竖边用 X，横边用 Y。支持 4–20 条边，最多 40 条方程。正交方向已限定平行与垂直。每行一式，同一式中只引用同轴边。输入不执行代码。

| Input / 输入 | Meaning / 含义 |
| --- | --- |
| E2 = 20 cm | Absolute position / 绝对位置 |
| E4 - E6 = 32 mm | Directed distance / 有向间距 |
| E7 = E3 | Same coordinate / 坐标相等 |
| E4 + E10 = E2 + E12 | Same midpoint / 共用中线 |

Normalize lengths to mm, then eliminate with rational arithmetic on the decimal values. Reject contradictory rows, redundant rows and remaining free variables. The rank covers the linear equations only. Even a unique solution must pass direction, closure, clearance, feature and native CAD checks. No auto-fixing, no auto-deletion of redundant constraints.

长度换算为毫米后，对十进制值做有理数消元。矛盾、冗余及仍有自由变量均禁止提交。秩只描述线性方程，唯一解还需通过方向、闭合、余量、下游特征和原生 CAD 检查。不会自动补尺寸或删约束。

Feature and history v9 store the graph, direction sequence and solved loop. Recompute and compare on load. Edge numbers have meaning only in this fixed sketch. Use the dedicated notch transaction below for topology changes. Other topology edits require undoing to the unconstrained sketch. The separate RC10 v9 recovery slot leaves RC9's v8 slot intact. Keep the old full JSON. RC9 cannot open v9 even when the new sketch is only in redo.

特征和历史 v9 保留约束图、方向序列与解出的闭合轮廓，读取时重新求解核对。边号只在当前固定草图中有效。添加尺寸后可使用下方开口事务，其他拓扑修改需要撤销到之前的无约束草图。RC10 的 v9 恢复槽独立于 RC9 的 v8 槽。请保留旧版完整 JSON。即使只有重做分支包含 v9，RC9 也无法打开。

## Try the two-slot fixture · 双槽定位板

Open `examples/symmetric-seat.solved.json` in the feature editor, select the first outline and choose **Sketch dimensions**. This sample starts with the equations already entered. To keep an unconstrained revision for undo, open `symmetric-seat.features.json` and replace the fixed rows with the equations in `symmetric-seat.rules.json`, or use the CLI below.

在特征编辑器中打开 `examples/symmetric-seat.solved.json`，选中第一个轮廓并点击 **草图尺寸约束**。这个样例已填好方程。如需通过撤销返回未加约束的轮廓，请打开 `symmetric-seat.features.json`，将固定坐标逐行替换为 `symmetric-seat.rules.json` 中的方程，或使用下方命令。

| Row / 行 | Replacement / 新值 | Effect / 作用 |
| --- | --- | --- |
| 2 | E2 = 22 cm | Plate span / 板宽 |
| 7 | E3 - E5 = 26 | Both cut depths in plan / 两槽平面深度 |
| 11 | E6 - E8 = 80 | Central web / 中间区域宽度 |
| 12 | E4 - E6 = 36 | Both slot widths / 两槽宽度 |

Preview the solid. Cancel to preserve the original, or commit once and save a new full JSON. Check that the slots span X = 34–70 and 150–186 mm, with floors at Y = 74 mm. The three independent Ø8 holes stay at X = 30, 100 and 170 mm, Y = 20 mm. The STEP and STL exports contain the active shape only.

预览实体。取消会保留原件，确认则一次提交四项修改，请另存完整 JSON。检查两个槽的 X 范围为 34–70 和 150–186 mm，槽底 Y 为 74 mm。三个独立 Ø8 孔保持 X 为 30、100 和 170 mm，Y 为 20 mm。STEP 和 STL 仅含当前形状。

Before resizing, append `E10 = 35` to see a contradiction. Use `E10 = 32` to see redundancy. Remove the extra row and then row 12 to leave one degree of freedom. The reported free edge is a choice of basis. Other edges may also move. Red identifies related rows and edges. An invalid draft displays the original loop and disables preview.

改尺寸前增加 `E10 = 35` 会出现矛盾，改为 `E10 = 32` 则冗余。删去新增行再删除第 12 行会剩一个自由度。显示的自由边来自消元基的选择，其他边也可能随之移动。红色标出相关行和边。草稿无效时显示原轮廓并禁用预览。

![Conflicting dimensions in Qt offscreen / Qt 离屏尺寸冲突](images/sketch-linear.png)

```sh
python -m forge features outline examples/symmetric-seat.features.json --dimensions examples/symmetric-seat.rules.json -o bound.json
python -m forge features plan bound.json
python -m forge features outline bound.json --dimensions resize.json -o solved.json
python -m forge features build solved.json -o solved.zip
python -m forge features check solved.zip --against solved.json
```

Create `resize.json` before the third command by copying the rules file and editing the four entries above. Use fresh output paths. The rules file is a JSON object with just one key, `rules`, containing the complete array of strings. Each equation accepts up to 96 printable characters. Lengths use the application's scalar conversion before elimination. The final coordinates are floating point.

第三条命令前将规则文件复制为 `resize.json` 并按表改四行。输出使用新路径。规则文件是只有 `rules` 一个键的 JSON 对象，值为完整字符串数组。每式最多 96 个可打印字符。消元前沿用应用的长度换算，最终坐标为浮点数。

## Independent checks · 独立复核

For the 10 mm plate, target volume in mm³ is `10 × (100 × span − 2 × slot width × slot depth − 48π)`. The original and edited STEP volumes measured 179292.035526 and 199772.035526 mm³. A control shifted both slots right 3 mm at equal volume. The standalone STL reader rejected the first wrong top span. STL triangulates the holes, so its volume differs slightly. Gmsh imports STEP in a separate process using the same OCCT kernel family. These checks cover geometry only.

板厚 10 mm。目标体积为 `10 × (100 × 板宽 − 2 × 槽宽 × 槽深 − 48π)` mm³。原始及改后 STEP 体积实测 179292.035526 和 199772.035526 mm³。两槽同时右移 3 mm 的对照件体积相同，独立 STL 读取程序在首条错位顶边处拒绝。STL 的孔壁由三角面近似，体积略有不同。Gmsh 在独立进程读取 STEP，与建模侧同属 OCCT 内核。验证范围仅限几何。

## F16.2 · Split or merge a dimensioned edge / 拆分与合并尺寸边

Use **Split / merge a notch** on the dimensioned outline. The start selector always lists the original directed edges. The drawing and lower list show the candidate when valid. Choose the first or last shoulder explicitly. Changing the source or action clears that choice. A dot marks equations using the selected successor. The operation inserts one rectangular inward notch or joins five consecutive segments. It cannot change arbitrary topology.

选择已加尺寸的轮廓，点击 **拆边开口 / 合边**。起始边列表始终对应原图。输入有效时，图和下方列表显示候选轮廓。明确重选前段或后段，切换起始边或操作会清空选择。圆点标记引用继承段的方程。仅支持插入一个向内的矩形开口或将连续五段合回一边。

![Qt offscreen split and successor / Qt 离屏拆边与重选](images/sketch-splice.png)

1. Use the 220 mm `solved.json` from above. Choose E7 from (150, 100) to (70, 100), last segment, offset 24, width 24, depth 16 mm. E11 inherits E7. Preview and cancel once, then repeat and commit. Save as `notched.json`.
2. Set the second dimension to `E2 = 24 cm`. The middle opening moves from X = 102–126 to 112–136. Verify the Ø8 holes remain fixed. Save as `wider.json`.
3. Merge starting at E7. Choosing first should block rows 5, 13 and 16. Select last. Confirm the two outer slots remain at 44–80 and 160–196. Save as `flush.json`. Undo one step, close, recover and redo. Save a separate backup before opening another file.

1. 打开上文 220 mm 的 `solved.json`，选择从 (150, 100) 指向 (70, 100) 的 E7，后段继承。距起点 24、宽 24、深 16 mm。原 E7 由 E11 继承。预览取消一次，再操作并确认，另存为 `notched.json`。
2. 把第 2 行改为 `E2 = 24 cm`，中间开口从 X = 102–126 移至 112–136。检查 Ø8 孔位保持不动。另存为 `wider.json`。
3. 从 E7 开始合并。选择前段会因第 5、13、16 行受阻。改选后段，确认两侧槽保持在 44–80 和 160–196。另存为 `flush.json`。撤销一步，关闭，恢复后重做。打开其他文件之前先另存备份。

### CLI

Get the current `revision_edges[6].ref` from `features plan` before **each** change. Replace the placeholders below with those complete values. Put each object in its own UTF-8 JSON file. Never reuse a reference after a dimension change. To widen, copy the last revision's complete `sketch.rules` to the rules file, change row 2 and use `--dimensions`.

每次操作前用 `features plan` 获取当前 `revision_edges[6].ref`，分别替换下方占位符，每个对象单独保存为 UTF-8 JSON 文件。改尺寸后重新获取引用。加宽时复制末次修订的完整 `sketch.rules` 数组到规则文件中，修改第 2 行，再使用 `--dimensions`。

```json
{"mode":"split","ref":"<solved E7 ref>","keep":"last","offset":"24","width":"24","depth":"16"}
```
```json
{"mode":"merge","ref":"<wider E7 ref>","keep":"last"}
```
```sh
python -m forge features plan solved.json
python -m forge features outline solved.json --splice split.json -o notched.json
python -m forge features outline notched.json --dimensions expand.json -o wider.json
python -m forge features plan wider.json
python -m forge features outline wider.json --splice merge.json -o flush.json
```

### Limits and checks / 边界与核验

Split remaps equation tokens by insertion order. Four local equations drive shoulder alignment, offset from the previous edge, width and depth. Merge requires those exact directed relationships, even if equivalent equations could be written another way. Reordering rows is allowed. A new dependency on a disappearing edge blocks the merge. Reassign that equation through Sketch dimensions or undo. If a locating edge is split or joined, the chosen successor gets a fresh locator identity. Other locators retain theirs. Original corners must stay fixed during a splice. Only the committed solved revisions persist in v9. Keep the full history to replay the change.

拆分按插入顺序重排边引用，新增四式分别控制两肩对齐、距前边偏移、宽度和深度。合并要求这四个有向关系，允许调换行序，代数等价的其他写法仍可能被拒绝。待删除边有额外依赖时必须先在草图尺寸中重新指定或撤销。被拆合的定位边按选择生成新身份，其他定位边保留身份。拆合本身不能移动保留的顶点。v9 持久化确认后的各版求解结果，回放需要保留完整历史。

Independent control: the opening removes 3840 mm³. Moving it 3 mm toward the left leaves volume unchanged. A standalone binary STL check must reject the missing top span from (150, 100) to (126, 100) at Z = 0. The 220 mm notched, 240 mm notched and merged plates measured 195932.035526, 215932.035526 and 219772.035526 mm³ in Gmsh STEP readback, sharing OCCT with the builder. Qt testing uses offscreen rendering.

独立对照中，开口去除 3840 mm³。将它向左错移 3 mm 不改变体积。独立二进制 STL 检查须发现 Z = 0 处缺少 (150, 100) 至 (126, 100) 的顶边。220 mm 开口板、240 mm 开口板和合边后的 STEP 体积依次为 195932.035526、215932.035526 和 219772.035526 mm³。Gmsh 与建模端共用 OCCT，Qt 使用离屏渲染。

## Development · 开发中

[Twin circular ports / 双圆开口](Ports.md) adds an aligned pair of internal circles driven by the orthogonal ledge. Save v10 separately. RC10 reads through v9 only.

可在已标注尺寸的轮廓上添加一对由凹台驱动的水平内圆。请另存 v10 历史，RC10 最高读取 v9。
