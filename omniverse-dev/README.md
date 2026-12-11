# Omniverse 云电脑部署与验收

**已部署这台云电脑能运行的开发层，不是完整的 RTX 工作站。** 这里记录，OpenUSD、Kit SDK、扩展、场景 API、MaterialX、PhysX 和存储客户端的实测部分。没有改 Windows，也没有改现有 Humble/Gazebo 工程。

| 组件 | 版本 / 在云电脑上的验收 |
|---|---|
| NVIDIA Omniverse Kit SDK | 110.4.2.399290。无窗口启动，加载自定义 Python 扩展并实际调用其启动方法。|
| Kit 场景 API | `omni.usd` 1.20.1，打开有 18 个 Prim 的蛋盒小场景，写入属性，另存 USDA，重读验证。|
| 独立 OpenUSD / MaterialX | 26.11 / 1.39.6。创建并重开 USD、读取物理标签及绑定材质；MaterialX 独立 XML 文件读写并通过校验。不等于 RTX 材质渲染或 NVIDIA MDL SDK 验收。|
| NVIDIA ovstage / ovphysx | 0.4.0.1794520352 / 0.8.1.45833638316。用 ovstage 加载实际场景，PhysX 原生 CPU 模式按 120 Hz 跑 240 步；两个蛋盒落入敞口箱并上下叠放。|
| NVIDIA ovstorage | 0.3.0。通过本地后端写入和读回 USDA，逐字节一致。不是 Nucleus，也没有访问远程存储账户。|
| Kit App Template | 官方仓库已保存在云电脑，固定提交见证据。USD Composer 在这里是模板源码，未把源码下载当成 GUI 安装。|
| RTX Renderer / ovrtx / USD Composer GUI | 未部署运行，云电脑没有 RTX 设备。|
| Isaac Sim、传感器渲染、Replicator、Isaac Lab、WebRTC 画面 | 未部署运行；ovstream 0.5.7 的加载实测缺 `libcuda.so.1`，未开 WebRTC 服务。|
| Nucleus、Farm 和生产级 App Streaming | 未部署。本机没有所需运行环境。Nucleus 是单独部署的服务，官方安装路径使用 Docker Compose，并需要具备相应资格的 NGC 账号。|
| Newton、Cosmos、GR00T | 未部署。它们是单独的后端或模型栈；不是 Kit SDK 安装后自动具备的组件。|

## 验收样例

这是新的两蛋盒 **CPU 物理**小样，不是之前 SCARA 八盒动作的迁移。预期箱底上方的两层质心为 0.037 和 0.111 m，测得 0.036998 和 0.110984 m。该差值只用来确认盒子确实落稳并叠放，不是实物精度。完整曲线见 `demo/carton_height.csv`，场景是 `demo/carton_drop.usda`。

## 在云电脑复跑

云电脑项目名 `omniverse-dev`。云电脑保留依赖包、SHA-256 清单、Kit 官方扩展缓存及 NVIDIA 官方模板源码。两套隔离环境分别用于 Kit 和独立 OpenUSD/PhysX，避免两套 USD 库相互干扰。磁盘空间不足以同时放下展开的独立环境，运行时使用临时盘；重新开机后用相同命令从缓存恢复。

```bash
./setup.sh
./verify.sh cpu
./verify.sh kit
```

本目录不包含 NVIDIA 二进制和官方模板；提供验收、场景、锁文件与脚本。在 Linux x86_64 / Python 3.12 环境运行时，安装器会从 PyPI 获取固定版本并按哈希校验；Kit 扩展走 NVIDIA 官方扩展注册表。首次启动 Kit 需要读并确认 NVIDIA 软件许可。脚本不会自动替另一台设备接受许可。复跑只写项目的 demo 文件和隔离环境，不进入已有机器人工作区。

## 完整 GPU 版需要什么

现机：Debian 13、9.7 GiB 内存；检查时余约 1.4 GiB 磁盘，且未分配 NVIDIA GPU。官方 Isaac Sim 6.2 的 x86_64 最低规格表列 Ubuntu 22.04/24.04、32 GB 内存、50 GB SSD、RTX 4080 和 16 GB 显存；建议为完整 Kit + Isaac Sim + 资产缓存选 **Ubuntu 24.04、支持 RT Core 及 NVENC 的 RTX GPU（16 GB 显存起）、64 GB 内存、至少 250 GB 磁盘**。有浏览器预览需求时，还要实测客户端接入和编码。不能拿 A100 或 H100 当作 RTX 渲染替代。

有可用 GPU 云机后，部署顺序是：核验 NVIDIA 驱动和 Vulkan → 构建 USD Composer → 安装并跑 Isaac Sim 6.2 → 实测 RGB/深度、物理、Replicator 和浏览器串流 → 再按使用场景装 Isaac Lab、Nucleus 与 Farm。核心验收用官方 Compatibility Checker、一次 USD 场景打开、一次 3D 仿真和实时图像，不以安装包下载成功为准。

## 官方资料

- Kit Python SDK 与许可弹窗：https://docs.omniverse.nvidia.com/kit/docs/kit-manual/latest/guide/kit_python_package.html
- USD Composer 构建：https://docs.omniverse.nvidia.com/composer/latest/how-to-build.html
- Isaac Sim 6.2 硬件：https://docs.isaacsim.omniverse.nvidia.com/6.2.0/installation/requirements.html
- Kit 硬件：https://docs.omniverse.nvidia.com/composer/latest/common/technical-requirements.html
- ovphysx CPU 支持：https://github.com/NVIDIA-Omniverse/PhysX/blob/main/ovphysx/docs/ovphysx_overview.md
- ovstorage：https://github.com/NVIDIA-Omniverse/ovstorage
- Nucleus 独立部署：https://docs.omniverse.nvidia.com/nucleus/latest/enterprise/installation/install-ove-nucleus.html
