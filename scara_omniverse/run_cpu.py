"""Re-simulate 8 releases using NVIDIA ovphysx. Never reuses Gazebo carton poses."""
import argparse,csv,json,os,sys,time
from pathlib import Path
import numpy as np
os.environ.setdefault("WARP_CACHE_PATH",os.path.join(os.environ.get("TMPDIR","/tmp"),"omniverse-dev-"+str(os.getuid()),"warp-cache"))
from pxr import Gf,Sdf,Usd,UsdGeom,UsdPhysics
import ovstage,ovphysx
from ovphysx import PhysX,newton_schema_root
from ovphysx.population import physics_population_descs
from ovphysx.samples.python_samples.schema_support import physx_schema_paths
from ovphysx.types import SimObjectType as T
from make_scene import ROOT,OUT,gfmat
from motion import *

HZ=200
DT=1/HZ
TC_HZ=50
FLOOR_PATH='/World/Workcell/case_4_by_2/floor'
NAMES=[f'/World/Cartons/carton_{i+1}' for i in range(8)]

class Engine:
    def __init__(self):
        PhysX.set_cpu_mode(True)
        self.stage=ovstage.Stage('SCARA original eight-layer workcell')
        pop=ovstage.population
        pop.register_usd_schemas([*[str(p) for p in physx_schema_paths()],str(newton_schema_root())])
        pop.open_usd_with_desc(self.stage,str(OUT/'workcell.usdc'),ordinal=1,time=pop.DEFAULT_TIME,descs=physics_population_descs())
        self.stage.advance_write_floor(ordinal=1).wait()
        self.phys=PhysX()
        self.phys.wait_task(self.phys.attach_ovstage(self.stage,read_ordinal=1))
        self.dictionary=ovstage.PathDictionary(self.stage)
        self.paths={n:self.dictionary.intern_path(n) for n in NAMES}

    def write(self,attr,values):
        if not values: return
        with self.phys.write_sync(T.RIGID_BODY,[attr],prim_paths=[self.paths[k] for k in values]) as w:
            count=0
            for g in w.groups:
                names=self.dictionary.get_path_strings(g.prim_list)
                dest=g.tensors[0]
                dest.assign(np.asarray([values[n] for n in names],dtype=dest.numpy().dtype).reshape(dest.shape))
                w.commit_sync(g)
                count+=g.prim_count
            assert count==len(values),(attr,count,len(values))

    def read(self,attr,names=NAMES):
        with self.phys.read_sync(T.RIGID_BODY,[attr],prim_paths=[self.paths[k] for k in names]) as session:
            x={}
            for g in session.groups:
                x.update(zip(self.dictionary.get_path_strings(g.prim_list),g.tensors[0].numpy().copy()))
            assert len(x)==len(names),(attr,len(x),len(names))
            return np.asarray([x[k] for k in names])

    def __enter__(self):return self
    def __exit__(self,*unused):
        self.dictionary.destroy()
        self.phys.wait_task(self.phys.detach_ovstage())
        self.stage.destroy()
        self.phys.destroy()

def compare_arm():
    src=ROOT/'incoming/scara_egg_pack/evidence/arm_actual.csv'
    m=0.;j=0.;loaded=0
    with src.open() as f:
        for row in csv.DictReader(f):
            if float(row['sim_s'])<.025:continue
            ref=np.array([float(row[k]) for k in ('q1_rad','q2_rad','q3_m','q4_rad','jaw_left_m','jaw_right_m')])
            x=tcp(links(ref))
            z=np.array([float(row[k]) for k in ('tcp_x_m','tcp_y_m','tcp_z_m')])
            m=max(m,float(np.linalg.norm(x-z)))
            # Apply the replay controller to the same reported instant. Gazette/controller scheduling can differ by 1 step.
            q=np.array(ik((float(row['cmd_x_m']),float(row['cmd_z_m']),float(row['cmd_gap_m']))))
            j=max(j,float(np.max(np.abs(ref-q))))
            loaded+=1
    assert loaded>2000 and m<2e-6 and j<1e-4,(loaded,m,j)
    return {'samples':loaded,'max_link_TCP_difference_m':m,'max_IK_joint_difference_in_rad_or_m':j}

