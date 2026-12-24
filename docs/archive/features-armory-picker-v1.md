# Moved out of docs on 2026-12-24 (size ceiling)

**ARMORY loadout picker (69-gun URC menu)** — `SHIPPED-UNVERIFIED`. 2 primaries + 1 sidearm + 1
grenade from 6 class tabs with live 3D previews and 5 stat bars; picks persist in archived client
cvars and apply at every spawn via itemhandler tier 2. **⭐ bug-587 needed an ENGINE fix** — stacked
`enabledcvar`-gated Buttons were unclickable because `FindResponder` hit-tests in reverse file order
checking only `m_visible`; **the armory REQUIRES that exe.** Three distinct root causes have been
found for near-identical "loadout not applied" reports: wire quote-truncation (bug-758),
thread→waitthread ordering (bug-1204), and a **backslash in a script path** that threw a Script Error
every single time the menu opened and went unnoticed (bug-1205, now fixed at
`loadoutpick.scr:436-440`). ⭐ The one failure mode that reproduces: an empty unlock record
(`coop_mod/save/unlocks_<hash>.dat`) denies every pick and silently falls back to the map default kit
— **diagnostic question for any future report: did an "Armory: X is LOCKED" line flash at spawn?**

