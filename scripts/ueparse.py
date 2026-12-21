#!/usr/bin/env python3
"""Minimal parser for retoc 'to-legacy' output (unversioned UE5.3-style summary + names/imports/exports)."""
import struct, sys, os

class R:
    def __init__(self, b, p=0):
        self.b = b; self.p = p
    def u8(self): v = self.b[self.p]; self.p += 1; return v
    def i32(self): v = struct.unpack_from('<i', self.b, self.p)[0]; self.p += 4; return v
    def u32(self): v = struct.unpack_from('<I', self.b, self.p)[0]; self.p += 4; return v
    def i64(self): v = struct.unpack_from('<q', self.b, self.p)[0]; self.p += 8; return v
    def u16(self): v = struct.unpack_from('<H', self.b, self.p)[0]; self.p += 2; return v
    def f32(self): v = struct.unpack_from('<f', self.b, self.p)[0]; self.p += 4; return v
    def f64(self): v = struct.unpack_from('<d', self.b, self.p)[0]; self.p += 8; return v
    def raw(self, n): v = self.b[self.p:self.p+n]; self.p += n; return v
    def fstr(self):
        n = self.i32()
        if n == 0: return ''
        if n < 0:
            n = -n
            s = self.raw(n*2).decode('utf-16-le', 'replace')
            return s.rstrip('\x00')
        s = self.raw(n).decode('utf-8', 'replace')
        return s.rstrip('\x00')

class Export:
    pass
class Import:
    pass

class Package:
    def __init__(self, path):
        self.path = path
        self.base = path[:-7] if path.endswith('.uasset') else path
        self.a = open(path, 'rb').read()
        exp = self.base + '.uexp'
        self.uexp = open(exp, 'rb').read() if os.path.exists(exp) else b''
        self.parse_header()
        self.parse_names()
        self.parse_imports()
        self.parse_exports()

    def parse_header(self):
        r = R(self.a)
        tag = r.u32()
        assert tag == 0x9E2A83C1, hex(tag)
        self.legacy = r.i32()
        ue3 = r.i32(); ue4 = r.i32(); ue5 = r.i32(); lic = r.i32()
        self.ue5 = ue5
        self.ver_ue5 = 1009  # assume 5.3 when unversioned
        n = r.i32(); self.custom = r.raw(n*20)
        self.total_header = r.i32()
        self.pkg_name = r.fstr()
        self.flags = r.u32()
        self.names_cnt = r.i32(); self.names_off = r.i32()
        self.soft_cnt = r.i32(); self.soft_off = r.i32()
        self.gather_cnt = r.i32(); self.gather_off = r.i32()
        self.exp_cnt = r.i32(); self.exp_off = r.i32()
        self.imp_cnt = r.i32(); self.imp_off = r.i32()
        self.depends_off = r.i32()
        r.raw(16)  # soft pkg refs (2), searchable names, thumbnail
        self.guid = r.raw(16)
        self.gen_cnt = r.i32()
        self.gens = [r.i32() for _ in range(self.gen_cnt*2)]
        r.raw(14); r.raw(14)  # engine versions (major u16, minor u16, patch u16, changelist u32, branch FString)
        r.i32(); r.i32()  # compression flags, chunks
        self.pkg_source = r.u32()
        self.add_pkgs = r.i32(); r.raw(self.add_pkgs*4)  # wrong but usually 0
        self.asset_registry_data_offset = r.i32()
        self.bulk_data_start_offset = r.i64()
        self.world_tile_info_offset = r.i32()
        n = r.i32(); r.raw(n*4)
        r.i32(); r.i32()  # preload deps
        self.names_ref = r.i32()
        self.payload_toc_offset = r.i64()
        self.data_resource_offset = r.i32()
        self.header_end = r.p

    def name(self, idx, num=0):
        s = self.names[idx]
        return s if num == 0 else f'{s}_{num-1}'

    def parse_names(self):
        r = R(self.a, self.names_off)
        self.names = []
        for _ in range(self.names_cnt):
            s = r.fstr(); r.u16(); r.u16()
            self.names.append(s)

    def parse_imports(self):
        r = R(self.a, self.imp_off)
        self.imports = []
        for _ in range(self.imp_cnt):
            start = r.p
            im = Import()
            cp, cpn = r.i32(), r.i32()
            cn, cnn = r.i32(), r.i32()
            im.outer = r.i32()
            on, onn = r.i32(), r.i32()
            im.pkg = self.name(cp, cpn)
            im.cls = self.name(cn, cnn)
            im.name = self.name(on, onn)
            im.optional = 0
            self.imports.append(im)
            r.p = start + 32

    def parse_exports(self):
        r = R(self.a, self.exp_off)
        self.exports = []
        for _ in range(self.exp_cnt):
            start = r.p
            e = Export()
            e.cls = r.i32(); e.super = r.i32(); e.tmpl = r.i32(); e.outer = r.i32()
            ni, nn = r.i32(), r.i32()
            e.name = self.name(ni, nn)
            e.flags = r.u32()
            e.size = r.i64(); e.off = r.i64()
            e.forced = r.u8(); e.nfc = r.u8(); e.nfs = r.u8()
            e.inherited = r.u8()
            r.u32()  # package flags
            e.nafeg = r.u8(); e.is_asset = r.u8(); e.gen_hash = r.u8()
            e.first_dep = r.i32(); e.sb_s = r.i32(); e.cb_s = r.i32(); e.sb_c = r.i32(); e.cb_c = r.i32()
            self.exports.append(e)
            r.p = start + 96

    def imp_name(self, idx):
        if idx < 0:
            v = self.imports[-idx-1]
            return f'{v.pkg}.{v.name}'
        if idx > 0:
            return self.exports[idx-1].name
        return 'Class'

    def export_class(self, e):
        if e.cls < 0:
            return self.imports[-e.cls-1].name
        if e.cls > 0:
            return self.exports[e.cls-1].name
        return 'Class'

    def data(self, e):
        base = e.off - self.total_header
        return self.uexp[base:base+e.size]

if __name__ == '__main__':
    p = Package(sys.argv[1])
    mode = sys.argv[2] if len(sys.argv) > 2 else 'summary'
    if mode == 'summary':
        print(f'pkg={p.pkg_name} flags={p.flags:#x} names={p.names_cnt} imports={p.imp_cnt} exports={p.exp_cnt} uexp={len(p.uexp)} header_end={p.header_end}')
        for i, e in enumerate(p.exports):
            print(f'  [{i+1}] {e.name} cls={p.export_class(e)} outer={e.outer} size={e.size} off={e.off}')
    elif mode == 'names':
        for i, n in enumerate(p.names): print(i, n)
    elif mode == 'imports':
        for i, im in enumerate(p.imports): print(i, im.pkg, im.cls, im.name, im.outer)
    elif mode == 'all':
        print(f'pkg={p.pkg_name} flags={p.flags:#x}')
        print('NAMES:'); print('\n'.join(f'  {i}: {n}' for i, n in enumerate(p.names)))
        print('IMPORTS:')
        for i, im in enumerate(p.imports): print(f'  {-i-1}: {im.pkg}.{im.name} (cls {im.cls}, outer {im.outer})')
        print('EXPORTS:')
        for i, e in enumerate(p.exports): print(f'  {i+1}: {e.name} cls={p.export_class(e)} super={p.imp_name(e.super)} tmpl={p.imp_name(e.tmpl)} outer={e.outer} size={e.size}')
