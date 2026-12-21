import sys, struct, os
sys.path.insert(0, os.path.dirname(__file__))
import ueparse
from ueparse import R

SIMPLE={'FloatProperty','DoubleProperty','IntProperty','Int8Property','Int16Property','Int64Property','UInt16Property','UInt32Property','UInt64Property','StrProperty','Utf8StrProperty','NameProperty','TextProperty','DelegateProperty','MulticastDelegateProperty','MulticastInlineDelegateProperty','FieldPathProperty'}

class BP:
    def __init__(self, path):
        self.p = p = ueparse.Package(path)
        ci=None
        for i,e in enumerate(p.exports):
            if p.export_class(e)=='BlueprintGeneratedClass': ci=i
        if ci is None: raise Exception('no BGC')
        self.class_export = p.exports[ci]
        d=self.d = p.data(self.class_export)
        pos=0; zm=0
        while True:
            w=struct.unpack_from('<H',d,pos)[0]; pos+=2
            if w & 0x80: zm += w>>9
            if w & 0x100: break
        if zm: pos += 1 if zm<=8 else 2 if zm<=16 else ((zm+31)//32)*4
        best=None
        for sp in range(pos, min(pos+80,len(d)-8), 4):
            sup,n=struct.unpack_from('<ii',d,sp)
            if -p.imp_cnt<=sup<0 and 0<=n<p.exp_cnt and sp+8+4*n<=len(d):
                ch=[struct.unpack_from('<i',d,sp+8+4*i)[0] for i in range(n)]
                if all(-p.imp_cnt<=x<=p.exp_cnt for x in ch):
                    best=(sp,sup,n,ch); break
        if not best: raise Exception('superstruct not found')
        sp,self.superstruct,self.nchildren,self.children=best
        r=R(d,sp+4); n=r.i32(); self.children=[r.i32() for _ in range(n)]
        nprop=r.i32()
        self.props=[self.read_prop(r) for _ in range(nprop)]

    def fname(self,r):
        return self.p.name(r.i32(), r.i32())

    def read_prop(self, r, typename=None):
        p=self.p
        if typename is None: typename=self.fname(r)
        nm=self.fname(r); flags=r.u32(); ad=r.i32(); es=r.i32(); pf=struct.unpack_from('<Q',r.b,r.p)[0]; r.p+=8
        ri=r.u16(); rn=self.fname(r); br=r.u8()
        pr=dict(name=nm,type=typename,dim=ad,esz=es,pflags=pf)
        if typename=='BoolProperty':
            pr.update(fs=r.u8(),bo=r.u8(),bm=r.u8(),fm=r.u8(),bs=r.u8(),native=r.u8())
        elif typename=='StructProperty':
            pr['struct']=p.imp_name(r.i32())
        elif typename in ('ArrayProperty','SetProperty','OptionalProperty'):
            pr['inner']=self.read_prop(r)
        elif typename=='MapProperty':
            pr['key']=self.read_prop(r); pr['val']=self.read_prop(r)
        elif typename in ('ObjectProperty','ObjectPtrProperty','ClassProperty','SoftObjectProperty','SoftClassProperty','InterfaceProperty','WeakObjectProperty','LazyObjectProperty'):
            pr['cls']=p.imp_name(r.i32())
            if typename in ('ClassProperty','SoftClassProperty'): pr['meta']=p.imp_name(r.i32())
        elif typename=='ByteProperty':
            pr['enum']=p.imp_name(r.i32())
        elif typename=='EnumProperty':
            en=r.i32(); pr['enum']=p.imp_name(en); pr['underlying']=self.read_prop(r)
        elif typename in ('DelegateProperty','MulticastDelegateProperty','MulticastInlineDelegateProperty'):
            pr['sig']=p.imp_name(r.i32())
        elif typename=='FieldPathProperty':
            pr['propclass']=self.fname(r)
        return pr

    def prop_by_index(self, i):
        for pr in self.props:
            if i < pr['dim']:
                return pr
            i -= pr['dim']
        return None

    def decode_cdo(self, verbose=True):
        """Decode own-class nonzero properties of CDO; return list of (schema_index, prop, value, offset, raw)."""
        p=self.p
        cdo=None
        for e in p.exports:
            if e.name.startswith('Default__') and p.export_class(e)==self.class_export.name:
                cdo=e
        if cdo is None:
            for e in p.exports:
                if e.name.startswith('Default__'): cdo=e
        d=p.data(cdo); r=R(d)
        # header
        frags=[]; zm=0
        while True:
            w=r.u16(); skip=w&0x7f; hz=bool(w&0x80); last=bool(w&0x100); vn=w>>9
            frags.append((skip,hz,last,vn))
            if hz: zm+=vn
            if last: break
        zero_mask=[]
        if zm>0:
            nb=1 if zm<=8 else 2 if zm<=16 else ((zm+31)//32)*4
            raw=int.from_bytes(r.raw(nb),'little')
            zero_mask=[bool((raw>>i)&1) for i in range(zm)]
        # iterate
        idx=0; zmi=0; out=[]
        for fi,(skip,hz,last,vn) in enumerate(frags):
            idx+=skip
            for j in range(vn):
                nz = not (hz and zero_mask[zmi])
                if hz: zmi+=1
                pr=self.prop_by_index(idx)
                if pr is None: 
                    idx+=1; continue
                if nz:
                    off=r.p
                    pr_own = idx < len(self.props)  # not exactly if arrays
                    if idx < sum(x['dim'] for x in self.props):
                        val=self.read_value(r,pr)
                    else:
                        val=None; r.p=len(d)  # stop at superclass
                    out.append((idx,pr['name'],pr['type'],val,off,pr))
                else:
                    if idx < sum(x['dim'] for x in self.props):
                        out.append((idx,pr['name'],pr['type'],'<zero>',None,pr))
                idx+=1
            if idx>=sum(x['dim'] for x in self.props):
                break
        return cdo,d,out,r.p

    def read_value(self,r,pr):
        t=pr['type']; es=pr['esz']
        if t in ('FloatProperty',): return r.f32()
        if t in ('DoubleProperty',): return r.f64()
        if t in ('IntProperty','Int32Property','UInt32Property'): return r.i32()
        if t in ('Int8Property','UInt8Property'): return r.u8()
        if t in ('Int16Property','UInt16Property'): return r.u16()
        if t in ('Int64Property','UInt64Property'): return r.i64()
        if t=='BoolProperty': return r.u8()
        if t=='ByteProperty': return r.u8()
        if t in ('ObjectProperty','ObjectPtrProperty','ClassProperty','SoftObjectProperty','SoftClassProperty','InterfaceProperty','WeakObjectProperty'):
            return r.i32()  # package index
        if t=='StructProperty':
            st=pr.get('struct','')
            if st.endswith('.Vector'): return (r.f64(),r.f64(),r.f64())
            if st.endswith('.Vector2D'): return (r.f64(),r.f64())
            if st.endswith('.Rotator'): return (r.f64(),r.f64(),r.f64())
            if st.endswith('.TimerHandle'): return 'T:'+r.raw(3).hex()
            if st.endswith('.PointerToUberGraphFrame'): return 'U:'+r.raw(2).hex()
            if st.endswith('.Transform'): return r.raw(96).hex()
            return r.raw(es).hex()
        if t in ('StrProperty','NameProperty','TextProperty'):
            return r.fstr()
        return r.raw(es).hex()

if __name__=='__main__':
    bp=BP(sys.argv[1])
    print('pkg',bp.p.pkg_name,'super',bp.p.imp_name(bp.superstruct),'props',len(bp.props))
    for pr in bp.props: print(' ',pr)
    cdo,d,out,end=bp.decode_cdo()
    print('CDO',cdo.name,'size',len(d),'parsed_end',end)
    for idx,name,t,val,off,pr in out:
        print(f'  [{idx:3d}] {name:32s} {t:18s} off={off if off is None else hex(off)} val={val}')
    print('remaining',d[end:].hex())
