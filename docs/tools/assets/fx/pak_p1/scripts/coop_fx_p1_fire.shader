// [smoke&fire 6b] living fire smoke bank marker (invisible stage; read by the volsmoke-eng gl2 pass via
// qer_hzmVolSmoke kind radius height density rise buildup). Kind 1 = flat bank: a grown fire's low smoke.

hzm_volsmoke_fs
{
	qer_hzmVolSmoke 1 300 240 0.012 12 16
	cull none
	spriteGen parallel_oriented
	{
		map textures/coop_fx/fx/billow001.png
		blendFunc GL_ZERO GL_ONE
	}
}
