#!/bin/bash
# [flbulk 2026-12-01] traced conversions with the flbulk worktree converter (H:\hzm_work\flbulk\audit = private copy of
# decodeaudit/exact repointed at H:\hzm_work\wt_flbulk + wt_flbulk_mod) -> flbulk/conv; one heavy job at a time
A=/h/hzm_work/flbulk; X=$A/audit
mkdir -p $A/conv
cd $X
python -I /h/hzm_work/anvil/tools/heavy.py acquire flbulk 40 "flbulk traced conversions fl $*" 2>&1 | tail -1
for L in $*; do
  if [ "$L" = "1_1" ]; then G=--guns; else G=; fi
  python -I -B fl_trace.py $L $G > $A/conv/trace_$L.log 2>&1; echo "trace $L rc=$?"
  cp trace/zzzz_coop_fl_$L.pk3 $A/conv/zzzz_coop_fl_$L.pk3
done
python -I /h/hzm_work/anvil/tools/heavy.py release flbulk | tail -1
echo CONV_DONE
