# Forge · Changes / 版本记录

## 0.2.0rc13 · Source candidate / 源码候选

- Edit paired channels and review pocket formulas in Impact. A changed upstream formula can affect the next edit even when the current dimensions match.
- 可编辑双槽，并在“变更影响”核对收纳仓的上游公式。当前尺寸相同，后续修改仍可能产生不同结果。
- Keep separate full JSON histories. RC12 reads through v13, including redo. Use [version copies](docs/Switching.md) before changing editors. This candidate is unsigned and for local evaluation only.
- 请分开保留完整历史 JSON。RC12 最高支持 v13，重做记录也受此限制。换版前请[另存副本](docs/Switching.md)。本候选未签名，仅供本地评估。

## 0.2.0.dev18+f1912.2 · Private Linux candidate / Linux 内部候选

- Compatible builds share the F1912 recovery family. Close other editors, then use `forge-cad gui --feature-copies` to review DEV17 separately. Keep a full JSON copy of every valid slot, including pending work. A compatibility copy may lose history.
- 兼容构建共用 F1912 恢复目录。先关闭其他编辑器，再用 `forge-cad gui --feature-copies` 单独核对 DEV17。请逐份另存有效档的完整 JSON，包括待处理档。兼容副本可能丢失历史。
- After an interruption, keep the exact pending backup. Resume autosave only after reviewing the three records and confirming the backup. If the records change or validation fails, keep all originals and save edits separately.
- 轮换中断后保留待处理档的原样备份。核对三份记录并确认备份后再恢复自动保存。若记录改变或校验失败，请保留原档，将修改另存。
- The Linux package checks build identity before assembly. This source review adds regression checks and updates notes after the private package was built. No Windows build or full upgrade result is claimed.
- Linux 打包前检查版本一致性。本次源码复核在私有包构建后补充测试和说明，未验证 Windows 构建或完整升级。

## 0.2.0.dev17+f198.2 · Internal candidate / 内部候选

- Identify an unreadable future revision by its position and redo status after verifying the history checksum. / 核验历史摘要后，指出无法读取的修订位置及是否在重做中。
- Isolate ordinary recovery by build version. Review the next redo and copy older histories without rotating them. / 按构建版本隔离普通工程恢复。可查看下一步重做，将旧历史另存，保留原目录。
- Keep the interrupted-rotation safeguard and package both recovery guides. / 保留轮换中断保护，随包提供两份恢复指南。
- Keep separate complete feature JSON files. No format upgrade. / 组合特征完整 JSON 请分版本保存。未改文件格式。

## 0.2.0.dev16 · Unreleased / 未发行

- Edit a second angled slot with its own directed reference or mirror the first between facing sides. Review link changes in the feature editor. / 双槽可独立定位或对相向竖边的中线镜像，在组合特征中检查驱动变化。
- Keep v16 history and recovery separate. Recheck both slots, horizontal rims and closed mesh topology. / v16 历史和恢复独立，复核两条槽、水平边界环和网格闭合性。
- Opening a copy no longer rotates feature recovery. / 仅打开副本不再轮换特征恢复档。
- Locate rejected slot positions on the plan. Keep independent dimensions when switching modes. / 在图中定位冲突槽，切换模式时保留独立尺寸草稿。
- Reject missing diameter information hidden behind an incompatible older receipt label. / 拒绝以不兼容旧版标记掩盖孔径信息缺失的收据。

## 0.2.0rc12 · Release candidate / 候选版

- Inspect how moving a datum, splitting an edge or selecting the other wall affects cable cuts. / 预览基准移动、拆边和换边对开口的影响。
- Keep the horizontal square end or choose a horizontal or vertical round channel. Verify actual slot rims in STL even when a displaced mesh carries a matching file digest. / 保留水平方端槽，新增横竖圆端槽。核对实际 STL 槽壁，识别重新计算摘要的错位网格。
- Save v8–v13 full histories separately. RC11 rejects v12 and v13. / v8 至 v13 完整历史分别另存，RC11 拒绝 v12 和 v13。

## 0.2.0rc11 · Release candidate / 候选版

