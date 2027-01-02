# Keep a project when changing versions / 换版时保留工程

**RC13 and compatible builds / RC13 与兼容构建** · F1912 uses project-v2-f1912-s1 and features.v16.f1912-s1. Close all writers first. Save DEV17 ordinary projects from their original editor. For feature history use gui --feature-copies → DEV17 and save each valid slot including pending to separate JSON files. No automatic migration.

请先关闭其他写入会话。DEV17 普通工程请在原版另存。组合历史通过 gui --feature-copies 选 DEV17，逐份另存有效档，含待处理档。无自动迁移。安装目录不同的兼容版本仍可能共用恢复档。

**Forge 0.2.0rc13 · Unsigned RC candidate for local evaluation / 未签名候选，仅限本地评估**

RC13 and `0.2.0.dev18+f1912.2` share the F1912 recovery location when using the same profile. A separate install prefix does not isolate it. Close the other editor, save ordinary projects and complete feature JSON files under new names, then verify copies privately before switching.

同一配置下，RC13 和 `0.2.0.dev18+f1912.2` 共用 F1912 恢复位置。不同安装目录不能隔离恢复档。关闭另一编辑器，普通工程与完整组合历史 JSON 分别另存新文件，换版前用隐私会话核对副本。

## English

### Back up feature recovery before starting another build

Use this private patch from its own Linux or source entry point. A parallel program directory can still share recovery. Save open work first, close all editors, and leave any lock in place. The original Windows launcher does not pass this new flag.

1. Run `forge-cad gui --feature-copies`. Add `--portable` only when using the corresponding portable data root. This window starts without an editor. In an existing workbench, **Version copies… → Feature histories…** can check a different, closed directory. Its own active directory stays locked.
2. Choose **F1912** for this build, **RC12**, **DEV16** or **DEV17** and click **Check histories**. The names describe storage. RC12 and dev16 share `project-v2` and its lock but use different feature filenames. Earlier F19.11 and F19.12 builds shared DEV17. The writer cannot be inferred from them. Never open two writers for one profile.
3. Inspect **Current** and **Previous** separately. Each can contain a complete timeline. **Review…** shows revisions and bindings. On the desk organizer, revision 2/3 can use v13 while its redo uses a v16 mirrored slot. RC12 rejects that entire file. A positive format check is provisional until you verify the copy with your target reader.
4. Click **Save JSON…** for each valid row. Choose different unused names outside recovery. Keep the exact copies and originals. Every copy includes the cursor, undo, redo and references. Change, cancellation, a lock or a used name prevents a confirmed save. If the last check fails after writing, keep both files. An invalid row stays disabled and its readable sibling can still be saved.
5. Close the dialog. Start the target reader with `forge-cad gui --private`, enter **Feature editor → Open copy** and choose the independent JSON. Check undo and redo. In a normal RC12 session even opening a copy can write recovery. Save changes separately. Undo does not downgrade a file. A geometry export cannot restore the history.

If recovery is blocked, save the on-screen state to a new JSON, then preserve the original directory. The patched automatic editor checks both generations before rotating, including unreadable fragments, invalid checksums and broken formulas in redo. The handoff does not repair files, unlock a session, clear recovery, write a converted version or claim that a power failure is safe.

### Save before switching

1. **Keep the originals.** In the older editor, save each open ordinary project as a separate `.forge` file in a document folder. Give each file a new name. Close other editors. RC12 and dev16 share the same ordinary recovery folder on a given profile. Either one can rotate both generations. For features use complete, separate JSON files.
2. Install this build into an empty, version-specific directory. Leave the old program, its registration and its data in place. Follow the [Linux guide](Linux.md) with a verified local wheel cache. An occupied prefix is refused. A separate installation directory alone cannot protect a shared older profile.
3. Start the candidate normally under the same profile. Select **Version copies…** in the bottom bar. **Open design** is the committed history on screen. **Older current**, **Older previous** and **Older pending** refer to the older shared folder. These labels identify slots. They cannot identify which version last wrote one.
4. Compare the cursor, revision count, redo count, next redo and the first 12 hexadecimal digits of the complete file's SHA-256. The preview shows up to two changed dimensions in the next revision. Two trays can both show 156 mm now, yet redo to different lengths. Reopen the copy to inspect all revisions, formulas and units.
5. Use **Save copy…** once for each history you want to keep, outside recovery storage. Wait for **Copy verified**. Close the dialog. **Open** the saved file explicitly to work on it. Merely saving an older copy leaves the current model and the older slots in place. A new save of the open design includes its retained undo and redo revisions.
6. Before retiring a version, close the editor and check the copy in the target version with recovery disabled. In Linux, use that version's own launcher, for example `"$old_prefix/bin/forge-cad" gui --private "$copy"`. Rebuild, undo, redo and check the dimensions. Save any further changes under another unused name. Keep the independent originals. A private session has no automatic recovery.

