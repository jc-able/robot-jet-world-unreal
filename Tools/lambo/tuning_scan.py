#!/usr/bin/env python3
"""Lambo phase 0.5 (SPEC_LAMBO 3.10): scan URJTuning's fields and every C++ site that reads them.
Library for tuning_table.py; run alone it prints one compact line per field (name, category, type, jet value, reader files).
Reads: Source/RobotJetWorld/Public/RJTuning.h (fields, defaults), Config/DefaultGame.ini (the [/Script/RobotJetWorld.RJTuning]
overrides = the jet's value), Source/RobotJetWorld/{Public,Private}/* (readers)."""
import os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SRC = os.path.join(ROOT, 'Source', 'RobotJetWorld')
HDR = os.path.join(SRC, 'Public', 'RJTuning.h')
INI = os.path.join(ROOT, 'Config', 'DefaultGame.ini')

FIELD_RE = re.compile(r'UPROPERTY\(([^)]*)\)\s*([A-Za-z0-9_<>]+)\s+([A-Za-z0-9_]+)\s*(?:=\s*([^;]*))?;')


def fields():
    """[(name, type, default, category, header line, doc)] in header order"""
    out = []; doc = []
    for ln, line in enumerate(open(HDR), 1):
        s = line.strip()
        if s.startswith('/**') or s.startswith('*') or s.startswith('//'):
            doc.append(re.sub(r'^(/\*\*|\*/|\*|//)\s*', '', s).replace('*/', '').strip()); continue
        m = FIELD_RE.search(s)
        if m:
            cat = re.search(r'Category\s*=\s*"([^"]*)"', m.group(1))
            out.append(dict(name=m.group(3), type=m.group(2), default=(m.group(4) or '').strip(), cat=cat.group(1) if cat else '',
                            line=ln, doc=' '.join(d for d in doc if d and not d.startswith('----'))))
        doc = [] if not (s.startswith('/**') or s.startswith('*')) else doc
    return out


def ini_overrides():
    ov = {}; sec = None
    for line in open(INI):
        s = line.strip()
        if s.startswith('['): sec = s; continue
        if sec == '[/Script/RobotJetWorld.RJTuning]' and '=' in s and not s.startswith(';'):
            k, v = s.split('=', 1); ov[k.strip()] = v.strip()
    return ov


def strip_code(txt):
    """comments and string literals -> spaces (newlines kept, so offsets and line numbers stay)"""
    out = []; i = 0; n = len(txt)
    while i < n:
        c = txt[i]
        if txt.startswith('//', i):
            j = txt.find('\n', i); j = n if j < 0 else j; out.append(' ' * (j - i)); i = j
        elif txt.startswith('/*', i):
            j = txt.find('*/', i + 2); j = n if j < 0 else j + 2; out.append(re.sub(r'[^\n]', ' ', txt[i:j])); i = j
        elif c == '"' or (c == "'" and i + 2 < n and txt[i + 2] == "'"):
            q = c; j = i + 1
            while j < n and txt[j] != q:
                j += 2 if txt[j] == '\\' else 1
            out.append(q + ' ' * (j - i - 1) + q); i = j + 1
        else:
            out.append(c); i += 1
    return ''.join(out)


def scope_end(code, pos):
    """offset of the '}' closing the block that contains pos"""
    d = 0
    for k in range(pos, len(code)):
        if code[k] == '{': d += 1
        elif code[k] == '}':
            d -= 1
            if d < 0: return k
    return len(code)


PERPAWN_SRC = re.compile(r'(?:\b[A-Za-z_][A-Za-z0-9_]*\s*(?:->|\.)\s*)?\bTu\(\)')
BIND_RE = re.compile(r'const\s+URJTuning\s*&\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([^;]+);')
DIRECT_RE = re.compile(r'(URJTuning::Get\(\)|GetDefault<URJTuning>\(\)|(?:\b[A-Za-z_][A-Za-z0-9_]*\s*(?:->|\.)\s*)?\bTu\(\))\s*(?:\.|->)\s*([A-Za-z_][A-Za-z0-9_]*)')


def source_kind(expr):
    e = expr.replace(' ', '')
    if 'URJTuning::Get()' in e or 'GetDefault<URJTuning>' in e: return 'CDO'
    if e.endswith('Tu()'): return 'Tu' if e == 'Tu()' else 'Tu(' + e[:-len('Tu()')].rstrip('.->') + ')'
    return 'other:' + e


def readers(names):
    """{field: [(relpath, line, kind)]}; kind = CDO / Tu (this pawn's or component's Tu()) / Tu(<ptr>)"""
    res = {n: [] for n in names}
    files = []
    for sub in ('Private', 'Public'):
        for f in sorted(os.listdir(os.path.join(SRC, sub))):
            if f.endswith(('.cpp', '.h')) and f != 'RJTuning.h': files.append(os.path.join(SRC, sub, f))
    for path in files:
        raw = open(path).read(); code = strip_code(raw); rel = os.path.relpath(path, ROOT)
        lineof = lambda off: code.count('\n', 0, off) + 1
        hits = set()
        for m in BIND_RE.finditer(code):
            var, kind = m.group(1), source_kind(m.group(2))
            end = scope_end(code, m.end())
            for r in re.finditer(r'(?<![A-Za-z0-9_>.])' + var + r'\s*\.\s*([A-Za-z_][A-Za-z0-9_]*)', code[m.end():end]):
                f = r.group(1)
                if f in res:
                    off = m.end() + r.start(); key = (rel, lineof(off), f)
                    if key not in hits: hits.add(key); res[f].append((rel, lineof(off), kind))
        for m in DIRECT_RE.finditer(code):
            f = m.group(2)
            if f in res:
                key = (rel, lineof(m.start()), f)
                if key not in hits: hits.add(key); res[f].append((rel, lineof(m.start()), source_kind(m.group(1))))
    for f in res: res[f].sort()
    return res


if __name__ == '__main__':
    F = fields(); ov = ini_overrides(); R = readers([f['name'] for f in F])
    print(len(F), 'fields;', len(ov), 'ini overrides')
    for f in F:
        v = ov.get(f['name'], f['default'])
        files = sorted({os.path.basename(p) + ('' if k == 'Tu' else '[' + k + ']') for p, l, k in R[f['name']]})
        print(f"{f['name']}|{f['cat']}|{f['type']}|{v}|{len(R[f['name']])}|{' '.join(files)}|{f['doc'][:90]}")
