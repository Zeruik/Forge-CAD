# Twin ports · 双圆开口

RC11 · F17. A desk cable plate needs two different openings that stay centered on a recessed ledge. Ordinary independent holes and equal-diameter arrays cannot express this relationship. A rounded slot would also require a new tangent-arc topology and partial-cylinder checks. Use one pair of internal circles in a dimensioned orthogonal sketch. Lower the two profiles to existing exact through cuts and reuse the full cylinder, clearance, STEP and STL checks.

RC11 · F17。桌面理线板的两个开口直径不同，需要随凹台中线和槽底移动。独立孔及等径阵列无法直接表达该关系。圆端槽需要额外处理相切圆弧及不完整圆柱面的核验。本阶段在已标注尺寸的正交轮廓中加入一对内圆，将其编译为已有的精确贯穿切除，复用圆柱、余量和文件回读检查。

## Contract · 约定

Five scalar degrees of freedom after horizontal alignment. L and R are ordered center X coordinates, Y is common, DL and DR are diameters. Solve the outer loop first. It drives the pair one way. No radius inferred from graphics. All lengths are in mm unless a supported unit is supplied.

先锁定两圆水平对齐，剩五个标量自由度。L、R 是从左至右的圆心 X 坐标，Y 共用，DL、DR 为直径。外轮廓先求解，单向驱动内圆。尺寸来自方程，默认毫米。

| Rule / 方程 | Meaning / 含义 |
| --- | --- |
| L + R = E4 + E6 | Center on two vertical edges / 对两条竖边居中 |
| R - L = 48 | Center distance / 圆心距 |
| Y - E5 = -38 | Offset from a horizontal edge / 相对水平边偏移 |
| DL = 24 | Left diameter / 左直径 |
| DR = 16 | Right diameter, or DR = DL / 右直径，或用 DR = DL 锁定等径 |

Absolute L, R and Y positions are allowed. Each independent row removes one degree. Reject missing variables, redundant rows, contradictions, wrong axes, reversed centers, diameters outside 1–40 mm and less than 1 mm of geometric web. Recheck adjacent cuts and the full contour after every edit. Invalid drafts never enter history.

允许单独指定 L、R、Y。每个线性独立方程消去一个自由度。缺少约束、冗余、矛盾、轴向错误、左右反转、直径超出 1–40 mm 或几何余量不足 1 mm 均拒绝。每次编辑复核整个轮廓和邻近切除。无效草稿不进入历史。

A single ordered pair owns the roles port_left and port_right. Store the original equations, recompute on load and include the resolved coordinates in the receipt. Edge references belong to the current design. A notch split follows the explicitly chosen successor. Merge blocks any reference to a disappearing edge. RC13 uses the F1912 feature slot even for v10 histories. Keep the original RC10 v9 JSON even after undo. No arbitrary solid-face references, general curve solver or structural claims.

每个草图仅一对内圆，角色为 port_left 和 port_right。保存原始方程，载入时重算，收据记录解出的坐标。边引用仅属于本次设计。拆边跟随显式指定的继承段。合并时若引用了将被删除的边则中止。RC13 读取 v10 历史也使用 F1912 组合特征恢复槽，撤销后也须保留 RC10 的 v9 原件。未提供任意实体面持久命名、通用曲线求解或结构安全结论。

## Desk cable plate · 桌面理线板

RC13 candidate. Open a copy of [desk.features.json](../examples/desk.features.json) in the feature editor. Select the first sketch, choose **Twin circular ports** and enter the five equations in the table above. Preview the solid and commit. Keep the original JSON.

RC13 候选。用特征编辑器打开 [desk.features.json](../examples/desk.features.json) 的副本。选择第一项正交草图，点击 **双圆开口**，输入上表五条方程，预览实体后确认。保留原 JSON。

