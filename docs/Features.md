# Feature documents · 特征文档

Experimental source CLI on the development branch. These two feature documents
use a separate format. Open them in a JSON editor. The template GUI and the
0.1.0 release cannot open them.

开发分支源码命令行实验功能。以下特征文档使用独立格式，可用 JSON 编辑器修改。
模板界面与 0.1.0 发行版无法直接打开它们。

```sh
python -m forge features plan examples/plate.features.json
python -m forge features build examples/plate.features.json -o plate.zip
python -m forge features check plate.zip
python -m forge features build examples/case.features.json -o case.zip
python -m forge features check case.zip
```

The plate has a pocket, four array holes and a central through hole in the floor.
Try changing `fields.bore.mm` from 6 to 8 in a copy and build to a fresh ZIP.
The case uses a validated v2 driver. Recompute its dependent fields with
`graph.edit` when changing wall thickness. Stale solved dimensions are rejected.

夹具板包含凹腔、四个阵列孔及腔底中心通孔。可在副本中把 `fields.bore.mm` 从 6 改到 8，
再另存新 ZIP。壳体通过 v2 参数图驱动。修改壁厚时用 `graph.edit` 重算驱动图，
过期的派生尺寸会被拒绝。

One rectangular extrusion, up to three disjoint top pockets and 16 vertical holes.
The 1 mm minimum web is a geometry constraint only. The worker reads STEP and STL
back before publication. The host compares area, volume, centroid, bounds and bore
geometry. The separate check command only verifies bundle consistency.

支持一个矩形拉伸体、最多三个互不相交的顶面凹腔和 16 个竖直孔。1 mm 最小余量只用于几何约束。
工作进程回读 STEP 和 STL，主程序复核面积、体积、重心、边界及孔几何。
单独的 check 命令只检查归档一致性。

## Windows x64 readback · 回读实测

Gmsh 5.0.0 reopened the exports in a separate process. Both STEP readers use OCCT.
No load, fit or hardware safety tests. 独立进程回读，两种 STEP 读取器均使用 OCCT。
未验证载荷、装配或实物安全。

| Sample / 样例 | STEP mm³ | STL mm³ | Facets / 三角面 |
| --- | ---: | ---: | ---: |
| Plate / 夹具板 | 58577.522204 | 58578.401110 | 1728 |
| Case / 壳体 | 71717.203553 | 71717.344094 | 1388 |
