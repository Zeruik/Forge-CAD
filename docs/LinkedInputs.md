# Desk tray · 桌面文具托盘

Feature editor → Open copy → examples/pencil-tray.history.json → port.
Keep the X formula. In Linked (plate_l) enter 18 cm and in Driver (driver.height) enter 78 mm, then rebuild once. Before labels refer to committed values. Check spacing 134 → 136 in the preview. Cancel keeps the original and redo. Keep revision commits both. Save as a new JSON before closing. Undo, save another JSON, reopen it and redo. Export ZIP contains only the active design.

组合特征编辑器 → 打开副本 → examples/pencil-tray.history.json → port。保留 X 公式。在关联输入 plate_l 填 18 cm，间接驱动 driver.height 填 78 mm，一次重建。“修改前”指已确认值。检查预览中的 spacing 从 134 变为 136。取消保留原件与重做记录，保留预览会将两项写入同一修订。另存新的完整 JSON，再撤销、另存另一份、重开并重做。ZIP 仅含当前设计。

The bracket parameter graph drives a rectangular tray. height is an auxiliary length, not tray thickness. spacing sets the hole X coordinate. Editing length alone makes the bore touch the bin. Editing height alone violates the driver clearance. At 180 mm, height 95 mm reaches the 1 mm driver limit and 95.01 fails. The linked row edits an existing independent input shared across features. A formula change refreshes the input list after commit. Only hole and array driver ancestors are covered.

本例借用支架参数图驱动矩形托盘。height 为辅助长度，盘厚固定 12 mm。spacing 决定孔心 X。只改板长会触仓壁，只改辅助值会违反驱动边距。板长 180 mm 时，辅助值 95 mm 正好满足 1 mm 的驱动余量，95.01 mm 会被拒绝。关联输入会修改跨特征共用的独立参数。公式变更确认后刷新输入列表。仅覆盖孔与阵列的驱动参数祖先。
