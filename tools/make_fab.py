#!/usr/bin/env python3
"""Build JLCPCB BOM + CPL from the generator's part list and KiCad's position export,
and zip the Gerbers/drill files. Run after run.sh has exported into fab/."""
import csv, os, re, sys, zipfile
sys.path.insert(0, os.path.dirname(__file__))
import gen_board as G

ROOT = G.ROOT
FAB = os.path.join(ROOT, 'fab')


CENTROID_REFS = {'J1', 'J3'}   # through-hole connectors whose KiCad origin is pin 1
ROT_OVERRIDE = {'J1': 270, 'J3': 270, 'U3': 270}   # 90 deg clockwise each, from JLC's preview 2026-11-14


def rotations():
    # Package rotation corrections between KiCad and JLC's part models. Only the packages on this
    # board; each was checked in JLC's placement preview before ordering.
    return [(re.compile(r'^SOT-23'), -90.0), (re.compile(r'^TSSOP-'), 270.0)]


def main():
    parts = {p[0]: p for p in G.PARTS}
    # ---- BOM (grouped by value + footprint + LCSC)
    groups = {}
    for ref, fp, x, y, r, side, val, lcsc, nets in G.PARTS:
        if not lcsc:
            continue
        g = groups.setdefault((fp, lcsc), {'val': val, 'refs': []})   # one line per LCSC part
        g['refs'].append(ref)
        if len(val) > len(g['val']):
            g['val'] = val
    with open(os.path.join(FAB, 'jlc-bom.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #'])
        for (fp, lcsc), g in sorted(groups.items(), key=lambda kv: kv[1]['refs'][0]):
            refs = sorted(g['refs'], key=lambda s: (re.sub(r'\d', '', s), int(re.sub(r'\D', '', s) or 0)))
            w.writerow([g['val'], ','.join(refs), fp, lcsc])
    # ---- CPL from KiCad pos export
    rules = rotations()
    # JLC wants the part centre; KiCad's pos export gives the footprint origin (pin 1 for
    # pin headers/sockets). Use the centroid of the part's pads instead.
    for prt in G.PARTS:
        G.place(*prt)
    cent = {}
    for ref in parts:
        pts = [v for k, v in G.PADPOS.items() if k.split('.')[0] == ref]
        if pts:
            cent[ref] = (sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts))
    rows = list(csv.DictReader(open(os.path.join(FAB, 'pos.csv'))))
    with open(os.path.join(FAB, 'jlc-cpl.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        for r in rows:
            ref = r['Ref']
            if ref not in parts or not parts[ref][7]:
                continue
            rot = float(r['Rot']) % 360
            pkg = r['Package']
            for rx, corr in rules:
                if rx.search(pkg):
                    rot = (rot + corr) % 360
                    break
            px, py = r['PosX'], r['PosY']
            if ref in CENTROID_REFS and ref in cent:
                cx, cy = cent[ref]
                px, py = '%.4f' % (G.ORIGIN[0] + cx), '%.4f' % (-(G.ORIGIN[1] + cy))
            rot = (rot + ROT_OVERRIDE.get(ref, 0)) % 360
            w.writerow([ref, px + 'mm', py + 'mm',
                        'Top' if r['Side'] == 'top' else 'Bottom', '%g' % rot])
    # ---- gerber zip
    zp = os.path.join(FAB, 'coolant-sense-gerbers.zip')
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        gd = os.path.join(FAB, 'gerbers')
        for fn in sorted(os.listdir(gd)):
            zi = zipfile.ZipInfo(fn, date_time=(2026, 1, 1, 0, 0, 0))   # fixed date: reproducible zip
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, open(os.path.join(gd, fn), 'rb').read())
    print('BOM groups', len(groups), '| CPL rows', sum(1 for _ in open(os.path.join(FAB, 'jlc-cpl.csv'))) - 1,
          '| zip', os.path.getsize(zp), 'bytes')


if __name__ == '__main__':
    main()
