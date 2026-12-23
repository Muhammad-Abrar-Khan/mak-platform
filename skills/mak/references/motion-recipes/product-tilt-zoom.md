---
name: product-tilt-zoom
description: >-
  Parameterized subtle product-card hover tilt plus accessible click-to-zoom lightbox recipe for /mak. Use when building luxury PDP hero galleries or product cards that must preserve object-contain framing and keyboard accessibility.
---

# Recipe: Product Tilt + Click-to-Zoom

Respects `lessons.md`: **never crop jackets or bags** (`object-contain` inside a consistent studio frame), and never replace a verified single PDP hero with mismatched gallery images.

## Parameters
| Param | Default | Purpose |
|---|---|---|
| `maxTiltDeg` | `4` | Restrained luxury tilt (avoid dizzy 15deg arcade tilt) |
| `perspectivePx` | `1000` | Subtle perspective depth |
| `frameAspect` | `4 / 5` (apparel/jackets) or `1 / 1` (bags/accessories) | Consistent studio ratio |
| `zoomScale` | `2.0` (desktop click/lens) / pinch-zoom (mobile) | Detail inspection of leather grain/stitching |
| `springDamping` | `0.15` (or CSS `transform 280ms ease-out`) | Smooth return to neutral on pointer leave |

## Implementation Contract
1. **Hover tilt (fine pointers only):** guard behind `@media (hover: hover) and (pointer: fine)` and `!prefersReducedMotion`. Update `rotateX`/`rotateY` via `requestAnimationFrame` on `pointermove` using GPU-only `transform`. Reset to `rotateX(0) rotateY(0)` on `pointerleave`.
2. **Image framing:** use `object-fit: contain` on the studio frame so sleeves, collars, straps, and handles are never clipped.
3. **Click-to-zoom modal / lightbox:**
   - Triggered by a semantic `<button>` with `aria-label="Zoom product image"`.
   - Dialog uses `role="dialog"`, `aria-modal="true"`, traps keyboard focus, closes on `Escape` and backdrop click, and **restores focus** to the trigger button on close.
   - Inside zoom view, serve the high-res verified asset (`>= 1200px` ideal; never silently upscale `< 800px` thumbnails — flag via `product-image-qa.md`).
   - Support pan via `transform: translate3d(...) scale(...)` only (no mutating `background-position` on huge images).
4. **Reduced motion:** disable tilt completely; open lightbox immediately without zoom-in transition.

## Verification
- Keyboard test: `Tab` -> `Enter` opens zoom -> `Tab` stays inside dialog -> `Escape` closes and returns focus to trigger.
- Mobile 390px: no stuck hover tilt after tap; `object-contain` preserves full product silhouette; backdrop locks body scroll cleanly without shifting page width.

## Gotchas
- Attaching click-to-zoom directly to an `<img>` instead of a `<button>` breaks keyboard access and screen-reader semantics.
- Loading the 2500px zoom asset eagerly on every listing card wastes bandwidth and Vercel image-optimization transforms — lazy-fetch the high-res image only when the user clicks zoom.
