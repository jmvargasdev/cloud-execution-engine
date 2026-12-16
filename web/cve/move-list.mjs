// SPDX-License-Identifier: GPL-3.0-or-later
// The parsed PGN stores canonical SAN separately from StudyTree's UCI path.
function coordinates(entry){
 const [,side,,,,number]=entry.before.split(' ');
 return {number,side};
}
export function moveLines(doc){
 const lines=[];
 function walk(branch,prefix){
  const line={entries:prefix.concat(branch.nodes),offset:prefix.length};
  const index=lines.push(line)-1;
  for(const [i,entry] of branch.nodes.entries()){
   for(const a of entry.ann)if(a.type==='variation')walk(a.line,line.entries.slice(0,prefix.length+i));
  }
 }
 walk(doc.root,[]);
 return lines;
}
export function mountMoveList({body,scroller,chooser,initial,onSelect}){
 let oldDoc,size=-1,lines=[],lineIndex=0,previous=-1,painted=-1,buttons=new Map();
 chooser.onchange=()=>{
  const next=Number(chooser.value);
  const line=lines[next];
  if(!line)return;
  lineIndex=next;
  onSelect(line.entries[line.offset]?.id??0);
 };
 function render(doc,id){
  const fresh=doc!==oldDoc,changed=fresh||size!==doc.study.nodes.size;
  if(changed){
   if(fresh){lineIndex=0;previous=-1;}
   oldDoc=doc;size=doc.study.nodes.size;
   lines=moveLines(doc);
   chooser.replaceChildren(...lines.map(({entries,offset},i)=>{
    const o=document.createElement('option');o.value=i;
    if(i===0)o.textContent='Línea principal';
    else{const e=entries[offset],{number,side}=coordinates(e);o.textContent='Variante '+i+' · '+number+(side==='w'?'. ':'… ')+e.san;}
    return o;
   }));
   chooser.disabled=lines.length<2;
  }
  if(id!==0&&!lines[lineIndex].entries.some(e=>e.id===id)){
   lineIndex=Math.max(0,lines.findIndex(l=>l.entries.some(e=>e.id===id)));
  }
  chooser.value=String(lineIndex);
  if(changed||painted!==lineIndex){
   const fragment=document.createDocumentFragment();
   let number,white,black;
   buttons=new Map();painted=lineIndex;
   for(const e of lines[lineIndex].entries){
    const c=coordinates(e);
    if(c.number!==number){
     number=c.number;
     const row=document.createElement('tr'),head=document.createElement('th');
     head.scope='row';head.textContent=number;
     white=document.createElement('td');black=document.createElement('td');
     row.append(head,white,black);fragment.append(row);
    }
    const b=document.createElement('button');b.type='button';b.textContent=e.san;
    b.dataset.node=String(e.id);
    b.setAttribute('aria-label',number+(c.side==='w'?' blancas: ':' negras: ')+e.san);
    b.onclick=()=>onSelect(e.id);
    (c.side==='w'?white:black).append(b);buttons.set(e.id,b);
   }
   body.replaceChildren(fragment);
  }
  const current=buttons.get(id), old=buttons.get(previous);
  old?.removeAttribute('aria-current');
  initial.toggleAttribute('aria-current',id===0);
  if(id===0)initial.setAttribute('aria-current','step');
  current?.setAttribute('aria-current','step');
  if(current&&(previous!==id||changed)){
   const row=current.closest('tr').getBoundingClientRect(),area=scroller.getBoundingClientRect();
   const header=scroller.querySelector('thead').getBoundingClientRect().height;
   if(row.top<area.top+header)scroller.scrollTop+=row.top-area.top-header;
   else if(row.bottom>area.bottom)scroller.scrollTop+=row.bottom-area.bottom;
  }
  previous=id;
 }
 // Navigation is over the selected visible line (which includes its mainline prefix),
 // not StudyTree.redos, which is intentionally cleared by direct node selection.
 render.navigation=id=>{
  const ids=[0,...(lines[lineIndex]?.entries??[]).map(e=>e.id)];
  const i=ids.indexOf(id);
  if(i<0)return {start:id,previous:id,next:id,end:id,index:0,total:0};
  return {start:ids[0],previous:ids[Math.max(0,i-1)],next:ids[Math.min(ids.length-1,i+1)],
   end:ids[ids.length-1],index:i,total:ids.length-1};
 };
 return render;
}
