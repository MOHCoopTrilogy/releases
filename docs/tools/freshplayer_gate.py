r"""Release gate [bug-14058]: a new player in his first minutes.  v1.10.113 closed when a severed head reached the client before its model name.
  python -I freshplayer_gate.py <folder> <port> <opengl1|opengl2> <both|promo|flood|heads> <runs>
<folder>: programs, dlls and paks\\ (release paks). One muted client on the second screen; take the heavy lock first.
both = empty profile, ten heads destroyed twice (the first promotion comes with it); promo = empty profile, forty men killed in the body;
flood = heads with 700 commands queued for the player just before; heads = the same men with a saved profile (env FP_SAVED = a coop_mod folder)."""
import sys,os,shutil,glob,time,re,zipfile
R,port,ren,sc,runs=os.path.abspath(sys.argv[1]),int(sys.argv[2]),sys.argv[3],sys.argv[4],int(sys.argv[5]); n=os.path.basename(R); sys.argv=["x"]
D=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[D,D+r"\byoaudit"]; os.environ["ALSOFT_DRIVERS"]="null"
import frametime_gate as g, byoclient as b
MT=R+r"\home\maintt"; SAVED=os.environ.get("FP_SAVED","")
S=g.SCR; i=S.index("	for( local.i = 1; local.i <= 10; local.i++ ){"); j=S.index("clean:{")
SCR=S[:i]+"""	wait 1
	while( 1 ){
		wait 0.25
		if( getcvar( "h_do" ) == "" ){ continue }
		local.w = getcvar "h_do"
		setcvar "h_do" ""
		$ftman remove
		wait 0.5
		for( local.i = 1; local.i <= 10; local.i++ ){
			local.a = spawn models/human/german_wehrmact_soldier.tik
			local.a.origin = local.p.origin + ( vector_scale local.f 95 ) + ( vector_scale local.l ( ( local.i - 5.5 ) * 17 ) )
			local.a.angles = ( 0 ( local.p.viewangles[1] + 180 ) 0 )
			local.a.targetname = "ftman"
			local.a.enableEnemy = 0
			local.a.fixedleash = 1
			local.a.leash = 0
			local.a physics_off
			local.a ai_off
			if( local.w != "body" ){ local.a.health = 90000 }
			local.m[local.i] = local.a
		}
		wait 1.5
		if( local.w == "flood" ){ for( local.k = 1; local.k <= 700; local.k++ ){ local.p stufftext ( "set h_f" + ( local.k % 20 ) + " " + local.k ) } }
		local.n = 16
		if( local.w == "body" ){ local.n = 1 }
		for( local.k = 1; local.k <= local.n; local.k++ ){
			for( local.i = 1; local.i <= 10; local.i++ ){
				local.a = local.m[local.i]
				if( local.a == NULL ){ continue }
				if( local.w == "body" ){
					local.h = local.a gettagposition "Bip01 Pelvis"
					local.a damage local.p 900 local.p local.h local.f ( vector_scale local.f -1 ) 0 0 9 0
					continue
				}
				local.h = local.a gettagposition "Bip01 Head"
				local.s = ( ( local.k - 1 ) % 3 ) - 1
				if( isAlive local.a ){ local.a.health = 90000 }
				local.a damage local.p 40 local.p ( local.h + ( vector_scale local.l ( local.s * 3 ) ) + ( vector_scale local.f -4 ) ) local.f ( vector_scale local.f -1 ) 0 0 9 0
			}
			wait 0.1
		}
		wait 5
		println ( "^~^~^ HUNT done " + local.w )
	}
}end
"""+S[j:]
def run(k):
    for d in ("coop_mod","coop_freeze","hzm_preload"): shutil.rmtree(os.path.join(MT,d),ignore_errors=True)
    for f in glob.glob(MT+r"\configs\*")+glob.glob(MT+r"\*.pk3"): os.remove(f)
    if sc in("heads",): shutil.copytree(SAVED,MT+r"\coop_mod",dirs_exist_ok=True)
    for f in os.listdir(R+r"\paks"): os.link(R+"\\paks\\"+f,MT+"\\"+f)
    z=zipfile.ZipFile(R+r"\paks\zzzzzz_co-op_hzm_mod_code.pk3"); m=z.read("maps/%s.scr"%g.MAP); i=m.index(b"\n",m.index(b"waitthread coop_mod/main.scr::main"))+1
    with zipfile.ZipFile(MT+"\\"+g.PAK,"w") as z: z.writestr("maps/%s.scr"%g.MAP,m[:i]+b"thread dztest/ft.scr::main\r\n"+m[i:]); z.writestr("dztest/ft.scr",SCR)
    res="clean"
    try:
        with b.Client(g.MAP,folder=R,port=port,w=640,h=360,name="ft",cfg=["set com_maxfps 60","seta coop_gore 2","set coop_dynWeather 0",'bind F9 "+attackprimary"',"set coop_limbNeck 0"],renderer=ren) as c:
            pr=c.c.proc; assert c.wait(r"Detected Coop for ft",420),"no player"
            time.sleep(6); c.c.post_key(0x78,200); time.sleep(9)
            for w in {"both":["heads","heads"],"heads":["heads","heads"],"promo":["body"]*4,"flood":["flood"]}[sc]:
                q=b.log_size(c.log); c.rcon("set h_do "+w); assert c.wait(r"HUNT done "+w,60,q),"wave never ended"
            time.sleep(4); assert pr.poll() is None,"exited at the end"
    except Exception as e:
        x=None
        try: x=pr.poll()
        except NameError: pass
        res="CRASH 0x%08x"%(x&0xffffffff) if x not in(None,0) else "INVALID "+repr(e)[:140]
    t=open(MT+r"\qconsole.log",errors="replace").read(); open(R+"\\%s%d.txt"%(sc,k),"w",errors="replace").write(t)
    if not re.search("cl_renderer|gl2",t): res+=" ?"
    nm=[l for l in re.findall(r"NOMODEL ent=.*",t) if "println" not in l]
    print("RUN %s %s %s %d | promoted %d | heads %d | nomodel %d | %s"%(n,ren,sc,k+1,t.count("Promoted:"),t.count("DECAPTRY fired"),len(nm),res),flush=True)
    for l in nm[:3]: print("   ",l[:230],flush=True)
    return res.startswith("clean")
bad=0
for k in range(runs): bad+=not run(k)
print("freshplayer_gate: "+("FAIL, %d of %d"%(bad,runs) if bad else "PASS, %d runs"%runs)); sys.exit(1 if bad else 0)
