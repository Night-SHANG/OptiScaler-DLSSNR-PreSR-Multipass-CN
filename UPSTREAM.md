# 上游与构建来源

本仓库维护中文资源和构建工具，不是上游官方版本，也不永久复制上游源码。

- 上游：[wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass](https://github.com/wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass)
- [正式版 v0.10.3.3](https://github.com/wilsjo2/OptiScaler-DLSSNR-PreSR-Multipass/releases/tag/v0.10.3.3)：`aec18be1302b45eff6f9de33b04af5935b50c2f8`。维护分支默认按此提交构建。
- 上游开发分支 `main` 另行扫描：`a8a7a950c9fc1fe553a28bc607149a1178fe1a95`。本仓库将该资源通道称为 `master`，它不等同于正式版。
- 中文资源：`Localization/zh-CN.json`、`Localization/status.zh-CN.json`。扫描覆盖率针对识别出的 UI 条目，不是游戏内逐屏测试。原始配置值、预设键名、日志、程序标识与第三方产品名保留英文。

## 复现

1. 按照现有 Build 工作流运行 `tools/prepare_tree.py`，按目标提交扫描、严格校验并注入中文资源。检查两条资源通道时执行 `python tools/check_localization.py --channel all --strict` 和 `python -m unittest discover -s tests`。
2. 使用 Visual Studio/MSBuild 构建 x64 Release，禁用 PostBuildEvent。此正式版两个变体均传 `/p:OptiScalerNrPackageTag=v0.10.3.3`（Actions 由 prepare_tree 设置同名环境变量）；第二次另传 `/p:OptiScalerRtx40Mfg=true`，输出至 `x64/Release-RTX40-MFG`。
3. `tools/package.ps1` 按上游打包参数选择流程。此版本由 `tools/package_nr.py` 核对编译结果的版本、中文及 RTX 40 标记。PR 只生成两个轻量覆盖包与 `build-metadata.json`。旧版本保留原打包入口。
4. 要由已验证的覆盖包生成完整发布包，执行 `python tools/package_nr.py assemble --source dist --out full`。可用 `--assets` 指向已下载的同版原始 ZIP 目录。没有指定时仅从固定上游 Release 取得标准版和 RTX 40 MFG 版，不使用浮动 latest。
5. 两个上游 ZIP 分别校验大小、SHA-256 和模型文件清单，除替换 `OptiScaler.dll`、添加中文设置与说明、重新生成 `SHA256SUMS.txt` 外保留原有载荷。校验失败即停止，不发布空模型包或错配的 DLL。新版标签和哈希必须单独核对，不会套用旧版模型。

`nvngx_dlssnr.dll` 不作为本仓库发布载荷。以前的中文版和预发布不会被替换。
