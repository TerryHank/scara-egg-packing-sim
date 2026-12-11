# SCARA 装鸡蛋：一层四盒，上下两层
已在云电脑以 ROS 2 Humble、Gazebo Fortress 6.18.0、ros_gz_bridge 0.244.27 实跑并采集双固定相机。

## 复跑
Ubuntu 22.04 / ROS 2 Humble，对应 Gazebo Fortress。装好 Humble 后：
```bash
sudo apt install ros-humble-ros-gz libignition-gazebo6-dev cmake build-essential python3-pil fonts-noto-cjk ffmpeg
bash run.sh
```
约需 850 MB 临时空间存放原生 RGB 帧。软件渲染实际耗时长于 41 秒仿真时间。程序重新生成带本机正确资产路径的 SDF，不依赖联网拉取模型。主相机与俯视相机是 Gazebo 原生 RGB，视频状态面板由同一次验收的夹持记录绘制。

## 模型和执行范围
- Epson T6-602S 三维网格和 Robotiq 2F-140 外壳网格来自原项目，关节转为 SDF。两根薄指为装箱新建，左右滑动开合。
- SCARA 的两个水平旋转关节、升降轴、腕转和夹爪滑轨在 Gazebo 中执行。使用解析运动学及理想位置控制，不是机械臂厂商的真机驱动。
- 检查末端与盒体实际位置、夹爪间距，夹紧后在 Gazebo 物理引擎创建可解除的固定约束。夹持中的蛋盒由该约束跟随，不直接下发蛋盒位姿。松爪解除约束，由重力、箱底和下层盒体碰撞完成落座。
- 供料位置由运动脚本控制；不做柔性抓取、夹持力、摩擦防滑、破损评估，也未验证真实机械臂安全或生产周期。
- ROS 2 发布：`/clock`、`/scara_pack/joint_states`、`/scara_pack/carton_pose`、`/egg_pack/main/image_raw` 和 `/egg_pack/top/image_raw`。默认 ROS Domain 73。

`SOURCES.md` 记录来源和资产用法；`evidence/` 留存实跑验收、物体轨迹、关节状态及相机时间戳。运行命令不执行真实机器人。
