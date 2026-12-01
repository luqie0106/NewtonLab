# NewtonLab

**牛顿环干涉现象的交互式数值仿真与虚拟测量**

大学物理科创项目的单实验桌面软件。v0.1.1 在首版原型基础上增加 C++ 计算内核，修复调参卡顿；围绕牛顿环完成「调参观察 → 虚拟测量 → 拟合反演 → 理论验证」闭环。默认中文，支持深浅主题，运行时无需联网。

![NewtonLab 在 macOS 原生 WKWebView 中实际运行](docs/screenshots/simulation-dark.png)

> 截图来自真实 Python + pywebview 桌面窗口，不是设计稿或预设干涉图。

## 功能

- **干涉仿真**：波长、曲率半径、折射率、中心间隙、视场及可见度联动；球面 / 近轴模型可切换。Python 生成数值剖面，C++ 执行像素插值，Canvas 异步解码显示等比例二维干涉图。
- **光学过程**：随曲率、间隙和径向位置联动的 SVG 装置图；厚度、光程差与包含半波损失的相位读数；KaTeX 公式。
- **白光**：等能光源 E，380–780 nm、5 nm 步长，CIE 1931 色匹配函数解析近似与 sRGB 转换；不是彩虹着色。
- **虚拟测量**：鼠标选环 → 数值极小值吸附 → 1024 px 双端标尺读数；可控高斯读数噪声；支持自动扫描、级次校正、删除与 CSV 导出。
- **反演与验证**：带截距的 D²–k 线性拟合，反演 R 或 λ，显示标准误差、相对误差、R² 和残差 RMSE；6 项独立物理验证。
- **导出**：干涉 PNG、拟合 PNG / JSON、测量 CSV、参数及全实验 JSON。保存使用系统文件对话框。

<details><summary>更多真实运行截图</summary>

![虚拟测量与拟合](docs/screenshots/measurement.png)
![白光光谱积分](docs/screenshots/white-light.png)
![浅色主题](docs/screenshots/simulation-light.png)
![理论验证](docs/screenshots/validation.png)

</details>

## Windows 下载与运行

在本仓库 **Releases → v0.1.1** 下载 `NewtonLab.exe` 与 `SHA256SUMS.txt`，或从 **Actions → Windows build & release → Artifacts** 下载便携发行文件。

1. Windows 10 / 11 x64，安装 **Microsoft Edge WebView2 Evergreen Runtime**（Windows 11 通常已提供）。安装包：https://developer.microsoft.com/microsoft-edge/webview2/
2. 直接双击 `NewtonLab.exe`。无需安装 Python、Node.js 或开发依赖。首次启动需将内嵌资源解压到系统临时目录，可能需要几秒。
3. 可用 PowerShell `Get-FileHash .\NewtonLab.exe -Algorithm SHA256` 对照校验值。

程序为未代码签名的课程原型。详见 [Windows 运行说明](docs/windows.md)。**Windows 自动打包成功与真实 Windows GUI 验收是两件事；当前未完成真实 Windows GUI 验收。**

## 物理模型

内部全用米，界面显式转换 nm / μm / mm。法向入射、均匀无吸收薄膜、双光束叠加，两侧玻璃折射率假设为 1.52，薄膜 n ≤ 1.45，恰有一次 π 反射相变。

\[
t(r)=t_0+R-\sqrt{R^2-r^2}\simeq t_0+\frac{r^2}{2R},\quad
\delta=\frac{4\pi n t}{\lambda}+\pi,\quad
I_{\rm norm}=\frac{1-V\cos(4\pi nt/\lambda)}2.
\]

近轴暗环满足 `rₖ² = Rkλ/n − 2Rt₀`，仅存在非负半径的级次。标准接触空气膜还原为 `rₖ² = kλR`。拟合用 `Dₖ² = (4Rλ/n)k − 8Rt₀`，不把非零间隙强行设为零截距。

完整假设、颜色计算、误差和验证方法见 [物理模型](docs/physics.md)。操作步骤见 [实验指南](docs/guide.md)。

## 技术架构

```text
Vue 3 + TypeScript + Naive UI
  ├─ Canvas：异步解码原生计算的 PNG 并显示
  ├─ ECharts：强度、厚度和拟合
  └─ KaTeX：本地公式与字体
            ↕ pywebview JavaScript–Python Bridge（JSON / SI）
Python + NumPy + SciPy + C++17 / pybind11
  ├─ Python：薄膜几何、相位、CIE 色匹配
  ├─ C++：81 波段光谱积分、对称象限像素插值（释放 GIL）
  ├─ Pillow：无损 PNG 编码
  └─ 数值极小值、虚拟标尺、线性回归
```

