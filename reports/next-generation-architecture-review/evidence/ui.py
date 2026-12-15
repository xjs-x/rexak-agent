from playwright.sync_api import sync_playwright
from pathlib import Path
from statistics import median
import json
with sync_playwright() as pw:
 b=pw.chromium.launch(headless=True,executable_path=str(next((Path.home()/"AppData/Local/ms-playwright/chromium_headless_shell-1234").rglob("chrome-headless-shell.exe"))))
 page=b.new_page(viewport={'width':1440,'height':900},offline=True)
 errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.set_content('<!doctype html><html><body><div id="root"></div></body></html>')
 page.add_style_tag(path='bundle/sample.css')
 page.add_script_tag(path='bundle/sample.js')
 print(errors)
 out={'browser':b.version,'samples':[]}
 for n in [30,100,500,1000,2000]:
  x=page.evaluate('n=>window.sample(n)',n)
  x['median']=median(x['update']);out['samples'].append(x)
  print(n,x['first'],x['median'],x['nodes']);assert x['cards']==n
 page.evaluate('window.start()')
 for i in range(1,6):
  page.wait_for_function(f'window.test?.data?.items?.length==={i*100}',timeout=3000)
  if i<5:page.evaluate('window.test.loadMore()')
 out['before']=page.evaluate('({...counts,total:test.total,cards:test.data.items.length+test.data.delegations.length})')
 page.wait_for_function('counts.direct>=10',timeout=6500)
 out['after']=page.evaluate('counts')
 print(out['before'],out['after'],errors)
 page.evaluate('window.showResults()')
 page.get_by_text('读取更早的发现',exact=True).click()
 page.wait_for_selector('#task-result-r100')
 def info():
  return page.evaluate("""()=>({n:document.querySelectorAll('.result-group article').length, tail:document.querySelector('#task-result-r100 .result-state')?.textContent,hasBoundary:!!document.querySelector('#task-result-r99'),hasNew:!!document.querySelector('#task-result-new')})""")
 out['resultsBefore']=info()
 page.evaluate('window.change()')
 page.wait_for_selector('#task-result-new',timeout=12000)
 out['resultsAfter']=info()
 print(out['resultsBefore'],out['resultsAfter'])
 assert not errors
 Path('ui.json').write_text(json.dumps(out,indent=1),'utf8')
 b.close()