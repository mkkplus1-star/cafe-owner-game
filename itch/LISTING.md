# itch.io 업로드 키트 — Coffee Shop Tycoon: US Edition

**라이브: https://mkkplus1-star.itch.io/coffee-shop-tycoon** (2026-12-21 공개, Published · 2026-12-24 설명·커버 "20 staff characters"로 수정)

itch.io 계정으로 이 폴더의 파일을 올린다.

## 올릴 것

| 파일 | itch.io 화면에서 |
|---|---|
| `coffee-shop-tycoon-en.zip` (445KB) | Uploads → Game file (Kind of game: **HTML**, "This file will be played in the browser" 체크) |
| `cover-630x500.png` (1260×1000) | Cover image |
| `screenshots/desktop-01-start.png` | Screenshot 1 — 카페 이름 정하기 |
| `screenshots/desktop-02-gameplay.png` | Screenshot 2 — Operations (게임 플레이) |
| `screenshots/desktop-03-staff.png` | Screenshot 3 — Staff Management |
| `screenshots/mobile-02-gameplay.png` | Screenshot 4 — 모바일 |

업로드 설정:

- Kind of project: **HTML**
- Release status: Released
- Pricing: **$0 or donate**
- Genre: **Simulation**
- Embed options: **Click to launch in fullscreen** · Mobile friendly 체크 · Orientation Default · Scrollbars 체크 안 함
- AI disclosure: Yes — Graphics, Text & Dialog, Code

## 붙여넣을 문구

**Title**

```
Coffee Shop Tycoon: US Edition
```

**Project URL**

```
coffee-shop-tycoon
```

**Short description (tagline — 120자 이하)**

```
No-shows, understaffed rushes and payroll — run a real-feeling coffee shop before you open your own.
```

**Description (HTML)**

```html
<p><strong>No-shows, understaffed rushes and payroll — run a real-feeling coffee shop before you open your own.</strong></p>
<p>Coffee Shop Tycoon: US Edition is an idle cafe management sim built around the real headaches of running a coffee shop. You left your engineering job at Brightline Chemical, pooled your savings and a small business loan, and opened a neighborhood cafe with one employee, Emma.</p>
<p><strong>Run the shop day by day</strong></p>
<ul>
<li>Set weekday and weekend hours in 30-minute steps, and schedule staff and the owner by day and shift.</li>
<li>Hire from 20 staff characters with their own experience, speed, friendliness, reliability and wage demands.</li>
<li>Plan the menu and prices across drinks and baked goods, with daily costs and margins for every item.</li>
<li>Stock beans (House vs Specialty), equipment and kiosk upgrades; weather and rush hours change traffic.</li>
<li>Follow US pay rules — $15–$20/hr, tip pool, 1.5× overtime past 40 hours a week.</li>
<li>Step in at the counter yourself when a rush hits: faster service, but it drains stamina.</li>
</ul>
<p><strong>Grow from corner shop to franchise</strong></p>
<p>Build reputation and climb through five cafe grades — from Neighborhood Cafe to Franchise Flagship — while reviews, events and regulars react to how you run the place. Track hourly sales at ×1, ×2 or ×4 speed, take a break and still collect offline earnings, and carry your save between devices with a save code.</p>
<p>Free to play in your browser — no account, no download. Plays on desktop and mobile.</p>
<p>Korean version: <a href="https://mkkplus1-star.github.io/cafe-owner-game/" target="_blank" rel="noopener">mkkplus1-star.github.io/cafe-owner-game/</a><br>
English web version: <a href="https://mkkplus1-star.github.io/cafe-owner-game/en/" target="_blank" rel="noopener">mkkplus1-star.github.io/cafe-owner-game/en/</a></p>
```

**Tags (8개, 최대 10개)**

```
tycoon, management, idle, economy, resource-management, casual, singleplayer, food
```

**AI disclosure**

- 답: **Yes**
- 분류: **Graphics**, **Text & Dialog**, **Code**
- Statement: `Created with Gemini assistance for code, text and character portraits, with human direction and editing.`

## 빌드 / 검증

```bash
python3 itch/build_itch.py      # en/index.html → itch/index.html + coffee-shop-tycoon-en.zip
python3 itch/verify_itch.py     # 데스크톱 1440×900 · 모바일 390×844, 콘솔 에러 0건 (PASS)
python3 itch/shoot_cover.py     # cover-630x500.png 렌더
```

itch 빌드에서 바꾼 것(게임 로직·밸런스 무변): GA4·Playgama 어댑터 태그·PWA head/sw·canonical/hreflang/OG URL·JSON-LD 제거,
상·하단 AdSense 자리(#ad-top/#ad-bottom)와 하단 타 게임·개인정보 링크 삭제. Google Fonts(Inter·Playfair Display)는 유지.
