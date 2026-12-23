---
name: design-motion-visual-qa
description: >-
  Minimalist luxury design rules, anti-AI-slop pass, motion toolkit guidance, performance floor, reference-to-original rebuild workflow, and visual QA protocol. Use when designing or polishing UI, adding scroll/hover/3D animations, cloning layout/motion of a reference URL into an original build, or reviewing screenshots across desktop and budget mobile viewports.
---

Load when: building or polishing UI, adding scroll/GSAP/motion.dev/Three.js animation, removing generic AI styling, rebuilding an original layout inspired by a reference URL, or performing visual QA / contact sheets.

Delegate to (do not duplicate): `frontend-design` (distinctive aesthetics), `theme-factory` (palettes/tokens), `web-qa` (automated crawl/a11y/pixel diff), `webapp-testing` (Playwright flows), `accessibility` (WCAG 2.2 AA).

# Design, Motion & Visual QA

Apply [lessons.md](lessons.md) first: adjust spacing via **global tokens**, remove clutter/redundant badges/borders, crisp high-contrast **favicon**, no blank gaps on price-less cards, `object-contain` for jackets/bags.

## 1. Minimalist Luxury Rules
- **Global spacing scale:** single token scale (e.g., `4 / 8 / 12 / 16 / 24 / 32 / 48 / 64 / 96px`); never scatter arbitrary per-component margin/padding overrides.
- **Max width & rhythm:** predictable container max width (e.g., `1200–1440px` editorial, `65–72ch` body measure), generous negative space, crisp visual hierarchy.
- **Restrained palette:** 1 canvas neutral, 1 surface/border tint, 1 primary ink, 1 muted ink, 1 accent (used sparingly). Verify WCAG AA contrast (`>= 4.5:1` normal text, `>= 3:1` large/UI).
- **Typography:** **`<= 2` typefaces** (e.g., 1 editorial display + 1 clean sans), clear modular scale, tabular numerals on prices/specs, crisp high-contrast favicon (16px/32px check).

## 2. Anti-AI-Look Pass (Audit Before Delivering)
- Cut unrequested neon gradients, floating glass blobs, purple-blue defaults, emoji headings, redundant pill badges, nested bordered cards, and generic "Elevate your..." filler copy.
- Ensure every section has one clear job and asymmetric/editorial cadence where appropriate rather than identical 3-column icon grids repeated down the page.
- Verify real empty/loading/error/price-less states look intentional.
- **The first screen says whom the business serves** (companies and shops, or private buyers), and its main button leads that group to the next step.

- **"It hurts the eyes" is measurable.** Count before and after: text below 12px (target 0), body text below 16px, uppercase labels with wide letter spacing (rare accent only), accent colours (1), floating elements over the page (at most 1), headings above the first product. Show before/after screenshots at 1440 and 390 px.
- The owner says "still": compare the live site with the local branch first. The fix may exist and only wait for the deploy.

## 3. Motion Toolkit & Selection (Free-First)
*(Verify exact repo license/deps before adding.)*
- **References:** MotionSites (inspiration & timing study only — never copy proprietary assets/code).
- **UI components:** React Bits (*check deps & Commons Clause license before client redistribution*), kokonut UI (MIT core), `hairline` borders, `unslop` / `hallmark` ideas.
- **Libraries:** `motion.dev` (MIT core — React transitions/layout/gestures), `anime.js` (MIT v4+ — lightweight timeline/SVG), **GSAP + ScrollTrigger** (free under Webflow's standard license — complex scroll choreography).
- **Three.js / WebGL:** **lazy-loaded only when genuinely warranted**, with static image fallback and strict teardown/disposal for no-GPU / budget laptops and phones.
- **A 3D scene has to do a job:** turn the product, choose a material, see the own company name on it. Real buttons and text fields outside the canvas; a still picture of the same scene first; code loaded only near the screen and stopped out of view; one still frame with reduced motion; everything disposed on leave; a lower pixel ratio when frames take longer than 34 ms.

## 4. Performance Floor (Non-Negotiable)
- Animate **GPU-composited properties only** (`transform`, `opacity`, `clip-path` sparingly); never animate `width`, `height`, `top`, `left`, or large `box-shadow`/`filter` blur on scroll.
- Respect `@media (prefers-reduced-motion: reduce)` on **every** animation (instant settle / static state).
- Budget-phone target: **Lighthouse mobile `>= 90`** (Performance/Accessibility/Best Practices/SEO), **`0` console errors**, **`0` failed network requests** (4xx/5xx).

## 5. Parameterized Motion Recipes
Load only the recipe needed:
- [scroll-zipper-progress.md](motion-recipes/scroll-zipper-progress.md) — scroll-linked zipper/rail progress indicator.
- [gift-box-assembly.md](motion-recipes/gift-box-assembly.md) — scroll/step-triggered layered gift-box reveal.
- [product-tilt-zoom.md](motion-recipes/product-tilt-zoom.md) — subtle hover tilt + accessible click-to-zoom modal.

## 6. Reference-to-Original Rebuild Workflow
When given a reference URL or video to inspire an original site (e.g., for the owner's shop):
1. **Capture (authorized read-only):** record screenshots/scroll frames with Playwright at **1440px (desktop)** and **390px (mobile)** (respect site terms; never bypass CAPTCHAs or logins).
2. **Extract design grammar (not assets):** grid columns, container widths, type scale ratios, spacing rhythm, semantic color roles (not brand hex clones if trademarked), and motion timing/easing curves.
3. **Rebuild originally:** write fresh semantic HTML/CSS/JS in the target project's stack. **Replace 100% of copy, imagery, SVGs, icons, fonts (use licensed/self-hosted alternatives), and logos.** Never copy proprietary code, source bundles, or brand assets.
4. **Compare visually:** inspect side-by-side contact sheets of your build (desktop 1440 + mobile 390) verifying rhythm, contrast, responsiveness, and reduced-motion state.

## 7. Visual QA, Throttling & Contact Sheets
- Capture key states: above-the-fold, mid-scroll, footer, interactive modal/menu, empty/price-less state, focus-visible ring.
- Test at **1440x900** and **390x844** (plus **Slow 3G / 4x CPU throttle** for mobile layout stability and font swap).
- Assemble labeled contact sheets when checking multiple pages/states; inspect every image visually and log concrete defects before patching.

## Gotchas
- `backdrop-filter: blur()` and large animated SVGs tank FPS on i5/no-GPU laptops and budget Android phones — keep layers minimal and test throttled.
- `gsap` / `framer-motion` ScrollTrigger pins can shift layout height after lazy images load; reserve `aspect-ratio` / `width`+`height` and call `ScrollTrigger.refresh()` after load.
- Cloned layouts accidentally retain third-party font links, CDN image URLs, or copyrighted copy — grep the final diff for reference domains before declaring done.
