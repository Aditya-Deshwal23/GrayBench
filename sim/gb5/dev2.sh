#!/bin/bash
cd /home/claude/work/gb5
python3 run5.py dev v2g_x1,v2s_x1_f,v2s_x2_f,v2g_x2_f,v2s_x1_bt2,v2s_x1_d500,v2s_x1_zb PRIMARY 2
python3 run5.py dev c3cg_v1,v2s_x1_f,v2s_x2_f,v2g_x2_f,peakpc,prequal,lor,c3cls STRESS 2
echo DEV2_DONE
