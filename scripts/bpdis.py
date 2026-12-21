#!/usr/bin/env python3
"""Pseudo-disassembler for CUE4Parse package JSON dumps."""
import json, sys, re, os, glob

def oname(o):
    if o is None: return '?'
    if isinstance(o, str): return o
    return str(o.get('ObjectName', o.get('ObjectPath', '?')))

def short(o):
    s = oname(o)
    m = re.match(r"^[A-Za-z0-9_]+'(.*)'$", s)
    if m: s = m.group(1)
    return s

def fnname(o):
    s = short(o)
    if ':' in s: s = s.split(':', 1)[1]
    return s

def var(e):
    # e is the variable expression token
    if not isinstance(e, dict): return str(e)
    t = e.get('Token')
    v = e.get('Variable')
    if v is None:
        return f'{t}?'
    if 'Property' in v and v['Property'] is not None:
        return v['Property'].get('Name', '?')
    if 'Path' in v:
        return '.'.join(v['Path'])
    if 'ResolvedOwner' in v:
        return '?'
    return '?'

def num(x):
    if isinstance(x, float):
        if x == int(x) and abs(x) < 1e15: return str(int(x)) + '.0'
        return repr(x)
    return str(x)

def fmt(e, ind=''):
    if e is None: return 'None'
    if not isinstance(e, dict): return str(e)
    t = e.get('Token')
    if t in ('EX_LocalVariable', 'EX_InstanceVariable', 'EX_LocalOutVariable', 'EX_DefaultVariable'):
        return var(e)
    if t == 'EX_Self': return 'self'
    if t in ('EX_IntConst', 'EX_FloatConst', 'EX_ByteConst', 'EX_DoubleConst', 'EX_Int64Const', 'EX_UInt64Const'):
        return num(e.get('Value'))
    if t == 'EX_IntZero': return '0'
    if t == 'EX_IntOne': return '1'
    if t == 'EX_True': return 'true'
    if t == 'EX_False': return 'false'
    if t == 'EX_NoObject': return 'null'
    if t == 'EX_NoInterface': return 'null_iface'
    if t == 'EX_Nothing': return 'nop'
    if t == 'EX_EndOfScript': return 'END'
    if t in ('EX_StringConst', 'EX_UnicodeStringConst'): return json.dumps(e.get('Value'), ensure_ascii=False)
    if t == 'EX_NameConst': return f"'{e.get('Value')}'"
    if t == 'EX_TextConst': return 'TEXT(' + oname(e.get('Value')) + ')'
    if t == 'EX_ObjectConst':
        v = e.get('Value') or {}
        return f"<{oname(v)}>"
    if t == 'EX_NoObject': return 'null'
    if t == 'EX_LetValueOnPersistentFrame':
        return f"{var(e.get('DestinationProperty'))} = {fmt(e.get('AssignmentExpression'))}"
    if t in ('EX_Let', 'EX_LetBool', 'EX_LetObj', 'EX_LetWeakObjPtr', 'EX_LetDelegate', 'EX_LetMulticastDelegate'):
        return f"{fmt(e.get('Variable'))} = {fmt(e.get('Expression'))}"
    if t in ('EX_FinalFunction', 'EX_CallMath'):
        params = ', '.join(fmt(p) for p in e.get('Parameters') or [])
        return f"{fnname(e.get('Function'))}({params})"
    if t in ('EX_LocalFinalFunction', 'EX_LocalVirtualFunction', 'EX_VirtualFunction'):
        params = ', '.join(fmt(p) for p in e.get('Parameters') or [])
        return f"{e.get('Function')}({params})"
    if t == 'EX_Context':
        obj = fmt(e.get('ObjectExpression'))
        ce = e.get('ContextExpression')
        if isinstance(ce, dict) and ce.get('Token') in ('EX_VirtualFunction', 'EX_LocalVirtualFunction', 'EX_FinalFunction', 'EX_LocalFinalFunction', 'EX_CallMath'):
            r = fmt(ce)
        else:
            r = fmt(ce)
        return f"({obj}).{r}"
    if t == 'EX_Jump': return f"goto L{e.get('CodeOffset')}"
    if t == 'EX_JumpIfNot': return f"if (!({fmt(e.get('BooleanExpression'))})) goto L{e.get('CodeOffset')}"
    if t == 'EX_ComputedJump': return f"goto [{fmt(e.get('CodeOffsetExpression'))}]"
    if t == 'EX_PushExecutionFlow': return f"push L{e.get('PushingAddress')}"
    if t == 'EX_PopExecutionFlow': return "pop"
    if t == 'EX_PopExecutionFlowIfNot': return f"popIfNot ({fmt(e.get('BooleanExpression'))})"
    if t == 'EX_Return': return f"return {fmt(e.get('Expression'))}"
    if t == 'EX_Cast': return f"({e.get('ConversionType')}){fmt(e.get('Target'))}"
    if t == 'EX_DynamicCast': return f"(({short(e.get('InterfaceClass'))}){fmt(e.get('Target'))})"
    if t == 'EX_ObjToInterfaceCast': return f"(({short(e.get('InterfaceClass'))}){fmt(e.get('Target'))})"
    if t == 'EX_InterfaceContext': return f"IContext({fmt(e.get('InterfaceValue'))})"
    if t == 'EX_StructMemberContext':
        return f"{fmt(e.get('StructExpression'))}.{(e.get('Property') or {}).get('Name', '?')}"
    if t == 'EX_StructConst':
        props = ', '.join(fmt(p) for p in e.get('Properties') or [])
        return f"{short(e.get('Struct'))}{{{props}}}"
    if t == 'EX_SkipOffsetConst': return f"L{e.get('Value')}"
    if t == 'EX_VectorConst':
        v = e.get('Value') or {}
        return f"vec({v.get('X')},{v.get('Y')},{v.get('Z')})"
    if t == 'EX_RotationConst':
        v = e.get('Value') or {}
        return f"rot({v.get('Pitch')},{v.get('Yaw')},{v.get('Roll')})"
    if t == 'EX_SetArray':
        return f"{fmt(e.get('AssigningProperty'))} = [{', '.join(fmt(x) for x in e.get('Elements') or [])}]"
    if t == 'EX_BindDelegate':
        return f"BindDelegate({fmt(e.get('Delegate'))} -> {fmt(e.get('ObjectTerm'))}.{e.get('FunctionName')})"
    if t == 'EX_AddMulticastDelegate':
        return f"AddMulticastDelegate({fmt(e.get('Delegate'))} -> {fmt(e.get('MulticastDelegate'))})"
    if t == 'EX_EndFunctionParms': return ')'
    # fallback
    return f"{t}{{{'; '.join(k+'='+fmt(v) for k,v in e.items() if k not in ('Token','StatementIndex'))}}}"

def dump_function(ex, out):
    sb = ex.get('ScriptBytecode') or []
    out.write(f"FUNCTION {ex.get('Name')}  (flags: {ex.get('FunctionFlags')})\n")
    cp = ex.get('ChildProperties') or []
    if cp:
        out.write('  PARAMS/LOCALS: ' + ', '.join(f"{p.get('Name')}:{p.get('Type','').replace('Property','')}" for p in cp) + '\n')
    for st in sb:
        si = st.get('StatementIndex')
        out.write(f"  [{si}] {fmt(st)}\n")
    out.write('\n')

def dump_package(path, outdir):
    name = os.path.basename(path)[:-5]
    d = json.load(open(path))
    outp = os.path.join(outdir, name + '.txt')
    with open(outp, 'w') as out:
        for ex in d:
            if ex.get('ScriptBytecode'):
                dump_function(ex, out)
    return outp

if __name__ == '__main__':
    src = sys.argv[1]
    outdir = sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    for p in sorted(glob.glob(os.path.join(src, '*.json'))):
        dump_package(p, outdir)
