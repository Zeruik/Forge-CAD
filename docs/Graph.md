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
