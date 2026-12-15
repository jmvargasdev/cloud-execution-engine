// SPDX-License-Identifier: GPL-3.0-or-later
// Transitional MCP Apps hosts can return an empty structured block beside JSON text.
const object=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
const proof=x=>object(x)&&(
  ((x.kind==='cve_board'||x.kind==='cve_evaluation')&&typeof x.status==='string') ||
  (x.schema_version===2&&typeof x.status==='string'&&Array.isArray(x.positions))
);
export function decodeToolResult(response){
  const queue=[[response,0]]; let checked=0;
  while(queue.length&&checked++<28){
    const [x,depth]=queue.shift();
    if(depth>4||!object(x))continue;
    if(x.isError===true)return {code:'tool_error'};
    if(proof(x))return {code:'ok',payload:x};
    for(const k of ['structuredContent','result']){
      if(object(x[k]))queue.push([x[k],depth+1]);
    }
    if(Array.isArray(x.content)){
      for(const b of x.content.slice(0,8)){
        if(b?.type!=='text'||typeof b.text!=='string'||b.text.length>250_000)continue;
        try{queue.push([JSON.parse(b.text),depth+1]);}catch{}
      }
    }
    if(typeof x.code==='number'&&typeof x.message==='string')return {code:'tool_error'};
  }
  return {code:'invalid_envelope'};
}
