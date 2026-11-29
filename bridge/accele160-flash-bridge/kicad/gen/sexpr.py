import re
TOK = re.compile(r'\s*(\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+)')
class Q(str):  # quoted string
    pass
def parse(text):
    pos = 0; stack = [[]]
    for m in TOK.finditer(text):
        t = m.group(1)
        if t == '(':
            stack.append([])
        elif t == ')':
            x = stack.pop(); stack[-1].append(x)
        elif t[0] == '"':
            stack[-1].append(Q(t[1:-1].replace('\\"', '"').replace('\\\\', '\\')))
        else:
            stack[-1].append(t)
    return stack[0][0]
def dump(x, ind=0):
    if isinstance(x, list):
        simple = all(not isinstance(i, list) for i in x)
        if simple:
            return '(' + ' '.join(dump(i) for i in x) + ')'
        return '(' + dump(x[0]) + ''.join(('\n' + '  ' * (ind + 1) + dump(i, ind + 1)) if isinstance(i, list) else ' ' + dump(i) for i in x[1:]) + '\n' + '  ' * ind + ')'
    if isinstance(x, Q):
        return '"' + x.replace('\\', '\\\\').replace('"', '\\"') + '"'
    return str(x)
def find(x, key):
    return [i for i in x[1:] if isinstance(i, list) and i and i[0] == key]
_cache = {}
def load_lib(name):
    if name not in _cache:
        _cache[name] = parse(open('/usr/share/kicad/symbols/%s.kicad_sym' % name).read())
    return _cache[name]
def get_symbol(lib, name):
    """Return a flattened copy (extends resolved) of symbol `name` from lib."""
    import copy
    L = load_lib(lib)
    syms = {s[1]: s for s in find(L, 'symbol')}
    s = copy.deepcopy(syms[name])
    ext = find(s, 'extends')
    if ext:
        base = copy.deepcopy(syms[ext[0][1]])
        props = {p[1]: p for p in find(s, 'property')}
        out = [base[0], Q(name)]
        for i in base[2:]:
            if isinstance(i, list) and i[0] == 'property' and i[1] in props:
                out.append(props[i[1]])
            elif isinstance(i, list) and i[0] == 'symbol':
                i[1] = Q(i[1].replace(base[1], name, 1)); out.append(i)
            else:
                out.append(i)
        s = out
    return s
def pins(sym):
    """[(unit, number, name, x, y, angle, length)]"""
    out = []
    for sub in find(sym, 'symbol'):
        unit = int(sub[1].rsplit('_', 2)[-2])
        for p in find(sub, 'pin'):
            at = find(p, 'at')[0]
            out.append((unit, str(find(p, 'number')[0][1]), str(find(p, 'name')[0][1]),
                        float(at[1]), float(at[2]), int(float(at[3])), float(find(p, 'length')[0][1])))
    return out
