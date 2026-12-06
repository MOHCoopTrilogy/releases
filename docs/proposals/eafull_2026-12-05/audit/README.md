# eafull audit tooling (2026-12-05)

Copies of the exact-decode-audit files as run for the eafull branch (base: H:/hzm_work/decodeaudit/exact at int101).
Merge into the shared audit at merge time.

- `ea_audit.py`: adds two never-shown rules, computed from the disc.
  - `duplicate_take`: a 1_11 SCR bank sample whose decoded PCM matches a take the guns pak plays from another level.
  - `duplicate_pose`: a pose clip of 0.1 s or less within 1.0 deg of the first or last frame of a converted clip in the
    same graph. User-approved 2026-12-05, EA FIDELITY C302.
- `ea_audit_eafull.diff`: the same changes as a diff against the int101 copy.
- `approvals.json`: adds the 115 player first-person rig clips (user-approved 2026-12-05, C305) and lists the 23 Spine
  clips as doubtful.
- `common.py`, `report.py`: unchanged copies, so this folder runs on its own.
- Run: `HZM_DEV_ROOT=<root worktree> python -I -B ea_trace.py; python -I -B ea_audit.py; python -I -B report.py`.
