// SPDX-License-Identifier: GPL-3.0-or-later
import {engineSample} from './board.mjs';

export const STOCKFISH_SHA='0f83d24cc46d2c66c60f16001af5444873bc112b7d028594513426894c12da19';
export const TOOL='cve_evaluate';
export function syncEvaluation(reply,ticket){
  if(reply?.kind!=='cve_evaluation'||reply.version!==1)return {code:'invalid_envelope'};
  if(reply.request_id!==ticket.request_id||reply.fen!==ticket.fen||
     reply.depth!==ticket.depth||reply.multipv!==ticket.multipv)return {code:'different_request'};
  const evidence=reply.engine_evidence;
  if(!evidence||reply.status!==evidence.status)return {code:'invalid_evidence'};
  if(evidence.status!=='verified_engine')return {code:evidence.status};
  const {positions}=evidence;
  if(evidence.binary_sha256!==STOCKFISH_SHA||evidence.depth_requested_cap!==ticket.depth||
     evidence.multipv_requested_cap!==ticket.multipv||!Array.isArray(positions)||positions.length!==1||
     !Array.isArray(positions[0]?.lines)||positions[0].lines.length<1||
     positions[0].lines.length>ticket.multipv||
     positions[0].lines.some(v=>!Number.isInteger(v?.depth_reached)||v.depth_reached>ticket.depth)){
    return {code:'invalid_evidence'};
  }
  const computed=engineSample(evidence,{fen:ticket.fen});
  if(!computed||computed.lines.length!==positions[0].lines.length)return {code:'invalid_evidence'};
  return {code:'ok',value:computed};
}

export class EvaluationSession{
  constructor(){this.generation=0;this.serial=0;this.replace();}
  replace(){this.generation++;this.cache=new Map();this.pending=null;this.requests=0;}
  key({fen,depth,multipv}){return JSON.stringify([fen,depth,multipv]);}
  lookup(ticket){return this.cache.get(this.key(ticket));}
  begin(fen,depth,multipv){
    if(this.pending||this.requests>=12)return null;
    const request_id='esa-'+this.generation+'-'+(++this.serial);
    const t=Object.freeze({request_id,fen,depth,multipv});
    this.requests++;this.pending=t;return t;
  }
  finish(ticket,decoded){
    if(this.pending!==ticket)return {code:'obsolete'};
    this.pending=null;
    if(decoded?.code!=='ok')return {code:decoded?.code??'tool_error'};
    const result=syncEvaluation(decoded.payload,ticket);
    if(result.code==='ok')this.cache.set(this.key(ticket),result.value);
    return result;
  }
}
