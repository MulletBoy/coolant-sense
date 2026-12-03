#!/usr/bin/env python3
"""Coolant Sense v1 helper for Linux (Python 3, no dependencies).

  sense-tool.py read     coolant and air temperature, PowerBoard 5 V, pump RPM
  sense-tool.py diag     everything above plus raw ADC values and tach diagnostics
  sense-tool.py dfu      tell the running board to drop into its ROM bootloader for re-flashing

The board is found by its USB product string, so it works whatever USB ID it was built with.
Without root, install 70-coolant-sense.rules first.
"""
import fcntl, glob, os, struct, sys

PRODUCT = 'Coolant Sense v1'
NA = 0x7FFF


def _ioc(direction, nr, size):
    # _IOC(dir, 'H', nr, size) for hidraw
    return (direction << 30) | (size << 16) | (ord('H') << 8) | nr


def HIDIOCGFEATURE(size):
    return _ioc(3, 0x07, size)


def HIDIOCSFEATURE(size):
    return _ioc(3, 0x06, size)


def find_hidraw():
    found = []
    for dev in sorted(glob.glob('/sys/class/hidraw/hidraw*')):
        try:
            uevent = open(os.path.join(dev, 'device', 'uevent')).read()
        except OSError:
            continue
        if any(line.startswith('HID_NAME=') and line.endswith(PRODUCT) for line in uevent.splitlines()):
            found.append('/dev/' + os.path.basename(dev))
    if found:
        if len(found) > 1:
            print(f'Several boards found, using {found[0]}: {", ".join(found)}', file=sys.stderr)
        return found[0]
    sys.exit(f'No "{PRODUCT}" found. Is it plugged in and running its firmware (not the bootloader)?')


def read_diag():
    path = find_hidraw()
    buf = bytearray(33)
    buf[0] = 4                                         # report ID 4: diagnostics
    try:
        with open(path, 'rb+', buffering=0) as f:
            fcntl.ioctl(f, HIDIOCGFEATURE(len(buf)), buf, True)
    except PermissionError:
        sys.exit(f'No permission for {path}: install 70-coolant-sense.rules (see README) or run with sudo.')
    except OSError as e:
        sys.exit(f'Reading diagnostics from {path} failed ({e}). Older firmware? Re-flash the current build.')
    names = ('fw', 'vref', 't1', 'v5', 'ntc', 'vdda_mv', 'v5_mv', 't1_c', 'air_c', 'rpm', 'flags', 'vcal',
             'edges', 'glitches')
    d = dict(zip(names, struct.unpack('<14H', bytes(buf[1:29]))))
    d['path'] = path
    return d


def temp(x):
    return 'n/a' if x == NA else '%.1f °C' % (x / 100)


def read():
    d = read_diag()
    print(f'coolant   {temp(d["t1_c"])}')
    print(f'air       {temp(d["air_c"])}')
    print(f'5 V       {d["v5_mv"] / 1000:.2f} V' + ('' if d['flags'] & 1 else '   (PowerBoard off or not connected)'))
    print(f'pump      {d["rpm"]} rpm')


def diag():
    d = read_diag()
    print(f'{d["path"]}  firmware v{d["fw"]}')
    print(f'  raw ADC   vref {d["vref"]}  T1 {d["t1"]}  5V {d["v5"]}  air-NTC {d["ntc"]}  (VREFINT_CAL {d["vcal"]})')
    print(f'  VDDA      {d["vdda_mv"] / 1000:.3f} V')
    print(f'  PB 5V     {d["v5_mv"] / 1000:.3f} V   (PowerBoard {"on" if d["flags"] & 1 else "OFF"})')
    print(f'  T1        {temp(d["t1_c"])}')
    print(f'  air       {temp(d["air_c"])}')
    print(f'  pump      {d["rpm"]} rpm')
    print(f'  tach PA2  line {"HIGH" if d["flags"] & 16 else "LOW"}   edges {d["edges"]}'
          f'  (under 1 ms: {d["glitches"]})  [16-bit counters, wrap]')
    print(f'  BOOT btn  {"pressed" if d["flags"] & 8 else "released"}')


def dfu():
    path = find_hidraw()
    buf = bytearray(b'\x02DFU!')                       # report ID 2 + magic
    with open(path, 'rb+', buffering=0) as f:
        try:
            fcntl.ioctl(f, HIDIOCSFEATURE(len(buf)), buf)
        except OSError:
            pass                                       # the board resets mid-transfer; that's expected
    print('Sent. The board should re-appear as 0483:df11 (STM32 BOOTLOADER) within a few seconds.')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'read'
    {'read': read, 'diag': diag, 'dfu': dfu}.get(cmd, lambda: sys.exit(__doc__))()
