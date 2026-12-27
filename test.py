from playwright.sync_api import sync_playwright
from pathlib import Path
from tempfile import gettempdir
with sync_playwright() as pw:
 b=pw.chromium.launch(headless=True)
 p=b.new_page()
 errors=[]
 p.on('pageerror',lambda e: errors.append(str(e)))
 p.set_default_timeout(5000)
 p.goto(Path('public/index.html').resolve().as_uri())
 assert not p.evaluate("flights.filter(row=>row.some((s,i)=>s.length>widths[i+1]))")
 for width in [1280,390,320,768]:
  p.set_viewport_size(dict(width=width,height=900))
  p.screenshot(path=f'{gettempdir()}/airport-{width}.png',full_page=True)
  assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
 p.click('#pause')
 for i in range(8):
  p.click('#next')
  p.click('#leave')
  assert p.locator('#dest').inner_text()==p.evaluate('schedule[page*6+2][2]')
  p.keyboard.press('Escape')
 p.click('#sound')
 p.click('#prev')
 p.wait_for_timeout(1200)
 print(p.locator('.tile i').count(),p.locator('#page').inner_text())
 p.emulate_media(reduced_motion='reduce')
 p.click('#next')
 assert p.locator('.tile i').count()==258
 assert not errors,errors
 p.emulate_media(reduced_motion='no-preference')
 p.wait_for_function("page===1",timeout=18000)
 print('Rotation passed')
