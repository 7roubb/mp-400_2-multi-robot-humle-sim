#!/usr/bin/env bash
set -e

cd ~/neo_multi_ws
source ~/neo_multi_ws/env_multi.sh

# تأكد أن عدد الروبوتات 2 (إذا سكربتك يعتمد عليه)
export Number_of_Robots=2
export MAP_NAME=neo_workshop
export MY_ROBOT=mp_400

# شغل سكربتك الحالي
./run_sim_2robots.sh
