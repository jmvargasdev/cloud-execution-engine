import {test} from 'node:test';
import assert from 'node:assert/strict';
import {parsePgn,exportPgn} from './pgn.mjs';
import {commentaryIndex,commentaryAt,renderCommentary} from './sce.mjs';
import {engineSample} from './board.mjs';

const doc=parsePgn('1. e4 {SCE v1: Centro} (1. d4 {SCE v1: Otra línea} d5) e5 {SCE v1: Simetría} 2. Nf3 {Nota normal} Nc6 {SCE v1: Desarrollo} *');
const map=commentaryIndex(doc);
test('exact legal mainline node, backward and forward, no annotation leakage',()=>{
 assert.equal(map.size,3);
 for(const i of [0,1,3,1,0,2]){
  const e=doc.root.nodes[i];
  const n=doc.study.go(e.id);
  const expected={e4:'Centro',e5:'Simetría',Nc6:'Desarrollo'}[e.san];
  assert.equal(commentaryAt(map,n)?.text,expected);
 }
 const n=doc.study.go(doc.root.nodes[0].ann.find(x=>x.type==='variation').line.nodes[0].id);
 assert.equal(commentaryAt(map,n),null);
 assert.equal(commentaryAt(map,{...doc.study.go(doc.root.nodes[0].id),fen:'invalid'}),null);
});
test('pure mode, missing, duplicate, plain text rendering and new game reset',()=>{
 const title={},body={},panel={};
 const dom={title,body,panel};
 renderCommentary(dom,map,doc.study.go(doc.root.nodes[0].id),'hybrid');
 assert.equal(panel.hidden,false);assert.equal(body.textContent,'Centro');
 renderCommentary(dom,map,doc.study.go(0),'hybrid');
 assert.match(body.textContent,/No hay/);
 renderCommentary(dom,map,doc.study.go(doc.root.nodes[0].id),'pure');
 assert.equal(panel.hidden,true);
 const next=parsePgn('1. d4 {SCE v1: <img onerror=alert(1)>} d5 {SCE v1: A} {SCE v1: B} *');
 const idx=commentaryIndex(next);
 renderCommentary(dom,idx,next.study.go(next.root.nodes[0].id),'hybrid');
 assert.equal(body.textContent,'<img onerror=alert(1)>');assert.equal(idx.size,1);
 assert.equal(commentaryIndex(parsePgn('1. e4 *')).size,0);
});
test('round trip retains comments; engine data never inherited from another position',()=>{
 const imported=parsePgn(exportPgn(doc));assert.equal(commentaryIndex(imported).size,3);
 const e=doc.root.nodes[0];
 const sample={status:'verified_engine',engine:'Stockfish 19',schema_version:2,perspective:'white',positions:[{fen:e.fen,lines:[{depth_reached:8,cp_white:15,mate_white:null,pv_uci:['e7e5']}]}]};
 assert.equal(engineSample(sample,doc.study.go(e.id)).lines[0].pv[1].san,'e5');
 assert.equal(engineSample(sample,doc.study.go(doc.root.nodes[1].id)),null);
});
