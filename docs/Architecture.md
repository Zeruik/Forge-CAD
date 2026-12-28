# Anatomy of a Forge build

```text
EN / 中文 request  ──► offline rules ──► design proposal ──► human review
parameter editor ─────────────────────────────────────────► rebuild
                                                            │
       versioned, complete millimetre design ◄───────────────┘
                  │
       dimensional checks + independent reference volume
                  │
       allowlisted recipe ──► bounded box / cylinder operations
                  │
       private worker ──► OCCT B-rep ──► STEP ──► re-imported solid
                           │              └────── surface / bore checks
                           └────► oriented mesh ──► binary STL ──► topology checks
                  │
       match revision and artifact hashes
                  │
       commit history cursor + update viewport + permit export
```

## Why the boundaries matter

- **Proposal.** `forge.intent` accepts a finite bilingual grammar. `forge.catalog` converts units, resolves a complete design and checks clearances. There is no implicit model API. A planner can be replaced as long as its proposal survives this same contract. The desktop requires a review click for text. The CLI separates `plan` and `build`.
- **Engineering model.** The editable source is a versioned, unit-tagged record with fully specified numeric fields. The catalogue emits ordered features with stable IDs, expected bounds and a separately calculated volume. A saved document cannot supply executable CSG. The registry currently admits only built-in tools. No arbitrary extension loading.
- **Execution.** `forge.jobs` runs at most one worker at a time per window. The worker revalidates before geometry construction, receives no request text or source document path and retains native libraries between edits. A cancelled job is discarded. Rebuilding a historical revision uses the same checks as a new design.
- **Evidence.** The kernel checks B-rep validity, solids, shell connectivity, face type and bore geometry. Material probes sample both sides of walls and openings. A new STEP reader checks the written bytes. STL is parsed separately from its binary representation with orientation, directed edge and connectedness checks. The UI commits only after the hashes, worker result and selected revision agree. Counters, tolerances and limits are described in [Verification](Verification.md).
- **Delivery.** `forge.delivery` binds exports to the selected revision. ZIP has four explicit members, fixed archive metadata and a content receipt. The checker does not extract members. A digest check alone cannot certify engineering correctness or prove origin.

## Formats and dependencies

|Technology|Decision|
|---|---|
|[CadQuery](https://cadquery.readthedocs.io/en/latest/intro.html)|Useful high-level construction API built on OCP. Forge currently calls OCP directly for the narrow set of operations and independent measurements.|
|[Open CASCADE Technology through OCP](https://pypi.org/project/cadquery-ocp-novtk/)|Exact solid modeling, topology and STEP exchange. Separate process. The no-VTK package keeps a second rendering runtime out of the application. See [NOTICE](../NOTICE).|
|[STEP and STL](https://cadquery.readthedocs.io/en/latest/importexport.html)|STEP carries the solid. Binary STL is a faceted surface and has no intrinsic unit tag. Interpret it as millimetres. Keep the Forge project for editing.|
|[glTF](https://www.khronos.org/gltf/)|Potential later delivery format for lightweight interactive scenes. It does not serve as the parametric source.|
|[OpenUSD](https://openusd.org/release/intro.html)|Consider for future assembly composition and variants. No USD plugin is shipped in this version.|
|[Qt for Python](https://doc.qt.io/qtforpython-6/)|Native controls and a CPU orthographic viewer. A spatial partition orders the kernel's tessellated faces for painting and picking without requiring a GPU.|

## Current limits

One solid at a time, three built-in recipes, analytic dimensions and a constant 1 mm topology guard band in the affected clearances. A selected clearance is a geometric observation. It does not predict loads, durability or safe manufacturing limits. No general sketch solver, assembly dynamics, full physics simulation, machine control or external AI execution is included.

## 中文概览

输入有两条路径。自然语言先生成可审阅提议，参数栏则由用户点击重建。两者进入同一套版本化毫米工程记录和尺寸校验。目录插件产生有序特征、预期包围盒以及独立解析体积。文件不能直接提供可执行布尔操作。当前插件固定在本地白名单内。

每个窗口最多维护一个串行建模进程。进程会重新验证工程，调用 OCCT 建立实体，校验闭合性、孔位和材料采样点，写入并回读 STEP 和二进制 STL。只有任务回执、版本和交付摘要一致时才更新当前模型。撤销和重做使用相同流程。视图由实体三角化获得，支持面拾取和外形尺寸编辑。当前几何校核不等于装配仿真、结构认证或实机试验。

CadQuery 提供更高层的造型接口，目前采用它使用的 OCP 绑定直接调用 OCCT。STEP 承担精确实体交换，STL 交付离散表面，导入方须按毫米解释。编辑历史保存在 Forge 工程文件中。glTF 可用于今后轻量预览，OpenUSD 可评估为装配组合与变体格式，本版均未接入。
