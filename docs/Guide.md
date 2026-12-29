# Build and check a part in Forge 0.2.0rc6

**RC5 → RC6 → RC5.** Save the original full JSON history and close the editor. Keep versions in separate folders. Open a copy in RC6 and save changes to a new JSON. RC5 cannot read v4. For rollback, export **RC3 copy** from RC6. This freezes wall offsets and centering and discards history in that copy. ZIP contains one revision. Keep the full v4 JSON for reopening in RC6. Recovery slots are separate.

**换版本前**，将原工程完整历史另存为 JSON 并关闭编辑器。两版使用不同目录。在 RC6 打开备份，修改后另存新 JSON。RC5 无法读取 v4，回退前从 RC6 导出 **RC3 副本**。副本中的边距与居中坐标固定且没有历史。ZIP 仅含活动修订。请保留完整 v4 JSON 供再次升级后打开。两版恢复文件分开保存。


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
- **A previous session is missing** · Check for a second instance, private mode or a different portable copy. A normal launch tries the latest validated project, then the prior one. A damaged snapshot or interrupted build shows a warning. See [local data](Privacy.md).
- **The view is blank or the font is missing** · Recheck runtime files. On Linux install the distribution's Qt platform prerequisites and a CJK font through your normal system management. Headless CLI commands do not need a display. Use `QT_QPA_PLATFORM=offscreen forge-cad gui --self-test` for a private headless diagnostic.

For build details, checks and limitations see [Verification](Verification.md). For an issue, include the version, OS, failed step and a small synthetic reproduction. Keep personal files and raw task records private.
