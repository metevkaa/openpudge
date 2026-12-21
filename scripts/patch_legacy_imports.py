#!/usr/bin/env python3
"""Adds unused import 'OpenLevel' and names 'OpenLevel'/'Game_Map' to Player_PW legacy package.
This lets the runtime 'one_life' plugin redirect the death path (ReSpawn) to OpenLevel('Game_Map')
with a same-length bytecode patch, without touching the OBB rebuild pipeline.
Idempotent: skips if already patched."""
import os, struct, shutil, sys
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT,'scripts'))
import ueparse

REL='PudgeWars/Content/PudgeWars/Blueprints/Player_PW'
UA=os.path.join(ROOT,'work','legacy',REL+'.uasset')
UE=os.path.join(ROOT,'work','legacy',REL+'.uexp')
BK=os.path.join(ROOT,'work','legacy_orig',REL)

def patch():
    p=ueparse.Package(UA)
    if 'OpenLevel' in p.names and 'Game_Map' in p.names:
        print('Player_PW already patched (OpenLevel/Game_Map present)')
        return
    if 'OpenLevel' not in p.names:
        assert 'Game_Map' not in p.names
    a=p.a
    # --- re-parse summary and record positions ---
    pos=0
    def i32():
        nonlocal pos
        v=struct.unpack_from('<i',a,pos)[0]; pos+=4; return v
    def u32():
        nonlocal pos
        v=struct.unpack_from('<I',a,pos)[0]; pos+=4; return v
    def i64():
        nonlocal pos
        v=struct.unpack_from('<q',a,pos)[0]; pos+=8; return v
    def skip(n):
        nonlocal pos; pos+=n
    u32(); i32(); i32(); i32(); i32(); i32()
    n=i32(); skip(n*20)
    total_header_pos=pos; total_header=i32()
    # package name FString
    slen=i32()
    if slen>0: skip(slen)
    else: skip(-slen*2)
    u32() # flags
    names_cnt_pos=pos; names_cnt=i32(); names_off_pos=pos; names_off=i32()
    soft_cnt_pos=pos; soft_cnt=i32(); soft_off_pos=pos; soft_off=i32()
    gather_cnt_pos=pos; gather_cnt=i32(); gather_off_pos=pos; gather_off=i32()
    exp_cnt_pos=pos; exp_cnt=i32(); exp_off_pos=pos; exp_off=i32()
    imp_cnt_pos=pos; imp_cnt=i32(); imp_off_pos=pos; imp_off=i32()
    depends_off_pos=pos; depends_off=i32()
    skip(16)
    guid=a[pos:pos+16]; skip(16)
    gen_cnt=i32(); skip(gen_cnt*8)
    skip(14); skip(14)
    skip(4); skip(4) # compression flags, chunks
    skip(4) # package_source
    add_pkgs=i32(); skip(add_pkgs*4)
    assetreg_pos=pos; assetreg=i32()
    bulk_pos=pos; bulk=i64()
    world_pos=pos; world=i32()
    n=i32(); skip(n*4)
    preload_cnt=i32(); preload_off_pos=pos; preload_off=i32()
    names_ref_pos=pos; names_ref=i32()
    payload_pos=pos; payload=i64()
    datares_pos=pos; datares=i32()
    assert pos==p.header_end, (pos,p.header_end)

    # name indices needed
    idx_core=p.names.index('/Script/CoreUObject')
    idx_obj=p.names.index('Object')
    # verify import -46 is Class GameplayStatics
    im46=p.imports[45]
    assert im46.name=='GameplayStatics' and im46.cls=='Class', (im46.pkg,im46.cls,im46.name)
    new_name_open=names_cnt   # 508
    new_name_map=names_cnt+1  # 509
    def name_entry(s):
        b=s.encode()+b'\x00'
        return struct.pack('<i',len(b))+b+struct.pack('<HH',0,0)
    names_new=name_entry('OpenLevel')+name_entry('Game_Map')
    imp_new=struct.pack('<iiiiiiii', idx_core,0, idx_obj,0, -46, new_name_open,0, 0)

    delta_names=len(names_new)
    delta_imp=len(imp_new)
    delta=delta_names+delta_imp
    new_len=len(a)+delta

    # --- rebuild uasset ---
    names_end=imp_off
    imports_end=exp_off
    exports_end=depends_off
    assert names_off + len(open(UA,'rb').read())>0
    new_a=bytearray()
    new_a+=a[:names_off]
    # patch summary values in prefix copy
    def put_i32(off,val): struct.pack_into('<i',new_a,off,val)
    new_a=bytearray()
    new_a+=a[:names_off]
    put_i32(total_header_pos, total_header+delta)
    put_i32(names_cnt_pos, names_cnt+2)
    put_i32(names_ref_pos, names_cnt+2)  # zen name map keeps only names[0..names_ref]
    put_i32(soft_off_pos, soft_off+delta_names)
    put_i32(imp_cnt_pos, imp_cnt+1)
    put_i32(imp_off_pos, imp_off+delta_names)
    put_i32(exp_off_pos, exp_off+delta)
    put_i32(depends_off_pos, depends_off+delta)
    put_i32(assetreg_pos, assetreg+delta)
    put_i32(preload_off_pos, preload_off+delta)
    struct.pack_into('<q',new_a,bulk_pos, bulk+delta)
    if world>0: put_i32(world_pos, world+delta)
    new_a+=a[names_off:names_end]
    new_a+=names_new
    new_a+=a[names_end:imports_end]
    new_a+=imp_new
    # exports with adjusted e.off
    exps=bytearray(a[exp_off:exp_off+96*exp_cnt])
    exp_off_new=imp_off+delta_names+32+ (exp_off-imp_off-32*imp_cnt) # = original exp_off+delta_names+32
    exp_off_new=exp_off+delta_names+32
    assert exp_off_new+96*exp_cnt==depends_off+delta
    for i in range(exp_cnt):
        base=i*96
        # layout: cls,super,tmpl,outer (16), name idx,num (8), flags(4) -> size at 28 (i64), off at 36 (i64)
        off=struct.unpack_from('<q',exps,base+36)[0]
        struct.pack_into('<q',exps,base+36, off+delta)
    new_a+=exps
    new_a+=a[depends_off:]  # depends + asset registry etc (their internal offsets? leave)
    assert len(new_a)==new_len, (len(new_a),new_len)

    os.makedirs(os.path.dirname(BK),exist_ok=True)
    if not os.path.exists(BK+'.uasset'):
        shutil.copyfile(UA, BK+'.uasset'); shutil.copyfile(UE, BK+'.uexp')
    open(UA,'wb').write(new_a)
    # sanity: parse with ueparse
    p2=ueparse.Package(UA)
    assert p2.names[508]=='OpenLevel' and p2.names[509]=='Game_Map'
    assert p2.imports[-1].name=='OpenLevel' and p2.imports[-1].outer==-46
    assert p2.total_header==new_len
    # verify export data slices unchanged for all exports
    for i,(e1,e2) in enumerate(zip(p.exports,p2.exports)):
        assert e1.name==e2.name and e1.size==e2.size
        assert p.data(e1)==p2.data(e2), f'export {i} {e1.name} data changed'
    print('Player_PW patched: names 508=OpenLevel 509=Game_Map, new import', -(imp_cnt+1), 'delta', delta, 'new_len', new_len)

if __name__=='__main__':
    patch()