桌面容器为 macOS 原生 WKWebView / Windows WebView2。生产入口加载 `frontend/dist`，静态资源由 pywebview 自带本地资源加载机制提供；没有独立 HTTP API 服务。数据和导出均留在本机。

## macOS 本地开发（Conda）

需要 Conda、Node.js 22+、npm 和 Xcode Command Line Tools（C++17 编译器，首次用 `xcode-select --install` 安装）。优先使用已有 Python 3.11 Conda 环境：

```bash
conda activate py311  # 换成自己的现有环境名
python -m pip install -r requirements.txt
python -m pip install -e .      # 编译 pybind11 扩展；改动 C++ 后重新执行
cd frontend
npm ci
npm run build
cd ..
python -m backend.main
```

若没有适合的环境：

```bash
conda env create -f environment.yml
conda activate newtonlab
```

热更新开发：在一个终端运行 `cd frontend && npm run dev`，另一个在仓库根目录运行 `python -m backend.main --dev`。前端单独在浏览器打开时会提示缺少 Python 桥接；完整物理功能须在桌面窗口中运行。

```bash
python -m pytest -q             # 物理、测量及桥接 JSON 契约测试
cd frontend
npm run typecheck
npm run build
cd ..
python -m scripts.desktop_smoke # macOS 实际 WKWebView 验收及截图
python -m scripts.benchmark_ui  # 真实点击到绘制延迟、主线程帧间隔
python -m scripts.benchmark_drag # 持续拖动刷新率与最终帧像素校验
```

桌面验收脚本加载生产构建并调用真实 Python 桥接；自动化导出时只替换系统保存对话框的路径选择。导出的 PNG、CSV、JSON 和验收 JSON 在被 Git 忽略的 `artifacts/` 中。

## CI、Windows 构建与发布

- `.github/workflows/ci.yml`：main push / PR 时编译 C++ 扩展，运行 Python / 原生数值一致性测试、TypeScript 类型检查与前端构建。
- `.github/workflows/build.yml`：手动触发或 `v*` 标签触发，Windows Server 2022 x64、Python 3.11、Node.js 22；测试后由 PyInstaller 单文件打包。
- `NewtonLab.spec` 显式包含本地前端资源、pywebview 资源与原生 `_native.pyd`，NumPy / SciPy / Pillow / WebView2 依赖由标准 hooks 收集。
- `v*` 标签构建通过后创建 GitHub Release，上传 EXE、SHA256、MIT 协议及运行说明。只有 Release job 获得 `contents: write`。

Windows 本地构建：需要 Visual Studio 2022 Build Tools 的 C++ 工作负载与 Windows SDK。安装依赖后执行 `python -m pip install -e .`，构建前端，再在仓库根目录运行 `python -m PyInstaller --clean --noconfirm NewtonLab.spec`，输出 `dist/NewtonLab.exe`。终端用户运行 EXE 不需要编译器。

## 验收与已知限制

详见 [初版物理验收记录](docs/acceptance.md) 与 [v0.1.1 性能重构实测](docs/performance.md)。macOS 同机实测单色切换从 1396 ms 降至 37 ms，白光调参从 1470 ms 降至 40 ms；连续拖动约 55 次画面更新每秒，松开 36–40 ms 后最终像素与参数一致。这些数据不是 Windows 性能承诺。

- 物理模型忽略多次反射、玻璃色散、吸收、衍射、有限光源角度和像差；可见度独立指定，并非完整 Fresnel 光学系统。
- 白光用等能光源 E 与近似色匹配，未模拟显示器校准；有限 5 nm 光谱采样在很大光程差下可能产生残余色纹。白光预设的小视场更适合演示。
- 1024 px 视场在极端参数下可能欠采样外圈细条纹；数值剖面与极小值检测使用更密网格。有限像素读数本身是虚拟测量误差的一部分。
- 球面模型支持仿真与读数；线性反演仅对近轴单色光启用。白光表格仅列出参考波长的解析半径，不代表白光存在统一环级次。
- 虚拟标尺是以圆心对称的双端读数，鼠标点击吸附到最近数值暗环；不是任意两点自由拖动的显微镜。噪声为单端独立高斯读数误差，拟合采用普通最小二乘；标准误差不含系统误差。
- 尚未实测 Windows GUI、WebView2 缺失机器、中文 Windows 用户路径及系统保存对话框交互；构建成功不等于这些环境已通过验收。

## 项目范围与许可

面向 5 人小组，项目周期 2026-11-30 至 2026-12-14。v0.1.0 为小组讨论和课堂验收前的可修改原型。后续可考虑手动双游标、测量不确定度传播与多组对照，但仍围绕牛顿环单实验。

[MIT](LICENSE)。第三方组件遵循各自开源许可。
