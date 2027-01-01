# Ordinary project recovery / 普通工程恢复

**F19.7 experimental branch.** This change applies to the ordinary workbench. The RC12 and fixed `446c188` installers do not contain it. Their version strings and the separate feature editor have not changed.

**F19.7 实验分支。** 这次修改只适用于普通工作台。RC12 和固定在 `446c188` 的安装包都未包含该修改。安装版本号和组合特征编辑器保持原样。

**F19.8** carries this safeguard in a separately versioned package. [Version copies](Switching.md) can read older pending projects without releasing them. The tests below describe the earlier overlay control. They do not verify an installed F19.8 package.

**F19.8** 在独立版本的包中保留此保护。[换版另存](Switching.md)可读取旧待处理工程并保留旧记录。下方的源码覆盖试验用于早期对照，F19.8 还需独立安装验收。

## When automatic recovery pauses / 自动恢复暂停时

1. Save the project you see to a new **.forge** file outside the recovery folder. A failed automatic save may leave a newer edit only in this window.
2. If **Save previous…** is visible in the footer, use a second, unused **.forge** name. This is the previous project from before the interrupted rotation. It can be a different part from the one on screen. Cancel, an occupied name, or an unverified output keeps the recovery record available. If the copy was verified but cleanup failed, keep the saved file and inspect the folder before retrying.
3. Check both files separately in private sessions. Compare the part, dimensions, cursor, formulas and redo history. Restart the experimental workbench to resume automatic recovery after resolving the pending copy. Keep the files before switching versions. An older editor can read supported copies, but cannot complete this interrupted rotation for you.
4. If the record is unreadable or from a newer version, leave the recovery folder intact. Use a reader that understands that version. Keep separate, complete JSON histories for the feature editor.

1. 先把当前画面的工程保存到恢复目录之外，使用全新的 **.forge** 文件名。自动保存失败时，最近一次修改可能只存在于当前窗口。
2. 如果底栏出现**另存上一代…**，请再选一个未用过的 **.forge** 文件名。它保存的是本次轮换开始前的上一代，可能与屏幕上的零件完全不同。取消、重名或输出核验失败时，待处理记录会保留。如果提示副本已核验但清理失败，请保留已保存的文件，检查恢复目录后再重试。
3. 分别在隐私会话中重开两份文件，检查零件、尺寸、游标、公式及可重做的历史。处理完待恢复记录后，重启实验工作台，恢复自动写入。切换版本前保留两份工程。旧版能读兼容的副本，无法替本版完成中断的轮换。
4. 若记录损坏或来自更新的版本，请原样保留恢复目录，使用支持该版本的读入器。组合特征编辑器的完整 JSON 历史仍需另存。

## What survives / 各阶段的磁盘状态

In this table A is the current project, B is a different validated previous project, and C is the proposed replacement. Only a complete, verified project is offered for rescue. A normal file open reads the current slot first, then the ordinary fallback. A pending B never silently becomes the active design.

表中 A 是当前工程，B 是内容不同且核验有效的上一代，C 是拟写入的新工程。只有完整且可核验的记录才提供另存。启动时先读当前档，再尝试普通前代档。程序不会擅自将待处理的 B 切换到当前画面。

| Phase / 时点 | `session.forge` | `previous.forge` | `previous-pending-v1.forge` |
| --- | --- | --- | --- |
| Before rotation / 轮换前 | A | B | — |
| B protected / 已保全 B | A | B | B |
| Between replacements / 两次替换之间 | A | A | B |
| Current published, cleanup pending / 新档已发布，清理前 | C | A | B |
| Clean success / 正常完成 | C | A | — |
| Final publication refused, rollback successful / 最终替换被拒，还原成功 | A | B | — |
| Final publication and rollback refused / 最终替换和还原均被拒 | A | A | B |

The writer validates both original histories and the proposal, including hidden redo. It stages the two replacements in the same directory and flushes both. Before evicting a distinct valid B, it publishes the exact original B bytes exclusively, flushes the directory on POSIX, then compares all three files. After publishing the backup, it verifies that both slots contain A before replacing the current name, even on the first rotation. After publishing C it verifies C and A after the directory flush before retiring the matching pending file. On a rejected last replacement, it moves the protected B back only if both slots still match the expected A. With no previous project, a failed first rotation can leave a duplicate A.

