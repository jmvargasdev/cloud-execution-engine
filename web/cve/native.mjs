// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-License-Identifier: GPL-3.0-or-later
import {App} from '@modelcontextprotocol/ext-apps';
import {decodeToolResult} from './tool-result.mjs';
import {EvaluationSession,STOCKFISH_SHA,TOOL} from './esa.mjs';
import {createTimeline,renderSVG,engineSample,BOARD_CONFIG} from './board.mjs';
import wK from './pieces/wK.svg';import wQ from './pieces/wQ.svg';import wR from './pieces/wR.svg';import wB from './pieces/wB.svg';import wN from './pieces/wN.svg';import wP from './pieces/wP.svg';
import bK from './pieces/bK.svg';import bQ from './pieces/bQ.svg';import bR from './pieces/bR.svg';import bB from './pieces/bB.svg';import bN from './pieces/bN.svg';import bP from './pieces/bP.svg';
const assets={wK,wQ,wR,wB,wN,wP,bK,bQ,bR,bB,bN,bP};
const $=id=>document.getElementById(id);
const app=new App({name:'Chess Visual Engine',version:'1.0.1-rc.1'},{});
const visual={scale:'balanced',palette:'lichess',frame:'minimal'};
for(const [key, id] of [['scale','scale'],['palette','palette'],['frame','frame-style']]){
  $(id).value=visual[key];
  $(id).onchange=()=>{
    const choice=$(id).value;
    if(Object.hasOwn(BOARD_CONFIG[key],choice)){visual[key]=choice;render();}
  };
}
$('release-id').textContent='ESA v1.0.1-RC1';
const modes=new Set(['pure','strategic','hybrid']);
let game=[], index=0, flipped=false, branch=null, data=null, mode='hybrid', connected=false;
const evaluations=new EvaluationSession();
let moveButtons=[];
function button(text,action){const b=document.createElement('button');b.textContent=text;b.type='button';b.onclick=action;return b;}
function current(){return (branch?.frames??game)[branch?.index??index];}
function evidenceAt(frame){
  const initial=data?.engine_evidence;
  const reply=initial?.binary_sha256===STOCKFISH_SHA&&initial?.depth_requested_cap===data?.depth&&
    initial?.multipv_requested_cap===data?.multipv?initial:null;
  return evaluations.lookup({fen:frame.fen,depth:data.depth,multipv:data.multipv})??engineSample(reply,frame);
}
function positionMarks(frame, lines){
  const overlays= mode==='pure'||branch?[] :(data?.overlays??[]).filter(x=>x.ply===index&&(x.source==='mcep'||x.source==='csr'));
  const list=$('marks'); list.replaceChildren(...overlays.map(x=>{const p=document.createElement('li');p.textContent=x.source.toUpperCase()+': '+x.label;return p;}));
  const marks=overlays.map(x=>({source:x.source,from:x.origin,to:x.target}));
  if(mode!=='strategic' && lines?.[0]?.pv?.[1])marks.push({source:'motor',from:lines[0].pv[1].from,to:lines[0].pv[1].to});
  if(branch&&mode!=='strategic'&&branch.frames[branch.index+1]){
    let next=branch.frames[branch.index+1];marks.push({source:'motor',from:next.from,to:next.to});
  }
  return marks;
}
function render(){
  const frame=current();if(!frame)return;
  const ev=evidenceAt(frame);const lines=ev?.lines??[];
  $('board').innerHTML=renderSVG(frame.fen,assets,{...visual,flipped,marks:positionMarks(frame,lines)});
  const root=game[index];
  $('frame').textContent=branch?'Variante · '+branch.index+'/'+(branch.frames.length-1)+' · '+(frame.san??'raíz'):
    index+' / '+(game.length-1)+' medias jugadas · '+(root.san??'posición inicial');
  $('prev').disabled=(branch?.index??index)===0;
  $('next').disabled=branch?branch.index===branch.frames.length-1:index===game.length-1;
  $('jump').value=String(index);$('unbranch').hidden=!branch;
  for(let i=0;i<moveButtons.length;i++)moveButtons[i].setAttribute('aria-current',i===index?'step':'false');
  $('refresh').disabled=!connected||!!evaluations.pending||evaluations.requests>=12;
  const show=mode!=='strategic';
  $('bar').hidden=!(show&&lines.length);
  $('evaluation').textContent=!show?'Modo estratégico: sin cifras en el tablero.':!lines.length?'Sin evaluación de esta posición.':
    score(lines[0])+' · profundidad '+lines[0].depth+' · perspectiva blanca';
  if(show&&lines.length){let v=lines[0];$('bar').value=v.mateWhite!==null?(v.mateWhite>0?100:0):50+50*Math.tanh(v.cpWhite/460);}
  $('pvs').replaceChildren(...(show?lines.map((l,i)=>button('PV '+(i+1)+' · '+score(l)+' · '+l.pv.slice(1).map(x=>x.san).join(' '),()=>{
    branch={frames:l.pv,index:Math.min(1,l.pv.length-1)};render();
  })):[]));
  $('sample').textContent=game.length>1?'Muestra inicial: '+(data?.engine_evidence?.positions?.length??0)+' posiciones de '+(game.length-1)+'. Los huecos no se estiman.':'Las diferencias dependen de los límites reales de análisis.';
}
function score(v){return v.mateWhite!==null?'Mate '+(v.mateWhite>0?'+':'')+v.mateWhite:(v.cpWhite>=0?'+':'')+(v.cpWhite/100).toFixed(2);}
function ingest(result){
  const {payload:content}=decodeToolResult(result);
  if(content?.kind!=='cve_board')return;
  $('status').textContent=' '+content.status;
  if(content.status!=='ready')return;
  try{
    game=createTimeline({format:content.format,position:content.position});
    data=content;mode=modes.has(data.mode)?data.mode:'hybrid';
    index=0;branch=null;evaluations.replace();
    if(game.length>1&&data.engine_evidence?.positions?.length){
      const sampled=data.engine_evidence.positions[0]?.ply_before_move;
      if(Number.isInteger(sampled)&&sampled>=0&&sampled<game.length)index=sampled;
    }
    $('jump').max=String(game.length-1);$('mode').value=mode;
    moveButtons=game.map((f,i)=>{const b=button(i?i+' '+f.san:'Inicio',()=>seek(i));b.className='current-on-focus';return b;});
    $('notation').replaceChildren(...moveButtons);$('widget').hidden=false;
    $('status').textContent=connected?'Tablero listo · análisis autenticado disponible':'Tablero listo · sin conexión de análisis interactivo';render();
  }catch{$('status').textContent='No se pudo reconstruir la partida. No se muestran evaluaciones.';}
}
function seek(i){index=i;branch=null;render();}
$('prev').onclick=()=>{if(branch)branch.index=Math.max(0,branch.index-1);else index=Math.max(0,index-1);render();};
$('next').onclick=()=>{if(branch)branch.index=Math.min(branch.frames.length-1,branch.index+1);else index=Math.min(game.length-1,index+1);render();};
$('jump').oninput=()=>seek(Number($('jump').value));$('flip').onclick=()=>{flipped=!flipped;render();};
$('unbranch').onclick=()=>{branch=null;render();};
$('mode').onchange=()=>{const x=$('mode').value;if(modes.has(x))mode=x;render();};
const notices={
  ok:'Stockfish respondió para la posición solicitada',
  tool_error:'ChatGPT indicó un error en la llamada al motor.',
  invalid_envelope:'El puente no entregó un resultado MCP legible.',
  different_request:'El resultado no corresponde a la solicitud activa.',
  invalid_evidence:'La evidencia no pasa la verificación de posición o variantes.',
  terminal:'Posición terminal: no requiere evaluación.',
  busy:'Motor ocupado. Intenta de nuevo en unos segundos.'
};
$('refresh').onclick=async()=>{
  const target=current();if(!target||!connected||evaluations.pending||evaluations.requests>=12)return;
  if(evaluations.lookup({fen:target.fen,depth:data.depth,multipv:data.multipv})){
    $('status').textContent='Resultado actual de esta sesión';render();return;
  }
  const ticket=evaluations.begin(target.fen,data.depth,data.multipv);
  if(!ticket)return;
  render();$('status').textContent='Consultando al motor…';
  let answer;
  try{answer=decodeToolResult(await app.callServerTool({name:TOOL,arguments:ticket}));}
  catch{answer={code:'tool_error'};}
  const {code}=evaluations.finish(ticket,answer);
  if(code==='obsolete')return;
  const same=current()?.fen===ticket.fen;
  $('status').textContent=same?(notices[code]??'El motor no devolvió una evaluación verificada.'):
    'La posición cambió: la respuesta anterior no se muestra en este tablero.';
  render();
};
app.ontoolresult=ingest;
app.connect().then(()=>{connected=true;if(data){$('status').textContent='Tablero listo · análisis autenticado disponible';render();}})
  .catch(()=>{$('status').textContent='Este cliente no abrió el puente interactivo MCP Apps.';});
