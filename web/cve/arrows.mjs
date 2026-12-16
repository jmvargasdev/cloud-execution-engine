const sq=/^[a-h][1-8]$/u,uci=/^[a-h][1-8][a-h][1-8][qrbn]?$/u;
const files='abcdefgh';
const colors=['#126149','#2161a0','#8c410e','#633892','#343943'];
const ns='http://www.w3.org/2000/svg';
export function candidates(e,frame,{status='verified_browser',provider='stockfish19-wasm-lite'}={}){
 if(e?.status!==status||e.provider!==provider||e.perspective!=='white'||e.generation!==frame.generation||e.nodeId!==frame.id||e.fen!==frame.fen||!Number.isInteger(e.depth)||e.depth<1||e.depth>18||!Array.isArray(e.lines))return [];
 if(!Number.isInteger(e.multipv)||e.multipv<1||e.multipv>5||!e.lines.length||e.lines.length>e.multipv)return [];
 const seen=new Set(),list=[];
 for(const [i,l] of e.lines.entries()){
  const move=l?.pv?.[0];
  if(l?.rank!==i+1||l.depth!==e.depth||typeof move!=='string'||!uci.test(move)||seen.has(move))return [];
  const from=move.slice(0,2),to=move.slice(2,4);
  if(from===to)return [];
  seen.add(move);list.push({rank:l.rank,move,from,to,score:l.score,depth:e.depth,pv:l.pv});
 }
 return list;
}
export function xy(square,flipped){
 if(!sq.test(square))throw Error('invalid_square');
 let a=files.indexOf(square[0]),b=8-Number(square[1]);if(flipped){a=7-a;b=7-b;}
 return [48+a*56,48+b*56];
}
function el(name,attrs){const n=document.createElementNS(ns,name);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));return n;}
export function drawArrows(svg,list,{flipped=false,hidden=new Set()}={}){
 const out=[];
 const active=list.filter(x=>!hidden.has(x.rank));
 const groups=new Map();
 for(const l of active){const k=l.from+l.to;if(!groups.has(k))groups.set(k,[]);groups.get(k).push(l);}
 for(const l of [...active].reverse()){
  const [x,y]=xy(l.from,flipped),[u,v]=xy(l.to,flipped);
  const len=Math.hypot(u-x,v-y),cx=(u-x)/len,cy=(v-y)/len;
  const parallels=groups.get(l.from+l.to),shift=(parallels.indexOf(l)-(parallels.length-1)/2)*9;
  const dx=-cy*shift,dy=cx*shift;
  const sx=x+cx*10+dx,sy=y+cy*10+dy,tx=u-cx*11+dx,ty=v-cy*11+dy;
  const w=l.rank===1?6:4.5,paint=colors[l.rank-1];
  const bx=tx-cx*15,by=ty-cy*15;
  const arrow=el('g',{'data-rank':l.rank,'data-move':l.move,'data-depth':l.depth});
  arrow.append(el('line',{x1:sx,y1:sy,x2:bx,y2:by,stroke:paint,'stroke-width':w,'stroke-linecap':'round',...(l.rank>1?{'stroke-dasharray':l.rank===2?'9 4':'5 4'}:{})}));
  arrow.append(el('polygon',{points:[tx+','+ty,(bx-cy*6)+','+(by+cx*6),(bx+cy*6)+','+(by-cx*6)].join(' '),fill:paint}));
  const ax=sx+cx*11-cy*9,ay=sy+cy*11+cx*9;
  arrow.append(el('circle',{cx:ax,cy:ay,r:8,fill:paint}));
  const label=el('text',{x:ax,y:ay,'text-anchor':'middle','dominant-baseline':'central',fill:'#fff','font-size':11,'font-weight':700});
  label.textContent=l.rank;arrow.append(label);out.push(arrow);
 }
 svg.replaceChildren(...out);
}

