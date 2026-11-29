"""Autoroute bridge.kicad_pcb with Freerouting and check it with KiCad DRC.

Run from the kicad/ directory with KiCad's bundled Python (needs pcbnew), for example on macOS:

  KI=~/Applications/KiCad/KiCad.app/Contents
  FREEROUTING_JAR=~/Applications/KiCad/freerouting-1.9.0.jar PATH=$KI/MacOS:$PATH \
      $KI/Frameworks/Python.framework/Versions/Current/bin/python3 gen/route.py

Steps: net classes -> strip old tracks -> Specctra DSN -> Freerouting -> import SES -> refill planes -> DRC.
Reruns start from the placement again, so hand edits to tracks are lost; keep those in a copy.
Stages can be run alone: `route.py import check` reuses an existing bridge.ses.
"""
import json, os, re, subprocess, sys
import pcbnew

PCB, PRO, DSN, SES = 'bridge.kicad_pcb', 'bridge.kicad_pro', 'bridge.dsn', 'bridge.ses'
JAR = os.environ.get('FREEROUTING_JAR', 'freerouting.jar')
PASSES = os.environ.get('ROUTE_PASSES', '100')

# Tuning knobs. Widths in mm. Freerouting necks traces down at pads narrower than the trace.
# 'layers' is what the autorouter may put *traces* on. In1 is the GND plane and In2 the +3V3_B plane: only the
# plane's own net may touch its layer, so pads still drop a via into the plane but no signal ever cuts one.
OUTER = ['F.Cu', 'B.Cu']
CLASSES = {
    'Default': dict(layers=OUTER),
    # +5 V input path (USB-C / host header -> LDO) and the isolator's host-side supply
    'Power': dict(nets=['+5V_IN', '5V_HOST', 'VHOST'], layers=OUTER,
                  track_width=0.5, clearance=0.2, via_diameter=0.8, via_drill=0.4),
    # FPGA core rail; 0.3 = pad width at 0.5 mm pitch
    'Core': dict(nets=['+1V2'], layers=OUTER, track_width=0.3),
    'GndPlane': dict(nets=['GND'], layers=['F.Cu', 'In1.Cu', 'B.Cu'], track_width=0.3),
    'V33Plane': dict(nets=['+3V3_B'], layers=['F.Cu', 'In2.Cu', 'B.Cu'], track_width=0.3),
}
PLANE_LAYERS = {'In1.Cu': 'GND', 'In2.Cu': '+3V3_B'}


def set_netclasses():
    pro = json.load(open(PRO))
    ns = pro['net_settings']
    default = next(c for c in ns['classes'] if c['name'] == 'Default')
    ns['classes'] = [default] + [dict(default, name=name, **{k: v for k, v in c.items() if k not in ('nets', 'layers')})
                                 for name, c in CLASSES.items() if name != 'Default']
    ns['netclass_patterns'] = [{'netclass': name, 'pattern': n} for name, c in CLASSES.items() for n in c.get('nets', [])]
    json.dump(pro, open(PRO, 'w'), indent=2)


def patch_dsn():
    """Restrict each net class to its routing layers (Specctra use_layer, honoured by Freerouting)."""
    s = open(DSN).read()
    for name, c in CLASSES.items():
        dsn_name = 'kicad_default' if name == 'Default' else name
        s, n = re.subn(r'(\(class %s\b.*?\(circuit\n)' % re.escape(dsn_name),
                       lambda m: m.group(1) + '        (use_layer %s)\n' % ' '.join(c['layers']), s, count=1, flags=re.S)
        assert n == 1, 'class %s not found in DSN' % dsn_name
    open(DSN, 'w').write(s)


def strip_tracks(b):
    for t in list(b.GetTracks()):
        b.Remove(t)


def export():
    set_netclasses()
    b = pcbnew.LoadBoard(PCB)
    strip_tracks(b)                            # start from the bare placement every time
    assert pcbnew.ExportSpecctraDSN(b, DSN), 'DSN export failed'
    patch_dsn()


def route():
    if os.path.exists(SES):
        os.remove(SES)
    # Freerouting 1.9.0: 2.1.0 wrote zero-length paths into the session (lost stubs). 2.5.0 (needs Java 25) finishes
    # in 2 min but worse: 348 vias / 6.0 m vs 245 / 5.35 m, and six 0.12 mm necks below the 0.15 mm minimum.
    # -mt 1: the multi-threaded optimiser in 1.9.0 can leave clearance violations.
    subprocess.run(['java', '-jar', JAR, '-de', DSN, '-do', SES, '-mp', PASSES, '-mt', '1'],
                   stdout=open('freerouting.log', 'w'), stderr=subprocess.STDOUT, check=True)
    assert os.path.exists(SES), 'Freerouting wrote no session file, see freerouting.log'


def import_ses():
    b = pcbnew.LoadBoard(PCB)
    strip_tracks(b)
    assert pcbnew.ImportSpecctraSES(b, SES), 'SES import failed'
    pcbnew.SaveBoard(PCB, b)


def check():
    b = pcbnew.LoadBoard(PCB)
    stray = [t for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T
             and PLANE_LAYERS.get(t.GetLayerName(), t.GetNetname()) != t.GetNetname()]
    assert not stray, '%d foreign track segments on plane layers' % len(stray)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(PCB, b)
    vias = sum(1 for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T)
    segs = [t for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]
    print('segments %d  vias %d  length %.0f mm  unconnected %d' % (
        len(segs), vias, sum(pcbnew.ToMM(t.GetLength()) for t in segs), b.GetConnectivity().GetUnconnectedCount(False)))
    r = subprocess.run(['kicad-cli', 'pcb', 'drc', '--severity-all', '--format', 'json',
                        '-o', 'bridge-drc.json', PCB], capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip())
    d = json.load(open('bridge-drc.json'))
    count = lambda items: sorted(((t, sum(1 for v in items if v['type'] == t)) for t in {v['type'] for v in items}))
    print('DRC violations:', count(d.get('violations', [])))
    print('DRC unconnected:', len(d.get('unconnected_items', [])))


STAGES = {'export': export, 'route': route, 'import': import_ses, 'check': check}

if __name__ == '__main__':
    # Each stage runs in its own process: pcbnew's Python objects are unusable after a Specctra import.
    for stage in sys.argv[1:] or STAGES:
        if len(sys.argv) == 2:
            STAGES[stage]()
        else:
            subprocess.run([sys.executable, __file__, stage], check=True)
