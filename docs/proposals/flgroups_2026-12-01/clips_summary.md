# flgroups: the flbulk clip tables with this round's status

SEEN = wired and played in this round's logged runs; WIRED = converted and hooked, not seen in a run.

## 1_1: 1030 clips

- NOT DECODED: 570
- WIRED: 178
- OUT: 160
- NOT WIRED: 80
- SEEN: 42

| status | clips | reason |
|---|---:|---|
| NOT DECODED | 412 | lip-sync stream (no skeleton, drives the head's mouth morph targets); what picks it (the speech line) is not decoded and the converted head has no morph channels |
| OUT | 134 | first-person gun clip (draw / fire / reload per gun); the disc guns use MOHAA's view animations |
| OUT | 24 | in no animation id: nothing can play it |
| NOT DECODED | 14 | SoldierA_Roamer family 513: call L02c1(); call L03b3(0, 1.5f, 1); call L03b3(2, 1.5f, 1); call L03b3(2, 1.7f, 1); call L03b3(2, 1.7f, 3); call L03b3(4, 1.5f, 1); call L03b3(6, 1.5f, 1); ca |
| NOT DECODED | 13 | no behaviour script plays it: native selection (not decoded) |
| NOT DECODED | 10 | SoldierA_Roamer family 78: call L02c1(); call L03b3(0, 1.5f, 1); call L03b3(2, 1.5f, 1); call L03b3(2, 1.7f, 3); call L03b3(2, 1f, 1); call L03b3(4, 1.5f, 1); call L03b3(6, 1.5f, 1); call |
| NOT WIRED | 10 | decoded (AN30): hit variant of pose state(s) 0, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT WIRED | 10 | decoded (AN30): hit variant of pose state(s) 14, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT DECODED | 9 | SoldierA_Roamer family 830: call L01d6(); name GETOBJINFO; name bi_43; name f; op 'DETACHFROMSOLDIER(0, 0)'; op 'SETOBJINFO(4, 0, m29.f31)'; op 'bi_19(0)'; op 'bi_3d(7, m29.f33, m48)'; op  |
| NOT WIRED | 8 | decoded (AN30): hit variant of pose state(s) 5, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT DECODED | 7 | hit variant drawn only in pose state(s) 7: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 7 | SoldierA_Roamer family 250: call L02c1(); call L03b3(0, 1.5f, 1); call L03b3(2, 1.5f, 1); call L03b3(2, 1.7f, 3); call L03b3(2, 1f, 1); call L03b3(4, 1.5f, 1); call L03b3(6, 1.5f, 1); call |
| NOT WIRED | 6 | decoded (AN30): hit variant of pose state(s) 6, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT DECODED | 6 | hit variant drawn only in pose state(s) 17: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 6 | hit variant drawn only in pose state(s) 16: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT WIRED | 5 | decoded (AN30): hit variant of pose state(s) 3, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT WIRED | 5 | decoded (AN30): hit variant of pose state(s) 11, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT DECODED | 5 | SoldierA_Roamer family 389: call L03b3(4, 1.5f, 1); op 'setstate call L31e8(398, 432)' |
| NOT WIRED | 5 | decoded (AN30): hit variant of pose state(s) 12, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT WIRED | 5 | decoded (AN30): hit variant of pose state(s) 13, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT WIRED | 5 | decoded (AN30): hit variant of pose state(s) 9, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT DECODED | 5 | hit variant drawn only in pose state(s) 2: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT WIRED | 5 | decoded (AN30): hit variant of pose state(s) 18, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT DECODED | 5 | SoldierA_Roamer family 281: call L03b3(4, 1.5f, 1); op 'setstate call L1f69(291, 323)' |
| NOT DECODED | 5 | hit variant drawn only in pose state(s) 19: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 3 | hit variant drawn only in pose state(s) 28: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 3 | SoldierA_Roamer family 760: call L02c1(); call L03b3(0, 1.5f, 1); call L03b3(2, 1.5f, 1); call L03b3(2, 1.7f, 3); call L03b3(2, 1f, 1); call L03b3(4, 1.5f, 1); call L03b3(6, 1.5f, 1); call |
| NOT WIRED | 3 | SoldierA_Roamer family 75 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT WIRED | 3 | SoldierA_Roamer family 871 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT DECODED | 3 | SoldierA_Roamer family 60: call L03b3(0, 1.3f, 1); call L03b3(2, 1.3f, 1); call L03b3(2, 1f, 1); call L03b3(4, 1.3f, 1); call L03b3(6, 1.3f, 1); call L03b3(6, 1f, 1); name attr; name x3fc |
| NOT WIRED | 2 | SoldierA_Roamer family 960 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT DECODED | 2 | hit variant drawn only in pose state(s) 20: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 2 | hit variant drawn only in pose state(s) 24: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 2 | MG-nest crew machine: driven by the mounted gun's events 110 / 226 / 227 and watchers, not by clip ends |
| NOT DECODED | 2 | SoldierA_Roamer family 892: op 'bi_50()' |
| NOT DECODED | 2 | SoldierA_Roamer family 901: op 'bi_50()' |
| NOT DECODED | 2 | SoldierA_Roamer family 753: call L02c1(); call L03b3(0, 1.5f, 1); call L03b3(2, 1.5f, 1); call L03b3(2, 1.7f, 3); call L03b3(2, 1f, 1); call L03b3(4, 1.5f, 1); call L03b3(6, 1.5f, 1); call |
| NOT DECODED | 2 | SoldierA_Roamer family 759: call L02c1(); call L03b3(0, 1.5f, 1); call L03b3(2, 1.5f, 1); call L03b3(2, 1.7f, 3); call L03b3(2, 1f, 1); call L03b3(4, 1.5f, 1); call L03b3(6, 1.5f, 1); call |
| NOT DECODED | 2 | SoldierA_Roamer family 859: op 'bi_3f()' |
| NOT DECODED | 2 | SoldierA_Roamer family 80: name GETWAYPOINTINFO; name bi_30; op 'bi_31()'; op 'bi_ba(c28, 5)'; record field m29.f41 |
| NOT DECODED | 1 | SoldierA_Roamer family 79: name GETWAYPOINTINFO; name bi_30; op 'bi_31()'; op 'bi_ba(c28, 5)'; record field m29.f41 |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 53: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT WIRED | 1 | SoldierA_Roamer family 877 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT DECODED | 1 | SoldierA_Roamer family 824: op 'call L7c67(128f)' |
| NOT DECODED | 1 | SoldierA_Roamer family 896: op 'bi_56(1)' |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 25: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 55: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 51: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT WIRED | 1 | SoldierA_Roamer family 929 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT WIRED | 1 | SoldierA_Roamer family 767 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT WIRED | 1 | SoldierA_Roamer family 933 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 57: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT WIRED | 1 | SoldierA_Roamer family 764 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 47: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 59: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 49: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 46: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 56: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 23: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | SoldierA_Roamer family 974: name GETOBJINFO; op 'bi_5b(local0, 246, 1)'; op 'bi_5b(local2, 226, 0)'; op 'bi_5b(m39, 218, 1)' |
| NOT DECODED | 1 | SoldierA_Roamer family 81: name GETWAYPOINTINFO; name bi_30; op 'bi_31()'; op 'bi_ba(c28, 5)'; record field m29.f41 |
| NOT WIRED | 1 | SoldierA_Roamer family 900 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 60: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | SoldierA_Roamer family 757: call L02c1(); call L03b3(0, 1.5f, 1); call L03b3(2, 1.5f, 1); call L03b3(2, 1.7f, 3); call L03b3(2, 1f, 1); call L03b3(4, 1.5f, 1); call L03b3(6, 1.5f, 1); call |
| NOT DECODED | 1 | SoldierA_Roamer family 448: call L02c1(); call L03c7(2); name GETOBJINFO; name attr; op 'GETOBJINFO(2, 0, 0)'; op 'REGISTERTIMEREVENT(1, 83, 0)'; op 'SETOBJINFO(4, 0, m29.f31)'; op 'bi_06( |
| NOT DECODED | 1 | SoldierA_Roamer family 87: name GETOBJINFO; name bi_43; op 'bi_2b(0, 0, 0, 0)'; op 'bi_49(14092, 27, local1)'; op 'bi_49(14096, 27, local1)'; op 'bi_49(14098, 27, local1)'; op 'bi_49(1410 |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 52: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT WIRED | 1 | SoldierA_Roamer family 891 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT DECODED | 1 | SoldierA_Roamer family 973: name GETOBJINFO; op 'bi_5b(local0, 246, 1)'; op 'bi_5b(m39, 218, 1)' |
| NOT DECODED | 1 | SoldierA_Roamer family 904: op 'bi_56(1)' |
| NOT DECODED | 1 | SoldierA_Roamer family 861: op 'bi_3f()' |
| OUT | 1 | scene class played by the mission script (InterrogationVictim) |
| NOT DECODED | 1 | SoldierA_Roamer family 818: op 'call L7bc6(128f)' |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 27: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 20,61: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 48: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | SoldierA_Roamer family 905: op 'bi_56(1)' |
| NOT DECODED | 1 | SoldierA_Roamer family 895: op 'bi_56(1)' |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 22: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 54: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 21: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | SoldierA_Roamer family 888: op 'bi_50()' |
| OUT | 1 | scene class played by the mission script (InterrogationOfficer) |
| NOT WIRED | 1 | SoldierA_Roamer family 609 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 58: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | SoldierA_Roamer family 897: op 'bi_50()' |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 20,62: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 26: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 50: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |

## 1_3: 986 clips

- NOT DECODED: 505
- WIRED: 163
- OUT: 154
- NOT WIRED: 79
- SEEN: 65
- NA: 20

| status | clips | reason |
|---|---:|---|
| NOT DECODED | 331 | lip-sync stream (no skeleton, drives the head's mouth morph targets); what picks it (the speech line) is not decoded and the converted head has no morph channels |
| OUT | 134 | first-person gun clip (draw / fire / reload per gun); the disc guns use MOHAA's view animations |
| OUT | 20 | in no animation id: nothing can play it |
| NA | 20 | never played on the disc: records 57 / 58 carry start state -1 (attr 7; their names StartBeginA / B resolve to nothing), so b0 state 1 takes 3 (StartIdle) and the men idle as plain Roamers; 1010 / 1027 also need message 73 from a cat-1 link, which no record of 1_3 sends |
| NOT DECODED | 16 | no behaviour script plays it: native selection (not decoded) |
| NOT DECODED | 14 | SoldierA_Roamer family 513: call L02c1(); call L03b3(0, 1.5f, 1); call L03b3(2, 1.5f, 1); call L03b3(2, 1.7f, 1); call L03b3(2, 1.7f, 3); call L03b3(4, 1.5f, 1); call L03b3(6, 1.5f, 1); ca |
| NOT WIRED | 10 | decoded (AN30): hit variant of pose state(s) 14, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT WIRED | 10 | decoded (AN30): hit variant of pose state(s) 0, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT DECODED | 10 | SoldierA_Roamer family 78: call L02c1(); call L03b3(0, 1.5f, 1); call L03b3(2, 1.5f, 1); call L03b3(2, 1.7f, 3); call L03b3(2, 1f, 1); call L03b3(4, 1.5f, 1); call L03b3(6, 1.5f, 1); call |
| NOT DECODED | 10 | SoldierA_Roamer family 981: name bi_d6 |
| NOT DECODED | 9 | SoldierA_Roamer family 830: call L01d6(); name GETOBJINFO; name bi_43; name f; op 'DETACHFROMSOLDIER(0, 0)'; op 'SETOBJINFO(4, 0, m29.f31)'; op 'bi_19(0)'; op 'bi_3d(7, m29.f33, m48)'; op  |
| NOT WIRED | 8 | decoded (AN30): hit variant of pose state(s) 5, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT DECODED | 7 | SoldierA_Roamer family 250: call L02c1(); call L03b3(0, 1.5f, 1); call L03b3(2, 1.5f, 1); call L03b3(2, 1.7f, 3); call L03b3(2, 1f, 1); call L03b3(4, 1.5f, 1); call L03b3(6, 1.5f, 1); call |
| NOT DECODED | 7 | hit variant drawn only in pose state(s) 7: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 6 | hit variant drawn only in pose state(s) 16: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT WIRED | 6 | decoded (AN30): hit variant of pose state(s) 6, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT DECODED | 6 | hit variant drawn only in pose state(s) 17: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT WIRED | 5 | decoded (AN30): hit variant of pose state(s) 18, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT WIRED | 5 | decoded (AN30): hit variant of pose state(s) 13, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT WIRED | 5 | decoded (AN30): hit variant of pose state(s) 11, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT DECODED | 5 | hit variant drawn only in pose state(s) 19: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT WIRED | 5 | decoded (AN30): hit variant of pose state(s) 3, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT DECODED | 5 | SoldierA_Roamer family 281: call L03b3(4, 1.5f, 1); op 'setstate call L1f69(291, 323)' |
| NOT DECODED | 5 | SoldierA_Roamer family 389: call L03b3(4, 1.5f, 1); op 'setstate call L31e8(398, 432)' |
| NOT DECODED | 5 | hit variant drawn only in pose state(s) 2: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT WIRED | 5 | decoded (AN30): hit variant of pose state(s) 12, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT WIRED | 5 | decoded (AN30): hit variant of pose state(s) 9, which the port draws in; converted only with FL_HITPOSE=1 - off: the engine's skeletor cache (8192 .skc) overflows on a full run |
| NOT DECODED | 3 | SoldierA_Roamer family 760: call L02c1(); call L03b3(0, 1.5f, 1); call L03b3(2, 1.5f, 1); call L03b3(2, 1.7f, 3); call L03b3(2, 1f, 1); call L03b3(4, 1.5f, 1); call L03b3(6, 1.5f, 1); call |
| NOT WIRED | 3 | SoldierA_Roamer family 871 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT DECODED | 3 | SoldierA_Roamer family 975: op 'bi_3d(4, m39, 0.8f)'; op 'bi_3e()'; op 'bi_3f()'; op 'bi_41()'; op 'bi_ba(c37, 5)'; state 0 not in the listing |
| NOT WIRED | 3 | SoldierA_Roamer family 75 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT WIRED | 3 | SoldierA_Roamer family 988 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT DECODED | 3 | hit variant drawn only in pose state(s) 28: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 3 | SoldierA_Roamer family 60: call L03b3(0, 1.3f, 1); call L03b3(2, 1.3f, 1); call L03b3(2, 1f, 1); call L03b3(4, 1.3f, 1); call L03b3(6, 1.3f, 1); call L03b3(6, 1f, 1); name attr; name x3fc |
| NOT DECODED | 2 | hit variant drawn only in pose state(s) 24: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 2 | SoldierA_Roamer family 892: op 'bi_50()' |
| NOT DECODED | 2 | SoldierA_Roamer family 80: name GETWAYPOINTINFO; name bi_30; op 'bi_31()'; op 'bi_ba(c28, 5)'; record field m29.f41 |
| NOT DECODED | 2 | SoldierA_Roamer family 992: name GETOBJINFO; op 'bi_5b(local0, 246, 0)'; op 'bi_5b(m39, 218, 0)'; stack value GETRANDOMINTEGER(0, 99) with no reader |
| NOT DECODED | 2 | SoldierA_Roamer family 859: op 'bi_3f()' |
| NOT DECODED | 2 | SoldierA_Roamer family 901: op 'bi_50()' |
| NOT DECODED | 2 | SoldierA_Roamer family 753: call L02c1(); call L03b3(0, 1.5f, 1); call L03b3(2, 1.5f, 1); call L03b3(2, 1.7f, 3); call L03b3(2, 1f, 1); call L03b3(4, 1.5f, 1); call L03b3(6, 1.5f, 1); call |
| NOT DECODED | 2 | SoldierA_Roamer family 759: call L02c1(); call L03b3(0, 1.5f, 1); call L03b3(2, 1.5f, 1); call L03b3(2, 1.7f, 3); call L03b3(2, 1f, 1); call L03b3(4, 1.5f, 1); call L03b3(6, 1.5f, 1); call |
| NOT DECODED | 2 | hit variant drawn only in pose state(s) 20: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 53: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 57: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | SoldierA_Roamer family 905: op 'bi_56(1)' |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 46: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | SoldierA_Roamer family 904: op 'bi_56(1)' |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 20,62: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 22: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 27: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 23: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | SoldierA_Roamer family 79: name GETWAYPOINTINFO; name bi_30; op 'bi_31()'; op 'bi_ba(c28, 5)'; record field m29.f41 |
| NOT DECODED | 1 | SoldierA_Roamer family 895: op 'bi_56(1)' |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 49: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | SoldierA_Roamer family 888: op 'bi_50()' |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 58: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | SoldierA_Roamer family 987: name GETOBJINFO; op 'bi_5b(local0, 246, 0)' |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 21: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 60: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 52: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 50: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | SoldierA_Roamer family 896: op 'bi_56(1)' |
| NOT DECODED | 1 | SoldierA_Roamer family 973: name GETOBJINFO; op 'bi_5b(local0, 246, 1)'; op 'bi_5b(m39, 218, 1)' |
| NOT DECODED | 1 | SoldierA_Roamer family 87: name GETOBJINFO; name bi_43; op 'bi_2b(0, 0, 0, 0)'; op 'bi_49(14092, 27, local1)'; op 'bi_49(14096, 27, local1)'; op 'bi_49(14098, 27, local1)'; op 'bi_49(1410 |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 59: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT WIRED | 1 | SoldierA_Roamer family 900 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 56: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | SoldierA_Roamer family 81: name GETWAYPOINTINFO; name bi_30; op 'bi_31()'; op 'bi_ba(c28, 5)'; record field m29.f41 |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 48: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | SoldierA_Roamer family 824: op 'call L7c67(128f)' |
| NOT DECODED | 1 | SoldierA_Roamer family 818: op 'call L7bc6(128f)' |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 20,61: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT WIRED | 1 | SoldierA_Roamer family 933 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT WIRED | 1 | SoldierA_Roamer family 877 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 25: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 55: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 51: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 47: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT WIRED | 1 | SoldierA_Roamer family 891 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT WIRED | 1 | SoldierA_Roamer family 609 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT DECODED | 1 | SoldierA_Roamer family 897: op 'bi_50()' |
| NOT DECODED | 1 | SoldierA_Roamer family 861: op 'bi_3f()' |
| NOT DECODED | 1 | SoldierA_Roamer family 974: name GETOBJINFO; op 'bi_5b(local0, 246, 1)'; op 'bi_5b(local2, 226, 0)'; op 'bi_5b(m39, 218, 1)' |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 26: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT WIRED | 1 | SoldierA_Roamer family 929 transpiles, but what enters it (b0 request / event 36) has no MOHAA hook yet |
| NOT DECODED | 1 | hit variant drawn only in pose state(s) 54: no ported machine puts a man in them (the knock-down chain 818-875 / 888-905 and the other unported families set them) |
| NOT DECODED | 1 | SoldierA_Roamer family 448: call L02c1(); call L03c7(2); name GETOBJINFO; name attr; op 'GETOBJINFO(2, 0, 0)'; op 'REGISTERTIMEREVENT(1, 83, 0)'; op 'SETOBJINFO(4, 0, m29.f31)'; op 'bi_06( |

