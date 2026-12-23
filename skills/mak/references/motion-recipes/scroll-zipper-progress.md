---
name: scroll-zipper-progress
description: >-
  Parameterized scroll-linked zipper/rail progress bar recipe for /mak. Use when adding a subtle editorial or luxury scroll-progress indicator using GPU-only transforms and prefers-reduced-motion support.
---

# Recipe: Scroll Zipper Progress Bar

## Parameters (Override via Global CSS Tokens)
| Token / Prop | Default | Purpose |
|---|---|---|
| `--zipper-track-color` | `var(--border-subtle)` | Inactive rail track |
| `--zipper-fill-color` | `var(--accent)` | Progressed seam / teeth fill |
| `--zipper-width` | `2px` (mobile) / `3px` (desktop) | Subtle luxury rail thickness |
| `--zipper-offset` | `0px` (top) or `16px` (side edge) | Safe offset avoiding fixed headers |
| `teethStepPx` | `8` | Repeating dash spacing on the seam (CSS linear-gradient, zero DOM nodes) |

## Implementation Contract (GPU-Only)
1. Fixed/sticky hairline track (`pointer-events: none`, `aria-hidden="true"`).
2. Progress fill uses **`transform: scaleX(var(--scroll-p))`** (horizontal) or **`scaleY(var(--scroll-p))`** (vertical) with `transform-origin: left` / `top`. Never animate `width` or `height`.
3. Update `--scroll-p` (`0..1`) via either:
   - Native CSS `animation-timeline: scroll()` (progressive enhancement, zero JS), **or**
   - `requestAnimationFrame`-throttled passive `scroll` listener / GSAP `ScrollTrigger` (`scrub: true`) / `motion.dev` `useScroll` + `useSpring`.
4. Optional zipper-pull glyph moves via `translate3d(calc(var(--scroll-p) * 100%), 0, 0)` on its own compositor layer.
5. **Reduced motion:** `@media (prefers-reduced-motion: reduce)` hides the moving pull and renders a static subtle rail (or disables spring smoothing).

## Minimal CSS Skeleton
```css
.zipper-rail { position: fixed; inset: var(--zipper-offset) 0 auto; height: var(--zipper-width); pointer-events: none; z-index: 40; }
.zipper-fill { height: 100%; transform-origin: 0 50%; transform: scaleX(var(--scroll-p, 0)); background: repeating-linear-gradient(90deg, var(--zipper-fill-color) 0 4px, transparent 4px 8px); }
@media (prefers-reduced-motion: reduce) { .zipper-pull { display: none; } .zipper-fill { transition: none; } }
```

## Verification
- Scroll 0% -> 50% -> 100% at 1440px and 390px: zero layout shift (`CLS = 0`), smooth under 4x CPU throttle, `aria-hidden="true"`, no overlap with cookie banner or header CTA.

## Gotchas
- Updating React state on every `scroll` event triggers janky re-renders; write the CSS custom property directly to a ref or use `motion.dev` `MotionValue` / CSS `scroll()`.
- `overflow-x: hidden` on `html`/`body` breaks `position: sticky` inside ScrollTrigger containers — prefer `overflow-x: clip`.
