# Content plan — www.allfoodmach.com

Pick the **first unchecked item** in the backlog each week. Type: **A** = application landing page (`APPLICATIONS`), **G** = blog guide (`POSTS`).
Target keyword = the phrase the page should rank for; use it in the H1/name, meta description, first sentence and one H2.
Only use specs that exist in `data.py`. When published, move the line to the log with date and URL.

## Backlog (priority order)
- [ ] G · `10-head-vs-14-head-multihead-weigher` · "10 head vs 14 head multihead weigher" · 10- vs 14-head choice is already covered in /blog/multi-head-weigher-packaging-system/; publish a separate page only if a shorter comparison is still wanted
- [x] A · `nuts-dried-fruit-packing-solutions` · "nuts packing machine" · weigher + VFFS, premade zipper pouch, jar line, nitrogen
- [ ] A · `honey-stick-packing-solutions` · "honey stick packing machine" · multi-lane liquid stick with pump, heated hopper
- [ ] G · `3-side-vs-4-side-vs-back-seal-sachet` · "3 side seal vs 4 side seal sachet"
- [ ] A · `rice-grain-beans-packing-solutions` · "rice packing machine 1kg 5kg 25kg" · linear weigher VFFS FL-V730/V900, 25 kg bagging line
- [ ] G · `nitrogen-flushing-packing-machine` · "nitrogen flushing packing machine" · why, which products, how it is fitted to VFFS / premade
- [ ] A · `pet-food-treats-packing-solutions` · "pet food packing machine" · weigher + VFFS, premade zipper pouch, 25 kg bagging
- [ ] G · `how-to-calculate-film-width-vffs` · "VFFS film width calculation" · formula + worked examples for FL-V420–V900
- [ ] A · `detergent-washing-powder-packing-solutions` · "detergent powder packing machine" · auger VFFS, 4-side sachets, SUS316L/dust notes
- [ ] G · `semi-automatic-vs-automatic-25kg-bagging` · "25kg bagging machine semi automatic vs automatic" · bags/day thresholds, operators, payback 6–10 vs 12–18 months
- [ ] A · `fertilizer-feed-25kg-bagging-solutions` · "25kg fertilizer bagging machine"
- [ ] A · `candy-gummy-packing-solutions` · "candy packing machine" · weigher + VFFS, flow wrap for bars, jar line
- [ ] G · `vffs-bag-styles-explained` · "VFFS bag types pillow gusset block bottom"
- [ ] A · `shampoo-cosmetic-sachet-packing-solutions` · "shampoo sachet packing machine" · multi-lane liquid 3/4-side seal
- [ ] G · `packing-machine-maintenance-checklist` · "packing machine maintenance checklist" · daily / weekly / monthly
- [ ] A · `milk-powder-packing-solutions` · "milk powder packing machine" · sticks, sachets, VFFS auger, cans
- [ ] G · `common-sealing-problems-and-fixes` · "packing machine sealing problems" · wrinkles, leaks, weak seals, film tracking
- [ ] G · `check-weigher-metal-detector-do-you-need` · "check weigher and metal detector for packing line"

## Needs owner input before it can be built
- Product pages: pillow heat-shrink packing machine, automatic food sorting line, large full-servo flow wrapper (600/700/900), noodle packing machine, inclined packing machine for frozen food, carton erector/sealer — need clean photos and confirmed specs.
- Customer case studies (country, product, machine, output, photos/video, permission).
- YouTube links for machine videos (embed + VideoObject).
- Sales email (then switch the form to email + WhatsApp).
- GA4 measurement ID (then add to `config.py` → `ga4_id`) to measure WhatsApp clicks and quote clicks.

## Published log
| Date | Type | URL |
|---|---|---|
| 2026-11-06 | Launch | 35 pages: home, products, 6 categories, 13 products, 5 applications, about, FAQ, contact, 3 guides |
| 2026-11-09 | A | /applications/coffee-milk-tea-stick-packing-solutions/ |
| 2026-11-09 | A | /applications/spice-seasoning-powder-packing-solutions/ |
| 2026-11-09 | A | /applications/chips-snack-packing-solutions/ |
| 2026-11-09 | G | /blog/packing-machine-price-factors/ |
| 2026-11-09 | CRO | Mobile WhatsApp/Quote bar, page-specific WhatsApp messages, click events for GA4 |
| 2026-11-10 | A | /applications/sugar-stick-sachet-packing-solutions/ ("sugar stick packing machine") |
| 2026-11-10 | Link | Coffee stick page → sugar stick page internal link |
| 2026-11-17 | G | /blog/auger-filler-vs-cup-filler/ ("auger filler vs volumetric cup filler"); blog posts now render FAQ + FAQPage schema |
| 2026-11-24 | G | /blog/multi-head-weigher-packaging-system/ ("multi-head weigher packaging system") |
| 2026-11-17 | Link/Meta | Sugar stick page + multi-lane stick guide → auger vs cup guide; chips page meta shortened to 157 chars |
| 2026-11-28 | SEO | Product TDK/H1/H2, header/footer/home/blog internal links, unique spec tables &amp; Schema across all 20 `/products/` pages |
| 2026-11-28 | SEO/Content | Expanded 2 thin categories, 5 thin applications, and added FAQs to 4 older blog posts |
| 2026-11-28 | A | /applications/protein-powder-packing-solutions/ ("protein powder packing machine") |
| 2026-11-28 | A | /applications/ketchup-sauce-sachet-packing-solutions/ ("ketchup sachet packing machine") |
| 2026-11-28 | G | /blog/buying-packing-machine-from-china/ ("buy packing machine from China") |
| 2026-12-08 | A | /applications/food-packaging-line/ ("food packaging line", "food packaging machine manufacturer") |
| 2026-12-14 | A | /applications/nuts-dried-fruit-packing-solutions/ ("nuts packing machine") |
| 2026-12-22 | C/P/A | Catalog expansion: `/products/nicotine-pouch-packing-machine/` + `/applications/nicotine-pouch-packing-solutions/` (real video/photos), plus 3 new categories (`labeling-machines`, `capping-sealing-machines`, `coding-end-of-line-machines`) and 11 customisable filling/labeling/capping/sealing/coding draft machine pages |
