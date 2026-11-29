import pcbnew, json, csv, sys
import design as D
MM = pcbnew.FromMM
pro = {"meta": {"filename": "bridge.kicad_pro", "version": 1},
       "board": {"design_settings": {"rules": {"min_clearance": 0.15, "min_track_width": 0.15, "min_via_diameter": 0.5,
                                               "min_through_hole_diameter": 0.3, "min_copper_edge_clearance": 0.3}}},
       "net_settings": {"classes": [{"name": "Default", "clearance": 0.15, "track_width": 0.2, "via_diameter": 0.6,
                                     "via_drill": 0.3, "microvia_diameter": 0.3, "microvia_drill": 0.1,
                                     "diff_pair_width": 0.2, "diff_pair_gap": 0.25, "bus_width": 12, "wire_width": 6,
                                     "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)",
                                     "schematic_color": "rgba(0, 0, 0, 0.000)"}],
                        "meta": {"version": 3}},
       "schematic": {"legacy_lib_dir": "", "legacy_lib_list": []}, "sheets": [], "text_variables": {}}
json.dump(pro, open('out/bridge.kicad_pro', 'w'), indent=2)
open('out/sym-lib-table', 'w').write('(sym_lib_table\n  (lib (name "bridge")(type "KiCad")(uri "${KIPRJMOD}/bridge.kicad_sym")(options "")(descr "Flash bridge custom symbols"))\n)\n')
b = pcbnew.LoadBoard('out/bridge.kicad_pcb')
nc = b.GetDesignSettings().m_NetSettings.m_DefaultNetClass
print('netclass from project: clearance %.2f track %.2f via %.2f' % (pcbnew.ToMM(nc.GetClearance()), pcbnew.ToMM(nc.GetTrackWidth()), pcbnew.ToMM(nc.GetViaDiameter())))
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard('out/bridge.kicad_pcb', b)
print('dsn:', pcbnew.ExportSpecctraDSN(b, 'out/bridge.dsn'))
# PCB vs design cross-check
want = {(p['ref'], pin): net for p in D.P for pin, net in p['pins'].items()}
bad = 0; n = 0
for fp in b.GetFootprints():
    for pad in fp.Pads():
        k = (fp.GetReference(), pad.GetNumber()); n += 1
        if want.get(k, '') != pad.GetNetname(): bad += 1; print('PCB net mismatch', k, want.get(k), pad.GetNetname())
print('pads', n, 'mismatches', bad)
print('ratsnest (unrouted connections):', b.GetConnectivity().GetUnconnectedCount(False))
with open('out/bridge-bom.csv', 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['ref', 'value', 'footprint', 'mpn', 'note'])
    for p in D.P: w.writerow([p['ref'], p['value'], '%s:%s' % p['fp'], p['mpn'], p['note']])
