import {test} from 'node:test';
import assert from 'node:assert/strict';
import {decodeToolResult} from './tool-result.mjs';
const v={status:'verified_engine',schema_version:2,positions:[]};
const block=x=>({type:'text',text:JSON.stringify(x)});
test('structured result and existing text only',()=>{
 assert.deepEqual(decodeToolResult({structuredContent:v}).payload,v);
 assert.deepEqual(decodeToolResult({content:[block(v)]}).payload,v);
});
test('empty or unrelated structured block does not mask the evidence',()=>{
 assert.deepEqual(decodeToolResult({structuredContent:{},content:[{type:'text',text:'metadata'},block(v)]}).payload,v);
});
test('standard wrapped result',()=>{
 assert.deepEqual(decodeToolResult({result:{content:[block(v)]}}).payload,v);
});
test('invalid reply and hard error never produce a score',()=>{
 assert.equal(decodeToolResult({content:[block({status:'verified_engine',positions:[]})]}).code,'invalid_envelope');
 assert.equal(decodeToolResult({isError:true,content:[block(v)]}).code,'tool_error');
});
