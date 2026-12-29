#!/usr/bin/env python3
"""gen_service_record.py - the SERVICE RECORD (ui/coop_sr.urc) as a personnel file, in the Bench's art and fonts.

One menu, one view cvar: coop_srV 0 home | 1 a category's challenges | 20..24 guns by class | 3 blueprints | 4 daily orders | 5 medals.
Fixed widgets; what changes per page is written into them by small cfgs (ui/coop_sr/*.cfg) with `widgetcommand`, which reaches widgets of the menu
on top whether their gate is on or not: a cfg therefore always runs AFTER pushmenu (ui/coop_sr_open.cfg, the only way in).
Numbers come from saved cvars the server scripts push: coop_uiN<i> "20/50" (a gate reads the leading number), coop_uiD<i>, coop_uiM<m>, coop_sr*.
Backgrounds stand before their contents in the file (draw order); text is text; every printed line is checked against its box on a 4:3 screen.

ROW NUMBERS ARE SAVED ON THE PLAYERS' MACHINES: new chal_def rows go at the END. While the old list is a prefix of the new one the list keeps its
generation stamp and nobody's numbers are blanked (the old list is read from the ui/coop_sr_cids.cfg this file wrote last).

usage: gen_service_record.py [build|check]    HZM_MOD = another mod tree.   Art: zzzzzzzzzz_coop_record.pk3 (textures/mohmenu/srec/).
"""
from PIL import Image, ImageDraw
import hashlib, io, math, os, re, shutil, sys, zipfile, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE, r"C:\mohaa-coop-dev\docs\tools"):
    if os.path.isfile(os.path.join(_p, "gen_bench_urc.py")):
        TOOLS = _p
        sys.path.insert(0, _p)
        break
MOD = os.environ.get("HZM_MOD") or r"C:\mohaa-coop-dev\hzm-mohaa-coop-mod"
os.environ["HZM_MOD"] = MOD
PAK = "zzzzzzzzzz_coop_record.pk3"
TEX = "textures/mohmenu/srec/"

