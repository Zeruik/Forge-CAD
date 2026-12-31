# Read-only slot review · 只读槽位核对

> Historical experiment / 早期实验记录 · The limits below describe this tool at that stage. For the current development editor and full JSON workflow, see [Paired channels](Paired.md). 下文仅描述当时的实验工具，当前开发版操作与完整历史请参阅[双槽编辑](Paired.md)。

This candidate reads only the [synthetic v15 tray](SlotBridge.md) and its optional paired changes. Run at the candidate root. The installed editor has no two-slot command. Keep all v8–v15 originals separately. The original RC12 application cannot open v15. Never substitute geometry exports for history.

此候选只接受[指定的 v15 合成托盘](SlotBridge.md)与其可选变更。请在候选根目录运行。正式安装版没有双槽入口。分别保留 v8–v15 原始完整 JSON。RC12 无法打开 v15。几何导出不能替代历史。

```sh
python -B -m tools.slot_bridge old.json --fixture
python -B -m tools.slot_review old.json
python -B -m tools.slot_panel old.json edits.json
python -B -m tools.slot_review old.json --edits edits.json
python -B -m tools.slot_review old.json --edits edits.json --report
python -B -m tools.slot_review old.json --edits edits.json --save-copy separate.lab.json
python -B -m tools.slot_review separate.lab.json
```

Only the first command creates a synthetic source. The third opens the separate experimental editor. Select mirror with A inset 31, preview and keep. Detach B without moving it and keep. Move A to 32 and keep. Undo twice and save changes. In the reader select **Compare with previous**, then inspect Edit 2 and Edit 3. Edit 2 changes the driver while both pictures remain identical. Edit 3 moves only A. Selecting Source returns to the original plan. Browsing never moves the saved cursor.

首条命令创建新样例。第三条打开独立实验面板。选镜像，A 内偏改为 31，预览并保留。解除 B 联动但不移动，预览并保留。再将 A 改到 32，预览并保留。撤销两次，另存变更。只读界面勾选**与上一修订比较**，依次查看变更 2 和 3。第 2 次只改变引用，两图相同。第 3 次只有 A 移动。选原件即可回看初始方案，浏览不改变保存的游标。

![Link-only change shown in offscreen Qt · Qt 离屏核对仅引用变化](images/slot-review.png)

**Data boundary.** The default reader has no save or editor actions, worker, application session or checkpoint writer. It validates the source and all overlay rows, including redo, before presenting any view. A rejected overlay never silently falls back to the source. Reopen the source alone for rollback. The explicit copy command atomically creates a fresh, standalone `lab.slot-copy/1` JSON containing the original UTF-8 text and optional overlay byte-for-byte, including both cursors. It refuses replacement. Test the copy by opening it alone. A checksum detects inconsistency, not authorship. The copy opens in this reader only. Keep both input files for editing.

**数据边界。** 默认核对界面不提供写入或编辑动作，不启动建模工作进程、正式会话或恢复写入。加载前验证原档和全部变更，含重做。无效变更明确拒绝，回退请单独打开原件。仅显式另存命令以原子方式新建独立的 `lab.slot-copy/1` 文件，逐字节保留 UTF-8 原件和可选变更，含两个游标，拒绝覆盖。可单独重开验证。校验值无法证明作者。副本只供核对，继续编辑仍须保留原件与变更。

## Production integration gates · 正式接入门槛

These are proposed interfaces. None is a new production format. Follow the [per-file inventory](SlotBridge.md) in order.

以下均为待实施接口，尚未新增正式格式。结合[逐文件清单](SlotBridge.md)按顺序推进。

1. **Open and fork / 打开与分支** — In feature_editor.load validate with feature_history.History.unpack before starting a session. Add a read-only review path that cannot call start, persist or save over source. Fork into a fresh name only after explicit selection. Keep old history bytes and cursor intact. Reject a mismatched source hash, missing feature or unknown version before displaying a candidate.

   正式入口先解包，核对模式不得启动编辑会话或写恢复槽。仅显式另存才创建新分支。保留原始字节与游标，源摘要失配、缺特征或未知版本均阻止试读。

2. **Graph / 参数图** — In routing, sketch_linear and splice compile a versioned map keyed by immutable slot ID. Keep tie_channel for A. Persist a distinct ID for B, even after detach. Store profile, directed segment identity, side and driver separately from current coordinates. A mirror points to A and the profile midline. Detach materializes the evaluated inset and the opposite side in one transaction. Reject cycles and missing, split or ambiguous references unless inheritance is explicitly selected. E2/E4 are display numbers for this fixture only.

   以槽 ID 为主键。解绑不换 ID。轮廓、有向段身份、侧别、驱动和当前坐标分别保存。镜像依赖 A 与中线，解绑原子记录当时的内偏与对侧基准。环依赖拒绝。段失效、拆分或歧义须显式重选，禁止按最近坐标重绑。

3. **Impact / 影响** — Feed impact.snapshot and impact_editor from the same solved graph. Preserve separate reference and geometry flags even when both change. Include added, removed and downstream affected IDs. The current `lab.slot-impact/1` stdout report compares source and active overlay. It has no worker result or geometry certification.

   影响面板与编译器共用解算结果。引用和几何变化可同时标注，新增、删除与受影响下游按身份列出。当前命令行报告只比较原件与活动变更，不能充当建模收据。

4. **Receipt / 收据** — Keep forge.receipt/1 verification intact. A proposed revision must bind the validated design fingerprint, driver graph, operation IDs, per-slot datum and link, centre, angle, length, radius, floor and depth to one worker result. In features.receipt and kernel reject stale fingerprints before accepting bytes. Require unique native and exchanged cap assignments, all STL rim pairs and no extra cuts. Check both file hashes, volume and position against the same plan. Test order permutations, equal-volume shifts and digest-rewritten substitutions. A link-only change still invalidates the old design receipt.

   保留旧收据验证。新收据必须绑定设计指纹、依赖图、操作身份、逐槽基准和几何量及同次工作进程结果。拒绝过期指纹。原生与交换端面须唯一匹配，STL 全槽环无遗漏或多余切口。验证文件摘要、体积及位置，乱序、等体积错位与改写摘要均需反例。仅换引用也必须更新设计收据。

5. **Recovery / 恢复** — Reserve a new schema-specific Checkpoints namespace before enabling writes. Choose the minimum compatible reader across all revisions including redo. Do not reuse features.v15 or migrate on open. Validate current then previous only within the new namespace. Inject interrupted publish, damaged redo, failed rebuild, competing save and fallback to the untouched source. Until these pass keep the candidate outside production.

   新格式使用独立恢复命名空间，最低可读版本覆盖全部修订与重做。打开不迁移，不复用 v15 路径。只在新槽内验证当前与前一份。须测试写入中断、重做损坏、重建失败、并发另存及退回原件，未通过前不接入正式版。
