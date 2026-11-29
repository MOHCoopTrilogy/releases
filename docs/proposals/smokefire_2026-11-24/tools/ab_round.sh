#!/bin/bash
# ab_round.sh <tag> <scene.json> <variant...> - per variant: sf_run (records the demo <tag>_<variant>) then the 60 fps
# playback video (sf_demo_video). One variant at a time: sf_run clears the demos folder at every launch.
# The scene's variant "sets" must contain "record <tag>_<variant>" (this script rewrites it to match the tag).
tag=$1; scene=$2; shift 2
export SF_CLIENT='G:\mohaa-sffire' SF_PORT=12991
cd "$(dirname "$0")"
for v in "$@"; do
  python - "$scene" "$tag" "$v" <<'PY'
import json, sys
p, tag, v = sys.argv[1:]
c = json.load(open(p))
s = [x for x in c["variants"][v]["sets"] if not x.startswith("record ")] + ["record %s_%s" % (tag, v)]
c["variants"][v]["sets"] = s
json.dump(c, open(p, "w"), indent=1)
PY
  python sf_run.py "$tag" "${SF_MAP:-coop_ea_1_11}" "$scene" "$v" 2>&1 | grep variant
  python sf_demo_video.py "$tag" "$scene" "$v" --secs 20 2>&1 | grep -E "video|rror"
  rm -f /h/hzm_work/smokefire/runs/$tag/$v/*_raw.*
done
