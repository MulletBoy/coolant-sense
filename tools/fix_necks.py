#!/usr/bin/env python3
"""Post-Freerouting clean-up on coolant-sense.kicad_pcb:
 - widen unlocked tracks narrower than MIN to MIN (Freerouting neck-down)
 - drop unlocked vias whose connecting tracks are all on one layer (redundant)"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from sexp import parse, dump, first
MIN = 0.15
p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'coolant-sense.kicad_pcb')
b = parse(open(p).read())
segs = [e for e in b if isinstance(e, list) and e and e[0] == 'segment']
n_w = 0
for e in segs:
    w = first(e, 'width')
    if w and float(w[1]) < MIN - 1e-6:
        w[1] = MIN
        n_w += 1
def key(x, y):
    return (round(float(x), 3), round(float(y), 3))
ends = {}
for e in segs:
    lay = first(e, 'layer')[1]
    for k in ('start', 'end'):
        pt = first(e, k)
        ends.setdefault(key(pt[1], pt[2]), set()).add(lay)
keep, n_v = [], 0
for e in b:
    if isinstance(e, list) and e and e[0] == 'via' and not first(e, 'locked'):
        at = first(e, 'at')
        if len(ends.get(key(at[1], at[2]), set())) <= 1:
            n_v += 1
            continue
    keep.append(e)
open(p, 'w').write(dump(keep) + '\n')
print('widened', n_w, 'tracks; removed', n_v, 'one-layer vias')
