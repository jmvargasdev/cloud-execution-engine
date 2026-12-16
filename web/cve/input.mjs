import {Chess} from 'chess.js';
const files='abcdefgh';
const roles={p:'peón',n:'caballo',b:'alfil',r:'torre',q:'dama',k:'rey'};
export function mountInput({target,game,onChange,notice,promotion,flip=false}){
 let selected=null, press=null, choices=null, flipped=flip, active=0, ghost=null;
 const cells=[];
 function squares(){
  return [...Array(64)].map((_,i)=>flipped?files[7-i%8]+(1+(i>>3)):files[i%8]+(8-(i>>3)));
 }
 function pickAt(x,y){
  const {left,top,width,height}=target.getBoundingClientRect();
  if(x<left||y<top||x>=left+width||y>=top+height)return null;
  return squares()[Math.floor((y-top)/height*8)*8+Math.floor((x-left)/width*8)];
 }
 function paint(){
  const board=new Chess(game.current().fen);
  const list=squares();
  for(const [i,b] of cells.entries()){
   const square=list[i],p=board.get(square);
   b.dataset.square=square;b.tabIndex=i===active?0:-1;
   b.setAttribute('aria-label',square+(p?' '+roles[p.type]+(p.color==='w'?' blanco':' negro'):''));
   b.setAttribute('aria-pressed',String(selected===square));
  }
 }
 function select(square){selected=square;paint();}
 function clearPromotion(){
  choices=null;
  promotion.hidden=true;
  promotion.replaceChildren();
 }
 function commit(uci){
  const restoreFocus=promotion.contains(document.activeElement);
  const node=game.play(uci);
  clearPromotion();select(null);
  if(restoreFocus)cells[active].focus();
  onChange(node);notice.textContent='Jugado '+uci.slice(0,2)+' a '+uci.slice(2,4);
 }
 function own(square) {
  const board=new Chess(game.current().fen);
  return board.get(square)?.color===board.turn();
 }
 function reselect(square){if(own(square)) select(square); else notice.textContent='Selecciona una pieza del bando al turno.';}
 function move(from,to){
  const before=game.current();
  const board=new Chess(before.fen);
  const legal=board.moves({square:from,verbose:true}).filter(m=>m.to===to);
  if(!legal.length){notice.textContent='Jugada no permitida: '+from+' a '+to;select(null);return;}
  if(legal.length>1){
   choices={node:before.id,from};
   promotion.hidden=false;
   for(const m of legal){
    const b=document.createElement('button');b.type='button';b.dataset.promote=m.promotion;b.textContent=roles[m.promotion];
    b.onclick=()=>{if(choices?.node===game.current().id)commit(m.lan);else clearPromotion();};
    promotion.append(b);
   }
   const close=document.createElement('button');close.type='button';close.textContent='Cancelar';
   close.onclick=()=>{clearPromotion();cells[active].focus();};promotion.append(close);
   promotion.querySelector('button').focus();return;
  }
  commit(legal[0].lan);
 }
 function activate(square){
  if(choices)return;
  if(selected===square){select(null);return;}
  if(selected && !own(square)){move(selected,square);return;}
  reselect(square);
 }
 for(let i=0;i<64;i++){
  const b=document.createElement('button');b.type='button';b.className='board-hit';
  b.onclick=e=>{if(e.detail===0&&!e.pointerType)activate(b.dataset.square);};
  b.onfocus=()=>{active=i;paint();};
  b.onkeydown=e=>{
   if(e.key==='Escape'){e.preventDefault();select(null);return;}
   const offset={ArrowLeft:i%8>0?-1:0,ArrowRight:i%8<7?1:0,ArrowUp:i>=8?-8:0,ArrowDown:i<56?8:0}[e.key];
   if(offset!==undefined){e.preventDefault();cells[i+offset].focus();}
  };
  cells.push(b);target.append(b);
 }
 target.addEventListener('pointerdown',e=>{
  if(choices||press||!e.isPrimary||e.button!==0)return;
  const from=pickAt(e.clientX,e.clientY);if(!from)return;
  e.preventDefault();target.setPointerCapture(e.pointerId);
  press={id:e.pointerId,from,x:e.clientX,y:e.clientY,drag:own(from)};
 });
 function clearGhost(){ghost?.remove();ghost=null;}
 target.addEventListener('pointermove',e=>{
  if(press?.id!==e.pointerId||!press.drag||Math.hypot(e.clientX-press.x,e.clientY-press.y)<5)return;
  if(!ghost){
   const p=new Chess(game.current().fen).get(press.from);if(!p)return;
   const ns='http://www.w3.org/2000/svg';
   ghost=document.createElementNS(ns,'svg');ghost.setAttribute('aria-hidden','true');
   ghost.setAttribute('viewBox','0 0 45 45');ghost.classList.add('drag-piece');
   ghost.style.width=(target.clientWidth/8*.95)+'px';
   const u=document.createElementNS(ns,'use');u.setAttribute('href','#'+p.color+p.type.toUpperCase());ghost.append(u);document.body.append(ghost);
  }
  ghost.style.left=e.clientX+'px';ghost.style.top=e.clientY+'px';
 });
 target.addEventListener('pointerup',e=>{
  if(press?.id!==e.pointerId)return;
  const current=press;press=null;clearGhost();
  const to=pickAt(e.clientX,e.clientY);
  if(!to){select(null);return;}
  if(current.from!==to && current.drag && Math.hypot(e.clientX-current.x,e.clientY-current.y)>5)move(current.from,to);
  else if(current.from===to)activate(to);
 });
 const cancel=e=>{if(press?.id===e.pointerId){press=null;clearGhost();select(null);}};
 target.addEventListener('pointercancel',cancel);
 target.addEventListener('lostpointercapture',cancel);
 promotion.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();clearPromotion();cells[active].focus();}});
 paint();
 return{reset(){press=null;clearGhost();clearPromotion();select(null);},orientation(value){flipped=Boolean(value);this.reset();}};
}

