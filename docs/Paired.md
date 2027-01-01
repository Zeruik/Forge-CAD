# Two angled channels · 双斜槽

**Forge 0.2.0.dev18+f1912.2 · Unreleased, unsigned local evaluation / 未发行、未签名，仅供本地评估**

[中文操作](#中文操作) · [Examples and CLI / 样例与命令](#examples-and-cli) · [Verification / 核验](#verification)

## Keep the design editable

This development branch uses the regular **Feature editor**. Start with a copy of a complete JSON file. Keep the v8–v15 originals separately and close other editors before switching versions. RC12 reads through v13. A v15 reader cannot open v16, including a file with a single slot active and a second slot only in redo. Return to an older editor using its original JSON.

- **Open copy** loads into memory without rotating the feature recovery files. Save under a fresh name. Existing targets are refused.
- **Preview solid** sends the proposed revision to the CAD worker. Review **Impact**, then **Keep revision** or **Cancel**. Closing the parameter dialog loses its unconfirmed draft.
- A confirmed edit or cursor move updates two local recovery generations in a separate `features.v16.f1912-s1` namespace. Recovery opens the last valid generation and rebuilds the solid. If the latest is damaged, check the warning and save the previous generation under a new name before editing. Keep personal backups. A recovery write can fail.
- Undo retains redo. Keeping an edit after undo starts another branch and drops the old redo rows. A full file stores up to 32 revisions. Save a separate copy before branching. The history format follows the highest version present in any row.
- ZIP contains the active design, STEP, STL and a receipt. Only the full JSON preserves the undo and redo history. The earlier Tray Lab overlay and workspace files use separate experimental formats.

## Try a desk tray

1. Choose **Feature editor → Open copy** and open [tray-start.json](../examples/tray-start.json). This 226 × 162 × 22 mm tray has a pocket, two circular ports, a window and channel A. Select the outline and **Window / blind channel**.
2. On tab B choose **Mirror A**. Select E4, the left vertical edge, from the list or click its middle on the drawing. Choosing the same side as A fails. A and B should be at X 190 and 36, Y 117, with angles −42° and +42°. Try **Preview solid → Cancel** and confirm that only A remains. Repeat, keep and save to a new JSON.
3. Switch to **Top**, click the floor of B and open routing. Change **Mirror A** to **Independent**. With **Keep X when switching sides** checked, change B to E2. Its inset changes from 36 to 190 mm. Its centre stays at X 36. **Impact** shows a source change even though the two shapes coincide. Keep this revision and save separately.
4. Set B's inset to 148. It intersects the left port. The dashed attempt has no valid solid. Restore 190. A depth of 22 also fails the floor check. Try B with Y 114, length 56, width 8, depth 9 and angle 47. Set A's inset to 34. Preview and keep. The source selector remembers an independent draft within this dialog. **Replace B dimensions with A’s reflection** explicitly resets its numbers while keeping the selected edge.
5. In **Sketch dimensions**, change `E2 = 226` to `E2 = 232`. The right edge now drives both slots. Verify X 198 for A and 42 for B. Split E2 at 24 mm with width 10 and depth 4. Keeping the first segment fails because it does not span the slots. Choose the last segment, now E6. Review both bindings, then undo, redo, save, reopen and export.

![Offscreen Qt form · B keeps X when its reference changes](images/paired-reference.png)

## 中文操作

先分别保存 v8–v15 完整 JSON 原件，切换版本前关闭另一编辑器。用此开发分支的**组合特征**打开副本。RC12 最高支持 v13。即使当前只剩 A，只要重做里含双槽，v15 仍无法读取 v16。回退时请用旧编辑器打开对应原件。早期托盘实验工具的变更文件和工作副本格式独立。

1. 在**组合特征 → 打开副本**中选择 [tray-start.json](../examples/tray-start.json)。托盘为 226 × 162 × 22 mm，带收纳仓、双圆孔、矩形窗和 A 槽。选中轮廓，打开**矩形窗 / 平底盲槽**。
2. 切换至 B 标签，选**镜像 A**，在列表选左竖边 E4，或点图中该边中段。与 A 同侧会被拒绝。A、B 的 X 分别为 190 和 36，Y 均为 117，角度分别为 −42° 和 +42°。试一次**预览实体 → 取消**，确认仍只有 A。再操作一遍，保留并另存新 JSON。
3. 选**俯视图**，点击 B 的槽底，打开理线编辑。选择**独立尺寸**，勾选**换边时保持 X 坐标**，切换到 E2。内偏从 36 变为 190 mm，中心仍为 X 36。**变更影响**应显示仅来源变化。保留此版本并单独另存。
4. 将 B 的内偏改成 148，左孔和冲突槽会标红，无法确认。恢复 190。输入深度 22 也会因没有底厚而被拒绝。把 B 改为 Y 114、长 56、宽 8、深 9、角度 47°。将 A 内偏改为 34。预览并保留。在同一对话框内切换驱动方式会保留独立尺寸草稿，**按 A 的镜像重填 B 尺寸**会重填数值并保留 B 的选边。
5. 在**草图尺寸约束**中将 `E2 = 226` 改为 `E2 = 232`。两槽现在都跟随右边，X 分别为 198 和 42。在 E2 上距起点 24 mm 处拆边，宽 10、深 4。首段不足以覆盖槽，选择末段 E6，核对两条继承关系。再撤销、重做、另存、重开和导出。

![Qt 离屏深色界面 · 红色虚线标出被拒绝的槽，左孔是冲突对象](images/paired-conflict.png)

**历史与恢复**　打开副本只读入内存，不轮换特征恢复文件。保留修改或移动历史游标后更新两代本地恢复文件，前缀为 `features.v16.f1912-s1`。最新代损坏时检查回退提示，先将可读取的上一代另存。若写入失败，手动另存。取消预览不写入，关闭参数窗口会放弃未确认的草稿。另存拒绝已有文件。撤销保留重做，撤销后接受新编辑会截断旧重做分支。完整历史最多 32 项，格式由全部修订中的最高版本决定。分支前先备份。ZIP 只含活动设计、STEP、STL 和收据，只有完整 JSON 能保留编辑历史。

## Examples and CLI

Run from the source root with the reviewed runtime. Use fresh output names. The CLI example and step 2 above produce the same history. The mounting plate and organizer files open as one-revision designs.

在已配置锁定依赖的源码根目录运行，请使用全新输出文件名。下面的命令与图形界面第 2 步生成相同的历史。安装板与双仓盘为单修订设计。

```sh
python -B -m forge gui
python -B -m forge features plan examples/tray-start.json
python -B -m forge features outline examples/tray-start.json --routing examples/tray-pair.json -o my-tray.json
python -B -m forge features plan examples/tray-start.json --impact my-tray.json
python -B -m forge features build my-tray.json -o my-tray.zip
python -B -m forge features check my-tray.zip --against my-tray.json
```

| Editable JSON / 可编辑样例 | Edit / 编辑 | Expected response / 预期响应 |
|---|---|---|
| [Tray / 桌面托盘](../examples/tray-pair.features.json) | Detach B, rebind to E2 / 解除镜像，换至 E2 | Same shape, different drivers / 几何不变，驱动变化 |
| [Mounting plate / 安装板](../examples/mount-pair.features.json) | B Y 62 → 70, depth / 深度 6 → 7 | A unchanged, six holes / A 不动，六孔保持 |
| [Organizer / 双仓整理盘](../examples/bin-pair.features.json) | A inset / 内偏 29 → 32 | A X 165 → 162, B X 29 → 32. Same volume / 等体积 |

The [request](../examples/tray-pair.json) is tied to a specific revision. Use `features plan` to obtain current edge references. E numbers are local to a revision. Each role retains its own profile and directed segment. The history stores `forge.features/16` with `forge.routing/6`. Supply both slots when replacing routing. Use `"companion": null` to remove B and `"window": null` to drop an existing window. To keep only the window, specify both `"channel": null` and `"companion": null`. Removing all cuts from a pair requires `"remove": true` and `"companion": null` with the revision. Deleting either port while it still drives routing is refused.

[请求文件](../examples/tray-pair.json)绑定特定修订。通过 `features plan` 获取最新边引用，E 编号仅在当前修订有效。每槽分别记录轮廓和有向边段。历史使用 `forge.features/16` 与 `forge.routing/6`。整体替换时须同时指定两槽。移除 B 要明确传 `"companion": null`，删除现有窗用 `"window": null`。如只保留窗，须同时提供 `"channel": null` 与 `"companion": null`。在双槽状态移除全部理线开口需同时提供当前修订、`"remove": true` 和 `"companion": null`。仍驱动理线开口的双圆不能直接删除。

## Verification

Two round-ended blind slots on a dimensioned single-loop orthogonal plate with twin ports. Each uses a vertical datum, inward offset, absolute Y, tip-to-tip length, width, depth and signed angle from +X. Use 10.0°–80.0° in either direction at 0.1° increments, for example `-42.0deg` in JSON. Reflection across the midline between facing sides reverses the angle and inherits A's dimensions. Leave a 1 mm straight span, floor and geometric clearance. This is a bounded sketch family. General constraint solving, arbitrary face naming, load capacity and manufacturing safety are outside its scope.

仅适用带双圆且尺寸已求解的单环正交板，两条圆端盲槽用竖边、内偏、绝对 Y、总长、宽、深和相对 +X 的有符号角定位。角度绝对值限 10.0°–80.0°，步长 0.1°，JSON 例如 `-42.0deg`。沿两条相向竖边中线镜像时继承 A 尺寸，角度反号。直段、底厚和几何净距均至少 1 mm。范围不含通用草图求解、任意实体面的持久命名、承载能力或制造安全。

`check` alone verifies archive consistency. With `--against`, Forge rebuilds the trusted reference and compares the active design, STEP bytes and STL surface. A different STEP encoding can fail the byte comparison. External STEP files are never fed to the native importer by this command. A receipt has no digital signature. The optional Gmsh cross-check uses another process in the same OCCT family. The independent STL measurements use binary triangles only.

单独的 `check` 校验包内一致性。加 `--against` 后用可信参考设计重建，核对活动设计、STEP 字节和 STL 表面。不同 STEP 编码可能导致字节不匹配。此命令不会把外来 STEP 传给原生导入器。收据无数字签名。可选的 Gmsh 进程与建模端同属 OCCT 系，独立 STL 测量仅使用二进制三角面。

For the complete ten synthetic outputs from the installed workflow, run `python -I -S -B tools/wall_readback.py PAIRED_OUTPUT --paired`. The equal-volume control moves B from X 42 to 44 mm. To compare live form evaluation strategies, run `python -I -B tools/paired_latency.py --out NEW_DIRECTORY`. The latter times offscreen Qt input and plan updates only, excluding solid rebuild and display latency.

安装验收产生十份合成输出后，用 `python -I -S -B tools/wall_readback.py PAIRED_OUTPUT --paired` 复核。等体积反例把 B 从 X 42 移至 44 mm。用 `python -I -B tools/paired_latency.py --out NEW_DIRECTORY` 比较表单求值方式。后者仅计 Qt 离屏输入与平面预览，不包含实体重建或显示器延迟。
