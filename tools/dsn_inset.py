#!/usr/bin/env python3
"""Shrink the Specctra boundary by INSET (DSN units, um) so Freerouting keeps
copper >= 0.3 mm from the board edge (its own clearance is 0.15 mm)."""
import re, sys
INSET = 150
p = sys.argv[1]
s = open(p).read()
m = re.search(r'\(boundary\s*\(path pcb 0\s+([-\d.\s]+)\)', s)
nums = [float(v) for v in m.group(1).split()]
xs, ys = nums[0::2], nums[1::2]
x0, x1, y0, y1 = min(xs) + INSET, max(xs) - INSET, min(ys) + INSET, max(ys) - INSET
new = f'(boundary\n      (path pcb 0  {x1:g} {y0:g}  {x0:g} {y0:g}  {x0:g} {y1:g}  {x1:g} {y1:g}  {x1:g} {y0:g})'
s = s[:m.start()] + new + s[m.end():]
open(p, 'w').write(s)
print('boundary inset', INSET, 'um:', x0, x1, y0, y1)