def replay(samples):
    p=OUT/'packaging_replay.usda'
    p.unlink(missing_ok=True)
    stage=Usd.Stage.CreateNew(str(p))
    stage.GetRootLayer().subLayerPaths=['./workcell.usdc']
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage,1)
    UsdPhysics.SetStageKilogramsPerUnit(stage,1)
    stage.SetDefaultPrim(stage.GetPrimAtPath('/World'))
    stage.SetStartTimeCode(0);stage.SetEndTimeCode(END*TC_HZ);stage.SetTimeCodesPerSecond(TC_HZ);stage.SetFramesPerSecond(25)
    r={}
    for i,n in enumerate(NAMES):
        prim=stage.GetPrimAtPath(n)
        UsdPhysics.RigidBodyAPI(prim).CreateRigidBodyEnabledAttr(False)
        r[n]=prim.GetAttribute('xformOp:transform')
    arms={n:stage.GetPrimAtPath('/World/SCARA/'+n).GetAttribute('xformOp:transform') for n in links(ik(desired(-1,0))) if n!='base'}
    for t,qs,xyz,rot,active,placed in samples:
        tc=Usd.TimeCode(round(t*TC_HZ))
        for n,mat in links(qs).items():
            if n in arms: arms[n].Set(gfmat(mat),tc)
        for n,pv,qv in zip(NAMES,xyz,rot):
            translation=Gf.Vec3d(*[float(v) for v in pv])
            quat=Gf.Quatd(float(qv[3]),Gf.Vec3d(*[float(v) for v in qv[:3]]))
            r[n].Set(Gf.Matrix4d(1).SetRotate(quat).SetTranslateOnly(translation),tc)
    stage.GetRootLayer().customLayerData={'simulation':'NVIDIA ovphysx CPU resimulation; presentation layer only.',
      'authoring':'Open workcell.usdc to inspect collision geometry. Run run_cpu.py for recalculation.'}
    assert stage.GetRootLayer().Save()

