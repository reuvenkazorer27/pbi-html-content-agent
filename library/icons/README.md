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

Versions: the first 12 (banknote, hand-coins, coins, users, chart-line, chart-funnel, gauge, circle-alert, calendar, filter, target, clipboard-check) are from an earlier package release; the other 24 are from `kubai-icons-static` 0.21.0 (checked 2 Dec 2026). 0.21.0 also sets explicit filter regions (`filterUnits="userSpaceOnUse"`) so shadows are not clipped; the look is the same.

## Embedding in HTML Content
- The SVG is fully self-contained: no script, no external dependency, no fonts. Suitable in principle for the Secure edition too (inline SVG). **Not tested in actual Power BI** - declarative SVG filters (feGaussianBlur, feColorMatrix etc.) may be blocked/ignored in some editions; in that case the icon will look flat but correct.
- Embedding: paste the file contents inline into the component's HTML, and double the double quotes (`"` -> `""`) in DAX. Full example: `examples/kpi-with-icon.dax`.
- Internal ids are namespaced by icon name (`-ki-<name>`) to prevent collisions between different icons on the same page. The same icon twice in the same visual = duplicate id; browsers render this correctly (the definitions are identical), but for full safety - add a unique suffix to the ids when embedding.
- Changing color: all shades are derived from #5393FF. You can download a different shade from the site (icons.kubai.design) or edit the `stop-color`/`stroke` in the file.
- RTL: most icons are symmetric/neutral. `trending-up` and `trending-down` point left-to-right; in a Hebrew right-to-left card mirror them with `transform="scale(-1,1)"` on a wrapping `<g>` (with `transform-origin` at the center) or CSS `transform:scaleX(-1)`, so the line reads in the same direction as the text. `truck` and `shopping-cart` face a direction but carry no meaning in it - leave them as they are.

## Size
The viewBox includes padding for the shadow: 24px in the file ≈ a "live" icon of ~20px. For a KPI card, width/height 20-28 is recommended.