1. Add `L = 66` to see redundancy or `L = 69` to see a contradiction. Remove the extra constraint. Delete the last diameter to see one free variable. Restore it before applying.
2. In **Sketch dimensions**, set row 2 to `E2 = 21 cm` and row 5 to `E3 - E5 = 20`. Both openings move 15 mm right and 6 mm down. The original Ø6 mounting holes stay at (12, 12) and (168, 12).
3. Return to **Twin circular ports**. Change the spacing to 62 mm, the offset to −34 mm (type `Y - E5 = -34`) and the diameters to 26 and 18 mm. Cancel the preview, check the previous dimensions and then repeat and commit. Save under a fresh name.
4. Preview removing both circles. Commit and undo, close, recover and redo. Even when a v9 sketch is active, the presence of a v10 revision in undo or redo requires a v10 reader. RC10 rejects that file. Return to the original v9 backup when rolling back. STEP and STL carry geometry only.

1. 增加 `L = 66` 会显示冗余，改成 `L = 69` 会显示矛盾。删除多余行。删除右直径可看到一个自由变量，恢复后才能预览。
2. 在 **草图尺寸约束** 中将第 2 行改为 `E2 = 21 cm`，第 5 行改为 `E3 - E5 = 20`。两开口均向右 15 mm、向下 6 mm。两个原 Ø6 安装孔保持在 (12, 12) 和 (168, 12)。
3. 回到 **双圆开口**，中心距改为 62 mm，高度偏移输入 `Y - E5 = -34`，直径改为 26 和 18 mm。取消预览，核对原尺寸，再重复并确认，另存新文件。
4. 预览移除双圆，确认后撤销，关闭、恢复并重做。即使活动草图为 v9，只要撤销或重做中含 v10 修订，整份历史就需要 v10 读取器。RC10 会拒绝该文件。回退请用原 v9 备份。STEP 与 STL 只保存几何。

![Twin circles in Qt offscreen / 双圆开口离屏验收](images/desk-ports.png)

### Command line · 命令行

```sh
python -m forge features outline examples/desk.features.json --ports examples/desk.ports.json -o pair.json
python -m forge features plan pair.json
python -m forge features build pair.json -o pair.zip
python -m forge features check pair.zip --against pair.json
```

[desk.ports.json](../examples/desk.ports.json) applies only to the supplied starting design. For subsequent edits, copy the current plan's `revision` value into the request, plus the complete `rules` array. Use `{"revision":"<current fingerprint>","remove":true}` for explicit removal. Always supply a new output path. The revision identifies the active design, not a timeline position. No equations are evaluated as code. Only Y offsets accept a leading minus sign.

[desk.ports.json](../examples/desk.ports.json) 仅对应给定起始设计。后续编辑请在请求中填入最新 plan 输出的 `revision` 及完整 `rules` 数组。显式移除时使用 `{"revision":"<当前设计指纹>","remove":true}`。每次输出到新路径。指纹对应活动设计，不标识历史游标。方程不作为代码执行，仅相对高度允许前置负号。

### Geometry evidence · 几何证据

| Stage / 阶段 | L, R, Y (mm) | DL, DR (mm) | STEP (mm³) | STL (mm³) |
| --- | --- | --- | ---: | ---: |
| Initial / 初始 | 66, 114, 48 | 24, 16 | 126224.000482 | 126227.761904 |
| Wider / 加宽 | 81, 129, 42 | 24, 16 | 145040.000482 | 145043.762048 |
| Adjusted / 改径 | 74, 136, 46 | 26, 18 | 143984.425351 | 143988.481209 |
| Shifted control / 错位对照 | 74, 136, 49 | 26, 18 | 143984.425351 | 143988.481209 |

For span W and ledge depth H, volume is `8 × (100W − 108H − π(18 + DL²/4 + DR²/4))`. The standalone binary STL reader checks both rims, cylindrical sampling, outer corners and 8 mm depth. It locates the shifted pair despite unchanged volume. The STEP reader is a separate Gmsh process on Windows, sharing OCCT with Forge. STL approximates circles with facets. Qt capture is offscreen.

板宽为 W、凹台深度为 H 时，体积为 `8 × (100W − 108H − π(18 + DL²/4 + DR²/4))`。独立二进制 STL 程序检查上下圆环、采样覆盖、外框角点和 8 mm 深度，识别同体积错位。STEP 由 Windows 上独立 Gmsh 进程读取，与 Forge 共用 OCCT。STL 用三角面近似圆周。截图来自 Qt 离屏操作。

[Add a linked window and blind channel / 添加联动矩形窗与盲槽](Routing.md)