- Start a cable box with two driven circles, a window and a blind channel. Restore prior cut sizes from retained history. / 新建理线盒，双圆驱动矩形窗和盲槽，可从保留历史取回尺寸。
- Transfer holes to the selected pocket by identifier even when other cuts follow it. / 修复后续开口干扰凹腔孔组转移的问题。
- Keep separate JSON histories. RC10 rejects v10 and v11 even on redo. / 请分别另存完整历史，RC10 无法读取 v10 或 v11，包括重做分支。

## 0.2.0rc10 · Release candidate / 候选版

- Solve orthogonal edge positions, distances, alignments and shared midpoints. Locate conflicting, redundant and missing equations. / 联立求解正交边位置、间距、对齐与共用中线，定位矛盾、冗余及自由变量。
- Insert a rectangular inward notch or merge five segments. Select the successor explicitly. Extra dependencies block deletion. / 矩形开口与五段合边须明确选择继承段。存在额外依赖时拒绝删除。
- Preserve full v8 backups before editing. RC9 rejects v9 history including redo. / 编辑前保留完整 v8 备份。RC9 拒绝包含 v9 重做分支的历史。

## 0.2.0rc9 · Release candidate / 候选版

- Move two directed orthogonal edges and a single base row together. Reassign lost edges explicitly. / 同步修改两条正交定位边与底板单排孔，失效边须明确重选。
- Show the full history version even after undo. Keep RC7 and RC8 backups before saving v7/v8. / 撤销后仍显示完整历史版本。保存 v7/v8 前请保留 RC7、RC8 备份。

## 0.2.0rc8 · Release candidate / 候选版

- Extrude tapered and concave orthogonal sketches. Check pocket and bore clearance. / 双斜边与正交凹轮廓拉伸，检查孔腔余量。
- Reject stale edge edits. Preserve v5/v6 history in separate files when switching to RC7. / 拒绝过期边引用，切换 RC7 前另存 v5/v6 完整历史。

## 0.2.0rc7 · Release candidate / 候选版

- Link or separate local hole diameters across pockets. / 跨仓联动或拆分局部孔径。
- Find conflicting pairs before rebuilding and resize the receiving group in one revision. / 重建前标出冲突孔对，一次完成联动改径。
- Check shared dimensions against the exported design. Keep full JSON backups when switching versions. / 对照导出设计核验共用尺寸。换版前请备份完整 JSON。

## 0.2.0rc6 · Release candidate / 候选版

- Persist hole and pattern offsets through resizing and recovery. / 孔与阵列边距可随尺寸更新，恢复后仍然有效。
- Adjust opposite rows in one edit or bind them to named walls in v4. / 一次调整两排孔，或在 v4 中持续绑定到指定边。
- Compare a ZIP with the active design and locate changed STL rims. / 对照当前工程与 ZIP，定位 STL 孔口差异。
- Save full JSON history first. RC5 rejects v4. RC3 copies freeze wall and center links and omit history. / 先另存完整 JSON 历史。RC5 拒绝 v4，RC3 副本冻结边距与居中并省略历史。

## 0.2.0rc5 · Release candidate / 候选版

- Replace a pocket without losing its drilling pattern. Only complete groups transfer. / 换腔保留钻孔图，阵列只允许整组转移。
- Move and resize a rectangular pocket in one revision. / 凹腔位置和长宽可一次联动修改。
- Edit indirect formula inputs after removing the original feature. / 移除原特征后仍可编辑间接公式输入。
- Try the seven-hole tray in [the fixture guide](docs/Features.md). Save separately before switching between RC4 and RC5, which share the v3 recovery slot. / 新增七孔托盘夹具。RC4 与 RC5 共用 v3 恢复槽，换版本前请另存完整工程。

## 0.2.0rc4 · Release candidate / 候选版

- Move a fixture pocket with its holes and keep individual holes centered after resizing. / 夹具凹腔可与所属孔一起平移，单孔可在调整尺寸后保持居中。
- New center constraints use v3. Keep your full history. RC3 copies freeze centered coordinates and retain linked array pitches. / 居中约束使用 v3。请保留完整历史，RC3 副本冻结居中坐标，保留联动孔距。
- Feature archives now check declared operations, constraints, dimensions, bore counts and binary STL facet counts against the design or payload. / 组合特征归档新增操作序列、约束、尺寸、孔数与二进制 STL 面数核对。

