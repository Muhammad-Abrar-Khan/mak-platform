// Which pictures on this page are cut, or did not load? Use with page.evaluate(...) or paste it into DevTools.
// Scroll to the bottom first so that lazy pictures load.
(() => {
  const out = [], pct = (n) => Math.round(n * 100);
  for (const i of document.images) {
    const b = i.getBoundingClientRect(), src = (i.currentSrc || i.src).slice(-80);
    if (!b.width || !b.height) continue;
    if (!i.naturalWidth) { out.push({ src, why: 'NOT LOADED' }); continue; }
    const css = getComputedStyle(i), s = i.naturalWidth / i.naturalHeight, r = b.width / b.height;
    if (css.objectFit === 'cover' && 1 - Math.min(s / r, r / s) > 0.01) out.push({ src, why: 'object-fit: cover', cut: pct(1 - Math.min(s / r, r / s)) });
    if (css.objectFit === 'none' && (i.naturalWidth > b.width + 1 || i.naturalHeight > b.height + 1)) out.push({ src, why: 'object-fit: none' });
    let left = b.left, top = b.top, right = b.right, bottom = b.bottom;
    for (let p = i.parentElement; p && p !== document.body; p = p.parentElement) {
      if (/(auto|scroll)/.test(getComputedStyle(p).overflowX + getComputedStyle(p).overflowY)) break; // a slider, not a crop
      if (!/(hidden|clip)/.test(getComputedStyle(p).overflow)) continue;
      const q = p.getBoundingClientRect();
      left = Math.max(left, q.left); top = Math.max(top, q.top); right = Math.min(right, q.right); bottom = Math.min(bottom, q.bottom);
    }
    const seen = Math.max(0, right - left) * Math.max(0, bottom - top) / (b.width * b.height);
    if (seen > 0 && seen < 0.99) out.push({ src, why: 'cut by a parent with hidden overflow', cut: pct(1 - seen) });
  }
  for (const e of document.querySelectorAll('body *')) {
    const c = getComputedStyle(e);
    if (c.backgroundImage.includes('url(') && c.backgroundSize === 'cover' && e.getBoundingClientRect().width > 40) out.push({ src: c.backgroundImage.slice(-80), why: 'CSS background with cover: look at it' });
  }
  return out;
})()
