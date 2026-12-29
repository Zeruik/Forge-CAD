# Orthogonal dimension graph · 正交草图尺寸图

Development milestone F16.1. RC9 edits individual coordinates directly. Changing a plate span leaves its notches in place. A directed dependency tree could calculate a distance from a fixed side, but two unknown walls sharing a width and a midpoint form simultaneous equations. An iterative nonlinear solver would require initial guesses, convergence rules and a larger test surface. This editor instead solves a bounded linear system. It keeps the existing outline and solid checks.

开发里程碑 F16.1。RC9 直接修改边坐标，改变板宽时凹口不会自动保持对称。单向依赖树适合从基准边推算间距，但共用一个宽度和中线的两条未知边需要联立求解。非线性迭代需要初值和收敛策略。这里选择有界线性系统，沿用原有轮廓和实体检查。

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

Feature and history v9 store the graph, direction sequence and solved loop. Recompute and compare on load. Edge numbers have meaning only in this fixed sketch. Topology changes are locked while dimensioned. Undo to the previous sketch to change topology. The separate v9 recovery slot leaves RC9's v8 slot intact. Keep the old full JSON. RC9 cannot open v9 even when the new sketch is only in redo.

特征和历史 v9 保留约束图、方向序列与解出的闭合轮廓，读取时重新求解核对。边号只在当前固定草图中有效。添加尺寸后不允许直接改拓扑，需要撤销到之前的草图。v9 恢复槽独立于 RC9 的 v8 槽。请保留旧版完整 JSON。即使只有重做分支包含 v9，RC9 也无法打开。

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
