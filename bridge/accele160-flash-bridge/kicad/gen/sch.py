"""Generate out/bridge.kicad_sch (label-style: every pin carries a global net label) and out/bridge.kicad_sym."""
import uuid, copy, sys
import design as D
from sexpr import Q, parse, dump, find, get_symbol, pins as sym_pins
OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
NS = uuid.UUID('6ba7b810-9dad-11d1-80b4-00c04fd430c8')
def U(s): return Q(str(uuid.uuid5(NS, s)))
ROOT = str(uuid.uuid5(NS, 'bridge-root'))
EFF = ['effects', ['font', ['size', '1.27', '1.27']]]
def eff(hide=False, just=None):
    e = ['effects', ['font', ['size', '1.27', '1.27']]]
    if just: e.append(['justify', just])
    if hide: e.append('hide')
    return e

def custom_symbol(name, ref, pinmap, left, right):
    """Box symbol; left/right are lists of pin numbers (None = gap)."""
    n = max(len(left), len(right)); h = n * 2.54 + 2.54; w = 25.4
    top = h / 2
    def prop(k, v, y, hide=False): return ['property', Q(k), Q(v), ['at', '0', '%.2f' % y, '0'], eff(hide)]
    body = ['symbol', Q('%s_0_1' % name),
            ['rectangle', ['start', '%.2f' % (-w / 2), '%.2f' % top], ['end', '%.2f' % (w / 2), '%.2f' % -top],
             ['stroke', ['width', '0.254'], ['type', 'default']], ['fill', ['type', 'background']]]]
    pl = ['symbol', Q('%s_1_1' % name)]
    for side, lst in ((0, left), (1, right)):
        for i, p in enumerate(lst):
            if p is None: continue
            y = top - 2.54 - i * 2.54
            x = -w / 2 - 2.54 if side == 0 else w / 2 + 2.54
            pl.append(['pin', 'passive', 'line', ['at', '%.2f' % x, '%.2f' % y, '0' if side == 0 else '180'],
                       ['length', '2.54'], ['name', Q(pinmap[p]), eff()], ['number', Q(str(p)), eff()]])
    return ['symbol', Q(name), ['in_bom', 'yes'], ['on_board', 'yes'],
            prop('Reference', ref, top + 1.27), prop('Value', name, -top - 1.27),
            prop('Footprint', '', 0, True), prop('Datasheet', '', 0, True), body, pl]

CUSTOM = {
    'SN74CB3Q16211': custom_symbol('SN74CB3Q16211', 'U', D.CB_NAMES, list(range(1, 29)), list(range(56, 28, -1))),
    'IS61WV10248-TSOP44': custom_symbol('IS61WV10248-TSOP44', 'U', D.SR_NAMES, list(range(1, 23)), list(range(44, 22, -1))),
    'SW_4PDT': custom_symbol('SW_4PDT', 'SW', D.SW_NAMES, [2, None, 5, None, 8, None, 11],
                             [1, 3, 4, 6, 7, 9, 10, 12]),
}
libsyms = {}
def symbol_for(part):
    lib, name = part['sym']
    key = ('bridge:' + name) if lib == 'custom' else (lib + ':' + name)
    if key not in libsyms:
        s = copy.deepcopy(CUSTOM[name]) if lib == 'custom' else get_symbol(lib, name)
        s[1] = Q(key)
        libsyms[key] = s
    return key, libsyms[key]

