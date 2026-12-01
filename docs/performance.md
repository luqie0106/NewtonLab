# v0.1.1 调参卡顿：定位与 C++ 重构

## 可复现瓶颈

环境：macOS 15.8.3 / Apple Silicon，现有 Conda `py311` / Python 3.11.15，pywebview 6.1 原生 WKWebView，生产前端，1440×960 窗口。

基准 `python -m scripts.benchmark_ui --output artifacts/performance.json`：

- 同机、相同 1024² 图像、相同 8193 径向点 / 81 光谱点。
- 单色交替点击 532 / 632.8 nm，白光交替修改曲率半径 1 / 1.2 m，各 8 次，报告中位数。
- 点击计时到实际 Canvas `putImageData`（旧版）或 `drawImage`（新版）完成，另外采集 rAF 间隔及真实 Python 桥接往返。
- Python 计算单独运行 12 次，去掉前两次后统计中位数。
- 原始数据由脚本写入 `artifacts/`，该目录不提交，摘要如下。

| 指标 | v0.1.0 | C++ 重构后 |
|---|---:|---:|
| 单色：点击到绘制中位数 | 1396 ms | 69 ms |
| 白光：调参到绘制中位数 | 1470 ms | 71 ms |
| 单色：每次最长帧间隔的中位值 | 1323 ms | 29.5 ms |
| 白光：每次最长帧间隔的中位值 | 1390 ms | 30 ms |
| 单色：桥接往返 | 7 ms | 40 ms |
| 白光：桥接往返 | 11 ms | 45 ms |
| 单色：Python API（含原生渲染） | 0.86 ms | 24.26 ms |
| 白光：Python API（含原生渲染） | 5.75 ms | 27.82 ms |

旧 API 只生成径向剖面，新 API 还生成完整图像，后端耗时不能解释为同一计算变慢。原始瓶颈是 Vue 深层响应式 RGB 数组在百万像素循环中被反复访问；仅把 NumPy 公式换成 C++ 无法消除这一秒级阻塞。

## 改动范围

1. `backend/native/kernels.cpp`：C++17 / pybind11，两个计算内核：
   - `integrate_spectrum`：逐径向点积分 I(λ)×CIE(λ)，不构建巨大临时光谱矩阵；输出线性 XYZ。
   - `rasterize`：缓存归一化像素→径向索引及线性权重，生成 1024² RGB；只读缓存、每次独立输出，计算时释放 GIL。
2. `backend/physics/render.py`：Pillow 原生无损 PNG 编码；JSON 桥接携带 data URL，不增加独立图像服务、临时帧文件或网络 API。
3. `Interference.vue`：原生解码后一次 `drawImage`；带生成序号，过期解码不能覆盖新图。
4. `App.vue`：不可变计算结果用 `shallowRef`；图表数组缓存；16 ms 合并参数；同时仅一个仿真请求，忙时只保留最新参数。
5. 原有 NumPy 几何、SciPy 极小值 / 测量 / 拟合保持适合的职责。缺少原生模块会直接报错，避免悄悄回退到慢路径。

取舍：单色完整图像的 JSON 负载约从 174 KB 增到 1.59 MB，桥接略慢，但主线程不再承担数百万次代理读取，端到端明显改善。图像仍是 1024²、无损 PNG；没有通过降低分辨率或光谱采样来制造速度提升。当前测量支持约 70 ms 量级交互，并非宣称 60 FPS。

## 正确性与构建

- 37 项测试：原有物理与接口，加上 6 组球面 / 近轴、不同 V / n / 间隙的 C++–NumPy 光谱一致性（容差 3×10⁻¹³）、单色 / 白光像素逐值一致性、圆对称、并发帧独立性、原生输入边界。
- 原生内核不使用 fast-math，保留双精度相位与 round-to-even 像素取整。
- `scripts/desktop_smoke.py` 增加 21 次快速调参，验证最多一个并发仿真请求，并将最终显示像素与最后参数的独立新计算逐值比较。
- macOS 使用 Xcode Command Line Tools；Windows Actions 使用 MSVC。`python -m pip install -e .` 编译当前 Python ABI 的原生模块；PyInstaller 显式收集 `_native`。
- Windows 性能与真实 GUI 仍待实机验证；macOS 数据不能代表所有机器。
- Windows 构建后执行打包 EXE 的 `--self-test`：从中文文件夹启动，无 GUI 加载原生扩展，检查单色 / 白光 PNG、六项物理验证并写入中文文件名 JSON。此项保护 `.pyd` / Pillow 等打包依赖与 Unicode 文件访问，仍不等于 Windows GUI 验收。
