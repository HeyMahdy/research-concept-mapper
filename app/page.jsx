"use client";
import {useEffect,useLayoutEffect,useMemo,useRef,useState} from "react";

const kinds=["concept","question","example","evidence","person","source"];
const api=async(path,options={})=>{const r=await fetch(path,{headers:{"Content-Type":"application/json"},...options}),j=await r.json();if(!r.ok)throw Error(j.error);return j};
const dims=n=>({w:n.width||340,h:n.height||160});
const download=(name,text,type)=>{const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([text],{type}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),500)};

// Build safe HTML from plain text + highlight ranges for a given field.
// Never injects user HTML — only wraps plain-text substrings in <mark>.
function applyHighlights(text,field,highlights){
  if(!text)return"";
  const hl=(highlights||[]).filter(h=>h.field===field).sort((a,b)=>a.start-b.start);
  if(!hl.length)return escHtml(text);
  let out="",pos=0;
  for(const h of hl){
    const s=Math.max(0,h.start),e=Math.min(text.length,h.end);
    if(s>=e)continue;
    if(pos<s)out+=escHtml(text.slice(pos,s));
    out+=`<mark class="hl">${escHtml(text.slice(s,e))}</mark>`;
    pos=e;
  }
  if(pos<text.length)out+=escHtml(text.slice(pos));
  return out;
}
function escHtml(s){return s.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;")}

export default function Home(){
 const[graph,setGraph]=useState({nodes:[],links:[]}),[selected,setSelected]=useState(null),[view,setView]=useState({x:0,y:0,k:1}),[focus,setFocus]=useState(true),[query,setQuery]=useState(""),[menu,setMenu]=useState(false),[showDetails,setShowDetails]=useState(true);
 const[pages,setPages]=useState([]),[pageId,setPageId]=useState(null);
 const stage=useRef(null),gesture=useRef(null),timer=useRef(null),file=useRef(null),fileMode=useRef("replace"),loaded=useRef(false),loadRequest=useRef(0);
 const currentPage=pages.find(p=>p.id===pageId);
 const pagePath=path=>`${path}?pageId=${pageId}`;
 const load=async(id=pageId)=>{if(!id)return;const request=++loadRequest.current,g=await api(`/api/graph?pageId=${id}`);if(request!==loadRequest.current)return;setGraph(g);if(!loaded.current&&g.nodes.length){loaded.current=true;requestAnimationFrame(()=>{const r=stage.current.getBoundingClientRect(),cx=g.nodes.reduce((s,n)=>s+(n.x||0),0)/g.nodes.length,cy=g.nodes.reduce((s,n)=>s+(n.y||0),0)/g.nodes.length;setView(v=>({...v,x:r.width/2-cx*v.k,y:r.height/2-cy*v.k}))})}};
 useEffect(()=>{api("/api/pages").then(p=>{setPages(p);setPageId(p[0]?.id??null)}).catch(e=>alert(e.message))},[]);
 useEffect(()=>{if(!pageId)return;loaded.current=false;setGraph({nodes:[],links:[]});setSelected(null);setView({x:0,y:0,k:1});load(pageId).catch(e=>alert(e.message))},[pageId]);
 const node=id=>graph.nodes.find(n=>n.id===+id),link=id=>graph.links.find(l=>l.id===+id);
 const worldPoint=e=>{const r=stage.current.getBoundingClientRect();return{x:(e.clientX-r.left-view.x)/view.k,y:(e.clientY-r.top-view.y)/view.k}};
 const pendingSave=useRef(null);
 const flushSave=()=>{if(pendingSave.current){clearTimeout(timer.current);const{id,change}=pendingSave.current;pendingSave.current=null;api(pagePath(`/api/nodes/${id}`),{method:"PATCH",body:JSON.stringify(change)}).catch(e=>alert(e.message))}};
 const patchNode=(id,change)=>{setGraph(g=>({...g,nodes:g.nodes.map(n=>n.id===id?{...n,...change}:n)}));pendingSave.current={id,change};clearTimeout(timer.current);timer.current=setTimeout(()=>{pendingSave.current=null;api(pagePath(`/api/nodes/${id}`),{method:"PATCH",body:JSON.stringify(change)}).catch(e=>alert(e.message))},400)};
 const switchPage=id=>{if(id===pageId)return;flushSave();setQuery("");setPageId(id);setMenu(false)};
 const connected=useMemo(()=>{if(selected?.type!=="node")return{nodes:new Set,links:new Set};const ns=new Set([selected.id]),ls=new Set;graph.links.forEach(l=>{if(l.source===selected.id||l.target===selected.id){ns.add(l.source);ns.add(l.target);ls.add(l.id)}});return{nodes:ns,links:ls}},[selected,graph.links]);
 const createPage=async()=>{const name=prompt("Name the new page","New page");if(name===null)return;flushSave();try{const page=await api("/api/pages",{method:"POST",body:JSON.stringify({name})});setPages(p=>[...p,page]);setQuery("");setPageId(page.id);setMenu(false)}catch(e){alert(e.message)}};
 const renamePage=async()=>{if(!currentPage)return;const name=prompt("Rename page",currentPage.name);if(name===null)return;try{const page=await api(`/api/pages/${pageId}`,{method:"PATCH",body:JSON.stringify({name})});setPages(p=>p.map(x=>x.id===page.id?page:x));setMenu(false)}catch(e){alert(e.message)}};
 const deletePage=async()=>{if(!currentPage||!confirm(`Delete “${currentPage.name}” and everything on it?`))return;clearTimeout(timer.current);pendingSave.current=null;try{await api(`/api/pages/${pageId}`,{method:"DELETE"});const next=pages.filter(p=>p.id!==pageId);setPages(next);setGraph({nodes:[],links:[]});setSelected(null);setQuery("");setPageId(next[0].id);setMenu(false)}catch(e){alert(e.message)}};
 const createNode=async p=>{if(!pageId)return;const n=await api(pagePath("/api/nodes"),{method:"POST",body:JSON.stringify({label:"Untitled concept",x:p.x,y:p.y})});setGraph(g=>({...g,nodes:[...g.nodes,n]}));setSelected({type:"node",id:n.id})};
 const remove=async()=>{if(!selected)return;const item=selected.type==="node"?node(selected.id):link(selected.id);if(selected.type==="node"&&graph.links.some(l=>l.source===item.id||l.target===item.id)&&!confirm(`Delete “${item.label}” and its relationships?`))return;await api(pagePath(`/api/${selected.type==="node"?"nodes":"links"}/${selected.id}`),{method:"DELETE"});setSelected(null);load()};
 const downBackground=e=>{if(e.target!==e.currentTarget)return;flushSave();setSelected(null);gesture.current={type:"pan",sx:e.clientX,sy:e.clientY,x:view.x,y:view.y};e.currentTarget.setPointerCapture(e.pointerId)};
 const downNode=(e,n,type="move")=>{e.stopPropagation();flushSave();setSelected({type:"node",id:n.id});const p=worldPoint(e),d=dims(n);gesture.current=e.shiftKey?{type:"link",source:n.id,x:p.x,y:p.y}:{type,startX:p.x,startY:p.y,node:n,startW:d.w,startH:d.h,startNX:n.x||0,startNY:n.y||0};stage.current.setPointerCapture(e.pointerId)};
 const move=e=>{const g=gesture.current;if(!g)return;if(g.type==="pan")setView(v=>({...v,x:g.x+e.clientX-g.sx,y:g.y+e.clientY-g.sy}));else{const p=worldPoint(e);if(g.type==="move")setGraph(s=>({...s,nodes:s.nodes.map(n=>n.id===g.node.id?{...n,x:g.startNX+p.x-g.startX,y:g.startNY+p.y-g.startY}:n)}));if(g.type==="resize")setGraph(s=>({...s,nodes:s.nodes.map(n=>n.id===g.node.id?{...n,width:Math.max(180,Math.min(900,g.startW+p.x-g.startX)),height:Math.max(100,Math.min(700,g.startH+p.y-g.startY))}:n)}));if(g.type==="link"){g.x=p.x;g.y=p.y;setGraph(s=>({...s}))}}};
 const up=async e=>{const g=gesture.current;gesture.current=null;if(!g)return;if(g.type==="move"){const n=node(g.node.id);await api(pagePath(`/api/nodes/${n.id}`),{method:"PATCH",body:JSON.stringify({x:n.x,y:n.y})})}if(g.type==="resize"){const n=node(g.node.id);await api(pagePath(`/api/nodes/${n.id}`),{method:"PATCH",body:JSON.stringify({width:n.width,height:n.height})})}if(g.type==="link"){const el=document.elementFromPoint(e.clientX,e.clientY)?.closest?.("[data-node]");if(el&&+el.dataset.node!==g.source){const l=await api(pagePath("/api/links"),{method:"POST",body:JSON.stringify({source:g.source,target:+el.dataset.node})});await load();setSelected({type:"link",id:l.id})}}};
 const wheel=e=>{e.preventDefault();const r=stage.current.getBoundingClientRect(),wx=(e.clientX-r.left-view.x)/view.k,wy=(e.clientY-r.top-view.y)/view.k,k=Math.max(.25,Math.min(3,view.k*Math.exp(-e.deltaY*.001)));setView({k,x:e.clientX-r.left-wx*k,y:e.clientY-r.top-wy*k})};
 const jump=n=>{const r=stage.current.getBoundingClientRect();setSelected({type:"node",id:n.id});setView(v=>({...v,x:r.width/2-(n.x||0)*v.k,y:r.height/2-(n.y||0)*v.k}))};
 const openFile=mode=>{fileMode.current=mode;file.current.click()};
 const importFile=async e=>{const f=e.target.files[0];e.target.value="";if(!f)return;if(fileMode.current==="replace"&&graph.nodes.length&&!confirm("Replace the current page?"))return;const body=JSON.parse(await f.text());body.mode=fileMode.current;await api(pagePath("/api/graph/import"),{method:"POST",body:JSON.stringify(body)});setSelected(null);load()};
 const isolated=graph.nodes.length-new Set(graph.links.flatMap(l=>[l.source,l.target])).size;
 const selectedNode=selected?.type==="node"?node(selected.id):null,selectedLink=selected?.type==="link"?link(selected.id):null;
 return <main className={`app${showDetails?"":" sidebar-hidden"}`}>
  <header><button disabled={!pageId} onClick={()=>{const r=stage.current.getBoundingClientRect();createNode({x:(r.width/2-view.x)/view.k,y:(r.height/2-view.y)/view.k})}}>New concept</button><select className="page-select" aria-label="Current page" value={pageId??""} onChange={e=>switchPage(Number(e.target.value))} disabled={!pages.length}>{pages.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select><button onClick={createPage}>New page</button><button disabled={!pageId} onClick={renamePage}>Rename page</button><div className="workspace"><button onClick={()=>setMenu(!menu)}>Workspace</button>{menu&&<div className="menu"><button disabled={!pageId} onClick={deletePage}>Delete page</button><button disabled={!pageId} onClick={()=>download(`concepts-${Date.now()}.json`,JSON.stringify(graph,null,2),"application/json")}>Save JSON</button><button disabled={!pageId} onClick={()=>openFile("replace")}>Open JSON (Replace)</button><button disabled={!pageId} onClick={()=>openFile("merge")}>Add JSON (Merge)</button><button disabled={!pageId} onClick={async()=>{if(graph.nodes.length&&!confirm("Clear this page?"))return;await api(pagePath("/api/graph/import"),{method:"POST",body:JSON.stringify({mode:"replace",nodes:[],links:[]})});load()}}>Clear this page</button></div>}</div><button disabled={!pageId} onClick={()=>setFocus(!focus)}>Focus neighbours: {focus?"on":"off"}</button><button onClick={()=>setShowDetails(v=>!v)} aria-expanded={showDetails}>{showDetails?"Hide details":"Show details"}</button><input value={query} onChange={e=>setQuery(e.target.value)} onKeyDown={e=>{if(e.key==="Enter"){const q=query.toLowerCase(),n=graph.nodes.find(x=>`${x.label} ${x.summary} ${x.notes}`.toLowerCase().includes(q));if(n)jump(n)}}} placeholder="Search concepts"/><input ref={file} hidden type="file" accept=".json" onChange={importFile}/></header>
  <section ref={stage} className="stage" onPointerDown={downBackground} onPointerMove={move} onPointerUp={up} onDoubleClick={e=>{if(pageId&&e.target===e.currentTarget)createNode(worldPoint(e))}} onWheel={wheel}>
   <svg className="edges"><g transform={`translate(${view.x} ${view.y}) scale(${view.k})`}>{graph.links.map(l=>{const a=node(l.source),b=node(l.target);if(!a||!b)return null;const dim=focus&&selected?.type==="node"&&!connected.links.has(l.id);return <g key={l.id} className={dim?"dim":""} onClick={e=>{e.stopPropagation();setSelected({type:"link",id:l.id})}}><line className={selectedLink?.id===l.id?"edge selected":"edge"} x1={a.x||0} y1={a.y||0} x2={b.x||0} y2={b.y||0}/><line className="edge-hit" x1={a.x||0} y1={a.y||0} x2={b.x||0} y2={b.y||0}/>{l.label&&<text x={((a.x||0)+(b.x||0))/2} y={((a.y||0)+(b.y||0))/2-8}>{l.label}</text>}</g>})}{gesture.current?.type==="link"&&<line className="preview" x1={node(gesture.current.source)?.x||0} y1={node(gesture.current.source)?.y||0} x2={gesture.current.x} y2={gesture.current.y}/>}</g></svg>
   <div className="world" style={{transform:`translate(${view.x}px,${view.y}px) scale(${view.k})`}}>{graph.nodes.map(n=>{const d=dims(n),match=!query||`${n.label} ${n.summary} ${n.notes}`.toLowerCase().includes(query.toLowerCase()),dim=(focus&&selected?.type==="node"&&!connected.nodes.has(n.id))||!match;return <article key={n.id} data-node={n.id} className={`concept ${n.kind} ${selectedNode?.id===n.id?"active":""} ${dim?"dim":""}`} style={{left:(n.x||0)-d.w/2,top:(n.y||0)-d.h/2,width:d.w,height:d.h}} onPointerDown={e=>downNode(e,n)}><div className="kind">{n.kind==="question"?"? ":""}{n.kind}</div><h2 dangerouslySetInnerHTML={{__html:applyHighlights(n.label,"label",n.highlights)}}/>{n.summary?<p dangerouslySetInnerHTML={{__html:applyHighlights(n.summary,"summary",n.highlights)}}/>:<p className="empty-summary">Add a summary in your own words</p>}{selectedNode?.id===n.id&&<button className="resize" aria-label="Resize" onPointerDown={e=>downNode(e,n,"resize")}/>}</article>})}</div>
   {!graph.nodes.length&&<div className="empty-state">Double-click anywhere to add your first concept</div>}
  </section>
  {showDetails&&<aside><h1>{currentPage?.name||"Concepts"}</h1>{selectedNode?<NodeEditor n={selectedNode} graph={graph} patch={patchNode} flush={flushSave} jump={jump} remove={remove}/>:selectedLink?<LinkEditor l={selectedLink} graph={graph} load={load} setSelected={setSelected} remove={remove} pagePath={pagePath}/>:<p className="hint">Select a concept or relationship to inspect it.</p>}<footer>{graph.nodes.length} concepts, {graph.links.length} links · {isolated} isolated</footer></aside>}
 </main>
}

function NodeEditor({n,graph,patch,flush,jump,remove}){
 const[hlBar,setHlBar]=useState(null); // {field, top, left}
 const selRef=useRef(null);

 // Get char offset of a selection within a contenteditable element
 function getSelectionRange(el){
  const sel=window.getSelection();
  if(!sel||sel.rangeCount===0||sel.isCollapsed)return null;
  const range=sel.getRangeAt(0);
  if(!el.contains(range.commonAncestorContainer))return null;
  const pre=range.cloneRange();pre.selectNodeContents(el);pre.setEnd(range.startContainer,range.startOffset);
  const start=pre.toString().length,end=start+range.toString().length;
  if(start===end)return null;
  return{start,end};
 }

 function handleSelect(field,el){
  const r=getSelectionRange(el);
  if(!r){setHlBar(null);return}
  selRef.current={field,...r};
  const rect=window.getSelection().getRangeAt(0).getBoundingClientRect();
  const pRect=el.closest(".editor").getBoundingClientRect();
  setHlBar({top:rect.top-pRect.top-36,left:rect.left-pRect.left});
 }

 function applyHL(){
  if(!selRef.current)return;
  const{field,start,end}=selRef.current;
  // Merge overlapping highlights, add new one, sort
  const existing=(n.highlights||[]).filter(h=>h.field!==field||h.end<=start||h.start>=end);
  const next=[...existing,{field,start,end}].sort((a,b)=>a.field.localeCompare(b.field)||a.start-b.start);
  patch(n.id,{highlights:next});
  setHlBar(null);
  window.getSelection()?.removeAllRanges();
 }

 function removeHL(field){
  patch(n.id,{highlights:(n.highlights||[]).filter(h=>h.field!==field)});
 }

 const hasHL=(n.highlights||[]).length>0;
 const fieldProps={n,patch,flush,onSelect:handleSelect,onBlur:()=>setHlBar(null)};
 const con=(title,links,get)=><><h3>{title}</h3>{links.length?links.map(l=>{const other=get(l);return <button className="connection" key={l.id} onClick={()=>{flush();jump(other)}}>{l.label&&`${l.label} `}{title==="Outgoing"?"→":"←"} {other.label}</button>}):<span className="hint">None</span>}</>;
 return <div className="editor" style={{position:"relative"}}>
  {hlBar&&<div className="hl-toolbar" style={{top:hlBar.top,left:hlBar.left}}><button className="hl-btn" onMouseDown={e=>{e.preventDefault();applyHL()}}>🖊 Highlight</button></div>}
  <label>Name<HighlightField field="label" value={n.label} placeholder="Concept name" Tag="div" className="hl-name" {...fieldProps}/></label>
  <label>Kind<select value={n.kind} onChange={e=>{patch(n.id,{kind:e.target.value});flush()}}>{kinds.map(k=><option key={k}>{k}</option>)}</select></label>
  <label>In my own words<HighlightField field="summary" value={n.summary} placeholder="Add a summary in your own words" Tag="div" {...fieldProps}/></label>
  <label>Notes, sources, questions<HighlightField field="notes" value={n.notes} placeholder="Add notes, sources, questions..." Tag="div" className="hl-notes" {...fieldProps}/></label>
  {hasHL&&<button className="hl-clear" onClick={()=>patch(n.id,{highlights:[]})}>Clear all highlights</button>}
  {con("Outgoing",graph.links.filter(l=>l.source===n.id),l=>graph.nodes.find(x=>x.id===l.target))}
  {con("Incoming",graph.links.filter(l=>l.target===n.id),l=>graph.nodes.find(x=>x.id===l.source))}
  <button className="danger" onClick={()=>{flush();remove()}}>Delete</button>
 </div>
}

function HighlightField({n,patch,flush,onSelect,onBlur,field,value,placeholder,Tag="div",className=""}){
 const ref=useRef(null);
 const html=applyHighlights(value||"",field,n.highlights);
 const highlightsKey=JSON.stringify(n.highlights||[]);
 const prevHtml=useRef(null);
 const prevHighlights=useRef(highlightsKey);
 useLayoutEffect(()=>{
  const element=ref.current;
  if(element){
   const active=document.activeElement===element;
   const text=element.innerText.replace(/\n+$/,"");
   if(active&&text===value&&prevHighlights.current===highlightsKey){
    prevHtml.current=html;
    return;
   }
   if(html!==prevHtml.current){
   const sel=window.getSelection();
   let offset=0;
   const hadSelection=!!(sel&&sel.rangeCount>0&&element.contains(sel.getRangeAt(0).startContainer));
   if(hadSelection){
    const r=sel.getRangeAt(0).cloneRange();
    r.selectNodeContents(element);
    r.setEnd(sel.getRangeAt(0).startContainer,sel.getRangeAt(0).startOffset);
    offset=r.toString().length;
   }
   element.innerHTML=html||"";
   if(active)element.focus({preventScroll:true});
   if(hadSelection){
    const walker=document.createTreeWalker(element,NodeFilter.SHOW_TEXT);
    let pos=0,node;
    let restored=false;
    while((node=walker.nextNode())){
     if(pos+node.length>=offset){
      const r=document.createRange();
      r.setStart(node,offset-pos);
      r.collapse(true);
      sel.removeAllRanges();
      sel.addRange(r);
      restored=true;
      break;
     }
     pos+=node.length;
    }
    if(!restored){
     const r=document.createRange();
     r.selectNodeContents(element);
     r.collapse(true);
     sel.removeAllRanges();
     sel.addRange(r);
    }
   }
   prevHtml.current=html;
   prevHighlights.current=highlightsKey;
   }
  }
 },[html,value,highlightsKey]);
 return <Tag ref={ref} className={`hl-field${className?" "+className:""}`} contentEditable suppressContentEditableWarning
  data-placeholder={placeholder}
  onInput={e=>{const txt=e.currentTarget.innerText.replace(/\n+$/,"");patch(n.id,{[field]:txt})}}
  onBlur={e=>{const txt=e.currentTarget.innerText.replace(/\n+$/,"");patch(n.id,{[field]:txt});flush();onBlur()}}
  onMouseUp={e=>onSelect(field,e.currentTarget)}
  onKeyUp={e=>onSelect(field,e.currentTarget)}
 />;
}

function LinkEditor({l,graph,load,setSelected,remove,pagePath}){const a=graph.nodes.find(n=>n.id===l.source),b=graph.nodes.find(n=>n.id===l.target);return <div className="editor"><label>Relationship<input defaultValue={l.label} onChange={e=>api(pagePath(`/api/links/${l.id}`),{method:"PATCH",body:JSON.stringify({label:e.target.value})})}/></label><p>{a?.label} → {b?.label}</p><button onClick={async()=>{await api(pagePath(`/api/links/${l.id}`),{method:"DELETE"});const x=await api(pagePath("/api/links"),{method:"POST",body:JSON.stringify({source:l.target,target:l.source})});if(l.label)await api(pagePath(`/api/links/${x.id}`),{method:"PATCH",body:JSON.stringify({label:l.label})});await load();setSelected({type:"link",id:x.id})}}>Reverse direction</button><button className="danger" onClick={remove}>Delete</button></div>}