items = []; errors = []
def place(part, X0, Y0):
    """Place all units of a part starting at X0,Y0 (top-left of its cell). Returns (width, height) used."""
    key, sym = symbol_for(part)
    P = sym_pins(sym)
    units = sorted(set(u for u, *_ in P if u > 0)) or [1]
    used_w = 0; max_h = 0
    for u in units:
        up = [p for p in P if p[0] in (0, u)]
        xs = [p[3] for p in up]; ys = [p[4] for p in up]
        if not up: continue
        horiz = any(p[5] in (0, 180) for p in up)
        mx = 34 if horiz else 6
        my = 30 if any(p[5] in (90, 270) for p in up) else 6
        w = (max(xs) - min(xs)) + 2 * mx; h = (max(ys) - min(ys)) + 2 * my
        X = round((X0 + used_w + mx - min(xs)) / 1.27) * 1.27
        Y = round((Y0 + my + max(ys)) / 1.27) * 1.27
        inst = ['symbol', ['lib_id', Q(key)], ['at', '%.2f' % X, '%.2f' % Y, '0'], ['unit', str(u)],
                ['in_bom', 'yes'], ['on_board', 'yes'], ['dnp', 'no'], ['uuid', U(part['ref'] + str(u))],
                ['property', Q('Reference'), Q(part['ref']), ['at', '%.2f' % X, '%.2f' % (Y - max(ys) - 3.5), '0'], eff()],
                ['property', Q('Value'), Q(part['value']), ['at', '%.2f' % X, '%.2f' % (Y - min(ys) + 3.5), '0'], eff()],
                ['property', Q('Footprint'), Q('%s:%s' % part['fp']), ['at', '%.2f' % X, '%.2f' % Y, '0'], eff(True)],
                ['property', Q('Datasheet'), Q(''), ['at', '%.2f' % X, '%.2f' % Y, '0'], eff(True)],
                ['property', Q('MPN'), Q(part['mpn']), ['at', '%.2f' % X, '%.2f' % Y, '0'], eff(True)]]
        seen = {}
        for (_, num, name, px, py, ang, ln) in up:
            inst.append(['pin', Q(num), ['uuid', U(part['ref'] + 'pin' + num)]])
            x = X + px; y = Y - py
            netname = part['pins'].get(num)
            k = (round(x, 2), round(y, 2))
            if k in seen:
                if seen[k] != netname: errors.append('stacked pins with different nets: %s pin %s' % (part['ref'], num))
                continue
            seen[k] = netname
            if netname is None:
                items.append(['no_connect', ['at', '%.2f' % x, '%.2f' % y], ['uuid', U(part['ref'] + 'nc' + num)]])
            else:
                la = {0: 180, 180: 0, 90: 270, 270: 90}[ang]
                items.append(['global_label', Q(netname), ['shape', 'bidirectional'], ['at', '%.2f' % x, '%.2f' % y, str(la)],
                              ['fields_autoplaced'], eff(just='right' if la in (180, 270) else 'left'),
                              ['uuid', U(part['ref'] + 'lbl' + num)],
                              ['property', Q('Intersheetrefs'), Q('${INTERSHEET_REFS}'), ['at', '0', '0', '0'], eff(True)]])
        inst.append(['instances', ['project', Q('bridge'), ['path', Q('/' + ROOT), ['reference', Q(part['ref'])], ['unit', str(u)]]]])
        items.append(inst)
        used_w += w; max_h = max(max_h, h)
    return used_w, max_h

def order_key(p):
    r = p['ref']; pre = r.rstrip('0123456789')
    return ({'J': 0, 'U': 1, 'SW': 2, 'JP': 3, 'X': 4, 'D': 5, 'R': 6, 'C': 7, 'TP': 8}.get(pre, 9), int(r[len(pre):] or 0))
PAGE_W, PAGE_H, M = 1189, 841, 20
x = M; y = M; rowh = 0
for part in sorted(D.P, key=order_key):
    # dry run for size
    n0 = len(items); w, h = place(part, 0, 0); del items[n0:]
    if x + w > PAGE_W - M: x = M; y += rowh + 4; rowh = 0
    place(part, x, y); x += w + 4; rowh = max(rowh, h)
assert y + rowh < PAGE_H - M, 'sheet overflow %s' % (y + rowh)
assert not errors, errors
title = ['title_block', ['title', Q('AcceleRAID 160 flash bridge - main board')], ['date', Q('2026-11-11')], ['rev', Q('A draft')],
         ['comment', '1', Q('Generated from design.py. Label-style schematic: nets join by global label name.')],
         ['comment', '2', Q('NOT REVIEWED. Pin numbers of U2, U3, U4 and SW1 footprint are unverified - see README.')]]
sch = ['kicad_sch', ['version', '20230121'], ['generator', 'eeschema'], ['uuid', Q(ROOT)], ['paper', Q('A0')], title,
       ['lib_symbols'] + list(libsyms.values())] + items + [['sheet_instances', ['path', Q('/'), ['page', Q('1')]]]]
open(OUT + '/bridge.kicad_sch', 'w').write(dump(sch) + '\n')
lib = ['kicad_symbol_lib', ['version', '20220914'], ['generator', 'kgen']]
for name, s in CUSTOM.items():
    lib.append(s)
open(OUT + '/bridge.kicad_sym', 'w').write(dump(lib) + '\n')
print('schematic: %d items, %d lib symbols' % (len(items), len(libsyms)))
