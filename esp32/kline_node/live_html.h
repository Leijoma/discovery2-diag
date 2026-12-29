// live_html.h — the node's live web UI as one embedded page (served at "/" and "/live").
//
// Kept in its own header ON PURPOSE: the Arduino auto-prototype generator scans the .ino
// and would turn the JavaScript `function name(){` lines inside this raw string into bogus
// C++ prototypes (it does not parse included .h files). Styled to match the Pi dashboard
// (Figtree, dark theme, drive tiles + gauges). Three states, driven by /data:
//   • live   — the driver's grid (default on startup)
//   • Muted  — a full-screen "Muted" with Unmute        (logging off = K-line bus freed)
//   • Cable  — a full-screen "Cable mode" with Back to live (node is a USB K-line cable)
//   • Hold   — "SLABS hold": SLABS session state + current/logged SLABS faults (no engine data)
// Tabs (2026-12-29): Drive (the grid), Engine (every logged value), SLABS (rear heights, ABS
// sensors and wheel speeds via the RAM-only /slabsview, standstill only), Faults (TD5 + SLABS,
// clear engine faults). "‹ Pi" goes back to the Pi's dashboard: '../' behind its /node/ proxy.
// Settings (gear): Mute, Cable mode, SLABS poll, SLABS hold.
#pragma once
#include <Arduino.h>

