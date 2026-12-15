import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {EvaluationSession,syncEvaluation} from './esa.mjs';
import {decodeToolResult} from './tool-result.mjs';
const response=JSON.parse(readFileSync(process.env.ESA_EVIDENCE,'utf8'));
const {request_id,fen,depth,multipv}=response;
const ticket={request_id,fen,depth,multipv};
test('pinned Stockfish evidence accepts exact request and verified lines',()=>{
 const r=syncEvaluation(response,ticket);assert.equal(r.code,'ok');assert.equal(r.value.lines.length,2);
});
test('rejects mismatched FEN, request ID, depth cap and MultiPV',()=>{
 for(const k of ['request_id','fen','depth','multipv']){
  assert.equal(syncEvaluation({...response,[k]:null},ticket).code,'different_request');
 }
});
test('rejects wrong perspective, wrong binary, bad PV and wrong position',()=>{
 const e=response.engine_evidence;
 for(const change of [
  {...e,perspective:'black'}, {...e,binary_sha256:'wrong'},
  {...e,positions:[{...e.positions[0],fen:'4k3/8/8/8/8/8/8/4K3 w - - 0 1'}]},
  {...e,positions:[{...e.positions[0],lines:[{...e.positions[0].lines[0],pv_uci:['a1a8']}]}]},
  {...e,positions:[{...e.positions[0],lines:[{...e.positions[0].lines[0],depth_reached:depth+1}]}]},
 ]){
  assert.equal(syncEvaluation({...response,engine_evidence:change},ticket).code,'invalid_evidence');
 }
});
test('never commits a response from the prior board generation',()=>{
 const s=new EvaluationSession();const first=s.begin(fen,depth,multipv);
 s.replace();const now=s.begin(fen,depth,multipv);
 assert.equal(s.finish(first,{code:'ok',payload:{...response,request_id:first.request_id}}).code,'obsolete');
 assert.equal(s.lookup(now),undefined);
 assert.equal(s.finish(now,decodeToolResult({structuredContent:{},
   content:[{type:'text',text:JSON.stringify({...response,request_id:now.request_id})}]})).code,'ok');
 assert.equal(s.lookup({...now,multipv:5}),undefined);
 assert.equal(s.lookup({...now,fen:'unseen'}),undefined);
 assert.ok(s.lookup(now));
});
