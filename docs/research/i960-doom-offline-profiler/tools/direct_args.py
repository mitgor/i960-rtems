"""Prototype: pass low-detail wall-column and span parameters as arguments instead of through
the dc_* and ds_* globals. Other column and span functions keep the global protocol.

Requires the wall-loop locals transformation (segloop_locals.py) and doom_column_reg()
(DOOM_COLUMN_REGARGS). Wall columns have dc_postlength == 0, so 0 is passed directly."""
import re
DRAW = r'''
/* Direct-argument forms of R_DrawColumnLow and R_DrawSpanLow (prototype). */
void R_WallColumnLow(int x0, int yl, int yh, fixed_t iscale, fixed_t texturemid, byte *source, lighttable_t *colormap)
{
    int count = yh - yl;
    int x;
    if (count < 0)
	return;
#ifdef RANGECHECK
    if ((unsigned)x0 >= SCREENWIDTH || yl < 0 || yh >= SCREENHEIGHT)
	I_Error ("R_DrawColumn: %i to %i at %i", yl, yh, x0);
#endif
    x = x0 << 1;
    doom_column_reg(ylookup[yl] + columnofs[x], ylookup[yl] + columnofs[x+1], source, colormap,
		    (unsigned)(texturemid + (yl-centery)*iscale), (unsigned)iscale, (unsigned)count+1, 0);
}
void R_PlaneSpanLow(int y, int x1, int x2, fixed_t xfrac, fixed_t yfrac, fixed_t xstep, fixed_t ystep, lighttable_t *colormap)
{
    unsigned int position, step;
#ifdef RANGECHECK
    if (x2 < x1 || x1 < 0 || x2 >= SCREENWIDTH || (unsigned)y > SCREENHEIGHT)
	I_Error( "R_DrawSpan: %i to %i at %i", x1, x2, y);
#endif
    position = ((xfrac << 10) & 0xffff0000) | ((yfrac >> 6) & 0x0000ffff);
    step = ((xstep << 10) & 0xffff0000) | ((ystep >> 6) & 0x0000ffff);
    doom_span(ylookup[y] + columnofs[x1 << 1], ds_source, colormap, position, step, (unsigned)(x2 - x1)+1, 1);
}
'''
def apply(src):
    p = src / 'r_draw.c'; p.write_text(p.read_text() + DRAW)
    p = src / 'r_draw.h'; s = p.read_text(); a = 'void \tR_DrawSpanLow (void);'; assert a in s
    p.write_text(s.replace(a, a + '\nvoid R_WallColumnLow(int, int, int, fixed_t, fixed_t, byte *, lighttable_t *);\nvoid R_PlaneSpanLow(int, int, int, fixed_t, fixed_t, fixed_t, fixed_t, lighttable_t *);'))
    # walls
    p = src / 'r_segs.c'; s = p.read_text(); b = s.index('void R_RenderSegLoop (void)\n{'); e = s.index('\n}\n', b) + 3; f = s[b:e]
    head = 'void R_RenderSegLoop (void)\n{'
    f = f.replace(head, head + '\n    const boolean L_lowcol = (colfunc == R_DrawColumnLow);\n    lighttable_t *W_colormap = 0;\n    fixed_t W_iscale = 0;', 1)
    a = re.compile(r'dc_colormap = L_walllights\[index\];\s*dc_x = L_rw_x;\s*dc_iscale = 0xffffffffu / \(unsigned\)L_rw_scale;')
    assert len(a.findall(f)) == 1
    f = a.sub('W_colormap = L_walllights[index];\n\t    W_iscale = 0xffffffffu / (unsigned)L_rw_scale;\n\t    if (!L_lowcol) { dc_colormap = W_colormap; dc_x = L_rw_x; dc_iscale = W_iscale; }', f)
    a = re.compile(r'dc_yl = (\w+);\s*dc_yh = (\w+);\s*dc_texturemid = (\w+);\s*dc_source = R_GetColumn\((\w+),\s*texturecolumn\);\s*colfunc \(\);')
    assert len(a.findall(f)) == 3
    f = a.sub(r'if (L_lowcol) R_WallColumnLow(L_rw_x, \1, \2, W_iscale, \3, R_GetColumn(\4,texturecolumn), W_colormap);\n\t    else { dc_yl = \1; dc_yh = \2; dc_texturemid = \3; dc_source = R_GetColumn(\4,texturecolumn); colfunc (); }', f)
    p.write_text(s[:b] + f + s[e:])
    # spans
    p = src / 'r_plane.c'; s = p.read_text(); b = s.index('R_MapPlane\n( int'); e = s.index('\n}\n', b) + 3; f = s[b:e]
    for n in ('xstep', 'ystep', 'xfrac', 'yfrac', 'colormap'): f = re.sub(r'\bds_%s\b' % n, 'L_' + n, f)
    a = '    unsigned\tindex;'; assert a in f
    f = f.replace(a, a + '\n    fixed_t L_xstep, L_ystep, L_xfrac, L_yfrac;\n    lighttable_t *L_colormap;', 1)
    a = re.compile(r'ds_y = y;\s*ds_x1 = x1;\s*ds_x2 = x2;'); assert len(a.findall(f)) == 1
    f = a.sub('if (spanfunc == R_DrawSpanLow) { R_PlaneSpanLow(y, x1, x2, L_xfrac, L_yfrac, L_xstep, L_ystep, L_colormap); return; }\n    ds_xstep = L_xstep; ds_ystep = L_ystep; ds_xfrac = L_xfrac; ds_yfrac = L_yfrac; ds_colormap = L_colormap;\n    ds_y = y;\n    ds_x1 = x1;\n    ds_x2 = x2;', f)
    p.write_text(s[:b] + f + s[e:])
