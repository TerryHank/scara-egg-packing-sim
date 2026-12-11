# SCARA 鸡蛋装箱仿真

复现一个装箱工位：蛋盒从左侧进入滚筒，SCARA 用两指夹爪逐盒取放，按每层 4 盒、上下 2 层，将 8 盒装入右侧敞口纸箱。所有动作都在仿真内运行，不控制实际机械臂。

| 项目 | 内容 / 已验证结果 |
|---|---|
| [Gazebo 几何版](egg_pack_humble/) | ROS 2 Humble + Gazebo Fortress。4 盒落座，无机械臂。 |
| [Gazebo SCARA 版](scara_egg_pack/) | Epson T6-602S 网格、Robotiq 2F-140 外壳与定制薄指。8 盒装箱，可释放固定约束用于夹取，松爪后交给 Gazebo。 |
| [Omniverse 运行环境小样](omniverse-dev/) | 分离 Kit 和独立 OpenUSD/PhysX 环境。以两盒叠放验收 CPU 碰撞，另测 Kit 场景打开和读写。 |
| [Omniverse SCARA 版](scara_omniverse/) | PhysX CPU 重新计算 8 盒释放后的碰撞，不用 Gazebo 的蛋盒位姿。Kit 无窗口加载验证。 |

## 从这里开始

- **看场景**：打开 [Omniverse USD 动作层](scara_omniverse/outputs/packaging_replay.usda)，它引用同目录的 `workcell.usdc`。时间轴 41 秒，两个相机固定。也可直接查看[装箱与接触验收](scara_omniverse/outputs/validation.json)。
- **Gazebo 复跑**：在 Ubuntu 22.04 配置 ROS 2 Humble / Gazebo Fortress，进入相应目录，按各自 README 安装依赖并运行 `bash run.sh`。
- **Omniverse 复跑**：Linux x86_64 / Python 3.12 和 uv，在 `scara_omniverse/` 运行 `./setup_runtime.sh cpu`、`./run.sh cpu`；需要用 Kit 验证时再运行 `./setup_runtime.sh kit`、`./run.sh kit`。

Omniverse 的 PhysX 仿真使用 200 Hz，测到 4 个箱底支撑和 4 个上下盒支撑。夹取与搬运采用理想化运动学，无真实夹持力、机械臂碰撞安全或生产节拍验证。未部署 RTX 或 Isaac Sim 桌面界面。源录像、账号信息、厂商运行时与缓存不随仓库分发。

第三方网格与原始代码的来源、版本与许可见对应目录的 `SOURCES.md`、`assets/` 与原文件头。仓库公开可见不改变第三方资产的原许可，也不代表为其余代码另行授予许可。
