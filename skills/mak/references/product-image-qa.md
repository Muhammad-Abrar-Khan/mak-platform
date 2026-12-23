---
name: product-image-qa
description: >-
  Product photography and PDP gallery QA playbook for /mak. Use when auditing product images, generating numbered contact sheets, checking third-party logos, blur, resolution below 800px, bad crops/cut sleeves, mismatched gallery images, copyright risk, or fixing studio card framing.
---

Load when: auditing catalog/PDP product images, checking for watermarks or third-party logos, inspecting gallery mismatches, generating contact sheets, standardizing e-commerce image presentation, finding why pictures look cropped, adding new products (for example from a WhatsApp group), or checking that a product page shows the right details.

Delegate to (do not duplicate): `web-qa` (automated HTTP broken-image & missing-`alt` crawl only; it does NOT inspect image pixels, logos, crops, or gallery consistency).

# Product Image QA

## 1. Non-Negotiable Rules
- **Never overwrite original images.** Write any resized, padded, or fixed derivatives to a **separate output folder** (e.g., `out/images-fixed/`) and keep an explicit filename map.
- **Inspect every single contact sheet visually.** Automated metrics (resolution, Laplacian blur, edge touch) catch candidates; they never substitute for human/vision inspection of every sheet.
- Respect `lessons.md`: `object-contain` studio frame (never crop jackets/bags), no third-party logos, one exact product across every PDP gallery image.

## 2. Defect Codes (Use Exactly)
| Code | Trigger | Action / Recommendation |
|---|---|---|
| `THIRD_PARTY_LOGO` | Competitor/vendor logo, watermark, branded tag, or third-party mark visible | Remove from catalog immediately; replace with unbranded/original shot or approved retouch (never strip a copyright watermark from unlicensed media). |
| `BLURRY_OR_LOW_CONTRAST` | Out-of-focus subject, compression artifacts, muddy shadows/washed background, or **longest side `< 800px`** (PDP hero target `>= 1200px`) | Reject for hero/zoom; replace with crisp original capture. Do not upscale blur and call it fixed. |
| `CUT_SLEEVE_OR_BAD_SOURCE_CROP` | Sleeve, collar, hem, strap, handle, or base clipped in the **source file** itself (or subject pressed tightly to frame edge) | CSS `object-contain` cannot restore missing pixels; flag for re-shoot or source-file replacement. |
| `EDITED_PHOTO` | A ruler-straight white bite, ragged white specks, letters such as "ZOOM" on the product, or a leftover line: a button, logo or watermark of another site was rubbed out and part of the product went with it | Replace with an own or licensed photo. Do not repair it with a clone tool or AI, and check the rights to the picture. |
| `WRONG_OR_MISMATCHED_GALLERY_IMAGE` | Gallery slot shows a different SKU, colorway, stitching, hardware, zipper, or silhouette than the PDP hero | Quarantine mismatched slot; verify SKU -> filename -> gallery index mapping. |
| `WEB_SOURCED_RISK` | Looks like scraped/stock/manufacturer photo with unclear licensing, mismatched studio lighting, or trademark risk | Flag copyright/brand risk; **recommend original photography, written license, or original re-rendered studio imagery**. |

## 3. Contact Sheet Protocol (20 Images Per Sheet)
1. Run `python "{{MAK_ROOT}}/tools/optional/mak-image-audit.py" <photo folder> --out-dir <scratch folder>` (needs only Pillow and numpy). It writes the contact sheets, **close-ups of every suspicious spot** and a JSON report. Exit 1 means it found something. About 1 flag in 7 is a natural hard edge (light bags, zips), so look at each close-up.
2. Generate numbered sheets: **max 20 thumbnails per sheet** (`5 x 4` grid on neutral light-gray studio canvas so white-edge defects stay visible).
3. Stamp under every tile: **tile #**, **SKU**, **filename**, **gallery index** (e.g., `#04 | JKT-012 | bomber-back.jpg | idx 2`), plus measured `WxH` and any auto-flags (`<800px`, `edge-touch`, `low-variance`).
4. **Visually inspect EVERY sheet** in order (1..N). Log exact findings per SKU in a **per-project report** (`reports/image-qa-<project>.md` inside that project or `.work/` — never mix client catalogs globally).
5. Cross-check **within-SKU consistency**: view all gallery indices of the same SKU side by side before clearing a PDP.

## 4. Presentation Standards (Web / E-Commerce)
- **Listing & PDP studio frame:** `aspect-ratio` matching product class (`4/5` apparel, `1/1` bags/accessories) + **`object-contain`** + consistent neutral backdrop + generous inner padding so silhouettes breathe.
- **PDP hero & zoom:** display **one verified hero image** above the fold with click-to-zoom (`motion-recipes/product-tilt-zoom.md`); load extra gallery images cleanly as thumbnails in verified order.
- **Price-less product cards:** never leave an empty vertical gap where the price sits — render **aligned fallback text** (e.g., `"Price on request"`) on the same baseline across the row.

