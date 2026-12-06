"""eafull r9 (EA FIDELITY C334): cgame drives the converted Panzer's wheel clips and tread scroll by the distance driven"""
P = r"H:\hzm_work\eafull\eng\code\cgame\cg_modelanim.c"
s = open(P, encoding="latin-1", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
s = s.replace("\r\n", "\n")
FN = r'''/*
 * [eafull r9 2026-12-06] (EA FIDELITY C334) the Dying Breath Panzer's running gear. The disc tank turns its 16 road
 * wheels and 4 sprockets and scrolls its tread loops by the distance it drives (its sheet's treadWheel / tread joints,
 * TREAD_LEFTShape / RIGHTShape scroll 1.35). The converter (eaprops._build_panzer) puts each wheel on its own rotation
 * bone with one-turn clips "ea_wheels_<n>" (one per wheel radius; 33 frames, 0..360 deg; length = circumference / 100
 * units) and gives the tread loops a tcMod scroll shader in the same clock. Here, per frame, the hull's signed distance
 * along its own forward axis (lerped origin) sets those clips' times (free top frameInfo slots) and the entity's
 * shaderTime (the renderers scroll entity shaders on floatTime - shaderTime), so both follow the ground covered, not the
 * clock: a standing tank's gear and treads stand still. Only on coop_ea_ maps; coop_eaTreads 0 = off (treads frozen).
 */
#define EA_TREAD_SLOTS 8
#define EA_TREAD_CLIPS 4
static struct {
    int      num;
    int      seen;
    dtiki_t *tiki;
    vec3_t   org;
    double   dist;
} s_eaTread[EA_TREAD_SLOTS];

static void CG_EaTankTreads(centity_t *cent, refEntity_t *model)
{
    static cvar_t  *on;
    static dtiki_t *lastTiki;
    static int      clip[EA_TREAD_CLIPS], nclip;
    int             i, k, slot, free_;
    vec3_t          d;

    if (!model->tiki || !cgs.mapname[0] || !strstr(cgs.mapname, "coop_ea_")) {
        return;
    }
    if (model->tiki != lastTiki) {
        lastTiki = model->tiki;
        nclip    = 0;
        for (k = 0; k < EA_TREAD_CLIPS; k++) {
            int a = cgi.Anim_NumForName(model->tiki, va("ea_wheels_%d", k));
            if (a >= 0) {
                clip[nclip++] = a;
            }
        }
    }
    if (!nclip) {
        return;
    }
    if (!on) {
        on = cgi.Cvar_Get("coop_eaTreads", "1", 0);
    }
    if (!on->integer) {
        model->shaderTime = cg.time / 1000.0; // the tread scroll stands still
        return;
    }

    slot = -1;
    free_ = -1;
    for (i = 0; i < EA_TREAD_SLOTS; i++) {
        if (s_eaTread[i].num == cent->currentState.number && s_eaTread[i].tiki == model->tiki
            && cg.time >= s_eaTread[i].seen && cg.time - s_eaTread[i].seen < 1000) {
            slot = i;
            break;
        }
        if (free_ < 0 || s_eaTread[i].seen < s_eaTread[free_].seen) {
            free_ = i;
        }
    }
    if (slot < 0) {
        slot                     = free_;
        s_eaTread[slot].num      = cent->currentState.number;
        s_eaTread[slot].tiki     = model->tiki;
        s_eaTread[slot].dist     = 0;
        VectorCopy(model->origin, s_eaTread[slot].org);
    }
    VectorSubtract(model->origin, s_eaTread[slot].org, d);
    if (VectorLength(d) < 256.0f) {
        s_eaTread[slot].dist += DotProduct(d, model->axis[0]);
    }
    VectorCopy(model->origin, s_eaTread[slot].org);
    s_eaTread[slot].seen = cg.time;

    // the clock both the wheel clips and the tread shader run on: distance / 100 units
    {
        double t = s_eaTread[slot].dist / 100.0;
        int    fi = MAX_FRAMEINFOS - 1;

        for (k = 0; k < nclip; k++) {
            int    nf  = cgi.Anim_NumFrames(model->tiki, clip[k]);
            double per = (nf - 1) * cgi.Anim_Frametime(model->tiki, clip[k]);
            double ct;

            if (nf < 2 || per <= 0) {
                continue;
            }
            while (fi >= 0 && model->frameInfo[fi].weight) {
                fi--;
            }
            if (fi < 0) {
                break;
            }
            ct = fmod(t, per);
            if (ct < 0) {
                ct += per;
            }
            model->frameInfo[fi].index  = clip[k];
            model->frameInfo[fi].time   = (float)ct;
            model->frameInfo[fi].weight = 1.0f;
            fi--;
        }
        model->shaderTime = cg.time / 1000.0 - fmod(t, 1000.0);
    }
}

void CG_ModelAnim(centity_t *cent, qboolean bDoShaderTime)
'''
a = "void CG_ModelAnim(centity_t *cent, qboolean bDoShaderTime)\n{\n    entityState_t *s1;"
assert s.count(a) == 1
s = s.replace(a, FN + "{\n    entityState_t *s1;")
a = "        CG_HZM_AircraftView(cent, &model); // HZM coop [aircraft 2026-10-05] fog see-through, debug log\n"
assert s.count(a) == 1
s = s.replace(a, "        CG_EaTankTreads(cent, &model); // [eafull r9] (EA FIDELITY C334) Panzer wheels / treads by distance\n" + a)
open(P, "w", encoding="latin-1", newline="").write(s.replace("\n", nl))
print("ok")
