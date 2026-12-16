"""원스토어 스토어 스크린샷 촬영 — 《카페 사장 키우기》 실행 페이지.

사용:
  python3 onestore/shoot.py [URL] [출력폴더]
기본: 라이브 /onestore/ → onestore-assets/screens/ (720×1280 PNG 5장 + raw 원본)

장면: ① 프롤로그(타이틀) ② 점심 피크 운영 ③ 알바 면접 ④ 설비 투자 ⑤ 재고·발주
랜덤 이벤트 모달이 뜨면 닫고 이어서 촬영한다(모달이 열려 있으면 게임이 멈춘다).
"""
import asyncio
import json
import os
import sys

from PIL import Image
from playwright.async_api import async_playwright

CHROME = os.environ.get("CHROME", "/workspace/.chromelibs/chrome-wrap.sh")
if not os.path.exists(CHROME):
    CHROME = None

URL = sys.argv[1] if len(sys.argv) > 1 else "https://mkkplus1-star.github.io/cafe-owner-game/onestore/"
OUTDIR = sys.argv[2] if len(sys.argv) > 2 else "/workspace/work/cafe-owner-game/onestore-assets/screens"
RAW = OUTDIR + "/raw"
os.makedirs(RAW, exist_ok=True)
os.makedirs(OUTDIR, exist_ok=True)

# 열려 있는 모달의 버튼 하나를 눌러 닫는다(없으면 null).
DISMISS = """
() => {
  const w = document.getElementById('modalWrap');
  if (!w || getComputedStyle(w).display === 'none') return null;
  const r = document.getElementById('modalBox');
  const btns = [...r.querySelectorAll('button')];
  if (!btns.length) return 'no-button';
  const b = btns.find(x => /확인|닫기|계속|알겠|그냥/.test(x.innerText)) || btns[0];
  const t = b.innerText.trim();
  b.click();
  return t;
}
"""

CLICK_TEXT = """
(texts) => {
  const r = document.getElementById('modalBox');
  if (!r) return null;
  const b = [...r.querySelectorAll('button')].find(x => texts.some(t => x.innerText.includes(t)));
  if (!b) return null;
  const t = b.innerText.trim();
  b.click();
  return t;
}
"""


async def dismiss(pg, n=8, gap=450):
    out = []
    for _ in range(n):
        r = await pg.evaluate(DISMISS)
        if not r:
            break
        out.append(r)
        if r == "no-button":
            break
        await pg.wait_for_timeout(gap)
    return out


async def shot(pg, name):
    await dismiss(pg, 2, 300)
    await pg.evaluate("() => window.scrollTo(0, 0)")
    await pg.wait_for_timeout(350)
    await pg.screenshot(path=RAW + "/" + name + ".png")


async def main():
    errors = []
    info = {}
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox", "--disable-gpu"])
        ctx = await b.new_context(
            viewport={"width": 430, "height": 764},
            device_scale_factor=2,
            locale="ko-KR",
            timezone_id="Asia/Seoul",
        )
        pg = await ctx.new_page()
        pg.on("pageerror", lambda e: errors.append(str(e)))
        await pg.goto(URL, wait_until="load", timeout=60000)
        await pg.wait_for_timeout(1500)
        # 이전 촬영의 진행 저장이 남아 있지 않게 새 게임으로 시작한다.
        await pg.evaluate("() => { try { localStorage.clear(); } catch (e) {} }")
        await pg.reload(wait_until="load")
        await pg.wait_for_timeout(2500)

        # 이름 확정 → 프롤로그(타이틀) → 영업 시작
        try:
            await pg.evaluate(CLICK_TEXT, ["기본 이름으로 건너뛰기", "이 이름으로 시작하기"])
            await pg.wait_for_timeout(1100)
        except Exception as e:
            errors.append("name: %s" % e)
        await pg.screenshot(path=RAW + "/00-start.png")   # 프롤로그
        try:
            await pg.evaluate(CLICK_TEXT, ["영업 시작"])
            await pg.wait_for_timeout(1000)
        except Exception as e:
            errors.append("prologue: %s" % e)

        # ② 점심 피크 운영 — 시계를 피크 직전으로 옮기고 대기열이 쌓이는 순간을 잡는다
        try:
            await pg.evaluate("() => { act('tab', 'home'); if (typeof S !== 'undefined' && S) S.clockMin = 11 * 60 + 50; }")
            await pg.wait_for_timeout(500)
            for _ in range(45):
                await pg.wait_for_timeout(400)
                await dismiss(pg, 1, 350)          # 이벤트 모달은 닫고 계속(모달이 열려 있으면 시간이 멈춘다)
                st = await pg.evaluate(
                    "() => ({ q: (S.queue ? S.queue.length : 0), seated: Math.round(S.seated || 0), "
                    "served: S.today.served, tab: (typeof uiTab !== 'undefined') ? uiTab : null })"
                )
                if st["q"] >= 2 and st["served"] >= 8 and st["tab"] == "home":
                    await shot(pg, "01-home")
                    break
            else:
                await shot(pg, "01-home")
        except Exception as e:
            errors.append("home: %s" % e)

        # ③ 알바 면접
        try:
            await dismiss(pg, 2, 300)
            await pg.click("#tabs button:nth-child(3)", timeout=8000)
            await pg.wait_for_timeout(1300)
            await shot(pg, "02-hire")
        except Exception as e:
            errors.append("hire: %s" % e)

        # ④ 설비 투자
        try:
            await dismiss(pg, 2, 300)
            await pg.click("#tabs button:nth-child(5)", timeout=8000)
            await pg.wait_for_timeout(1300)
            await shot(pg, "03-facility")
        except Exception as e:
            errors.append("facility: %s" % e)

        # ⑤ 재고 · 발주
        try:
            await dismiss(pg, 2, 300)
            await pg.click("#tabs button:nth-child(4)", timeout=8000)
            await pg.wait_for_timeout(1300)
            await shot(pg, "04-stock")
        except Exception as e:
            errors.append("stock: %s" % e)

        info = await pg.evaluate(
            """() => ({ day: (typeof S !== 'undefined' && S) ? S.day : null,
                        grade: (typeof S !== 'undefined' && S) ? S.grade : null,
                        cash: (typeof S !== 'undefined' && S) ? S.cash : null,
                        served: (typeof S !== 'undefined' && S) ? S.today.served : null,
                        title: document.title })"""
        )
        await b.close()

    made = []
    for name in ["00-start", "01-home", "02-hire", "03-facility", "04-stock"]:
        src = RAW + "/" + name + ".png"
        if not os.path.exists(src):
            continue
        im = Image.open(src).convert("RGB").resize((720, 1280), Image.LANCZOS)
        out = "%s/%s-720x1280.png" % (OUTDIR, name)
        im.save(out, optimize=True)
        made.append((out, os.path.getsize(out)))
    print(json.dumps({"info": info, "errors": errors, "made": made}, ensure_ascii=False, indent=1))


asyncio.run(main())
