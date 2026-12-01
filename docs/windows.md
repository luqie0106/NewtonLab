# NewtonLab v0.1.1 · Windows x64

1. 支持目标：Windows 10 / 11 x64。
2. 必须有 Microsoft Edge WebView2 Evergreen Runtime。下载：https://developer.microsoft.com/microsoft-edge/webview2/
3. 双击 NewtonLab.exe；无需 Python 或 Node.js。单文件包启动时会在系统临时目录解压依赖和前端资源，首次启动稍慢。
4. 软件运行与计算不依赖外网。WebView2 安装可能需联网，或事先下载其离线安装程序。
5. 可用 PowerShell `Get-FileHash .\NewtonLab.exe -Algorithm SHA256` 对照 SHA256SUMS.txt。
6. 窗口最小尺寸 1050×740，课堂演示建议 1440×960 或更大；页面可以垂直滚动。
7. 本课程原型未代码签名；系统可能显示未知发布者。请核对仓库来源和校验值。
8. v0.1.1 已内置 C++ 光谱积分与图像插值扩展，终端用户无需安装编译器。源码开发者需先编译扩展，步骤见 README。

验收状态：Windows CI 在真实 Windows x64 runner 上完成 Python 测试、前端构建和 PyInstaller EXE 打包；**尚未进行真实 Windows 桌面 GUI 交互验收**。WebView2 缺失、中文用户名 / 路径、首次启动及关闭行为仍待 Windows 用户验证。不能将 CI 绿色状态等同于这些运行环境已通过验收。

程序不含账号、数据库、云服务或后台独立 API 服务。资料按用户选择保存到本地。MIT 许可见 LICENSE.txt。
