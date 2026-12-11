#include <array>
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
constexpr double startZ=.942, beltZ=.904, floorZ=.696, dropZ=.746, highZ=1.124, pickX=-.137;
constexpr double cycle=3.45, intro=1.12, total=16.55;
constexpr std::array<double,4> slot{{.117,.231,.345,.459}};
constexpr std::array<double,4> start{{-.229,-.394,-.559,-.724}};
static double step(double s){s=std::clamp(s,0.,1.);return s*s*(3-2*s);}
static double interp(double a,double b,double f){return a+(b-a)*step(f);}
static std::pair<double,double> target(int i,double t) {
 if(t<0) return {start[i],startZ};
 if(t<.64) return {interp(start[i],pickX,t/.64),startZ};
 if(t<1.28) return {pickX,interp(startZ,highZ,(t-.64)/.64)};
 if(t<2.14) return {interp(pickX,slot[i],(t-1.28)/.86),highZ};
 if(t<3.) return {slot[i],interp(highZ,dropZ,(t-2.14)/.86)};
 return {slot[i],dropZ};
}
struct Pack : public System, public ISystemPreUpdate, public ISystemPostUpdate {
 Pack(const fs::path &dir,std::shared_ptr<rclcpp::Node> n)
  : pub(n->create_publisher<PoseOut>("/egg_pack/carton_pose",10)), trace(dir/"gazebo_pose.csv") {
   trace << std::setprecision(9) << "sim_s,carton,x_m,y_m,z_m,roll_rad,pitch_rad,yaw_rad,guided\n";}
 std::array<Entity,4> e{{kNullEntity,kNullEntity,kNullEntity,kNullEntity}};
 std::array<Entity,4> links{{kNullEntity,kNullEntity,kNullEntity,kNullEntity}};
 rclcpp::Publisher<PoseOut>::SharedPtr pub;
 std::ofstream trace;
 std::atomic<double> elapsed{0};
 void PreUpdate(const UpdateInfo &info, EntityComponentManager &ecm) override {
  if(info.paused)return;
  const double t=std::chrono::duration<double>(info.simTime).count();
  for(int i=0;i<4;++i){
   if(e[i]==kNullEntity){
    e[i]=ecm.EntityByComponents(components::Model(),components::Name("carton_"+std::to_string(i+1)));
    if(e[i]==kNullEntity)continue;
    links[i]=Model(e[i]).CanonicalLink(ecm);
   }
   const double tx=t-intro-i*cycle;
   if(tx>=3.0)continue;  // No more pose/velocity commands after release. Gravity and contact take over.
   const auto [x,z]=target(i,tx);
   Model(e[i]).SetWorldPoseCmd(ecm,math::Pose3d(x,0,z,0,0,0));
   if(links[i]!=kNullEntity) {
    Link l(links[i]);l.SetLinearVelocity(ecm, math::Vector3d::Zero);l.SetAngularVelocity(ecm,math::Vector3d::Zero);
   }
  }
 }
 void PostUpdate(const UpdateInfo &info,const EntityComponentManager &ecm) override {
  if(info.paused)return;
  auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(info.simTime).count();
  const double t=ns*1e-9;
  elapsed.store(t);
  if((info.iterations%2)!=0)return;
  PoseOut arr; arr.header.frame_id="world";
  arr.header.stamp.sec=ns/1000000000LL;arr.header.stamp.nanosec=ns%1000000000LL;
  for(int i=0;i<4;++i){
   if(e[i]==kNullEntity) return;
   auto p=worldPose(e[i],ecm); auto q=p.Rot();
   trace<<t<<","<<i+1<<","<<p.Pos().X()<<","<<p.Pos().Y()<<","<<p.Pos().Z()<<","<<q.Roll()
       <<","<<q.Pitch()<<","<<q.Yaw()<<","<<(t-intro-i*cycle<3.0?1:0)<<"\n";
   geometry_msgs::msg::Pose pose;
   pose.position.x=p.Pos().X();pose.position.y=p.Pos().Y();pose.position.z=p.Pos().Z();
   pose.orientation.x=q.X();pose.orientation.y=q.Y();pose.orientation.z=q.Z();pose.orientation.w=q.W();
   arr.poses.push_back(pose);
  }
  pub->publish(arr);
 }
};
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
 auto imgCheck=n->create_subscription<sensor_msgs::msg::Image>("/egg_pack/main/image_raw",rclcpp::SensorDataQoS(),[&](const sensor_msgs::msg::Image &m){if(m.width==960&&!m.data.empty())++rosImages;});
 auto poseCheck=n->create_subscription<PoseOut>("/egg_pack/carton_pose",10,[&](const PoseOut &m){if(m.poses.size()==4)++rosPoses;});
 std::function<void(const msgs::Clock&)> cc=[&](const msgs::Clock& m){rosgraph_msgs::msg::Clock r;ros_gz_bridge::convert_gz_to_ros(m,r);clock->publish(r);};
 std::function<void(const msgs::Image&)> ca=[&](const msgs::Image& m){a.image(m);};
 std::function<void(const msgs::Image&)> cb=[&](const msgs::Image& m){b.image(m);};
 if(!gz.Subscribe("/world/egg_pack_humble/clock",cc)||
    !gz.Subscribe("/egg_pack/main",ca)||!gz.Subscribe("/egg_pack/top",cb)) return 3;
 ServerConfig config;
 config.SetSdfFile(argv[1]);config.SetHeadlessRendering(true);
 Server server(config);
 const auto add=server.AddSystem(p);
 if(!add.value_or(false)){std::cerr<<"could not add Pack system\n";return 4;}
 rclcpp::executors::SingleThreadedExecutor ex;ex.add_node(n);
 std::thread ros([&ex]{ex.spin();});
 bool ok=server.Run(true,static_cast<uint64_t>(total*200),false);
 std::this_thread::sleep_for(std::chrono::milliseconds(400));
 ex.cancel();ros.join();
 std::ofstream f(dest/"run_summary.txt");
 f << "ROS_DISTRO="<<(std::getenv("ROS_DISTRO")?std::getenv("ROS_DISTRO"):"")<<"\n"
   <<"Gazebo sim seconds="<<p->elapsed<<"\nmain frames="<<a.count<<"\n"
   <<"top frames="<<b.count<<"\nROS2 clock callbacks="<<rosClocks<<"\nROS2 image callbacks="<<rosImages
   <<"\nROS2 pose callbacks="<<rosPoses<<"\n";
 f.close();
 rclcpp::shutdown();
 return ok&&a.count>=100&&b.count>=100&&p->elapsed>=16&&rosPoses>100&&rosClocks>100&&rosImages>50?0:5;
}
