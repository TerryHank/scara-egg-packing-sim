#include <algorithm>
#include <array>
#include <sensor_msgs/msg/joint_state.hpp>
#include <ignition/gazebo/Joint.hh>
#include <ignition/gazebo/components/DetachableJoint.hh>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iomanip>
#include <iostream>
#include <memory>
#include <sstream>
#include <string>
#include <thread>
#include <rclcpp/rclcpp.hpp>
#include <geometry_msgs/msg/pose_array.hpp>
#include <rosgraph_msgs/msg/clock.hpp>
#include <sensor_msgs/msg/image.hpp>
#include <ros_gz_bridge/convert/rosgraph_msgs.hpp>
#include <ros_gz_bridge/convert/sensor_msgs.hpp>
#include <ignition/gazebo/Server.hh>
#include <ignition/gazebo/ServerConfig.hh>
#include <ignition/gazebo/System.hh>
#include <ignition/gazebo/Model.hh>
#include <ignition/gazebo/Link.hh>
#include <ignition/gazebo/Util.hh>
#include <ignition/gazebo/components/Model.hh>
#include <ignition/gazebo/components/Name.hh>
#include <ignition/gazebo/components/World.hh>
#include <ignition/transport/Node.hh>
#include <ignition/msgs.hh>
using namespace ignition;
using namespace ignition::gazebo;
namespace fs=std::filesystem;
using PoseOut = geometry_msgs::msg::PoseArray;
#include "motion.inc"
struct Recorder {
 fs::path dest;
 std::ofstream list;
 std::atomic<int> count{0};
 rclcpp::Publisher<sensor_msgs::msg::Image>::SharedPtr pub;
 Recorder(const fs::path &p,const std::string &view,std::shared_ptr<rclcpp::Node> n)
  : dest(p/view),list(p/(view+"_stamps.csv")),pub(n->create_publisher<sensor_msgs::msg::Image>("/egg_pack/"+view+"/image_raw",rclcpp::SensorDataQoS())) {
  fs::create_directories(dest);list<<"frame,sim_s,w,h\n"<<std::fixed<<std::setprecision(9);
 }
 void image(const msgs::Image &g){
  sensor_msgs::msg::Image r;
  ros_gz_bridge::convert_gz_to_ros(g,r);
  pub->publish(r);
  if(r.encoding!="rgb8" || r.width*3!=r.step || r.data.size()!=size_t(r.width*r.height*3)) {
   std::cerr<<"Unsupported image data: "<<r.encoding<<"\n";return;
  }
  int i=count.load();
  std::ostringstream name; name<<std::setw(5)<<std::setfill('0')<<i<<".ppm";
  std::ofstream x(dest/name.str(),std::ios::binary);
  x<<"P6\n"<<r.width<<" "<<r.height<<"\n255\n";
  x.write(reinterpret_cast<const char*>(r.data.data()),r.data.size());x.close();
  if(!x){std::cerr<<"Error saving image file\n";return;}
  list<<i<<","<<(r.header.stamp.sec+r.header.stamp.nanosec*1e-9)<<","<<r.width<<","<<r.height<<"\n";
  ++count;
 }
};
int main(int argc,char **argv){
 if(argc!=3){std::cerr<<"usage: egg_pack world.sdf output_dir\n";return 2;}
 rclcpp::init(0,nullptr);
 rclcpp::NodeOptions options;options.use_intra_process_comms(true);
 auto n=std::make_shared<rclcpp::Node>("egg_pack_gazebo_fortress",options);
 ignition::transport::Node gz;
 const fs::path dest=argv[2];
 fs::create_directories(dest);
 auto p=std::make_shared<Pack>(dest,n);
 Recorder a(dest,"main",n),b(dest,"top",n);
 auto clock=n->create_publisher<rosgraph_msgs::msg::Clock>("/clock",10);
 std::atomic<int> rosClocks{0},rosImages{0},rosPoses{0};
 auto clockCheck=n->create_subscription<rosgraph_msgs::msg::Clock>("/clock",10,[&](const rosgraph_msgs::msg::Clock &m){if(m.clock.sec||m.clock.nanosec)++rosClocks;});
 auto imgCheck=n->create_subscription<sensor_msgs::msg::Image>("/egg_pack/main/image_raw",rclcpp::SensorDataQoS(),[&](const sensor_msgs::msg::Image &m){if(m.width==880&&!m.data.empty())++rosImages;});
 auto poseCheck=n->create_subscription<PoseOut>("/scara_pack/carton_pose",10,[&](const PoseOut &m){if(m.poses.size()==8)++rosPoses;});
 std::function<void(const msgs::Clock&)> cc=[&](const msgs::Clock& m){rosgraph_msgs::msg::Clock r;ros_gz_bridge::convert_gz_to_ros(m,r);clock->publish(r);};
 std::function<void(const msgs::Image&)> ca=[&](const msgs::Image& m){a.image(m);};
 std::function<void(const msgs::Image&)> cb=[&](const msgs::Image& m){b.image(m);};
 if(!gz.Subscribe("/world/scara_egg_pack/clock",cc)||
    !gz.Subscribe("/egg_pack/main",ca)||!gz.Subscribe("/egg_pack/top",cb)) return 3;
 ServerConfig config;
 config.SetSdfFile(argv[1]);config.SetHeadlessRendering(true);
 Server server(config);
 const auto add=server.AddSystem(p);
 if(!add.value_or(false)){std::cerr<<"could not add Pack system\n";return 4;}
 rclcpp::executors::SingleThreadedExecutor ex;ex.add_node(n);
 std::thread ros([&ex]{ex.spin();});
 double sec=std::getenv("SCARA_TEST_SEC")?std::atof(std::getenv("SCARA_TEST_SEC")):total;
 bool ok=server.Run(true,static_cast<uint64_t>(sec*200),false);
 std::this_thread::sleep_for(std::chrono::milliseconds(400));
 ex.cancel();ros.join();
 std::ofstream f(dest/"run_summary.txt");
 f << "ROS_DISTRO="<<(std::getenv("ROS_DISTRO")?std::getenv("ROS_DISTRO"):"")<<"\n"
   <<"Gazebo sim seconds="<<p->elapsed<<"\nmain frames="<<a.count<<"\n"
   <<"attach="<<p->al<<" release="<<p->de<<" rejected="<<p->failed<<"\n"<<"top frames="<<b.count<<"\nROS2 clock callbacks="<<rosClocks<<"\nROS2 image callbacks="<<rosImages
   <<"\nROS2 pose callbacks="<<rosPoses<<"\n";
 f.close();
 rclcpp::shutdown();
 return ok&&p->elapsed>=sec-.02&&a.count>=sec*8&&b.count>=sec*8&&rosPoses>=sec*20&&rosClocks>=sec*20&&rosImages>=sec*8&&p->failed==0&&(sec<total || (p->al==8&&p->de==8))?0:5;
}
