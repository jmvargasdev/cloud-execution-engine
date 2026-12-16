"""LAE candidate: real built widget in isolated Chromium, synthetic MCP host, no engine call.
Run after npm ci and python web/cve/bundle_lae.py.
"""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
HTML=(ROOT/'cee/lae_widget.html').read_text()
PGN='1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 *'
FEN_START='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
FEN_E4='rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1'
FEN_FINAL='r1bqk2r/1pppbppp/p1n2n2/4p3/B3P3/5N2/PPPP1PPP/RNBQ1RK1 w kq - 4 6'
INITIAL={'structuredContent':{'kind':'cve_board','status':'ready','format':'pgn','position':PGN,'depth':8,
              'multipv':3,'mode':'hybrid','engine_evidence':None,'overlays':[]}}
HOST="""<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<style>body{margin:0}iframe{width:100%;height:1200px;border:0}</style>
<iframe src="/widget" sandbox="allow-scripts"></iframe><script>
addEventListener('message',({source,data:m})=>{
 const f=document.querySelector('iframe');if(source!==f.contentWindow||m?.jsonrpc!=='2.0')return;
 const send=x=>f.contentWindow.postMessage({jsonrpc:'2.0',...x},'*');
 if(m.method==='ui/initialize')send({id:m.id,result:{protocolVersion:m.params.protocolVersion,hostInfo:{name:'RC3 laboratory',version:'1.0.0'},hostCapabilities:{serverTools:{}},hostContext:innerWidth>=640?{displayMode:"inline",availableDisplayModes:["inline","fullscreen"]}:{}}});
 else if(m.method==='ui/notifications/initialized')send({method:'ui/notifications/tool-result',params:INITIAL});
 else if(m.method==='ui/request-display-mode')send({id:m.id,result:{mode:m.params.mode}});
 else if(m.id!==undefined)send({id:m.id,result:{}});
});
</script>""".replace('params:INITIAL','params:'+json.dumps(INITIAL))
checks=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.environ.get('CVE_CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox'])
 print('Chromium:',b.version)
 errors=[]
 def open_at(width,height=900,touch=False):
  pg=b.new_page(viewport={'width':width,'height':height},has_touch=touch,is_mobile=touch)
  pg.on('pageerror',lambda e:errors.append(str(e)))
  def route(r):
   path=r.request.url.split('app.test')[-1]
   if path=='/':r.fulfill(content_type='text/html',body=HOST)
   elif path=='/widget':r.fulfill(content_type='text/html',body=HTML,headers={'Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; worker-src 'none'"})
   else:r.abort()
  pg.route('**/*',route);pg.goto('http://app.test/')
  f=pg.frame_locator('iframe')
  expect(f.locator('#position-count')).to_have_text('0 / 10 medias jugadas')
  expect(f.locator('#move-rows button')).to_have_text(['e4','e5','Nf3','Nc6','Bb5','a6','Ba4','Nf6','O-O','Be7'])
  return pg,f
 def assert_pos(f,fen,step=None):
  expect(f.locator('#fen')).to_have_text(fen)
  if step:expect(f.locator('#move-rows [aria-current=step]')).to_have_text(step)
  else:expect(f.locator('#move-rows [aria-current=step]')).to_have_count(0)
  expect(f.locator('#eval-bar')).to_be_hidden()
 def geom(f):
  return f.locator('#study-layout').evaluate("""el=>{
   const b=el.querySelector('#surface').getBoundingClientRect(),s=el.querySelector('#history-pane').getBoundingClientRect(),last=el.querySelector('#move-rows tr:last-child').getBoundingClientRect(),list=el.querySelector('#move-scroll').getBoundingClientRect();
   return {board:[b.left,b.top,b.right,b.bottom],history:[s.left,s.top,s.right,s.bottom],last: last.bottom,scrollBottom:list.bottom, overflow:document.documentElement.scrollWidth>innerWidth}
  }""")
 def import_pgn(f,pgn):
  f.locator('#pgn-box').fill(pgn);f.locator('#pgn-import').click()
  expect(f.locator('#pgn-message')).to_have_text('Partida importada')
 for width in [560,640,750,1000,1280]:
  pg,f=open_at(width)
  g=geom(f)
  assert g['history'][0]>=g['board'][2] and abs(g['history'][1]-g['board'][1])<3,g
  assert g['last']<=g['scrollBottom'] and not g['overflow'],g
  checks.append(f'{width}px: panel lateral y 10 SAN visibles sin desbordamiento horizontal')
  if width==750:
   expect(f.locator('#expand')).to_have_text('Ampliar')
   f.locator('#expand').click();expect(f.locator('#expand')).to_have_text('Volver')
   f.locator('#expand').click();expect(f.locator('#expand')).to_have_text('Ampliar')
   checks.append('Solicitud de pantalla ampliada solo cuando el host la anuncia')
   out=Path(os.getenv('CVE_EVIDENCE',ROOT/'evidence'));out.mkdir(exist_ok=True,parents=True)
   f.get_by_role('button',name='2 negras: Nc6').click()
   f.locator('#study-layout').screenshot(path=out/'LAE_RC3_750.png')
   f.get_by_role('button',name='Inicio',exact=True).click()
   expect(f.get_by_role('button',name='Inicio',exact=True)).to_be_disabled()
   f.get_by_role('button',name='Siguiente',exact=True).click();assert_pos(f,FEN_E4,'e4')
   pg.keyboard.press('ArrowRight');expect(f.locator('#move-rows [aria-current=step]')).to_have_text('e5')
   pg.keyboard.press('ArrowLeft');assert_pos(f,FEN_E4,'e4')
   pg.keyboard.press('End');assert_pos(f,FEN_FINAL,'Be7')
   expect(f.get_by_role('button',name='Siguiente',exact=True)).to_be_disabled()
   pg.keyboard.press('Home');assert_pos(f,FEN_START)
   # Direct selection must not destroy the forward navigation path.
   f.get_by_role('button',name='2 negras: Nc6').click()
   pg.keyboard.press('ArrowRight');expect(f.locator('#move-rows [aria-current=step]')).to_have_text('Bb5')
   f.get_by_role('button',name='Anterior',exact=True).click();expect(f.locator('#move-rows [aria-current=step]')).to_have_text('Nc6')
   f.get_by_role('button',name='Final',exact=True).click();assert_pos(f,FEN_FINAL,'Be7')
   f.get_by_role('button',name='Inicio',exact=True).click();assert_pos(f,FEN_START)
   checks.extend(['Inicio, anterior, siguiente, final por botón y teclado','Límites deshabilitados; selección directa conserva avance'])
   # Preserve accessible board square navigation with focus on a square.
   s=f.locator('.board-hit').first;s.focus();pg.keyboard.press('ArrowRight')
   expect(f.locator('.board-hit').nth(1)).to_be_focused();assert_pos(f,FEN_START)
   f.locator('#surface').click(position={'x':1,'y':1})
   pg.keyboard.press('ArrowRight');assert_pos(f,FEN_E4,'e4')
   checks.append('Teclado de casillas preservado; superficie permite historial')
   import_pgn(f,'1.e4 (1.d4 d5 (1...Nf6)) e5 2.Bc4 Nc6 3.Qh5 Nf6 4.Qxf7# 1-0')
   f.locator('#move-line').select_option('2')
   expect(f.locator('#move-rows [aria-current=step]')).to_have_text('Nf6')
   # Move selector must retain its own native key behavior. Focus history instead.
   f.locator('#surface').focus();pg.keyboard.press('Home')
   expect(f.locator('#move-line')).to_have_value('2')
   pg.keyboard.press('ArrowRight');expect(f.locator('#move-rows [aria-current=step]')).to_have_text('d4')
   pg.keyboard.press('End');expect(f.locator('#move-rows [aria-current=step]')).to_have_text('Nf6')
   f.locator('#pgn-box').focus();pg.keyboard.press('Home');pg.keyboard.press('ArrowLeft')
   expect(f.locator('#move-rows [aria-current=step]')).to_have_text('Nf6')
   checks.extend(['Inicio y avance conservan variante anidada seleccionada','No captura teclas al editar PGN'])
   f.locator('#surface').focus()
   long=' '.join(f'{i}. '+('Nf3 Nf6' if i%2 else 'Ng1 Ng8') for i in range(1,21))+' *'
   import_pgn(f,long);f.locator('#surface').focus();pg.keyboard.press('End')
   expect(f.locator('#move-rows [aria-current=step]')).to_have_attribute('aria-label','20 negras: Ng8')
   assert f.locator('#move-scroll').evaluate('el=>el.scrollTop')>0
   assert f.locator('#move-rows [aria-current=step]').evaluate("""e=>{const b=e.getBoundingClientRect(),s=document.querySelector('#move-scroll').getBoundingClientRect();return b.bottom<=s.bottom && b.top>=s.top+document.querySelector('thead').getBoundingClientRect().height;}""")
   checks.append('PGN largo: solo la lista se desplaza al final y revela el nodo')
   f.locator('#study-layout').screenshot(path=out/'LAE_RC3_partida_larga.png')
  pg.close()
 for width in [320,400]:
  pg,f=open_at(width,touch=True)
  expect(f.locator('#expand')).to_be_hidden()
  g=geom(f);assert g['history'][1]>=g['board'][3] and not g['overflow'],g
  f.get_by_role('button',name='Final',exact=True).tap();assert_pos(f,FEN_FINAL,'Be7')
  assert f.locator('#move-rows button').first.evaluate('el=>el.getBoundingClientRect().height')>=44
  checks.append(f'{width}px táctil: panel apilado, navegación y botones ≥44px')
  if width==400:f.locator('#study-layout').screenshot(path=out/'LAE_RC3_movil.png')
  pg.close()
 assert not errors,errors
 checks.append('Sin errores JS en los siete tamaños')
 b.close()
print(json.dumps({'native_chat':False,'engine_called':False,'checks':checks},ensure_ascii=False,indent=2))
