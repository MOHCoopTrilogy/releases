#!/bin/bash
# flsnd: exact audit of FL 1_1 / 1_3 against a given converter tree. usage: run_flsnd.sh <tag> <root> <mod>
TAG=$1
export HZM_DEV_ROOT=$2
export HZM_MOD_ROOT=$3
cd /h/hzm_work/flsnd/audit
: python -I /h/hzm_work/anvil/tools/heavy.py acquire flsnd_$TAG 60 "flsnd exact audit traces fl 1_1 1_3" 2>&1 | tail -1
python -I -B fl_trace.py 1_1 --guns > trace_fl_1_1_$TAG.log 2>&1; echo "trace 1_1 rc=$?"
python -I -B fl_trace.py 1_3 > trace_fl_1_3_$TAG.log 2>&1; echo "trace 1_3 rc=$?"
: python -I /h/hzm_work/anvil/tools/heavy.py release flsnd_$TAG | tail -1
python -I -B fl_audit.py 1_1 > audit11_$TAG.log 2>&1; echo "audit 1_1 rc=$?"
python -I -B fl_audit.py 1_3 > audit13_$TAG.log 2>&1; echo "audit 1_3 rc=$?"
python -I -B report.py > report_$TAG.log 2>&1; echo "report rc=$?"
echo AUDIT_DONE
