#!/usr/bin/env python3
"""Home type check: decide, from recorded clues, whether each plan's home type is confirmed.
Standard library only.

  typecheck.py scan <saved page> [--plan "Plan Name"]
      Print candidate clues found in a saved builder page: home-type wording (with context),
      schema.org types and any plan width. A helper only: a person reads the output and
      records the clues that really belong to the plan.

  typecheck.py csv <research.csv> <clues.csv> [--dry-run]
      Fill the Type Check and Type Note columns of a /sweep or /comps research CSV (adding
      them if missing), correcting Home Type where the clues clearly say so. Run it before
      merge.py.

  typecheck.py master <clues.csv> [--dry-run]
      The same check for every active plan in master/comps.js.

Clues CSV header (one row per clue):
  Community,Builder,Plan Name,Clue,Points To,Detail,Source

  Clue is one of
    wording    the builder's page says townhome, townhouse, attached, end unit, interior
               unit or shared wall (or single-family, detached) about this plan
    data       structured data the page includes, specific to the plan (for example a
               schema.org Townhouse or SingleFamilyResidence type, or the builder's own home
               type field). A value the builder puts on every page whatever the home type
               does not count.
    width      plan width, where listed: 26 ft or less points to Townhome, 30 ft or more to
               Single-family
    community  the community sells only one home type and the builder's page says so
    image      the plan's elevation image shows attached units in a row (Townhome) or a
               standalone house (Single-family). Only gathered when the other clues are
               fewer than two or disagree.
  Points To is Single-family or Townhome. Detail quotes the page; Source is its URL.

Rules:
- Each kind of clue counts once per plan.
- Two or more kinds agree and none disagree: "auto" (shown as Auto-verified), with the clues
  listed. If they agree on the other home type, Home Type is corrected and the note records
  the old type, the new type and the clues.
- Clues disagree, or fewer than two: "review" (Needs review) with the reason. Home Type is
  left as it is.
- A plan name a builder sells as different home types in different communities is flagged
  for review in each of them.
- "verified" marks (a person confirmed the type) are never changed.
"""
import argparse, collections, csv, datetime, html, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from merge import load_master, write_master, norm, key, TYPES, HEAD, OPT  # noqa: E402

CLUES = ['wording', 'data', 'width', 'community', 'image']
CLUE_HEAD = ['Community', 'Builder', 'Plan Name', 'Clue', 'Points To', 'Detail', 'Source']
LABEL = {'wording': 'page wording', 'data': 'structured data', 'width': 'plan width',
         'community': 'one-type community', 'image': 'elevation image'}


def builder_family(b):
    """'Pulte' and 'Pulte Homes' are the same builder."""
    return re.sub(r'\b(homes?|residential|communities|construction|builders?|group|inc|llc)\b\.?',
                  '', norm(b)).strip()


def read_clues(path):
    with open(path, newline='', encoding='utf-8-sig') as f:
        rd = csv.DictReader(f)
        if [h.strip() for h in rd.fieldnames or []] != CLUE_HEAD:
            sys.exit('Clues header must be exactly: ' + ','.join(CLUE_HEAD))
        rows = list(rd)
    bad, out = [], collections.defaultdict(list)
    for i, r in enumerate(rows, 2):
        r = {k: (v or '').strip() for k, v in r.items()}
        if r['Clue'] not in CLUES:
            bad.append(f'row {i}: Clue must be one of {", ".join(CLUES)}')
        if r['Points To'] not in TYPES:
            bad.append(f'row {i}: Points To must be Single-family or Townhome')
        if not r['Detail']:
            bad.append(f'row {i}: Detail must quote or describe what was seen')
        out[(key(r['Community'], r['Builder']), norm(r['Plan Name']))].append(r)
    if bad:
        sys.exit('Problems in the clues file:\n  ' + '\n  '.join(bad))
    return out


def decide(plan_type, clues):
    """Return (check, note, new_type)."""
    kinds = collections.defaultdict(dict)        # type -> {kind: detail}
    for c in clues:
        kinds[c['Points To']].setdefault(c['Clue'], c['Detail'])
    def lst(t):
        return '; '.join(f'{LABEL[k]}: {d}' for k, d in sorted(kinds[t].items(), key=lambda x: CLUES.index(x[0])))
    types = [t for t in TYPES if kinds[t]]
    if len(types) == 2:
        return 'review', ('Clues disagree. ' + ' | '.join(f'{t}: {lst(t)}' for t in types)
                          + f'. Recorded as {plan_type.lower()}.'), plan_type
    if not types:
        return 'review', f'No home-type clue found on the builder\'s pages. Recorded as {plan_type.lower()}.', plan_type
    t = types[0]
    if len(kinds[t]) < 2:
        return 'review', (f'Only one clue ({lst(t)}), pointing to {t.lower()}. '
                          f'Recorded as {plan_type.lower()}.'), plan_type
    if t == plan_type:
        return 'auto', f'{t}: {lst(t)}.', plan_type
    return 'auto', f'Corrected from {plan_type.lower()} to {t.lower()}. {t}: {lst(t)}.', t


