---
name: gift-box-assembly
description: >-
  Parameterized scroll or step-triggered gift-box assembly reveal recipe for /mak. Use when showcasing packaging, corporate gifting, or unboxing steps using lightweight GPU-only transforms instead of heavy 3D bundles.
---

# Recipe: Gift-Box Assembly (2.5D Layered Reveal)

Prefer layered CSS/SVG transforms over Three.js on budget phones and no-GPU laptops. Upgrade to lazy Three.js only when true 360-degree inspection is explicitly required.

## Parameters
| Param | Default | Purpose |
|---|---|---|
| `layers` | `[base, tissue, product, ribbon, lid]` | Ordered SVG/PNG/WebP parts (same canvas aspect ratio) |
| `explodeOffsetPx` | `36` (mobile) / `64` (desktop) | Vertical spread before assembly |
| `durationMs` | `700` | Per-step settle duration (`cubic-bezier(0.22, 1, 0.36, 1)`) |
| `staggerMs` | `110` | Delay between layers |
| `trigger` | `IntersectionObserver` (`threshold: 0.35`) or scroll progress `0..1` | Play once on entry, or scrub smoothly |
| `perspectivePx` | `900` | Subtle depth for lid tilt (`rotateX` <= `12deg`) |

## Implementation Contract
1. Wrap all layers inside one reserved `aspect-ratio` container so `CLS = 0` before images decode.
2. Pre-state uses `opacity: 0` + `transform: translate3d(0, calc(var(--layer-idx) * var(--explode-y)), 0)`.
3. Assembled state settles to `opacity: 1; transform: translate3d(0, 0, 0)` (GPU-composited only; zero `top`/`margin`/`filter: blur`).
4. Keep **all copy and product images original**; export prebuilt WebP/AVIF layers sized to max rendered width (2x cap).
5. **Reduced motion & no-JS fallback:** render the **fully assembled box** (`opacity: 1; transform: none`) immediately under `@media (prefers-reduced-motion: reduce)` or when JS is disabled.
6. Provide clean `ScrollTrigger.kill()` / observer disconnect on unmount.

## Minimal Layer State Contract
```css
.box-stage { position: relative; aspect-ratio: 4 / 3; perspective: 900px; }
.box-layer { position: absolute; inset: 0; transform: translate3d(0, var(--offset-y, 0px), 0); opacity: var(--layer-o, 1); transition: transform 700ms cubic-bezier(0.22, 1, 0.36, 1), opacity 500ms ease; }
@media (prefers-reduced-motion: reduce) { .box-layer { transform: none; opacity: 1; transition: none; } }
```

## Verification
- Confirm assembled box shows cleanly with JS disabled and under `prefers-reduced-motion: reduce`.
- Check mobile 390px: no overflow outside stage bounds when layers start offset.

## Gotchas
- Starting layers at `opacity: 0` without a no-JS/fallback state leaves an invisible box if an observer fails to fire on tall mobile viewports.
- Avoid `will-change: transform` permanently on all 5+ layers after the reveal finishes; remove it on settle to save mobile memory.