An **Unsupported revision 3/3 (redo)** message means that a checked three-revision file contains a design this reader cannot load after the current cursor. Keep the whole file. Changing the cursor or deleting the last revision cannot safely convert that history.

### When a check fails

| What you see | What to do |
|---|---|
| Older recovery locked | Close the older editor and reopen the dialog. An apparently stale lock also blocks reading. Keep the lock in place and investigate it in the original environment. You can still save the open design. |
| Unavailable, invalid or unsupported | Keep the old directory intact. Use the matching reader and existing independent backups. Valid sibling records can be saved separately. A valid current shape does not establish that hidden redo is readable. |
| Source changed | Close the dialog and review all slots again. The selected file may have changed while the picker was open. |
| Cancelled, occupied name or reserved path | Choose a fresh filename in a separate writable document folder. Leave recovery files under program control. |
| Copy unconfirmed | Preserve both the original and any new file. Recheck the source and destination. Try another new filename. A failed final check can leave a file on disk. |
| Recovery paused in this build | Follow [Save previous](RecoveryGuard.md). The older pending row never clears a record in another version. |

### Boundaries

The ordinary project formats remain `forge.project/1` and `forge.project/2`. The normal profile stores recovery and tasks under `TechABJ/ForgeCAD/project-v2-f1912-s1`. The portable mode uses the same suffix under its own user-data folder. The earlier shared sibling is `project-v2`. If a portable installation uses a different data root, save a separate project in the old location first. Private sessions do not scan old records. Clearing local history affects this version's storage. No automatic migration or older unlock runs. The checks assume a local filesystem and cooperative writers. Simultaneous external modifications and physical power loss are outside this guarantee.

RC12 reads feature histories up to v13. A file containing a v16 revision, including a revision in redo, needs a compatible feature editor. Undo retains redo. Use the older complete JSON to go back. **Open copy** in the feature editor keeps unsaved changes in memory. A feature ZIP, STEP or STL contains the selected geometry only. Preserve the full JSON separately. See [Paired channels](Paired.md) and [Privacy](Privacy.md).

## 中文

### 换版前先备份组合特征恢复档

此私有补丁适用于对应的 Linux 或源码入口。即使程序分目录存放，恢复位置也可能重合。先把手中工程另存，关闭全部编辑器，保留原锁文件。现有 Windows 启动器没有转发新增参数。

1. 运行 `forge-cad gui --feature-copies`，仅在使用对应便携数据根目录时追加 `--portable`。此窗口不会启动工作台。已打开工作台时，可用**换版另存… → 组合特征恢复档…**核对其他已关闭的目录，当前会话的目录仍被锁定。
2. 选择 **F1912**（当前）、**RC12**、**DEV16** 或 **DEV17**，再点**核对恢复档**。选项表示存储位置。RC12 和 dev16 共用 `project-v2` 及其锁，组合特征文件名不同。早期 F19.11 和 F19.12 共用 DEV17，文件名无法识别写入者。同一配置下仅保留一个写入会话。
3. 分别核对**当前档**和**上一代**，每份都可含完整历史。点**查看修订…**核对各条修订和引用。以桌面收纳盒为例，当前第 2/3 条为 v13，重做却可能含 v16 镜像双槽。RC12 会拒绝整份文件。即使格式预检通过，也须用目标版本实读副本。
4. 对每份有效档点击**另存 JSON…**。在恢复目录以外分别选择不同的新文件名。逐字节副本保留游标、撤销、重做及引用。来源变动、取消、锁定或重名均无法确认保存成功。若写出后核对失败，请保留原件及可能已生成的副本。坏档会禁用，另一份有效档仍可另存。
5. 关掉窗口，运行目标版 `forge-cad gui --private`，到**组合特征 → 打开副本**中选择独立 JSON。核对撤销和重做。RC12 普通会话仅打开就可能写恢复档。继续修改时另存新文件。撤销不会降低格式版本，几何导出无法恢复编辑史。

