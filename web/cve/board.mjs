// SPDX-License-Identifier: GPL-3.0-or-later
import { Chess } from 'chess.js';
const FILES = 'abcdefgh';
const PIECE = /^[wb][KQRBNP]$/;
const SQUARE = /^[a-h][1-8]$/;
const UCI = /^([a-h][1-8])([a-h][1-8])([qrbn])?$/;
const PAL = { motor: '#21604b', mcep: '#935f12', csr: '#324da6' };
const SYMBOL = /^[A-Za-z0-9_ .#;():,+/%-]+$/;

export function createTimeline({format, position}) {
  if (typeof position !== 'string' || position.length > 200_000) throw new Error('Entrada no válida');
  if (format === 'fen') return [{ply: 0, fen: new Chess(position).fen(), san: null}];
  if (format !== 'pgn') throw new Error('Formato desconocido');
  const chess = new Chess();
  chess.loadPgn(position, {strict: true});
  const history = chess.history({verbose: true});
  return [{ply:0, fen:history[0]?.before ?? chess.fen(), san:null}, ...history.map((m,i)=>({ply:i+1,fen:m.after,san:m.san,from:m.from,to:m.to}))];
}

export function replayVariation(fen, moves) {
  if (!Array.isArray(moves) || moves.length > 256) throw new Error('PV no válida');
  const chess = new Chess(fen);
  return [{fen:chess.fen(),san:null}, ...moves.map(uci=>{
    if (typeof uci !== 'string') throw new Error('UCI no válida');
    const match=UCI.exec(uci);
    if (!match) throw new Error('UCI no válida');
    const m=chess.move({from:match[1],to:match[2],...(match[3]?{promotion:match[3]}:{})});
    return {fen:chess.fen(),san:m.san,from:m.from,to:m.to};
  })];
}

export function engineSample(reply, frame) {
  if (reply?.status!=='verified_engine' || reply.engine!=='Stockfish 19' || reply.schema_version!==2 || reply.perspective!=='white' || !Array.isArray(reply.positions)) return null;
  const record=reply.positions.find(p=>{
    if (p?.fen === frame.fen) return true;
    try { return new Chess(p?.fen).fen() === frame.fen; } catch { return false; }
  });
  if (!record || !Array.isArray(record.lines)) return null; // no inheritance or interpolation
  const lines=record.lines.flatMap(line=>{
    const d=line?.depth_reached, c=line?.cp_white, m=line?.mate_white;
    if(!Number.isInteger(d)||d<1||d>20||!((Number.isInteger(c)&&m==null)||(Number.isInteger(m)&&c==null)))return [];
    try { const pv=replayVariation(frame.fen,line.pv_uci); if(pv.length<2)return []; return [{depth:d,cpWhite:c??null,mateWhite:m??null,pv}]; } catch{return [];}
  }).slice(0,5);
  return lines.length ? {source:'Stockfish 19',perspective:'white',lines} : null;
}

function pos(square, flipped) {
  if(!SQUARE.test(square))throw new Error('Casilla no válida');
  const x=FILES.indexOf(square[0]), y=8-Number(square[1]);
  return flipped?[7-x,7-y]:[x,y];
}

function svgPiece(key, source) {
  if(!PIECE.test(key)||typeof source!=='string'||source.length>12000)throw new Error('Pieza ausente');
  const parsed=/^<svg\b[^>]*\bviewBox="0 0 45 45"[^>]*>([\s\S]*)<\/svg>\s*$/.exec(source.trim());
  if(!parsed)throw new Error('SVG no válido');
  const body=parsed[1], remain=body.replace(/<\/?(?:g|path|circle|ellipse|rect|polygon|polyline|line)(?:\s+[a-zA-Z][a-zA-Z0-9-]*="[^"]*")*\s*\/?\s*>/g,'');
  const permitted=new Set(['fill','fill-rule','stroke','stroke-linecap','stroke-linejoin','stroke-width','stroke-miterlimit','stroke-opacity','fill-opacity','opacity','d','transform','cx','cy','r','rx','ry','x','y','x1','x2','y1','y2','width','height','points','stroke-dasharray']);
  for(const [,a,v] of body.matchAll(/\s+([a-zA-Z][a-zA-Z0-9-]*)="([^"]*)"/g))if(!permitted.has(a)||!SYMBOL.test(v)||/url\s*\(/i.test(v))throw new Error('Atributo SVG no permitido');
  if(remain.trim())throw new Error('Contenido SVG no permitido');
  return '<symbol id="'+key+'" viewBox="0 0 45 45">'+body+'</symbol>';
}

export const BOARD_CONFIG = Object.freeze({
  scale: Object.freeze({legacy:50/56, balanced:.95, full:1}),
  palette: Object.freeze({
    cve:Object.freeze({light:'#f1e5d4',dark:'#9c7759'}),
    lichess:Object.freeze({light:'#f0d9b5',dark:'#b58863'}),
  }),
  frame: Object.freeze({
    classic:Object.freeze({background:'#292923',coord:'#fff',keyline:null}),
    minimal:Object.freeze({background:'#f3efe6',coord:'#4c524a',keyline:'#b9ad99'}),
  }),
});
export function renderSVG(fen, assets, {flipped=false, marks=[], scale='legacy', palette='cve', frame='classic'}={}) {
  if (!Object.hasOwn(BOARD_CONFIG.scale,scale)||!Object.hasOwn(BOARD_CONFIG.palette,palette)||!Object.hasOwn(BOARD_CONFIG.frame,frame)) throw new Error('Configuración de tablero no válida');
  const colors=BOARD_CONFIG.palette[palette], border=BOARD_CONFIG.frame[frame];
  const b=new Chess(fen).board();
  const sz=56, pad=20, size=sz*8+2*pad;
  const C=(n)=>pad+n*sz+sz/2;
  let parts=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+size+' '+size+'" role="img" aria-label="Tablero de ajedrez"><title>Tablero de ajedrez Cburnett</title><desc>Piezas: Colin M. L. Burnett; SVG de Lichess, GPL-2.0-or-later. Verde: motor; ocre: MCEP; azul: CSR.</desc><defs>'];
  for(const side of ['w','b'])for(const type of 'KQRBNP'){const key=side+type;parts.push(svgPiece(key,assets[key]));}
  for(const [source,c] of Object.entries(PAL))parts.push('<marker id="marks-'+source+'" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="4" markerHeight="4" orient="auto"><path d="M0 0 L10 5 L0 10 z" fill="'+c+'"/></marker>');
  parts.push('</defs><rect width="100%" height="100%" fill="'+border.background+'"/>');
  if(border.keyline)parts.push('<rect x="17" y="17" width="454" height="454" fill="none" stroke-width="1" stroke="'+border.keyline+'"/>');
  for(let y=0;y<8;y++)for(let x=0;x<8;x++)parts.push('<rect x="'+(pad+x*sz)+'" y="'+(pad+y*sz)+'" width="56" height="56" fill="'+((x+y)%2?colors.dark:colors.light)+'"/>');
  for(let i=0;i<8;i++){
    parts.push('<text class="cve-coordinate" x="'+C(i)+'" y="'+(size-5)+'" text-anchor="middle" fill="'+border.coord+'" font-size="12">'+FILES[flipped?7-i:i]+'</text>');
    parts.push('<text class="cve-coordinate" x="10" y="'+(C(i)+4)+'" text-anchor="middle" fill="'+border.coord+'" font-size="12">'+(flipped?i+1:8-i)+'</text>');
  }
  const active=Array.isArray(marks)?marks.slice(0,24).filter(a=>a&&Object.hasOwn(PAL,a.source)&&SQUARE.test(a.to)&&(!a.from||SQUARE.test(a.from))):[];
  for(const m of active.filter(a=>!a.from)){const [x,y]=pos(m.to,flipped);parts.push('<circle cx="'+C(x)+'" cy="'+C(y)+'" r="23" fill="none" stroke-width="4" stroke="'+PAL[m.source]+'"/>');}
  for(const pc of b.flat().filter(Boolean)){
    const [x,y]=pos(pc.square,flipped);
    const piece=Number((sz*BOARD_CONFIG.scale[scale]).toFixed(4)), inset=(sz-piece)/2;
    const coord=(v)=>Number((pad+v*sz+inset).toFixed(4));
    parts.push('<use href="#'+pc.color+pc.type.toUpperCase()+'" x="'+coord(x)+'" y="'+coord(y)+'" width="'+piece+'" height="'+piece+'"/>');
  }
  for(const m of active.filter(a=>a.from&&a.from!==a.to)){const [x,y]=pos(m.from,flipped),[hx,hy]=pos(m.to,flipped);parts.push('<line x1="'+C(x)+'" y1="'+C(y)+'" x2="'+C(hx)+'" y2="'+C(hy)+'" stroke-width="5" stroke-linecap="round" stroke="'+PAL[m.source]+'" marker-end="url(#marks-'+m.source+')"/>');}
  parts.push('</svg>');
  return parts.join('');
}
