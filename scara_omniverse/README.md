# Omniverse 版：SCARA 两层八盒装箱

已在云电脑重新运行。**NVIDIA ovphysx 在 CPU 上重新计算碰撞与重力，Omniverse Kit 打开了完整 USD 工位和 41 秒动作。** 本份工程没有读取 Gazebo 的蛋盒轨迹，原 Gazebo 仿真也没有改动。

## 打开哪个文件

- `outputs/packaging_replay.usda`：用于看完整动作。和 `outputs/workcell.usdc` 保持同一文件夹，用 USD Composer / Isaac Sim 的 USD 打开功能载入，时间轴 0–41 秒，选择 `/World/Cameras/main` 或 `/World/Cameras/top`。本机已用无窗口 Kit 加载并验证设备、相机和起止位姿；未在 GPU 界面实测。回放层关闭蛋盒刚体，避免二次物理覆盖原仿真记录。
- `outputs/workcell.usdc`：静态工位与物理设置，原端尺寸、5 个机械臂/夹爪网格、8 个动态蛋盒、桌台、滚筒、箱底和四壁。单位米，Z 向上。两个相机保留原位姿和视场角。
- `./run.sh cpu`：重新算完整八盒，输出新的 CSV、触点和回放层。加 `--regenerate` 可从原 SDF 和网格重新生成 USD 静态工位。
- `./run.sh kit`：在真实 NVIDIA Kit 中打开和验收回放层，成功时出现 `KIT_SCARA_STAGE_PASS`。
- 如未安装依赖，先用 Python 3.12 和 uv 运行 `./setup_runtime.sh cpu` 或 `./setup_runtime.sh kit`。Kit 首次启动需人工确认 NVIDIA 条款；如无本地缓存，Kit 会从官方注册表获取 `omni.usd` 与依赖。没有附带 NVIDIA 程序或私有运行缓存。
- 可选：使用 CPU 环境运行 `export_preview.py`，再运行 `blender -b -P render_preview.py -- outputs/software_frames` 以及 `python3 compose_video.py`（Pillow、FFmpeg、Noto Sans CJK）。视频是 USD 仿真结果的软件预览，不是 RTX 或 Gazebo 画面。

## 做了什么、没有做什么

- 保留原 Epson T6‑602S 的网格与关节几何、Robotiq 2F‑140 外壳和定制薄指。把原来预设轨迹和解析逆运动学移植到 Python。用原 Gazebo 留存的 2,049 条机械臂数据检查关节和末端坐标换算；没有读取 Gazebo 的蛋盒轨迹做新物理。
- 搬运仍是理想化：在位置与夹爪开度校验通过后，暂停蛋盒物理并按手爪运动让其随动；松爪时恢复该盒刚体与重力，之后不再写它的姿态。不是闭环控制器、摩擦夹取试验或真实夹持力验证。机械臂和指尖无接触碰撞模型，不能用它验收真机退爪或臂部碰撞安全。
- 真实 PhysX CPU 步进 200 Hz、8,200 步，8 次有效夹取和松爪，8/8 落稳。测到 1–4 号各与箱底接触、5–8 号各与对应的 1–4 号盒接触。最终上下层盒心 Z 大约 0.865 / 0.939 m；相差 74 mm。该模型不代表真实工厂的尺寸、精度或接触力。误差数值只与预设的几何箱位比较。
- `outputs/events.csv` 是每盒的夹取判定和释放事件；`outputs/contacts.csv` 是支持对的首次实际接触；`outputs/carton_poses.csv` 是 50 Hz 读回位姿（16,408 行）；`outputs/validation.json` 保存验收值。版本：Kit 110.4.2.399290、omni.usd 1.20.1、ovphysx 0.8.1.45833638316。
- 视频为了看清下层，只在显示中剖开前壁；USD 和碰撞场景保留前壁。未运行 Isaac Sim、RTX 渲染、ROS2 bridge 或实时 WebRTC。

原始模型版本、出处、尺寸假设及资产许可证保存在 `incoming/scara_egg_pack/`。先前使用 AnySearch 找到的部件未换成新模型。
