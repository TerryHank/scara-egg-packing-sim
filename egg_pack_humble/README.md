# 整盒鸡蛋装箱：ROS 2 Humble + Gazebo Fortress

参照 [原始视频](https://gitee.com/TerryHank/wechat-video/blob/master/original.mp4)（仓库提交 `07d4a0d66c1861025525d1374aa5707117c38716`）。约 00:07、00:14、00:21 可见左侧皮带与滚筒台、右侧低台和敞口外箱，整盒蛋被搬入并排成一排。这里只复现一个工位、单层四盒，不复刻人员、背景、包装印刷与完整产线。箱子和整盒蛋均由长方体构成。仿真中固定斜视与俯视各一台；前壁保留碰撞体，渲染略透明。

尺寸为示意：敞口箱约 49.0 × 32.6 × 19.6 cm，蛋盒约 10.4 × 25.4 × 7.4 cm。滚筒由简单圆柱显示，来料与抬升搬运使用确定性位姿轨迹；松手后不再写入物体位姿，由 Gazebo 的重力和刚体碰撞完成最后一段落座。不包含机械臂、夹爪、软体包装和破损仿真。

## 运行

本次验收环境：Ubuntu 22.04 用户空间，ROS 2 Humble，Gazebo Fortress 6.18.0，ros_gz_bridge 0.244.27，CPU 软件渲染。另一个有 Humble / Fortress 的 Ubuntu 22.04 环境可从以下入口复跑，无需原始视频、网络模型或 GPU：

```bash
sudo apt install ros-humble-ros-gz libignition-gazebo6-dev build-essential cmake python3-pil fonts-noto-cjk ffmpeg
bash run.sh
```

默认记录目录约需 450 MB 暂存相机帧；程序在约 16.5 秒仿真时间后自动退出，软件渲染的实际等待时间会更长。运行中可另开终端查看 ROS：

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=72
ros2 topic echo /clock --once
ros2 topic echo /egg_pack/carton_pose --once
ros2 topic list
```

- `egg_pack.sdf`：含物理碰撞体、场景、光照与两台原生 Gazebo RGB 相机。
- `main.cpp`：Gazebo 搬运系统，记录相机与位姿；使用原版 ros_gz_bridge 转换 Gazebo 时钟和画面为 Humble 消息。
- `make_world.py`：重建场景文件。调尺寸时应同时检查程序中轨迹与验收阈值。
- `verify.py` / `compose.py`：验收落稳和同步相机帧，使用实录 Gazebo 图像合成视频。
- `evidence/`：此次云电脑运行记录，不是现场尺寸或机器人性能测试。
