# 来源、版本和实际使用范围

先运行 AnySearch `get_sub_domains --domain code`，再混合搜索 SCARA 模型和 Robotiq 2F-140 模型。下列是用原仓库文件核对、真正接入仿真的模型部件。搜索网页不是仿真资产。

1. **Epson T6-602S**：使用 Cyberbotics [Webots ScaraT6 模型](https://github.com/cyberbotics/webots/tree/4156aef5df39496a003018e99afbaeae92f0692f/projects/robots/epson/scara_t6/protos)，固定提交 `4156aef5df39496a003018e99afbaeae92f0692f`。保留底座、两段臂和升降轴的原 OBJ。按 PROTO 转换关节轴和参考位姿为 Gazebo SDF，不复制原控制器。Apache 2.0 原文随资产交付。品牌名称用于描述来源。
2. **Robotiq 2F-140**：使用 ROS-Industrial [2F-140 可视化模型](https://github.com/ros-industrial-attic/robotiq/tree/45196f6558fe8ba9d89bc8a105396c68c3e7e892/robotiq_2f_140_gripper_visualization)，固定提交 `45196f6558fe8ba9d89bc8a105396c68c3e7e892`。接入的是基座外壳 STL（collision 网格用作外观）；夹指重新建模为两根可开合窄指，**不是原厂四连杆**。参考 [Robotiq 官方适应式夹爪](https://robotiq.com/products/adaptive-grippers)。
3. **装箱工位**：延续 [用户原片](https://gitee.com/TerryHank/wechat-video/blob/master/original.mp4) 里左侧供料、右侧敞口箱的布局。按本次要求改成同一箱内上下两层，每层四个长方体。蛋盒和工位尺寸为示意。为了适配 SCARA 的升降行程，箱台相较上一版上调，但箱底仍低于滚筒面。

资产归属及许可见 `assets/`。其中 `research/` 里的原始源码文件只用于参考，运行不加载它们。
