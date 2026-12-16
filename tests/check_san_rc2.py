from pathlib import Path
from time import time
import json
import os
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from playwright.sync_api import sync_playwright,expect
from starlette.testclient import TestClient
from cee.chess_mcp_oauth import OAuthConfig,SCOPE,app_for
from cee.cve_mcp import RESOURCE
CONF=OAuthConfig("https://chess.example.test/mcp","https://login.example.test/","https://login.example.test/keys","synthetic-client","synthetic-owner")
D=Path(__file__).resolve().parent
PILOT="ui://cve/board-lae-v1.0.0-pilot-rc2.html"
FEN="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
host="""<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{margin:0}</style><iframe src="/widget" sandbox="allow-scripts" style="width:100%;height:1350px;border:0"></iframe><script>
addEventListener('message',async ({source,data:m})=>{
 const f=document.querySelector('iframe');if(source!==f.contentWindow||m?.jsonrpc!=='2.0')return;
 const send=x=>f.contentWindow.postMessage({jsonrpc:'2.0',...x},'*');
 if(m.method==='ui/initialize')send({id:m.id,result:{protocolVersion:m.params.protocolVersion,hostInfo:{name:'Laboratory',version:'1.0.0'},hostCapabilities:{serverTools:{}},hostContext:{}}});
 else if(m.method==='ui/notifications/initialized')send({method:'ui/notifications/tool-result',params:INITIAL});
 else if(m.method==='tools/call')send({id:m.id,result:await fetch('/tool',{method:'POST',body:JSON.stringify(m.params)}).then(r=>r.json())});
 else if(m.id!==undefined)send({id:m.id,result:{}});
});
</script>"""
signer=rsa.generate_private_key(public_exponent=65537,key_size=2048)
class Keys:
 async def get(self,kid): return signer.public_key() if kid=='test' else None
t=jwt.encode(dict(iss=CONF.issuer,aud=CONF.resource,sub=CONF.owner_subject,
 client_id=CONF.client_id,iat=int(time())-1,exp=int(time())+300,jti='test',scope=SCOPE),signer,algorithm='RS256',headers={'typ':'at+jwt','kid':'test'})
