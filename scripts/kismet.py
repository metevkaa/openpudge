"""Minimal UE5 Kismet bytecode parser with accurate byte positions (UE 5.3 cooked)."""
import struct

class K:
    def __init__(self, p, code):
        self.p=p; self.b=code; self.pos=0
    def u8(self): v=self.b[self.pos]; self.pos+=1; return v
    def i32(self): v=struct.unpack_from('<i',self.b,self.pos)[0]; self.pos+=4; return v
    def u32(self):
        v=struct.unpack_from('<I',self.b,self.pos)[0]; self.pos+=4; return v
    def i64(self): v=struct.unpack_from('<q',self.b,self.pos)[0]; self.pos+=8; return v
    def f32(self): v=struct.unpack_from('<f',self.b,self.pos)[0]; self.pos+=4; return v
    def f64(self): v=struct.unpack_from('<d',self.b,self.pos)[0]; self.pos+=8; return v
    def raw(self,n): v=self.b[self.pos:self.pos+n]; self.pos+=n; return v
    def fname(self):
        i=self.i32(); n=self.i32()
        if i<0: i=-i
        return self.p.name(i, n) if i<len(self.p.names) else f'?{i}#{n}'
    def ffieldpath(self):
        cnt=self.i32(); path=[self.fname() for _ in range(cnt)]
        owner=self.i32()
        return path, owner
    def read_expr_array(self, endtok):
        arr=[]
        while self.pos < len(self.b):
            save=self.pos
            tok=self.b[self.pos]
            if tok==endtok:
                self.pos+=1; return arr
            arr.append(self.expr())
        return arr

    def expr(self):
        start=self.pos
        tok=self.u8()
        d={'tok':tok,'start':start}
        if tok in (0x00,0x01,0x02,0x48):
            path,owner=self.ffieldpath(); d['var']=path; d['owner']=owner
        elif tok==0x04: # return
            d['expr']=self.expr()
        elif tok==0x06: # jump
            d['offset']=self.u32()
        elif tok==0x07: # jumpifnot
            d['offset']=self.u32(); d['cond']=self.expr()
        elif tok==0x09:
            d['skip']=self.u32(); d['cond']=self.expr(); d['msg']=self.expr()
        elif tok==0x0B: pass
        elif tok==0x0C: d['v']=self.i32()
        elif tok==0x0F: # let
            d['prop']=self.ffieldpath(); d['var']=self.expr(); d['value']=self.expr()
        elif tok==0x11: d['prop']=self.ffieldpath(); d['val']=self.u8()
        elif tok==0x12: # classcontext
            d['obj']=self.expr(); d['off']=self.u32(); d['path']=self.ffieldpath(); d['ctx']=self.expr()
        elif tok==0x13: d['var']=self.expr(); d['cls']=self.i32()
        elif tok in (0x14,0x43,0x44): d['var']=self.expr(); d['value']=self.expr()
        elif tok==0x15: pass
        elif tok==0x16: pass
        elif tok==0x17: pass
        elif tok==0x18: d['expr']=self.expr(); d['skip']=self.u32()
        elif tok in (0x19,0x1A): # context
            d['obj']=self.expr(); d['off']=self.u32(); d['path']=self.ffieldpath(); d['ctx']=self.expr()
        elif tok in (0x1B,0x45): # virtual/localvirtual
            d['name']=self.fname(); d['params']=self.read_expr_array(0x16)
        elif tok in (0x1C,0x46): # final/localFinal/callmath
            d['stack']=self.i32(); d['params']=self.read_expr_array(0x16)
        elif tok==0x1D: d['v']=self.i32()
        elif tok==0x1E: d['v']=self.f32()
        elif tok==0x1F: # string const
            e=self.b.index(0,self.pos); d['v']=self.b[self.pos:e].decode('latin1'); self.pos=e+1
        elif tok==0x20: d['v']=self.i32()
        elif tok==0x21: d['v']=self.fname()
        elif tok==0x22: d['v']=(self.f64(),self.f64(),self.f64())
        elif tok==0x23: d['v']=(self.f64(),self.f64(),self.f64())
        elif tok==0x24: d['v']=self.u8()
        elif tok in (0x25,0x26,0x27,0x28,0x2A,0x2D): pass
        elif tok==0x29: # text const
            t=self.u8()
            if t==0: self.i32(); self.u8()
            elif t==1: self.u8(); self.fname()
            elif t==2: self.fname(); self.fname()
            elif t in (4,): self.i32(); self.fname(); self.fname()
            else: raise Exception(f'text const type {t} at {self.pos}')
        elif tok==0x2B: self.raw(8*10)
        elif tok==0x2C: d['v']=self.u8()
        elif tok==0x2E: d['cls']=self.i32(); d['expr']=self.expr()
        elif tok==0x2F: # struct const
            d['struct']=self.i32(); d['size']=self.i32(); d['props']=self.read_expr_array(0x30)
        elif tok==0x30: pass
        elif tok==0x31: d['var']=self.expr(); d['elems']=self.read_expr_array(0x32)
        elif tok==0x32: pass
        elif tok==0x33: d['v']=self.ffieldpath()
        elif tok==0x34: # unicode string
            n=self.i32(); d['v']=self.raw(n*2).decode('utf-16-le','replace').rstrip('\x00')
        elif tok==0x37: d['v']=self.f64()
        elif tok==0x38: d['cast']=self.u8(); d['expr']=self.expr()
        elif tok==0x41: d['v']=(self.f32(),self.f32(),self.f32())
        elif tok==0x42: d['prop']=self.ffieldpath(); d['expr']=self.expr()
        elif tok==0x48: pass
        elif tok==0x4B: d['v']=self.fname()
        elif tok==0x4C: d['addr']=self.u32()
        elif tok==0x4D: pass
        elif tok==0x4E: d['expr']=self.expr()
        elif tok==0x4F: d['cond']=self.expr()
        elif tok==0x51: d['expr']=self.expr()
        elif tok==0x52: d['cls']=self.i32(); d['expr']=self.expr()
        elif tok==0x53: pass
        elif tok==0x54: d['cls']=self.i32(); d['expr']=self.expr()
        elif tok==0x55: d['expr']=self.expr()
        elif tok==0x5B: d['v']=self.u32()
        elif tok in (0x5C,0x62): d['a']=self.expr(); d['b']=self.expr()
        elif tok==0x5D: d['a']=self.expr()
        elif tok in (0x5F,0x60): d['var']=self.expr(); d['value']=self.expr()
        elif tok==0x61: d['name']=self.fname(); d['delegate']=self.expr(); d['obj']=self.expr()
        elif tok==0x63: d['stack']=self.i32(); d['delegate']=self.expr(); d['params']=self.read_expr_array(0x16)
        elif tok==0x64: d['prop']=self.ffieldpath(); d['value']=self.expr()
        elif tok==0x65: d['prop']=self.ffieldpath(); d['n']=self.i32(); d['elems']=self.read_expr_array(0x66)
        elif tok==0x67: d['expr']=self.expr()
        elif tok==0x6B: d['arr']=self.expr(); d['idx']=self.expr()
        elif tok==0x6D: d['expr']=self.expr()
        elif tok==0x68: # callmath
            d['stack']=self.i32(); d['params']=self.read_expr_array(0x16)
        elif tok==0x69: # switch
            d['sel']=self.expr(); d['n']=self.i32(); d['def']=self.expr()
            cases=[]
            for _ in range(d['n']):
                cases.append(self.expr())
            d['cases']=cases; d['vals']=self.read_expr_array(0x6F)
        else:
            raise Exception(f'unknown token {tok:#x} at {start}')
        d['end']=self.pos
        return d

def parse_function(pkg, func_name, code):
    k=K(pkg,code); out=[]
    while k.pos < len(code):
        st=k.expr(); out.append(st)
        if st['tok']==0x53: break
    return out
