#!/usr/bin/env bash
set -eo pipefail
cd "$(dirname "$0")"
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-72}
export IGN_PARTITION=${IGN_PARTITION:-egg_pack_humble_demo}
if [[ ${SOFTWARE_RENDER:-1} == 1 ]]; then
 export LIBGL_ALWAYS_SOFTWARE=1 EGL_PLATFORM=surfaceless LP_NUM_THREADS=${LP_NUM_THREADS:-3}
fi
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/tmp/egg-pack-gz-$(id -u)}
mkdir -p -m 700 "$XDG_RUNTIME_DIR"
python3 make_world.py
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j2
record=${1:-"record-$(date +%Y%m%d-%H%M%S)"}
echo "ROS domain $ROS_DOMAIN_ID | Gazebo partition $IGN_PARTITION"
./build/egg_pack egg_pack.sdf "$record"
python3 verify.py "$record"
python3 compose.py "$record" "$record/egg_pack.mp4"
