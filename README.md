# New Construction CMA

A one-page comparative market analysis for new construction homes. It compares
builders' published **base prices against square footage** for active
new-home communities within a **5-mile radius** of a subject site, and shows
where the subject's plans fall against the comp trend.

## What it shows

- A map of the subject site, the radius ring and each comp community.
- A base price vs. square footage chart, with one line per community product
  line and an overall least-squares trend line.
- Summary cards (median base price, square footage and price per sq ft) with the
  subject's difference from the comps.
- A subject-vs-trend table and a community table you can expand to edit plans.
- A printable report (Print / Save as PDF), with optional plan detail.

## How to use it

1. Open the site. Enter the subject site address and click **Locate**, or click
   **Set on map** and click the map.
2. Pick a radius (1, 3 or 5 mi) and a home type (single-family, townhome or all).
3. Check or uncheck communities in the map, legend or table to include or
   exclude them.
4. Enter your own plans under **Subject product**.
5. To use your own comps, click **Upload CSV**. Click **Download Knightdale CSV**
   for the column format. **Restore Knightdale data** puts the default data back.
6. Click **Print / Save as PDF** for the report.

## Default data

The default view is centered on downtown Knightdale, NC and shows real comps for
15 single-family communities (92 plans) within 5 miles. The two subject plans
("Sample Plan A" and "Sample Plan B" at "Sample Subject Site") are
**placeholders**, not real homes.

Comp prices, plans and square footage come from **public builder websites as of
the research date, December 9, 2026**. They are base plan prices, not
quick move-in homes, and they were not estimated or filled in. Builders change
prices often, so check the builder's site (linked in each plan's Source) before
relying on a number.

## Privacy

There is no login and no server. Everything you enter stays in your browser
(localStorage). The only outside requests are map tiles from OpenStreetMap and
address lookups: the address text you type goes to OpenStreetMap's Nominatim
service to find its location.

## Files

- `index.html`: the whole app (static HTML, CSS and JavaScript).
- `vendor/leaflet/`: the Leaflet map library.
- `data/`: research CSVs. Not deployed. `knightdale-comps-5mi-2026-12-09.csv`
  matches the default data.
- `.claude/`: the `/comps` research command for Claude Code. Not deployed.

## Hosting

It's a static site with no build step. Deploy the folder to Vercel (or any
static host). `.vercelignore` keeps `data/`, `.claude/` and this README out of
the deployment.