# display name of a challenge's reward (chal_def's 7th field): other tools read this table and this function
REWARD_NAMES = {

    # [user 2026-08-26] MODEL VARIANT rewards. Names are lifted verbatim from
    # loadoutskins.scr::coop_skinMvName - the same table the armory renders - so the Service Record
    # hover and the armory can never disagree. Regenerate with docs/tools/variant_challenges.py.
    "models/weapons/coop_dbshotgun.tik": "Double Barrel Shotgun",   # [dbshotgun 2026-10-13]
    "models/weapons/coop_bren.tik": "Bren Mk I",   # [newguns 2026-11-09]
    "models/weapons/coop_bergmann.tik": "MP 28",   # [newguns 2026-11-09]
    "models/weapons/coop_panzerfaust.tik": "Panzerfaust 60",   # [newguns 2026-11-09]
    "models/weapons/bar_pabar.tik": "Bar (pacific) (moh:pa)",
    "models/weapons/bar_bar1918.tik": "Lewis Gun (east)",
    "models/weapons/bar_bar1918a.tik": "M1918 Classic (stlkid)",
    "models/weapons/bar_bar1918a1.tik": "M1918a1 (stlkid)",
    "models/weapons/bar_bar1918a2.tik": "M1918a2 (stlkid)",
    "models/weapons/bazooka_guanbazooka.tik": "Realistic Bazooka (guanshire)",
    "models/weapons/colt45_coltpa.tik": "Colt 45 (pacific) (acme313)",
    "models/weapons/colt45_colt1911w.tik": "Webley Mk VI (east)",
    "models/weapons/colt45_covert.tik": "M1911 Covert",
    "models/weapons/colt45_drbond.tik": "1911 Classic",
    "models/weapons/colt45_bloodyeic.tik": "M1911 Bloody Eic (schutze)",
    "models/weapons/colt45_guancolt.tik": "Colt 1911 (guanshire)",
    "models/weapons/colt45_lv_ttcolt.tik": "Team Tactics (leon)",
    "models/weapons/delisle_lv_ttdelisle.tik": "Team Tactics (leon)",
    "models/weapons/delisle_lv_wdelisle.tik": "Wehrmacht Delisle (leon)",
    "models/weapons/enfield_p14.tik": "P14 Enfield (east)",
    "models/weapons/enfield_hobbsenfurb.tik": "Urban Enfield (hobbs)",
    "models/weapons/enfield_lv_ttenfield.tik": "Team Tactics (leon)",
    "models/weapons/kar98_g98.tik": "Gewehr 98 (bolt) (east)",
    "models/weapons/coop_g43_irons.tik": "Gewehr 43 (Iron Sights)",
    "models/weapons/G43_dhg43fleck.tik": "Flecktarn G43 (dirtyharry)",
    "models/weapons/G43_hobbsg43wood.tik": "Woodland G43 (hobbs)",
    "models/weapons/G43_hobbsg43urb.tik": "Urban G43 (hobbs)",
    "models/weapons/G43_lv_ttg43.tik": "Team Tactics (leon)",
    "models/weapons/it_w_beretta_lv_ttberetta.tik": "Team Tactics (leon)",
    "models/weapons/it_w_carcano_lv_ttcarcano.tik": "Team Tactics (leon)",
    "models/weapons/kar98_hobbskarworn.tik": "Worn Kar 98k (hobbs)",
    "models/weapons/kar98_hobbskarwood.tik": "Woodland Kar 98k (hobbs)",
    "models/weapons/kar98_lv_ttkar98.tik": "Team Tactics (leon)",
    "models/weapons/KAR98sniper_g98scope.tik": "G98 Scoped (east)",
    "models/weapons/KAR98sniper_lv_ttkar98sn.tik": "Team Tactics (leon)",
    "models/weapons/KAR98sniper_lv_98ks.tik": "Mauser 98 KS (leon)",
    "models/weapons/m1_garand_pagarand.tik": "M1 Garand (pacific) (acme313)",
    "models/weapons/m1_garand_guangarand.tik": "M1 Garand (guanshire)",
    "models/weapons/m1_garand_lv_ttgarand.tik": "Team Tactics (leon)",
    "models/weapons/mauser_c96_c96trench.tik": "C96 (trench) (east)",
    "models/weapons/mosin_nagant_rifle_hobbsmosinur.tik": "Urban Mosin (hobbs)",
    "models/weapons/mosin_nagant_rifle_lv_ttmosin.tik": "Team Tactics (leon)",
    "models/weapons/mp40_mp40r2.tik": "Mp40 (reactivated)",
    "models/weapons/mp40_mp18.tik": "Mp18 (east)",
    "models/weapons/mp40_guanmp40.tik": "Mp40 (guanshire)",
    "models/weapons/mp40_guanmp40s.tik": "Silver Mp40 (guanshire)",
    "models/weapons/mp40_lv_mp75.tik": "MP 75 Ausf D (leon)",
    "models/weapons/mp44_mp44strap.tik": "Stg 44 (strapped) (darkangel)",
    "models/weapons/mp44_dhstg44ss.tik": "SS Stg 44 (dirtyharry)",
    "models/weapons/mp44_guanmp44.tik": "Stg 44 (guanshire)",
    "models/weapons/mp44_lv_ttmp44.tik": "Team Tactics (leon)",
    "models/weapons/p38_guanp38.tik": "Walther P38 (guanshire)",
    "models/weapons/p38_lv_ttp38.tik": "Team Tactics (leon)",
    "models/weapons/panzerschreck_lv_ofenrohr.tik": "Ofenrohr (leon)",
    "models/weapons/shotgun_authwinch.tik": "Authentic Wood",
    "models/weapons/shotgun_dhshotblack.tik": "Black Tactical (dirtyharry)",
    "models/weapons/shotgun_dhshotchrome.tik": "Chrome Tactical (dirtyharry)",
    "models/weapons/shotgun_hobbsshotty.tik": "Recoil Shotty (hobbs & Recoil)",
    "models/weapons/shotgun_guanshotty.tik": "Shotgun (guanshire)",
    "models/weapons/shotgun_lv_ttshotgun.tik": "Team Tactics (leon)",
    "models/weapons/springfield_smlescope.tik": "Smle Scoped (east)",
    "models/weapons/springfield_m1903.tik": "M1903 Springfield (east)",
    "models/weapons/springfield_dhspdesert.tik": "Desert Camo '03 (dirtyharry)",
    "models/weapons/springfield_dhspdigital.tik": "Digital Camo '03 (dirtyharry)",
    "models/weapons/springfield_dhsptiger.tik": "Tiger Camo '03 (dirtyharry)",
    "models/weapons/springfield_dhspwinter.tik": "Winter Camo '03 (dirtyharry)",
    "models/weapons/springfield_guansplight.tik": "Lightwood '03 (guanshire)",
    "models/weapons/springfield_guansp2.tik": "Springfield II (guanshire)",
    "models/weapons/springfield_hobbsspwood.tik": "Woodland '03 (hobbs)",
    "models/weapons/springfield_hobbsspurban.tik": "Urban '03 (hobbs)",
    "models/weapons/springfield_lv_ttspring.tik": "Team Tactics (leon)",
    "models/weapons/svt_rifle_hobbssvtwood.tik": "Woodland Svt-40 (hobbs)",
    "models/weapons/thompsonsmg_tommy28.tik": "Thompson (m1928) (static)",
    "models/weapons/thompsonsmg_tommy1928d.tik": "Thompson (1928 Tommy) (dr.deleto)",
    "models/weapons/thompsonsmg_tommy27a1.tik": "Thompson (27a1 Commando) (flakrider)",
    "models/weapons/thompsonsmg_m1a1dk.tik": "M1a1 Remodel (darkangel)",
    "models/weapons/thompsonsmg_hobbstomworn.tik": "Worn Thompson (hobbs)",
    "models/weapons/thompsonsmg_guantommy.tik": "Thompson (guanshire)",
    "models/weapons/thompsonsmg_lv_tttommy.tik": "Team Tactics (leon)",
    "models/weapons/thompsonsmg_lv_famastommy.tik": "Famas Thompson II (leon)",
    "models/weapons/uk_w_l42a1_dhl42camo.tik": "Camo L42a1 (dirtyharry)",
    "models/weapons/webley_revolver_lv_ttwebley.tik": "Team Tactics (leon)",

    # [bug-2079] the three Elite rewards repointed off the free default uniform
    "models/player/american_28th_private.tik": "28th Infantry Rifleman",
    "models/player/34th_Infantery_Division_sniper.tik": "34th Infantry Marksman",
    "models/player/american_1st_rangers_captain.tik": "1st Rangers Captain",

    # [bug-2080] armory gloves. Curated here so the Service Record hover shows the display
    # name rather than the mechanical transform of the token id.
    "glv_leather": "Leather Gloves",
    "glv_wool": "Wool Knit Gloves",
    "glv_uswinter": "US Winter Gloves",
    "glv_mittens": "Wool Mittens",
    "glv_seaman": "Seaman's Gloves",
    "glv_alpine": "Alpine Hands",

    # weapon finishes (the armory strip - symbolic rewards probed from the unlock store)
    "finish_gold": "Gold Weapon Finish",
    "finish_chrome": "Chrome Weapon Finish",
    "finish_blued": "Blued Weapon Finish",
    "finish_bloody": "Bloody Weapon Finish",
    "finish_camo_woodland": "Woodland Camo Finish",
    "finish_camo_winter": "Winter Camo Finish",
    "finish_camo_desert": "Desert Camo Finish",
    # helmets
    # [user 2026-08-18] curated from the authoritative in-game tables (helmet.scr names,
    # armory roster names) - these 25 were falling back to the mechanical transform
    "models/coop_helmets/coop_helmet_avglasses.tik": "Aviator Glasses",
    "models/coop_helmets/coop_helmet_brit_mk2.tik": "British Mk II Helmet",
    "models/coop_helmets/coop_helmet_brit_offcap2.tik": "British Officer's Cap",
    "models/coop_helmets/coop_helmet_brit_paramask.tik": "Para Helmet + Mask",
    "models/coop_helmets/coop_helmet_brit_tankberet.tik": "Tanker Beret + Goggles",
    "models/coop_helmets/coop_helmet_eyeglasses.tik": "Eyeglasses",
    "models/coop_helmets/coop_helmet_gasmask.tik": "Gas Mask",
    "models/coop_helmets/coop_helmet_ger_crusher.tik": "German Crusher Cap",
    "models/coop_helmets/coop_helmet_ger_splinter.tik": "Splinter Camo Helmet",
    "models/coop_helmets/coop_helmet_ss_mutze.tik": "SS Field Cap",
    "models/coop_helmets/coop_helmet_ss_officerhat.tik": "SS Officer's Hat",
    "models/coop_helmets/coop_helmet_us_gasmask.tik": "US Gas Mask",
    "models/coop_helmets/coop_helmet_woolcap.tik": "Wool Cap",
    "models/weapons/30calportable.tik": "Browning M1919 (Deployable)",
    "models/weapons/bazooka.tik": "Bazooka",
    "models/weapons/delisle.tik": "DeLisle Carbine",
    "models/weapons/dp28.tik": "DP-28",
    "models/weapons/johnson_m1941.tik": "Johnson M1941",
    "models/weapons/m10_revolver.tik": "S&W M10 .38",
    "models/weapons/mauser_c96.tik": "Mauser C96",
    "models/weapons/mg42portable.tik": "MG42 (Deployable)",
    "models/weapons/mp40.tik": "MP40",
    "models/weapons/panzerschreck.tik": "Panzerschreck",
    "models/weapons/thompsonsmg_gold.tik": "Gold Thompson",
    "models/weapons/uk_w_piat.tik": "PIAT",
    "models/coop_helmets/coop_helmet_29th.tik": "29th Infantry Helmet",
    "models/coop_helmets/coop_helmet_29thnet.tik": "29th Infantry Netted Helmet",
    "models/coop_helmets/coop_helmet_brit_beret.tik": "British Beret",
    "models/coop_helmets/coop_helmet_brit_cmdhat.tik": "British Commando Cap",
    "models/coop_helmets/coop_helmet_brit_offhat.tik": "British Officer's Cap",
    "models/coop_helmets/coop_helmet_brit_plthat.tik": "British Pilot's Cap",
    "models/coop_helmets/coop_helmet_brit_tankhat.tik": "British Tanker's Beret",
    "models/coop_helmets/coop_helmet_captain.tik": "Captain's Cap",
    "models/coop_helmets/coop_helmet_dak_hat.tik": "Afrika Korps Cap",
    "models/coop_helmets/coop_helmet_engineer.tik": "Engineer's Helmet",
    "models/coop_helmets/coop_helmet_ger_beret.tik": "German Beret",
    "models/coop_helmets/coop_helmet_ger_covered.tik": "German Covered Helmet",
    "models/coop_helmets/coop_helmet_ger_creasecap.tik": "German Crusher Cap",
    "models/coop_helmets/coop_helmet_ger_hat.tik": "German Field Cap",
    "models/coop_helmets/coop_helmet_ger_helmet.tik": "German Helmet",
    "models/coop_helmets/coop_helmet_ger_helmet_sh.tik": "German Helmet (Winter)",
    "models/coop_helmets/coop_helmet_ger_offhat_sh.tik": "German Officer's Cap (Winter)",
    "models/coop_helmets/coop_helmet_ger_officercap.tik": "German Officer's Cap",
    "models/coop_helmets/coop_helmet_ger_tankhat.tik": "German Tanker's Beret",
    "models/coop_helmets/coop_helmet_ital_infhat.tik": "Italian Infantry Cap",
    "models/coop_helmets/coop_helmet_ital_para.tik": "Italian Paratrooper Helmet",
    "models/coop_helmets/coop_helmet_ital_volhat.tik": "Italian Volunteer Militia Cap",
    "models/coop_helmets/coop_helmet_ltnt.tik": "Lieutenant's Cap",
    "models/coop_helmets/coop_helmet_medic.tik": "Medic's Helmet",
    "models/coop_helmets/coop_helmet_net.tik": "Netted Helmet",
    "models/coop_helmets/coop_helmet_net_cig.tik": "Netted Helmet with Cigarette",
    "models/coop_helmets/coop_helmet_plain.tik": "Plain Helmet",
    "models/coop_helmets/coop_helmet_sergeant.tik": "Sergeant's Helmet",
    "models/coop_helmets/coop_helmet_soviet_hat.tik": "Soviet Field Cap",
    "models/coop_helmets/coop_helmet_ssncocap.tik": "SS NCO Cap",
    "models/coop_helmets/coop_helmet_uk_helmet.tik": "British Helmet",
    "models/coop_helmets/coop_helmet_us_tankhat.tik": "American Tanker's Cap",
    # British / misc allied skins
    "models/player/Allied_British_1_snow_RADIO.tik": "British Winter Radioman",
    "models/player/Allied_British_1_snow_helmet1.tik": "British Winter Soldier",
    "models/player/Allied_British_rifleman.tik": "British Rifleman",
    "models/player/allied_101st_captain.tik": "101st Airborne Captain",
    "models/player/allied_101st_infantry.tik": "101st Airborne Infantry",
    "models/player/allied_101st_scout.tik": "101st Airborne Scout",
    "models/player/allied_17thAirb_soldierbloody.tik": "17th Airborne Soldier (Wounded)",
    "models/player/allied_1st_manon.tik": "Manon",
    "models/player/allied_1st_sniper.tik": "1st Infantry Sniper",
    "models/player/allied_332nd_Fighter_Pilot.tik": "332nd Fighter Group Pilot",
    "models/player/allied_501st_pir_scout.tik": "501st PIR Scout",
    "models/player/allied_501st_pir_soldier.tik": "501st PIR Soldier",
    "models/player/allied_82ndair.tik": "82nd Airborne Trooper",
    "models/player/allied_Airborne_101E_Col_Sink.tik": "Col. Robert Sink",
    "models/player/allied_Airborne_101E_Corp_Liebgott.tik": "Cpl. Liebgott",
    "models/player/allied_Airborne_101E_Lt_Speirs.tik": "Lt. Speirs",
    "models/player/allied_British_Officer.tik": "British Officer",
    "models/player/allied_Commanding_Officer.tik": "Commanding Officer",
    "models/player/allied_british_cmd.tik": "Lt. Terry Lyndon",
    "models/player/ramsey.tik": "Captain Ramsey",
    "models/player/mcmartin.tik": "McMartin",
    "models/player/johnson_e2l1.tik": "Private Johnson",
    "models/player/hammon.tik": "Sergeant Hammon",
    "models/player/glenn.tik": "Medic Glenn",
    "models/player/campbell.tik": "Engineer Campbell",
    "models/player/cappy_sh.tik": "Cappy",
    "models/player/hildebrandt.tik": "Colonel Hildebrandt",
    "models/player/wilson_sh.tik": "Private Wilson",
    "models/player/captain_ike.tik": "Captain Ike",
    "models/player/captain_t2l4.tik": "The Captain",
    "models/player/claus.tik": "Claus",
    "models/player/burton.tik": "Captain Burton",
    "models/player/gobbs.tik": "Gobbs",
    "models/player/whittaker.tik": "Whittaker",
    "models/player/allied_airborne.tik": "Airborne Trooper",
    "models/player/allied_airborne_101st_1.tik": "101st Airborne Trooper I",
    "models/player/allied_airborne_101st_2.tik": "101st Airborne Trooper II",
    "models/player/allied_airborne_101st_sgt.tik": "101st Airborne Sergeant",
    "models/player/allied_airborne_82nd_1.tik": "82nd Airborne Trooper I",
    "models/player/allied_airborne_82nd_2.tik": "82nd Airborne Trooper II",
    "models/player/allied_airborne_82nd_3.tik": "82nd Airborne Trooper III",
    "models/player/allied_airborne_82nd_sgt.tik": "82nd Airborne Sergeant",
    "models/player/allied_airborne_elite.tik": "Elite Airborne Trooper",
    "models/player/allied_big_red_one.tik": "Big Red One Soldier",
    "models/player/allied_british_6th_airborne_captain.tik": "6th Airborne Captain",
    "models/player/allied_british_6th_airborne_paratrooper.tik": "6th Airborne Paratrooper",
    "models/player/allied_british_cmd.tik": "British Commando",
    "models/player/allied_british_general.tik": "British General",
    "models/player/allied_british_paratroops.tik": "British Paratrooper",
    "models/player/allied_british_paratroops_helmet.tik": "British Paratrooper (Helmet)",
    "models/player/allied_british_paratroops_officer.tik": "British Paratroop Officer",
    "models/player/allied_british_polish_para.tik": "Polish Paratrooper",
    "models/player/allied_british_tank.tik": "British Tank Crewman",
    "models/player/allied_british_tank_corporal.tik": "British Tank Corporal",
    "models/player/allied_camo_108thMGST.tik": "108th MG Support Trooper",
    "models/player/allied_capt_recon.tik": "Recon Captain",
    "models/player/allied_infantry.tik": "Infantryman",
    "models/player/allied_manon.tik": "Manon",
    "models/player/allied_medic.tik": "Combat Medic",
    "models/player/allied_norwegian_resistance.tik": "Norwegian Resistance Fighter",
    "models/player/allied_pilot.tik": "Allied Pilot",
    "models/player/allied_russian_Pvt.tik": "Soviet Private",
    "models/player/allied_russian_corporal.tik": "Soviet Corporal",
    "models/player/allied_russian_crazy_boris.tik": "Crazy Boris",
    "models/player/allied_russian_recon_scout.tik": "Soviet Recon Scout",
    "models/player/allied_russian_recon_soldier.tik": "Soviet Recon Soldier",
    "models/player/allied_russian_seaman.tik": "Soviet Seaman",
    "models/player/allied_sas.tik": "SAS Commando",
    "models/player/allied_sniper.tik": "Allied Sniper",
    "models/player/allied_tanker.tik": "Allied Tank Crewman",
    "models/player/allied_tanker2.tik": "Allied Tank Crewman II",
    "models/player/allied_technician.tik": "Allied Technician",
    "models/player/allied_us_mask.tik": "American Soldier (Gas Mask)",
    "models/player/allied_us_tank.tik": "American Tank Crewman",
    "models/player/allied_wheathers.tik": "Weathers",
    # American skins
    "models/player/american_army.tik": "American Soldier",
    "models/player/american_army2.tik": "American Soldier II",
    "models/player/american_army3.tik": "American Soldier III",
    "models/player/american_army_29id.tik": "29th Infantry Division Soldier",
    "models/player/american_army_29id_bar.tik": "29th Infantry BAR Gunner",
    "models/player/american_army_29id_radioman.tik": "29th Infantry Radioman",
    "models/player/american_army_29id_sgt.tik": "29th Infantry Sergeant",
    "models/player/american_army_bar.tik": "American BAR Gunner",
    "models/player/american_army_captain.tik": "American Captain",
    "models/player/american_army_hbt.tik": "American Soldier (HBT Fatigues)",
    "models/player/american_army_lieutenant.tik": "American Lieutenant",
    "models/player/american_army_m43.tik": "American Soldier (M43 Uniform)",
    "models/player/american_army_major.tik": "American Major",
    "models/player/american_army_medic.tik": "Army Medic",
    "models/player/american_army_sergeant.tik": "American Sergeant",
    "models/player/american_assault_engineer.tik": "American Assault Engineer",
    "models/player/american_assault_engineer2.tik": "American Assault Engineer II",
    "models/player/american_major.tik": "American Major (Alt.)",
    "models/player/american_medic.tik": "Combat Medic",
    "models/player/american_navy_beach_radioman.tik": "Navy Beach Radioman",
    "models/player/american_omaha_ranger.tik": "Omaha Beach Ranger",
    "models/player/american_ranger.tik": "Army Ranger",
    "models/player/american_ranger2.tik": "Army Ranger II",
    "models/player/american_ranger3_hbt.tik": "Army Ranger (HBT Fatigues)",
    "models/player/american_ranger_assault.tik": "Ranger Assault Trooper",
    "models/player/american_ranger_assault_captain.tik": "Ranger Assault Captain",
    "models/player/american_ranger_assault_sergeant.tik": "Ranger Assault Sergeant",
    "models/player/american_ranger_lieutenant.tik": "Ranger Lieutenant",
    "models/player/american_ranger_medic.tik": "Ranger Medic",
    "models/player/american_ranger_sergeant.tik": "Ranger Sergeant",
    "models/player/american_ranger_winter.tik": "Ranger (Winter)",
    "models/player/american_ranger_winter_m41.tik": "Ranger (Winter, M41)",
    "models/player/american_ranger_winter_m43.tik": "Ranger (Winter, M43)",
    "models/player/american_ranger_winter_m43_lt.tik": "Ranger Lieutenant (Winter, M43)",
    "models/player/american_ranger_winter_sgt.tik": "Ranger Sergeant (Winter)",
    "models/player/american_sniper.tik": "American Sniper",
    "models/player/american_winter_m41.tik": "American Soldier (Winter, M41)",
    "models/player/american_winter_m43.tik": "American Soldier (Winter, M43)",
    "models/player/american_winter_sgt.tik": "American Sergeant (Winter)",
    "models/player/american_winter_specengineer.tik": "Combat Engineer (Winter)",
    # generic role skins
    "models/player/rifleman.tik": "Rifleman",
    "models/player/riflemannohelm.tik": "Rifleman (No Helmet)",
    "models/player/submachine_gunner.tik": "SMG Gunner",
    "models/player/submachine_gunnernohelm.tik": "SMG Gunner (No Helmet)",
    "models/player/support_gunner.tik": "Support Gunner",
    "models/player/support_gunnernohelm.tik": "Support Gunner (No Helmet)",
    # weapon variants - MUST match ui/coop_loadout.urc's Armory tile titles exactly (same item,
    # same wording), just re-cased from ALL-CAPS to match Service Record's own Title Case style.
    # Verified against the Armory's actual title list, not guessed from the filename alone.
    "models/weapons/arisakasniper.tik": "Arisaka Sniper",
    "models/weapons/bar.tik": "BAR M1918",
    "models/weapons/berettasilenced.tik": "Beretta Silenced",
    "models/weapons/carcanosniper.tik": "Carcano Sniper",
    "models/weapons/colt_silenced.tik": "Colt M1911 Silenced",
    "models/weapons/enfieldsniper.tik": "Lee-Enfield Sniper",
    "models/weapons/g43sniper.tik": "G43 Sniper",
    "models/weapons/garand_scoped.tik": "M1 Garand Scoped",
    "models/weapons/garand_silenced.tik": "M1 Garand Silenced",
    "models/weapons/greasegun_silenced.tik": "M3 Grease Silenced",
    "models/weapons/it_w_breda.tik": "Breda M30",
    "models/weapons/kar98sniper.tik": "Kar98k Sniper",
    "models/weapons/kar98snipersilenced.tik": "Kar98k Sniper Silenced",
    "models/weapons/lugerp08silenced.tik": "Luger P08 Silenced",
    "models/weapons/mp40silenced.tik": "MP40 Silenced",
    "models/weapons/mp44.tik": "StG 44",
    "models/weapons/mp44scoped.tik": "StG 44 Scoped",
    "models/weapons/nagant_sniper.tik": "Mosin Sniper",
    "models/weapons/nagant_snipersilenced.tik": "Mosin Sniper Silenced",
    "models/weapons/p38silenced.tik": "Walther P38 Silenced",
    "models/weapons/ppsh43silenced.tik": "PPS-43 Silenced",
    "models/weapons/shotgun.tik": "Trench Gun",
    "models/weapons/springfield.tik": "Springfield Sniper",
    "models/weapons/thompson50.tik": "Thompson Drum",
    "models/weapons/tt33silenced.tik": "TT-33 Silenced",
    "models/weapons/uk_w_l42a1.tik": "Enfield L42A1",
    "models/weapons/uk_w_vickers.tik": "Vickers-Berthier",
    "models/weapons/welrod.tik": "Welrod Mk II",
    # perks
    "perk_ambusher": "Ambusher",
    "perk_demolition": "Demolition Expert",
    "perk_extrabinoc": "Extra Binoculars",
    "perk_extragrenade": "Extra Grenade",
    "perk_extrarocket": "Extra Rocket",
    "perk_extrasmoke": "Extra Smoke Grenade",
    "perk_fastrevive": "Fast Revive",
    "perk_lastditch": "Last Ditch Effort",
    "perk_objective_boost": "Objective Boost",
    "perk_officer_hunter": "Officer Hunter",
    "perk_overwatch": "Overwatch",
    "perk_penetrator": "Penetrator",
    "perk_quickbash": "Quick Bash",
    "perk_recon": "Recon",
    "perk_steadyblind": "Steady Blindfire",
}
def friendly_reward_name(raw):
    v = (raw or "").strip()
    if not v: return None
    if v in REWARD_NAMES: return REWARD_NAMES[v]
    # fallback for anything added later and not yet curated - mechanical, imperfect, but visible
    if v.lower().endswith(".tik"):
        base = v.rsplit("/",1)[-1][:-4]
        if base.startswith("coop_helmet_"): base = base[len("coop_helmet_"):]
        elif base.startswith("coop_"): base = base[len("coop_"):]
    elif v.startswith("perk_"):
        base = v[len("perk_"):]
    else:
        base = v
    words = [w.capitalize() for w in base.split("_") if w]
    return " ".join(words) if words else None