def run(plans, clues):
    """plans: list of dicts with community, builder, plan, homeType, typeCheck, typeNote.
    Updates them in place; returns a report."""
    rep = collections.Counter(); corrected, missing = [], []
    for p in plans:
        if p.get('typeCheck') == 'verified':
            rep['verified'] += 1
            continue
        cl = clues.get((key(p['community'], p['builder']), norm(p['plan'])), [])
        if not cl:
            missing.append(p)
        chk, note, new = decide(p['homeType'], cl)
        if new != p['homeType']:
            corrected.append((p, p['homeType'], new, note))
            p['homeType'] = new
        p['typeCheck'], p['typeNote'] = chk, note
    # the same plan name sold as different home types by one builder
    groups = collections.defaultdict(list)
    for p in plans:
        groups[(builder_family(p['builder']), norm(p['plan']))].append(p)
    conflicts = []
    for g in groups.values():
        if len({p['homeType'] for p in g}) > 1:
            conflicts.append(g)
            for p in g:
                others = '; '.join(f'{o["homeType"].lower()} at {o["community"]}' for o in g if o is not p)
                if p.get('typeCheck') != 'verified':
                    p['typeCheck'] = 'review'
                    p['typeNote'] = (p['typeNote'] + f' The same builder sells a plan named {p["plan"]} as {others}.').strip()
    for p in plans:
        if p.get('typeCheck') != 'verified':
            rep[p['typeCheck']] += 1
    return rep, corrected, conflicts, missing


def report(rep, corrected, conflicts, missing):
    print(f'Auto-verified: {rep["auto"]}   Needs review: {rep["review"]}   Verified by a person (kept): {rep["verified"]}')
    if corrected:
        print('Home type corrected:')
        for p, old, new, note in corrected:
            print(f'  {p["community"]} ({p["builder"]}) {p["plan"]}: {old} -> {new}. {note}')
    if conflicts:
        print('Same plan name, different home types:')
        for g in conflicts:
            print('  ' + g[0]['plan'] + ': ' + '; '.join(f'{p["homeType"]} at {p["community"]} ({p["builder"]})' for p in g))
    if missing:
        print(f'No clues recorded for {len(missing)} plans (marked Needs review).')


def cmd_scan(a):
    s = open(a.page, errors='replace').read()
    types = collections.Counter(re.findall(r'"@type"\s*:\s*\[?[^\]"]*"(SingleFamilyResidence|Townhouse|House|Apartment)"', s))
    print('schema.org types:', dict(types) or 'none')
    t = html.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ',
                      re.sub(r'(?is)<(script|style|nav|header|footer)\b.*?</\1>', '', s))))
    pat = (r'(?i)\b(town ?homes?|town ?houses?|attached|end[- ]units?|interior[- ]units?|shared walls?|'
           r'single[- ]family|detached|multi-?family)\b')
    seen = set()
    for m in re.finditer(pat, t):
        ctx = t[max(0, m.start() - 70):m.end() + 70]
        if a.plan and a.plan.lower() not in ctx.lower() and not a.all:
            continue
        if ctx not in seen:
            seen.add(ctx); print('  …' + ctx + '…')
    for m in re.finditer(r"(?i)(?:width|wide)[^.]{0,25}?\d{2}(?:\.\d)?\s*(?:ft|'|feet|’)|\d{2}(?:\.\d)?\s*(?:ft|'|’)\s*wide", t):
        print('  width:', m.group(0))


def cmd_csv(a):
    with open(a.csv, newline='', encoding='utf-8-sig') as f:
        rows = list(csv.reader(f))
    head = [h.strip() for h in rows[0]]
    if head not in (HEAD, HEAD + OPT):
        sys.exit('Not a research CSV (header must be the merge.py header).')
    if head == HEAD:
        rows = [head + OPT] + [r + ['', ''] for r in rows[1:]]
    plans = [{'community': r[0], 'builder': r[1], 'homeType': r[2], 'plan': r[4],
              'typeCheck': r[11].lower(), 'typeNote': r[12], '_r': r} for r in rows[1:]]
    out = run(plans, read_clues(a.clues))
    for p in plans:
        p['_r'][2], p['_r'][11], p['_r'][12] = p['homeType'], p['typeCheck'], p['typeNote']
    report(*out)
    if a.dry_run:
        print('DRY RUN: nothing written.'); return
    with open(a.csv, 'w', newline='') as f:
        csv.writer(f).writerows(rows)
    print('Wrote ' + a.csv)


def cmd_master(a):
    m = load_master()
    plans = []
    for c in m['communities']:
        if c['status'] != 'active':
            continue
        for p in c['plans']:
            plans.append({'community': c['community'], 'builder': c['builder'], 'homeType': p['homeType'],
                          'plan': p['plan'], 'typeCheck': p.get('typeCheck', ''), 'typeNote': p.get('typeNote', ''), '_p': p})
    out = run(plans, read_clues(a.clues))
    for p in plans:
        p['_p']['homeType'], p['_p']['typeCheck'], p['_p']['typeNote'] = p['homeType'], p['typeCheck'], p['typeNote']
    report(*out)
    if a.dry_run:
        print('DRY RUN: nothing written.'); return
    m['updated'] = datetime.date.today().isoformat()
    write_master(m)
    print('Wrote master/comps.js')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    s = sp.add_parser('scan'); s.add_argument('page'); s.add_argument('--plan'); s.add_argument('--all', action='store_true')
    s.set_defaults(f=cmd_scan)
    s = sp.add_parser('csv'); s.add_argument('csv'); s.add_argument('clues'); s.add_argument('--dry-run', action='store_true')
    s.set_defaults(f=cmd_csv)
    s = sp.add_parser('master'); s.add_argument('clues'); s.add_argument('--dry-run', action='store_true')
    s.set_defaults(f=cmd_master)
    a = ap.parse_args(); a.f(a)


if __name__ == '__main__':
    main()
