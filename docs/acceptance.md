# v0.1.0 验收记录

## 本地真实运行

- 环境：macOS 15.8.3 / Apple Silicon，用户已有 Conda `py311`，Python 3.11.15；NumPy 2.2.6、SciPy 1.15.3、pywebview 6.1。
- 生产构建使用 Vue 3、TypeScript、Vite、Naive UI、ECharts、KaTeX，本地资源与字体均已打包。
- `python -m scripts.desktop_smoke` 创建实际 macOS WKWebView 窗口，加载与生产入口相同的资源、API 与原生渲染器。
- 检查：真实数值图像、等比例坐标、589.3→532 nm 参数联动、白光切换、点击选环、手动记录、自动扫描、线性拟合、六项验证、主题切换、1050×740 缩放和无横向溢出。
- PNG 干涉图、PNG 拟合图、测量 CSV、拟合 JSON、完整实验 JSON 均实际生成，中文内容和 SI 单位一致。
- 截图在 `docs/screenshots/`，由 WKWebView 原生 snapshot API 截取，不含桌面个人信息。
- 窗口创建、桥接使用和程序正常退出已在 macOS 实测。导出自动化仅替换了系统保存对话框的目标路径选择，未自动化原生对话框的点击流程。

## 物理与工程测试

`python -m pytest -q`：**25 passed**。包括标准暗环、球面与近轴厚度、光程差、半波损失、非零间隙、折射率、白光基本积分、数值极小值、虚拟测量、带截距拟合、随机误差、JSON 契约、参数边界和过期读数拒绝。

`npm run typecheck` / `npm run build`：通过。无外部 CDN 资源。

| 验证 | 结果 |
|---|---|
| 589.3→700 nm，同级暗环外扩 | PASS，前 8 级 |
| R=1→1.5 m，同级暗环外扩 | PASS，前 8 级 |
| 等强接触中心为暗斑 | I(0)=0 |
| 数值 rₖ² 对 kλR | 最大相对偏差 1.36×10⁻⁸ |
| 数值半径的 √λ / √R 比例 | 最大绝对偏差 4.71×10⁻⁹ |
| t₀=λ/4 | 中心 0→1，首环 0.7677→0.5428 mm |

默认条件、1024 px 标尺、单端附加噪声 σ=0，从 15 个数值暗环读数得到：

- R 反演：**0.9990464511 m**（参考 1 m）。
- 带符号相对误差：**−0.0953549%**。
- R²：**0.9999913694**。
- R 标准误差：**0.0008140216 m**。
- D² 残差 RMSE：**0.0298908 mm²**。

非零误差来自真实标尺量化，未把解析值伪装为无误差测量。R² 接近 1 不等于没有系统误差。

## 自动化构建与发布

首轮发布门槛已经完成：

- [CI #46567090243](https://github.com/luqie0106/NewtonLab/actions/runs/46567090243)：通过，Python 25 项测试、TypeScript 检查、前端生产构建，耗时 50 秒。
- [Windows x64 构建 #46567085998](https://github.com/luqie0106/NewtonLab/actions/runs/46567085998)：通过，Windows Server 2022 runner 完成依赖安装、前端构建、Python 测试、PyInstaller 单文件打包与 Artifacts 上传，耗时 2 分 22 秒。
- 正式发行从 v0.1.0 标签提交重新构建，EXE、SHA256、MIT 许可与 Windows 运行说明在 [Release](https://github.com/luqie0106/NewtonLab/releases/tag/v0.1.0) 中查看；构建记录见 [Actions](https://github.com/luqie0106/NewtonLab/actions/workflows/build.yml)。

## 尚未验证

- 真实 Windows 10 / 11 GUI 交互；Windows 构建成功不能替代此项。
- 缺少 WebView2 的机器、中文 Windows 用户目录与临时路径、Windows 保存对话框、实际启动和关闭。
- macOS PyInstaller 发行包与代码签名；本次 macOS 验收为 Conda 启动原生桌面窗口。
- 所有显示器的光谱色彩准确性；当前为教学显示近似。
