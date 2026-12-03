#!/bin/bash
cd /home/claude/work/gb5
python3 run5.py conf rr,lor,envoy_od,orca_cls,peakpc,c3,c3cls,prequal,c3cg_v1,c3cg2_pg,c3cg2_sh,pg_noBus,pg_gxLoad,pg_localOcc,pg_v1Probes,pg_v1Detect,pg_altExpo,oracle_ev PRIMARY 2
echo CONF_DONE
python3 run5.py stress lor,peakpc,prequal,c3cls,c3cg_v1,c3cg2_pg,c3cg2_sh,pg_noSafe STRESS 2
echo STRESS_DONE
