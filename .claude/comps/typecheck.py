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

  typecheck.py master <clues.csv> [--only-review] [--dry-run]
      The same check for every active plan in master/comps.js. With --only-review, only plans
      marked Needs review (or not yet checked) are rechecked; every other mark is kept. The
      clues file must then hold all clues for those plans, old and new.

  typecheck.py library <research.csv>
      List the plans in a research CSV that match the builder plan library (below), so a
      sweep can skip the elevation image for plans that already have two agreeing clues.

  typecheck.py verify --community "Name" --builder "Builder" [--plan "Plan" ...]
                      --note "who confirmed it, how and when" [--type Townhome|Single-family] [--dry-run]
      Mark plans in the master "verified" because a person confirmed the home type (all of the
      community's active plans when no --plan is given). With --type, a plan recorded as the
      other type is corrected and reported.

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
    aggregator an aggregator listing (Jome, NewHomeSource, Zillow) gives the plan's home type.
               A supporting clue only: it never confirms a plan on its own (an aggregator plus
               one builder-site clue is two agreeing clues), and aggregators are never a price
               source.
  Points To is Single-family or Townhome. Detail quotes the page; Source is its URL.

  One more kind of clue is added by this script, never written in the clues CSV:
    library    the builder plan library: a plan marked "verified" (by a person) or "auto"
               (Auto-verified) in the master as stored before this run, from the same builder (Pulte and Pulte Homes are one builder), with the same
               plan name, the same product line (series) and square footage within 50 sf. A
               product line left blank on either side (not recorded) matches any line.
               A plan of the same name in a different product line is not a match: builders
               such as Pulte sell one plan name in both townhome and single-family series.
               It counts as one clue toward the matched plan's home type; a match that
               disagrees with the plan's other clues sends it to review.

Rules:
- Each kind of clue counts once per plan.
- Two or more kinds agree and none disagree: "auto" (shown as Auto-verified), with the clues
  listed. If they agree on the other home type, Home Type is corrected and the note records
  the old type, the new type and the clues.
- Image-verified ("image"): the elevation image is the only clue, it clearly shows the recorded
  home type, and every plan in that community is recorded as that same type.
- Clues disagree, or fewer than two otherwise: "review" (Needs review) with the reason. Home
  Type is left as it is.
- A plan name a builder sells as different home types in the same product line is flagged
  for review in each community. The same name in different product lines (Pulte's Townes and
  Reserve series) is listed in the report but not flagged.
- Builder plan library: a match with a verified plan (same builder, name and product line,
  square footage within 50 sf) is one clue; see "library" above.
- "verified" marks (a person confirmed the type) are never changed.
"""
import argparse, collections, csv, datetime, html, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from merge import load_master, write_master, norm, key, TYPES, HEAD, OPT  # noqa: E402

CLUES = ['wording', 'data', 'width', 'community', 'image', 'aggregator']   # kinds a clues CSV may record
ORDER = ['library'] + CLUES
LIB_SF = 50   # square footage tolerance for a plan library match
LIB_MARKS = {'verified': 'verified', 'auto': 'auto-verified'}   # marks that seed the library
CLUE_HEAD = ['Community', 'Builder', 'Plan Name', 'Clue', 'Points To', 'Detail', 'Source']
LABEL = {'wording': 'page wording', 'data': 'structured data', 'width': 'plan width',
         'community': 'one-type community', 'image': 'elevation image',
         'library': 'builder plan library', 'aggregator': 'aggregator listing'}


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
        # the repo is public: a Source is the builder's web address, never a path on this computer
        # ("local-image:<name>" marks an image clue from before Dec 10, 2026 whose local path was removed)
        if r['Source'] and not re.match(r'https?://|local-image:[^/\\]*$', r['Source']):
            bad.append(f'row {i}: Source must be the builder page or image URL (http/https), not a local path: {r["Source"][:60]}')
        if re.search(r'(?i)file:|/Users/|/private/|/tmp/|scratchpad', r['Source'] + ' ' + r['Detail']):
            bad.append(f'row {i}: contains a local file path; use the builder\'s image URL instead')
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
        return '; '.join(f'{LABEL[k]}: {d}' for k, d in sorted(kinds[t].items(), key=lambda x: ORDER.index(x[0])))
    types = [t for t in TYPES if kinds[t]]
    if len(types) == 2:
        return 'review', ('Clues disagree. ' + ' | '.join(f'{t}: {lst(t)}' for t in types)
                          + f'. Recorded as {plan_type.lower()}.'), plan_type
    if not types:
        return 'review', f'No home-type clue found on the builder\'s pages. Recorded as {plan_type.lower()}.', plan_type
    t = types[0]
    if set(kinds[t]) == {'aggregator'}:
        return 'review', (f'Only an aggregator listing ({lst(t)}), pointing to {t.lower()}; an aggregator '
                          f'never confirms a home type on its own. Recorded as {plan_type.lower()}.'), plan_type
    if len(kinds[t]) < 2:
        return 'review', (f'Only one clue ({lst(t)}), pointing to {t.lower()}. '
                          f'Recorded as {plan_type.lower()}.'), plan_type
    if t == plan_type:
        return 'auto', f'{t}: {lst(t)}.', plan_type
    return 'auto', f'Corrected from {plan_type.lower()} to {t.lower()}. {t}: {lst(t)}.', t


def library(extra=()):
    """The builder plan library: every plan marked verified or auto (Auto-verified) in the master's
    active communities as stored, plus any given plans already so marked. Built before a run
    changes any mark, so a run never feeds on its own results.
    Key: (builder family, plan name, product line)."""
    lib = collections.defaultdict(list)
    seen = set()
    rows = []
    for c in load_master()['communities']:
        if c['status'] != 'active':
            continue
        for p in c['plans']:
            rows.append({'community': c['community'], 'builder': c['builder'], 'plan': p['plan'], 'line': p.get('line', ''),
                         'sqft': p['sqft'], 'homeType': p['homeType'], 'typeCheck': p.get('typeCheck', '')})
    for p in list(rows) + list(extra):
        if p.get('typeCheck') not in LIB_MARKS:
            continue
        k = (key(p['community'], p['builder']), norm(p['plan']))
        if k in seen:
            continue
        seen.add(k)
        lib[(builder_family(p['builder']), norm(p['plan']), line_norm(p.get('line', '')))].append(dict(p))
    return lib


def line_norm(line):
    """Product line for library matching: 'Sterling Collection' and 'Sterling' are the same line."""
    return norm(re.sub(r'(?i)\b(collection|series)\b', '', line or ''))


def lib_matches(p, lib):
    """Same builder, plan name and product line, square footage within LIB_SF. A blank product line
    (not recorded) matches any line; two different recorded lines never match."""
    out = []
    fam, name, ln = builder_family(p['builder']), norm(p['plan']), line_norm(p.get('line', ''))
    cands = [v for (f, n, l), vs in lib.items() if f == fam and n == name and (l == ln or not l or not ln) for v in vs]
    for v in cands:
        if key(v['community'], v['builder']) == key(p['community'], p['builder']):
            continue   # itself, or another plan of the same name in the same community
        try:
            if abs(int(v['sqft']) - int(p['sqft'])) <= LIB_SF:
                out.append(v)
        except (TypeError, ValueError):
            pass
    return out


def lib_clues(p, lib):
    return [{'Clue': 'library', 'Points To': v['homeType'],
             'Detail': (f'matches the {LIB_MARKS[v["typeCheck"]]} {v["plan"]} at {v["community"]} ({v["builder"]}'
                        + (f', {v["line"]}' if v.get('line') else '') + f', {int(v["sqft"]):,} sf), a {v["homeType"].lower()}'),
             'Source': ''} for v in lib_matches(p, lib)]


def run(plans, clues, group=None, lib=None):
    """plans: list of dicts with community, builder, plan, line, sqft, homeType, typeCheck, typeNote.
    group(p) gives the community a plan belongs to. Updates plans in place; returns a report."""
    group = group or (lambda p: key(p['community'], p['builder']))
    lib = library(plans) if lib is None else lib
    rep = collections.Counter(); corrected, missing = [], []
    kinds_of = {}
    for p in plans:
        if p.get('typeCheck') == 'verified':
            rep['verified'] += 1
            continue
        cl = clues.get((key(p['community'], p['builder']), norm(p['plan'])), []) + lib_clues(p, lib)
        if not cl:
            missing.append(p)
        chk, note, new = decide(p['homeType'], cl)
        kinds_of[id(p)] = {(c['Clue'], c['Points To']) for c in cl}
        if new != p['homeType']:
            corrected.append((p, p['homeType'], new, note))
            p['homeType'] = new
        p['typeCheck'], p['typeNote'] = chk, note
    # image-verified: the image is the only clue, it agrees, and the community sells one type
    types_in = collections.defaultdict(set)
    for p in plans:
        types_in[group(p)].add(p['homeType'])
    for p in plans:
        k = kinds_of.get(id(p), set())
        if p.get('typeCheck') == 'review' and k == {('image', p['homeType'])} and len(types_in[group(p)]) == 1:
            img = next(c['Detail'] for c in clues.get((key(p['community'], p['builder']), norm(p['plan'])), []) if c['Clue'] == 'image')
            p['typeCheck'] = 'image'
            p['typeNote'] = f'{p["homeType"]}: {img}; every plan in this community is recorded as {p["homeType"].lower()}.'
    # the same plan name sold as different home types by one builder: review when it is the same
    # product line; across different lines (Pulte's Townes vs. Reserve) it is only reported
    groups = collections.defaultdict(list)
    for p in plans:
        groups[(builder_family(p['builder']), norm(p['plan']))].append(p)
    conflicts = []
    for g in groups.values():
        if len({p['homeType'] for p in g}) > 1:
            conflicts.append(g)
            for p in g:
                if len({o['homeType'] for o in g if norm(o.get('line', '')) == norm(p.get('line', ''))}) < 2:
                    continue
                others = '; '.join(f'{o["homeType"].lower()} at {o["community"]}' for o in g if o is not p)
                if p.get('typeCheck') != 'verified':
                    p['typeCheck'] = 'review'
                    p['typeNote'] = (p['typeNote'] + f' The same builder sells a plan named {p["plan"]} as {others}.').strip()
    for p in plans:
        if p.get('typeCheck') != 'verified':
            rep[p['typeCheck']] += 1
    return rep, corrected, conflicts, missing


def report(rep, corrected, conflicts, missing):
    print(f'Auto-verified: {rep["auto"]}   Image-verified: {rep["image"]}   Needs review: {rep["review"]}   Verified by a person (kept): {rep["verified"]}')
    if corrected:
        print('Home type corrected:')
        for p, old, new, note in corrected:
            print(f'  {p["community"]} ({p["builder"]}) {p["plan"]}: {old} -> {new}. {note}')
    if conflicts:
        print('Same plan name, different home types (review only when the product line is the same too):')
        for g in conflicts:
            print('  ' + g[0]['plan'] + ': ' + '; '.join(f'{p["homeType"]} at {p["community"]} ({p["builder"]}'
                                                       + (f', {p["line"]}' if p.get('line') else '') + ')' for p in g))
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
    plans = [{'community': r[0], 'builder': r[1], 'homeType': r[2], 'line': r[3], 'plan': r[4], 'sqft': r[6],
              'typeCheck': r[11].lower(), 'typeNote': r[12], '_r': r} for r in rows[1:]]
    # a plan a person verified in the master stays verified (same community, builder and plan name)
    ver = {}
    for c in load_master()['communities']:
        for mp in c['plans']:
            if mp.get('typeCheck') == 'verified':
                ver[(key(c['community'], c['builder']), norm(mp['plan']))] = mp
    for p in plans:
        mp = ver.get((key(p['community'], p['builder']), norm(p['plan'])))
        if mp and p['typeCheck'] != 'verified':
            p['homeType'], p['typeCheck'], p['typeNote'] = mp['homeType'], 'verified', mp.get('typeNote', '')
    out = run(plans, read_clues(a.clues), group=lambda p: key(p['community'], p['builder']))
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
                          'plan': p['plan'], 'line': p.get('line', ''), 'sqft': p['sqft'], 'typeCheck': p.get('typeCheck', ''), 'typeNote': p.get('typeNote', ''), '_p': p})
    before = {id(p): p['typeNote'] for p in plans}
    keep = {id(p): (p['homeType'], p['typeCheck'], p['typeNote']) for p in plans
            if a.only_review and p['typeCheck'] not in ('review', '')}
    out = run(plans, read_clues(a.clues))
    for p in plans:   # --only-review: every plan that wasn't in review keeps its mark
        if id(p) in keep:
            p['homeType'], p['typeCheck'], p['typeNote'] = keep[id(p)]
    if a.only_review:
        rep = collections.Counter(p['typeCheck'] for p in plans)
        out = (collections.Counter({**rep, 'verified': rep['verified']}),) + out[1:]
        out = (out[0], [c for c in out[1] if id(c[0]) not in keep], out[2], [m for m in out[3] if id(m) not in keep])
    for p in plans:
        # keep the record of an earlier correction when the check still agrees
        old = before[id(p)] or ''
        if old.startswith('Corrected from') and p['typeCheck'] == 'auto' and not p['typeNote'].startswith('Corrected from'):
            p['typeNote'] = old
    for p in plans:
        p['_p']['homeType'], p['_p']['typeCheck'], p['_p']['typeNote'] = p['homeType'], p['typeCheck'], p['typeNote']
    report(*out)
    if a.dry_run:
        print('DRY RUN: nothing written.'); return
    m['updated'] = datetime.date.today().isoformat()
    write_master(m)
    print('Wrote master/comps.js')


def cmd_library(a):
    with open(a.csv, newline='', encoding='utf-8-sig') as f:
        rows = list(csv.reader(f))
    plans = [{'community': r[0], 'builder': r[1], 'homeType': r[2], 'line': r[3], 'plan': r[4], 'sqft': r[6],
              'typeCheck': (r[11] if len(r) > 11 else '').lower()} for r in rows[1:]]
    lib = library(plans); n = 0
    for p in plans:
        for c in lib_clues(p, lib):
            n += 1
            flag = '' if c['Points To'] == p['homeType'] else '   <-- DISAGREES with the recorded type'
            print(f'{p["community"]} | {p["plan"]}: {c["Points To"]} ({c["Detail"]}){flag}')
    print(f'{n} plan library matches. A plan with a match needs only one more agreeing clue; skip its image when it has one.')


def cmd_verify(a):
    m = load_master(); n = 0
    want = {norm(x) for x in a.plan or []}
    missing = set(want)
    for c in m['communities']:
        if c['status'] != 'active' or key(c['community'], c['builder']) != key(a.community, a.builder):
            continue
        for p in c['plans']:
            if want and norm(p['plan']) not in want:
                continue
            old = p['homeType']
            if a.type and a.type != old:
                p['homeType'] = a.type
                print(f'  {c["community"]} ({c["builder"]}) {p["plan"]}: corrected {old} -> {a.type}')
            p['typeCheck'], p['typeNote'] = 'verified', a.note
            n += 1; missing.discard(norm(p['plan']))
    if not n:
        sys.exit('No matching active plans.')
    if missing:
        sys.exit('Plans not found: ' + ', '.join(sorted(missing)))
    print(f'Marked {n} plans verified.')
    if a.dry_run:
        print('DRY RUN: nothing written.'); return
    m['updated'] = datetime.date.today().isoformat()
    write_master(m); print('Wrote master/comps.js')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    s = sp.add_parser('scan'); s.add_argument('page'); s.add_argument('--plan'); s.add_argument('--all', action='store_true')
    s.set_defaults(f=cmd_scan)
    s = sp.add_parser('csv'); s.add_argument('csv'); s.add_argument('clues'); s.add_argument('--dry-run', action='store_true')
    s.set_defaults(f=cmd_csv)
    s = sp.add_parser('master'); s.add_argument('clues'); s.add_argument('--dry-run', action='store_true')
    s.add_argument('--only-review', action='store_true')
    s.set_defaults(f=cmd_master)
    s = sp.add_parser('library'); s.add_argument('csv'); s.set_defaults(f=cmd_library)
    s = sp.add_parser('verify'); s.add_argument('--community', required=True); s.add_argument('--builder', required=True)
    s.add_argument('--plan', action='append'); s.add_argument('--note', required=True); s.add_argument('--type', choices=TYPES)
    s.add_argument('--dry-run', action='store_true'); s.set_defaults(f=cmd_verify)
    a = ap.parse_args(); a.f(a)


if __name__ == '__main__':
    main()