## 5. "Images still look cropped": find the cause first
Different causes need different fixes. Measure before changing CSS.
1. **CSS crop:** scroll to the bottom first (lazy pictures), then run `page.evaluate` with the file `tools/webqa/crop-check.js` on the listing and one product page, desktop and mobile. It lists pictures cut by `object-fit`, by a parent with hidden overflow, CSS backgrounds with `cover`, and pictures that did not load. It is a helper: an empty list does not replace looking at the screenshot.
   Fix it in the one shared product-image component: `object-contain`, one frame ratio, padding. Then search for other places that still use `object-cover`.
2. **CDN crop:** the image address asks for a crop (`fit=crop`, `rect=`, width **and** height together; in Sanity also a saved crop or hotspot). Ask for width only, or `fit=max`.
3. **The photo itself is cut or edited** (`CUT_SLEEVE_OR_BAD_SOURCE_CROP`, `EDITED_PHOTO`). When the script above returns nothing and the owner still sees cut pictures, this is the cause: run the image audit on the photo files. More CSS work is useless, only a new photo fixes it.
4. **Read the neck label, chest, sleeve and patches at full size** on every garment. A readable foreign brand means the photo is not ours: `THIRD_PARTY_LOGO`.

Done = the script returns an empty list and the screenshots look right on home, listing, product page and cart at 1440 and 390 px, **and** the image audit ran on the photo files, **and** every contact sheet and close-up was looked at.

## 6. Adding new products from a WhatsApp group or phone photos
1. **Owner exports** the pictures from WhatsApp into one folder outside the repo. Do not log in to WhatsApp or scrape it.
2. **Rights and brand check first:** a supplier's or someone else's photo needs written permission. A product showing another company's name or logo is not listed.
3. Group the photos into one folder per product, make the contact sheet (section 3), remove duplicates, screenshots, people's faces and phone numbers.
4. Prepare one row per product for the owner to complete: `SKU | name | category | leather type | colours | sizes | hardware | price or "on request" | minimum order | lead time | photo files in order`. Never guess material ("genuine leather"), origin, price or stock.
5. After the owner fills it, create the products as **drafts** with alt text and slug. Use the project's own intake if it has one (read its README), otherwise the CMS. Publishing is the owner's step.
6. Track every product in a ledger ([audit-sheet-ledger.md](audit-sheet-ledger.md)): photos ok, data complete, draft created, page checked.

## 7. Product page shows wrong details
First find out which source the page really reads (CMS or a data file). Then compare every field with the owner's or supplier's original message or price list, because the site's own data may itself be wrong: name, leather type, colour, sizes, price, SKU, description, gallery order. The picture must show the same colour and hardware as the text. Usual causes: a wrong reference, a fallback text used for every product, stale cache, or data joined by position instead of by SKU.

## 8. Report Format & Manual Steps
Per defect row: `Sheet# | Tile# | SKU | Filename | GalleryIdx | Dimensions | Defect Code | Severity | Recommended Action | Status`.
Always list what **cannot be automated** under **"Manual Steps Needed From You"**:
- Confirming real-world color accuracy vs physical leather/product sample.
- Verifying legal ownership/license receipts for any non-in-house photography.
- Approving re-shoots, retouches, and replacing quarantined SKUs in the CMS/Sanity/catalog.
- Confirming brand-tag/embossing consistency on hardware close-ups.

## 9. When pictures have to be made new (owner's rule, every shop project)
1. **Like a studio photo:** realistic, sharp, premium. No drawings, flat vector art or obvious 3D models unless the owner asks for them. At least 1024 px, the whole product visible, the same light background and margin for all products.
2. **One own design per product.** First one short design text per SKU (cut, closure, pockets, hardware, colour and material from the catalogue), then the picture from that text. Afterwards correct the product text to what the picture really shows.
3. **Allowed sources:** own photos, photos with a licence for commercial use (keep the link), pictures generated from your own text. Pictures of other shops are looked at for ideas only, never copied, traced or uploaded as a template.
4. **No mark of anyone.** Generators invent neck labels, signatures and embossed letters. Look at neck, chest, zip pullers and lining of every picture at full size; repair it or make it again.
5. **Say what it is.** A generated picture is named as such on the product page and never called a workshop photo or a photo of a finished piece.
6. Free ways without an account: [free-first-advisor.md](free-first-advisor.md).

## Gotchas
- High Laplacian variance can come from JPEG noise or textured fabric background rather than subject sharpness — always confirm visually on the contact sheet.
- White-background product photos blend into a white sheet; render contact-sheet cells on `#ECECEC` or with a 1px `#CCC` hair-rule so bad crops and edge clipping stand out.
- Changing image filenames breaks existing CMS references and SEO image URLs — output fixes to a separate folder and provide a redirect/mapping table before swapping.
