# Local data and trust boundaries / 本地数据与信任边界

The v16 editor uses its own versioned feature checkpoints. Open Copy leaves recovery alone until you keep an edit or change the history cursor. Save As creates a separate file. No profile or licence migration runs automatically.

v16 使用独立的特征恢复槽。打开副本本身不写恢复，保留编辑或移动历史游标才会更新恢复。请另存为独立文件，不会自动迁移个人设置或授权。

Forge 0.2.0.dev16 has no account, telemetry, cloud inference or automatic updater. The rules, CAD worker, camera and export checks run locally. The Windows setup program downloads pinned archives from python.org and the Python Package Index unless its offline option is selected. Source installation may also contact the Python Package Index. These installation requests do not contain designs.

Forge 0.2.0.dev16 无需账号，不包含遥测、云端推理或自动更新。离线规则、几何造型、视图和导出检查都在本机完成。Windows 安装程序在未选离线模式时会从 python.org 和 Python 软件包索引下载锁定的安装文件。源码安装也可能访问该索引。安装请求不携带设计内容。

## What stays on disk / 磁盘内容

|Item / 项目|Contents and lifetime / 内容与保留期|
|---|---|
|Session / 会话|Two local snapshots of validated projects, up to 64 revisions each. Replaced as changes succeed. / 保留两代本地有效工程快照，每份至多 64 个版本，成功更新后轮换。|
|Feature editor / 组合特征|Two snapshots of confirmed feature histories, up to 32 revisions per file. Includes undone changes. The feature ZIP contains only the chosen revision. / 两代已确认的特征历史，每份最多 32 个版本，包含撤销的更改。特征 ZIP 只含当前版本。|
|Tasks / 任务|Last 80 transitions with time and elapsed milliseconds. No prompts, file names or geometry. / 最近 80 条状态、时间及耗时。不含指令、文件名和模型。|
|Worker / 建模进程|A private temporary folder holds the current STEP, STL and triangulation while checks run. The app removes it on normal exit. If the UI process dies, a surviving worker attempts to remove the current result when its input pipe closes. A machine crash may leave temporary data. / 校验时在专用临时目录中保存当前 STEP、STL 与三角网格。正常退出会清理。主界面意外退出后，仍在运行的建模进程会在管道关闭时尝试清理本次结果。若整机崩溃仍可能残留。|
|Saved work / 手动保存|A .forge file and the ZIP bundle contain **all retained revisions**, including undone edits. STEP and STL encode only the selected shape. Receipts contain dimensions and measurements. / .forge 和 ZIP 包会保存**全部保留的版本**，包括已撤销的更改。STEP 与 STL 仅含选中形体。回执有尺寸和实测值。|

Recovery uses the application's Qt local data location under TechABJ/ForgeCAD/project-v2. The second instance runs privately if this folder is locked. To remove project and feature snapshots and the event ledger, open **Tasks → Clear local history**. The next build will start a new record. This action leaves your saved documents intact. Sessions are not encrypted. The OS may maintain recent-file lists or file-dialog preferences.

恢复数据放在 Qt 本机应用数据目录下的 TechABJ/ForgeCAD/project-v2 中。目录已被其他实例锁定时，新窗口会切换到隐私会话。要清除工程与组合特征快照和事件记录，打开**任务记录 → 清除本机恢复记录**。下次建模会重新记录。已手动保存的文件会保留。会话未加密，操作系统也可能记录最近文件或选择框偏好。

Use `forge-cad gui --private` or `Forge.exe --private` to disable recovery and task persistence. This changes neither the temporary checking step nor explicitly saved exports. To share only a current design, share its verified STEP or STL, or construct a fresh single-revision design from public parameters. Review the actual files before sharing.

使用 `forge-cad gui --private` 或 `Forge.exe --private` 可关闭会话恢复和任务持久化。临时文件核验和主动保存仍会执行。如只想分享当前形体，优先选 STEP 或 STL，或由公开参数新建单版本设计。分享前请检查实际文件。

## Execution and scope / 执行与范围

The parser accepts a small grammar and never evaluates Python, shell commands, file paths or user-supplied operation lists. Strict decoding rejects duplicate keys, invalid lengths, unsupported schemas and unknown part kinds. The worker receives a newly validated design through a pipe. The environment is limited to system necessities. Cancelling kills only this window's own worker. This process boundary contains native crashes and controls timeouts. It is not an operating-system security sandbox.

解析器使用有限语法，不执行 Python、命令行、文件路径或用户自定义操作列表。严格解码会拒绝重复键、非法长度、未知版本和零件类型。建模进程只接收经过复核的结构化参数，环境变量限于运行所需。取消操作只停止当前窗口自己的建模进程。独立进程用于隔离本机库崩溃和控制超时，不提供操作系统级安全沙箱。

The tool does not open arbitrary third-party STEP or STL as editable projects. A bundle digest detects accidental changes. Anyone able to rewrite all files can recompute it. No cryptographic signature, manufacturing approval or hardware certificate is provided.

工作台暂不把任意第三方 STEP 或 STL 当作可编辑工程打开。摘要可发现意外改动，有权重写整包的人也可以重新计算摘要。回执不包含数字签名、制造许可或实机认证。
