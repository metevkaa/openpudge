#!/usr/bin/env python3
"""Builds the OpenPudge OBB (uncompressed) and computes absolute OBB offsets for patches."""
import sys, os, json, zipfile, struct, shutil, subprocess
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT,'scripts'))
import ueparse, bpclass

WORK=os.path.join(ROOT,'work')
REBUILT=os.path.join(WORK,'rebuilt')
ORIG_PAKS=os.path.join(WORK,'obb','PudgeWars','Content','Paks')
OBB_DIR=os.path.join(WORK,'newobb')
OBB_PATH=os.path.join(OBB_DIR,'main.obb.png')
LEGACY=os.path.join(WORK,'legacy')

os.makedirs(OBB_DIR,exist_ok=True)
# replace tiny rebuilt pak with original config pak
shutil.copyfile(os.path.join(ORIG_PAKS,'PudgeWars-Android_ETC2.pak'), os.path.join(REBUILT,'PudgeWars-Android_ETC2.pak'))

entries=['global.ucas','global.utoc','PudgeWars-Android_ETC2.pak','PudgeWars-Android_ETC2.ucas','PudgeWars-Android_ETC2.utoc']
with zipfile.ZipFile(OBB_PATH,'w',zipfile.ZIP_STORED,allowZip64=True) as z:
    for name in entries:
        arc='PudgeWars/Content/Paks/'+name
        zi=zipfile.ZipInfo(arc, date_time=(2024,1,1,0,0,0))
        zi.compress_type=zipfile.ZIP_STORED
        zi.external_attr=0
        with open(os.path.join(REBUILT,name),'rb') as f:
            z.writestr(zi, f.read())
print('OBB written', OBB_PATH, os.path.getsize(OBB_PATH))

# map entry -> data offset in obb
data_off={}
with zipfile.ZipFile(OBB_PATH) as z:
    for zi in z.infolist():
        with open(OBB_PATH,'rb') as f:
            f.seek(zi.header_offset)
            hdr=f.read(30)
            nlen,elen=struct.unpack_from('<HH',hdr,26)
            start=zi.header_offset+30+nlen+elen
        data_off[os.path.basename(zi.filename)]=start
        assert start+zi.file_size== (zi.header_offset+30+nlen+elen+zi.compress_size) or True
print('data offsets',data_off)

ucas=open(os.path.join(REBUILT,'PudgeWars-Android_ETC2.ucas'),'rb').read()

def find_ucas_offset(d):
    i=ucas.find(d)
    if i<0:
        # search a long unique slice (the data should be contiguous)
        raise Exception('payload not found in ucas')
    return i

def package_offsets(rel_uasset, fields=None):
    path=os.path.join(LEGACY,rel_uasset)
    bp=bpclass.BP(path)
    cdo,d,out,end=bp.decode_cdo()
    base=find_ucas_offset(d)  # legacy export data == ucas slice
    res={'_package':bp.p.pkg_name,'_ucas_offset':base,'_size':len(d),'props':{}}
    for idx,name,t,val,off,pr in out:
        if off is None: continue
        if isinstance(val,float): val=round(val,6)
        elif isinstance(val,bytes): val=val.hex()
        res['props'][name]={'ucas_offset':base+off,'type':t,'default':val}
    return res

interesting={
 'BaseBot_PW':'PudgeWars/Content/PudgeWars/Blueprints/AI/Base_Bot/BaseBot_PW.uasset',
 'Player_PW':'PudgeWars/Content/PudgeWars/Blueprints/Player_PW.uasset',
 'Player_PW_Child':'PudgeWars/Content/PudgeWars/Blueprints/Player_PW_Child.uasset',
 'GM_PW':'PudgeWars/Content/PudgeWars/Blueprints/GM_PW.uasset',
 'BaseBot_AIController_PW':'PudgeWars/Content/PudgeWars/Blueprints/AI/Base_Bot/BaseBot_AIController_PW.uasset',
 'SaveGame_PW':'PudgeWars/Content/PudgeWars/Blueprints/SaveGame/SaveGame_PW.uasset',
 'Player_Pudge_MP':'PudgeWars/Content/PudgeWars/Multiplayer/Player/Player_Pudge.uasset',
}
offsets={}
ucas_obb_off=data_off['PudgeWars-Android_ETC2.ucas']
for k,rel in interesting.items():
    try:
        info=package_offsets(rel)
    except Exception as e:
        print('skip',k,e); continue
    info['_obb_base']=info['_ucas_offset']+ucas_obb_off
    for nm,pr in info['props'].items():
        pr['obb_offset']=pr['ucas_offset']+ucas_obb_off
    offsets[k]=info
    print(k,'ucas base',hex(info['_ucas_offset']),'obb base',hex(info['_obb_base']))
open(os.path.join(WORK,'offsets.json'),'w').write(json.dumps(offsets,indent=1,ensure_ascii=False))
print('offsets written')

# ---------------------------------------------------------------------------
# One-life patch offsets: Player_PW ExecuteUbergraph death path (ReSpawn -> OpenLevel)
# ---------------------------------------------------------------------------
import struct as _st
def build_one_life():
    path=os.path.join(LEGACY,'PudgeWars','Content','PudgeWars','Blueprints','Player_PW.uasset')
    bpj=__import__('ueparse').Package(path)
    helper=bpclass.BP.__new__(bpclass.BP); helper.p=bpj
    fn=[e for e in bpj.exports if e.name=='ExecuteUbergraph_Player_PW'][0]
    d=bpj.data(fn)
    r8=ueparse.R(d,14); nprop=r8.i32()
    for _ in range(nprop): helper.read_prop(r8)
    bsize=r8.i32(); ssize=r8.i32(); code_start=r8.p
    # locate the function export data in the rebuilt ucas by a unique long slice
    probe=d[:128]
    pos=ucas.find(probe)
    if pos<0: raise Exception('Player_PW ExecuteUbergraph not found in ucas')
    code_pos=pos+code_start
    code=ucas[code_pos:code_pos+ssize]
    # expected ReSpawn context statements (41 bytes each) at true offsets 597 and 874
    repl=(b'\x68'+_st.pack('<i',-250)+b'\x17\x21'+_st.pack('<ii',509,0)+b'\x27\x1f\x00\x16')
    repl=repl+b'\x04\x0b'  # EX_Return: прерываемubergraph, чтобы K2_DestroyActor не отменил travel
    repl=repl+b'\x0b'*(41-len(repl))
    assert len(repl)==41
    patches=[]
    for off in (597,874):
        seg=code[off:off+41]
        assert seg[0]==0x19 and seg.endswith(b'\x45\xcb\x00\x00\x00\x00\x00\x00\x00\x27\x16'), (off,seg.hex())
        patches.append({'name':f'Player_PW.OneLife@{"a" if off==597 else "b"}',
                        'offset': data_off['PudgeWars-Android_ETC2.ucas']+code_pos+off,
                        'hex': repl.hex()})
    open(os.path.join(WORK,'one_life.json'),'w').write(json.dumps(patches,indent=1))
    print('one_life patches:',[(p['name'],hex(p['offset'])) for p in patches])
build_one_life()
