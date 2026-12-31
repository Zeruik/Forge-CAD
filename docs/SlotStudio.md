# F19.4 · 文具托盘 / Tray Lab

> Historical experiment / 早期实验记录 · The limits below describe this tool at that stage. For the current development editor and full JSON workflow, see [Paired channels](Paired.md). 下文仅描述当时的实验工具，当前开发版操作与完整历史请参阅[双槽编辑](Paired.md)。

独立源码候选。仅接受本实验的固定 v15 单槽样例、相应 F19.3 副本或本工具工作副本。正式 Forge 与 RC12 不读写此工作格式。

Source experiment only. Use the pinned v15 fixture, its F19.3 review copy or a Tray Lab snapshot. The regular editor and RC12 do not handle this format.

![Qt 离屏截图，换基准但不移动副槽 / Offscreen Qt preview of a reference-only change](images/studio-link.png)

在已配置锁定依赖的源码目录运行。每次导入都选新目录。
Run from this checkout with the locked environment. Use a fresh directory on every import.

```sh
python -B -m tools.slot_bridge original.json --fixture
python -B -m tools.slot_studio desk-work --from-file original.json
```

1. B 选跟随 A，A 右内偏输入 50 mm。预览应提示右孔冲突，不能保留。改为 31，预览后取消，磁盘历史应不变。再做一次并保留。导出 mirror.zip。
2. B 选左边，预览显示仅改引用，保留后原 ZIP 核验应失败。撤销可回到原关系，重做后选右边。内偏变为 169，X 仍为 31。保留。
3. B 右内偏改成 166、深度改成 8，A 右内偏改成 32。预览核对 B 和 A 的 X 分别为 34 和 168，保留并撤销。关闭后运行下方第一行，重做，独立另存 tray.lab.json，导出 mixed.zip。已有文件不会覆盖。后两行用于复核和另起副本。

1. Choose Mirror for B. Set A's right inset to 50 mm. Preview must reject the right port conflict. Try 31, preview and cancel without writing. Repeat and keep (保留). Export mirror.zip.
2. Select Left for B. Preview shows Link only. After Keep, checking mirror.zip should fail. Undo (撤销) restores the link. Redo (重做), choose Right and confirm that inset 169 leaves X at 31. Keep.
3. Set B inset to 166, depth to 8 and A inset to 32. Preview (预览) should place B at X 34 and A at 168. Keep, undo and close. Resume with the first command below, redo, save a new copy (独立另存) as tray.lab.json and export mixed.zip. Existing files are refused. Replay and fork separately as follows.

```sh
python -B -m tools.slot_studio desk-work
python -B -m tools.slot_receipt tray.lab.json mixed.zip --check
python -B -m tools.slot_studio another-work --from-file tray.lab.json
```

## 边界 / Limits

- A 固定引用右边。B 可停用、跟随 A 或引用左右有向边，槽心各在对应半区，净距至少 1 mm。仅限此轮廓的 Y108、R5、长 60 和 ±35.5°。顶视预览不能证明实体正确。
- A uses the right edge. B can be absent, mirrored from A or driven by either directed side. Centers must remain in their respective halves with a 1 mm minimum web. Fixed Y 108, radius 5, length 60, ±35.5°. The plan is a preview only.
- lab.slot-work/1 含原始单槽数据和最多 32 行附加历史（含初始行）。撤销后保留新编辑会截断当前分支的重做，旧代文件仍在。最新代损坏只尝试上一代，只读另存后再导入。请单独保留 v8–v15 原件。撤销不能降级。
- Each checkpoint contains the source and up to 32 overlay states including the initial row. Editing after undo branches without redo. Earlier files remain. With an intact base and a corrupt latest file only the immediately previous state is tried, locked for Save Copy and reimport. Keep original v8–v15 files separately. Undo cannot downgrade.
- ZIP 仅含当前几何与收据。引用变化也会使旧收据失效。重启后需重新核验。逐字节重建核对限相同工具链，摘要无签名。STEP 回读共用 OCCT，STL 测量直接读三角坐标。无通用拓扑命名或结构安全结论。
- ZIP carries only active geometry and its receipt. Changing a driver invalidates prior evidence. Recheck after restart. Replay requires identical bytes on the same toolchain. Hashes are unsigned. STEP uses OCCT again. The test reads STL triangles separately. No general topology naming or safety claims.

`python -B -m unittest tests.test_slot_workspace -v` 使用临时目录和合成工件。Qt 测试代选文件路径，不验证系统文件对话框。 / Uses temporary synthetic files. Qt tests supply filenames and do not exercise native dialogs.
