## NewtonLab v0.1.0 — 可运行教学原型

牛顿环干涉现象的交互式数值仿真与虚拟测量。

- 单色 / 白光干涉，球面 / 近轴模型，折射率与中心间隙联动。
- 二维数值干涉图、装置光路示意、强度与厚度曲线。
- 数值暗环定位、虚拟标尺及读数噪声、D²–k 拟合反演 R / λ。
- 六项理论验证，PNG / CSV / JSON 导出，中文深浅主题。
- macOS 原生 WKWebView 实际运行；物理与接口测试通过。

### 下载

Windows 10 / 11 x64：下载 `NewtonLab.exe`，无需 Python 或 Node.js。需要 Microsoft Edge WebView2 Evergreen Runtime（安装说明见 `Windows-Readme.md`）。附 `SHA256SUMS.txt` 及 MIT 许可。

### 验收边界

Windows EXE 已由 GitHub Actions Windows x64 runner 打包，**尚未完成真实 Windows GUI 交互验收**。构建通过不代表 WebView2 缺失机器、中文用户路径、系统对话框及启动退出行为已验证。软件未代码签名。

白光采用等能光谱与近似 CIE 色匹配；球面模型不提供近轴线性反演。模拟标尺有有限像素误差；外圈极细条纹可能欠采样。完整假设与限制见仓库文档。
