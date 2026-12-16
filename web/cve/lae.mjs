// Isolated LAE-03/04 prototype; no shared deployment artifact.
import { Chess } from 'chess.js';

const UCI = /^[a-h][1-8][a-h][1-8][qrbn]?$/;
const INFO = /\bdepth (\d+)\b.*\bmultipv (\d+)\b.*\bscore (cp|mate) (-?\d+)([^]*?)\bpv ((?:[a-h][1-8][a-h][1-8][qrbn]?(?:\s+|$))+)$/;
const finiteInt = (n, min, max) => Number.isInteger(n) && n >= min && n <= max;
function play(chess, uci) {
  if (!UCI.test(uci)) throw new Error('invalid_uci');
  const result = chess.move({from:uci.slice(0,2),to:uci.slice(2,4),...(uci[4]?{promotion:uci[4]}:{})});
  if (!result || result.lan !== uci) throw new Error('illegal_move');
  return result;
}
export function validatePath(rootFen, moves) {
  if (typeof rootFen!=='string' || rootFen.length>120 || /[\r\n]/u.test(rootFen) || !Array.isArray(moves) || moves.length>600) throw new Error('invalid_position');
  const chess=new Chess(rootFen);
  const root=chess.fen();
  for (const move of moves) play(chess,move);
  return {chess,root};
}
export class StudyTree {
  constructor(rootFen=new Chess().fen()) {
    const {root}=validatePath(rootFen,[]);
    this.nodes=new Map([[0,Object.freeze({id:0,parent:null,rootFen:root,fen:root,moves:Object.freeze([])})]]);
    this.links=new Map(); this.cursor=0; this.redos=[];
  }
  current(){return this.nodes.get(this.cursor);}
  go(id){if(!this.nodes.has(id))throw new Error('unknown_node');this.cursor=id;this.redos=[];return this.current();}
  play(uci){
    const parent=this.current();
    const moves=[...parent.moves,uci];
    const {chess}=validatePath(parent.rootFen,moves);
    const key=parent.id+':'+uci;
    if(!this.links.has(key)){
      const id=this.nodes.size;
      this.nodes.set(id,Object.freeze({id,parent:parent.id,rootFen:parent.rootFen,fen:chess.fen(),moves:Object.freeze(moves)}));
      this.links.set(key,id);
    }
    return this.go(this.links.get(key));
  }
  undo(){const p=this.current().parent;if(p!==null){this.redos.push(this.cursor);this.cursor=p;}return this.current();}
  redo(){if(this.redos.length)this.cursor=this.redos.pop();return this.current();}
  restore(){return this.go(0);}
}
export class LiveAnalysis {
  constructor({spawn,render,sourceHash,readyMs=3000,searchMs=7000,drainMs=800,restartMs=100}) {
    if (!/^[a-f0-9]{64}$/.test(sourceHash)) throw new Error('missing_engine_hash');
    Object.assign(this,{spawn,render,sourceHash,readyMs,searchMs,drainMs,restartMs});
    this.generation=0; this.transport=0; this.stage='offline'; this.restored=false;
  }
  submit(node,{depth=12,multipv=3}={}) {
    const {chess,root}=validatePath(node.rootFen,node.moves);
    if (!finiteInt(depth,1,18)||!finiteInt(multipv,1,5)||!finiteInt(node.id,0,Number.MAX_SAFE_INTEGER)||chess.fen()!==node.fen) throw new Error('invalid_request');
    const generation=++this.generation;
    const legalCount=chess.moves().length;
    this.latest=Object.freeze({generation,nodeId:node.id,fen:node.fen,root,moves:Object.freeze([...node.moves]),depth,multipv,expected:Math.min(multipv,legalCount),terminal:chess.isGameOver(),historyKey:root+'|'+node.moves.join(' ')});
    this.render({generation,nodeId:node.id,fen:node.fen,status:this.latest.terminal?'terminal':'pending'});
    if (this.stage==='searching') this.stop();
    else if (this.stage==='idle') this.start();
    else if(this.stage==='offline'&&!this.latest.terminal) {this.restored=false;this.boot();}
    return generation;
  }
  schedule(ms,fn){clearTimeout(this.timer);this.timer=setTimeout(fn,ms);}
  destroy(){clearTimeout(this.timer);this.transport++;this.worker?.close();this.worker=null;this.stage='offline';this.job=null;}
  dispose(){this.latest=null;this.destroy();}
  boot(){
    const epoch=++this.transport;this.stage='uci';this.identity='';
    try {this.worker=this.spawn(s=>{if(epoch===this.transport)this.line(s);},()=>{if(epoch===this.transport)this.fail('worker_error');});this.worker.send('uci');}
    catch {this.fail('worker_start');return;}
    this.schedule(this.readyMs,()=>this.fail('worker_timeout'));
  }
  fail(reason){
    const job=this.latest;this.destroy();
    if(job&&!job.terminal)this.render({generation:job.generation,nodeId:job.nodeId,fen:job.fen,status:'unavailable',reason});
  }
  start(){
    if(!this.latest||this.latest.terminal||this.stage!=='idle')return;
    const job=this.latest;this.job=job;this.stage='searching';this.groups=new Map();this.shown=0;
    this.worker.send('setoption name MultiPV value '+job.multipv);
    this.worker.send('position fen '+job.root+(job.moves.length?' moves '+job.moves.join(' '):''));
    this.worker.send('go depth '+job.depth);
    this.schedule(this.searchMs,()=>{this.stop(true);});
  }
  stop(timedOut=false){
    if(this.stage!=='searching')return;
    const old=this.job;this.stage='draining';this.job=null;
    if(timedOut&&old===this.latest){this.latest=null;this.render({generation:old.generation,nodeId:old.nodeId,fen:old.fen,status:'unavailable',reason:'search_timeout'});}
    this.worker.send('stop');
    this.schedule(this.drainMs,()=>{
      const pending=this.latest&&!this.latest.terminal;
      this.destroy();
      if(pending&&!this.restored){this.restored=true;this.stage='backoff';this.schedule(this.restartMs,()=>{this.stage='offline';if(this.latest&&!this.latest.terminal)this.boot();});}
      else if(pending)this.fail('stop_timeout');
    });
  }
  line(raw){
    for (const part of String(raw).split(/\r?\n/)) this.handle(part.trim());
  }
  handle(s){
    if(this.stage==='uci'){
      if(s.startsWith('id name '))this.identity=s.slice(8);
      if(s==='uciok'){
        if(this.identity!=='Stockfish 19 Lite WASM'){this.fail('unexpected_engine');return;}
        this.stage='ready';this.worker.send('isready');
      }
      return;
    }
    if(this.stage==='ready' && s==='readyok'){clearTimeout(this.timer);this.stage='idle';this.start();return;}
    if(this.stage==='draining'){
      if(/^bestmove /u.test(s)){clearTimeout(this.timer);this.stage='idle';this.start();}
      return;
    }
    if(this.stage!=='searching')return;
    if(/^bestmove /u.test(s)){
      clearTimeout(this.timer);const job=this.job;this.job=null;this.stage='idle';this.latest=null;
      if(this.shown===0&&job)this.render({generation:job.generation,nodeId:job.nodeId,fen:job.fen,status:'unavailable',reason:'no_valid_evidence'});
      return;
    }
    const j=this.job;
    if(j!==this.latest||!s.startsWith('info '))return;
    const m=s.match(INFO);
    if(!m||/\b(?:upperbound|lowerbound)\b/u.test(m[5]))return;
    const [,d,k,kind,raw, ,tokens]=m;
    const depth=Number(d),rank=Number(k),score=Number(raw);
    if(!finiteInt(depth,1,j.depth)||depth<=this.shown||!finiteInt(rank,1,j.expected)||!finiteInt(score,-100000,100000))return;
    const pv=tokens.trim().split(/\s+/u);
    try{
      const {chess}=validatePath(j.root,j.moves);
      for(const move of pv)play(chess,move);
    }catch{return;}
    const white=score*(j.fen.split(' ')[1]==='w'?1:-1);
    const group=this.groups.get(depth)??new Map();
    group.set(rank,Object.freeze({rank,depth,pv:Object.freeze(pv),score:Object.freeze({kind,value:white||0})}));
    this.groups.set(depth,group);
    if(group.size!==j.expected||new Set([...group.values()].map(l=>l.pv[0])).size!==j.expected)return;
    this.shown=depth;
    for(const d of this.groups.keys())if(d<=depth)this.groups.delete(d);
    this.render(Object.freeze({status:'verified_browser',generation:j.generation,nodeId:j.nodeId,fen:j.fen,historyKey:j.historyKey,provider:'stockfish19-wasm-lite',engine:this.identity,sourceHash:this.sourceHash,perspective:'white',depth,multipv:j.multipv,lines:Object.freeze([...group.values()].sort((a,b)=>a.rank-b.rank))}));
  }
}

