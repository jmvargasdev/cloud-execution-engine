// SPDX-License-Identifier: GPL-3.0-or-later
// SCE 1.0 transport: PGN post-move annotations, never inferred engine evidence.
const prefix='SCE v1:';
export function commentaryIndex(doc){
 const index=new Map();
 for(const entry of doc.root.nodes){
  const values=entry.ann.filter(a=>a.type==='comment'&&a.value.trimStart().startsWith(prefix))
   .map(a=>a.value.trimStart().slice(prefix.length).trim());
  if(values.length===1&&values[0]&&values[0].length<=1200)
   index.set(entry.id,Object.freeze({fen:entry.fen,uci:entry.uci,san:entry.san,text:values[0]}));
 }
 return index;
}
export function commentaryAt(index,node){
 const item=index.get(node.id);
 return item&&item.fen===node.fen&&item.uci===node.moves.at(-1)?item:null;
}
export function renderCommentary({title,body,panel},index,node,mode){
 panel.hidden=mode==='pure'||index.size===0;
 const item=commentaryAt(index,node);
 const selected=item?.san??(node.id===0?'Posición inicial':'Variante o jugada sin comentario');
 title.textContent=selected;
 body.textContent=item?.text??'No hay comentario SCE para esta posición.';
}
