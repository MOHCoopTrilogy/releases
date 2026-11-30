import zipfile, glob, re, os, collections, json
G=r'G:/GOG/Medal of Honor - Allied Assault War Chest'
paks=sorted(glob.glob(G+'/main/*.pk3'))+sorted(glob.glob(G+'/mainta/*.pk3'))+sorted(glob.glob(G+'/maintt/*.pk3'))
FIRE=re.compile(r'fire|flame|burn|torch|brazier|fireplace|campfire|inferno|blaze|ember',re.I)
tiks={}; shaders={}; sprites=set()
for p in paks:
    try: z=zipfile.ZipFile(p)
    except Exception: continue
    base=os.path.basename(p)
    for n in z.namelist():
        nl=n.lower()
        if nl.endswith('.tik') and ('emitter' in nl or 'fx/' in nl or FIRE.search(os.path.basename(nl))):
            try: t=z.read(n).decode('latin-1')
            except Exception: continue
            if re.search(r'\bmodel\s+\S*(fire|flame|burn|blaze|ember|fx_fire)\S*\.spr',t,re.I) or (FIRE.search(os.path.basename(nl)) and 'emitter' in t.lower()):
                tiks.setdefault(nl,[]).append(base)
                for m in re.findall(r'\bmodel\s+([^\s]+\.spr)',t,re.I): sprites.add(m.lower())
        elif nl.endswith('.shader'):
            try: t=z.read(n).decode('latin-1')
            except Exception: continue
            for m in re.finditer(r'^([^\s{}/]+)\s*\n\s*\{',t,re.M):
                if FIRE.search(m.group(1)): shaders.setdefault(m.group(1).lower(),[]).append(base+':'+n)
print('paks',len(paks)); print('fire tiks',len(tiks)); print('fire shaders',len(shaders)); print('sprites used by fire tiks',len(sprites))
json.dump(dict(tiks=tiks,shaders=shaders,sprites=sorted(sprites)),open('fire_inventory_stock.json','w'),indent=1)
src=collections.Counter(v[-1] for v in tiks.values()); print(src.most_common(12))
print(sorted(sprites)[:60])
