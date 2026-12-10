# New Construction CMA

A one-page comparative market analysis for new construction homes. It compares
builders' published **base prices against square footage** for active
new-home communities within a **5-mile radius** of a subject site, and shows
where the subject's plans fall against the comp trend.

**At a glance:** 202 active communities, 1,132 plans (935 single-family, 197
townhome), 34 builders, 32 researched areas across Raleigh, Durham, Chapel Hill
and nearby towns. Data as of Dec 10, 2026.

The site carries a built-in **master dataset** of researched communities. Enter
any address and it shows the communities within 1, 3 or 5 miles of it, filtered
by home type. No research step is needed on the site.

## What it shows

- A map of the subject site, the radius ring and each comp community.
- A base price vs. square footage chart, with one line per community product
  line and an overall least-squares trend line.
- Summary cards (median base price, square footage and price per sq ft) with the
  subject's difference from the comps.
- A subject-vs-trend table, and a community table you can expand to see each
  plan, its builder source link and the date the community was last checked.
- A short coverage line; **View coverage** lists every researched area (Raleigh,
  Durham, towns) with its date.
- A printable report (Print / Save as PDF), with optional plan detail.
- Works on phones: tables collapse to the key columns, and over the map one finger
  scrolls the page while two fingers move and zoom the map (use **Set on map** to
  move a pin on a touch screen).

## How to use it

1. Open the site. Enter the subject site address and click **Locate**, or click
   **Set on map** and click the map.
2. Pick a radius (1, 3 or 5 mi) and a home type (single-family, townhome or all).
3. Check or uncheck communities in the map, legend or table to include or
   exclude them. Master communities are read-only.
4. Enter your own plans under **Subject product**.
5. To add comps of your own, click **+ Add community** or **Upload CSV**. They're
   marked "Yours" and kept only in your browser. **Download CSV** exports the
   communities listed, in the upload format. **Reset to sample** puts
   the subject back to the default and removes your own comps.
6. Click **Print / Save as PDF** for the report.

If an address has no researched communities within the radius, the site says
"No researched communities near this address yet."

## Data

Comp prices, plans and square footage come from **public builder websites as of
each community's last-checked date**. They are base plan prices, not quick
move-in homes, and they were not estimated or filled in. Builders change prices
often, so check the builder's site (linked from each plan) before relying on a
number. The site shows when the data was last updated and which towns are
covered. **Researched** (with the date) means the area's communities of both home
types were looked for on builder sites and cross-checked against an aggregator's
listing; it is not a promise that nothing was missed, so check the builder sites
for anything new. **Partly researched** means only some communities, or only one
home type, were researched. **Researched, none found** means an area was
researched and no community qualified (for example, only condos, 55+ or
active-adult, coming-soon or unpriced communities).
Every plan's home type is checked against clues on the builder's own pages:
wording (townhome, attached, end unit…), the builder's own home type data, plan
width, whether the community sells only one home type, and, when those aren't
enough, the elevation image. **Auto-verified** means two or more clues agree.
A plan that matches a Verified or Auto-verified one (same builder, plan name and product line,
square footage within 50 sf; a product line not recorded on either side matches any line) gets
that as one more clue, from the builder plan library. An aggregator listing (Jome, NewHomeSource,
Zillow) can be one supporting clue, never the only one, and is never used for prices.
**Image-verified** means the elevation image is the only clue, it clearly shows the
type, and every plan in that community is the same type;
**Needs review** means the clues disagree or there were fewer than two; **Verified**
means someone confirmed the type on the builder's site. On the site, only plans that
need review are marked: the community row says how many ("2 plans need review"), and a
⚠ next to the plan shows the reason on hover or tap. The clues for every plan stay in
the data and the `data/typecheck-*.csv` files. The check is `.claude/comps/typecheck.py`.

A community that sells both home types appears as one row per type, so the home type
filter, the table's counts and ranges, the chart and the summary cards count only the
plans of the selected type; the row notes "Also sells townhomes" (or single-family homes).

The dated research CSVs in `data/` are a record of each sweep. They are never merged a
second time: that would undo later home type checks and corrections.

The site lists the towns and areas covered, and the date of the last update.

The default view is centered on Southeast Raleigh (a central point in ZIP 27610
near the densest cluster of communities, not a specific home), labeled
"Raleigh, NC", at a 5-mile radius for single-family homes. The two subject plans
("Sample Plan A" and "Sample Plan B" at "Sample Subject Site") are
**placeholders**, not real homes.

### Updating the data (Claude Code)

- `/sweep <town>` researches every active community in a town and merges it
  into the master dataset, then commits it as "Sweep: <Town>". It also takes a
  ZIP code and an area label, for example `/sweep 27610 "Southeast Raleigh"`,
  which shows in Coverage as "Southeast Raleigh (27610)".
- `/comps "<address>" [single-family|townhome]` researches within 5 miles of an
  address and merges the same way, committing as "Comps: <Town> area". The
  address itself is never saved in the project.

Both find communities through aggregator sites (NewHomeSource, Zillow, Jome) but
take every price from the builder's own website. They skip 55+ and active-adult communities, never
estimate, and never push to GitHub. Merging matches communities by name and builder, adds new ones,
updates prices and records the date each was checked
(`.claude/comps/merge.py`).

## Privacy

There is no login and no server. Everything you enter stays in your browser
(localStorage). The only outside requests are map tiles from OpenStreetMap and
address lookups: the address text you type goes to OpenStreetMap's Nominatim
service to find its location, and, only for the subject site when Nominatim finds
nothing, to the U.S. Census Bureau Geocoder (read with JSONP, because it sends no
CORS header; the page loads JSONP only from the official `geocoding.geo.census.gov`
host over https and refuses any other URL). Lookups run only when you press **Locate**, at most one Nominatim
request every 1.1 seconds, and every answer is cached in your browser.

The subject site search is forgiving because every comp is in the Triangle: a
street address with no state or ZIP is searched only in Wake, Durham, Johnston,
Chatham, Harnett and Franklin counties, with ", NC" added. If nothing matches it
tries again with Ln, Dr, St, Rd, Ct, Cir and Pkwy spelled out, then the Census
geocoder. Several distinct matches show a pick list of up to 5 with town names. Map data and address search are © OpenStreetMap
contributors (ODbL); the credit is shown on the map and at the bottom of the page.
Text from the master data and from CSVs you upload is escaped before it's shown,
so it can't run as code, and **Download CSV** prefixes cells that start with
`=`, `+`, `-` or `@` so a spreadsheet won't treat them as formulas.

The page footer says base prices come from builder websites as of the last
update, that the site isn't affiliated with any builder, and to verify with the
builder.

## Files

- `index.html`: the whole app (static HTML, CSS and JavaScript).
- `master/comps.js`: the master dataset. Generated by `merge.py`; don't edit by
  hand.
- `vendor/leaflet/`: the Leaflet map library.
- `data/`: the research CSVs each merge came from. Not deployed.
- `.claude/`: the `/sweep` and `/comps` commands and their helper scripts. Not
  deployed.

## Hosting

It's a static site with no build step. Deploy the folder to Vercel (or any
static host). `.vercelignore` keeps `data/`, `.claude/` and this README out of
the deployment.

## Roadmap

- Move the Census fallback to a small server proxy, so the page no longer loads
  a script from census.gov (JSONP) to read its answers.
