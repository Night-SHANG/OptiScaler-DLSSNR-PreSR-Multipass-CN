# OptiScaler DLSSNR Pre-SR Multipass CN

社区简体中文派生仓库。构建时从 `wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass` 拉取源码，不长期复制整个上游。

- 上游：`https://github.com/wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass`
- 跟踪分支：`main`
- 中文框架复用自 `Night-SHANG/OptiScaler-CN`
- 未翻译 UI 自动回退英文
- 同时保存当前开发分支与最新稳定 Release 的 UI 清单
- 自动同步任务使用默认分支上的脚本；独立维护分支与草稿 PR 不会改写默认分支

> 本仓库不是 wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass 官方项目。

## v0.10.3.3 安装与升级

- 一般选标准包。只有需要 RTX 40 MFG 可选功能时，才选文件名带 `-rtx40-mfg` 的包。两者二选一。
- 首次安装或从旧版升级，请按[对应版本的上游说明](https://github.com/wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass/blob/v0.10.3.3/INSTALL-DLSSNR.md)操作。升级前先备份设置，替换游戏实际加载的代理 DLL，同时更新整个 `OptiScaler/nvfp4` 目录。不要只替换 DLL 或混用旧的模型。
- 完整发布包自带对应版本的模型；PR 构建的 `-overlay.zip` 仅供核验，不是独立安装包。NVIDIA 的 `nvngx_dlssnr.dll` 不由本仓库分发。
- `OptiScalerCN.ini` 默认 `Language=zh-CN`，改为 `en-US` 即可恢复英文。需要指定字体时设置 `FontPath`，留空会尝试菜单字体与常见 Windows 中文字体。

## 本地化

核心翻译文件：`Localization/zh-CN.json`。普通 OptiScaler UI 优先复用已有翻译，Fork 新增的 DLSSNR UI 由扫描器单独发现。

## 自动维护

`Upstream Sync` 每天检查一次，也支持手动运行。发生源码注入锚点变化、扫描结构错误或编译失败时停止发布，不覆盖稳定版本。
