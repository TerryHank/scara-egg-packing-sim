constexpr double high=1.058,fedZ=.942,toolOffset=.143,zRest=1.209,pick=-.140;
constexpr double per=4.76,startTime=1.10,total=41.0;
constexpr std::array<double,4> slots{{.098,.230,.362,.494}};
static double smooth(double s){s=std::clamp(s,0.,1.);return s*s*(3-2*s);}
static double blend(double a,double b,double s){return a+(b-a)*smooth(s);}
struct Cmd{double x,z,gap;};
static Cmd desired(int i,double u){
 const double x=slots[i%4],z=.870+(i/4)*.074;
 if(u<.70)return {pick,high,.135};
 if(u<1.10)return {pick,blend(high,fedZ,(u-.70)/.40),.135};
 if(u<1.51)return {pick,fedZ,blend(.135,.1046,(u-1.10)/.36)};
 if(u<1.58)return {pick,fedZ,.1046};
 if(u<2.06)return {pick,blend(fedZ,high,(u-1.58)/.48),.1046};
 if(u<2.83)return {blend(pick,x,(u-2.06)/.77),high,.1046};
 if(u<3.39)return {x,blend(high,z,(u-2.83)/.56),.1046};
 if(u<3.67)return {x,z,blend(.1046,.120,(u-3.39)/.22)};
 if(u<4.10)return {x,blend(z,high,(u-3.67)/.43),.120};
 return {blend(x,pick,(u-4.10)/.62),high,blend(.120,.135,(u-4.10)/.62)};
}
static std::array<double,6> ik(const Cmd &p){
 const double xx=.395, yy=p.x-.147;
 const double l1=std::hypot(.310,.005),l2=std::hypot(.2545,.005),a=std::atan2(.005,.310),b=std::atan2(-.005,.2545);
 const double w=(xx*xx+yy*yy-l1*l1-l2*l2)/(2*l1*l2);
 if(w<-1||w>1) throw std::runtime_error("SCARA target outside planar workspace");
 const double e=std::acos(w);
 const double q1=std::atan2(yy,xx)-std::atan2(l2*std::sin(e),l1+l2*std::cos(e))-a;
 const double q2=e+a-b;
 const double q3=p.z+toolOffset-zRest;
 const double q4=M_PI/2-q1-q2;
 const double jaw=(p.gap-.1046)/2;
 if(q3<-.2001||q3>.0001) throw std::runtime_error("SCARA target outside stroke");
 return {q1,q2,q3,q4,jaw,jaw};
}
struct Pack : public System,public ISystemPreUpdate,public ISystemPostUpdate {
 Pack(const fs::path &dest,std::shared_ptr<rclcpp::Node> n):
   pub(n->create_publisher<PoseOut>("/scara_pack/carton_pose",10)),
   jpub(n->create_publisher<sensor_msgs::msg::JointState>("/scara_pack/joint_states",10)),
   poses(dest/"carton_pose.csv"), tool(dest/"arm_actual.csv"), events(dest/"grasp_events.csv"){
   poses<<std::setprecision(9)<<"sim_s,carton,x_m,y_m,z_m,roll_rad,pitch_rad,yaw_rad\n";
   tool<<std::setprecision(10)<<"sim_s,q1_rad,q2_rad,q3_m,q4_rad,jaw_left_m,jaw_right_m,tcp_x_m,tcp_y_m,tcp_z_m,cmd_x_m,cmd_z_m,cmd_gap_m\n";
   events<<std::setprecision(9)<<"sim_s,carton,event,tcp_dx_m,tcp_dy_m,tcp_dz_m,inner_gap_m\n";
 }
 rclcpp::Publisher<PoseOut>::SharedPtr pub;
 rclcpp::Publisher<sensor_msgs::msg::JointState>::SharedPtr jpub;
 std::ofstream poses,tool,events;
 std::array<Entity,8> carton{},body{};
 std::array<Entity,6> joints{};
 std::array<std::string,6> names{{"j1","j2","j3","j4","jawL","jawR"}};
 Entity hand{kNullEntity},jawA{kNullEntity},jawB{kNullEntity},weld{kNullEntity};
 int holding=-1;
 std::array<bool,8> attempted{};
 std::atomic<double> elapsed{0};
 std::atomic<int> al{0},de{0},failed{0};
 Cmd cmd{pick,high,.135};
 bool setup=false;
 void PreUpdate(const UpdateInfo &info,EntityComponentManager &ecm) override {
   if(info.paused)return;
   if(!setup){
    const Entity m=ecm.EntityByComponents(components::Model(),components::Name("epson_t6_robotiq"));
    if(m==kNullEntity)return;
    Model sc(m);
    for(int i=0;i<6;++i){
     joints[i]=sc.JointByName(ecm,names[i]);if(joints[i]==kNullEntity)throw std::runtime_error("missing joint "+names[i]);
     Joint(joints[i]).EnablePositionCheck(ecm,true);
    }
    hand=sc.LinkByName(ecm,"gripper");jawA=sc.LinkByName(ecm,"jaw_a");jawB=sc.LinkByName(ecm,"jaw_b");
    for(int i=0;i<8;++i){
      carton[i]=ecm.EntityByComponents(components::Model(),components::Name("carton_"+std::to_string(i+1)));
      if(carton[i]==kNullEntity)throw std::runtime_error("missing carton");
      body[i]=Model(carton[i]).CanonicalLink(ecm);
    }
    setup=true;
   }
   const double t=std::chrono::duration<double>(info.simTime).count();
   const double dt=t-startTime;
   const int k=dt<0?-1:int(dt/per);
   const double u=k<0?0:dt-k*per;
   cmd=k>=0&&k<8?desired(k,u):Cmd{pick,high,.135};
   auto q=ik(cmd);
   for(int j=0;j<6;++j){Joint jj(joints[j]);jj.ResetPosition(ecm,{q[j]});jj.ResetVelocity(ecm,{0.0});}
   // Belt feed is a path controller; only untouched cartons are fed.
   // A picked carton is never assigned a pose again.
   const double feed=k<0?0:std::min(8.,k+smooth(u/.70));
   for(int i=0;i<8;++i){
    if(i<k||(i==k&&u>=1.51))continue;
    Model(carton[i]).SetWorldPoseCmd(ecm,math::Pose3d(pick-.143*(i+1-std::min(feed,i+1.)),0,fedZ,0,0,0));
    Link(body[i]).SetLinearVelocity(ecm,math::Vector3d::Zero);
    Link(body[i]).SetAngularVelocity(ecm,math::Vector3d::Zero);
   }
   if(k<0||k>=8)return;
   if(u>=1.51&&!attempted[k]){
    attempted[k]=true;
    auto tcp=worldPose(hand,ecm).Pos(); tcp.Z()-=toolOffset;
    const auto p=worldPose(body[k],ecm).Pos();
    const auto d=tcp-p;
    const auto aj=worldPose(jawA,ecm).Pos(),bj=worldPose(jawB,ecm).Pos();
    double gap=(aj-bj).Length();
    if(std::abs(d.X())<.006&&std::abs(d.Y())<.006&&std::abs(d.Z())<.007&&std::abs(gap-.1046)<.004&&weld==kNullEntity){
      weld=ecm.CreateEntity();ecm.CreateComponent(weld,components::DetachableJoint({hand,body[k],"fixed"}));
      holding=k; ++al;
      events<<t<<","<<k+1<<",attach,"<<d.X()<<","<<d.Y()<<","<<d.Z()<<","<<gap<<std::endl;
    }else{
      ++failed;
      events<<t<<","<<k+1<<",attach_rejected,"<<d.X()<<","<<d.Y()<<","<<d.Z()<<","<<gap<<std::endl;
    }
   }
   if(u>=3.53&&holding==k&&weld!=kNullEntity){
      ecm.RequestRemoveEntity(weld);weld=kNullEntity;holding=-1;++de;
      events<<t<<","<<k+1<<",release,0,0,0,"<<(worldPose(jawA,ecm).Pos()-worldPose(jawB,ecm).Pos()).Length()<<std::endl;
   }
 }
 void PostUpdate(const UpdateInfo& info,const EntityComponentManager &ecm) override {
   if(!setup||info.paused)return;
   auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(info.simTime).count();
   double t=ns*1e-9;
   elapsed.store(t);
   if(info.iterations%4)return;
   const builtin_interfaces::msg::Time stamp=rclcpp::Time(ns);
   PoseOut out; out.header.frame_id="world";out.header.stamp=stamp;
   for(int i=0;i<8;++i){
    const auto p=worldPose(body[i],ecm);const auto q=p.Rot();
    poses<<t<<","<<i+1<<","<<p.Pos().X()<<","<<p.Pos().Y()<<","<<p.Pos().Z()<<","<<q.Roll()<<","<<q.Pitch()<<","<<q.Yaw()<<"\n";
    geometry_msgs::msg::Pose m;m.position.x=p.Pos().X();m.position.y=p.Pos().Y();m.position.z=p.Pos().Z();
    m.orientation.x=q.X();m.orientation.y=q.Y();m.orientation.z=q.Z();m.orientation.w=q.W();out.poses.push_back(m);
   }
   pub->publish(out);
   sensor_msgs::msg::JointState js;js.header.stamp=stamp;js.name.assign(names.begin(),names.end());
   tool<<t;
   for(int i=0;i<6;++i){const auto q=Joint(joints[i]).Position(ecm);const double x=q&&q->size()?q->front():0;js.position.push_back(x);tool<<","<<x;}
   const auto tcp=worldPose(hand,ecm).Pos();
   tool<<","<<tcp.X()<<","<<tcp.Y()<<","<<tcp.Z()-toolOffset<<","<<cmd.x<<","<<cmd.z<<","<<cmd.gap<<"\n";
   jpub->publish(js);
 }
};
