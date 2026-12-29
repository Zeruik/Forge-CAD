# Cable plate · 理线板

Development workflow for a synthetic desktop cable plate. The rectangular window passes through the plate. The amber channel has a flat bottom and square ends. Choose either or both. The existing two mounting holes stay fixed.

桌面理线板开发示例使用合成尺寸。矩形窗贯穿全板，橙色盲槽为直线、平底、方端。可单选或组合，两处安装孔位置保持不变。

![Qt offscreen editing / Qt 离屏编辑](images/cable-routing.png)

## Try it / 操作

1. Create a fresh pair with the first command below. In the feature editor load `pair.json`, select the outline, then **Window / blind channel**. The two groups can be toggled separately. Clearing both on an existing layout previews removal.
2. Enter a depth of 8 mm on the 8 mm plate. Preview is blocked. Restore 3 mm. Try a window drop of 8 mm to see the conflict with `port_left`. Restore 27 mm. Preview the solid and cancel, then preview again and commit.
3. Edit sketch rows 2 and 5 to `E2 = 21 cm` and `E3 - E5 = 20`. Edit port rows 2–5 to `R - L = 62`, `Y - E5 = -34`, `DL = 26`, `DR = 18`. Commit each preview.
4. Set window length, width, drop to 40, 14, 26. Set channel extension per end, width, rise and depth to 12, 8, 24, 4. Check the coordinates below. Undo, redo, save a fresh full JSON, reopen and export.

1. 用下方第一条命令生成新文件。在组合特征编辑器打开 `pair.json`，选择轮廓，进入**矩形窗 / 平底盲槽**。两组可独立勾选，已有开口时全不选可预览移除。
2. 在 8 mm 厚板上输入槽深 8，预览应禁用。改回 3，再将窗口中心下移量设为 8，观察与左圆的冲突。恢复 27，预览实体后取消，再预览并确认。
3. 按英文步骤 3 的方程分别修改草图第 2、5 行和双圆第 2 至 5 行，每次预览后确认。
4. 将矩形窗长度、宽度、下移量设为 40、14、26。将盲槽每端延伸、宽度、上移量、深度设为 12、8、24、4。核对下表，再撤销、重做、另存完整 JSON、重开并导出。

| mm | Initial / 初始 | Edited / 修改后 |
|---|---|---|
| L, R, Y | 66, 114, 48 | 74, 136, 46 |
| Window XYZ + size / 窗起点及尺寸 | (73,15,0) 34×12×8 | (85,13,0) 40×14×8 |
| Channel XYZ + size / 槽起点及尺寸 | (56,68,5) 68×6×3 | (62,66,4) 86×8×4 |

## CLI

```sh
python -m forge features outline examples/desk.features.json --ports examples/desk.ports.json -o pair.json
python -m forge features outline pair.json --routing examples/desk.routing.json -o routed.json
python -m forge features plan routed.json
python -m forge features build routed.json -o routed.zip
python -m forge features check routed.zip --against routed.json
```

The routing request replaces the entire set. Copy the current plan's revision and supply the desired groups as in the sample. For removal send only revision and `"remove": true`. Both centers use (L+R)/2. Window Y is Y−drop, channel Y is Y+rise, channel length is R−L+2×extension. Each enabled group needs all of its positive length strings. No free coordinates or second length driver for the channel. Keep 1 mm clearance and floor, with length greater than width for the channel. Remove dependent cuts before deleting the pair.

请求按当前 plan 的 revision 整组替换，仅保留需要的组。全部移除只提交 revision 与 `"remove": true`。两者中心 X 为 (L+R)/2，窗口中心 Y 为圆心高度减下移量，槽中心 Y 为圆心高度加上移量。槽长为 R−L+两倍延伸量。所有启用尺寸都要填正长度字符串，不能另填坐标或槽长。间隙和槽底至少 1 mm，槽长大于槽宽。先移除关联开口才能删除双圆。

Keep v9 and v10 originals. Save v11 separately even after undo because redo may contain routing. The v11 recovery slot is separate. ZIP contains only the active design. RC10 cannot open v10 or v11. These are fixed semantic roles on a dimensioned orthogonal plate. Rounded slots, arbitrary face naming, general sketch solving and structural validation are outside this workflow.

保留 v9、v10 原件。撤销后仍可能含 v11 重做记录，务必另存完整 JSON。v11 使用独立恢复槽。ZIP 只含当前设计。RC10 无法打开 v10、v11。这里只支持标注尺寸的正交板上固定角色的组合，未实现圆端槽、任意实体面持久命名、通用草图求解或结构验证。