恢复写入被阻止时，请将画面中的内容另存新 JSON，并保留原目录。补丁会在编辑器自动轮换前检查两代内容，包括无法解析的片段、校验失败和重做中的无效公式。换版窗口不会修复文件、解除锁定、清除恢复记录或自动转换格式。尚未验证物理断电。

### 先另存，再切换

1. **保留原件。** 先在旧编辑器把打开的普通工程逐一另存到文档目录，每份使用全新的 `.forge` 文件名，然后关闭其他编辑器。在同一用户配置下，RC12 和 dev16 共用普通工程恢复目录，任一版都可能轮换两代记录。组合特征请分别保存完整 JSON。
2. 将新版本装在独立的空目录中，保留原安装目录、注册记录和用户数据。按 [Linux 指南](Linux.md)准备已核验的离线依赖。安装器会拒绝已占用的目标。即使程序分别安装，旧版的共享恢复记录仍有被彼此轮换的风险。
3. 在同一用户配置下正常启动本候选，点击底栏的**换版另存…**。**当前画面**是已确认的工程历史。**旧版当前档**、**旧版上一代**和**旧版待处理档**来自旧共享目录，档位只表示存放位置，无法据此推断最后写入它的版本。
4. 核对游标、总版本数、可重做步数、下一步重做的变化和完整文件 SHA-256 的前 12 位。预览最多列出下一步中改变的两个尺寸。两只托盘当前长度都可能是 156 mm，重做结果却不同。重开副本后再逐一核对各版的公式、单位和实际尺寸。
5. 对每份需要的历史点击**另存副本…**，在恢复目录外选未使用过的新文件名。等到显示**副本已核验**，关闭对话框。要继续编辑，请主动**打开**新文件。另存旧记录不会切换当前模型，也不会整理或释放旧档。另存当前画面会保留现有撤销与重做历史。
6. 保留旧安装，先关闭当前编辑器，再用目标版本的隐私会话检查副本。Linux 使用该版自己的启动器，例如 `"$old_prefix/bin/forge-cad" gui --private "$copy"`。检查重建、撤销、重做和尺寸。继续编辑时换新文件名保存。隐私会话没有自动恢复，请保留各版独立原件。

若显示**无法读取修订 3/3（重做）**，说明三条修订中，游标之后的第三条使用了当前读入器不支持的设计格式。请保留完整文件。移动游标或删掉末条修订都无法安全转换这份历史。

### 遇到异常时

| 提示 | 处理方式 |
|---|---|
| 旧目录已锁定 | 关掉旧版再重开对话框。残留锁同样会阻止读取，保留它，在原环境调查。仍可另存当前画面。 |
| 无法核验、已损坏或不兼容 | 保留整个旧目录，使用匹配版本和独立备份。仍可另存其他有效档。当前形状有效也可能含有无法读取的重做记录。 |
| 源记录变更 | 选文件时来源可能发生了变化，关闭窗口重新核对各档。 |
| 取消、重名或恢复目录受保护 | 在独立、可写的文档目录中选一个新名称。保留程序管理的恢复文件。 |
| 副本未确认 | 保留原件及可能已生成的文件，重新检查来源和目标，再选新名。写出后的最终检查可能失败。 |
| 本版自动恢复已暂停 | 按[另存上一代](RecoveryGuard.md)处理。换版窗口中的旧待处理档不会被清理。 |

### 适用范围

普通工程格式仍为 `forge.project/1` 与 `forge.project/2`。本版普通模式在 `TechABJ/ForgeCAD/project-v2-f1912-s1` 保存恢复记录及任务，便携模式使用其数据目录下同名子目录。旧版共用相邻的 `project-v2`。若便携版的数据根目录不同，请先在原位置另存独立工程。隐私会话不扫描旧档。清除本机记录仅操作本版目录。程序不会自动迁移或解除旧锁。适用前提是本机文件系统和协作式写入，未承诺任意外部并发写入或真实断电下的行为。

RC12 组合特征最高读取 v13。只要有 v16 修订，哪怕藏在重做里，都要用兼容版本。撤销保留重做，回退时请使用对应版本完整 JSON。特征编辑器的**打开副本**在保存前只驻留内存。特征 ZIP、STEP 和 STL 只含选中版本几何，请另存完整 JSON。参见[双槽操作](Paired.md)与[本机数据](Privacy.md)。