headers={'Accept':'application/json,text/event-stream','MCP-Protocol-Version':'2025-11-25'}
with TestClient(app_for(Path(os.environ["CVE_STOCKFISH"]),CONF,Keys(),cve_enabled=True),base_url='https://chess.example.test') as server:
 def mcp(method,params,auth=True):
  h={**headers,**({'Authorization':'Bearer '+t} if auth else {})}
  r=server.post('/mcp',headers=h,json={'jsonrpc':'2.0','id':1,'method':method,'params':params})
  if auth:
   assert r.status_code==200,r.text
   return r.json()['result']
  return r.status_code
 assert mcp('resources/read',{'uri':PILOT},False)==401
 listed={x['name']:x for x in mcp('tools/list',{})['tools']}
 assert listed['cve_board']['_meta']['ui']['resourceUri']==RESOURCE
 m=listed['cve_board_lae_pilot']['_meta'];assert m['ui']['resourceUri']==m['openai/outputTemplate']==PILOT
 initial=mcp('tools/call',{'name':'cve_board_lae_pilot','arguments':{'format':'fen','position':FEN,'depth':8,'multipv':3}})
 assert initial.get('structuredContent',{}).get('status')=='ready',str(initial)[:220]
 html=mcp('resources/read',{'uri':PILOT})['contents'][0]['text']
 import chess
 from hashlib import sha256
 initial=mcp('tools/call',{'name':'cve_board_lae_pilot','arguments':{'format':'pgn','position':"1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 *",'depth':8,'multipv':3}})
 stable=mcp('resources/read',{'uri':RESOURCE})['contents'][0]['text']
 assert sha256(stable.encode()).hexdigest()=='57d8eb4362bba90fd202fc99d93722df8203d5e7f0e8402a3ed05e1492406215'
 assert sha256(html.encode()).hexdigest()=='3364a41528be80bed8144ad4ea1c88c5cc6d52611e55fa06dd51b02c8be1159c'
 out=Path(os.getenv('CVE_EVIDENCE',D.parent/'evidence'))
 out.mkdir(exist_ok=True,parents=True)
 base=Path(os.getenv('CVE_RC1_BUNDLE',os.environ["CVE_RC1_BUNDLE"])).read_text(encoding='utf-8')
 assert sha256(base.encode()).hexdigest()=='fd2affe2c5800253a672f644489961bdf59084c2aca89c355edfb86e1f055ea8'
 checks=['Recurso RC2 inequívoco','Sin token: 401','Recurso predeterminado ESA idéntico por SHA-256','RC1 publicado identificado por SHA-256']
 with sync_playwright() as w:
  b=w.chromium.launch(executable_path=os.environ["CVE_CHROMIUM"],args=['--no-sandbox'])
  print('Chromium:',b.version,flush=True)
  calls=[];pending=[];errors=[]
  policy={'Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; worker-src 'none'"}
  def page(mark='rc2',mobile=False):
   opts={'viewport':{'width':400 if mobile else 750,'height':1024}}
   if mobile:opts.update(is_mobile=True,has_touch=True,device_scale_factor=3)
   if mobile:assert opts['viewport']['width']==400
   pg=b.new_page(**opts);pg.on('pageerror',lambda e:errors.append(str(e)))
   def route(x):
    path=x.request.url.split('app.test')[-1]
    if path=='/':return x.fulfill(content_type='text/html',body=host.replace('INITIAL',json.dumps(initial)))
    if path=='/widget':return x.fulfill(content_type='text/html',body=base if mark=='rc1' else html,headers=policy)
    if path=='/tool':
     args=x.request.post_data_json;result=mcp('tools/call',args)
     calls.append({'args':args,'result':result.get('structuredContent',{})})
     pending.append((x,result));return
    return x.abort()
   pg.route('**/*',route);pg.goto('http://app.test/')
   return pg,pg.frame_locator('iframe')
  def labels(f,texts):
   expect(f.locator('#move-rows button')).to_have_text(texts)
   assert all(' ' not in x.strip() for x in f.locator('#move-rows button').all_text_contents())
  def highlight(f,move):
   expect(f.locator('#move-rows [aria-current=step]')).to_have_text(move)
  def import_pgn(f,value):
   f.locator('#pgn-box').fill(value);f.locator('#pgn-import').click()
   expect(f.locator('#pgn-message')).to_have_text('Partida importada')
  def position(f,uci):
   board=chess.Board()
   for u in uci:board.push_uci(u)
   expect(f.locator('#fen')).to_have_text(board.fen())
  def release(pg):
   for _ in range(50):
    if pending:break
    pg.wait_for_timeout(50)
   (x,result)=pending.pop(0);x.fulfill(json=result)
   return calls[-1]
  def match_engine(f,call):
   record=call['result'];args=call['args']['arguments']
   assert call['args']['name']=='cve_evaluate'
   assert record['status']=='verified_engine',record
   assert args['fen']==f.locator('#fen').text_content()
   expect(f.locator('#remote')).to_be_enabled()
   lines=record['engine_evidence']['positions'][0]['lines']; assert len(lines)==args['multipv']==3
   expect(f.locator('#status')).to_contain_text('Stockfish 19 remoto · profundidad 8')
   cp=lines[0]['cp_white']; expect(f.locator('#status')).to_contain_text(f'{cp/100:+.2f} para blancas')
   from math import tanh
   assert abs(float(f.locator('#eval-bar').get_attribute('value')) - (50+50*tanh(cp/460))) < 0.000001
   assert record['engine_evidence']['positions'][0]['fen']==args['fen']
   drawn=f.locator('#arrows-svg g').evaluate_all("(elements)=>elements.sort((a,b)=>a.dataset.rank-b.dataset.rank).map(el=>el.getAttribute('data-move'))")
   assert drawn==[x['pv_uci'][0] for x in lines],(drawn,lines[0])
   return [dict(move=x['pv_uci'][0],san=x['pv_san'][0]) for x in lines]
  old,of=page('rc1')
  expect(of.locator('#branches button').nth(4)).to_have_text('e2e4 e7e5 g1f3 b8c6')
  of.locator('#branches button').nth(8).click()
  old_board=of.locator('#board').inner_html()
  of.locator('main').screenshot(path=out/'01-RC1-defecto.png')
  checks.append('Defecto reproducido en el RC1 real')
  pg,f=page()
  expect(f.get_by_role('heading',name='LAE RC2 · Navegación SAN')).to_be_visible()
  labels(f,['e4','e5','Nf3','Nc6','Bb5','a6','Ba4','Nf6','O-O','Be7'])
  assert f.locator('#move-rows tr').count()==5
  assert f.locator('#move-rows tr').nth(4).locator('td').all_text_contents()==['O-O','Be7']
  f.get_by_role('button',name='4 negras: Nf6').click();highlight(f,'Nf6')
  position(f,'e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6'.split())
  assert f.locator('#board').inner_html()==old_board
  f.locator('main').screenshot(path=out/'02a-RC2-misma-posicion.png')
  checks.extend(['Diez SAN individuales en cinco turnos','Selección y resaltado por nodo','Mismo SVG renderizado que RC1 para idéntico FEN'])
  f.get_by_role('button',name='5 blancas: O-O').focus();pg.keyboard.press('Enter');highlight(f,'O-O')
  position(f,'e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1'.split())
  f.locator('#remote').click()
  f.get_by_role('button',name='2 negras: Nc6').click();highlight(f,'Nc6')
  old_call=release(pg)
  assert old_call['result']['status']=='verified_engine'
  expect(f.locator('#remote')).to_be_enabled()
  assert old_call['args']['arguments']['fen']!=f.locator('#fen').text_content()
  expect(f.locator('#arrows-svg g')).to_have_count(0)
  expect(f.locator('#eval-bar')).to_be_hidden()
  checks.extend(['Activación por teclado y enroque corto','Respuesta Stockfish tardía no contamina otro FEN'])
  f.locator('#remote').click();current_call=release(pg)
  variants=match_engine(f,current_call)
  assert f.locator('#candidate-actions button').all_text_contents()==[f'Explorar {i} · {x["san"]}' for i,x in enumerate(variants,1)]
  expect(f.locator('#eval-bar')).to_be_visible()
  f.locator('main').screenshot(path=out/'02-RC2-SAN-y-evaluacion.png')
  checks.append('Barra y tres flechas del FEN seleccionado, Stockfish 19 real')
  f.locator('#candidate-actions button').first.click()
  highlight(f,variants[0]['san'])
  f.locator('#pgn-export').click()
  assert '1. e4 1... e5 2. Nf3 2... Nc6 3. Bb5' in f.locator('#pgn-box').input_value()
  checks.append('Explorar una variante no reemplaza la línea principal')
  import_pgn(f,'1.e4 (1.d4 d5 (1...Nf6)) e5 2.Bc4 Nc6 3.Qh5 Nf6 4.Qxf7# 1-0')
  labels(f,['e4','e5','Bc4','Nc6','Qh5','Nf6','Qxf7#'])
  f.get_by_role('button',name='4 blancas: Qxf7#').click();highlight(f,'Qxf7#')
  assert f.locator('#move-line option').count()==3
  f.locator('#move-line').select_option('2');labels(f,['d4','Nf6']);highlight(f,'Nf6');position(f,['d2d4','g8f6'])
  f.get_by_role('button',name='1 blancas: d4').click();highlight(f,'d4')
  assert f.locator('#move-line').input_value()=='2'
  f.locator('#pgn-export').click()
  assert '(1. d4 1... d5 (1... Nf6))' in f.locator('#pgn-box').input_value()
  checks.extend(['Captura y mate Qxf7#','Variante anidada conserva línea, selección y exportación'])
  import_pgn(f,'[SetUp "1"]\n[FEN "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"]\n\n1.O-O O-O-O *')
  labels(f,['O-O','O-O-O']);f.get_by_role('button',name='1 negras: O-O-O').click();highlight(f,'O-O-O')
  import_pgn(f,'[SetUp "1"]\n[FEN "7k/8/8/8/8/6K1/p7/8 b - - 0 42"]\n\n42...a1=N *')
  labels(f,['a1=N']);assert f.locator('#move-rows tr').first.locator('th').text_content()=='42'
  assert f.locator('#move-rows tr').first.locator('td').all_text_contents()==['','a1=N']
  f.get_by_role('button',name='42 negras: a1=N').click();highlight(f,'a1=N')
  import_pgn(f,'[SetUp "1"]\n[FEN "7k/P7/6K1/8/8/8/8/8 w - - 0 1"]\n\n1.a8=R# 1-0')
  labels(f,['a8=R#']);f.get_by_role('button',name='1 blancas: a8=R#').click();highlight(f,'a8=R#')
  import_pgn(f,'1.e4 e5 2.Bb5 c6 3.Bxc6 dxc6 4.Qh5 Qd4 5.Qxf7+ *')
  labels(f,['e4','e5','Bb5','c6','Bxc6','dxc6','Qh5','Qd4','Qxf7+'])
  checks.extend(['Enroque largo','Promoción menor negra y PGN que comienza en 42…','Promoción con mate a8=R#','Capturas y jaque Qxf7+'])
  mp,mf=page(mobile=True)
  mf.get_by_role('button',name='5 blancas: O-O').tap();highlight(mf,'O-O')
  assert mf.locator('#move-scroll').evaluate('el=>el.clientWidth') <= 400
  assert mf.locator('#move-rows button').first.evaluate('el=>el.getBoundingClientRect().height') >= 44
  mf.locator('#move-scroll').screenshot(path=out/'03-RC2-movil-DPR3.png')
  long=' '.join(f'{i}. '+('Nf3 Nf6' if i%2 else 'Ng1 Ng8') for i in range(1,21))+' *'
  import_pgn(mf,long)
  scroll=mf.locator('#move-scroll')
  scroll.evaluate("el=>el.scrollTop=el.scrollHeight")
  mf.get_by_role('button',name='20 negras: Ng8').tap();highlight(mf,'Ng8')
  # Move-selection via keyboard/tab or undo/redo must reveal the current row in its own scrollport.
  for _ in range(25):mf.locator('#undo').evaluate('el=>el.click()')
  scroll.evaluate("el=>el.scrollTop=0")
  for _ in range(25):mf.locator('#redo').evaluate('el=>el.click()')
  assert scroll.evaluate('el=>el.scrollTop')>0
  assert mf.locator('#move-rows [aria-current=step]').get_attribute('aria-label')=='20 negras: Ng8'
  assert mf.locator('#move-rows [aria-current=step]').evaluate("""el=>{
   const r=el.getBoundingClientRect(),s=document.querySelector('#move-scroll').getBoundingClientRect();
   return r.bottom<=s.bottom && r.top>=s.top+document.querySelector('thead').getBoundingClientRect().height;
  }""")
  scroll.screenshot(path=out/'04-RC2-desplazamiento.png')
  checks.extend(['Toque y área activa ≥44 px a 400 px CSS, móvil emulado DPR3','Desplazamiento automático en lista de 40 medias jugadas'])
  assert not errors,errors
  checks.append('Sin excepciones en los tres renderizados')
  record={'native_chat':False,'chromium':b.version,'checks':checks,'sha256':sha256(html.encode()).hexdigest(),
          'rc2_uri':PILOT,'engine_version':'Stockfish 19','engine_callback':current_call,'tested_pv':variants}
  (out/'regresion-rc2.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
  print(json.dumps({'checks':len(checks),'engine':variants,'sha256':record['sha256']},ensure_ascii=False));b.close()
