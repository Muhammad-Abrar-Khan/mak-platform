#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""mak-image-audit: optional product-image QA & numbered contact-sheet generator.

Needs Pillow and numpy (opencv is used when present, not required; see requirements-optional.txt).
Besides size, blur, contrast and edge touch it looks for EDITED PHOTOS: a button, logo or watermark that was
rubbed out and took a piece of the product with it, or a leftover straight line. No CSS change can repair those.
Never modifies/overwrites originals; writes contact sheets (20/sheet, 5x4 grid), close-ups of every suspicious
spot and a JSON report into a separate --out-dir. Missing deps, unreadable images, or errors return
ERROR / CAN'T VERIFY (exit 2) — never a clean PASS.

Exit codes: 0 = PASS (no defects, no errors), 1 = DEFECTS_FOUND, 2 = ERROR / CAN'T VERIFY.
"""
import argparse
import json
import math
import os
import re
import sys
import warnings
from pathlib import Path

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".avif", ".bmp", ".tif", ".tiff"}
MAX_IMAGE_PIXELS = 40_000_000  # 40 MP hard cap against decompression bombs
TILES_PER_SHEET = 20
COLS, ROWS = 5, 4
TILE_W, TILE_H = 300, 340
PAD = 12
EDITED_MIN, LINE_MIN = 0.4, 0.12


def _load_optional_deps():
    try:
        import cv2  # type: ignore
    except Exception:
        cv2 = None  # numpy does the same job, only slower
    try:
        import numpy as np  # type: ignore
        from PIL import Image, ImageDraw, ImageFont, ImageOps  # type: ignore
        return cv2, np, Image, ImageDraw, ImageFont, ImageOps, None
    except Exception as exc:
        return None, None, None, None, None, None, f"{type(exc).__name__}: {exc}"


def _parse_sku_and_idx(fp, input_root):
    rel = fp.relative_to(input_root)
    sku = rel.parts[0] if len(rel.parts) > 1 else fp.stem.split("_")[0].split("-")[0]
    m = re.search(r"(?:idx|img|_|-)(\d{1,3})$", fp.stem, re.I)
    gallery_idx = int(m.group(1)) if m else 0
    return sku, gallery_idx


def _is_overlapping(in_dir, out_dir):
    ri, ro = in_dir.resolve(), out_dir.resolve()
    try:
        ro.relative_to(ri)
        return True
    except ValueError:
        pass
    try:
        ri.relative_to(ro)
        return True
    except ValueError:
        return False


def _laplacian_var(gray, cv2, np):
    if cv2 is not None:
        return float(cv2.Laplacian(gray, cv2.CV_64F).var())
    g = np.pad(gray.astype(np.float32), 1, mode="reflect")
    return float((g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:] - 4 * g[1:-1, 1:-1]).var())


def _edited_spot(low, np):
    """Where does product change to pure white within ONE pixel? A camera never does that, an eraser does.

    low = darkest colour channel. Returns (length of hard border in the densest window / window side, x, y).
    The limit comes from a set that was also judged by eye. Cut-outs with a jagged mask are flagged too.
    """
    h, w = low.shape
    hard = np.zeros((h, w), np.float32)
    if min(h, w) < 32:
        return 0.0, w // 2, h // 2
    for a, view in ((low, hard), (low.T, hard.T)):
        p, q = a[:, 1:-2], a[:, 2:-1]
        ys, xs = np.nonzero((np.maximum(p, q) >= 250) & (np.abs(p - q) >= 71))
        four = np.stack([a[ys, xs + k] for k in range(4)])
        lo, hi = four.min(axis=0), four.max(axis=0)
        keep = (lo < 170) & (np.abs(four[1] - four[2]) >= 0.88 * (hi - lo))
        view[ys[keep], xs[keep] + 1] += 1
    k = max(24, round(max(h, w) * 0.06))
    k = min(k, h, w)
    c = np.pad(hard.cumsum(axis=0).cumsum(axis=1), ((1, 0), (1, 0)))
    win = c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]
    y, x = np.unravel_index(int(win.argmax()), win.shape)
    return float(win.max()) / k, int(x + k // 2), int(y + k // 2)


def _stray_line(low, np):
    """Longest thin, perfectly straight line with white on both sides: (share of the picture side, x, y)."""
    best = (0.0, 0, 0)
    for flip, a in ((False, low), (True, low.T)):
        h, w = a.shape
        k = max(4, round(h * 0.005))
        if h <= 2 * k:
            continue
        thin = (a[k:-k] < 200) & (a[:-2 * k] >= 247) & (a[2 * k:] >= 247)
        for r in np.nonzero(thin.sum(axis=1) > w * 0.12)[0]:
            ends = np.flatnonzero(np.diff(np.concatenate(([0], thin[r].view(np.int8), [0]))))
            length = ends[1::2] - ends[::2]
            i = int(length.argmax())
            if length[i] / w > best[0]:
                x, y = int(ends[::2][i] + length[i] // 2), int(r + k)
                best = (float(length[i] / w), y, x) if flip else (float(length[i] / w), x, y)
    return best


def _audit_one(fp, input_root, cv2, np, Image, ImageOps, min_dim, blur_thresh, contrast_thresh, edge_delta_thresh):
    sku, gidx = _parse_sku_and_idx(fp, input_root)
    rel = fp.relative_to(input_root).as_posix()
    with Image.open(fp) as raw_im:
        im = ImageOps.exif_transpose(raw_im).convert("RGB")
        w, h = im.size
        arr = np.asarray(im)
        gray = np.asarray(im.convert("L"))
    low = arr.min(axis=2).astype(np.int16)
    lap_var = _laplacian_var(gray, cv2, np)
    contrast_std = float(gray.std())

    # Corner median as studio-background proxy; check 4px outer border for edge-touching subject
    k = max(4, min(16, min(w, h) // 20))
    corners = np.concatenate([
        gray[:k, :k].ravel(), gray[:k, -k:].ravel(),
        gray[-k:, :k].ravel(), gray[-k:, -k:].ravel(),
    ])
    bg = float(np.median(corners))
    border = 4
    edges = {
        "top": float(np.mean(np.abs(gray[:border, :] - bg) > edge_delta_thresh)),
        "bottom": float(np.mean(np.abs(gray[-border:, :] - bg) > edge_delta_thresh)),
        "left": float(np.mean(np.abs(gray[:, :border] - bg) > edge_delta_thresh)),
        "right": float(np.mean(np.abs(gray[:, -border:] - bg) > edge_delta_thresh)),
    }
    edge_touch = [side for side, frac in edges.items() if frac > 0.08]

    flags = []
    if max(w, h) < min_dim:
        flags.append("BLURRY_OR_LOW_CONTRAST:<800px")
    if lap_var < blur_thresh:
        flags.append(f"BLURRY_OR_LOW_CONTRAST:blur={lap_var:.1f}")
    if contrast_std < contrast_thresh:
        flags.append(f"BLURRY_OR_LOW_CONTRAST:contrast={contrast_std:.1f}")
    if edge_touch:
        flags.append(f"CUT_SLEEVE_OR_BAD_SOURCE_CROP:edge={','.join(edge_touch)}")
    spot = None
    # JPEG and WebP blur colour, so on brown or tan goods the hard step survives only in the brightness channel
    hard, x, y = max(_edited_spot(low, np), _edited_spot(gray.astype(np.int16), np))
    if hard >= EDITED_MIN:
        spot = [x, y]
        flags.append(f"EDITED_PHOTO:hard-edge={hard:.2f}@{x},{y}")
    line, lx, ly = _stray_line(low, np)
    if line >= LINE_MIN:
        spot = spot or [lx, ly]
        flags.append(f"EDITED_PHOTO:leftover-line={line:.0%}@{lx},{ly}")

    return {
        "sku": sku,
        "filename": fp.name,
        "rel_path": rel,
        "gallery_idx": gidx,
        "width": w,
        "height": h,
        "laplacian_var": round(lap_var, 2),
        "contrast_std": round(contrast_std, 2),
        "edge_touch": edge_touch,
        "edited_spot": spot,
        "auto_flags": flags,
        "status": "FLAG" if flags else "AUTO_OK_NEEDS_VISUAL_CHECK",
    }


def _render_contact_sheets(records, input_root, out_dir, Image, ImageDraw, ImageFont, ImageOps):
    sheets = []
    font = ImageFont.load_default()
    total_sheets = math.ceil(len(records) / TILES_PER_SHEET) if records else 0
    for sidx in range(total_sheets):
        chunk = records[sidx * TILES_PER_SHEET:(sidx + 1) * TILES_PER_SHEET]
        cw = COLS * TILE_W + (COLS + 1) * PAD
        ch = ROWS * TILE_H + (ROWS + 1) * PAD
        canvas = Image.new("RGB", (cw, ch), (236, 236, 236))  # #ECECEC neutral light gray
        draw = ImageDraw.Draw(canvas)
        for i, rec in enumerate(chunk):
            col, row = i % COLS, i // COLS
            x0 = PAD + col * (TILE_W + PAD)
            y0 = PAD + row * (TILE_H + PAD)
            draw.rectangle([x0, y0, x0 + TILE_W, y0 + TILE_H], fill=(250, 250, 250), outline=(190, 190, 190), width=1)
            fp = input_root / rec["rel_path"]
            with Image.open(fp) as im:
                thumb = ImageOps.exif_transpose(im).convert("RGB")
                thumb.thumbnail((TILE_W - 12, TILE_H - 76))
                tx = x0 + (TILE_W - thumb.width) // 2
                ty = y0 + 6 + (TILE_H - 76 - thumb.height) // 2
                canvas.paste(thumb, (tx, ty))
            gnum = sidx * TILES_PER_SHEET + i + 1
            line1 = f"#{gnum:02d} | {rec['sku'][:14]} | idx {rec['gallery_idx']}"
            line2 = f"{rec['filename'][:34]}"
            line3 = f"{rec['width']}x{rec['height']} | {'FLAG' if rec['auto_flags'] else 'OK'}"
            color = (170, 25, 25) if rec["auto_flags"] else (45, 45, 45)
            draw.text((x0 + 6, y0 + TILE_H - 64), line1, fill=(20, 20, 20), font=font)
            draw.text((x0 + 6, y0 + TILE_H - 46), line2, fill=(50, 50, 50), font=font)
            draw.text((x0 + 6, y0 + TILE_H - 28), line3, fill=color, font=font)
        sheet_path = out_dir / f"contact-sheet-{sidx + 1:02d}.png"
        if sheet_path.is_symlink():
            raise RuntimeError(f"refusing to overwrite symlink output: {sheet_path}")
        canvas.save(sheet_path, format="PNG")
        sheets.append(str(sheet_path))
    return sheets


def _render_closeups(records, input_root, out_dir, Image, ImageDraw, ImageFont, ImageOps):
    """Every suspicious spot at full size, 24 per sheet: at thumbnail size a rubbed-out corner is easy to miss."""
    sel = [(n, r) for n, r in enumerate(records, 1) if r["edited_spot"]]
    font, paths, side, cols = ImageFont.load_default(), [], 240, 6
    for start in range(0, len(sel), 24):
        chunk = sel[start:start + 24]
        canvas = Image.new("RGB", (cols * (side + 6), math.ceil(len(chunk) / cols) * (side + 24)), (150, 175, 255))
        draw = ImageDraw.Draw(canvas)
        for i, (n, rec) in enumerate(chunk):
            x0, y0 = (i % cols) * (side + 6), (i // cols) * (side + 24)
            r = max(side // 2, round(max(rec["width"], rec["height"]) * 0.1))
            cx, cy = rec["edited_spot"]
            with Image.open(input_root / rec["rel_path"]) as im:
                crop = ImageOps.exif_transpose(im).convert("RGB").crop((cx - r, cy - r, cx + r, cy + r))
            canvas.paste(crop.resize((side, side)), (x0, y0))
            draw.text((x0 + 2, y0 + side + 4), f"#{n:02d} {rec['filename'][:34]}", fill=(0, 0, 0), font=font)
        path = out_dir / f"closeups-{start // 24 + 1:02d}.png"
        if path.is_symlink():
            raise RuntimeError(f"refusing to overwrite symlink output: {path}")
        canvas.save(path, format="PNG")
        paths.append(str(path))
    return paths


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input_dir", help="folder of product images (read-only)")
    ap.add_argument("--out-dir", required=True, help="separate output folder for contact sheets + report")
    ap.add_argument("--min-dim", type=int, default=800)
    ap.add_argument("--blur-threshold", type=float, default=60.0)
    ap.add_argument("--contrast-threshold", type=float, default=20.0)
    ap.add_argument("--edge-delta", type=float, default=28.0)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    in_dir = Path(a.input_dir)
    out_dir = Path(a.out_dir)
    if not in_dir.exists() or not in_dir.is_dir():
        msg = {"tool": "mak-image-audit", "status": "ERROR", "errors": [f"input_dir missing or not a directory: {in_dir}"]}
        print(json.dumps(msg, indent=2) if a.json else f"mak-image-audit: ERROR - {msg['errors'][0]}")
        return 2
    if _is_overlapping(in_dir, out_dir):
        msg = {"tool": "mak-image-audit", "status": "ERROR", "errors": ["--out-dir must be separate from input_dir (never overwrite originals)"]}
        print(json.dumps(msg, indent=2) if a.json else f"mak-image-audit: ERROR - {msg['errors'][0]}")
        return 2

    cv2, np, Image, ImageDraw, ImageFont, ImageOps, dep_err = _load_optional_deps()
    if dep_err:
        msg = {
            "tool": "mak-image-audit",
            "status": "CAN'T VERIFY",
            "errors": [f"optional dependency missing ({dep_err}). Install manually in an isolated venv from tools/optional/requirements-optional.txt."],
        }
        print(json.dumps(msg, indent=2) if a.json else f"mak-image-audit: CAN'T VERIFY - {msg['errors'][0]}")
        return 2

    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    warnings.simplefilter("error", Image.DecompressionBombWarning)

    records, errors = [], []
    in_res = in_dir.resolve()
    files = []

    def _on_walk_err(exc):
        errors.append({"file": str(getattr(exc, "filename", in_res)), "error": f"{type(exc).__name__}: unreadable directory (CAN'T VERIFY)"})

    for dirpath, dirnames, filenames in os.walk(in_res, followlinks=False, onerror=_on_walk_err):
        kept = []
        for d in sorted(dirnames):
            dp = Path(dirpath) / d
            if dp.is_symlink():
                errors.append({"file": str(dp), "error": "symlink directory skipped (CAN'T VERIFY)"})
                continue
            kept.append(d)
        dirnames[:] = kept
        for fn in sorted(filenames):
            fp = Path(dirpath) / fn
            if fp.suffix.lower() in IMAGE_EXTS:
                files.append(fp)

    for fp in files:
        if fp.is_symlink() or not fp.is_file():
            errors.append({"file": str(fp), "error": "symlink or non-regular file skipped (CAN'T VERIFY)"})
            continue
        try:
            fp.resolve().relative_to(in_res)
            records.append(_audit_one(fp, in_res, cv2, np, Image, ImageOps, a.min_dim, a.blur_threshold, a.contrast_threshold, a.edge_delta))
        except BaseException as exc:
            errors.append({"file": str(fp), "error": f"{type(exc).__name__}: {exc}"})

    if not files and not errors:
        errors.append({"file": str(in_res), "error": "no image files found (CAN'T VERIFY)"})

    sheets, closeups = [], []
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        if records:
            sheets = _render_contact_sheets(records, in_res, out_dir, Image, ImageDraw, ImageFont, ImageOps)
            closeups = _render_closeups(records, in_res, out_dir, Image, ImageDraw, ImageFont, ImageOps)
    except BaseException as exc:
        errors.append({"file": str(out_dir), "error": f"output render/write failed: {type(exc).__name__}: {exc}"})

    flagged = [r for r in records if r["auto_flags"]]
    status = "ERROR" if errors else ("FLAGGED" if flagged else "PASS_AUTO_ONLY")
    rep = {
        "tool": "mak-image-audit",
        "status": status,
        "images_scanned": len(records),
        "flagged_count": len(flagged),
        "errors_count": len(errors),
        "edited_count": sum(1 for r in records if r["edited_spot"]),
        "contact_sheets": sheets,
        "closeup_sheets": closeups,
        "manual_inspection_required": "Look at EVERY contact sheet and close-up sheet, and read neck labels and patches at full size, for THIRD_PARTY_LOGO, WRONG_OR_MISMATCHED_GALLERY_IMAGE, and WEB_SOURCED_RISK.",
        "records": records,
        "errors": errors,
    }
    report_path = out_dir / "image-audit-report.json"
    try:
        if report_path.is_symlink():
            raise RuntimeError(f"refusing to overwrite symlink report: {report_path}")
        report_path.write_text(json.dumps(rep, indent=2), encoding="utf-8")
    except BaseException as exc:
        err_msg = f"report write failed: {type(exc).__name__}: {exc}"
        rep["errors"].append({"file": str(report_path), "error": err_msg})
        rep["errors_count"] = len(rep["errors"])
        rep["status"] = "ERROR"
        status = "ERROR"
    if a.json:
        print(json.dumps(rep, indent=2))
    else:
        print(f"mak-image-audit: {status} (images={len(records)}, flagged={len(flagged)}, edited={rep['edited_count']}, errors={len(errors)}, sheets={len(sheets)}+{len(closeups)} close-up)")
        for e in errors:
            print(f"  ERROR: {e['file']} - {e['error']}")
    return 2 if errors else (1 if flagged else 0)


if __name__ == "__main__":
    sys.exit(main())
