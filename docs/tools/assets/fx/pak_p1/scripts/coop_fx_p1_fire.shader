// [smoke&fire 6b] living fire (coop_mod/firespread.scr). Volsmoke-eng 7883211a (VOLUMETRIC.md 17):
//   qer_hzmVolSmoke 3 <base radius> <plume length> <density> <rise u/s> <build-up s> - kind 3 = FIRE SMOKE, a dark plume
//   rising from the fire and leaning downwind (coop_wind). Tested values (volsmoke agent): 3 150 650 0.03 45 10.
// hzm_volsmoke_fs_m: the medium stage's smaller plume (3 90 380 0.025 35 8, scaled from the tested large values).
// hzm_volsmoke_fs: outdoor + indoor marker (indoors the engine caps it under the roof; the script spawns the
// long-life tik coop_fs_smoke_in there). cfx_puff_alt: coop_fire_l's sprite smoke, hidden in a view where a volume ran
// (qer_hzmVolSmokeAlt) - only the firespread copies coop_fs_fire_m/l.tik use it, so the map / cinematic fires keep theirs.

hzm_volsmoke_fs
{
	qer_hzmVolSmoke 3 150 650 0.03 45 10
	cull none
	spriteGen parallel_oriented
	{
		map textures/coop_fx/fx/billow001.png
		blendFunc GL_ZERO GL_ONE
	}
}

hzm_volsmoke_fs_m
{
	qer_hzmVolSmoke 3 90 380 0.025 35 8
	cull none
	spriteGen parallel_oriented
	{
		map textures/coop_fx/fx/billow001.png
		blendFunc GL_ZERO GL_ONE
	}
}

cfx_puff_alt
{
	qer_hzmVolSmokeAlt
	qer_hzmSoftEdge 26	// = cfx_puff's (the gen_fx_pak.py softedge sweep only sees shipped names)
	cull none
	spriteGen parallel_oriented
	{
		animMap 5 textures/coop_fx/fx/puff001.tga textures/coop_fx/fx/puff002.tga textures/coop_fx/fx/puff003.tga textures/coop_fx/fx/puff004.tga textures/coop_fx/fx/puff005.tga textures/coop_fx/fx/puff006.tga textures/coop_fx/fx/puff007.tga textures/coop_fx/fx/puff008.tga textures/coop_fx/fx/puff009.tga textures/coop_fx/fx/puff010.tga textures/coop_fx/fx/puff011.tga textures/coop_fx/fx/puff012.tga textures/coop_fx/fx/puff013.tga textures/coop_fx/fx/puff014.tga textures/coop_fx/fx/puff015.tga textures/coop_fx/fx/puff016.tga
		blendfunc blend
		rgbGen vertex
		alphaGen vertex
	}
}