## 0.2.0rc3 · Release candidate / 候选版

- Keep array margins equal as a case changes size. / 壳体改尺寸后，阵列可保持两端等边距。
- New constraints and histories use version 2. Save the original first. **RC2 copy** creates a separate file with fixed pitches and no undo history. / 新约束与历史使用版本 2。请先保存原件。**RC2 副本**单独写入，冻结等边距孔距且不保留撤销历史。
- Separate recovery slots protect older sessions. Install in a new directory. / 恢复槽独立，保护旧会话。请安装至新目录。

## 0.2.0rc2 · Release candidate / 候选版

- Array conflicts show the pitch range and focus the input. / 阵列冲突显示孔距范围并定位输入框。
- Offline checks list missing dependencies. Windows cache downloads validate resumed responses. / 离线检查列出缺包，Windows 缓存工具校验续传响应。
- Install alongside RC1 or 0.1.0 in a fresh directory. Keep original files. Screenshots from earlier previews illustrate unchanged controls. / 请用新目录并行安装并保留原文件。未变化的操作沿用早期预览版实拍截图。

## 0.2.0rc1 · Release candidate / 候选版

- Linked dimensions, independently rebuilt previews and reversible history. / 联动尺寸、重建预览和可逆历史。
- Feature editor with array resizing, cut validation, two recovery snapshots and verified ZIP export. / 组合特征、原位修改阵列、切除校验、两代恢复和 ZIP 回读。
- Separate project-v2 sessions. Keep v1 originals for rollback. / 新版恢复目录独立，请保留旧版工程用于回退。

## 0.1.0 · 2026-12-27

First public evaluation build by TechABJ. / TechABJ 首个公开评估版本。

- Editable bracket, enclosure and fixed fixture designs with local English and Chinese proposals, parameter checks and explicit review. / 支架、开口外壳、固定定位夹具，支持中英离线指令、意图审阅和参数校验。
- Native Qt CPU viewport, feature and face inspection, clickable overall dimensions, reversible history and two recovery generations. / 原生 Qt CPU 视图、特征及面检查、外形尺寸编辑、版本撤销及两代快照。
- Isolated OCCT execution, STEP and binary STL readback, synthetic examples and portable evidence bundles. / 进程隔离的 OCCT 建模、STEP 和二进制 STL 回读、合成样件和核验包。
- Unsigned Windows x64 setup, portable mode, per-user maintenance and offline Linux x86-64 user installation. / 未签名的 Windows x64 安装器、便携模式、用户级维护和 Linux x86-64 离线安装。

### Observed during development / 开发期记录

- A Windows directory handoff could fail with access denied. Publication now waits briefly for held files and supports cancellation. A legacy TLS default also failed during setup. Targeting .NET Framework 4.8 restored the system TLS policy and the end-to-end online install passed. / Windows 曾出现安装末步拒绝访问和旧连接策略导致的下载失败，现有界等待文件释放并允许取消，目标框架改为 4.8 后联网安装通过。
- A killed workbench could leave uncommitted geometry in temporary storage. The worker now discards its own outstanding result on control-pipe loss. A simultaneous system crash can still leave data. / 工作台突然中断曾遗留未提交的几何文件。现由子进程在管道断开时清理本次产物，整机崩溃仍可能残留。
- A first viewport optimization changed a few pixels and was removed. The retained optimization improves static redraw and pan at a memory cost. Two rotation cases regressed. / 已撤回导致像素改变的绘制捷径，保留改善静态重绘和平移的方案。额外占用内存，两组旋转略有回退。
- Linux X11 needs the distribution's XCB dependencies. Chinese needs a CJK font. STL tessellation can vary across OS builds. / Linux X11 需要对应 XCB 库。中文需要字库。跨系统的 STL 细分可能不同。

See [verification](docs/Verification.md) and [data handling](docs/Privacy.md). No simulation, hardware safety or manufacturing certification is implied.
