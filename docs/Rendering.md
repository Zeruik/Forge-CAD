# Forge 0.1.0 · Viewport rendering / 视口渲染

**Keep the CPU renderer.** The three current parts benefit from reusing projected contours and a resting image. Even the slowest measured orbit P95 was under 26 ms after the changes. A temporal upscaler would first require a new rendering pipeline. Forge ships no GPU upscaler or frame generator.

**保留 CPU 渲染。** 三个样件复用了投影轮廓和静止画面，优化后最慢一组旋转 P95 低于 26 毫秒。接入时域超分需要先建立新的渲染管线。本版没有集成超分或插帧组件。

## Measurements / 实测

Windows 11 x64 · CPython 3.12.10 · Qt 6.12.1 offscreen · 720 × 680 logical pixels / 逻辑像素 · 2026-12-27

The [viewport](https://github.com/Zeruik/Forge-CAD/blob/v0.1.0/forge/viewport.py) draws the solid's mesh with [Qt's software rasterizer](https://doc.qt.io/qt-6/qpainter.html#performance). We alternated which version drew first on each frame. Each case used 20 synchronous repaints. P95 is the 19th sorted duration. Arrows show before → after in milliseconds. Preparation, first paint and peak working set are separate single-process observations of the updated version.

视口用 Qt 软件光栅化绘制实体网格。每帧轮换新旧版的绘制先后顺序，每种操作各测 20 帧，P95 取耗时升序第 19 项。箭头表示优化前 → 后，耗时单位为毫秒。末两列是优化版在单独进程中测得的一次性数据。

|Part / 样件 · DPR|Resting P95 / 静态|Orbit P95 / 旋转|Pan P95 / 平移|Prepare / first paint 准备 / 首绘|Peak / 峰值 MiB|
|---|---:|---:|---:|---:|---:|
|Bracket 支架 · 1×|14.850 → 1.231|7.070 → 5.951|7.320 → 4.124|10.956 / 17.244|55.25|
|Fixture 夹具 · 1×|11.949 → 0.817|11.014 → 9.439|8.433 → 5.838|16.300 / 16.884|56.52|
|Enclosure 外壳 · 1×|23.507 → 1.203|12.773 → 13.130|13.258 → 7.417|31.876 / 26.528|58.39|
|Bracket 支架 · 1.5×|21.214 → 1.218|11.014 → 12.291|14.691 → 10.652|10.809 / 18.062|62.43|
|Fixture 夹具 · 1.5×|22.552 → 1.561|19.242 → 18.738|14.924 → 12.183|16.072 / 28.541|63.40|
|Enclosure 外壳 · 1.5×|32.438 → 1.354|26.994 → 25.898|21.261 → 17.023|35.981 / 50.903|65.52|

Static redraw and pan improved in all six cases. Orbit P95 regressed on the 1× enclosure and 1.5× bracket. Peak working set grew by 1.93–4.56 MiB. First paint varied with host load and got slower in two cases. Qt imports through the blank window took 154–196 ms. The samples exclude CAD construction, physical display latency and GPU power. [Timings, CPU totals and mesh hashes](viewport-benchmark.json)

六组静态重绘和平移均有改善。1× 外壳和 1.5× 支架的旋转 P95 回退。进程峰值增加 1.93–4.56 MiB。首绘受主机负载影响，两组变慢。从导入 Qt 到空白窗口约 154–196 毫秒。未计入 CAD 建模、实体屏幕延迟或 GPU 功耗。[耗时、CPU 累计值与网格摘要](viewport-benchmark.json)

### Accuracy and fallback / 精度与回退

- The second identical repaint can cache one full-resolution image up to 8 MiB. Larger images and allocation failures use direct painting. Pan translates contours, then recomputes the projection on release. Labels and picking use live geometry. / 第二次相同重绘可缓存一张原分辨率画面，上限 8 MiB。超限或分配失败时直接绘制。平移时移动轮廓，松开后重新投影。标注和拾取使用实时几何。
- An outline shortcut changed resting pixels on the bracket and fixture. We removed it. All 72 matched states then agreed on pixels, sampled face IDs and label rectangles. Independent triangle depth checks found zero differences in 78,000 picks across 26 views. / 曾试用整圈描边捷径，因支架与夹具的静止像素改变而撤回。最终 72 个状态的像素、采样面编号及标注矩形一致。26 个视角共 78,000 次独立三角形深度核对无差异。

### Repeat on a checkout / 源码复测

With the pinned dependencies installed, run the [benchmark](https://github.com/Zeruik/Forge-CAD/blob/v0.1.0/tools/viewport_bench.py) in separate processes. Replace `bracket` with `enclosure` or `fixture`. The public script measures the current version. For the table we used `--mesh-dir` with prebuilt synthetic snapshots. The optional `--generate` route below rebuilds the samples and was outside this measurement.

按锁定依赖安装后，分别启动进程，样件名也可换成 `enclosure` 或 `fixture`。脚本测当前版本。上表用 `--mesh-dir` 读取已生成的合成网格。以下可选的 `--generate` 将重新建模，本轮未实测该分支。

```sh
python tools/viewport_bench.py --generate --part bracket --dpr 1 --frames 20
python tools/viewport_bench.py --generate --part bracket --dpr 1.5 --frames 20
python -m unittest tests.test_viewport
```

## GPU options / GPU 选型

This is a documentation review of desktop super resolution. No SDK was installed or tested. The exact SDK license and third-party terms govern any future shipment. Vulkan API support alone gives no assurance of a native Linux runtime.

以下核对桌面超分的官方资料，未安装 SDK 或实测硬件。再发布前须按选定版本核对完整许可和第三方条款。Vulkan 接口支持无法单独证明存在原生 Linux 运行库。

### NVIDIA DLSS Super Resolution

GeForce RTX 20–50 families support SR. Streamline 2.14.16 targets 64-bit Windows 10 RS3 or newer with D3D11, D3D12 or Vulkan integration. It needs color, depth and motion buffers. Evaluate Linux x86-64 separately via the native NGX library and Vulkan API. [GPU matrix](https://www.nvidia.com/en-us/geforce/technologies/dlss/) · [Streamline](https://raw.githubusercontent.com/NVIDIA-RTX/Streamline/v2.14.16/docs/ProgrammingGuide.md) · [SR inputs](https://raw.githubusercontent.com/NVIDIA-RTX/Streamline/v2.14.16/docs/ProgrammingGuideDLSS.md) · [Linux libraries](https://github.com/NVIDIA-RTX/RTXTF/blob/main/DLSS.cmake) · [Vulkan API](https://raw.githubusercontent.com/NVIDIA/DLSS/v310.9.16/include/nvsdk_ngx_vk.h)

RTX 20–50 系列可用超分。Windows 10 RS3 及以上的 64 位系统可评估 Streamline 与 D3D11、D3D12 或 Vulkan，需颜色、深度和运动矢量。Linux x86-64 另评估 NGX 原生库与 Vulkan。

Ship permitted object code in a substantive application for NVIDIA GPU systems, exclude development tools, retain protective terms and required attribution, and notify NVIDIA before commercial release. Check automatic-update and cloud restrictions. / 仅在面向 NVIDIA GPU 的实质性应用中分发获准的目标代码，排除开发工具，落实保护条款和指定署名，商业发布前通知 NVIDIA。另查自动更新与云部署限制。[RTX SDK license 310.9.16](https://raw.githubusercontent.com/NVIDIA/DLSS/v310.9.16/LICENSE.txt)

### AMD FSR SDK 2.4 · Upscaling 4.1.2

Windows 10/11, D3D12 or Vulkan 1.2. The ML path targets discrete RX 6000, 7000, 9000 and listed Ryzen APUs. Vulkan and newly added APUs require Adrenalin 26.10.1 or later. Other eligible GPUs can use the analytical 3.1.6 fallback. / Windows 10/11 可用 D3D12 或 Vulkan 1.2。机器学习路径面向上述独显与指定 Ryzen 核显。Vulkan 和新增核显需 26.10.1 及以上驱动。其他兼容设备可回退到 3.1.6 算法。[Requirements](https://gpuopen.com/amd-fsr-upscaling/) · [SDK](https://gpuopen.com/amd-fsr-sdk/)

Use the official signed loader and upscaler DLLs. Default redistribution is binary-only with copyright, permission, notices and disclaimers. Check the listed source exceptions separately. / 使用官方签名加载器与超分 DLL。默认只可分发二进制并保留版权、授权、声明和免责条款，另查指定源码例外。[License 2.4.0](https://raw.githubusercontent.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/v2.4.0/docs/license.md)

### Intel XeSS SDK 3.0.2 · XeSS-SR

Windows 10/11 x64. D3D12 supports Iris Xe or newer and other GPUs with SM 6.4 plus accelerated DP4a. Vulkan 1.1 needs the SDK's device-feature checks. Both use `libxess.dll`. D3D11 needs Arc or newer and `libxess_dx11.dll`. / Windows 10/11 x64 下，D3D12 支持 Iris Xe 及更新设备，其他厂商需 SM 6.4 和硬件 DP4a。Vulkan 1.1 须查询设备特性。两者使用前述通用库，D3D11 需 Arc 或更新设备及专用库。[Developer guide](https://raw.githubusercontent.com/intel/xess/v3.0.2/doc/xess_sr_developer_guide_english.md)

Redistribute unchanged binaries with Intel's copyright and terms in software and accompanying materials. No implied endorsement or reverse engineering. / 二进制须保持原样，在软件和随附材料中保留 Intel 版权及条款，禁止未经许可的背书及逆向工程。[License](https://raw.githubusercontent.com/intel/xess/v3.0.2/LICENSE.txt)

## Next experiment / 下一轮实验

1. **One adapter first.** If larger assemblies warrant a GPU prototype, compare Windows D3D12 and Windows/Linux Vulkan with the CPU path. Reserve OpenGL for compatibility trials and Metal for Apple hardware. Avoid splitting a viewport across GPUs given synchronization and memory costs. Return to CPU on device loss. / 大装配如需 GPU 原型，先单卡对比 Windows D3D12、跨 Windows/Linux 的 Vulkan 和 CPU。OpenGL 留作兼容测试，Metal 留待苹果硬件。跨卡需同步和内存管理，暂不拆分同一视口，设备丢失时回退 CPU。[Qt backends](https://doc.qt.io/qt-6/qrhi.html) · [Cross-adapter resources](https://learn.microsoft.com/en-us/windows/win32/direct3d12/shared-heaps) · [Vulkan groups](https://docs.vulkan.org/refpages/latest/refpages/source/vkEnumeratePhysicalDeviceGroups.html)
2. **Proposed thresholds.** If orbit P95 exceeds 33.3 ms in three runs, compare cached projection with progressive shading or lower-detail shadows during drag. Require a 15% P95 gain on slow cases, at most 5% regression elsewhere, and zero changes to sharp edges, visible face IDs, dimensions, final pixels and export hashes. Log CPU, memory and recovery time. / 若三轮旋转 P95 均超过 33.3 毫秒，比较投影复用、渐进着色和拖动时降低阴影细节。建议慢场景 P95 改善至少 15%，其他场景回退至多 5%。锐边、可见面编号、尺寸、最终像素及导出摘要须一致。记录 CPU、内存和恢复时间。

Any future reconstruction would be optional and restricted to shading. Picking, measurements, the [engineering model](Architecture.md) and STEP/STL exports remain independent of reconstructed pixels. / 未来如引入重建，只能可选地作用于着色层。拾取、测量、工程模型和 STEP/STL 导出始终独立于重建像素。