写入前核验原有两代和新工程的全部历史，包含隐藏的重做行。两次替换都先在同目录暂存并刷新。若存在不同且有效的 B，程序先用不可覆盖的新名称保存 B 的原始字节。在 POSIX 系统刷新目录后再比对三份文件。备份发布后，须确认两份普通快照都完整保留 A，才允许替换当前档。首次轮换也执行这一步。发布 C 后同样先刷新目录，再核对 C、A 和待处理文件，确认后才清理。如果最后一次替换失败，只有两份普通快照仍与 A 完全相同时，才将受保护的 B 移回原位。首次轮换尚无前代时，失败可能留下两份 A。

After a restart, any remaining pending record blocks automatic writes and clearing. This also applies to unsupported, empty, malformed, oversized or nonregular entries. The ordinary slots retain their existing fallback for truncated files. A verified rescue uses a new name outside recovery storage. The workbench compares the full saved bytes after the directory flush, rechecks the pending file, then removes it. Until that handoff completes the two ordinary slots can both contain A. Save the active work independently.

重启时，仍在的待处理记录会阻止自动写入和清除本机记录。未知版本、空文件、无法解析、超限或非常规的占位也会阻止操作。普通两代快照仍保留截断时的原回退策略。另存上一代须使用恢复目录外的新文件名。工作台在刷新目录后核对导出的全部字节，复核待处理记录，再移除该记录。在交接完成前，两份普通快照可能都是 A。请单独保存当前工作。

## Scope and verification / 核验范围

F19.7 targets a single Qt session lock and local process failures. Windows follows the file-flush path without a POSIX directory barrier. Disk write caches, physical power failure, arbitrary concurrent modifications, remote filesystems and Windows-native behavior remain unverified. Temporary files can remain after a crash. They are excluded from the recovery decision. See [local data](Privacy.md).

F19.7 在单一 Qt 会话锁下处理本机进程失败。Windows 执行文件刷新，不执行 POSIX 目录刷新。存储设备缓存、物理断电、任意外部并发写入、远程文件系统和 Windows 原生行为均待验证。进程中断后可能残留暂存文件，程序不会把它们作为恢复成功的依据。详见[本机数据](Privacy.md)。

Use only fresh test directories and synthetic projects. The Qt probe needs the unchanged development runtime's package directory and the earlier distribution check's `old-full.forge` and `new.forge` inputs. It uses the workbench modules, now including switching.py, with the original worker. Use a different empty directory for each invocation. The restart probe stops only its own disposable writer while the lock is held and starts two new Qt processes. The backend is offscreen.

仅使用新的测试目录和合成工程。Qt 验收需要原开发运行时的包目录及前次分发验证的 `old-full.forge` 与 `new.forge`。测试只加载工作台相关源模块，现含 switching.py，使用原版建模进程。每次调用都提供不同的空目录。重启验收在持锁时结束自己的临时写入进程，随后启动两个新的 Qt 进程。图形后端为离屏。

```sh
python3 -B -S -m unittest -v tests.test_rotation tests.test_recovery_guard tests.test_projects
python3 -IBS tools/snapshot_acceptance.py "$PACKAGES" "$CASES" "$EMPTY_A" overlay --restart
python3 -IBS tools/snapshot_acceptance.py "$PACKAGES" "$CASES" "$EMPTY_B" overlay --rotation
python3 -IBS tools/snapshot_acceptance.py "$PACKAGES" "$CASES" "$EMPTY_C" overlay
```

The original `cac953d` could offer a memory copy after a refused rollback. A fresh process lost that option. In the new workflow the synthetic previous fixture reopens at a 56 mm gap, redoes to 64 mm and undoes to 56 mm. A separate control with the same active design but a 72 mm redo guards against matching only the visible model.

原 `cac953d` 在还原被拒后能提供内存副本，重启后该入口消失。新流程可重开合成夹具，初始开口为 56 mm，重做至 64 mm，再撤销回 56 mm。另一个对照使用相同的当前形体，重做后却应为 72 mm，可发现只比对当前模型的问题。
