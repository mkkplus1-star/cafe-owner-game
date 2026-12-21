# CrazyGames build — Coffee Shop Tycoon: US Edition (English)

Source: `../en/index.html` → `index.html` (single file, 0.8 MB) · `coffee-shop-tycoon-crazygames.zip`.
Portal accepts a single `index.html` (zip → "Archive files are not supported"). Google Fonts (Inter / Playfair Display) are
still loaded from fonts.googleapis.com (falls back to system fonts offline).

## Build & verify
- `python3 build_crazygames.py` — regenerates `index.html` + zip from `../en/index.html` + `cg-bridge.js`.
- `python3 test_crazygames.py` — local Playwright QA with official SDK v3 in local mode: **ALL PASS**
  (`../evidence/crazygames/test-result.json`, `01…07-*.png`): SDK init; no console/page errors; only local + sdk.crazygames.com
  + Google Fonts hosts; gameplayStart/Stop on name+prologue modals, pause button, popup modals; rewarded ad via SDK
  (`showRewardedAd('rush_boost')`, reward only after adFinished, sim frozen while ad on screen); midgame ad fires after the
  day-3 day-end report closes (not on day 1); happytime on top tier (index 4, Franchise Flagship); mobile 390×844 overflow 0.
- `python3 make_covers.py` — `covers/coffee-shop-tycoon-us-edition-{landscape-1920x1080,portrait-800x1200,square-800x800}.png`.

## What the CrazyGames build changes (rules, numbers, texts untouched)
- head: GA4 + PWA-STORE-HEAD + Playgama adapter removed → CrazyGames SDK v3 + `cg-bridge.js`; SEO/OG tags pointing to GitHub Pages removed.
- removed: AdSense/ONE store/Playgama ad module, ad-slot placeholders, cross-promo/privacy footer, PWA service-worker registration.
- ads: `window.AdBridge.showRewarded(placement) → Promise<boolean>` now calls SDK `ad.requestAd('rewarded')`; on failure a toast
  shows the reason (`AdBridge.lastFailureMessage`); `adsDisabled/unfilled/adblock/adCooldown` → no reward, sim continues.
  SDK unavailable → true (pre-approval fallback). No banner slots.
- gameplay events: MutationObserver on `#modalWrap` class + `setPaused` wrapper → gameplayStart when `S && !modalOpen && !paused`,
  else gameplayStop. `happytime()` only when the café reaches the top tier (grade index 4).
- midgame ad: `reportModal` wrapper flags a pending ad when the day ends on a café tier-up or every 3rd day (`report.day % 3 === 0`);
  the ad is requested only once every popup in the queue has closed. `tick()` returns early while `CG.adBusy`.
- no audio in this game → muteAudio setting is a no-op (bridge still reads it).

## Developer Portal status (2026-12-21 13:24 KST, account Burrm / mkkplus1@gmail.com)
- **Game ID `a973f579-cdb5-4a98-8d28-2157b3760e2e`** — Draft · Basic Launch (created 17/12) · build
  `207dc0b0-de87-4d11-85ca-71149334570e` (English sync build uploaded 21/12 14:54 KST, replacing the 13:24 build `44eb1266…`).
  Draft settings: engine HTML5, name `Coffee Shop Tycoon: US Edition`, progress save = LocalStorage (APS), mobile ✓,
  orientation BOTH, mute-audio checkbox unchecked (no audio).
- Preview QA in real CrazyGames environment OK: game ran inside the CrazyGames iframe (name modal → prologue → live sim),
  SDK detected, no errors.
- **Submission blocked by CrazyGames holiday pause** ("New game submissions are paused from 21 Dec to 10 Jan… reopen on 10 Jan").
  The portal marks the QA step `submissionBlocked=true` and Details/Art steps are not reachable yet.
  Next step (on/after **2027-01-10**): open draft → Go to QA (Basic checklist: all Yes; T&C/Privacy = N/A — no personal data) →
  Details → Art → Submit. Non-exclusive.

## Listing text to fill in Details (when the pause lifts)
- Name: `Coffee Shop Tycoon: US Edition`
- Category: Simulation (management/idle) · Tags: cafe, coffee, tycoon, management, idle, simulation, business, schedule, staff
- Description: An idle cafe management sim with the real headaches of running a coffee shop: no-shows, understaffed rushes, and payroll. Set staff and owner schedules by day, weekday/weekend hours, and hire from 28 staff characters, track hourly sales at up to 4x speed — try running one before you open your own. Free web game.
- Controls: Mouse / touch — pick tabs (Operations, Staff, Hire, Stock, Equipment, Manage, Reviews); pause / 1× 2× 4× speed; number inputs for prices, hours, orders; mobile supported.
- Screenshots: `../en/evidence-local/*.png` (English), plus `../evidence/crazygames/02-gameplay-desktop.png`
- Covers: `covers/coffee-shop-tycoon-us-edition-*.png`