static const char LIVE_HTML[] = R"HTML(<!doctype html><html data-theme=dark><head>
<meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>D2 live</title>
<style>
@import url("https://fonts.googleapis.com/css2?family=Figtree:wght@400;500;600;700;800&display=swap");
:root{--font:Figtree,-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;
--bg:#1b1b1b;--surface:#262626;--card:#1b1b1b;--fg:#fafafa;--fg2:#a3a3a3;--fg3:#525252;
--border:#ffffff1a;--bd:#525252;--accent:#ebebeb;--on:#171717;
--green:#84c980;--red:#ff9e97;--yellow:#deb433;--blue:#9eb7ff;--bg-red:#ff9e973d;--bd-red:#ff6f6c}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;padding:0;background:var(--bg)}
::-webkit-scrollbar{width:0;height:0}
body{font-family:var(--font);color:var(--fg);font-size:14px;line-height:20px;font-variant-numeric:tabular-nums}
.app{display:flex;flex-direction:column;height:100vh;height:100dvh;max-width:900px;margin:0 auto;overflow:hidden}
header{display:flex;flex-shrink:0;align-items:center;gap:11px;padding:8px 16px;min-height:56px;background:var(--surface);border-bottom:1px solid var(--border)}
.dot{width:9px;height:9px;border-radius:9999px;background:var(--fg3);flex-shrink:0}
.htitle{font-size:13px;font-weight:800;letter-spacing:.2px}
.hsub{font-size:12px;color:var(--fg2)}
.spacer{flex:1}
.chip{min-height:36px;padding:0 14px;display:inline-flex;align-items:center;gap:7px;border:1px solid var(--bd);border-radius:10px;background:var(--surface);color:var(--fg);font:inherit;font-size:12px;font-weight:700;cursor:pointer}
main{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column}
.drive{width:100%;max-height:100%;margin:auto 0;min-height:0;display:grid;grid-template-columns:repeat(4,1fr);grid-auto-rows:1fr;gap:8px}
.dtile{grid-column:span 2;border:1px solid var(--border);border-radius:14px;background:var(--card);display:flex;flex-direction:column;gap:2px;padding:10px 13px;min-height:0;overflow:hidden}
.dlabel{font-size:14px;font-weight:700;letter-spacing:.5px;text-transform:uppercase;color:var(--fg2)}
.dval{font-size:clamp(30px,11vw,58px);font-weight:800;line-height:1.02;display:flex;align-items:baseline}
.cv-num{text-align:right;min-width:2ch}
.cv-unit{font-size:.42em;color:var(--fg2);font-weight:600;margin-left:.2em;white-space:nowrap}
.dtile.gauge{grid-row:span 2;padding:8px}
.gwrap{flex:1;min-height:0;display:flex;align-items:center;justify-content:center}
.gsvg{width:100%;height:100%}
.gtrack{fill:none;stroke:var(--border);stroke-width:11;stroke-linecap:round}
.gval{fill:none;stroke:var(--blue);stroke-width:11;stroke-linecap:round;transition:stroke-dasharray .3s}
.gnum{fill:var(--fg);font-size:26px;font-weight:800;text-anchor:middle}
.gunit{fill:var(--fg2);font-size:10px;font-weight:600;text-anchor:middle;letter-spacing:.5px}
.state{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:22px;text-align:center;padding:24px}
.state .big{font-size:clamp(36px,11vw,64px);font-weight:800;letter-spacing:.5px}
.state .sub{font-size:14px;color:var(--fg2);max-width:340px;text-wrap:pretty}
.btn{min-height:52px;padding:0 26px;border:1px solid var(--bd);border-radius:12px;background:var(--surface);color:var(--fg);font:inherit;font-size:15px;font-weight:700;cursor:pointer;display:flex;align-items:center;justify-content:center;transition:transform .05s}
.btn.accent{border-color:var(--accent);background:var(--accent);color:var(--on)}
.btn:active{transform:scale(.97);opacity:.85}
@keyframes spin{to{transform:rotate(360deg)}}
.spinner{width:38px;height:38px;border-radius:50%;border:3px solid var(--border);border-top-color:var(--accent);animation:spin .8s linear infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.5}}
.pulse{animation:pulse 1.1s ease-in-out infinite}
.sheet{position:fixed;inset:0;background:#000a;display:flex;align-items:flex-end;justify-content:center;z-index:9}
.panel{width:100%;max-width:900px;background:var(--surface);border-radius:18px 18px 0 0;padding:18px 16px calc(18px + env(safe-area-inset-bottom));display:flex;flex-direction:column;gap:12px}
.panel h3{margin:0;font-size:16px;font-weight:800}
.foot{color:var(--fg3);font-size:11px;padding:2px 2px 0;text-wrap:pretty}
a.chip{text-decoration:none}
header{overflow:hidden} header>div{min-width:0}
.htitle,.hsub{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.chip{flex-shrink:0}
.tabs{display:flex;flex-shrink:0;gap:6px;padding:8px 14px;background:var(--surface);border-bottom:1px solid var(--border)}
.tab{flex:1 1 0;min-width:0;min-height:40px;border:1px solid var(--bd);border-radius:10px;background:transparent;color:var(--fg2);font:inherit;font-size:13px;font-weight:700;cursor:pointer;white-space:nowrap;padding:0 4px}
.tab.on{background:var(--accent);border-color:var(--accent);color:var(--on)}
.sec{font-size:12px;font-weight:800;letter-spacing:.6px;text-transform:uppercase;color:var(--fg2);margin:14px 2px 6px}
.sec:first-child{margin-top:0}
.rows{border:1px solid var(--border);border-radius:14px;overflow:hidden}
.row{display:flex;align-items:baseline;gap:10px;padding:10px 14px;border-top:1px solid var(--border)}
.row:first-child{border-top:0}
.row .k{flex:1;color:var(--fg2)}
.row .v{font-weight:800;font-size:17px}
.row .u{color:var(--fg2);font-size:12px;min-width:42px}
.cand{color:var(--yellow);font-size:11px;margin-left:4px}
.car{display:grid;grid-template-columns:1fr .8fr 1fr;gap:8px;align-items:stretch}
.wheel{border:1px solid var(--border);border-radius:14px;padding:10px 12px;background:var(--card)}
.wn{font-size:12px;font-weight:800;color:var(--fg2);letter-spacing:.5px}
.wheel .wv{font-size:20px;font-weight:800}
.ws{font-size:12px;color:var(--fg2)}
.body{grid-row:span 2;border:1px dashed var(--bd);border-radius:22px;display:flex;flex-direction:column;justify-content:space-between;align-items:center;padding:12px 6px;color:var(--fg3);font-size:11px;text-align:center}
.hts{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px}
.ht{border:1px solid var(--border);border-radius:14px;padding:10px 13px}
.ht .wv{font-size:30px;font-weight:800}
.flist div{padding:8px 14px;border-top:1px solid var(--border)}
.flist div:first-child{border-top:0}
.btnrow{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
.btnrow .btn{flex:1}
main>*{flex-shrink:0}
</style></head><body>
<div class=app>
 <header><a class=chip id=back href="../">&#8249; Pi</a><span class=dot id=dot></span>
  <div><div class=htitle>Discovery 2 · live</div><div class=hsub id=sub>connecting…</div></div>
  <span class=spacer></span>
  <button class=chip id=fbtn style="display:none;border-color:var(--bd-red);color:var(--red)" onclick="setTab('faults')">&#9888; <span id=fn>0</span></button>
  <button class=chip id=abtn style="border-color:var(--yellow);color:var(--yellow)" onclick=openAmigos()>Amigos</button>
  <button class=chip onclick=openSettings() title=Settings>&#9881;</button></header>
 <nav class=tabs id=tabs></nav>
 <main id=main></main>
</div>
<div id=sheet></div>
<script>
const $=s=>document.querySelector(s);
// Fault codes: the ESP reports RAW blocks; the dictionaries live in the repo and are fetched from
// GitHub (the phone hotspot has data) + cached in localStorage for offline use. TD5 (21 3B) and
// SLABS (logged 21 11 / current 21 47).
let FMAP=null, SMAP=null, FAULTS_NOW=[], SLABSPOLL=0, SLABSHOLD=0, SLABSCLEAR=0, SLABSCLEARED=0, DEMO=0;
const RAW='https://raw.githubusercontent.com/Leijoma/discovery2-diag/main/src/d2diag/';
// In the car the Pi serves the maps next to its /node/ proxy (faultmap/td5.json), so a tablet with
// no internet still decodes. Opened straight on the node that path 404s and GitHub is next.
async function loadMap(urls,key){
 for(const url of urls){try{const r=await fetch(url);if(r.ok){const j=await r.json();localStorage.setItem(key,JSON.stringify(j));return j;}}catch(e){}}
 const c=localStorage.getItem(key);return c?JSON.parse(c):null;   // offline → last cached
}
async function loadFaultMaps(){ FMAP=await loadMap(['faultmap/td5.json',RAW+'td5/faultmap.json'],'fmap_td5'); SMAP=await loadMap(['faultmap/slabs.json',RAW+'slabs/faultmap.json'],'fmap_slabs'); }
function decodeFaults(hex,map){
 const by=(hex||'').trim()?hex.trim().split(/\s+/).map(x=>parseInt(x,16)):[];
 if(!by.length)return [];
 if(!map)return by.flatMap((b,o)=>[0,1,2,3,4,5,6,7].filter(bit=>b&(1<<bit)).map(bit=>`byte${o}.bit${bit}`));
 const block=by.slice(0,map.block_len),out=[],known={};
 for(const k in map.bits){const p=k.split('.'),o=+p[0],bit=+p[1];known[o]=(known[o]||0)|(1<<bit);if(block[o]!==undefined&&(block[o]&(1<<bit)))out.push(map.bits[k]);}
 for(let o=0;o<block.length;o++){const unk=block[o]&~(known[o]||0)&0xFF;for(let bit=0;bit<8;bit++)if(unk&(1<<bit))out.push('byte'+o+'.bit'+bit);}
 return out;
}
function showFaults(){
 const txt=FAULTS_NOW.map(f=>f.m+': '+f.t).join('\n')||'(none)';
 $('#sheet').innerHTML=`<div class=sheet onclick="if(event.target===this)closeSettings()"><div class=panel>
  <h3>Fault codes (${FAULTS_NOW.length})</h3>
  <textarea id=ftext readonly style="width:100%;min-height:180px;background:var(--bg);color:var(--fg);border:1px solid var(--bd);border-radius:9px;padding:10px;font:inherit;font-size:13px">${txt}</textarea>
  <div class=foot>${(FMAP||SMAP)?'Decoded via the fault maps (TD5 + SLABS)':'Raw bits — maps not loaded yet (no internet)'}.</div>
  <div class=foot id=clearmsg></div>
  <button class=btn onclick=copyFaults()>Copy</button>
  <button class=btn onclick=clearTd5()>Clear engine faults</button>
  <button class=btn style=opacity:.7 onclick=closeSettings()>Close</button></div></div>`;
}
// Clear the Td5's stored faults. The node refuses unless the car is stationary; the fault block is
// re-read straight after, so the list updates on the next poll.
const CLEARMSG={1:'Engine faults cleared.',2:'No answer from the engine ECU — not cleared.',3:'Refused: switch the engine off and stand still first.'};
async function clearTd5(){
 if(!confirm('Clear the engine (Td5) fault codes? Engine off, car stationary.'))return;
 const m=$('#clearmsg'); m.textContent='Clearing…';
 let r={};try{r=await(await fetch('td5clear?go=1')).json();}catch(e){}
 for(let i=0;i<10&&r.pending;i++){await new Promise(z=>setTimeout(z,700));try{r=await(await fetch('td5clear')).json();}catch(e){}}
 m.textContent=CLEARMSG[r.td5_clear]||'No reply from the node.';
}
async function copyFaults(){const t=FAULTS_NOW.map(f=>f.m+': '+f.t).join('\n');try{await navigator.clipboard.writeText(t);}catch(e){const el=$('#ftext');if(el){el.focus();el.select();try{document.execCommand('copy');}catch(_){}}}}
// {n:key, lab, u:unit, d:decimals, div:divisor, g:[min,max] for a gauge}
const TILES=[
 {n:'speed',lab:'Speed',u:'km/h',d:0},
 {n:'rpm',lab:'Engine',u:'rpm',d:0},
 {n:'map_bar',lab:'Boost',u:'bar',d:1,g:[1.0,2.5]},
 {n:'coolant_c',lab:'Coolant',u:'°C',d:0,g:[40,120]},
 {n:'economy',lab:'Fuel',u:'L/mil',d:1,div:10},
 {n:'trip_economy',lab:'Trip',u:'L/mil',d:1,div:10},
 {n:'battery',lab:'Battery',u:'V',d:1},
 {n:'air_c',lab:'Intake',u:'°C',d:0}];
const num=(v,d)=>(v==null||isNaN(v))?'–':Number(v).toFixed(d);
function gauge(v,mn,mx,u,d){
 const r=40,C=2*Math.PI*r,arc=C*0.75;
 const f=(v==null||isNaN(v))?0:Math.max(0,Math.min(1,(v-mn)/(mx-mn)));
 return `<svg viewBox="0 0 100 100" class=gsvg>
  <circle cx=50 cy=50 r=${r} class=gtrack stroke-dasharray="${arc.toFixed(1)} ${C.toFixed(1)}" transform="rotate(135 50 50)"/>
  <circle cx=50 cy=50 r=${r} class=gval stroke-dasharray="${(arc*f).toFixed(1)} ${C.toFixed(1)}" transform="rotate(135 50 50)"/>
  <text x=50 y=54 class=gnum>${num(v,d)}</text><text x=50 y=69 class=gunit>${u}</text></svg>`;
}
function tile(t,s){
 let v=s[t.n]; if(v!=null&&t.div) v=v/t.div;
 if(t.g) return `<div class="dtile gauge"><div class=dlabel>${t.lab}</div><div class=gwrap>${gauge(v,t.g[0],t.g[1],t.u,t.d)}</div></div>`;
 return `<div class=dtile><div class=dlabel>${t.lab}</div><div class=dval><span class=cv-num>${num(v,t.d)}</span><span class=cv-unit>${t.u}</span></div></div>`;
}
function renderLive(d){
 // Stale guard: if no fresh snapshot for 5 s (session dropped / bus quiet), blank every card
 // to "–" rather than showing frozen values.
 const s=(d.age_ms<5000)?(d.signals||{}):{};
 let rows=0; for(let i=0;i<TILES.length;i+=2) rows+=TILES.slice(i,i+2).some(t=>t.g)?2:1;
 $('#main').innerHTML=`<div class=drive style="aspect-ratio:4/${rows}">${TILES.map(t=>tile(t,s)).join('')}</div>`;
}
function renderState(title,sub,action,label){
 $('#main').innerHTML=`<div class=state><div class=big>${title}</div><div class=sub>${sub}</div>
  <button class="btn accent" onclick="${action}">${label}</button></div>`;
}
function openSettings(){
 $('#sheet').innerHTML=`<div class=sheet onclick="if(event.target===this)closeSettings()"><div class=panel>
  <h3>Settings</h3>
  <button class=btn onclick=mute()>Mute</button>
  <button class=btn onclick=cable()>Cable mode</button>
  <button class=btn onclick=toggleSlabs()>SLABS poll: ${SLABSPOLL?'ON':'off'}</button>
  <button class=btn onclick=toggleHold()>SLABS hold: ${SLABSHOLD?'ON':'off'}</button>
  <button class=btn onclick=toggleDemo()>Demo data: ${DEMO?'ON':'off'}</button>
  <button class=btn onclick=toggleClear()>SLABS clear at start: ${SLABSCLEAR?'ON':'off'}${SLABSCLEARED?' (done)':''}</button>
  <div class=foot>Mute frees the K-line bus. Cable mode = USB K-line cable for the diagnostic tool. SLABS poll briefly samples SLABS at a standstill (pauses live data a couple of seconds). SLABS hold = fault-order test: NO engine data; holds one SLABS session through the drive and logs every fault onset. Switch it on at a standstill right after an ignition cycle. SLABS clear at start = log SLABS' logged faults, then erase them, once per start, so each start shows what the previous drive logged. Turn it off before a workshop visit. Demo data = a synthetic 2-minute drive cycle (tagged vehicle=demo in Influx) for testing displays without the car; stays off the K-line; a reboot ends it.</div>
  <button class=btn style=opacity:.7 onclick=closeSettings()>Close</button></div></div>`;
}
async function toggleSlabs(){closeSettings();await hit('slabs?on='+(SLABSPOLL?0:1));setTimeout(tick,200);}
async function toggleClear(){closeSettings();await hit('slabsclear?on='+(SLABSCLEAR?0:1));setTimeout(tick,200);}
async function toggleDemo(){closeSettings();await hit('demo?on='+(DEMO?0:1));setTimeout(tick,200);}
async function toggleHold(){closeSettings();await hit('slabshold?on='+(SLABSHOLD?0:1));setTimeout(tick,200);}
// SLABS hold view: session state + the current/logged SLABS faults, decoded via the SLABS faultmap.
function renderHold(d){
 const cur=decodeFaults(d.slabs_fcur,SMAP), log=decodeFaults(d.slabs_flog,SMAP);
 const st=d.hold_up?`SLABS held · ${d.hold_up_s} s`
  :`Waiting for SLABS${d.hold_lost_s?` · last session lived ${d.hold_lost_s} s`:''} — it only accepts a connection at a standstill after an ignition cycle`;
 const li=a=>a.length?a.map(t=>`<div>${t}</div>`).join(''):'<div style=opacity:.6>none</div>';
 $('#main').innerHTML=`<div class=state><div class=big style="font-size:clamp(26px,7vw,42px)">SLABS hold</div>
  <div class=sub>${st}</div>
  <div class=sub><b>Current</b>${li(cur)}<b>Logged</b>${li(log)}</div>
  <button class="btn accent" onclick=toggleHold()>Back to engine logging</button></div>`;
}
function closeSettings(){$('#sheet').innerHTML='';}
// "Amigos just lit" — timestamps the onset in Influx (mark, src=node) next to the engine data.
// Only the first onset per ignition cycle is visible: the lamps stay lit until the key is cycled.
function openAmigos(){
 $('#sheet').innerHTML=`<div class=sheet onclick="if(event.target===this)closeSettings()"><div class=panel>
  <h3>Amigos lit now</h3>
  <button class="btn accent" onclick=mark(3)>3 lamps (ABS · TC · HDC)</button>
  <button class="btn accent" onclick=mark(4)>4 lamps (+ brake)</button>
  <button class=btn onclick=mark(0)>Lit, not sure how many</button>
  <div class=foot>Press as soon as they light. The time goes to Influx next to the engine data. Cycle the ignition at the next stop and stand still for ~15 s, so the node can read which SLABS fault latched.</div>
  <button class=btn style=opacity:.7 onclick=closeSettings()>Close</button></div></div>`;
}
async function mark(n){
 let r={};try{r=await(await fetch('mark?lamps='+n)).json();}catch(e){}
 const b=$('#abtn');b.textContent=r.mark?('Marked · '+r.mark):'Mark failed';closeSettings();
 setTimeout(()=>{b.textContent='Amigos';},4000);
}
const hit=u=>fetch(u).catch(()=>{});
// A control action shows an INSTANT transition screen (spinner), fires the request, and
// holds that screen until /data confirms the new state — the node can be mid K-line poll
// for a second or two. ACT maps each button to its endpoint + the "done" condition on /data.
const ACT={
 mute:  {u:'log?on=0',    lbl:'Muting…',              done:d=>!d.logging},
 unmute:{u:'log?on=1',    lbl:'Resuming…',            done:d=>d.logging&&!d.bridge},
 cable: {u:'bridge?on=1', lbl:'Entering cable mode…', done:d=>d.bridge},
 live:  {u:'bridge?on=0', lbl:'Returning to live…',   done:d=>!d.bridge}};
let pending=null,pendingSince=0;
function transition(lbl){closeSettings();$('#main').innerHTML=`<div class=state><div class=spinner></div><div class="big pulse" style="font-size:clamp(26px,7vw,42px)">${lbl}</div></div>`;}
function act(name){const a=ACT[name];pending=name;pendingSince=Date.now();transition(a.lbl);hit(a.u);setTimeout(tick,300);}
function mute(){act('mute')} function unmute(){act('unmute')} function cable(){act('cable')} function backToLive(){act('live')}
function header(d){
 DEMO=d.demo||0;
 if(DEMO&&!pending){$('#dot').style.background='var(--blue)';$('#sub').textContent='DEMO data · '+d.rssi+' dBm';return;}
 const live=d.session&&d.age_ms<3000;
 $('#dot').style.background=pending?'var(--blue)':(d.bridge?'var(--blue)':(!d.logging?'var(--yellow)':(live?'var(--green)':'var(--yellow)')));
 if(d.slabs_hold&&!pending&&!d.bridge&&d.logging) $('#dot').style.background=d.hold_up?'var(--green)':'var(--yellow)';
 $('#sub').textContent=pending?ACT[pending].lbl:(d.bridge?'cable mode':(!d.logging?'muted':(d.slabs_hold?((d.slabs_view?'SLABS · ':'SLABS hold · ')+(d.hold_up?'held '+d.hold_up_s+'s':'waiting')+' · '+d.rssi+' dBm'):((d.session?'live · '+(d.age_ms/1000).toFixed(0)+'s':'no session')+' · '+d.rssi+' dBm'))));
}
async function tick(){
 let d;try{d=await(await fetch('data')).json();}catch(e){$('#dot').style.background='var(--red)';$('#sub').textContent=pending?ACT[pending].lbl:'no connection';return;}
 LAST=d; header(d);
 SLABSPOLL=d.slabs_poll||0; SLABSHOLD=d.slabs_hold||0; SLABSCLEAR=d.slabs_clear||0; SLABSCLEARED=d.slabs_cleared||0;
 FAULTS_NOW=[...decodeFaults(d.faults,FMAP).map(t=>({m:'TD5',t})),
             ...decodeFaults(d.slabs_flog,SMAP).map(t=>({m:'SLABS log',t})),
             ...decodeFaults(d.slabs_fcur,SMAP).map(t=>({m:'SLABS cur',t}))];
 const fb=$('#fbtn');
 if(FAULTS_NOW.length){fb.style.display='inline-flex';$('#fn').textContent=FAULTS_NOW.length;}
 else fb.style.display='none';
 if(pending){
  if(ACT[pending].done(d)) pending=null;                 // confirmed → fall through to the real state
  else if(Date.now()-pendingSince<20000) return;         // still switching → keep the transition screen
  else pending=null;                                     // gave up after 20 s → unfreeze
 }
 if(d.bridge) return renderState('Cable mode','The node is acting as a USB K-line cable for the diagnostic tool. Live logging is paused.','backToLive()','Back to live mode');
 if(!d.logging) return renderState('Muted','Polling is stopped and the K-line bus is free for another tool.','unmute()','Unmute');
 if(d.slabs_view&&TAB!=='slabs'){TAB='slabs';drawTabs();}
 if(d.slabs_hold&&!d.slabs_view) return renderHold(d);
 if(d.ign_cycle){$('#main').innerHTML=`<div class=state><div class="big pulse">Cycle the ignition</div><div class=sub>The ECU is holding the previous link open and won't accept a new one. Turn the key off, then back on — the node reconnects on its own. (Bus silence and reboot don't clear it on this car.)</div></div>`;return;}
 render(d);
}
// ---- tabs ----
// Back to the Pi's dashboard: behind its proxy the page lives at /node/, so '../' is the
// dashboard; opened straight on the node (192.168.4.10) it is the Pi's head unit on :8090.
$('#back').href=location.pathname.indexOf('/node/')===0?'../':'http://192.168.4.1:8090/';
const TABS=[['drive','Drive'],['engine','Engine'],['slabs','SLABS'],['faults','Faults']];
let TAB=localStorage.getItem('tab')||'drive', LAST={};
if(TAB==='slabs') TAB='drive';            // never reconnect SLABS just because the page reopened
const HT=location.hash.match(/tab=(\w+)/); if(HT&&TABS.some(t=>t[0]===HT[1])) TAB=HT[1];   // e.g. /node/#tab=faults
function drawTabs(){$('#tabs').innerHTML=TABS.map(([k,l])=>`<button class="tab${TAB===k?' on':''}" onclick="setTab('${k}')">${l}</button>`).join('');}
function setTab(t){
 // Leaving the SLABS tab hands the bus back to the engine at once (the node also idles out).
 if(TAB==='slabs'&&t!=='slabs'&&LAST.slabs_view) hit('slabsview?on=0');
 TAB=t;localStorage.setItem('tab',t);drawTabs();closeSettings();if(LAST.signals)render(LAST);
}
// ---- Engine: every value the node logs, grouped. '?' marks a kandidat mapping. ----
const ENGINE=[
 ['Engine',[['rpm','Engine speed','rpm',0],['rpm_error','Idle speed error','rpm',0],['speed','Road speed','km/h',0],['throttle_v','Accelerator','V',2],['inj_mg','Injection quantity','mg/stroke',1]]],
 ['Air and boost',[['map_bar','Manifold pressure','bar',2],['ambient_bar','Ambient pressure','bar',3],['maf_sensor','Air flow (MAF sensor)','kg/h',1],['air_mass_model','Air mass (ECU model)','raw',0,1],['wastegate_pct','Wastegate modulator','%',0,1],['egr_pct','EGR modulator','%',0,1]]],
 ['Temperatures',[['coolant_c','Coolant','°C',1],['air_c','Intake air','°C',1],['fuel_c','Fuel','°C',1]]],
 ['Electrical',[['battery','Battery','V',2]]],
 ['Injector balance',[1,2,3,4,5].map(i=>['balance_'+i,'Cylinder '+i,'',0])],
 ['Fuel',[['fuel_rate','Fuel now','L/h',1],['economy','Economy','L/100 km',1],['trip_economy','Trip economy','L/100 km',1],['trip_fuel','Trip fuel','L',2],['trip_km','Trip distance','km',1],['trip_min','Trip time','min',0],['trip_avg_kmh','Trip average','km/h',0]]]];
function renderEngine(d){
 const s=(d.age_ms<5000)?(d.signals||{}):{};
 $('#main').innerHTML=ENGINE.map(([g,rows])=>{
  const r=g==='Fuel'?rows.filter(([k])=>k in s):rows;
  if(!r.length)return '';
  return `<div class=sec>${g}</div><div class=rows>${r.map(([k,l,u,dp,c])=>`<div class=row><span class=k>${l}${c?'<span class=cand title="candidate mapping">?</span>':''}</span><span class=v>${num(s[k],dp)}</span><span class=u>${u}</span></div>`).join('')}</div>`;
 }).join('')+'<div class=foot style="margin-top:10px">? = mapping not yet verified against the car (kandidat).</div>';
}
// ---- SLABS: a held SLABS session, standstill only. Rear heights (the D2 levels the rear axle
// only, two sensors), ABS sensor voltage per wheel, raw wheel speed counts (~0.1 Hz/count). ----
function slabsOn(){hit('slabsview?on=1');setTimeout(tick,300);}
function slabsOff(){hit('slabsview?on=0');setTimeout(tick,300);}
function renderSlabs(d){
 if(!d.slabs_view){
  $('#main').innerHTML=`<div class=state><div class=big style="font-size:clamp(26px,7vw,42px)">SLABS</div>
   <div class=sub>Rear ride heights, ABS sensor voltages, wheel speeds and SLABS fault codes. SLABS only answers <b>at a standstill, right after an ignition cycle</b>. Engine data pauses while SLABS is connected.</div>
   <button class="btn accent" onclick=slabsOn()>Connect to SLABS</button></div>`;return;
 }
 const s=d.slabs||{}, fresh=d.hold_up&&d.slabs_age_ms<6000;
 const st=d.hold_up?`Connected · ${d.hold_up_s} s`:`Connecting…${d.hold_lost_s?` (last session lived ${d.hold_lost_s} s)`:''} — needs a standstill after an ignition cycle`;
 const v=k=>fresh?s[k]:null;
 const wheel=(w,n)=>`<div class=wheel><div class=wn>${n}</div><div class=wv>${num(v('abs_sensor_'+w),2)} <span class=ws>V</span></div><div class=ws>speed ${num(v('wheel_speed_'+w),0)}</div></div>`;
 const cur=decodeFaults(d.slabs_fcur,SMAP), log=decodeFaults(d.slabs_flog,SMAP);
 const li=a=>a.length?a.map(t=>`<div>${t}</div>`).join(''):'<div style=opacity:.6>none</div>';
 $('#main').innerHTML=`<div class=sec>${st}</div>
  <div class=car>${wheel('fl','FRONT LEFT')}<div class=body><span>front</span><span>rear</span></div>${wheel('fr','FRONT RIGHT')}${wheel('rl','REAR LEFT')}${wheel('rr','REAR RIGHT')}</div>
  <div class=hts><div class=ht><div class=wn>REAR LEFT HEIGHT</div><div class=wv>${num(v('height_left'),0)}</div></div>
   <div class=ht><div class=wn>REAR RIGHT HEIGHT</div><div class=wv>${num(v('height_right'),0)}</div></div></div>
  <div class=sec>SLABS faults — current</div><div class="rows flist">${li(cur)}</div>
  <div class=sec>SLABS faults — logged</div><div class="rows flist">${li(log)}</div>
  <div class=foot style="margin-top:8px">Heights are raw sensor counts. ABS sensor voltage is about 2.2 V when the sensor is connected; far off means open or shorted. Wheel speed is a raw count, ~0.1 Hz of sensor frequency per count (front/rear order proven, left/right assumed).</div>
  <div class=btnrow><button class="btn accent" onclick=slabsOff()>Back to engine</button></div>`;
}
// ---- Faults: TD5 + SLABS, decoded via the fault maps ----
function renderFaults(){
 const g=m=>FAULTS_NOW.filter(f=>f.m===m).map(f=>f.t);
 const li=a=>a.length?a.map(t=>`<div>${t}</div>`).join(''):'<div style=opacity:.6>none</div>';
 $('#main').innerHTML=`<div class=sec>Engine (TD5)</div><div class="rows flist">${li(g('TD5'))}</div>
  <div class=sec>SLABS — logged</div><div class="rows flist">${li(g('SLABS log'))}</div>
  <div class=sec>SLABS — current</div><div class="rows flist">${li(g('SLABS cur'))}</div>
  <div class=foot style="margin-top:8px">${(FMAP||SMAP)?'Decoded via the fault maps (TD5 + SLABS)':'Raw bits — maps not loaded yet (no internet)'}. SLABS codes appear once the node has read SLABS (SLABS tab, or SLABS poll at a standstill).</div>
  <div class=foot id=clearmsg></div>
  <div class=btnrow><button class=btn onclick=copyFaults()>Copy</button><button class=btn onclick=clearTd5()>Clear engine faults</button></div>`;
}
function render(d){
 if(TAB==='engine') return renderEngine(d);
 if(TAB==='slabs')  return renderSlabs(d);
 if(TAB==='faults') return renderFaults(d);
 renderLive(d);
}
drawTabs();loadFaultMaps();setInterval(tick,1000);tick();
</script></body></html>
)HTML";
