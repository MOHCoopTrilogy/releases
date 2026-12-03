#!/bin/bash
# flanvil after: traced conversions with the flanvil worktree converter (AEMS set params, FL_HITPOSE on)
cd /h/hzm_work/flanvil/exact
unset FL_AUDIT_TOOLS
python -I /h/hzm_work/anvil/tools/heavy.py acquire flanvil 25 "flanvil after traced conversions fl 1_1 1_3" 2>&1 | tail -1
python -I -B fl_trace.py 1_1 --guns > trace_fl_1_1_after.log 2>&1; echo "trace 1_1 rc=$?"
python -I -B fl_trace.py 1_3 > trace_fl_1_3_after.log 2>&1; echo "trace 1_3 rc=$?"
python -I /h/hzm_work/anvil/tools/heavy.py release flanvil | tail -1
mkdir -p ../conv && cp trace/zzzz_coop_fl_1_1.pk3 trace/zzzz_coop_fl_1_3.pk3 ../conv/
python -I -B fl_audit.py 1_1 > audit11_after.log 2>&1; echo "audit 1_1 rc=$?"
python -I -B fl_audit.py 1_3 > audit13_after.log 2>&1; echo "audit 1_3 rc=$?"
python -I -B report.py > report_after.log 2>&1; echo "report rc=$?"
mkdir -p keep && cp report_numbers.md keep/report_numbers_after.md; cp summary.tsv keep/summary_after.tsv
cp units_fl_1_1.tsv keep/units_fl_1_1_after.tsv; cp units_fl_1_3.tsv keep/units_fl_1_3_after.tsv
echo AUDIT_DONE
