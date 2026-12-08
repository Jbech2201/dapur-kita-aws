import os, sys, threading
HERE=os.path.dirname(os.path.abspath(__file__))
sys.path[:0]=[os.path.join(HERE,'fake'),os.path.join(HERE,'..','app')]
import app
from playwright.sync_api import sync_playwright
srv=app.ThreadingHTTPServer(('127.0.0.1',8097),app.Handler); threading.Thread(target=srv.serve_forever,daemon=True).start()
with sync_playwright() as p:
    b=p.chromium.launch(); g=b.new_page(viewport={'width':390,'height':844}); g.goto('http://127.0.0.1:8097/')
    g.screenshot(path=os.path.join(HERE,'menu.png'),full_page=True)
    g.fill('#mie','2'); g.fill('#sanger','1'); g.click('button'); print(g.url, 'Rp52.000' in g.content())
    g.screenshot(path=os.path.join(HERE,'struk.png'),full_page=True)
    for f in [{'mie':'0'},{'mie':'99'}]: print(g.request.post('http://127.0.0.1:8097/pesan',form=f).status)
    print('cross',g.request.post('http://127.0.0.1:8097/pesan',form={'mie':'1'},headers={'Origin':'http://x.test'}).status)
    b.close()
