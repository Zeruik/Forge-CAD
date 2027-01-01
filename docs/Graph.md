# Reversible dimensions · 可逆尺寸

Development branch only. Requires the source checkout and the documented Python environment.
The 0.1.0 installer and GUI cannot open these graph documents.

仅开发分支可用。在源码根目录使用文档指定的 Python 环境。0.1.0 安装包和图形界面不支持图文档。

```sh
python -m forge graph plan examples/bracket.json examples/relations.json -o edit.json
python -m forge graph apply examples/bracket.json edit.json -o new.json
python -m forge graph diff examples/bracket.json new.json
python -m forge graph export new.json -o snapshot.zip
python -m forge check snapshot.zip
python -m forge graph apply new.json edit.json --reverse -o restored.json
python -m forge graph diff examples/bracket.json restored.json
```

Review the first command before running the second. Stop here to discard the proposal.
The preview reports **analytical** volumes in mm³. Application and reversal rebuild and
read back the solid before saving to a new file. Keep stdout for the receipt. An empty
final changes list means the solved dimensions, formulas and provenance were restored.
The original input stays untouched. A digest checks consistency, it does not authenticate authors.

第一步只生成补丁。查看解析体积（mm³）和尺寸差异后，可随时停止。应用和逆操作都要重建并回读实体，
成功后才保存新文件。标准输出包含收据。最后差异列表为空表示尺寸、公式和来源已恢复，原文件始终保留。
摘要用于一致性检查，不能证明作者身份。

| JSON edit / 修改 | Effect / 作用 |
|---|---|
| `{"length":"11 cm"}` | Set 110 mm directly / 直接设为 110 毫米 |
| `{"spacing":"=length-4*hole"}` | Bind hole pitch / 孔距随长度和孔径联动 |
| `{"spacing":null}` | Freeze the previous value before a later override / 冻结旧值，下一次可直接改写 |

Use a standalone schema 1 or 2 design. A v1 import receives the source label
`import`. Use a new output name each time. Preserve **new.json** and **edit.json**
together for reversal. ZIP holds a numeric v1 snapshot, STEP, STL and a geometry
receipt. The check command validates archive integrity only. No strength or safety test.

输入独立的 v1 或 v2 设计 JSON。v1 导入时标为 import。每次另存为新文件。
请同时保留 new.json 和 edit.json 以便撤销。ZIP 内含 v1 数值快照、STEP、STL 和几何收据，
不含联动公式。check 只验证归档完整性。未开展强度或安全测试。

## Desktop preview · 桌面预览

![Verified before and after solids / 重建前后实体](images/graph-preview.png)

Run `python -m forge gui --private` on this branch. Set bracket pitch to
`=length-4*hole`. Rebuild, then keep the revision. Change length to `11 cm`
and rebuild. The pitch changes from 64 to 78 mm. Each view fits independently.
Back to draft keeps the previous solid. Clearing a formula freezes its last value.
The checks use a real worker before approval. The GUI saves linked history in
forge.project/2, including in GUI ZIPs. Use this branch to reopen those projects.
The graph export command above remains a numeric snapshot.

本分支运行 `python -m forge gui --private`。支架孔距输入 `=length-4*hole`，
重建后保留该版本。长度改为 `11 cm` 并再次重建，孔距由 64 变为 78 毫米。
两侧视图分别缩放，返回草稿保留原实体。清空公式则冻结最近的求解值。
确认前已经由真实内核重建并回读。GUI 工程及其 ZIP 使用 forge.project/2 保留关系历史，
请用开发分支重新打开。上文 graph export 命令仍导出数值快照。

Run `python -B tools/graph_acceptance.py --out out/graph --lang zh` for isolated Qt
offscreen interaction and recovery. Use a fresh directory. 使用全新目录运行此命令可复核
离屏界面交互及恢复。 [Feature examples / 组合特征样例](Features.md)

### Side-by-side recovery · 并行版本恢复

The development GUI uses a shared compatible `project-v2-f1912-s1` subdirectory for local sessions
and the job ledger, including portable mode. To migrate, open a copy of a trusted v1
project and save to a new name. Keep the original v1 file for use with 0.1.0.
Opening a v2 project in 0.1.0 is unsupported. [Version copies](Switching.md) reads older ordinary records on request. RC12 and dev16 share one old folder.

开发版 GUI 将恢复文件及任务日志放在兼容构建共用的 `project-v2-f1912-s1` 子目录，便携模式同样隔离。
迁移时打开可信 v1 工程的副本，另存为新文件，原文件留给 0.1.0。旧版不支持 v2 工程。
RC12 和 dev16 共用旧的普通工程目录，请先[换版另存](Switching.md)。

```sh
python -I -B tools/graph_migration.py --out out/migration
```

Use a new directory and a source Python environment. CI uses a v1-format sample from
source. On Windows, pass `--old-python` pointing to the trusted 0.1.0 runtime to use
the installed writer and reader. This checks file migration across separate GUI
processes. Installer replacement and other products require separate tests.

使用源码环境和新目录。CI 由源码生成 v1 格式样例。Windows 可通过 `--old-python`
指定受信任的 0.1.0 安装版运行时来创建及回读原文件。此项覆盖不同 GUI 进程间的文件迁移。
安装程序升级及其他产品的共存须另行验证。