import gen_bench_urc as gu
from gen_bench_urc import CREAM, SUB, INK, INK2, AMBERINK, GREEN, TRACK, YELLOW, DARK, BACK, CLICK, T43

DIM = (0.769, 0.733, 0.620)
OKG = (0.549, 0.839, 0.502)
OFF = "coop_srOff"                       # never set: the gate of a widget that shows nothing on this page
NL = chr(10)


def rd(p):
    return io.open(os.path.join(MOD, p), encoding="latin-1", newline="").read().replace("\r\n", "\n")


# ------------------------------------------------------------------------------------------------ data
RX = re.compile(r'chal_def\s+"([^"]*)"\s+"([^"]*)"\s+"([^"]*)"\s+"([^"]*)"\s+"([^"]*)"\s+(\d+)\s+"([^"]*)"')
_src = rd("coop_mod/challenges.scr")
_MV = "waitthread coop_mod/mvchal_gen.scr::main"
assert _src.count(_MV) == 1, "challenges.scr must call mvchal_gen.scr exactly once"
_mv = rd("coop_mod/mvchal_gen.scr")
rows = [m.groups() for m in RX.finditer(_src.replace(_MV, _MV + NL + _mv + NL, 1))]
idx = {r[0]: i for i, r in enumerate(rows)}
assert len(idx) == len(rows), "a challenge id twice"
versions = {m.group(1) for m in RX.finditer(_mv)}
fins = [m.groups() for m in RX.finditer(rd("coop_mod/finchal_gen.scr"))]
NOMEDAL = set(re.findall(r'level\.coop_chal_noMedal\["([^"]+)"\]\s*=\s*1', _src))
medals = re.findall(r'medal_def\s+"([^"]*)"\s+"([^"]*)"\s+"([^"]*)"\s+"([^"]*)"', rd("coop_mod/medals.scr"))
assert len(medals) == 12
CATS = [("rifles", "Rifles"), ("snipers", "Marksman"), ("smgs", "Submachine guns"), ("pistols", "Sidearms"), ("support_weapons", "Support weapons"),
        ("combat", "Combat"), ("fireteam", "Fireteam"), ("vehicles", "Armor & vehicles"), ("campaign", "Campaign"), ("discovery", "Stealth & feats"),
        ("axis", "Axis forces"), ("finishes", "Weapon finishes")]
bycat = {k: [i for i, r in enumerate(rows) if r[1] == k] for k, _n in CATS}
assert sum(map(len, bycat.values())) == len(rows), "a challenge in a category this menu does not show"
MED = {m[1]: i for i, m in enumerate(medals)}
xp = rd("coop_mod/xp.scr")
RANKS = [re.search(r'coop_xp_rankName\[%d\]\s*=\s*"([^"]+)"' % i, xp).group(1) for i in range(22)]
_d = rd("coop_mod/daily_gen.scr")
def _dg(k):
    return {int(a): b.strip('"') for a, b in re.findall(r'level\.coop_dly%s\[(\d+)\]\s*=\s*("[^"]*"|\S+)' % k, _d)}
DLY = [(t, _dg("Desc")[i], int(_dg("Xp")[i]), int(_dg("Mode")[i])) for i, t in sorted(_dg("Title").items())]


def bp_table():
    """[(map, mission name, blueprints)] in campaign order, from the placements in the map scripts"""
    names = dict(re.findall(r'level\.coop_mapDescription\["(\w+)"\]\s*=\s*"([^"]+)"', rd("coop_mod/variables.scr")))
    r = []
    for m in re.findall(r'level\.coop_jcTitle\["(\w+)"\]', rd("coop_mod/joincard_table.scr")):
        p = "maps/%s.scr" % m
        if not os.path.isfile(os.path.join(MOD, p)):
            continue
        n = sum(1 for l in rd(p).split(NL) if re.match(r"\s*(wait)?thread coop_mod/collectible\.scr::coop_bp_place", l))
        if n:
            r.append((m, names[m], n))          # the mission's own name, whole
    return r


# ------------------------------------------------------------------------------------------------ text
def W(s, big=False):
    return gu.width(s, "facfont-20" if big else "verdana-12") * T43


def wrap(s, w, big=False, n=9):
    out, ln = [], ""
    for x in s.split():
        t = (ln + " " + x).strip()
        if W(t, big) <= w:
            ln = t
        else:
            out.append(ln)
            ln = x
    out.append(ln)
    assert len(out) <= n and all(W(o, big) <= w for o in out), ("does not fit", s, w, n)
    return out + [""] * (n - len(out))


def short(s, w):
    if W(s) > w and s.endswith(")"):
        m = re.fullmatch(r"(.*?) \(([^()]*)\)( \([^()]*\))?", s)     # "Thompson (1928 Tommy) (maker)"
        if m:                                                      # the maker's name goes first, then the plain gun name
            s = m[1] if not m[3] else "%s (%s)" % (m[1], m[2]) if W("%s (%s)" % (m[1], m[2])) <= w else m[2]
    if W(s) <= w:
        return s
    t = s
    while W(t + " ...") > w:
        t = t.rsplit(" ", 1)[0]
    return t.rstrip(",.(") + " ..."


