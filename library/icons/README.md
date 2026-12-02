# Kubai Icons - icons for KPIs and side menus

Source: https://github.com/kubai087/kubai-icons (the icon collection: https://icons.kubai.design/)
Icon license: **MIT** (see LICENSE-MIT-kubai in this folder). Checked 09/11/2026.
Commercial use allowed, attribution not required (the copyright notice must be kept with the files - kept in LICENSE-MIT-kubai).

## What's here
36 static SVG icons (`kubai-icons-static` package, default palette #5393FF), selected for dashboard use. Preview: `preview.png`.

| Group | Icons |
|---|---|
| Money | banknote (revenue), hand-coins (profit), coins, wallet (budget), credit-card (payments), receipt (invoices), piggy-bank (savings) |
| Sales and operations | shopping-cart (orders), package (products/shipments), truck (delivery), factory (production) |
| Charts and trend | chart-line, chart-bar, chart-pie, chart-funnel, trending-up, trending-down, gauge (utilization), target (targets) |
| People and work | users (customers/employees), user-check (active/approved), briefcase (projects), clipboard-check (tasks) |
| Time | calendar, clock (response time), hourglass (pending/SLA) |
| Status | circle-check (done), circle-x (failed), circle-alert (alerts), bell (notifications), trophy (achievement) |
| Side menu | home, layout-dashboard, file-text (reports), filter, settings |

Versions: the first 12 (banknote, hand-coins, coins, users, chart-line, chart-funnel, gauge, circle-alert, calendar, filter, target, clipboard-check) are from an earlier package release; the other 24 are from `kubai-icons-static` 0.21.0 (checked 2 Dec 2026). 0.21.0 also sets explicit filter regions (`filterUnits="userSpaceOnUse"`) so shadows are not clipped at the edge of the filter region; the two batches have not been compared side by side.

## Embedding in HTML Content
- The SVG is fully self-contained: no script, no external dependency, no fonts. Suitable in principle for the Secure edition too (inline SVG). **Not tested in actual Power BI** - declarative SVG filters (feGaussianBlur, feColorMatrix etc.) may be blocked/ignored in some editions; in that case the icon will look flat but correct.
- Embedding: paste the file contents inline into the component's HTML, and double the double quotes (`"` -> `""`) in DAX. Full example: `examples/kpi-with-icon.dax`.
- Internal ids are namespaced by icon name (`-ki-<name>`) to prevent collisions between different icons on the same page. The same icon twice in the same visual = duplicate ids, and `url(#id)` always resolves to the first copy in the page. If that copy is hidden (`display:none`, an empty state), the visible copies lose their gradients and shadow. Rule: when an icon repeats (e.g. once per row), add a unique suffix to every id and its `url(#...)` references - in DAX, `SUBSTITUTE` the `-ki-<name>` suffix with `-ki-<name>-` & a row key.
- Changing color: all shades are derived from #5393FF. You can download a different shade from the site (icons.kubai.design) or edit the `stop-color`/`stroke` in the file.
- RTL: most icons are symmetric/neutral. `trending-up` and `trending-down` point left-to-right. Mirror them from the direction setting, not per component: give the `<svg>` a class (e.g. `ki-flip`) and add `[dir=rtl] .ki-flip{transform:scaleX(-1)}` to the card's style, so the same measure reads correctly in LTR and RTL builds. Put the transform on the outer `<svg>`, not on an inner `<g>`: on a `<g>`, `transform-origin:center` resolves against the viewBox (origin 0,0), not the icon's center, and the mirrored icon shifts about 5 units sideways (checked in Chromium). `truck` and `shopping-cart` face a direction but carry no meaning in it - leave them as they are. Status: checked in a browser only, NOT run in Power BI.

## Size
The viewBox includes padding for the shadow: 24px in the file ≈ a "live" icon of ~20px. For a KPI card, width/height 20-28 is recommended.