def run(limit=8):
    OUT.mkdir(exist_ok=True)
    hz=HZ
    deadline=END if limit==8 else START+CYCLE*(limit-1)+T_OUT+1.7
    events=[]; contacts=[]; samples=[]; released=set(); held=None; grip_offsets={}
    peaks=[0.] *limit; first_contact=[None]*limit
    source_diff=compare_arm()
    tick=time.monotonic()
    from contextlib import ExitStack
    with Engine() as e, ExitStack() as stack:
        e.write('disableSimulation',{n:True for n in NAMES})
        cb=[]
        for i in range(limit):
            f=FLOOR_PATH if i<4 else NAMES[i-4]
            b=stack.enter_context(e.phys.create_contact_binding(sensor_patterns=[NAMES[i]],filter_patterns=[f],filters_per_sensor=1,max_contact_data_count=64))
            assert b.sensor_count==1 and b.filter_count==1,(i,b.sensor_count,b.filter_count)
            cb.append((b,f,np.zeros((1,1,3),dtype=np.float32)))
        for step in range(round(deadline*hz)+1):
            t=step/hz
            k,u=cycle(t)
            ks=k if 0<=k<limit else -1
            q=ik(desired(ks,u))
            m=links(q)
            tool=tcp(m)
            mod=step%(hz//TC_HZ)==0 or abs(t-deadline)<1e-8
            kin={}
            if ks>=0 and u+1e-8>=T_IN and ks not in grip_offsets:
                initial=feed_position(ks,k,u)
                # Check the actual paused PhysX body at the last 50 Hz feed tick.
                measured=e.read('position',[NAMES[ks]])[0]
                gap=float(np.linalg.norm(m['jaw_a'][:3,3]-m['jaw_b'][:3,3]))
                error=float(np.linalg.norm(measured-tool))
                assert error<.006 and abs(gap-.1046)<.001,(ks,error,gap)
                assert np.linalg.norm(measured-initial)<.001
                assert held is None
                held=ks
                grip_offsets[ks]=measured-tool
                events.append((t,ks+1,'grasp_kinematic',gap,error,*measured))
            if held is not None:
                kin[NAMES[held]]=tool+grip_offsets[held]
                if u+1e-8>=T_OUT:
                    assert held==ks and held not in released
                    n=NAMES[held]
                    release_pose=kin.pop(n)
                    e.write('position',{n:release_pose})
                    e.write('disableSimulation',{n:False})
                    e.write('linearVelocity',{n:[0,0,0]})
                    e.write('angularVelocity',{n:[0,0,0]})
                    events.append((t,held+1,'physx_release',float(desired(ks,u)[2]),0.,*release_pose))
                    released.add(held)
                    held=None
            if mod:
                kin.update({n:feed_position(i,k,u) for i,n in enumerate(NAMES) if i not in released and i!=held})
                e.write('position',kin)
                xyz=e.read('position'); rot=e.read('orientation')
                samples.append((t,q,xyz,rot,held,tuple(sorted(released))))
            if step<round(deadline*hz):
                e.phys.step_sync(DT)
                # Sample the real supporting contact force; no synthetic contact rows.
                for i in released:
                    b,f,a=cb[i]
                    a.fill(0)
                    b.read_normal_force_matrix(a)
                    z=float(abs(a[0,0,2]))
                    if z>peaks[i]:peaks[i]=z
                    if z>.05 and first_contact[i] is None:
                        first_contact[i]=(step+1)/hz
                        contacts.append(((step+1)/hz,i+1,NAMES[i],f,z))
        final_speed=e.read('linearVelocity')
    xyz=samples[-1][2]; quat=samples[-1][3]
    assert released==set(range(limit))
    accept=[]
    for i in range(limit):
        expected=np.array([SLOTS[i%4],0,FLOOR+.037+(i//4)*.074])
        err=float(np.linalg.norm(xyz[i]-expected))
        speed=float(np.linalg.norm(final_speed[i]))
        angle=2*math.acos(min(1.,abs(float(quat[i,3]))))
        assert err<.004 and speed<.003 and angle<.02 and peaks[i]>.5 and first_contact[i] is not None,(i,err,xyz[i],speed,angle,peaks[i])
        t0=next(row[0] for row in events if row[1]==i+1 and row[2]=='physx_release')
        assert 0<first_contact[i]-t0<=.3
        accept.append(dict(carton=i+1,layer=i//4+1,slot=i%4+1,position_m=[round(float(v),7) for v in xyz[i]],
                           final_error_mm=round(err*1000,4),final_speed_m_s=speed,
                           support=cb[i][1],support_first_s=first_contact[i],support_peak_normal_N=round(peaks[i],3)))
    print('ARM_SDF_PARITY',json.dumps(source_diff),flush=True)
    print(f"NVIDIA_PHYSX_CPU_PACK_PASS {limit}/{limit}",flush=True)
    if limit<8:return accept
    def writecsv(name,header,rows):
        with (OUT/name).open('w',newline='') as f:
            w=csv.writer(f);w.writerow(header);w.writerows(rows)
    writecsv('events.csv',['sim_s','carton','event','gap_m','grasp_delta_m','x_m','y_m','z_m'],events)
    writecsv('contacts.csv',['sim_s','carton','sensor','support','first_normal_N'],contacts)
    writecsv('carton_poses.csv',['sim_s','carton','mode','x_m','y_m','z_m','qx','qy','qz','qw'],
             ((f'{t:.3f}',i+1,'physx_dynamic' if i in r else ('carried_kinematic' if i==h else 'feed'),
               *[f'{x:.8f}' for x in xyz[i]],*[f'{x:.8f}' for x in rot[i]])
              for t,q,xyz,rot,h,r in samples for i in range(8)))
    res={'engine':'NVIDIA ovphysx '+ovphysx.__version__,'device':'CPU','duration_s':END,'steps':int(END*HZ),'hz':HZ,
         'pose_samples':len(samples)*8,'cartons_placed':limit,'phase':'Kinematic feed/grasp/transfer, then unforced dynamic landing',
         'scara_geometry_and_ik_parity':source_diff,'placement':accept,'run_seconds_wall':round(time.monotonic()-tick,3)}
    (OUT/'validation.json').write_text(json.dumps(res,indent=2)+'\n')
    replay(samples)
    print(json.dumps(res,indent=2),flush=True)
    return accept

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--cartons',type=int,choices=range(1,9),default=8)
    run(p.parse_args().cartons)