# ------------------------------------------------------------------------------------------------ screen
class S(gu.Scr):
    def art(self, kind, x, y, w, h, en=None, name=None):
        super().art(kind, x, y, w, h, en, name)

    def lab(self, name, x, y, w, col, big=False, align="left", en=OFF, title="", link=None, strings=None):
        """a label the cfgs fill (or one linked to a cvar): its texts are checked where they are written"""
        ex = [("linkstring", '"%s" "%s"' % a) for a in strings or []]
        self.new("Label", name, (x, y, w, 18 if big else 13), fg=col, title=title, link=link, font="facfont-20" if big else "verdana-12", dontloc=True,
                 align=align, enable=en, extra=ex)

    def linked(self, x, y, w, link, col=CREAM, big=False, align="left", en=None, strings=None, wide=None, name=None):
        for v in ([b for _a, b in strings] if strings else [wide]):
            assert W(v, big) <= w + .5, ("linked text too wide", link, v, round(W(v, big)), w)
        self.lab(name or self.uid("l"), x, y, w, col, big, align, en, link=link, strings=strings)

    def segs(self, name, x, y, w, h, paper, en=OFF):
        """bar track + ten steps + the full green bar; the cfgs give the gates"""
        self.fill2(name + "B", x, y, w, h, TRACK if paper else DARK, en)
        for s in range(10):
            # each step starts at the left end: ten pieces side by side showed seams between them in the game
            self.fill2("%sb%d" % (name, s), x, y, round(w * (s + 1) / 10., 2), h, GREEN if paper else YELLOW, OFF)
        self.fill2(name + "G", x, y, w, h, GREEN if paper else OKG, OFF)

    def fill2(self, name, x, y, w, h, col, en):
        self.new("Label", name, (x, y, w, h), bg=(tuple(round(v ** 1.35, 3) for v in col), 1.0), enable=en)

    def bar(self, x, y, w, h, paper, en, cv, tgt):
        """a bar whose gates never change"""
        n = self.uid("q")
        self.segs(n, x, y, w, h, paper, en)
        for k, g in gates(n, en, cv, tgt):
            i = next(i for i, p in enumerate(self.parts) if 'name "%s"\n' % k in p)
            self.parts[i] = self.parts[i].replace('enabledcvar "%s"' % OFF, 'enabledcvar "%s"' % g)

    def hzone(self, x, y, w, h, cmd, en, name, over, away):
        """a zone that also runs a cfg when the pointer comes and one when it goes"""
        gu.ART.add(("hover", w, h))
        self.new("Button", name, (x, y, w, h), fg=(1, 1, 1), title="", sound=CLICK, stuff=cmd, enable=en,
                 extra=[("hovershader", '"textures/mohmenu/bench/hover_%dx%d.tga"' % (w, h)), ("hovercommand", '"%s"' % over), ("mouseawaycommand", '"%s"' % away)])

    def icon(self, name, x, y, w, h, pic, en, col=(1, 1, 1), link=None, strings=None):
        ex = [("linkcvartoshader", "")] if link else []
        ex += [("linkstring", '"%s" "%s"' % a) for a in strings or []]
        self.new("Label", name, (x, y, w, h), fg=col, shader=None if link else TEX + pic, link=link, enable=en, extra=ex)

    def out(self):
        s = super().out().replace("textures/mohmenu/bench/", TEX)
        s = s.replace("the Bench: ", "").replace("GENERATED by docs/tools/gen_bench_urc.py (called from gen_loadout.py)", "GENERATED by docs/tools/gen_service_record.py")
        for tok in re.findall(r'"([^"]*)"', s):
            assert len(tok) < 500, ("string too long for the menu parser", tok[:60])
        names = re.findall(r'^name "([^"]+)"', s, re.M)
        assert len(names) == len(set(names)), "a widget name twice: %s" % [n for n in names if names.count(n) > 1][:4]
        return s


def gates(n, en, cv, tgt):
    """[(widget, gate)] of a bar for a number 0..tgt in cvar cv"""
    r = [(n + "B", en)]
    for s in range(10):
        r.append(("%sb%d" % (n, s), "%s %s>=%d" % (en, cv, max(1, math.ceil(tgt * (s + 1) / 10.)))))
    return r + [(n + "G", "%s %s>=%d" % (en, cv, tgt))]


class Cfg:
    files = {}

    def __init__(self, name):
        self.name, self.l = name, []

    def c(self, s):
        self.l.append(s)

    def w(self, wid, ev, val):
        assert '"' not in val and len(val) < 480, val
        self.used.add((wid, ev))
        self.l.append('widgetcommand %s %s "%s"' % (wid, ev, val))

    used = set()

    def gate(self, wid, g):
        self.w(wid, "enabledcvar", g)

    def text(self, wid, s, w, big=False):
        assert W(s, big) <= w + .5, ("text too wide for a 4:3 screen", s, round(W(s, big)), w)
        self.w(wid, "title", s)

    def bar(self, n, en, cv, tgt):
        for k, g in gates(n, en, cv, tgt):
            self.gate(k, g)

    def off(self, *wids):
        for x in wids:
            self.gate(x, OFF)

    def done(self):
        Cfg.files[self.name] = "// GENERATED by docs/tools/gen_service_record.py - do not edit" + NL + NL.join(self.l) + NL


def ex(f):
    return "exec ui/coop_sr/%s.cfg" % f


def reward_name(raw):
    v = friendly_reward_name(raw)
    return v[0].upper() + v[1:] if v else "XP"


