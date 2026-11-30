#!/usr/bin/env python3
"""Local-only concept map: a tiny SQLite JSON API and one embedded web page."""
import json
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

KINDS = {"concept", "question", "example", "evidence", "person", "source"}
DB_PATH = os.path.expanduser(os.environ.get("CONCEPTS_DB", "~/.local/share/concepts/concepts.db"))
PORT = int(os.environ.get("CONCEPTS_PORT", "8765"))


def connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def initialize():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    with connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS nodes (
            id INTEGER PRIMARY KEY, label TEXT NOT NULL, summary TEXT DEFAULT '',
            notes TEXT DEFAULT '', kind TEXT DEFAULT 'concept', x REAL, y REAL,
            width REAL, height REAL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS links (
            id INTEGER PRIMARY KEY, source INTEGER NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
            target INTEGER NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
            label TEXT DEFAULT '', UNIQUE(source, target))""")
        # Old databases are upgraded in place. SQLite supplies the defaults to old rows.
        columns = {r[1] for r in db.execute("PRAGMA table_info(nodes)")}
        additions = {"summary": "TEXT DEFAULT ''", "notes": "TEXT DEFAULT ''",
                     "kind": "TEXT DEFAULT 'concept'", "x": "REAL", "y": "REAL",
                     "width": "REAL", "height": "REAL"}
        for name, definition in additions.items():
            if name not in columns:
                db.execute(f"ALTER TABLE nodes ADD COLUMN {name} {definition}")
        link_columns = {r[1] for r in db.execute("PRAGMA table_info(links)")}
        if "label" not in link_columns:
            db.execute("ALTER TABLE links ADD COLUMN label TEXT DEFAULT ''")


PAGE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Concepts</title><style>
:root{color-scheme:light;--paper:#e5e7eb;--ink:#0a0a0a;--muted:#374151;--line:#334155;--accent:#0f4c81;--panel:#fff;--grid:#a8b0bb;--node:#fff;--node-head:#f1f3f5;--focus:#b91c1c}
*{box-sizing:border-box}html,body{margin:0;height:100%;overflow:hidden;background:var(--paper);color:var(--ink);font-family:Palatino,"Palatino Linotype",Georgia,serif}
button,input,textarea,select{font:inherit;color:inherit;background:var(--node);border:1px solid var(--line);border-radius:2px}button{padding:6px 10px;cursor:pointer}button:hover{border-color:var(--accent)}:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
#toolbar{position:fixed;z-index:5;top:0;left:0;right:300px;height:48px;padding:7px 10px;display:flex;gap:8px;align-items:center;background:color-mix(in srgb,var(--paper) 93%,transparent);border-bottom:1px solid var(--line)}
#search{width:min(260px,28vw);padding:7px;margin-left:auto}.workspace{position:relative}.menu{display:none;position:absolute;top:38px;left:0;width:190px;padding:6px;background:var(--panel);border:1px solid var(--line)}.menu.open{display:grid;gap:5px}.menu button{text-align:left}
#stage{position:fixed;top:48px;left:0;right:300px;bottom:0}svg{width:100%;height:100%;display:block;touch-action:none}.edge{stroke:var(--line);stroke-width:1.6;fill:none}.edgeHit{stroke:transparent;stroke-width:14;fill:none;cursor:pointer}.edge.selected{stroke:var(--focus);stroke-width:2.5}.preview{stroke:var(--accent);stroke-width:2;stroke-dasharray:6 5}.arrow{fill:var(--line)}
.node{cursor:grab;font-family:system-ui,-apple-system,"Segoe UI",sans-serif}.node:active{cursor:grabbing}.node .card{fill:var(--node);stroke:var(--accent);stroke-width:2}.node .headerBg{fill:var(--node-head);stroke:none}.node .kindBar{fill:var(--accent);stroke:none}.node.selected .card{stroke:var(--focus);stroke-width:3}.node text{fill:var(--ink);pointer-events:none}.node .tag{fill:var(--accent);font-size:10px;font-weight:700;letter-spacing:1.2px}.node .label{font-size:17px;font-weight:700}.node .summary{fill:var(--ink);font-family:Palatino,"Palatino Linotype",Georgia,serif;font-size:15px}.node .summary.summaryEmpty{fill:var(--muted);font-style:italic}.node .notes{fill:var(--muted);font-family:Palatino,"Palatino Linotype",Georgia,serif;font-size:13px}.node .cardSep{stroke:var(--line);stroke-width:1;opacity:.65}.node .resizeHandle{fill:var(--node);stroke:var(--focus);stroke-width:2;cursor:nwse-resize}.node.question .card{stroke-dasharray:7 4}.node.example .card{stroke-dasharray:2 3}.node.evidence .card{stroke-width:4}.node.person .card{stroke-dasharray:10 3 2 3}.node.source .card{stroke-width:3;stroke-dasharray:1 2}.node.question .kindBar{fill:var(--focus)}.dim{opacity:.14}.matchdim{opacity:.12}.linkLabel rect{fill:var(--paper);stroke:var(--line);stroke-width:.6}.linkLabel text{fill:var(--ink);font:11px sans-serif}.empty{fill:var(--muted);font-size:17px;text-anchor:middle;pointer-events:none}
#sidebar{position:fixed;right:0;top:0;bottom:0;width:300px;padding:18px;background:var(--panel);border-left:1px solid var(--line);overflow:auto}h1{font-size:22px;margin:0 0 18px;color:var(--accent)}h2{font-size:15px;margin:20px 0 8px}label{display:block;font-size:12px;color:var(--muted);margin:12px 0 4px}#sidebar input,#sidebar textarea,#sidebar select{width:100%;padding:7px}textarea{min-height:150px;resize:vertical}.danger{margin-top:22px;border-color:#9d5549;color:#9d3f32}.placeholder{color:var(--muted);line-height:1.45}.connection{display:block;width:100%;text-align:left;border:0;border-bottom:1px solid color-mix(in srgb,var(--line) 35%,transparent);background:transparent;padding:7px 2px}.ends{line-height:1.5}.footer{font-size:12px;color:var(--muted);margin-top:25px;border-top:1px solid var(--line);padding-top:10px}
@media(max-width:700px){#sidebar{width:260px}#stage{right:260px}#toolbar{right:260px}.focusButton{display:none}}
</style></head><body>
<div id="toolbar"><button id="new">New concept</button><div class="workspace"><button id="workspace">Workspace</button><div id="menu" class="menu"><button id="save">Save JSON</button><button id="replace">Open JSON (Replace)</button><button id="merge">Add JSON (Merge)</button><button id="markdown">Export to Markdown</button><button id="blank">New blank canvas</button></div></div><button id="focus" class="focusButton">Focus neighbours: on</button><input id="search" type="search" placeholder="Search concepts" aria-label="Search concepts"><input id="file" type="file" accept="application/json,.json" hidden></div>
<main id="stage"><svg id="svg" aria-label="Concept map"><defs><pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="1" fill="var(--grid)"/></pattern><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" class="arrow"/></marker></defs><rect id="background" width="100%" height="100%" fill="url(#dots)"/><g id="world"><g id="links"></g><g id="nodes"></g></g><text id="empty" class="empty">Double-click anywhere to add your first concept</text></svg></main>
<aside id="sidebar"><h1>Concepts</h1><div id="editor" class="placeholder">Select a concept or relationship to inspect it. Double-click the canvas to begin.</div><div id="counts" class="footer"></div></aside>
<script>
'use strict';
const NS='http://www.w3.org/2000/svg', svg=document.querySelector('#svg'), world=document.querySelector('#world'), nodeLayer=document.querySelector('#nodes'), linkLayer=document.querySelector('#links'), editor=document.querySelector('#editor');
let graph={nodes:[],links:[]}, selected=null, transform={x:0,y:0,k:1}, drag=null, resizeDrag=null, linkDrag=null, pan=null, focusOn=true, saveTimer, fileMode='replace';
const $=s=>document.querySelector(s), E=(tag,attrs={},text)=>{let e=document.createElementNS(NS,tag);Object.entries(attrs).forEach(([k,v])=>e.setAttribute(k,v));if(text!=null)e.textContent=text;return e};
const measureContext=document.createElement('canvas').getContext('2d'), labelFont='700 17px system-ui, sans-serif', summaryFont='15px Georgia, serif', notesFont='13px Georgia, serif';
async function api(path,options={}){let r=await fetch(path,{headers:{'Content-Type':'application/json'},...options});let data=await r.json().catch(()=>({error:'Invalid server response'}));if(!r.ok)throw new Error(data.error||r.statusText);return data}
function node(id){return graph.nodes.find(n=>n.id===+id)} function link(id){return graph.links.find(l=>l.id===+id)}
function screenToWorld(x,y){let r=svg.getBoundingClientRect();return{x:(x-r.left-transform.x)/transform.k,y:(y-r.top-transform.y)/transform.k}}
function detail(){return transform.k<.6?0:transform.k>1.4?2:1}
function clippedLine(a,b){let dx=b.x-a.x,dy=b.y-a.y,L=Math.hypot(dx,dy)||1,ux=dx/L,uy=dy/L;function edge(n,xsign){let hw=n._w/2,hh=n._h/2,t=Math.min(hw/(Math.abs(ux)||1e-6),hh/(Math.abs(uy)||1e-6));return{x:n.x+ux*t*xsign,y:n.y+uy*t*xsign}}return[edge(a,1),edge(b,-1)]}
function textWidth(text,font){measureContext.font=font;return measureContext.measureText(text).width}
function lines(text,maxWidth,limit,font){
 text=(text||'').trim();if(!text)return[];
 // Measure actual glyph widths: repeated wide letters and URLs cannot escape the card.
 let words=[];for(let word of text.split(/\s+/)){while(textWidth(word,font)>maxWidth){let low=1,high=word.length;while(low<high){let mid=Math.ceil((low+high)/2);if(textWidth(word.slice(0,mid),font)<=maxWidth)low=mid;else high=mid-1}words.push(word.slice(0,low));word=word.slice(low)}if(word)words.push(word)}
 let out=[],line='',index=0;for(;index<words.length;index++){let next=line?line+' '+words[index]:words[index];if(textWidth(next,font)>maxWidth){if(line){out.push(line);if(out.length===limit)break}line=words[index]}else line=next}
 if(out.length<limit&&line)out.push(line);
 if(index<words.length&&out.length){let last=out.length-1,s=out[last];while(s&&textWidth(s+'…',font)>maxWidth)s=s.slice(0,-1);out[last]=s+'…'}
 return out
}
function metrics(n){let d=detail(),natural=Math.max(textWidth(n.label||'',labelFont),d?Math.min(textWidth(n.summary||'',summaryFont),390):0)+40,autoW=d===0?Math.max(170,Math.min(280,natural)):Math.max(250,Math.min(430,natural)),w=Number.isFinite(+n.width)&&n.width!==null?Math.max(180,Math.min(700,+n.width)):autoW,label=lines(n.label,w-40,d?2:1,labelFont),summary=d?lines(n.summary,w-40,d===2?4:3,summaryFont):[],notes=d===2?lines((n.notes||'').slice(0,120),w-40,3,notesFont):[],labelY=d?45:39,summaryY=labelY+label.length*22+22,notesY=summaryY+Math.max(summary.length,1)*19+21,contentH=d===0?66:(notes.length?notesY+notes.length*17+19:summaryY+Math.max(summary.length,1)*19+21),h=Number.isFinite(+n.height)&&n.height!==null?Math.max(contentH,Math.min(600,+n.height)):contentH;return{w,h,label,summary,notes,labelY,summaryY,notesY}}
function updateTransform(){world.setAttribute('transform',`translate(${transform.x} ${transform.y}) scale(${transform.k})`);let p=$('#dots');p.setAttribute('width',24*transform.k);p.setAttribute('height',24*transform.k);p.setAttribute('patternTransform',`translate(${transform.x} ${transform.y})`)}
function addText(g,cls,x,y,content){let t=E('text',{class:cls,x,y});content.forEach((s,i)=>t.append(E('tspan',{x,dy:i?'1.2em':0},s)));g.append(t)}
function render(){nodeLayer.textContent='';linkLayer.textContent='';let d=detail();graph.nodes.forEach(n=>{let m=metrics(n);n._w=m.w;n._h=m.h;n.x=Number.isFinite(+n.x)?+n.x:0;n.y=Number.isFinite(+n.y)?+n.y:0});
 graph.links.forEach(l=>{let a=node(l.source),b=node(l.target);if(!a||!b)return;let [s,t]=clippedLine(a,b),path=`M${s.x},${s.y} L${t.x},${t.y}`,g=E('g',{'data-link':l.id});let visible=E('path',{d:path,class:'edge'+(selected?.type==='link'&&selected.id===l.id?' selected':''),'marker-end':'url(#arrow)'}),hit=E('path',{d:path,class:'edgeHit'});g.append(visible,hit);if(l.label){let x=(s.x+t.x)/2,y=(s.y+t.y)/2,w=Math.min(180,12+l.label.length*6.2),pill=E('g',{class:'linkLabel',transform:`translate(${x} ${y})`});pill.append(E('rect',{x:-w/2,y:-10,width:w,height:20,rx:3}),E('text',{x:0,y:4,'text-anchor':'middle'},l.label.slice(0,28)));g.append(pill)}linkLayer.append(g)});
 graph.nodes.forEach(n=>{let isSelected=selected?.type==='node'&&selected.id===n.id,m=metrics(n),g=E('g',{class:`node ${n.kind}${isSelected?' selected':''}`,transform:`translate(${n.x-n._w/2} ${n.y-n._h/2})`,tabindex:0,'data-node':n.id,role:'button','aria-label':n.label}),headerBottom=d?m.summaryY-13:n._h-2;g.append(E('rect',{class:'card',width:n._w,height:n._h,rx:4}),E('rect',{class:'headerBg',x:2,y:2,width:n._w-4,height:headerBottom-2,rx:2}),E('rect',{class:'kindBar',x:2,y:2,width:5,height:n._h-4}));let tag=(n.kind==='question'?'? ':'')+n.kind.toUpperCase();g.append(E('text',{class:'tag',x:18,y:20},tag));addText(g,'label',18,m.labelY,m.label);if(d){g.append(E('line',{class:'cardSep',x1:18,x2:n._w-18,y1:m.summaryY-13,y2:m.summaryY-13}));addText(g,m.summary.length?'summary':'summary summaryEmpty',18,m.summaryY,m.summary.length?m.summary:['Add a summary in your own words']);if(m.notes.length)addText(g,'notes',18,m.notesY,m.notes)}if(isSelected)g.append(E('rect',{class:'resizeHandle',x:n._w-9,y:n._h-9,width:14,height:14,rx:2,'aria-label':'Resize concept'}));nodeLayer.append(g)});
 $('#empty').style.display=graph.nodes.length?'none':'block';let box=svg.getBoundingClientRect();$('#empty').setAttribute('x',box.width/2);$('#empty').setAttribute('y',box.height/2);applyDimming();counts();updateTransform()}
function applyDimming(){document.querySelectorAll('.dim,.matchdim').forEach(e=>e.classList.remove('dim','matchdim'));if(focusOn&&selected?.type==='node'){let ids=new Set([selected.id]),ls=new Set;graph.links.forEach(l=>{if(l.source===selected.id||l.target===selected.id){ids.add(l.source);ids.add(l.target);ls.add(l.id)}});document.querySelectorAll('[data-node]').forEach(e=>{if(!ids.has(+e.dataset.node))e.classList.add('dim')});document.querySelectorAll('[data-link]').forEach(e=>{if(!ls.has(+e.dataset.link))e.classList.add('dim')})}let q=$('#search').value.trim().toLowerCase();if(q)document.querySelectorAll('[data-node]').forEach(e=>{let n=node(e.dataset.node);if(!`${n.label} ${n.summary} ${n.notes}`.toLowerCase().includes(q))e.classList.add('matchdim')})}
function counts(){let connected=new Set;graph.links.forEach(l=>{connected.add(l.source);connected.add(l.target)});$('#counts').textContent=`${graph.nodes.length} concepts, ${graph.links.length} links · ${graph.nodes.length-connected.size} isolated`}
function field(label,type,value,oninput,options){let lab=document.createElement('label');lab.textContent=label;let el=document.createElement(type);if(options)options.forEach(x=>{let o=document.createElement('option');o.value=x;o.textContent=x;o.selected=x===value;el.append(o)});else el.value=value||'';el.addEventListener(type==='select'?'change':'input',()=>oninput(el.value));editor.append(lab,el);return el}
function button(text,fn,cls=''){let b=document.createElement('button');b.textContent=text;b.className=cls;b.addEventListener('click',fn);editor.append(b);return b}
function select(type,id,focus=false){selected={type,id:+id};render();renderEditor();if(focus)setTimeout(()=>editor.querySelector('input,textarea')?.focus(),0)}
function scheduleNode(n,key,value){n[key]=key==='x'||key==='y'?+value:value;render();clearTimeout(saveTimer);saveTimer=setTimeout(()=>api(`/api/nodes/${n.id}`,{method:'PATCH',body:JSON.stringify({[key]:n[key]})}).catch(alert),400)}
function renderEditor(){editor.textContent='';if(!selected){editor.className='placeholder';editor.textContent='Select a concept or relationship to inspect it. Double-click the canvas to begin.';return}editor.className='';if(selected.type==='node'){let n=node(selected.id);if(!n){selected=null;return renderEditor()}field('Name','input',n.label,v=>scheduleNode(n,'label',v));field('Kind','select',n.kind,v=>scheduleNode(n,'kind',v),['concept','question','example','evidence','person','source']);field('In my own words','input',n.summary,v=>scheduleNode(n,'summary',v));field('Notes, sources, questions','textarea',n.notes,v=>scheduleNode(n,'notes',v));let out=graph.links.filter(l=>l.source===n.id),inc=graph.links.filter(l=>l.target===n.id);connections('Outgoing',out,l=>node(l.target),'->');connections('Incoming',inc,l=>node(l.source),'<-');button('Delete',()=>removeSelection(),'danger')}else{let l=link(selected.id),a=l&&node(l.source),b=l&&node(l.target);if(!l||!a||!b){selected=null;return renderEditor()}field('Relationship','input',l.label,v=>{l.label=v;render();clearTimeout(saveTimer);saveTimer=setTimeout(()=>api(`/api/links/${l.id}`,{method:'PATCH',body:JSON.stringify({label:v})}).catch(alert),400)});let p=document.createElement('p');p.className='ends';p.textContent=`${a.label} -> ${b.label}`;editor.append(p);button('Reverse direction',async()=>{try{let label=l.label;await api(`/api/links/${l.id}`,{method:'DELETE'});let nl=await api('/api/links',{method:'POST',body:JSON.stringify({source:l.target,target:l.source})});if(label)nl=await api(`/api/links/${nl.id}`,{method:'PATCH',body:JSON.stringify({label})});await load();select('link',nl.id)}catch(e){alert(e.message)}});button('Delete',()=>removeSelection(),'danger')}}
function connections(title,items,getOther,arrow){let h=document.createElement('h2');h.textContent=title;editor.append(h);if(!items.length){let p=document.createElement('div');p.className='placeholder';p.textContent='None';editor.append(p)}items.forEach(l=>{let other=getOther(l),b=document.createElement('button');b.className='connection';b.textContent=`${l.label?l.label+' ':''}${arrow} ${other.label}`;b.onclick=()=>jump(other);editor.append(b)})}
function jump(n){selected={type:'node',id:n.id};let r=svg.getBoundingClientRect();transform.x=r.width/2-n.x*transform.k;transform.y=r.height/2-n.y*transform.k;render();renderEditor()}
async function removeSelection(){if(!selected)return;if(selected.type==='node'){let n=node(selected.id),degree=graph.links.filter(l=>l.source===n.id||l.target===n.id).length;if(degree&&!confirm(`Delete “${n.label}” and its ${degree} relationship(s)?`))return}try{await api(`/api/${selected.type==='node'?'nodes':'links'}/${selected.id}`,{method:'DELETE'});selected=null;await load()}catch(e){alert(e.message)}}
async function createNode(p,focus=true){try{let n=await api('/api/nodes',{method:'POST',body:JSON.stringify({label:'Untitled concept',x:p.x,y:p.y})});graph.nodes.push(n);select('node',n.id,focus)}catch(e){alert(e.message)}}
async function load(){graph=await api('/api/graph');render();renderEditor()}
nodeLayer.addEventListener('pointerdown',e=>{let g=e.target.closest('[data-node]');if(!g||e.button!==0)return;e.stopPropagation();let n=node(g.dataset.node),p=screenToWorld(e.clientX,e.clientY);if(e.target.classList.contains('resizeHandle')){resizeDrag={n,startX:p.x,startY:p.y,width:n._w,height:n._h};svg.setPointerCapture(e.pointerId)}else if(e.shiftKey){linkDrag={source:n.id,x:p.x,y:p.y};renderPreview()}else{select('node',n.id);drag={n,dx:p.x-n.x,dy:p.y-n.y};g.setPointerCapture(e.pointerId)}});
nodeLayer.addEventListener('pointermove',e=>{if(drag){let p=screenToWorld(e.clientX,e.clientY);drag.n.x=p.x-drag.dx;drag.n.y=p.y-drag.dy;render()}});
nodeLayer.addEventListener('pointerup',async()=>{if(drag){let n=drag.n;drag=null;await api(`/api/nodes/${n.id}`,{method:'PATCH',body:JSON.stringify({x:n.x,y:n.y})}).catch(alert)}});
function renderPreview(){render();let s=node(linkDrag.source);linkLayer.append(E('path',{class:'preview',d:`M${s.x},${s.y} L${linkDrag.x},${linkDrag.y}`}))}
linkLayer.addEventListener('click',e=>{let g=e.target.closest('[data-link]');if(g)select('link',g.dataset.link)});nodeLayer.addEventListener('keydown',e=>{if(e.key==='Enter'){let g=e.target.closest('[data-node]');if(g)select('node',g.dataset.node)}});
svg.addEventListener('pointerdown',e=>{if(e.target===svg||e.target.id==='background'){selected=null;render();renderEditor();pan={x:e.clientX,y:e.clientY,tx:transform.x,ty:transform.y};svg.setPointerCapture(e.pointerId)}});svg.addEventListener('pointermove',e=>{if(resizeDrag){let p=screenToWorld(e.clientX,e.clientY);resizeDrag.n.width=Math.max(180,Math.min(700,resizeDrag.width+(p.x-resizeDrag.startX)));resizeDrag.n.height=Math.max(100,Math.min(600,resizeDrag.height+(p.y-resizeDrag.startY)));render()}else if(linkDrag){let p=screenToWorld(e.clientX,e.clientY);linkDrag.x=p.x;linkDrag.y=p.y;renderPreview()}else if(pan){transform.x=pan.tx+e.clientX-pan.x;transform.y=pan.ty+e.clientY-pan.y;updateTransform()}});svg.addEventListener('pointerup',async e=>{pan=null;if(resizeDrag){let n=resizeDrag.n;resizeDrag=null;await api(`/api/nodes/${n.id}`,{method:'PATCH',body:JSON.stringify({width:n.width,height:n.height})}).catch(alert);render();return}if(linkDrag){let target=document.elementFromPoint(e.clientX,e.clientY)?.closest?.('[data-node]'),source=linkDrag.source;linkDrag=null;render();if(target&&+target.dataset.node!==source){try{let l=await api('/api/links',{method:'POST',body:JSON.stringify({source,target:+target.dataset.node})});if(!graph.links.some(x=>x.id===l.id))graph.links.push(l);select('link',l.id,true)}catch(err){alert(err.message)}}}});svg.addEventListener('dblclick',e=>{if(e.target.classList?.contains('resizeHandle')){let n=node(e.target.closest('[data-node]').dataset.node);n.width=null;n.height=null;api(`/api/nodes/${n.id}`,{method:'PATCH',body:JSON.stringify({width:null,height:null})}).then(render).catch(alert)}else if(e.target===svg||e.target.id==='background')createNode(screenToWorld(e.clientX,e.clientY))});
svg.addEventListener('wheel',e=>{e.preventDefault();let before=screenToWorld(e.clientX,e.clientY),nk=Math.max(.25,Math.min(3,transform.k*Math.exp(-e.deltaY*.001)));let r=svg.getBoundingClientRect();transform.k=nk;transform.x=e.clientX-r.left-before.x*nk;transform.y=e.clientY-r.top-before.y*nk;render()},{passive:false});
$('#new').onclick=()=>{let r=svg.getBoundingClientRect();createNode(screenToWorld(r.left+r.width/2,r.top+r.height/2))};$('#focus').onclick=()=>{focusOn=!focusOn;$('#focus').textContent=`Focus neighbours: ${focusOn?'on':'off'}`;applyDimming()};
$('#search').oninput=applyDimming;$('#search').onkeydown=e=>{if(e.key==='Enter'){let q=e.target.value.toLowerCase(),n=graph.nodes.find(n=>`${n.label} ${n.summary} ${n.notes}`.toLowerCase().includes(q));if(n)jump(n)}};
document.addEventListener('keydown',e=>{let form=/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName);if(e.key==='Escape'){selected=null;render();renderEditor()}else if(e.key==='/'&&!form){e.preventDefault();$('#search').focus()}else if(e.key==='Delete'&&!form)removeSelection()});
$('#workspace').onclick=e=>{e.stopPropagation();$('#menu').classList.toggle('open')};document.addEventListener('click',()=>$('#menu').classList.remove('open'));$('.menu').onclick=e=>e.stopPropagation();
function download(name,text,type){let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),500)}
$('#save').onclick=()=>download(`concepts-${new Date().toISOString().slice(0,19).replace(/:/g,'-')}.json`,JSON.stringify(graph,null,2),'application/json');
$('#replace').onclick=()=>{fileMode='replace';$('#file').click()};$('#merge').onclick=()=>{fileMode='merge';$('#file').click()};$('#file').onchange=async e=>{let f=e.target.files[0];e.target.value='';if(!f)return;if(fileMode==='replace'&&graph.nodes.length&&!confirm('Replace the current workspace?'))return;try{let payload=JSON.parse(await f.text());payload.mode=fileMode;await api('/api/graph/import',{method:'POST',body:JSON.stringify(payload)});selected=null;await load()}catch(err){alert(err.message)}};
$('#blank').onclick=async()=>{if(graph.nodes.length&&!confirm('Clear the current workspace?'))return;try{await api('/api/graph/import',{method:'POST',body:JSON.stringify({mode:'replace',nodes:[],links:[]})});selected=null;await load()}catch(e){alert(e.message)}};
$('#markdown').onclick=()=>{let out=['# Concept map',''];graph.nodes.forEach(n=>{out.push(`## ${n.label}`,'',n.summary||'',n.notes?'\n'+n.notes:'','\n### Links','');graph.links.filter(l=>l.source===n.id).forEach(l=>out.push(`- ${l.label?l.label+' ':''}[[${node(l.target)?.label||''}]]`));graph.links.filter(l=>l.target===n.id).forEach(l=>out.push(`- ${l.label?l.label+' ':''}[[${node(l.source)?.label||''}]] (incoming)`));out.push('')});download('concepts.md',out.join('\n'),'text/markdown')};
window.addEventListener('resize',render);load().catch(e=>{editor.textContent=e.message});
</script></body></html>'''


class APIError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


def require_object(value, name="JSON body"):
    if not isinstance(value, dict):
        raise APIError(400, f"{name} must be an object")
    return value


def integer(value, name):
    if isinstance(value, bool) or not isinstance(value, int):
        raise APIError(400, f"{name} must be an integer")
    return value


def text(value, name):
    if not isinstance(value, str):
        raise APIError(400, f"{name} must be a string")
    return value


def number(value, name):
    if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))):
        raise APIError(400, f"{name} must be a number or null")
    return value


def validate_node(data, creating=False):
    allowed = {"label", "summary", "notes", "kind", "x", "y", "width", "height"}
    unknown = set(data) - allowed
    if unknown:
        raise APIError(400, "unknown field: " + sorted(unknown)[0])
    if creating and "label" not in data:
        raise APIError(400, "missing field: label")
    out = {}
    for key in ("label", "summary", "notes"):
        if key in data:
            out[key] = text(data[key], key)
    if "kind" in data:
        out["kind"] = text(data["kind"], "kind")
        if out["kind"] not in KINDS:
            raise APIError(400, "invalid kind")
    for key in ("x", "y", "width", "height"):
        if key in data:
            out[key] = number(data[key], key)
    if out.get("width") is not None and not 180 <= out["width"] <= 700:
        raise APIError(400, "width must be between 180 and 700")
    if out.get("height") is not None and not 100 <= out["height"] <= 600:
        raise APIError(400, "height must be between 100 and 600")
    if not out and not creating:
        raise APIError(400, "no fields to update")
    return out


class Handler(BaseHTTPRequestHandler):
    server_version = "Concepts/1.0"

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} - {fmt % args}")

    def send_json(self, value, status=200):
        raw = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            return require_object(json.loads(self.rfile.read(length)))
        except APIError:
            raise
        except (ValueError, json.JSONDecodeError, UnicodeDecodeError):
            raise APIError(400, "malformed JSON")

    def route(self):
        path = urlparse(self.path).path.rstrip("/") or "/"
        parts = path.strip("/").split("/")
        item_id = None
        if len(parts) == 3 and parts[:2] in (["api", "nodes"], ["api", "links"]):
            try:
                item_id = int(parts[2])
            except ValueError:
                raise APIError(404, "not found")
        return path, item_id

    def do_GET(self):
        try:
            path, _ = self.route()
            if path == "/":
                raw = PAGE.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            elif path == "/api/graph":
                with connect() as db:
                    self.send_json({"nodes": [dict(r) for r in db.execute("SELECT * FROM nodes ORDER BY id")],
                                    "links": [dict(r) for r in db.execute("SELECT * FROM links ORDER BY id")]})
            else:
                raise APIError(404, "not found")
        except APIError as e:
            self.send_json({"error": e.message}, e.status)

    def do_POST(self):
        try:
            path, _ = self.route()
            data = self.body()
            with connect() as db:
                if path == "/api/nodes":
                    values = {"summary": "", "notes": "", "kind": "concept", "x": None, "y": None,
                              "width": None, "height": None,
                              **validate_node(data, True)}
                    cur = db.execute("INSERT INTO nodes(label,summary,notes,kind,x,y,width,height) VALUES(?,?,?,?,?,?,?,?)",
                                     tuple(values[k] for k in ("label", "summary", "notes", "kind", "x", "y", "width", "height")))
                    row = db.execute("SELECT * FROM nodes WHERE id=?", (cur.lastrowid,)).fetchone()
                    self.send_json(dict(row), 201)
                elif path == "/api/links":
                    if set(data) != {"source", "target"}:
                        raise APIError(400, "source and target are required")
                    source, target = integer(data["source"], "source"), integer(data["target"], "target")
                    if source == target:
                        raise APIError(400, "self-links are not allowed")
                    for value in (source, target):
                        if not db.execute("SELECT 1 FROM nodes WHERE id=?", (value,)).fetchone():
                            raise APIError(404, "node not found")
                    db.execute("INSERT OR IGNORE INTO links(source,target,label) VALUES(?,?,'')", (source, target))
                    row = db.execute("SELECT * FROM links WHERE source=? AND target=?", (source, target)).fetchone()
                    self.send_json(dict(row), 201)
                elif path == "/api/graph/import":
                    self.import_graph(db, data)
                else:
                    raise APIError(404, "not found")
        except sqlite3.IntegrityError as e:
            self.send_json({"error": "invalid relationship"}, 400)
        except APIError as e:
            self.send_json({"error": e.message}, e.status)

    def import_graph(self, db, data):
        mode = data.get("mode")
        nodes, links = data.get("nodes"), data.get("links")
        if mode not in ("replace", "merge"):
            raise APIError(400, "mode must be replace or merge")
        if not isinstance(nodes, list) or not isinstance(links, list):
            raise APIError(400, "nodes and links must be arrays")
        clean_nodes = []
        for i, raw in enumerate(nodes):
            require_object(raw, f"nodes[{i}]")
            old_id = raw.get("id", i)
            if isinstance(old_id, bool) or not isinstance(old_id, int):
                raise APIError(400, f"nodes[{i}].id must be an integer")
            payload = {k: v for k, v in raw.items() if k != "id"}
            clean_nodes.append((old_id, validate_node(payload, True)))
        clean_links = []
        for i, raw in enumerate(links):
            require_object(raw, f"links[{i}]")
            if "source" not in raw or "target" not in raw:
                raise APIError(400, f"links[{i}] needs source and target")
            source, target = integer(raw["source"], "source"), integer(raw["target"], "target")
            if source == target:
                raise APIError(400, "self-links are not allowed")
            label = text(raw.get("label", ""), "label")
            clean_links.append((source, target, label))
        if mode == "replace":
            db.execute("DELETE FROM nodes")
        mapping = {}
        for old_id, item in clean_nodes:
            values = {"summary": "", "notes": "", "kind": "concept", "x": None, "y": None,
                      "width": None, "height": None, **item}
            cur = db.execute("INSERT INTO nodes(label,summary,notes,kind,x,y,width,height) VALUES(?,?,?,?,?,?,?,?)",
                             tuple(values[k] for k in ("label", "summary", "notes", "kind", "x", "y", "width", "height")))
            mapping[old_id] = cur.lastrowid
        for source, target, label in clean_links:
            if source not in mapping or target not in mapping:
                raise APIError(400, "link references a node not present in import")
            db.execute("INSERT OR IGNORE INTO links(source,target,label) VALUES(?,?,?)",
                       (mapping[source], mapping[target], label))
        self.send_json({"nodes_added": len(clean_nodes), "links_added": len(clean_links)})

    def do_PATCH(self):
        try:
            path, item_id = self.route()
            data = self.body()
            with connect() as db:
                if path.startswith("/api/nodes/") and item_id is not None:
                    values = validate_node(data)
                    if not db.execute("SELECT 1 FROM nodes WHERE id=?", (item_id,)).fetchone():
                        raise APIError(404, "node not found")
                    fields = list(values)
                    db.execute("UPDATE nodes SET " + ",".join(f"{f}=?" for f in fields) + " WHERE id=?",
                               tuple(values[f] for f in fields) + (item_id,))
                    self.send_json(dict(db.execute("SELECT * FROM nodes WHERE id=?", (item_id,)).fetchone()))
                elif path.startswith("/api/links/") and item_id is not None:
                    if set(data) != {"label"}:
                        raise APIError(400, "only label may be updated")
                    label = text(data["label"], "label")
                    if not db.execute("SELECT 1 FROM links WHERE id=?", (item_id,)).fetchone():
                        raise APIError(404, "link not found")
                    db.execute("UPDATE links SET label=? WHERE id=?", (label, item_id))
                    self.send_json(dict(db.execute("SELECT * FROM links WHERE id=?", (item_id,)).fetchone()))
                else:
                    raise APIError(404, "not found")
        except APIError as e:
            self.send_json({"error": e.message}, e.status)

    def do_DELETE(self):
        try:
            path, item_id = self.route()
            table = "nodes" if path.startswith("/api/nodes/") else "links" if path.startswith("/api/links/") else None
            if not table or item_id is None:
                raise APIError(404, "not found")
            with connect() as db:
                cur = db.execute(f"DELETE FROM {table} WHERE id=?", (item_id,))
                if not cur.rowcount:
                    raise APIError(404, table[:-1] + " not found")
                self.send_json({"deleted": True})
        except APIError as e:
            self.send_json({"error": e.message}, e.status)


if __name__ == "__main__":
    initialize()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Concepts listening on http://127.0.0.1:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
