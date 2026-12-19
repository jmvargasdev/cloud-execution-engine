"""Built SCE widget, synthetic MCP host. Optional private PGN/evidence input via SCE_PAYLOAD."""
import json, os, re
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
HTML=(ROOT/'cee/lae_widget.html').read_text()
payload={'kind':'cve_board','status':'ready','format':'pgn',
 'position':'1. e4 {SCE v1: Centro} e5 {SCE v1: Simetría} 2. Nf3 {SCE v1: Desarrollo} Nc6 {SCE v1: Defensa} *',
 'depth':8,'multipv':2,'mode':'hybrid','engine_evidence':None,'overlays':[]}
if os.getenv('SCE_PAYLOAD'):
 payload=json.loads(Path(os.environ['SCE_PAYLOAD']).read_text())
comments=re.findall(r'\{SCE v1:\s*([^}]+)\}',payload['position'])
assert comments
host="""<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<style>body{margin:0}iframe{width:100%;height:1400px;border:0}</style>
<iframe src="/widget" sandbox="allow-scripts"></iframe><script>
addEventListener('message',({source,data:m})=>{
 const f=document.querySelector('iframe');if(source!==f.contentWindow||m?.jsonrpc!=='2.0')return;
 const send=x=>f.contentWindow.postMessage({jsonrpc:'2.0',...x},'*');
 if(m.method==='ui/initialize')send({id:m.id,result:{protocolVersion:m.params.protocolVersion,hostInfo:{name:'SCE laboratory',version:'1.0.0'},hostCapabilities:{serverTools:{}},hostContext:{}}});
 else if(m.method==='ui/notifications/initialized')send({method:'ui/notifications/tool-result',params:PAYLOAD});
 else if(m.id!==undefined)send({id:m.id,result:{}});
});
</script>""".replace('params:PAYLOAD','params:'+json.dumps({'structuredContent':payload}).replace('<','\\u003c'))
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=os.getenv('CVE_CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox'])
 for width in (300,360,400,560,750,1000):
  page=browser.new_page(viewport={'width':width,'height':900})
  errors=[]
  page.on('pageerror',lambda e:errors.append(str(e)))
  page.route('http://app.test/**',lambda r:r.fulfill(content_type='text/html',body=HTML if r.request.url.endswith('/widget') else host))
  page.goto('http://app.test/')
  f=page.frame_locator('iframe')
  expect(f.locator('#position-count')).to_have_text(f'0 / {len(comments)} medias jugadas')
  expect(f.locator('#sce-text')).to_have_text('No hay comentario SCE para esta posición.')
  f.locator('#surface').focus()
  for i,c in enumerate(comments,1):
   page.keyboard.press('ArrowRight')
   expect(f.locator('#position-count')).to_have_text(f'{i} / {len(comments)} medias jugadas')
   expect(f.locator('#sce-text')).to_have_text(c.strip())
   expect(f.locator('#sce-title')).to_have_text(f.locator('#move-rows [aria-current=step]').inner_text())
  for c in reversed(comments[:-1]):
   page.keyboard.press('ArrowLeft');expect(f.locator('#sce-text')).to_have_text(c.strip())
  page.keyboard.press('End');expect(f.locator('#sce-text')).to_have_text(comments[-1].strip())
  assert f.locator('#sce-panel').evaluate('e=>{const b=document.querySelector("#surface").getBoundingClientRect(),p=e.getBoundingClientRect();return innerWidth<320?p.top>=b.bottom:p.left>=b.right}')
  assert not f.locator('#study-layout').evaluate('e=>document.documentElement.scrollWidth>innerWidth')
  f.locator('#mode').select_option('pure');expect(f.locator('#sce-panel')).to_be_hidden()
  f.locator('#mode').select_option('hybrid');expect(f.locator('#sce-text')).to_have_text(comments[-1].strip())
  f.locator('#pgn-box').fill('1. d4 d5 *');f.locator('#pgn-import').click()
  expect(f.locator('#sce-panel')).to_be_hidden()
  assert not errors,errors
  page.close()
 browser.close()
print('SCE: synchronized SAN/comment, navigation, mode, reset and responsive layout passed')
