// SPDX-License-Identifier: GPL-3.0-or-later
import {App} from '@modelcontextprotocol/ext-apps';
import {Chess} from 'chess.js';
import {engineSample,renderSVG,BOARD_CONFIG} from './board.mjs';
import {decodeToolResult} from './tool-result.mjs';
import {EvaluationSession,STOCKFISH_SHA,TOOL} from './esa.mjs';
import {StudyTree} from './lae.mjs';
import {parsePgn,exportPgn,recordMove} from './pgn.mjs';
import {mountInput} from './input.mjs';
import {candidates,drawArrows} from './arrows.mjs';
import {mountMoveList} from './move-list.mjs';
import {commentaryIndex,renderCommentary} from './sce.mjs';
import wK from './pieces/wK.svg';import wQ from './pieces/wQ.svg';import wR from './pieces/wR.svg';
import wB from './pieces/wB.svg';import wN from './pieces/wN.svg';import wP from './pieces/wP.svg';
import bK from './pieces/bK.svg';import bQ from './pieces/bQ.svg';import bR from './pieces/bR.svg';
import bB from './pieces/bB.svg';import bN from './pieces/bN.svg';import bP from './pieces/bP.svg';
const assets={wK,wQ,wR,wB,wN,wP,bK,bQ,bR,bB,bN,bP};
const $=n=>document.getElementById(n);
const app=new App({name:'CVE LAE Pilot',version:'1.0.0-sce.1-hotfix1'},{});
const evas=new EvaluationSession();
let pg=parsePgn('*'), data=null, connected=false, flipped=false, session=0, view=0, calls=0, flight=false, notice='';
const game=pg.study,hidden=new Set();
let commentary=commentaryIndex(pg);
const showMoves=mountMoveList({body:$('move-rows'),scroller:$('move-scroll'),chooser:$('move-line'),initial:$('restore'),onSelect:id=>change(game.go(id))});
const visual={scale:'balanced',palette:'lichess',frame:'minimal'};
const depth=()=>data?.depth??8, pv=()=>Number($('multipv').value);
function strictSample(){
 if(!data||$('mode').value==='strategic')return null;
 const n=game.current();const start=data.engine_evidence;
 const base=start?.binary_sha256===STOCKFISH_SHA&&start.depth_requested_cap===depth()&&start.multipv_requested_cap===pv()?engineSample(start,n):null;
 return evas.lookup({fen:n.fen,depth:depth(),multipv:pv()})??base;
}
function show(){
 const n=game.current();
 renderCommentary({title:$('sce-title'),body:$('sce-text'),panel:$('sce-panel')},commentary,n,$('mode').value);
 const strategic=$('mode').value==='pure'?[]:(data?.overlays??[]).filter(x=>x.ply===n.moves.length&&initialPaths.get(n.moves.length)===n.fen&&['mcep','csr'].includes(x.source));
 $('board').innerHTML=renderSVG(n.fen,assets,{...visual,flipped,marks:strategic.map(m=>({source:m.source,from:m.origin,to:m.target}))});
 $('fen').textContent=n.fen;
 $('marks').textContent=strategic.map(x=>x.source.toUpperCase()+': '+x.label).join(' · ');
 const evidence=strictSample();const best=evidence?.lines[0];
 const lines=evidence?.lines??[];
 const normalized=lines.map(({pv,d=0,depth:dep,cpWhite,mateWhite},i)=>({rank:i+1,depth:dep,score:cpWhite??mateWhite,pv:pv.slice(1).map(x=>x.from+x.to+(x.promotion??''))}));
 // Reconstruct exact UCI promotion from the before/after FEN if the renderer replay did not retain it.
 for(const [i,l] of normalized.entries())for(let j=0;j<l.pv.length;j++){
  const before=lines[i].pv[j].fen, after=lines[i].pv[j+1].fen;
  const m=new Chess(before).moves({verbose:true}).find(x=>x.lan.startsWith(l.pv[j])&&x.after===after);
  if(m)l.pv[j]=m.lan;else l.pv[j]='';
 }
 const sameDepth=normalized.every(x=>x.depth===best?.depth);
 const shown=sameDepth?candidates({status:'verified_remote',provider:'stockfish19-cee',perspective:'white',generation:view,nodeId:n.id,fen:n.fen,depth:best?.depth,multipv:pv(),lines:normalized},{...n,generation:view},{status:'verified_remote',provider:'stockfish19-cee'}):[];
 drawArrows($('arrows-svg'),$('show-arrows').checked?shown:[],{flipped,hidden});
 $('status').textContent=!data?'Esperando carga del piloto':$('mode').value==='strategic'?'Modo estratégico: sin evaluación':best?'Stockfish 19 remoto · profundidad '+best.depth+' · '+score(best):notice||'Sin evaluación para esta posición';
 $('pv').replaceChildren(...lines.map((line,i)=>{const p=document.createElement('p');p.textContent='PV '+(i+1)+' · '+score(line)+' · profundidad '+line.depth+' · '+line.pv.slice(1).map(m=>m.san).join(' ');return p;}));
 $('eval-bar').hidden=!best;
 if(best)$('eval-bar').value=best.mateWhite!==null?(best.mateWhite>0?100:0):50+50*Math.tanh(best.cpWhite/460);
 else $('eval-bar').removeAttribute('value');
 $('remote').disabled=!data||!connected||flight||calls>=12||$('mode').value==='strategic';
 $('request-state').textContent=flight?'Calculando…':calls+' de 12 consultas manuales';
 showMoves(pg,n.id);
 const nav=showMoves.navigation(n.id);
 for(const [id,command] of [['restore','start'],['previous','previous'],['next','next'],['end','end']]){
  $(id).disabled=nav[command]===n.id;
 }
 $('position-count').textContent=nav.index+' / '+nav.total+' medias jugadas';
 $('candidate-actions').replaceChildren(...shown.map(l=>{
  const row=document.createElement('div'),check=document.createElement('input'),title=document.createElement('label');
  check.type='checkbox';check.id='pv-'+l.rank;check.checked=!hidden.has(l.rank);
  title.htmlFor=check.id;title.textContent='Flecha '+l.rank;
  check.onchange=()=>{if(check.checked)hidden.delete(l.rank);else hidden.add(l.rank);drawArrows($('arrows-svg'),$('show-arrows').checked?shown:[],{flipped,hidden});};
  row.append(check,title,button('Explorar '+l.rank+' · '+new Chess(n.fen).move({from:l.move.slice(0,2),to:l.move.slice(2,4),...(l.move[4]?{promotion:l.move[4]}:{})}).san,()=>{
   let first=null;for(const move of l.pv){const node=game.play(move);recordMove(pg,node);first??=node.id;}
   if(first!==null)change(game.go(first));
  }));
  return row;
 }));
}
function button(name,fn){const b=document.createElement('button');b.type='button';b.textContent=name;b.onclick=fn;return b;}
function score(v){return v.mateWhite!==null?'Mate '+v.mateWhite:((v.cpWhite>=0?'+':'')+(v.cpWhite/100).toFixed(2)+' para blancas');}
const initialPaths=new Map();
function change(node){view++;notice='';control.reset();show();}
function install(doc){Object.assign(game,doc.study);doc.study=game;pg=doc;commentary=commentaryIndex(doc);change(game.current());}
const control=mountInput({target:$('hit'),game,promotion:$('promotion'),notice:$('notice'),onChange:n=>{recordMove(pg,n);change(n);}});
$('undo').onclick=()=>change(game.undo());$('redo').onclick=()=>change(game.redo());
function navigate(command){
 const id=game.current().id, destination=showMoves.navigation(id)[command];
 if(destination!==undefined&&destination!==id)change(game.go(destination));
}
for(const [id,command] of [['restore','start'],['previous','previous'],['next','next'],['end','end']]){
 $(id).onclick=()=>navigate(command);
}
$('surface').addEventListener('pointerdown',e=>{
 if(e.isPrimary&&e.button===0)$('surface').focus({preventScroll:true});
});
document.addEventListener('keydown',e=>{
 if(e.defaultPrevented||e.isComposing||e.ctrlKey||e.metaKey||e.altKey||e.shiftKey)return;
 if(e.target.closest?.('input,textarea,select,[contenteditable],#promotion'))return;
 const command={ArrowLeft:'previous',ArrowRight:'next',Home:'start',End:'end'}[e.key];
 if(command){e.preventDefault();navigate(command);}
});
$('flip').onclick=()=>{flipped=!flipped;control.orientation(flipped);show();};
$('multipv').onchange=()=>change(game.current());
$('show-arrows').onchange=show;$('mode').onchange=show;
for(const [key,id] of [['scale','visual-scale'],['palette','visual-palette'],['frame','visual-frame']]){
 $(id).onchange=()=>{const v=$(id).value;if(Object.hasOwn(BOARD_CONFIG[key],v)){visual[key]=v;show();}};
}
$('pgn-import').onclick=()=>{try{const doc=parsePgn($('pgn-box').value);session++;initialPaths.clear();data={...data,engine_evidence:null,overlays:[]};evas.replace();install(doc);$('pgn-message').textContent='Partida importada';}catch(e){$('pgn-message').textContent='Partida sin cambios: '+e.message;}};
$('pgn-export').onclick=()=>{$('pgn-box').value=exportPgn(pg);$('pgn-message').textContent='Copia de estudio con variantes';};
function download(value,name){
 const href=URL.createObjectURL(new Blob([value],{type:'application/x-chess-pgn;charset=utf-8'}));
 const a=Object.assign(document.createElement('a'),{href,download:name});
 document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(href),1500);
}
$('pgn-save').onclick=()=>download(exportPgn(pg),'partida-estudio.pgn');
$('pgn-original').onclick=()=>download(pg.original,'partida-original.pgn');
$('remote').onclick=async()=>{
 if(!connected||flight||calls>=12||!data)return;
 const n=game.current(),origin=session,epoch=view;
 const t=evas.begin(n.fen,depth(),pv());if(!t)return;
 calls++;flight=true;show();let reply;
 try{reply=decodeToolResult(await app.callServerTool({name:TOOL,arguments:t}));}catch{reply={code:'tool_error'};}
 const done=evas.finish(t,reply);flight=false;
 if(origin===session&&epoch===view)notice=done.code==='ok'?'Respuesta verificada':'Sin respuesta verificada: '+done.code;
 show();
};
function incoming(r){
 const out=decodeToolResult(r),d=out.payload;
 if(out.code!=='ok'||d?.kind!=='cve_board'||d.status!=='ready')return;
 try{
  const doc=d.format==='pgn'?parsePgn(d.position):parsePgn('*',{rootFen:d.position});
  initialPaths.clear();initialPaths.set(0,doc.study.nodes.get(0).fen);
  doc.root.nodes.forEach((n,i)=>initialPaths.set(i+1,n.fen));
  data=d;session++;evas.replace();$('multipv').value=String(d.multipv);$('mode').value=d.mode;install(doc);
 }catch(ex){$('status').textContent='El piloto no pudo abrir la posición: '+ex.message;}
}
app.ontoolresult=incoming;
let displayMode='inline',availableModes=[],displayBusy=false;
function updateDisplay(ctx={}){
 if(ctx.displayMode)displayMode=ctx.displayMode;
 if(Array.isArray(ctx.availableDisplayModes))availableModes=ctx.availableDisplayModes;
 const opposite=displayMode==='fullscreen'?'inline':'fullscreen';
 $('expand').hidden=!availableModes.includes(opposite);
 $('expand').disabled=displayBusy;
 $('expand').textContent=displayMode==='fullscreen'?'Volver':'Ampliar';
}
app.onhostcontextchanged=updateDisplay;
$('expand').onclick=async()=>{
 const mode=displayMode==='fullscreen'?'inline':'fullscreen';
 if(displayBusy||!availableModes.includes(mode))return;
 displayBusy=true;updateDisplay();
 const msg=$('display-message');msg.hidden=true;
 try{
  const result=await app.requestDisplayMode({mode});updateDisplay({displayMode:result.mode});
  if(result.mode!==mode){msg.textContent='El anfitrión no permite ese tamaño.';msg.hidden=false;}
 }catch{msg.textContent='No se pudo cambiar el tamaño de la vista.';msg.hidden=false;}
 finally{displayBusy=false;updateDisplay();}
};
app.connect().then(()=>{connected=true;updateDisplay(app.getHostContext());show();}).catch(()=>{$('status').textContent='Puente MCP no disponible';});
$('probe').onclick=async()=>{
 const parts=[];
 const bytes=Uint8Array.from([0,97,115,109,1,0,0,0]);
 try{await WebAssembly.instantiate(bytes);parts.push('WASM directo: permitido');}catch{parts.push('WASM directo: no permitido');}
 const src="onmessage=async()=>{try{await WebAssembly.instantiate(Uint8Array.from([0,97,115,109,1,0,0,0]));postMessage('Worker y WASM: permitidos')}catch{postMessage('Worker permitido, WASM no permitido')}}";
 let url,worker;try{
  url=URL.createObjectURL(new Blob([src],{type:'text/javascript'}));worker=new Worker(url);
  parts.push(await new Promise(resolve=>{const id=setTimeout(()=>resolve('Worker: sin respuesta'),2200);worker.onmessage=e=>{clearTimeout(id);resolve(e.data);};worker.onerror=()=>{clearTimeout(id);resolve('Worker: denegado o no disponible');};worker.postMessage(null);}));
 }catch{parts.push('Worker: no permitido');}finally{worker?.terminate();if(url)URL.revokeObjectURL(url);}
 $('probe-result').textContent=parts.join(' · ')+' (sonda mínima, no ejecuta Stockfish local)';
};
show();

