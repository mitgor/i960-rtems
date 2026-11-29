"""Prototype: keep R_RenderSegLoop's loop state and loop-invariant globals in locals.

The loop body is unchanged except that the named globals are replaced by locals. Values
that change in the loop are written back to the globals when the loop ends. Callees in
the loop (FixedMul, R_GetColumn, colfunc) do not read these globals in the build this was
tested with. Not valid together with patches that read rw_* inside the loop."""
import re
CARRIED = [('rw_x', 'int'), ('rw_scale', 'fixed_t'), ('topfrac', 'fixed_t'), ('bottomfrac', 'fixed_t'), ('pixhigh', 'fixed_t'), ('pixlow', 'fixed_t')]
INVARIANT = [('rw_stopx', 'int'), ('rw_scalestep', 'fixed_t'), ('topstep', 'fixed_t'), ('bottomstep', 'fixed_t'), ('pixhighstep', 'fixed_t'),
             ('pixlowstep', 'fixed_t'), ('markceiling', 'boolean'), ('markfloor', 'boolean'), ('segtextured', 'boolean'), ('maskedtexture', 'boolean'),
             ('midtexture', 'int'), ('toptexture', 'int'), ('bottomtexture', 'int'), ('rw_centerangle', 'angle_t'), ('rw_offset', 'fixed_t'),
             ('rw_distance', 'fixed_t'), ('walllights', 'lighttable_t **'), ('rw_midtexturemid', 'fixed_t'), ('rw_toptexturemid', 'fixed_t'),
             ('rw_bottomtexturemid', 'fixed_t'), ('ceilingplane', 'visplane_t *'), ('floorplane', 'visplane_t *'), ('viewheight', 'int'),
             ('maskedtexturecol', 'short *')]
def apply(path):
    s = open(path).read()
    b = s.index('void R_RenderSegLoop (void)\n{'); e = s.index('\n}\n', b) + 3
    body = s[b:e]; head = 'void R_RenderSegLoop (void)\n{'
    inner = body[len(head):-3]
    for n, _ in CARRIED + INVARIANT: inner = re.sub(r'\b%s\b' % n, 'L_' + n, inner)
    decl = ''.join('\n    %s L_%s = %s;' % (t, n, n) for n, t in CARRIED) + ''.join(('\n    %s const L_%s = %s;' if t.endswith('*') else '\n    const %s L_%s = %s;') % (t, n, n) for n, t in INVARIANT)
    back = ''.join('\n    %s = L_%s;' % (n, n) for n, _ in CARRIED)
    # declarations must precede the original local declarations' first statement: C99, so order is free
    s = s[:b] + head + decl + inner + back + '\n}\n' + s[e:]
    open(path, 'w').write(s)
