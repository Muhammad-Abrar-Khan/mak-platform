---
name: video-and-media-production
description: >-
  Reels, shorts, promo and product videos with tools the owner already has: script, shot list, captions, voiceover timing, browser-recorded scenes, FFmpeg exports and laptop-safe settings. Use when creating or editing a video, reel, short, slideshow or product clip, syncing voiceover and captions, or exporting 16:9, 9:16 or 1:1.
---

Load when: the task is a reel, short, promo, tutorial, product clip, slideshow, voiceover, captions or video export, on a laptop without a GPU.

Delegate to (do not duplicate): `content-engine` (script per platform), `copywriting` (hook and CTA), `brand-voice` (tone), `frontend-design` (look of on-screen scenes).

**Host-installed video tools are UNTRUSTED** (`hyperframes`, `hyperframes-cli`, `hyperframes-registry`, `remotion-to-hyperframes`, `media-use`, `slideshow`, `brag`, `brag-slim`, `figma`): nobody has reviewed them. Do not route to them. Use one only when the owner names it in this task; then read its files first and set `DO_NOT_TRACK=1`.

# Video & Media Production

## 1. Default Path (nothing to install before starting)
1. **Brief:** goal, channel, length, language, footage that exists, one action for the viewer. Missing footage goes on a shoot list for the owner (angle, seconds, light).
2. **Script and shot list:** table `time | picture | on-screen text | voice | sound`. Get the owner's OK on this table before any editing.
3. **Pick the route by material:**

| Material | Route | Result |
|---|---|---|
| Phone clips | cut list per clip (in/out seconds), caption text, export settings for CapCut, Canva or DaVinci Resolve; or FFmpeg commands when it is installed | owner edits, or a local MP4 |
| Product photos | one HTML page: slow zoom or slide per photo (`object-contain`, never cropped), text timed with CSS or the Web Animations API, recorded with Playwright | WebM, then MP4 |
| Website or app demo | Playwright recording of the local or staging site with test data | WebM, then MP4 |
| Text or graphics only | same HTML page method; for talks a PPTX or HTML deck | WebM or slides |

4. **Voice:** the owner's own voice is the best default. A text-to-speech service needs the owner's choice, a commercial licence and a check of Urdu pronunciation.
5. **Captions:** write SRT/WebVTT from the final audio, not from the script.
6. **Check the file:** it exists, plays to the end, has the right size, length and sound; captions are spelled right; no other brand's logo is visible.

**Playwright recording:** `browser.newContext({ viewport, recordVideo: { dir, size } })`. Set `size` (the default shrinks to fit 800x800) and close the context, otherwise the file is not written. Quality is fine for drafts and demos; export a paid ad from an editor.

**FFmpeg** may be missing. Check with `Get-Command ffmpeg`. Installing is the owner's step (`winget install Gyan.FFmpeg`). Convert with `ffmpeg -i in.webm -c:v libx264 -pix_fmt yuv420p -crf 20 -movflags +faststart out.mp4`.

## 2. Commercial Promo & Export Standards
- **Story structure (15–60s):** Hook (`0–3s`, problem/visual hero) -> Value proof (`3–20s`, real UI/product shots) -> Motion accent / caption beat -> Single clear CTA (`last 3–5s`).
- **Aspect-ratio exports:**
  - **16:9** (`1920x1080` or `1280x720` laptop-safe draft): YouTube, landing hero, LinkedIn desktop.
  - **9:16** (`1080x1920`): Reels, Shorts, TikTok, WhatsApp Status — keep text inside central safe zones away from UI overlays.
  - **1:1** (`1080x1080`) or **4:5** (`1080x1350`): Instagram/LinkedIn feed.
- **Voiceover sync:** write the final script first, estimate pacing (~130–150 wpm English; slower for brand luxury or bilingual Roman-Urdu/English), record audio **before** locking scene durations.
- **Audio mix:** keep background music low under speech (ducking), peak below `-1 dBTP`, avoid harsh loudness jumps, and verify license clearance for every track/font/clip.

## 3. Laptop-Safe Rendering (i5, 16 GB RAM, No GPU)
- Preview at **720p / 24–30 fps** before committing to a `1080p` final encode; skip `4K`, heavy WebGL shaders, or simultaneous browser tabs during render.
- Prefer `H.264` (`yuv420p`, `-crf 20–23`, `faststart`) for universal social/web compatibility; offer muted `WebM`/MP4 loops with `poster` image for hero backgrounds.
- Store rendered videos and large raw footage **outside Git** (gitignored folder or OS media storage). Never commit multi-MB renders into source repos.

## 4. Approval & Rights Gate
- Verify commercial licensing for stock clips, fonts, music, voice services, and Remotion (check its company-size license terms before commercial client delivery).
- `/mak` drafts scripts, storyboards, timelines, and local renders only — **never** uploads or publishes to YouTube/IG/TikTok/X/Meta.

## Gotchas
- `media-use` sends usage telemetry (PostHog) unless `DO_NOT_TRACK=1` or `HYPERFRAMES_NO_TELEMETRY=1` is set; `brag` and `brag-slim` exist only in Antigravity.
- Never report a video as finished until the output file exists and was played.
- Reels and TikTok cover the bottom and right side with buttons: keep text in the middle.
