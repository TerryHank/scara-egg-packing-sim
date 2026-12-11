"""Port of the original Gazebo motion.inc; no measured carton poses are used."""
import math
import numpy as np
from math import cos, sin
HIGH, FED_Z, TOOL, Z_REST, PICK = 1.058, .942, .143, 1.209, -.140
CYCLE, START, END = 4.76, 1.10, 41.
SLOTS = (.098, .230, .362, .494)
SIZE = (.104,.254,.074)
FLOOR, RIM = .828, .989
T_IN, T_OUT = 1.51, 3.53

def smooth(s):
    s=min(max(s,0.),1.)
    return s*s*(3-2*s)
def blend(a,b,s):
    return a+(b-a)*smooth(s)
def cycle(t):
    dt=t-START
    if dt<0: return -1,0.
    idx=int((dt+1e-8)/CYCLE)
    return idx, dt-idx*CYCLE

def desired(k,u):
    if not 0<=k<8: return PICK,HIGH,.135
    x=SLOTS[k%4]; z=.870+(k//4)*.074
    if u<.70: return PICK,HIGH,.135
    if u<1.10: return PICK,blend(HIGH,FED_Z,(u-.70)/.40),.135
    if u<1.51: return PICK,FED_Z,blend(.135,.1046,(u-1.10)/.36)
    if u<1.58: return PICK,FED_Z,.1046
    if u<2.06: return PICK,blend(FED_Z,HIGH,(u-1.58)/.48),.1046
    if u<2.83: return blend(PICK,x,(u-2.06)/.77),HIGH,.1046
    if u<3.39: return x,blend(HIGH,z,(u-2.83)/.56),.1046
    if u<3.67: return x,z,blend(.1046,.120,(u-3.39)/.22)
    if u<4.10: return x,blend(z,HIGH,(u-3.67)/.43),.120
    return blend(x,PICK,(u-4.10)/.62),HIGH,blend(.120,.135,(u-4.10)/.62)

def ik(cmd):
    x,z,gap=cmd
    xx=.395; yy=x-.147
    l1=math.hypot(.310,.005); l2=math.hypot(.2545,.005)
    a=math.atan2(.005,.310); b=math.atan2(-.005,.2545)
    w=(xx*xx+yy*yy-l1*l1-l2*l2)/(2*l1*l2)
    if not -1<=w<=1: raise ValueError("out of SCARA workspace")
    e=math.acos(w)
    q1=math.atan2(yy,xx)-math.atan2(l2*sin(e),l1+l2*cos(e))-a
    q2=e+a-b
    q3=z+TOOL-Z_REST
    q4=math.pi/2-q1-q2
    jaw=(gap-.1046)/2
    if not -.2001<=q3<=.0001: raise ValueError("out of SCARA stroke")
    return q1,q2,q3,q4,jaw,jaw

def pose(vals):
    x,y,z,r,p,w=vals
    m=np.eye(4)
    m[:3,:3]=np.array(((cos(w),-sin(w),0),(sin(w),cos(w),0),(0,0,1)))@np.array(((cos(p),0,sin(p)),(0,1,0),(-sin(p),0,cos(p))))@np.array(((1,0,0),(0,cos(r),-sin(r)),(0,sin(r),cos(r))))
    m[:3,3]=(x,y,z)
    return m

def links(q):
    q1,q2,q3,q4,a,b=q
    base=pose((.147,.395,1.027,0,0,-math.pi/2))
    upper=base@pose((0,0,.220,0,0,q1))
    lower=upper@pose((.310,.005,-.004,0,0,q2))
    lift=lower@pose((.2545,-.005,-.034+q3,0,0,0))
    hand=lift@pose((0,0,0,0,0,q4))
    return dict(base=base,upper=upper,lower=lower,lift=lift,gripper=hand,
                jaw_a=hand@pose((.0523+a,0,0,0,0,0)),jaw_b=hand@pose((-.0523-b,0,0,0,0,0)))

def tcp(mat):
    return (mat['gripper'] @ np.array([0.,0.,-TOOL,1.]))[:3]

def feed_position(i,k,u):
    s=0 if k<0 else min(8.,k+smooth(u/.70))
    return np.array((PICK-.143*(i+1-min(s,i+1.)),0,FED_Z))
