// [smoke&fire Phase 2] Hell Let Loose-style blasts - procedural sprites (docs/proposals/smokefire_2026-11-24/tools/gen_p2_tex.py).
// Staged layer pak_p2: built only with gen_fx_pak.py --layer p1 --layer p2 (PLAN.md Phase 2 design P2-A). gl2 only.

// white-hot blast core, 4 frames over ~0.12 s (one-shot), additive with the particle's alpha (D6 recipe)
cfx2_flash
{
	qer_hzmSoftEdge 16
	cull none
	spriteGen parallel_oriented
	spritescale 1
	{
		animMapOnce 32 textures/coop_fx/fx2/flash001.png textures/coop_fx/fx2/flash002.png textures/coop_fx/fx2/flash003.png textures/coop_fx/fx2/flash004.png
		blendFunc GL_SRC_ALPHA GL_ONE
		rgbGen vertex
		alphaGen vertex
	}
}

// ground shockwave / dust ring: lies flat with the tik's `angles 90 0 0` (retail bh_water_ring recipe); a short soft edge
// so the ground does not swallow it (the tik lifts it 10 u)
cfx2_ring
{
	qer_hzmSoftEdge 4
	cull none
	spriteGen oriented
	spritescale 0.5
	{
		clampmap textures/coop_fx/fx2/ring.png
		blendfunc blend
		rgbGen vertex
		alphaGen vertex
	}
}

// spark / hot fragment streak, drawn along its velocity with the tik's `alignstretch`
cfx2_streak
{
	cull none
	spriteGen parallel_oriented
	{
		clampmap textures/coop_fx/fx2/streak.png
		blendFunc GL_SRC_ALPHA GL_ONE
		rgbGen vertex
		alphaGen vertex
	}
}

// the wreck's sprite column under a new name, marked as the look the volumetric column replaces (VOLUMETRIC.md section 3):
// hidden only in views where the volume ran; drawn with the volume off, in scopes and reflections (= cfx_puff, byte for byte)
cfx2_wreckcol_alt
{
	qer_hzmVolSmokeAlt
	cull none
	spriteGen parallel_oriented
	{
		animMap 5 textures/coop_fx/fx/puff001.tga textures/coop_fx/fx/puff002.tga textures/coop_fx/fx/puff003.tga textures/coop_fx/fx/puff004.tga textures/coop_fx/fx/puff005.tga textures/coop_fx/fx/puff006.tga textures/coop_fx/fx/puff007.tga textures/coop_fx/fx/puff008.tga textures/coop_fx/fx/puff009.tga textures/coop_fx/fx/puff010.tga textures/coop_fx/fx/puff011.tga textures/coop_fx/fx/puff012.tga textures/coop_fx/fx/puff013.tga textures/coop_fx/fx/puff014.tga textures/coop_fx/fx/puff015.tga textures/coop_fx/fx/puff016.tga
		blendfunc blend
		rgbGen vertex
		alphaGen vertex
	}
}

// the wreck's volumetric column marker (invisible stage; gl2 r_hzmVolSmoke draws the volume). Tested values, VOLUMETRIC.md
// section 16: kind 0 column, radius 140, height 1150, density 0.05, rise 80
hzm_volsmoke_wreck2
{
	qer_hzmVolSmoke 0 140 1150 0.05 80
	cull none
	spriteGen parallel_oriented
	{
		map textures/coop_fx/fx2/flash004.png
		blendFunc GL_ZERO GL_ONE
	}
}
