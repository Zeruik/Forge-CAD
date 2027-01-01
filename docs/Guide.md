# Build and check a part in Forge 0.2.0.dev18+f1912.2

**[Before changing versions](Switching.md)** · Save each ordinary history to a new .forge file. RC12 and dev16 share older recovery. Open the copy privately before retiring either installation.

**Development only / 开发构建** · [Paired channels / 双槽编辑](Paired.md). Keep separate full JSON originals. 请分开保存各版本完整 JSON。下方 RC12 说明对应已发布版本。

RC12 · [Cable box and change impact](Routing.md). Preview which cuts move when a rim changes, choose a segment when splitting, and inspect the equations before keeping the revision. One blind channel can have square or round ends horizontally, or round ends vertically. RC11 reads through v11 and rejects histories containing v12 or v13 even in redo. Close the other editor and keep separate full JSON originals for v8–v13. Open Copy is in memory until saved. Undo cannot downgrade history. ZIP, STEP and STL omit it. RC12 feature recovery is separate. Its ordinary workbench shares recovery with dev16. Unsigned local evaluation preview.

RC12 · [理线盒与变更影响](Routing.md)。修改边界时预览各开口的移动，拆边时选择继承段，确认前核对驱动方程。仅一条盲槽，可选水平或竖向圆端，保留水平方端。RC11 最高读 v11，含 v12、v13 重做记录的历史也会拒绝。关闭另一编辑器，分别保留 v8 至 v13 的完整 JSON 原件。打开副本后未保存仅在内存，撤销不能降级。ZIP、STEP、STL 不含编辑历史。RC12 的特征恢复槽独立，普通工程与 dev16 共用恢复目录。未签名，仅限本地评估。

RC11 · [New cable box](Routing.md). Edit linked circles, a through window and a square-ended blind channel beside the storage pocket. Open copy works in memory. Save v8–v11 originals separately as full JSON before switching editors. RC10 reads up to v9. Undo retains redo and cannot downgrade a file. ZIP, STEP and STL omit the timeline. RC11 has its own recovery slot.

RC11 · [新建理线盒](Routing.md)。收纳仓旁可联动编辑双圆、贯穿窗和方端盲槽。打开副本仅载入内存，切换前请分别另存 v8 至 v11 完整 JSON 原件。RC10 最高读取 v9，撤销仍保留重做记录，无法降级。ZIP、STEP、STL 不保留编辑历史。RC11 使用独立恢复槽。

**RC10 ⇄ RC9** · Close the other editor. Save a complete RC9 JSON backup first. Open a copy, then save under a new name. RC10 can read v8. RC9 cannot read v9, even when only redo contains a solved sketch. Recovery slots are separate. History is local JSON and needs no QR code, account or network. ZIP, STEP and STL omit undo history. Follow the [two-slot plate walkthrough](Sketch.md).

**RC10 与 RC9 切换** · 先另存完整 RC9 JSON 并关闭另一编辑器。打开副本只读入内存，请用新名称另存。RC10 可以读取 v8。RC9 无法打开 v9，即使只在重做分支含尺寸草图。恢复槽独立。本地 JSON 历史不依赖二维码、账号或联网。ZIP、STEP、STL 不含撤销历史。参见[双槽板实操](Sketch.md)。

**RC9 ⇄ RC8/7** · Save full JSON separately before switching. Close the other editor. Open copy reads into memory. Keep the original backup. RC9 uses its own v8 recovery slot. RC7 and RC8 reject history containing v7 or v8, even in redo. An active orthogonal sketch has no frozen RC3 copy. ZIP, STEP and STL cannot restore undo history.

**RC9 与 RC8/7 切换** · 先分版本另存完整 JSON，关闭另一编辑器。打开副本只读入内存，务必保留原版备份。RC9 使用独立 v8 恢复槽。即使仅重做分支含 v7 或 v8，RC7 和 RC8 也会拒绝。当前正交轮廓不能冻结为 RC3 副本。ZIP、STEP、STL 均不能恢复撤销历史。

**RC7 ⇄ RC8** · Before switching, close the other editor and save full feature JSON under a new name. RC8 has its own versioned v6 feature recovery slot. Open an explicit copy of your RC7 file. RC7 rejects histories containing v5 or v6, even in redo. Return to the original RC7 backup. A frozen copy loses history and cannot represent an active shaped profile. ZIP, STEP and STL are current exports only.

**RC7 与 RC8 切换** · 先另存完整特征历史 JSON，关闭另一编辑器。RC8 使用按版本独立的 v6 特征恢复位置，请手动打开 RC7 文件副本。即使仅重做分支含 v5/v6，RC7 也会拒绝。回退时使用原 RC7 备份。冻结副本丢失历史，也无法表示当前双斜边或正交草图。ZIP、STEP、STL 仅导出当前版本。

**RC6 → RC7 → RC6.** Save full JSON history under a new name before switching. Close the other editor. Separate installation folders can share the same v4 recovery slot under one profile. Open a copy. RC6 reads the shared fields but lacks group controls and conflict previews. Editing one diameter there may resize other features. Roll back with the original RC6 backup. An RC3 copy freezes wall and center positions and omits history. Shared diameter fields remain shared. ZIP stores only one revision.

**切换 RC6 与 RC7 前**，另存完整 JSON 历史并关闭另一编辑器。即使分目录安装，同一用户配置仍可能共用 v4 恢复位置。请在副本中编辑。RC6 能读取共用尺寸字段，但没有孔径组控件和联动预判，修改一个直径可能影响其他特征。回退请用原 RC6 备份。RC3 副本冻结边距和居中坐标，不含历史，共用孔径仍联动。ZIP 只保留当前版本。


