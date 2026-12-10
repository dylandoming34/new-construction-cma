#!/usr/bin/env python3
"""Helper for the /comps command. Standard library only.

  geo.py locate "<subject address>" ["<address or lat,lon>" ...]
      Geocodes the subject (first argument) with the free US Census geocoder,
      then prints coordinates and straight-line miles from the subject for each
      other argument. A "lat,lon" argument is used as is.

  geo.py check <file.csv> <subject lat> <subject lon> [max miles, default 5]
      Checks a comps CSV against the app's columns: required fields present,
      prices and square footage are whole numbers, coordinates present, every
      community within the radius. Prints one line per community. Exit code 1
      if anything is wrong.
"""
import csv, json, math, sys, urllib.parse, urllib.request

HEAD = ['Community', 'Builder', 'Home Type', 'Product Line', 'Plan Name', 'Base Price',
        'Square Footage', 'Address', 'Source', 'Latitude', 'Longitude']

def miles(a, b):
    r = math.radians
    h = math.sin(r(b[0] - a[0]) / 2) ** 2 + math.cos(r(a[0])) * math.cos(r(b[0])) * math.sin(r(b[1] - a[1]) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))

def as_latlon(s):
    try:
        la, lo = (float(x) for x in s.split(','))
        if abs(la) <= 90 and abs(lo) <= 180:
            return la, lo
    except ValueError:
        pass
    return None

def geocode(addr):
    ll = as_latlon(addr)
    if ll:
        return ll
    u = 'https://geocoding.geo.census.gov/geocoder/locations/onelineaddress?' + urllib.parse.urlencode(
        {'address': addr, 'benchmark': 'Public_AR_Current', 'format': 'json'})
    m = json.load(urllib.request.urlopen(u, timeout=30))['result']['addressMatches']
    return (m[0]['coordinates']['y'], m[0]['coordinates']['x']) if m else None

def locate(args):
    subj = geocode(args[0])
    if not subj:
        sys.exit(f'Subject not found: {args[0]}  (try "lat,lon")')
    print(f'SUBJECT {args[0]} => {subj[0]:.6f},{subj[1]:.6f}')
    for a in args[1:]:
        ll = geocode(a)
        print(f'{a} => ' + (f'{ll[0]:.6f},{ll[1]:.6f}  {miles(subj, ll):.2f} mi' if ll else 'no match'))

def check(path, lat, lon, maxmi=5.0):
    subj, bad, comms = (float(lat), float(lon)), [], {}
    with open(path, newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    if not rows or list(rows[0].keys()) != HEAD:
        sys.exit('Header must be exactly: ' + ','.join(HEAD))
    for i, r in enumerate(rows, 2):
        for k in ('Community', 'Builder', 'Home Type', 'Plan Name', 'Base Price', 'Square Footage', 'Address', 'Source'):
            if not r[k].strip():
                bad.append(f'row {i}: {k} is empty')
        for k in ('Base Price', 'Square Footage'):
            if r[k].strip() and not r[k].strip().isdigit():
                bad.append(f'row {i}: {k} "{r[k]}" must be a whole number with no $ or commas')
        if r['Home Type'] not in ('Single-family', 'Townhome'):
            bad.append(f'row {i}: Home Type must be Single-family or Townhome')
        if not r['Source'].startswith('http'):
            bad.append(f'row {i}: Source must be the builder page URL')
        ll = as_latlon(f"{r['Latitude']},{r['Longitude']}")
        if not ll:
            bad.append(f'row {i}: Latitude/Longitude missing')
            continue
        c = comms.setdefault(r['Community'], {'ll': ll, 'n': 0, 'builder': r['Builder']})
        c['n'] += 1
    for name, c in sorted(comms.items(), key=lambda x: miles(subj, x[1]['ll'])):
        d = miles(subj, c['ll'])
        print(f'{d:5.2f} mi  {name} ({c["builder"]})  {c["n"]} plans' + ('  <-- OUTSIDE RADIUS' if d > maxmi else ''))
        if d > maxmi:
            bad.append(f'{name} is {d:.2f} mi away (max {maxmi})')
    print(f'{len(comms)} communities, {len(rows)} plans')
    if bad:
        print('PROBLEMS:\n  ' + '\n  '.join(bad))
        sys.exit(1)
    print('OK')

if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == 'locate':
        locate(sys.argv[2:])
    elif len(sys.argv) in (5, 6) and sys.argv[1] == 'check':
        check(*sys.argv[2:5], float(sys.argv[5]) if len(sys.argv) == 6 else 5.0)
    else:
        sys.exit(__doc__)
