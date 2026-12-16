import {Chess} from 'chess.js';
import {StudyTree} from './lae.mjs';
const resultRE=/^(?:1-0|0-1|1\/2-1\/2|\*)$/u;
const symbolNags={'!':1,'?':2,'!!':3,'??':4,'!?':5,'?!':6};
const normalStart=new Chess().fen();
const roster=['Event','Site','Date','Round','White','Black','Result'];
function line(){return {nodes:[],end:null,tail:[]};}
function fail(message,offset){throw Error(message+(offset===undefined?'':' (carácter '+(offset+1)+')'));}
function lex(s){
 if(typeof s!=='string'||s.length>200000)fail('PGN supera el límite de 200.000 caracteres');
 const out=[];let i=s.charCodeAt(0)===0xfeff?1:0;
 while(i<s.length){
  const offset=i,c=s[i];let m;
  if(/\s/u.test(c)){i++;continue;}
  if(c==='%'){
   if(i!==0&&s[i-1]!=='\n'&&s[i-1]!=='\ufeff')fail('Directiva % fuera del comienzo de línea',i);
   fail('No se admiten directivas PGN %',i);
  }
  if(c==='['){
   m=/^\[\s*([A-Za-z0-9_]+)\s+"((?:[^"\\\r\n]|\\["\\])*)"\s*\]/u.exec(s.slice(i));
   if(!m)fail('Etiqueta PGN inválida',i);
   out.push({type:'tag',name:m[1],value:m[2].replace(/\\(["\\])/gu,'$1'),offset});i+=m[0].length;
  }else if(c==='{'||c===';'){
   let j=i+1;while(j<s.length&&(c==='{'?s[j]!=='}':!(/[\r\n]/u.test(s[j]))))j++;
   if(c==='{'&&j===s.length)fail('Comentario sin cierre',i);
   out.push({type:'comment',kind:c==='{'?'brace':'line',value:s.slice(i+1,j),offset});
   i=j+(c==='{'?1:0);
  }else if(c==='('||c===')'){
   out.push({type:c,offset});i++;
  }else if((m=/^\d+[.]+/u.exec(s.slice(i)))){
   out.push({type:'number',offset,value:m[0]});i+=m[0].length;
  }else if((m=/^\$\d+/u.exec(s.slice(i)))){
   const value=Number(m[0].slice(1));if(value>255)fail('NAG fuera de 0–255',i);
   out.push({type:'nag',value,offset});i+=m[0].length;
  }else{
   m=/^[^\s()[\]{};$]+/u.exec(s.slice(i));
   if(!m)fail('Símbolo PGN inválido',i);
   out.push({type:resultRE.test(m[0])?'result':'san',value:m[0],offset});i+=m[0].length;
  }
  if(out.length>20000)fail('Demasiados elementos PGN',i);
 }
 return out;
}
const mark=t=>({type:'comment',kind:t.kind,value:t.value});
function moveOn(study, parent, san, at){
 const {fen}=study.nodes.get(parent);
 const board=new Chess(fen);let m;
 try{m=board.move(san,{strict:true});}catch{fail('Jugada ilegal o SAN inválido: '+san,at);}
 study.go(parent);
 const played=study.play(m.lan);
 return {id:played.id,san:m.san,fen:played.fen,before:fen,uci:m.lan,pre:[],ann:[]};
}
export function parsePgn(source,{rootFen=normalStart}={}){
 if(typeof source!=='string')fail('Se esperaba texto PGN');
 const token=lex(source),tags=new Map();let i=0,nodes=0;
 while(token[i]?.type==='tag'){
  const t=token[i++];if(tags.has(t.name))fail('Etiqueta repetida: '+t.name,t.offset);
  tags.set(t.name,t.value);
 }
 if(tags.has('Result')&&!resultRE.test(tags.get('Result')))fail('Resultado de cabecera no válido');
 if(tags.has('SetUp')&&!['0','1'].includes(tags.get('SetUp')))fail('SetUp debe ser 0 o 1');
 if(tags.get('SetUp')==='1'&&!tags.has('FEN'))fail('SetUp 1 requiere FEN');
 if(tags.get('SetUp')==='0'&&tags.has('FEN'))fail('SetUp 0 contradice la etiqueta FEN');
 const study=new StudyTree(tags.get('FEN')??rootFen),refs=new Map();
 function read(start,depth){
  if(depth>24)fail('Demasiados niveles de variantes');
  const branch=line();let current=start,last=null,no=false,pending=[];
  for(;i<token.length;){
   const t=token[i++];
   if(t.type===')'){
    if(depth===0||!last||no)fail('Cierre de variante inesperado',t.offset);
    branch.tail.push(...pending);return branch;
   }
   if(branch.end&&t.type!=='comment')fail('Solo se admite una partida por importación',t.offset);
   if(t.type==='comment'){
    if(branch.end)branch.tail.push(mark(t));
    else if(no||!last)pending.push(mark(t));
    else last.ann.push(mark(t));
   }else if(t.type==='number'){
    if(no)fail('Dos números de jugada consecutivos',t.offset);
    const [,turn,,, ,full]=study.nodes.get(current).fen.split(' ');
    if(t.value!==full+(turn==='w'?'.':'...'))fail('Número de jugada o bando inesperado: '+t.value,t.offset);
    no=true;
   }else if(t.type==='('){
    if(!last||no)fail('Variante sin jugada de referencia',t.offset);
    last.ann.push({type:'variation',line:read(study.nodes.get(last.id).parent,depth+1)});
   }else if(t.type==='nag'){
    if(!last||no)fail('Anotación sin jugada',t.offset);
    last.ann.push({type:'nag',value:t.value});
   }else if(t.type==='result'){
    if(no)fail('Falta jugada antes del resultado',t.offset);
    branch.end=t.value;
   }else if(t.type==='san'){
    if(++nodes>2400)fail('Demasiadas jugadas PGN',t.offset);
    const suffix=t.value.match(/[!?]+$/u)?.[0];
    if(suffix&&!Object.hasOwn(symbolNags,suffix))fail('Sufijo de anotación inválido',t.offset);
    const entry=moveOn(study,current,t.value.replace(/[!?]+$/u,''),t.offset);
    entry.pre=pending;pending=[];no=false;
    if(suffix)entry.ann.push({type:'nag',value:symbolNags[suffix]});
    if(!refs.has(entry.id))refs.set(entry.id,{branch,index:branch.nodes.length});
    branch.nodes.push(entry);current=entry.id;last=entry;
   }else fail('Etiqueta fuera de la cabecera',t.offset);
  }
  if(depth)fail('Variante sin cierre');
  if(no)fail('Número de jugada sin movimiento');
  branch.tail.push(...pending);return branch;
 }
 const root=read(0,0);
 if(root.end&&tags.has('Result')&&root.end!==tags.get('Result'))fail('Resultado incompatible con la cabecera');
 root.end??=tags.get('Result')??'*';
 study.restore();
 return {original:source,tags,root,study,refs};
}
export function recordMove(doc,node){
 if(node.id===0||doc.refs.has(node.id)) return;
 const anchor=node.parent===0?{branch:doc.root,index:-1}:doc.refs.get(node.parent);
 if(!anchor)fail('La rama no tiene un origen en la partida');
 const parent=doc.study.nodes.get(node.parent), uci=node.moves.at(-1);
 const board=new Chess(parent.fen),m=board.move({from:uci.slice(0,2),to:uci.slice(2,4),...(uci[4]?{promotion:uci[4]}:{})});
 const entry={id:node.id,san:m.san,uci,fen:node.fen,before:parent.fen,pre:[],ann:[]};
 const next=anchor.branch.nodes[anchor.index+1];
 if(next){
  const added=line();added.nodes.push(entry);next.ann.push({type:'variation',line:added});doc.refs.set(node.id,{branch:added,index:0});
 }else{
  anchor.branch.nodes.push(entry);
  doc.refs.set(node.id,{branch:anchor.branch,index:anchor.index+1});
  if(anchor.branch.end)anchor.branch.end='*';
 }
}
export function exportPgn(doc){
 const tags=new Map(doc.tags);
 const rootFen=doc.study.nodes.get(0).fen;
 if(rootFen!==normalStart||tags.has('FEN')){tags.set('SetUp','1');tags.set('FEN',rootFen);}
 for(const n of roster)if(!tags.has(n))tags.set(n,n==='Date'?'????.??.??':'?');
 tags.set('Result',doc.root.end??'*');
 const names=[...roster,...[...tags.keys()].filter(x=>!roster.includes(x)).sort()];
 const header=names.map(n=>'['+n+' "'+tags.get(n).replace(/["\\]/gu,'\\$&')+'"]').join('\n');
 const write=t=>t.type==='nag'?'$'+t.value:t.type==='variation'?'('+body(t.line)+')':t.kind==='line'?';'+t.value+'\n':'{'+t.value+'}';
 function body(b){
  const out=[];
  for(const e of b.nodes){
   const [,turn,,,,num]=e.before.split(' ');
   out.push(num+(turn==='w'?'.':'...'),...e.pre.map(write),e.san,...e.ann.map(write));
  }
  if(b.end)out.push(b.end);
  out.push(...b.tail.map(write));
  return out.join(' ');
 }
 return header+'\n\n'+body(doc.root)+'\n';
}