[中文](Guide.zh-CN.md) · [Windows](Windows.md) · [Linux](Linux.md) · [Project home](../README.md)

## A five-minute exercise

1. Start Forge and wait for the first bracket. The default part measures 96 × 56 × 64 mm. Select a cylindrical wall in a hole to inspect it. Select **Foot bore 1** in the feature list to locate the corresponding operation.
2. Press **Ctrl+K**. Enter `Make a 110 x 60 x 70 mm bracket with 8 mm holes`. Choose **Review**. Confirm that the plate thickness and pitch are acceptable, or go **Back** to change the request. Only **Approve & build** starts this proposed change.
3. Select the length label in the viewport. Enter `11.5 cm` and choose **Rebuild model**. The displayed length becomes 115 mm. Try `100 kg` in the width field. The draft must stay uncommitted. Use **Reset** to restore the current revision's dimensions.
4. Select **Checks**. Compare the analytic, solid, STEP and mesh volumes. The STL volume may differ slightly because the cylindrical walls are faceted. A green result covers the listed geometry checks only.
5. Press **Ctrl+Z** to rebuild the previous revision, then **Ctrl+Y** to return. You can also choose an item in **Edit history**. Editing from an earlier revision replaces its redo branch. Save a separate copy first to preserve both.
6. Press **Ctrl+S** and choose a new `.forge` file. Use **Ctrl+E → Verified bundle** for exchange. Reopen the saved project with **Ctrl+O** to rebuild the selected revision.

![Open enclosure and the model inspection controls](images/enclosure-en.png)

## Requests you can reproduce

|Intent|Request|
|---|---|
|New open enclosure|`Open enclosure 120 x 80 x 40 mm, wall thickness 3 mm`|
|Change the current enclosure|`Set length to 132 mm, wall thickness to 4 mm and boss height to 12 mm`|
|New fixture|`Please make a locating fixture with a 60 mm jaw opening and 16 mm jaw thickness.`|
|Current bracket|`Set hole diameter to 6 mm`|
|Relative edit|`Increase width by 5 mm`|

New named parts start with their own defaults. To keep other parameters, name only the fields you want to change. The order of a size triplet is length, width, height. Unlabeled numbers in a length field mean millimetres. Fields accept mm, cm, m, µm and inches, including `1/4 in`. The rule parser rejects conflicting assignments, unknown words and unsupported units. Use **Examples** for a starting phrase and check all proposed numbers.

|Part|Details to check|
|---|---|
|L bracket|The two plates share a thickness and pitch. Keep each hole inside the plate and clear of the corner.|
|Open enclosure|Wall thickness also sets the floor. Four cylindrical bosses sit at the specified corner inset. Boss height is above the floor. Check the radial wall and clearances.|
|Locating fixture|Two fixed jaws and six holes. The opening is a modeled gap. It does not simulate clamping travel or force.|

## Navigate and measure

Drag to orbit. Shift-drag, right-drag or middle-drag pans. Scroll to zoom. Double-click to fit. Focus the view for **F** to fit, **I** for axonometric, arrows to rotate and **+ / −** to zoom. The camera menu includes high angle, front, top and right views. The dimension control toggles the three overall lengths. Change from shaded to edges or wireframe to check occlusion. A measurement in the inspector comes from model data. Zoom never changes dimensions.

## Keep or share your work

|Output|Contents|
|---|---|
|`.forge`|Up to 64 revisions and the active cursor. Also accepts a standalone versioned part JSON on open.|
|`.step`|The current solid for CAD exchange. Keep the project for parametric edits.|
|`.stl`|Binary triangle surface. Set the receiving application to millimetres.|
|`.json` receipt|Dimensions and verification results, constraint observations, feature IDs and hashes. This file is distinct from a standalone input design.|
|`.zip`|Exactly `design.forge`, `model.step`, `model.stl` and `receipt.json`. Review history before sharing.|

For a saved bundle, run `forge-cad check bracket.zip`. The command compares the enclosed digests without extracting files. It does not rebuild, authenticate a signer or certify safety. To reconstruct, extract a trusted project's `design.forge` into an empty directory, open it, inspect the dimensions and rebuild. The "1970" timestamp in a STEP header is an intentional reproducibility constant.

## When something goes wrong

- **A request is rejected** · Try a supported example. A field's tooltip shows its individual range. Interdependent limits may be stricter. Check pitch, thickness, gap or the specified clearance.
- **A build takes too long** · First load can take several seconds. Use **Cancel**, review the last good model and choose **Try again**. The worker runs separately with a 150-second job limit. A crash or timeout leaves the prior revision active.
- **A file cannot be saved** · Choose a writable local directory and a fresh name. Keep the current window open until saving succeeds. The GUI asks before replacing a file. The CLI always refuses an occupied output.
- **Automatic recovery paused in the experimental workbench** · Save the current project and **Save previous…** under two unused names outside the recovery folder. Check both histories, then restart. Follow the [recovery steps](RecoveryGuard.md) before switching versions. RC12 and the original dev16 installer cannot resolve a pending record.
- **A previous session is missing** · Check for a second instance, private mode or a different portable copy. A normal launch tries the latest validated project, then the prior one. A damaged snapshot or interrupted build shows a warning. See [local data](Privacy.md).
- **The view is blank or the font is missing** · Recheck runtime files. On Linux install the distribution's Qt platform prerequisites and a CJK font through your normal system management. Headless CLI commands do not need a display. Use `QT_QPA_PLATFORM=offscreen forge-cad gui --self-test` for a private headless diagnostic.

For build details, checks and limitations see [Verification](Verification.md). For an issue, include the version, OS, failed step and a small synthetic reproduction. Keep personal files and raw task records private.
