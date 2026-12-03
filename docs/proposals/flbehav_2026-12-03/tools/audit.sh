#!/bin/bash
# [flbehav] exact audit on the flbehav traced conversions (private copy; run conv.sh first)
cd /h/hzm_work/flbehav/audit
python -I -B fl_audit.py 1_1 > audit11_flbehav.log 2>&1; echo "audit 1_1 rc=$?"
python -I -B fl_audit.py 1_3 > audit13_flbehav.log 2>&1; echo "audit 1_3 rc=$?"
python -I -B report.py > report_flbehav.log 2>&1; echo "report rc=$?"
echo AUDIT_DONE