# ------------------------------------------------------------------------------------------------ pages
PER = 8                                   # challenge rows a page
where = {}                                # row -> (list cfg, place on that page)
for k, _n in CATS:
    for j, i in enumerate(bycat[k]):
        where[i] = ("l_%s_%d" % (k, j // PER), j % PER)


def show(i):
    """command: this challenge, in its category's list"""
    f, p = where[i]
    return "%s; set coop_srSel %d; %s" % (ex(f), p, ex("c%d" % i))


def header(s, v, title=None, back=True):
    if back:
        s.btn(20, 17, 94, 28, "< Your record", ex("home"), en=v, sound=BACK)
    if title:
        s.t(126 if back else 20, 22 if back else 15, 200, title, big=True, en=v)


def done_btn(s):
    s.btn(532, 440, 88, 33, "Done", "popmenu 0", "go", big=True, sound=BACK, name="doneBtn")


# [bug-15095] Until a mission has sent the numbers (coop_srHas) no page may print a zero: a player whose progress is safe on the server or in
# his own save read "0/50" and "No kills with it yet" after an update. The number stays away and this line says why.
NOTYET = "Saved. The counts fill in on your next mission."


def pager(s, v, n):
    s.btn(20, 443, 66, 28, "< Prev", "", en=v, name=n + "Prev", col=CREAM)
    s.lab(n + "Page", 90, 450, 92, SUB, align="center", en=v)
    s.btn(186, 443, 66, 28, "Next >", "", en=v, name=n + "Next")


def home(s):
    v = "coop_srV==0"
    header(s, v, "Service Record", False)
    s.t(20, 35, 330, "Click a category to open it.", col=SUB, en=v + " coop_srHas")
    s.t(20, 35, 330, "Your progress is saved. The counts fill in on your next mission.", col=YELLOW, en=v + " !coop_srHas")
    # personnel file
    x, y, w = 20, 58, 190
    s.art("paper", x, y, w, 364, v)
    s.t(x + 12, y + 10, w - 24, "Personnel file", col=INK2, en=v)
    s.icon("rankPic", x + w - 45, y + 21, 32, 36, "", v + " coop_xp_rankIdx", INK, link="coop_xp_rankShader")
    two = []
    for r in RANKS:
        a = r.split()
        two.append((r, "") if len(a) < 2 else (" ".join(a[:-1]), a[-1]) if W(" ".join(a[:-1]), True) <= 128 else (a[0], " ".join(a[1:])))
    for n in (0, 1):
        s.linked(x + 12, y + 25 + 17 * n, 128, "coop_xp_rankIdx", INK, True, en=v + " coop_xp_rankIdx", strings=[(i, t[n]) for i, t in enumerate(two)])
    s.t(x + 12, y + 25, 128, two[0][0], col=INK, big=True, en=v + " !coop_xp_rankIdx")
    s.fill(x + 12, y + 66, w - 24, 7, TRACK, v)
    s.icon("xpFill", x + 12, y + 66, w - 24, 7, "", v, link="coop_xp_barMark", strings=[("textures/hud/coop_bf%d" % i, TEX + "xp%d.tga" % i) for i in range(11)])
    for yy, lab, cv in ((y + 76, "XP earned", "coop_xp_totalOwn"), (y + 89, "XP to go", "coop_xp_next")):
        s.t(x + 12, yy, 80, lab, col=INK2, en=v + " " + cv)
        s.linked(x + w - 86, yy, 74, cv, INK2, align="right", en=v + " " + cv, wide="1888888")
    s.linked(x + 12, y + 102, w - 24, "coop_xp_rankIdx", INK2, en=v + " coop_xp_rankIdx", strings=[(i, "Next: " + (RANKS[i + 1] if i < 21 else "a prestige star")) for i in range(22)])
    s.t(x + 12, y + 102, w - 24, "Next: " + RANKS[1], col=INK2, en=v + " !coop_xp_rankIdx")
    yy = y + 121
    bp = idx["bp_60"]
    for lab, cv, tot, g in (("Challenges", "coop_srCA", len(rows), "coop_srHas"), ("Gun finishes", "coop_srCF", len(fins), "coop_srHas"),
                            ("Blueprints", "coop_uiN%d" % bp, int(rows[bp][5]), "coop_uiN%d>=1" % bp)):
        s.t(x + 12, yy, 92, lab, col=INK, en=v)
        s.linked(x + w - 92, yy, 80, cv, INK, align="right", en=v + " " + g, wide="%d/%d" % (tot, tot))
        s.t(x + w - 92, yy, 80, "of %d" % tot, col=INK2, align="right", en=v + " !coop_srHas" + (" " + g.replace(">=1", "<1") if ">=" in g else ""))
        if lab == "Blueprints":
            s.t(x + w - 92, yy, 80, "0/%d" % tot, col=INK2, align="right", en=v + " coop_srHas " + g.replace(">=1", "<1"))
        yy += 14
    s.linked(x + 12, yy, 40, "coop_xp_prestige", INK, align="right", en=v + " coop_xp_prestige", wide="88")
    s.t(x + 56, yy, 110, "prestige stars", col=INK, en=v + " coop_xp_prestige")
    yy += 17
    s.fill(x + 12, yy, w - 24, 1, INK2, v, .5)
    s.t(x + 12, yy + 4, 60, "Pinned", col=INK, big=True, en=v)
    s.linked(x + 74, yy + 7, 30, "coop_pinCount", INK2, en=v, wide="5/5")
    s.btn(x + w - 64, yy + 3, 52, 20, "Clear", "exec ui/coop_sr_pinreset.cfg; " + ex("home"), en=v + " coop_pinCount>=1", name="pinClear")
    y0 = yy + 27
    for k in range(5):
        yk = y0 + k * 29
        n = "h%d" % k
        s.lab(n + "T", x + 12, yk, w - 24, INK)
        s.segs(n, x + 12, yk + 16, 108, 5, True)
        s.lab(n + "N", x + 122, yk + 11, 56, INK2, align="right")
        s.lab(n + "O", x + 122, yk + 11, 56, INK2, align="right")
        s.zone(x + 6, yk - 2, w - 12, 28, "", OFF, name=n + "Z")     # last: the topmost widget takes the click
    assert y0 + 5 * 29 <= y + 362, y0
    for j, t in enumerate(("Nothing pinned yet. Pin a", "challenge in its list and it", "shows in the mission.")):
        s.t(x + 12, y0 + 2 + 14 * j, w - 24, t, col=INK2, en=v + " coop_pinCount<1")
    # a game program from before coop_srpin takes "coop_srpin 5" as writing the variable of that name (see coop_sr/home.cfg)
    for j, t in enumerate(("Your pins show here once", "the game program is updated", "too.")):
        s.t(x + 12, y0 + 2 + 14 * j, w - 24, t, col=INK2, en=v + " coop_srpin>=1 coop_pinCount>=1")
    # medals
    s.art("strip", 222, 58, 398, 88, v)
    s.t(232, 64, 120, "Medals", en=v)
    s.linked(500, 64, 110, "coop_srCM", DIM, align="right", en=v + " coop_srCM>=1", wide="12 of 12")
    s.t(500, 64, 110, "0 of 12", col=DIM, align="right", en=v + " coop_srHas coop_srCM<1")
    st = 382 / 12.
    for i in range(12):
        medal(s, i, 230 + st * (i + .5) - 15, 80, 30, 60, v)
    s.zone(222, 58, 398, 20, "set coop_srV 5", v, name="toMedals")
    for i, m in enumerate(medals):          # the zones lie side by side, never on top of each other: a hovered button comes to the front
        assert W(m[2]) <= 205, m[2]
        # a label for each: the engine tells the new disc first and the old one after, so one shared label came out empty
        s.lab("mdN%d" % i, 290, 64, 205, YELLOW, en=OFF, title=m[2])
        s.hzone(round(230 + st * i, 1), 78, round(st, 1), 66, "set coop_srV 5", v, "md%d" % i, "widgetcommand mdN%d enabledcvar coop_srV==0" % i, "widgetcommand mdN%d enabledcvar %s" % (i, OFF))
    # categories
    for i, (k, nm) in enumerate(CATS):
        xx, yy = 222 + (i % 2) * 201, 154 + (i // 2) * 45
        n = len(bycat[k])
        s.art("card", xx, yy, 197, 41, v)
        s.t(xx + 11, yy + 4, 175, nm, big=True, en=v)
        s.linked(xx + 128, yy + 23, 58, "coop_srC%d" % i, CREAM, align="right", en=v + " coop_srHas", wide="%d/%d" % (n, n))
        s.t(xx + 128, yy + 23, 58, "of %d" % n, col=SUB, align="right", en=v + " !coop_srHas")
        s.bar(xx + 11, yy + 28, 114, 5, False, v, "coop_srC%d" % i, n)
        s.zone(xx, yy, 197, 41, ex("l_%s_0" % k), v, name="cat%d" % i)
    s.btn(20, 443, 80, 28, "Guns", ex("gt0_0"), en=v, name="toGuns")
    s.btn(108, 443, 96, 28, "Blueprints", "set coop_srV 3", en=v, name="toBlueprints")
    s.btn(212, 443, 104, 28, "Daily orders", "set coop_srV 4", en=v, name="toDaily")
    s.btn(324, 443, 76, 28, "Medals", "set coop_srV 5", en=v, name="toMedals2")


def medal(s, i, x, y, w, h, v):
    x = round(x, 1)
    s.icon(s.uid("m"), x, y, w, h, "med%dd.tga" % i, v + " !coop_uiM%d" % i)
    s.icon(s.uid("m"), x, y, w, h, "med%d.tga" % i, v + " coop_uiM%d" % i)


def paper(s, v):
    """the challenge card at the right of a list; c<i>.cfg fills it"""
    s.art("paper", 436, 54, 184, 371, v)
    for j in range(2):
        s.lab("pT%d" % j, 450, 64 + 17 * j, 158, INK, True, en=v)
        s.lab("pt%d" % j, 450, 66 + 14 * j, 158, INK, en=v)
    for j in range(4):
        s.lab("pD%d" % j, 450, 102 + 13.5 * j, 158, INK2, en=v)
    s.segs("p", 450, 162, 156, 8, True, v)
    s.lab("pN", 450, 173, 156, INK)
    s.lab("pO", 450, 173, 156, INK)
    s.fill(450, 194, 156, 1, INK2, v, .5)
    s.t(450, 199, 156, "You get", col=INK2, en=v)
    for j in range(2):
        s.lab("pR%d" % j, 450, 213 + 13.5 * j, 156, INK, en=v)
    s.fill(450, 246, 156, 1, INK2, v, .5)
    s.lab("pH", 450, 251, 156, INK2, en=v)
    s.new("Label", "pM", (450, 268, 32, 64), fg=(1, 1, 1), shader=TEX + "med0.tga", enable=OFF)
    for j in range(3):
        s.lab("pm%d" % j, 488, 275 + 13.5 * j, 120, INK, en=v)
    for j, m in enumerate((("full", "Five are pinned already."), ("full", "Unpin one first."))):
        s.linked(450, 346 + 13.5 * j, 156, "coop_pinResult", (.659, .212, .122), en=v + " coop_srV==1", strings=[m] + [(a, "") for a in ("0", "pinned", "unpinned", "done")])
    s.btn(450, 384, 156, 30, "Pin to my screen", "", "go", en=OFF, name="pPin")
    s.btn(450, 384, 156, 30, "Unpin", "", "btn", en=OFF, name="pUnpin")
    s.lab("pE", 450, 390, 156, GREEN, True, "center", title="Earned")


def listview(s):
    v = "coop_srV==1"
    header(s, v)
    s.lab("lT", 126, 22, 200, CREAM, True, en=v)
    s.lab("lN", 330, 25, 86, SUB, align="right")
    s.lab("lO", 330, 25, 86, SUB, align="right")
    s.t(480, 25, 90, "Pinned", col=SUB, align="right", en=v)
    s.linked(576, 25, 40, "coop_pinCount", YELLOW, en=v, wide="5/5")
    for i in range(PER):
        y = 56 + i * 46.5
        n = "r%d" % i
        s.art("card", 20, y, 396, 43, OFF, n + "c")
        s.art("sel", 20, y, 396, 43, v + " coop_srSel==%d" % i, n + "s")
        s.lab(n + "T", 50, y + 4, 268, CREAM, True)
        s.lab(n + "t", 50, y + 6, 268, CREAM)
        s.lab(n + "d", 50, y + 24, 300, SUB)
        s.lab(n + "N", 326, y + 6, 80, CREAM, align="right")
        s.lab(n + "O", 326, y + 6, 80, DIM, align="right")
        s.segs(n, 356, y + 28, 50, 5, False)
        s.icon(n + "p", 28, y + 11, 14, 20, "pin.tga", OFF)
        s.icon(n + "u", 28, y + 11, 14, 20, "pinoff.tga", OFF)
        s.icon(n + "k", 27, y + 13, 16, 17, "tick.tga", OFF)
        s.zone(48, y, 368, 43, "", OFF, name=n + "Z")
        s.zone(20, y, 28, 43, "", OFF, name=n + "P")
    paper(s, v)
    pager(s, v, "l")
    s.t(262, 450, 260, "Click a pin to pin or unpin.", col=SUB, en=v + " coop_srHas")
    s.t(262, 450, 260, NOTYET, col=YELLOW, en=v + " !coop_srHas")


def list_cfgs():
    v = "coop_srV==1"
    for ci, (k, nm) in enumerate(CATS):
        L = bycat[k]
        np = math.ceil(len(L) / PER)
        for p in range(np):
            c = Cfg("coop_sr/l_%s_%d" % (k, p))
            c.c("set coop_srV 1")
            c.c("set coop_srSel 0")
            c.c("set coop_pinResult 0")
            c.text("lT", nm, 200, True)
            c.w("lN", "linkcvar", "coop_srC%d" % ci)
            c.gate("lN", v + " coop_srHas")
            c.text("lO", "of %d" % len(L), 86)
            c.gate("lO", v + " !coop_srHas")
            c.text("lPage", "Page %d of %d" % (p + 1, np), 92)
            for w, q in (("lPrev", (p - 1) % np), ("lNext", (p + 1) % np)):
                c.w(w, "stuffcommand", ex("l_%s_%d" % (k, q)))
                c.gate(w, v if np > 1 else OFF)
            pg = L[p * PER:(p + 1) * PER]
            for i in range(PER):
                n = "r%d" % i
                if i >= len(pg):
                    c.off(*[n + a for a in "cTtdNOpukZPBG"] + ["%sb%d" % (n, a) for a in range(10)])
                    continue
                gi = pg[i]
                r = rows[gi]
                N, D, P, T = "coop_uiN%d" % gi, "coop_uiD%d" % gi, "coop_uiP%d" % gi, int(r[5])
                big = W(r[2], True) <= 268
                c.text(n + "T", r[2] if big else "", 268, True)
                c.text(n + "t", "" if big else r[2], 268)
                c.text(n + "d", short(r[3], 300), 300)
                for a in "cTtd":
                    c.gate(n + a, v)
                c.w(n + "N", "linkcvar", N)
                c.gate(n + "N", "%s %s>=1" % (v, N))
                c.text(n + "O", "0/%d" % T, 80)
                c.gate(n + "O", "%s coop_srHas %s<1" % (v, N))
                c.bar(n, v, N, T)
                c.gate(n + "k", "%s %s>=%d" % (v, N, T))
                c.gate(n + "p", "%s %s %s<%d" % (v, P, N, T))
                c.gate(n + "u", "%s !%s %s<%d" % (v, P, N, T))
                c.w(n + "Z", "stuffcommand", "set coop_srSel %d; %s" % (i, ex("c%d" % gi)))
                c.gate(n + "Z", v)
                c.w(n + "P", "stuffcommand", "set coop_srSel %d; %s; coop_pintoggle %d" % (i, ex("c%d" % gi), gi))
                c.gate(n + "P", "%s %s<%d" % (v, N, T))
            c.c(ex("c%d" % pg[0]))
            c.done()
    for gi, r in enumerate(rows):
        N, P, T = "coop_uiN%d" % gi, "coop_uiP%d" % gi, int(r[5])
        c = Cfg("coop_sr/c%d" % gi)
        c.c("set coop_pinResult 0")
        try:
            a, b = wrap(r[2], 158, True, 2), ["", ""]
        except AssertionError:                     # a very long title goes in the small letters
            a, b = ["", ""], wrap(r[2], 158, False, 2)
        for j in range(2):
            c.text("pT%d" % j, a[j], 158, True)
            c.text("pt%d" % j, b[j], 158)
        for j, t in enumerate(wrap(r[3], 158, n=4)):
            c.text("pD%d" % j, t, 158)
        c.bar("p", v, N, T)
        c.w("pN", "linkcvar", N)
        c.gate("pN", "%s %s>=1" % (v, N))
        c.text("pO", "0/%d" % T, 156)
        c.gate("pO", "%s coop_srHas %s<1" % (v, N))
        for j, t in enumerate(wrap(reward_name(r[6]), 156, n=2)):
            c.text("pR%d" % j, t, 156)
        m = None if r[0] in NOMEDAL else MED.get(r[1], MED["all"])
        c.text("pH", "Counts toward" if m is not None else "Does not count for a medal", 156)
        for j, t in enumerate(wrap(medals[m][2] if m is not None else "", 120, n=3)):
            c.text("pm%d" % j, t, 120)
        if m is not None:
            c.w("pM", "shader", TEX + "med%d.tga" % m)
        c.gate("pM", v if m is not None else OFF)
        c.w("pPin", "stuffcommand", "coop_pintoggle %d" % gi)
        c.gate("pPin", "%s !%s %s<%d" % (v, P, N, T))
        c.w("pUnpin", "stuffcommand", "coop_pintoggle %d" % gi)
        c.gate("pUnpin", "%s %s %s<%d" % (v, P, N, T))
        c.gate("pE", "%s %s>=%d" % (v, N, T))
        c.done()


# ---- guns
TABS = ["Rifles", "Marksman", "SMGs", "Sidearms", "Support"]
TABW = [72, 82, 68, 80, 78]
TABOF = {"0": 0, "1": 1, "2": 2, "4": 3, "3": 4}
GPER = 6
GBOX = (138, 46)


def gun_table():
    import finish_challenges as fc
    import gen_bench as gb
    import gen_loadout as gl
    fr, chain = fc.load()
    names = gb.guns()
    first = {}
    for w in gl.load():
        wid = fc.wid_of(chain, w["tik"])
        if wid:
            first.setdefault(wid, w)
    r = []
    for f in fr:
        w = first[f["wid"]]
        r.append(dict(wid=f["wid"], stat=f["stat"], name=names[w["id"]]["name"], short=f["name"], tik=w["tik"], xf=gb.fit(w["id"], GBOX), tab=TABOF[w["tab"]], id=w["id"]))
    r.sort(key=lambda g: (g["tab"], g["id"]))
    return r


def gunview(s):
    g = "coop_srV>=20 coop_srV<=24"
    header(s, g, "Guns")
    s.t(270, 25, 60, "Finishes", col=SUB, align="right", en=g + " coop_srHas")
    s.linked(336, 25, 80, "coop_srCF", SUB, en=g + " coop_srHas", wide="1079/1079")
    x = 20
    for i, t in enumerate(TABS):
        s.btn(x, 54, TABW[i], 25, t, ex("gt%d_0" % i), "btn", g + " coop_srV!=%d" % (20 + i), name="gtab%d" % i)
        s.btn(x, 54, TABW[i], 25, t, ex("gt%d_0" % i), "tabon", "coop_srV==%d" % (20 + i), name="gton%d" % i)
        x += TABW[i] + 4
    for i in range(GPER):
        y, n = 86 + i * 56.5, "g%d" % i
        s.art("card", 20, y, 396, 53, OFF, n + "c")
        s.art("sel", 20, y, 396, 53, g + " coop_srSel==%d" % i, n + "s")
        s.lab(n + "T", 182, y + 5, 224, CREAM, True)
        s.lab(n + "K", 182, y + 24, 224, SUB)
        s.lab(n + "O", 182, y + 24, 224, DIM, title="No kills with it yet")
        s.segs(n, 182, y + 41, 224, 5, False)
        s.gun(n + "M", 28, y + 3, GBOX[0], GBOX[1], "coop_srM%d" % i, "coop_srX%d" % i, OFF)
        s.zone(20, y, 396, 53, "", OFF, name=n + "Z")
    s.art("paper", 436, 54, 184, 371, g)
    s.lab("kT", 450, 62, 158, INK, True, en=g)
    for j in range(22):
        y = 82 + j * 13.6
        n = "k%d" % j
        s.lab(n + "h", 450, y, 158, INK2, en=g)
        s.icon(n + "k", 448, y + 1, 10, 11, "tickink.tga", OFF)
        s.lab(n + "t", 459, y, 137, INK, en=g)
        s.lab(n + "v", 590, y, 20, INK2, align="right", en=g)
        s.zone(446, y, 164, 13.6, "", OFF, name=n + "Z")
    s.btn(450, 390, 156, 26, "", "", en=g, name="kMore")
    pager(s, g, "g")
    s.t(262, 450, 260, "Numbers are kills with that gun.", col=SUB, en=g + " coop_srHas")
    s.t(262, 450, 260, NOTYET, col=YELLOW, en=g + " !coop_srHas")


def gun_cfgs(G):
    for t in range(5):
        L = [g for g in G if g["tab"] == t]
        np = math.ceil(len(L) / GPER)
        v = "coop_srV==%d" % (20 + t)
        for p in range(np):
            c = Cfg("coop_sr/gt%d_%d" % (t, p))
            c.c("set coop_srV %d" % (20 + t))
            c.c("set coop_srSel 0")
            c.text("gPage", "Page %d of %d" % (p + 1, np), 92)
            for w, q in (("gPrev", (p - 1) % np), ("gNext", (p + 1) % np)):
                c.w(w, "stuffcommand", ex("gt%d_%d" % (t, q)))
                c.gate(w, v if np > 1 else OFF)
            pg = L[p * GPER:(p + 1) * GPER]
            for i in range(GPER):
                n = "g%d" % i
                if i >= len(pg):
                    c.off(*[n + a for a in "cTKOMZBG"] + ["%sb%d" % (n, a) for a in range(10)])
                    continue
                g = pg[i]
                K = "coop_srK%d" % G.index(g)
                rung = sorted(int(f[5]) for f in fins if f[4] == g["stat"])
                c.text(n + "T", g["name"], 224, True)
                c.w(n + "K", "linkcvar", K)
                assert W("%d kills, %d of %d finishes" % (rung[-1], len(rung), len(rung))) <= 224
                c.gate(n + "K", "%s %s>=1" % (v, K))
                c.gate(n + "O", "%s coop_srHas %s<1" % (v, K))
                for a in "cTZ":
                    c.gate(n + a, v)
                c.gate(n + "M", OFF)                   # shown at the end, one a frame
                c.gate(n + "B", v)
                for b in range(10):                    # the bar counts finishes, not kills
                    c.gate("%sb%d" % (n, b), "%s %s>=%d" % (v, K, rung[math.ceil(len(rung) * (b + 1) / 10.) - 1]))
                c.gate(n + "G", "%s %s>=%d" % (v, K, rung[-1]))
                c.w(n + "Z", "stuffcommand", "set coop_srSel %d; %s" % (i, ex("g_%s_a" % g["wid"])))
            c.c(ex("g_%s_a" % pg[0]["wid"]))
            for i, g in enumerate(pg):                 # the game loads a gun the first time it is drawn: one after the other, not six in one long stop
                c.c('set coop_srM%d "%s"' % (i, g["tik"]))
                c.c('set coop_srX%d "%s"' % (i, g["xf"]))
                c.gate("g%dM" % i, v)
                c.c("wait 1")
            c.done()
    gg = "coop_srV>=20 coop_srV<=24"
    for gi, g in enumerate(G):
        K = "coop_srK%d" % gi
        mine = [i for i, r in enumerate(rows) if r[4] == g["stat"]]
        ch = [i for i in mine if rows[i][0] not in versions]
        vs = [i for i in mine if rows[i][0] in versions]
        fl = sorted((f for f in fins if f[4] == g["stat"]), key=lambda f: int(f[5]))
        a = []
        if ch:
            a += [("h", "Challenges")] + [("c", rows[i][2], int(rows[i][5]), i) for i in sorted(ch, key=lambda i: int(rows[i][5]))]
        if vs:
            a += [("h", "Versions")] + [("c", reward_name(rows[i][6]), int(rows[i][5]), i) for i in sorted(vs, key=lambda i: int(rows[i][5]))]
        if not a:
            a = None
        pre = os.path.commonprefix([f[2] for f in fl])
        pre = pre[:pre.rfind(" ") + 1]
        b = [("h", "Finishes" if a else "Finishes (it has no challenges)")] + [("f", f[2][len(pre):].replace("101St", "101st"), int(f[5]), None) for f in fl]
        for mode, lines, cap, to in (("a", a, "Show all %d finishes" % len(fl), "b"), ("b", b, "Show its challenges", "a")):
            only = a is None                       # the finishes are all there is
            lines = lines or b
            assert len(lines) <= 22, (g["name"], len(lines))
            c = Cfg("coop_sr/g_%s_%s" % (g["wid"], mode))
            c.text("kT", g["name"], 158, True) if W(g["name"], True) <= 158 else c.text("kT", g["short"], 158, True)
            for j in range(22):
                n = "k%d" % j
                l = lines[j] if j < len(lines) else None
                c.text(n + "h", l[1] if l and l[0] == "h" else "", 158)
                c.text(n + "t", short(l[1], 149 - W(str(l[2]))) if l and l[0] != "h" else "", 137)
                c.text(n + "v", str(l[2]) if l and l[0] != "h" else "", 20)
                if l and l[0] != "h":
                    c.gate(n + "k", "%s %s>=%d" % (gg, K, l[2]) if l[0] == "f" else "%s coop_uiN%d>=%d" % (gg, l[3], l[2]))
                else:
                    c.gate(n + "k", OFF)
                if l and l[0] == "c":
                    c.w(n + "Z", "stuffcommand", show(l[3]))
                    c.gate(n + "Z", gg)
                else:
                    c.gate(n + "Z", OFF)
            c.text("kMore", cap, 150)
            c.gate("kMore", OFF if only else gg)
            c.w("kMore", "stuffcommand", ex("g_%s_%s" % (g["wid"], to)))
            c.done()


# ---- blueprints, daily orders, medals
BPTXT = ("Each blueprint and each of these four pays XP. They lie hidden in the missions. Everyone has to",
         "find their own. Every fifth blueprint flips a coin: heads is a random unlock you do not own yet.")


def bpview(s, BP):
    v = "coop_srV==3"
    header(s, v, "Blueprints")
    bp = idx["bp_60"]
    T = int(rows[bp][5])
    assert T == sum(t for _m, _n, t in BP), ("blueprints placed / asked for", sum(t for _m, _n, t in BP), T)
    N = "coop_uiN%d" % bp
    s.art("strip", 20, 54, 600, 34, v)
    s.t(32, 57, 60, "Found", big=True, en=v)
    s.linked(96, 57, 80, N, YELLOW, True, en="%s %s>=1" % (v, N), wide="%d/%d" % (T, T))
    s.t(96, 57, 80, "0/%d" % T, col=DIM, big=True, en="%s coop_srHas %s<1" % (v, N))
    s.t(330, 60, 278, NOTYET, col=YELLOW, align="right", en="%s !coop_srHas %s<1" % (v, N))
    s.bar(32, 77, 576, 6, False, v, N, T)
    # found some with an older version, the numbers per mission not sent yet
    s.t(330, 60, 278, "Counts per mission: from your next one on", col=SUB, align="right", en="%s !coop_srBHas %s>=1" % (v, N))
    assert len(BP) <= 30
    for i, (_m, nm, t) in enumerate(BP):
        x, y = 20 + (i // 15) * 302, 92 + (i % 15) * 15.8
        c = "coop_srB%d" % i
        s.fill(x, y, 298, 14.8, (0.08, 0.085, 0.06), v, .55)
        assert W(nm) + W("none found") <= 278, ("mission name meets the count", nm, W(nm))
        s.t(x + 6, y + 1, 224, nm, en=v)
        s.linked(x + 252, y + 1, 40, c, YELLOW, align="right", en="%s %s>=1 %s<%d" % (v, c, c, t), wide="8/8")
        s.linked(x + 252, y + 1, 40, c, OKG, align="right", en="%s %s>=%d" % (v, c, t), wide="8/8")
        for g in ("coop_srBHas", "!coop_srBHas coop_srHas %s<1" % N):   # the total stays a secret until the first find
            s.t(x + 232, y + 1, 60, "none found", col=DIM, align="right", en="%s %s %s<1" % (v, g, c))
    s.art("paper", 20, 334, 600, 94, v)
    s.t(34, 339, 200, "What they earn", col=INK, big=True, en=v)
    for q, i in enumerate(sorted((i for i, r in enumerate(rows) if r[4] == rows[bp][4]), key=lambda i: int(rows[i][5]))):
        r = rows[i]
        n = "coop_uiN%d" % i
        x, w = 34 + q * 134, 170 if q == 3 else 120
        s.t(x, 360, w - 50, r[2], col=INK, en=v)
        s.linked(x + w - 46, 360, 46, n, INK2, align="right", en="%s %s>=1" % (v, n), wide="112/112")
        s.t(x + w - 46, 360, 46, "0/%s" % r[5], col=INK2, align="right", en="%s coop_srHas %s<1" % (v, n))
        s.bar(x, 376, w, 6, True, v, n, int(r[5]))
        s.zone(x - 4, 357, w + 8, 28, show(i), v, name="bpc%d" % q)
        assert reward_name(r[6]) == "XP"
    for q, l in enumerate(BPTXT):
        s.t(34, 389 + q * 13, 572, l, col=INK2, en=v)


def dlyview(s):
    v = "coop_srV==4"
    header(s, v, "Orders of the day")
    has = v + " coop_dlyDay"
    s.linked(400, 25, 220, "coop_dlyR", YELLOW, align="right", en=has, wide="New orders at next deployment")
    s.t(20, 70, 500, "Your orders arrive with your next mission.", big=True, en=v + " !coop_dlyDay")
    k0 = lambda i: "textures/hud/coop_dly/o%d" % i
    one = lambda f: [(k0(i), f(d)) for i, d in enumerate(DLY)]
    box = [("textures/hud/coop_sr/box_done", TEX + "tick.tga"), ("textures/hud/coop_sr/box_empty", TEX + "none.tga")]
    fill = [("textures/hud/coop_bf%d" % i, TEX + "bar%d.tga" % i) for i in range(11)] + [("textures/hud/coop_bfd", TEX + "bard.tga")]
    for k in range(5):
        y, c = 54 + k * 62, "coop_dlyI%d" % k
        s.art("card", 20, y, 600, 59, has)
        s.icon("dK%d" % k, 32, y + 19, 18, 20, "", has, link="coop_dlyK%d" % k, strings=box)
        s.linked(60, y + 5, 330, c, CREAM, True, en=has, strings=one(lambda d: d[0]))
        s.linked(400, y + 8, 110, c, SUB, align="right", en=has, strings=one(lambda d: {1: "Co-op", 2: "Multiplayer", 0: "Any mode"}.get(d[3], "")))
        s.linked(520, y + 8, 88, c, YELLOW, align="right", en=has, strings=one(lambda d: "+%d XP" % d[2]))
        s.linked(60, y + 25, 548, c, SUB, en=has, strings=one(lambda d: d[1]))
        s.fill(60, y + 44, 426, 6, DARK, has)
        s.icon("dB%d" % k, 60, y + 44, 426, 6, "", has, link="coop_dlyB%d" % k, strings=fill)
        s.linked(492, y + 41, 116, "coop_dlyN%d" % k, CREAM, align="right", en=has, wide="Multiplayer only")
    y = 54 + 5 * 62
    s.art("strip", 20, y, 600, 50, has)
    s.icon("dK5", 32, y + 15, 18, 20, "", has, link="coop_dlyK5", strings=box)
    s.t(60, y + 6, 330, "Mentioned in Dispatches", big=True, en=has)
    s.t(520, y + 9, 88, "+1500 XP", col=YELLOW, align="right", en=has)
    s.t(60, y + 26, 440, "Clear every order you can do today", col=SUB, en=has)
    s.linked(526, y + 26, 82, "coop_dlyN5", CREAM, align="right", en=has, wide="5/5")
    s.t(20, 450, 120, "Orders completed", col=SUB, en=has)
    s.linked(142, 450, 60, "coop_dlyC", CREAM, en=has, wide="88888")
    s.t(230, 450, 250, "As of your last deployment", col=DIM, en=has)


def medview(s):
    v = "coop_srV==5"
    header(s, v, "Medals")
    s.linked(500, 25, 120, "coop_srCM", SUB, align="right", en=v + " coop_srCM>=1", wide="12 of 12")
    s.t(500, 25, 120, "0 of 12", col=SUB, align="right", en=v + " coop_srHas coop_srCM<1")
    for i, (_id, k, nm, desc) in enumerate(medals):
        x, y = 20 + (i % 3) * 202, 54 + (i // 3) * 95
        s.art("card", x, y, 196, 92, v)
        medal(s, i, x + 8, y + 10, 36, 72, v)
        for j, t in enumerate(wrap(nm, 140, n=2)):
            if t:
                s.t(x + 50, y + 7 + 13.5 * j, 140, t, col=YELLOW, en=v + " coop_uiM%d" % i)
                s.t(x + 50, y + 7 + 13.5 * j, 140, t, en=v + " !coop_uiM%d" % i)
        for j, t in enumerate(wrap(desc, 140, n=2)):
            if t:
                s.t(x + 50, y + 37 + 13.5 * j, 140, t, col=SUB, en=v)
        ci = [q for q, (a, _b) in enumerate(CATS) if a == k]
        s.t(x + 50, y + 70, 70, "Earned", col=OKG, en=v + " coop_uiM%d" % i)
        s.t(x + 50, y + 70, 70, "Not yet", col=DIM, en=v + " !coop_uiM%d" % i)
        cv, tot = ("coop_srC%d" % ci[0], len(bycat[k])) if ci else ("coop_srCA", len(rows))
        s.linked(x + 122, y + 70, 66, cv, SUB, align="right", en=v + " coop_srHas", wide="%d/%d" % (tot, tot))
        if ci:
            s.zone(x, y, 196, 92, ex("l_%s_0" % k), v, name="med2cat%d" % i)
    s.t(20, 450, 480, "Click a medal to see its challenges. Own disc missions do not count.", col=SUB, en=v)


# ------------------------------------------------------------------------------------------------ art
# (gen_debrief2.py lifts RIBBON_COLORS + draw_medal_icon out of this file by name: keep both as they are)
RIBBON_COLORS = {
    "rifles":(0x5a,0x6b,0x3a), "snipers":(0x35,0x45,0x28), "smgs":(0x6b,0x4a,0x24),
    "pistols":(0x4a,0x38,0x5a), "support_weapons":(0x5a,0x30,0x30), "vehicles":(0x30,0x38,0x50),
    "combat":(0x8a,0x28,0x24), "fireteam":(0x24,0x48,0x6a), "campaign":(0x6a,0x54,0x18),
    "discovery":(0x28,0x5a,0x54), "axis":(0x48,0x28,0x28), "all":(0x8a,0x66,0x18),
}

def draw_medal_icon(cat, size=200):
    S=3; W=size*S
    im=Image.new("RGBA",(W,W),(0,0,0,0)); d=ImageDraw.Draw(im)
    ribbon=RIBBON_COLORS.get(cat,(0x50,0x50,0x50))
    cx=W//2
    d.polygon([(cx-26*S,4*S),(cx+26*S,4*S),(cx+19*S,58*S),(cx,47*S),(cx-19*S,58*S)], fill=ribbon+(255,))
    d.polygon([(cx-26*S,4*S),(cx+26*S,4*S),(cx+19*S,58*S),(cx,47*S),(cx-19*S,58*S)], outline=(0,0,0,190), width=S)
    # a thin lighter stripe down the ribbon center for a touch of pattern
    d.polygon([(cx-4*S,4*S),(cx+4*S,4*S),(cx+3*S,50*S),(cx-3*S,50*S)], fill=lerp(ribbon,(255,255,255),0.35)+(255,))
    r=50*S; my=120*S
    gold = cat=="all"
    top,mid,bot=((0xF5,0xE0,0x90),(0xD4,0xA6,0x3C),(0x8a,0x5f,0x1a)) if gold else ((0xC8,0xB4,0x8c),(0x9c,0x82,0x54),(0x5a,0x46,0x28))
    for yy in range(-r,r):
        t=(yy+r)/(2*r)
        c=lerp(top,mid,t/0.5) if t<0.5 else lerp(mid,bot,(t-0.5)/0.5)
        w=int((r*r-yy*yy)**0.5) if abs(yy)<r else 0
        if w>0: d.line([(cx-w,my+yy),(cx+w,my+yy)],fill=c+(255,))
    d.ellipse([cx-r,my-r,cx+r,my+r],outline=(0x2a,0x1e,0x0c,255),width=int(3.5*S))
    pts=[]
    for k in range(10):
        ang=-math.pi/2+k*math.pi/5
        rr=r*0.62 if k%2==0 else r*0.26
        pts.append((cx+rr*math.cos(ang), my+rr*math.sin(ang)))
    d.polygon(pts, fill=(0x2a,0x1e,0x0c,225))
    return im.resize((size,size),Image.LANCZOS)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))


def draw_medal(cat):
    from PIL import Image, ImageDraw
    S = 6
    im = Image.new("RGBA", (200 * S, 200 * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rb, cx = RIBBON_COLORS[cat], 100 * S
    p = [(cx - 26 * S, 4 * S), (cx + 26 * S, 4 * S), (cx + 19 * S, 58 * S), (cx, 47 * S), (cx - 19 * S, 58 * S)]
    d.polygon(p, fill=lerp(rb, (255, 255, 255), .18) + (255,))
    d.polygon(p, outline=(0, 0, 0, 190), width=S)
    d.polygon([(cx - 4 * S, 4 * S), (cx + 4 * S, 4 * S), (cx + 3 * S, 50 * S), (cx - 3 * S, 50 * S)], fill=lerp(rb, (255, 255, 255), .5) + (255,))
    r, my = 50 * S, 120 * S
    top, mid, bot = ((0xF5, 0xE0, 0x90), (0xD4, 0xA6, 0x3C), (0x8a, 0x5f, 0x1a)) if cat == "all" else ((0xD8, 0xC4, 0x9c), (0xAc, 0x92, 0x64), (0x6a, 0x56, 0x38))
    for yy in range(-r, r):
        t = (yy + r) / (2. * r)
        w = int((r * r - yy * yy) ** .5)
        d.line([(cx - w, my + yy), (cx + w, my + yy)], fill=(lerp(top, mid, t * 2) if t < .5 else lerp(mid, bot, t * 2 - 1)) + (255,))
    d.ellipse([cx - r, my - r, cx + r, my + r], outline=(0x2a, 0x1e, 0x0c, 255), width=int(3.5 * S))
    d.polygon([(cx + r * (.62 if k % 2 == 0 else .26) * math.cos(-math.pi / 2 + k * math.pi / 5), my + r * (.62 if k % 2 == 0 else .26) * math.sin(-math.pi / 2 + k * math.pi / 5)) for k in range(10)],
              fill=(0x2a, 0x1e, 0x0c, 235))
    return im.crop((44 * S, 0, 156 * S, 174 * S))


def art_files():
    """{name: bytes} of the record's own pak"""
    import tempfile
    from PIL import Image, ImageDraw
    import gen_bench_art as ga
    tmp = tempfile.mkdtemp(prefix="srec_")
    ga.OUT = tmp
    ga.build({a for a in gu.ART})
    os.remove(os.path.join(tmp, "shadow.tga"))
    os.remove(os.path.join(tmp, "lock.tga"))

    def dark(im, f, a=1.0):                     # as gen_bench_art.GAMMA: the game brightens menu pictures
        q = im.split()
        return Image.merge("RGBA", [b.point(lambda v: int(round(255 * (v / 255. * f) ** ga.GAMMA))) for b in q[:3]] + [q[3].point(lambda v: int(v * a))])

    def sv(n, im):
        im.save(os.path.join(tmp, n))
    for i, m in enumerate(medals):              # shown 1:2 in units = 3 : 4.5 pixels at 1080p, the picture's own shape kept inside
        im = draw_medal(m[1])
        W0, H0 = 128, 192
        k = min(W0 / float(im.width), H0 / float(im.height))
        im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
        c = Image.new("RGBA", (W0, H0), (0, 0, 0, 0))
        c.paste(im, ((W0 - im.width) // 2, (H0 - im.height) // 2))
        sv("med%d.tga" % i, dark(c, 1.0))
        g = c.convert("L")
        sv("med%dd.tga" % i, dark(Image.merge("RGBA", [Image.blend(g, b, .25) for b in c.split()[:3]] + [c.split()[3]]), .5, .8))

    def draw(n, w, h, f):
        l = Image.new("RGBA", (w * 6, h * 6), (0, 0, 0, 0))
        f(ImageDraw.Draw(l), w * 6 / 100., h * 6 / 100.)
        sv(n, l.resize((w, h), Image.LANCZOS))
    to = lambda c: tuple(int(round(255 * v ** ga.GAMMA)) for v in c) + (255,)
    for n, col in (("tick.tga", OKG), ("tickink.tga", GREEN)):
        draw(n, 64, 64, lambda d, x, y: d.line([(14 * x, 54 * y), (40 * x, 80 * y), (86 * x, 20 * y)], fill=to(col), width=int(15 * x), joint="curve"))
    for n, col in (("pin.tga", YELLOW), ("pinoff.tga", (.52, .50, .40))):
        def f(d, x, y):
            d.ellipse([20 * x, 6 * y, 80 * x, 62 * y], fill=to(col))
            d.polygon([(42 * x, 58 * y), (58 * x, 58 * y), (50 * x, 98 * y)], fill=to(col))
            if n == "pinoff.tga":
                d.ellipse([33 * x, 18 * y, 67 * x, 50 * y], fill=to((.14, .15, .11)))
        draw(n, 64, 68, f)
    Image.new("RGBA", (4, 4), (0, 0, 0, 0)).save(os.path.join(tmp, "none.tga"))
    for i in range(11):
        for n, col in (("xp%d.tga", GREEN), ("bar%d.tga", YELLOW)):
            im = Image.new("RGBA", (320, 8), (0, 0, 0, 0))
            if i:
                ImageDraw.Draw(im).rectangle([0, 0, 32 * i - 1, 7], fill=to(col))
            sv(n % i, im)
    im = Image.new("RGBA", (320, 8), to(OKG))
    sv("bard.tga", im)
    r = {f: open(os.path.join(tmp, f), "rb").read() for f in sorted(os.listdir(tmp))}
    shutil.rmtree(tmp)
    return r


def art_stamp():
    import gen_bench_art as ga
    s = "".join(io.open(p, encoding="utf-8").read().replace("\r\n", "\n") for p in (os.path.abspath(ga.__file__),))
    me = io.open(os.path.abspath(__file__), encoding="utf-8").read().replace("\r\n", "\n")
    me = me[me.index("# ---" + "-" * 93 + " art"):me.index("def art_stamp")]
    return hashlib.sha256((s + me + repr(sorted(gu.ART))).encode()).hexdigest()


# ------------------------------------------------------------------------------------------------ build
def out_files():
    G = gun_table()
    assert {g["stat"] for g in G} == {f[4] for f in fins}, "a gun without a page"
    BP = bp_table()
    s = S("coop_sr", "popmenu 0", "SERVICE RECORD")
    home(s)
    listview(s)
    gunview(s)
    bpview(s, BP)
    dlyview(s)
    medview(s)
    done_btn(s)
    list_cfgs()
    gun_cfgs(G)
    # home: the five pinned rows. The engine's coop_srpin <k> runs p<row>.cfg for the challenge in slot k; that fills the slot whose widgets
    # are called "hc.." at that moment. Never aliases here: the engine archives every alias and has no way to remove one
    parts = ["Z", "T", "N", "O", "B", "G"] + ["b%d" % i for i in range(10)]
    c = Cfg("coop_sr/home")
    c.c("set coop_srV 0")
    for i in range(len(medals)):
        c.gate("mdN%d" % i, OFF)
    # commands come before variables: the variable is only ever written by an older game program that has no coop_srpin command, and keeps
    # that program from sending the unknown line to the server
    c.c("set coop_srpin 0")
    for k in range(5):
        for a in parts:
            c.gate("h%d%s" % (k, a), OFF)
            c.w("h%d%s" % (k, a), "name", "hc%s" % a)
        c.c("coop_srpin %d" % (k + 1))
        for a in parts:
            c.w("hc%s" % a, "name", "h%d%s" % (k, a))
    c.done()
    v = "coop_srV==0"
    for i, r in enumerate(rows):
        assert re.match(r"^[a-z0-9]+_?\w*$", r[0], re.I) and len(r[0]) < 32, r[0]
        N, T = "coop_uiN%d" % i, int(r[5])
        c = Cfg("coop_sr/p%d" % i)
        c.text("hcT", short(r[2], 166), 166)
        c.gate("hcT", v)
        c.w("hcN", "linkcvar", N)
        c.gate("hcN", "%s %s>=1" % (v, N))
        c.text("hcO", "0/%d" % T, 56)
        c.gate("hcO", "%s coop_srHas %s<1" % (v, N))
        c.bar("hc", v, N, T)
        c.w("hcZ", "stuffcommand", show(i))
        c.gate("hcZ", v)
        c.done()
    for n, last in (("coop_sr_open", ex("home")), ("coop_sr_opend", "set coop_srV 4")):
        c = Cfg(n)
        # [bug-15095] coop_srsync empties every row when coop_srGenSeen is not this list's number, and only this menu and a mission wrote it: a
        # player who had not opened the record since the list last grew lost his good rows at the first look. seen.cfg writes the number first when
        # the rows prove to be this list's; rows of an older list are still emptied here (no number is better than another challenge's number).
        for q in ("exec ui/coop_sr_cids.cfg", "exec ui/coop_sr/seen.cfg", "exec ui/coop_sr/retire.cfg", "coop_srsync", "set coop_srSel 0", "set coop_pinResult 0", "set coop_srV 0", "pushmenu coop_sr", ex("home"), last):
            c.c(q)
        c.done()
    c = Cfg("coop_sr/retire")                    # the old menu's cvars leave the players' configs
    for i in range(len(rows)):
        c.c("unset coop_uiB%d" % i)
    for i in range(40):
        c.c("unset coop_srP%d" % i)
    for i in range(12):
        c.c("unset coop_uiML%d" % i)
    c.c("unset coop_srMedals")
    c.c("unset coop_srDaily")
    c.done()
    c = Cfg("coop_sr_pinclear")                  # challenges.scr execs it at load and then pushes the real marks
    for i in range(len(rows)):
        c.c("seta coop_uiP%d 0" % i)
    for i in range(12):
        c.c("seta coop_uiM%d 0" % i)
    c.done()
    c = Cfg("coop_sr_pinreset")
    # [bug-14999] -1 is no row and no id: the game counts it as no pin and drops it at the next click, the server reads it as "emptied
    # on purpose" (challenges.scr::chal_pin_importUserinfo). Five empty slots alone also mean a player who never pinned here.
    c.c("seta coop_pin1 -1")
    for k in range(2, 6):
        c.c('seta coop_pin%d ""' % k)
    for i in range(len(rows)):
        c.c("seta coop_uiP%d 0" % i)
    c.c('seta coop_pinCount "0/5"')
    c.done()
    # the row list and its generation (see the head of this file)
    cids = [r[0] for r in rows]
    gen = "%08x" % (zlib.crc32("|".join(cids).encode()) & 0xffffffff)
    p = os.path.join(MOD, "ui", "coop_sr_cids.cfg")
    if os.path.isfile(p):
        t = rd("ui/coop_sr_cids.cfg")
        old = [b for _a, b in sorted((int(a), b) for a, b in re.findall(r"^set coop_srCid(\d+) (\S+)", t, re.M))]
        og = re.search(r"^set coop_srGen (\S+)", t, re.M)
        if og and old and cids[:len(old)] == old:
            gen = og.group(1)
        else:
            print("WARNING: challenge rows were moved or removed: every player's saved numbers go blank until the next mission. New rows belong at the END.")
    c = Cfg("coop_sr_cids")
    c.c("set coop_srGen " + gen)
    for i, r in enumerate(cids):
        c.c("set coop_srCid%d %s" % (i, r))
    c.done()
    # [bug-14987] challenges.scr execs listcheck before the first row it sends on a map. Lines of a cfg the SERVER execs pass the game's
    # command filter, which drops coop_srsync, so the comparison is made of set/vstr/exec alone: the archived coop_srLst<list number>
    # exists once a player's config was emptied for this row list; without it listwipe runs, and the fresh rows come after it.
    c = Cfg("coop_sr/listcheck")
    c.c("set coop_srLstDo exec ui/coop_sr/listwipe.cfg")
    c.c("vstr coop_srLst" + gen)
    c.c("vstr coop_srLstDo")
    c.c("seta coop_srGenSeen " + gen)            # the menu's own check finds nothing to empty from here on
    c.done()
    # [bug-15095] coop_srGenSeen says which list the player last LOOKED at, not which list his rows were sent for (servers before v1.10.122 never
    # wrote it). The rows say it themselves: a server sends all of them in order, so the last row of list 7362d23c is only filled when every
    # row was sent for it, and no older list was that long. A gate cannot tell "0/1" from empty, but vstr runs the value as a command: an alias of that name
    # writes the number, an empty row does nothing. The aliases are blanked again (the game saves them and has no unalias).
    c = Cfg("coop_sr/seen")
    if gen == "7362d23c":                        # a later list number is only ever written together with coop_srLst<number> (listcheck)
        last = 488
        assert cids[last] == "cc_fl31_market_garden" and int(rows[last][5]) == 1
        for a in ("0/1", "1/1"):
            c.c("alias %s seta coop_srGenSeen %s" % (a, gen))
        c.c("vstr coop_uiN%d" % last)
        for a in ("0/1", "1/1"):
            c.c("alias " + a)
    c.done()
    c = Cfg("coop_sr/listok")
    c.c("set coop_srLstDo 0")
    c.done()
    c = Cfg("coop_sr/listwipe")
    for i in range(len(rows)):
        c.c('seta coop_uiN%d ""' % i)
        c.c("seta coop_uiD%d 0" % i)
    c.c("seta coop_srLst%s set coop_srLstDo exec ui/coop_sr/listok.cfg" % gen)
    c.done()
    st = ["//GENERATED by docs/tools/gen_service_record.py - the Service Record's tables + deployed-truth stamp. DO NOT EDIT.", "main:{",
          "	level.coop_srRowsBaked = %d" % len(rows), '	level.coop_srGenBaked = "%s"' % gen, "	level.coop_srCatN = %d" % len(CATS)]
    st += ['	level.coop_srCatIdx["%s"] = %d' % (k, i) for i, (k, _n) in enumerate(CATS)]
    st += ["	level.coop_srGunN = %d" % len(G)] + ['	level.coop_srGunStat[%d] = "%s"' % (i, g["stat"]) for i, g in enumerate(G)]
    st += ["	level.coop_srBpN = %d" % len(BP)]
    for i, (m, _n, t) in enumerate(BP):
        st += ['	level.coop_srBpMap[%d] = "%s"' % (i, m), "	level.coop_srBpTot[%d] = %d" % (i, t)]
    st += ["}end", ""]
    urc = s.out()
    ws = set(re.findall(r'^name "([^"]+)"', urc, re.M)) | {"hc" + a for a in parts}
    miss = {w for w, _e in Cfg.used} - ws
    assert not miss, ("cfgs write to widgets that are not there", sorted(miss)[:5])
    f = {"ui/%s.cfg" % k: t for k, t in Cfg.files.items()}
    f["ui/coop_sr.urc"] = urc
    f["coop_mod/gen_sr_stamp.scr"] = NL.join(st)
    for k, t in f.items():
        t.encode("ascii")
    return f, G, BP


def main(a):
    f, G, BP = out_files()
    pk = os.path.join(MOD, PAK)
    if "check" in a:
        bad = [k for k, t in f.items() if not os.path.isfile(os.path.join(MOD, k)) or rd(k) != t]
        ok = os.path.isfile(pk)
        if ok:
            with zipfile.ZipFile(pk) as z:
                ok = z.comment.decode() == art_stamp()
        print("service record: %d files, %d stale%s; art %s" % (len(f), len(bad), " " + str(bad[:3]) if bad else "", "up to date" if ok else "STALE"))
        return 1 if bad or not ok else 0
    d = os.path.join(MOD, "ui", "coop_sr")
    os.makedirs(d, exist_ok=True)
    keep = {os.path.basename(k) for k in f if k.startswith("ui/coop_sr/")}
    for x in os.listdir(d):
        if x not in keep and x.endswith(".cfg"):
            os.remove(os.path.join(d, x))
    for x in os.listdir(os.path.join(MOD, "ui")):
        if re.match(r"coop_sr_pg(\d+|m|d)\.cfg$", x):
            os.remove(os.path.join(MOD, "ui", x))
    for k, t in f.items():
        p = os.path.join(MOD, k)
        if os.path.isfile(p) and rd(k) == t:
            continue
        io.open(p, "w", encoding="ascii", newline="").write(t)
    st = art_stamp()
    old = None
    if os.path.isfile(pk):
        with zipfile.ZipFile(pk) as z:
            old = z.comment.decode()
    if old != st:
        A = art_files()
        with zipfile.ZipFile(pk, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            z.comment = st.encode()
            for n, b in A.items():
                zi = zipfile.ZipInfo(TEX + n, (2026, 12, 27, 0, 0, 0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(zi, b)
        print("art: %d pictures, %.1f MB" % (len(A), os.path.getsize(pk) / 1e6))
    print("service record: %d challenges, %d guns, %d finishes, %d missions with %d blueprints, %d files, %d widgets, menu %d KB"
          % (len(rows), len(G), len(fins), len(BP), sum(b[2] for b in BP), len(f), f["ui/coop_sr.urc"].count("\nresource\n"), len(f["ui/coop_sr.urc"]) // 1024))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
