import sys, os, json, pcbnew
import design as D
OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
os.makedirs(OUT, exist_ok=True)
MM = pcbnew.FromMM
FPDIR = '/usr/share/kicad/footprints/%s.pretty'
print("start", flush=True)
b = pcbnew.BOARD()
b.SetCopperLayerCount(4)
ds = b.GetDesignSettings()
ds.SetBoardThickness(MM(1.6))
nc = ds.m_NetSettings.m_DefaultNetClass
nc.SetClearance(MM(0.15)); nc.SetTrackWidth(MM(0.2)); nc.SetViaDiameter(MM(0.6)); nc.SetViaDrill(MM(0.3))
ds.m_TrackMinWidth = MM(0.15); ds.m_MinClearance = MM(0.15); ds.m_ViasMinSize = MM(0.5); ds.m_MinThroughDrill = MM(0.3)
nets = {}
def net(name):
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(b, name); b.Add(n); nets[name] = n
    return nets[name]
fps = {}
for p in D.P:
    fp = pcbnew.FootprintLoad(FPDIR % p['fp'][0], p['fp'][1])
    assert fp, p['fp']
    fp.SetReference(p['ref']); fp.SetValue(p['value'])
    fp.SetFPID(pcbnew.LIB_ID(p['fp'][0], p['fp'][1]))
    x, y, rot = p['pos']
    fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); fp.SetOrientationDegrees(rot)
    padnums = set()
    for pad in fp.Pads():
        num = pad.GetNumber(); padnums.add(num)
        if num in p['pins']: pad.SetNet(net(p['pins'][num]))
    missing = set(p['pins']) - padnums
    assert not missing, (p['ref'], 'pins without pads', missing, sorted(padnums))
    fp.Value().SetVisible(False)
    b.Add(fp); fps[p['ref']] = fp
print("fps done", flush=True)
for i, (x, y) in enumerate(D.HOLES):
    fp = pcbnew.FootprintLoad(FPDIR % 'MountingHole', 'MountingHole_3.2mm_M3')
    fp.SetReference('H%d' % (i + 1)); fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    fp.Reference().SetVisible(False); b.Add(fp)
print("holes done", flush=True)
W, H = D.BOARD
pts = [(0, 0), (W, 0), (W, H), (0, H)]
for i in range(4):
    s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetLayer(pcbnew.Edge_Cuts)
    s.SetStart(pcbnew.VECTOR2I(MM(pts[i][0]), MM(pts[i][1]))); s.SetEnd(pcbnew.VECTOR2I(MM(pts[(i+1)%4][0]), MM(pts[(i+1)%4][1])))
    s.SetWidth(MM(0.1)); b.Add(s)
def zone(netname, layer, rect, prio=0):
    z = pcbnew.ZONE(b); z.SetLayer(layer); z.SetNet(net(netname)); z.SetAssignedPriority(prio)
    o = z.Outline(); o.NewOutline()
    x0, y0, x1, y1 = rect
    for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]: o.Append(MM(x), MM(y))
    z.SetLocalClearance(MM(0.2)); z.SetMinThickness(MM(0.2)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.25)); z.SetThermalReliefSpokeWidth(MM(0.3))
    b.Add(z); return z
zone('GND', pcbnew.In1_Cu, (0.5, 0.5, W - 0.5, H - 0.5))
zone('+3V3_B', pcbnew.In2_Cu, (0.5, 0.5, W - 0.5, H - 0.5))
for txt, x, y, sz in [('AcceleRAID 160 flash bridge  rev A DRAFT - not for fabrication', 60, 78.3, 1.2),
                      ('STOCK <  SW1  > SRAM', 60, 11.2, 1.0), ('TO CARD FOOT (J1)', 3.2, 40, 1.0)]:
    t = pcbnew.PCB_TEXT(b); t.SetText(txt); t.SetLayer(pcbnew.F_SilkS)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); t.SetTextSize(pcbnew.VECTOR2I(MM(sz), MM(sz))); t.SetTextThickness(MM(sz * 0.15))
    if txt.startswith('TO CARD'): t.SetTextAngleDegrees(90)
    b.Add(t)
print("zones+text done", flush=True)
# courtyard overlap check
boxes = []
for ref, fp in fps.items():
    bb = fp.GetBoundingBox(False, False)
    boxes.append((ref, bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
print("boxes done", flush=True)
bad = 0
for i in range(len(boxes)):
    r, l, t, rr, bt = boxes[i]
    if l < 0 or t < 0 or rr > MM(W) or bt > MM(H): print('OFF BOARD', r, [pcbnew.ToMM(v) for v in (l, t, rr, bt)]); bad += 1
    for j in range(i + 1, len(boxes)):
        r2, l2, t2, rr2, bt2 = boxes[j]
        if l < rr2 and l2 < rr and t < bt2 and t2 < bt:
            print('OVERLAP', r, r2, [round(pcbnew.ToMM(v), 1) for v in (l, t, rr, bt)], [round(pcbnew.ToMM(v), 1) for v in (l2, t2, rr2, bt2)]); bad += 1
print('placement problems:', bad)
pcbnew.SaveBoard(OUT + '/bridge.kicad_pcb', b)
print('saved', len(fps), 'footprints', len(nets), 'nets')
