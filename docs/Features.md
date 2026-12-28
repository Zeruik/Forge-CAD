# Feature editor · 组合特征

Forge 0.2.0rc3. The 0.1.0 installer does not include this editor.
Forge 0.2.0rc3。0.1.0 安装包不包含此编辑器。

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

Forge 0.2.0rc3. Keep a separate file. RC2 cannot read the new constraint or history containing it.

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

- Version 1 designs from RC2 remain readable. Equal margins use `forge.features/2`. A history containing any v2 revision, including redo, uses `forge.feature-history/2`. Freezing a field inside the original leaves its prior revisions intact. Older experimental v1 layouts migrate in memory after validation.
- RC2 can report “Invalid feature history or checksum” for v2. Open the **copy** in RC2. Never overwrite the original. The new editor rejects unknown versions. Its recovery files use the separate `features.v2.*` names. To transfer an RC2 session, save it from RC2 and open that file here.
- RC2 的版本 1 工程仍可读。等边距采用版本 2，只要历史里含有版本 2 修订（包括可重做的修订），历史就使用版本 2。冻结原件中的单个字段仍会保留旧修订。早期开发版误标版本 1 的等边距工程经校验后在内存中迁移。
- RC2 打开新版时可能提示“特征历史或校验值无效”，请改用兼容副本。新编辑器拒绝未知版本，恢复文件单独使用 `features.v2.*`。若要迁移旧会话，请先在 RC2 中另存，再从这里打开。

## Move a fixture pocket with its holes · 凹腔与孔一起平移

**Development branch only, after RC3.** Open [the locating fixture](../examples/nest.features.json).
Select sketch `outline_seat`, check **Move holes with pocket**, and set X to **6 cm** and Y to **30 mm**.
Rebuild, inspect the preview, then cancel or keep. The central lift hole moves from (37, 40) to
(85, 50) mm with the four mounting holes. The plate datum stays at (130, 40) mm.
Save the history to a fresh JSON file to retain undo and redo.

**仅 RC3 之后的开发分支提供此操作。** 打开上方定位夹具示例，选中草图 `outline_seat`，
勾选 **随凹腔移动孔**，将 X 改成 **6 cm**，Y 改成 **30 mm**。重建预览后取消或保留。
中央顶出孔从 (37, 40) 移到 (85, 50) mm，四个安装孔一起平移。基体定位孔仍在 (130, 40) mm。
请另存 JSON 历史以保留撤销与重做。

Each move is one edit. Only origins of holes and arrays targeting this pocket shift by the sketch
displacement. No permanent constraint is added. Check the box again for another move.
Unchecked edits retain absolute bore coordinates. Resize separately. Inset sketches, shared or
driver-bound coordinates on the moving axis cannot be translated together. At Y = 30 mm,
X = 76 mm leaves the minimum geometric gap of 1 mm to the datum bore. X = 77 mm fails.
These checks do not establish mechanical safety.

每次平移只生成一条修订。按凹腔标识查找所属孔和阵列，给孔心和阵列起点加上相同位移。
操作不添加永久约束，下次平移需重新勾选。不勾选时孔心仍用原绝对坐标。修改长宽请单独操作。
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
