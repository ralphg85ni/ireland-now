{
const BANDS=['Low','Normal','Above normal','High','Very high','Exceptional','Record level'];
const BDESC=['Below 3 in 4 daily peaks','Middle half of daily peaks','Above 3 in 4 daily peaks','Top 10% of daily peaks','Top 5% of daily peaks','Top 1% of daily peaks','Above its highest recorded level'];
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const MON=['January','February','March','April','May','June','July','August','September','October','November','December'];
const fmtT=s=>{const d=new Date(s.length<=16?s+':00Z':s);return d.toLocaleString('en-IE',{weekday:'short',hour:'2-digit',minute:'2-digit',timeZone:'Europe/Dublin'})};
const fq=v=>(v>=100?Math.round(v):v>=10?v.toFixed(1):v.toFixed(2))+' m³/s';
const m=v=>v==null?'–':(v>=0?'+':'−')+Math.abs(v).toFixed(2)+' m';
let D,S,G={},sel=null,mode='riv';
// Same rule as pipelines/health.py: if the middle gauge's latest reading is over 3 hours old, nothing is "current".
const midTime=()=>{const t=D.gauges.map(g=>g.t).filter(Boolean).sort();const s=t[Math.floor(t.length/2)]||D.updated;return new Date(s.length<=16?s+':00Z':s)};
const outage=()=>Date.now()-midTime()>3*36e5;
const current=()=>outage()?[]:D.gauges.filter(g=>!g.stale);
const RAIN=[[0,'var(--r0)','Under 2 mm'],[2,'var(--r1)','2 to 5 mm'],[5,'var(--r2)','5 to 10 mm'],[10,'var(--r3)','10 to 20 mm'],[20,'var(--r4)','20 mm or more']];
const rc=mm=>RAIN.filter(r=>mm>=r[0]).pop();
const km=(a,b,c,d)=>{const R=6371,r=Math.PI/180,x=(d-b)*r*Math.cos((a+c)/2*r),y=(c-a)*r;return R*Math.hypot(x,y)};

const X0=-10.75,X1=-5.25,Y0=51.35,Y1=55.5,K=Math.cos(53.4*Math.PI/180);
const W=600,Hh=640,sc=Math.min(W/((X1-X0)*K),Hh/(Y1-Y0));
const px=(lon,lat)=>[((lon-X0)*K*sc).toFixed(1),((Y1-lat)*sc).toFixed(1)];

function title(live){
 const hi=live.filter(g=>g.band>=3).length, vh=live.filter(g=>g.band>=4).length, ex=live.filter(g=>g.band>=5).length;
 const rising=live.filter(g=>g.r24!=null&&g.r24>=15).length, low=live.filter(g=>g.band==0).length;
 if(ex>=3)return `${ex} Irish river gauges are in their top 1% tonight`;
 if(vh>=10)return `${vh} Irish river gauges are running very high`;
 if(hi>=10)return `${hi} Irish river gauges are running high`;
 if(rising>=20)return `Rivers are rising across ${rising} gauges`;
 if(low>live.length/2)return `Most Irish rivers are running low`;
 return `Irish rivers are mostly running normal`;
}

function render(){
 const live=current();
 $('title').textContent=title(live);
 const up=new Date(D.updated),out=outage();
 $('kick').textContent=`Republic of Ireland · ${live.length} live river gauges · ${up.toLocaleString('en-IE',{weekday:'long',hour:'2-digit',minute:'2-digit',timeZone:'Europe/Dublin'})}`;
 const hi=live.filter(g=>g.band>=3).length;
 const r=live.filter(g=>g.r24!=null).sort((a,b)=>b.r24-a.r24)[0];
 const t=live.slice().sort((a,b)=>b.rank-a.rank||(b.v-b.p[6])-(a.v-a.p[6]))[0];
 $('figs').innerHTML=[
  [hi,'gauges in their top 10% of daily peaks'],
  [r&&r.r24>0?esc(r.name):'None','rising fastest'+(r&&r.r24>0?` (${m(r.d24)} in 24h)`:'')],
  [t?esc(t.name):'–','highest for its spot'+(t?` (${esc(BANDS[t.band].toLowerCase())})`:'')]
 ].map(([b,s],i)=>`<div><b${i?' class="nm"':''}>${b}</b><span>${s}</span></div>`).join('');
 const cnt=BANDS.map((_,i)=>live.filter(g=>g.band==i).length);
 legend(cnt,live);
 if(out){
  const since=fmtT(midTime().toISOString());
  $('title').textContent='No current river readings';
  $('kick').textContent=`Republic of Ireland · last readings ${since}`;
  $('lede').textContent=`OPW's gauges have sent no new readings since about ${since}, so we can't say how the rivers are now. This page checks again every 15 minutes.`;
  $('figs').innerHTML='';
 }
 drawMap();
 warns();
 $('ql').innerHTML=D.gauges.map(g=>`<option value="${esc(g.name)} · ${esc(g.river)}">`).join('');
 const li=g=>`<li><button data-no="${esc(g.no)}"><span class="n"><i style="display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--b${g.band});margin-right:6px"></i>${esc(g.name)}</span><span class="r">${esc(g.river)} · ${esc(g.catch)}</span><span class="v">`;
 $('rise').innerHTML=live.filter(g=>g.r24!=null&&g.r24>0).sort((a,b)=>b.r24-a.r24).slice(0,10).map(g=>li(g)+`${g.r24}%<small>${m(g.d24)} in 24h</small></span></button></li>`).join('')||`<li class="empty" style="padding:10px 0">${out?'No current readings.':'No gauges rising in the last 24 hours.'}</li>`;
 $('top').innerHTML=live.slice().sort((a,b)=>b.rank-a.rank||(b.v-b.p[6])-(a.v-a.p[6])).slice(0,10).map(g=>li(g)+`${g.band==6?'Record':'Top '+Math.max(1,100-Math.floor(g.rank))+'%'}<small>since ${esc(g.from)}</small></span></button></li>`).join('');
 $('flow').innerHTML=live.filter(g=>g.q&&g.q.x!=null).sort((a,b)=>b.q.x-a.q.x).slice(0,10).map(g=>li(g)+`${g.q.x}×<small>${esc(fq(g.q.v))}</small></span></button></li>`).join('')||'<li class="empty" style="padding:10px 0">No flow readings right now.</li>';
 // basins
 const by={};live.forEach(g=>{(by[g.catch]??=[]).push(g)});
 const rows=Object.entries(by).filter(([,a])=>a.length>=4).map(([k,a])=>({k,a,s:a.filter(g=>g.band>=3).length/a.length,mean:a.reduce((x,g)=>x+g.rank,0)/a.length})).sort((x,y)=>y.s-x.s||y.mean-x.mean).slice(0,14);
 $('basins').innerHTML=rows.map(r=>{const seg=[6,5,4,3].map(b=>{const n=r.a.filter(g=>g.band==b).length;return n?`<span style="width:${n/r.a.length*100}%;background:var(--b${b})" title="${BANDS[b]}: ${n}"></span>`:''}).join('');
  const f=r.a.filter(g=>g.f48!=null),fm=f.length?f.reduce((x,g)=>x+g.f48,0)/f.length:null;
  return `<div class="bar"><span>${esc(r.k)}</span><div class="t">${seg}</div><span class="c">${Math.round(r.s*100)}% of ${r.a.length}</span><span class="c">${fm==null?'':Math.round(fm)+' mm due'}</span></div>`}).join('');
 follow();
 $('upd').textContent=`Levels refreshed ${up.toLocaleString('en-IE',{dateStyle:'medium',timeStyle:'short',timeZone:'Europe/Dublin'})} (Irish time). The page checks for new readings regularly; OPW gauges report every 15 minutes.`;
}

function follow(){
 const F=D.feeds;if(!F){$('follow').hidden=true;return}
 const base=F.base||'';
 const gs=D.gauges.slice().sort((a,b)=>a.name.localeCompare(b.name));
 $('fg').innerHTML='<option value="">All gauges in Ireland</option>'+gs.map(g=>`<option value="g-${esc(g.no)}">${esc(g.name)} · ${esc(g.river)}</option>`).join('');
 $('fb').innerHTML='<option value="">Choose a basin</option>'+Object.entries(F.basins).map(([c,s])=>`<option value="basin-${esc(s)}">${esc(c)}</option>`).join('');
 const set=v=>{$('fu').value=(base||'[public site]')+'/feeds/'+(v||'all')+'.xml'};
 $('fg').onchange=()=>{$('fb').value='';set($('fg').value)};
 $('fb').onchange=()=>{$('fg').value='';set($('fb').value||$('fg').value)};
 set('');
 if(!base)$('fnote').textContent='Feeds need the public version of this page (on GitHub Pages), where each address starts with the site link.';
 const tm=s=>new Date(s+':00Z').toLocaleString('en-IE',{weekday:'short',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',timeZone:'Europe/Dublin'});
 $('alog').innerHTML=(F.latest||[]).slice(0,12).map(i=>`<li><i style="display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--b${i.band});margin-right:6px"></i>${esc(i.title)}<small>${esc(tm(i.t))}</small></li>`).join('')||'<li class="empty">No alerts yet. New ones appear here when a gauge rises into high or beyond, or settles back to normal.</li>';
}
$('fc').addEventListener('click',async()=>{try{window.goatcounter&&window.goatcounter.count&&window.goatcounter.count({path:'feed-copied: '+$('fu').value.split('/feeds/')[1],title:'Feed address copied',event:true})}catch(e){}try{await navigator.clipboard.writeText($('fu').value);$('fc').textContent='Copied'}catch(e){$('fu').select();$('fc').textContent='Select and copy'}setTimeout(()=>$('fc').textContent='Copy',2000)});
function legend(cnt,live){
 if(mode=='fc'){const F=(D.forecast||{}).cells||[];$('legend').innerHTML=F.length?RAIN.map(r=>`<span><i style="background:${r[1]}"></i>${r[2]} ${F.filter(c=>rc(c[3])===r).length}</span>`).join('')+`<span>Met Éireann forecast, model run ${esc(fmtT((D.forecast.run||'').slice(0,16)))}</span>`:'<span>The forecast is unavailable right now.</span>';return}
 if(mode=='rain'){const R=D.rain||[];$('legend').innerHTML=R.length?RAIN.map(r=>`<span><i style="background:${r[1]}"></i>${r[2]} ${R.filter(x=>rc(x.mm24)===r).length}</span>`).join('')+`<span>Met Éireann rain gauges, to ${esc(fmtT(R.map(x=>x.t).sort().pop()))}</span>`:'<span>Rainfall data is unavailable right now.</span>';return}
 $('legend').innerHTML=BANDS.map((b,i)=>`<span><i style="background:var(--b${i})"></i>${b} ${cnt[i]}</span>`).join('')+`<span><i style="background:transparent;border:1px solid var(--muted)"></i>No recent reading ${D.gauges.length-live.length}</span>`;
}
function warns(){
 const W=(D.warnings||[]).filter(w=>new Date(w.expiry)>new Date());
 const el=$('warns');el.hidden=!W.length;
 const col={yellow:'#ffd23f',orange:'#ff8a3d',red:'#ff4b4b'};
 const tm=s=>new Date(s).toLocaleString('en-IE',{weekday:'short',hour:'2-digit',minute:'2-digit',timeZone:'Europe/Dublin'});
 el.innerHTML=W.map(w=>`<details class="warn" style="--wl:${col[w.level]||'#ffd23f'}"><summary><b>${esc(w.headline)}</b> <span>· ${esc(tm(w.onset))} to ${esc(tm(w.expiry))}</span></summary><p>${esc(w.text)}</p><p><a href="https://www.met.ie/warnings">Latest on met.ie</a></p></details>`).join('');
}
function drawMap(){
 const svg=$('map');
 const poly=I.polys.map(p=>`<path d="M${p.r.map(c=>px(c[0],c[1]).join(',')).join('L')}Z" fill="${p.c=='ni'?'var(--land-ni)':'var(--land)'}" stroke="var(--coast)" stroke-width="1"/>`).join('');
 const bd=I.border.map(l=>`<path d="M${l.map(c=>px(c[0],c[1]).join(',')).join('L')}" fill="none" stroke="var(--border-line)" stroke-width="1" stroke-dasharray="3 3"/>`).join('');
 let gs=D.gauges.slice().sort((a,b)=>(a.stale?-1:a.band)-(b.stale?-1:b.band)).map(g=>{const [x,y]=px(g.lon,g.lat);const r=g.stale?3:[3.5,3.5,4.5,5.5,6.5,7.5,8][g.band];
  return `<circle class="g" data-no="${esc(g.no)}" cx="${x}" cy="${y}" r="${r}" fill="${g.stale?'none':`var(--b${g.band})`}" stroke="${g.stale?'var(--muted)':'var(--surface)'}" stroke-width="${g.stale?1:1.5}"/>`}).join('');
 let rain='';
 if(mode=='rain'){
  gs=D.gauges.map(g=>{const [x,y]=px(g.lon,g.lat);return `<circle cx="${x}" cy="${y}" r="2.2" fill="var(--bot)"/>`}).join('');
  rain=(D.rain||[]).slice().sort((a,b)=>a.mm24-b.mm24).map(r=>{const [x,y]=px(r.lon,r.lat);return `<circle class="rg" data-r="${esc(r.no)}" cx="${x}" cy="${y}" r="${(4+Math.sqrt(r.mm24)*2.4).toFixed(1)}" fill="${rc(r.mm24)[1]}" stroke="var(--surface)" stroke-width="1.5"/>`}).join('');
 }
 if(mode=='fc'){
  gs=D.gauges.map(g=>{const [x,y]=px(g.lon,g.lat);return `<circle cx="${x}" cy="${y}" r="2.2" fill="var(--bot)"/>`}).join('');
  rain=((D.forecast||{}).cells||[]).slice().sort((a,b)=>a[3]-b[3]).map((c,i)=>{const [x,y]=px(c[1],c[0]);return `<circle class="fc" data-i="${i}" data-v="${c[2]}|${c[3]}" cx="${x}" cy="${y}" r="${(4+Math.sqrt(c[3])*2.4).toFixed(1)}" fill="${rc(c[3])[1]}" stroke="var(--surface)" stroke-width="1.5"/>`}).join('');
 }
 const s=sel?G[sel]:null, ring=s?(()=>{const [x,y]=px(s.lon,s.lat);return `<circle cx="${x}" cy="${y}" r="13" fill="none" stroke="var(--text)" stroke-width="2"/>`})():'';
 svg.innerHTML=poly+bd+gs+rain+ring+`<text x="592" y="${px(-6.3,55.3)[1]}" text-anchor="end" fill="var(--muted)" font-size="14">Northern Ireland · not in this feed</text>`;
}

function pick(no,scroll){
 const g=G[no];if(!g)return;sel=no;
 try{history.replaceState(null,'','#g-'+no)}catch(e){}
 drawMap();
 $('gname').textContent=g.name;
 $('gsub').textContent=`${g.river} · ${g.catch} basin · gauge ${g.no}`;
 const vb=g.vsMon;
 $('gverd').innerHTML=g.stale?`No reading since <b>${esc(fmtT(g.t))}</b>.`:
  (g.band==6?`Above its <b>highest recorded level</b> since ${esc(g.from)}.`:`Higher than its peak on <b>${Math.floor(g.rank)}%</b> of days since ${esc(g.from)}.`)+(vb!=null?` ${esc(m(vb))} against a typical ${MON[D.month-1]} day.`:'');
 $('gchip').innerHTML=`<i style="background:var(--b${g.band})"></i>${BANDS[g.band]} · ${BDESC[g.band]}`;
 $('gkv').innerHTML=[['Last reading',fmtT(g.t)],['Change, 3 hours',m(g.d3)],['Change, 24 hours',m(g.d24)],['Highest recorded level',`${m(g.max[0]-g.v).replace('+','').replace('−','')} ${g.max[0]>=g.v?'above':'below'} now, on ${new Date(g.max[1]).toLocaleDateString('en-IE',{day:'numeric',month:'short',year:'numeric'})}`]].map(([k,v])=>`<dt>${k}</dt><dd>${esc(v)}</dd>`).join('');
 {const n=(D.rain||[]).map(r=>[km(g.lat,g.lon,r.lat,r.lon),r]).sort((a,b)=>a[0]-b[0])[0];if(n&&n[0]<=40)$('gkv').insertAdjacentHTML('beforeend',`<dt>Rain nearby</dt><dd>${n[1].mm24} mm in 24 hours at ${esc(n[1].name)}, ${Math.round(n[0])} km away</dd>`)}
 if(g.f48!=null)$('gkv').insertAdjacentHTML('beforeend',`<dt>Rain forecast</dt><dd>${esc(g.f24)} mm in the next 24 hours, ${esc(g.f48)} mm in 48</dd>`);
 if(g.q)$('gkv').insertAdjacentHTML('beforeend',`<dt>Flow</dt><dd>${esc(fq(g.q.v))}${g.q.x!=null?` · ${esc(g.q.x)}× a typical ${MON[D.month-1]} day`:''}</dd><dt>Highest flow</dt><dd>${esc(fq(g.q.max[0]))} on ${esc(new Date(g.q.max[1]).toLocaleDateString('en-IE',{day:'numeric',month:'short',year:'numeric'}))}</dd>`);
 $('gkv').insertAdjacentHTML('beforeend',`<dt>Alerts</dt><dd><a href="#follow" id="fol">Follow this gauge</a></dd>`);
 $('fol').onclick=e=>{e.preventDefault();$('fg').value='g-'+g.no;$('fg').onchange();$('follow').scrollIntoView()};
 drawChart();
 if(scroll)try{window.goatcounter&&window.goatcounter.count&&window.goatcounter.count({path:'/gauge/'+g.no,title:g.name+' ('+g.river+')'})}catch(e){}
 if(scroll)$('gauge').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'});
}

function drawChart(){
 const g=G[sel],svg=$('chart');if(!g)return;
 const w=svg.clientWidth||600,h=300,L=46,R=10,T=24,B=26;
 const vals=(S&&S.s[g.no])||[];
 const start=S?new Date(S.start+':00Z'):new Date(Date.now()-168*36e5);
 const pts=vals.map((v,i)=>[i,v]).filter(p=>p[1]!=null);
 const mon=g.mon||[g.p[1],g.p[2],g.p[3]];
 const ys=[...pts.map(p=>p[1]),mon[0],mon[2],g.p[5]];
 if(g.max[0]<=Math.max(...ys)+(Math.max(...ys)-Math.min(...ys))*0.6)ys.push(g.max[0]);
 let lo=Math.min(...ys),hi=Math.max(...ys);const pad=(hi-lo)*0.08||0.1;lo-=pad;hi+=pad;
 const xs=i=>L+(w-L-R)*i/168, y=v=>T+(h-T-B)*(1-(v-lo)/(hi-lo));
 const ticks=[];const step=[0.05,0.1,0.2,0.25,0.5,1,2].find(s=>(hi-lo)/s<=6)||5;
 for(let v=Math.ceil(lo/step)*step;v<=hi;v+=step)ticks.push(v);
 let o=`<rect x="${L}" y="${y(mon[2])}" width="${w-L-R}" height="${Math.max(0,y(mon[0])-y(mon[2]))}" fill="var(--line)" opacity=".7"/>`;
 o+=ticks.map(v=>`<line x1="${L}" x2="${w-R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${L-6}" y="${y(v)+4}" text-anchor="end" font-size="12" fill="var(--mute)">${v.toFixed(step<0.1?2:1)}</text>`).join('');
 o+=`<line x1="${L}" x2="${w-R}" y1="${y(g.p[5])}" y2="${y(g.p[5])}" stroke="var(--b4)" stroke-width="1.5" stroke-dasharray="5 4"/>`;
 if(g.max[0]<=hi)o+=`<line x1="${L}" x2="${w-R}" y1="${y(g.max[0])}" y2="${y(g.max[0])}" stroke="var(--b6)" stroke-width="2" stroke-dasharray="2 3"/>`;
 for(let d=0;d<=7;d++){const t=new Date(start.getTime()+d*864e5);const hrs=(24-t.getUTCHours())%24;const i=d*24+hrs;if(i>168)continue;
  o+=`<text x="${xs(i)}" y="${h-6}" text-anchor="middle" font-size="12" fill="var(--mute)">${new Date(start.getTime()+i*36e5).toLocaleDateString('en-IE',{weekday:'short',timeZone:'Europe/Dublin'})}</text>`}
 if(pts.length){let d='';let prev=-99;pts.forEach(([i,v])=>{d+=(i-prev>3?'M':'L')+xs(i).toFixed(1)+','+y(v).toFixed(1);prev=i});
  o+=`<path d="${d}" fill="none" stroke="var(--acc)" stroke-width="2.2" stroke-linejoin="round"/>`;
  const [li,lv]=pts[pts.length-1];o+=`<circle cx="${xs(li)}" cy="${y(lv)}" r="4.5" fill="var(--acc)" stroke="var(--bg)" stroke-width="2"/>`}
 else o+=`<text x="${w/2}" y="${h/2}" text-anchor="middle" fill="var(--mute)" font-size="14">No readings in the last 7 days</text>`;
 o+=`<text x="${L-6}" y="${T-1}" text-anchor="end" font-size="11" fill="var(--mute)">m</text><rect id="hit" x="${L}" y="${T}" width="${w-L-R}" height="${h-T-B}" fill="transparent"/><g id="cross"></g>`;
 svg.setAttribute('viewBox',`0 0 ${w} ${h}`);svg.innerHTML=o;
 const hit=svg.querySelector('#hit');
 hit.onpointermove=e=>{const b=svg.getBoundingClientRect();const i=Math.round((e.clientX-b.left-L)/(w-L-R)*168);const p=pts.reduce((a,q)=>Math.abs(q[0]-i)<Math.abs(a[0]-i)?q:a,pts[0]||[0,null]);if(!p||p[1]==null)return;
  svg.querySelector('#cross').innerHTML=`<line x1="${xs(p[0])}" x2="${xs(p[0])}" y1="${T}" y2="${h-B}" stroke="var(--mute)"/><circle cx="${xs(p[0])}" cy="${y(p[1])}" r="4" fill="var(--acc)"/>`;
  tipShow(e,`<b>${p[1].toFixed(3)} m</b><br>${esc(new Date(start.getTime()+p[0]*36e5).toLocaleString('en-IE',{weekday:'short',hour:'2-digit',minute:'2-digit',timeZone:'Europe/Dublin'}))}`)};
 hit.onpointerleave=()=>{svg.querySelector('#cross').innerHTML='';$('tip').hidden=true};
}

function tipShow(e,html){const t=$('tip');t.innerHTML=html;t.hidden=false;const x=Math.min(e.clientX+14,innerWidth-t.offsetWidth-8),yy=e.clientY+16+t.offsetHeight>innerHeight?e.clientY-t.offsetHeight-12:e.clientY+16;t.style.left=x+'px';t.style.top=yy+'px'}

const NAMES={'2015-12':'Storms Desmond and Frank','2016-01':'Storms Desmond and Frank','2009-11':'November 2009 floods','2020-02':'Storms Ciara, Dennis and Jorge','2020-03':'Storms Ciara, Dennis and Jorge','2024-11':'Storm Bert','2025-11':'Storm Claudia'};
const dfmt=(k,o)=>new Date(k+'T12:00Z').toLocaleDateString('en-IE',o||{day:'numeric',month:'short',year:'numeric'});
function floodHist(F,L){
 const H={};for(const [k,v] of Object.entries(F.days))if(v[0]>=40)H[k]=[v[3]/v[0],v[1]/v[0]];
 const last=Object.keys(F.days).sort().pop();
 for(const [k,r] of Object.entries(L||{}))if(k>last&&r.n>=40)H[k]=[r.exc/r.n,r.high/r.n];
 const live=current(),n=live.length||1;
 const today=new Date().toISOString().slice(0,10);
 const out=outage();
 const t1=Math.max(live.filter(g=>g.band>=5).length/n,(H[today]||[0])[0]),t10=Math.max(live.filter(g=>g.band>=3).length/n,(H[today]||[0,0])[1]);
 if(!out)H[today]=[t1,t10];
 const keys=Object.keys(H).sort();
 // events: runs of days with 10%+ of gauges at a 1-in-100-day level, gaps of up to 4 days
 const ev=[];let cur=null;
 for(const k of keys){if(H[k][0]<0.10)continue;
  if(cur&&(new Date(k)-new Date(cur.end))/864e5<=4){cur.end=k;if(H[k][0]>cur.p){cur.p=H[k][0];cur.day=k;cur.p10=H[k][1]}}
  else{cur={start:k,end:k,p:H[k][0],day:k,p10:H[k][1]};ev.push(cur)}}
 const curEv=ev.find(e=>e.end>=keys[keys.length-3]);
 // headline: compare today with every earlier day outside the current event
 const before=k=>k<(curEv?curEv.start:today);
 const pct=a=>Math.round(a*100);
 let head,sub='';
 const rank=(i)=>{const below=keys.filter(k=>before(k)&&H[k][i]<H[today][i]).length,tot=keys.filter(before).length;return Math.floor(below/tot*100)};
 if(out){head="No current readings, so today can't be compared";sub='The chart below shows earlier days.'}
 else if(t1>=0.03){const s=keys.filter(k=>before(k)&&H[k][0]>=t1).pop();
  head=s?`The most gauges at a 1-in-100-day level since ${dfmt(s)}`:`The most gauges at a 1-in-100-day level since records here began`;
  sub=`${pct(t1)}% of gauges are at a level they reach only 1 day in 100. On a typical day it's 1%.`}
 else if(t10>=0.15){const s=keys.filter(k=>before(k)&&H[k][1]>=t10).pop();
  head=s?`The widest-spread high water since ${dfmt(s)}`:`The widest-spread high water on record here`;
  sub=`${pct(t10)}% of gauges are in their top 10% of daily peaks, more than on ${rank(1)}% of days since 1990.`}
 else{head=`A ${t10<0.08?'quiet':'fairly typical'} day on Ireland's rivers`;sub=`${pct(t10)}% of gauges are in their top 10% of daily peaks. On an average day it's 10%.`}
 $('fhnow').textContent=head;$('fhsub').textContent=sub;
 if(!out&&(t1>=0.03||t10>=0.15))$('lede').textContent=head+'. '+sub;
 // chart: weekly maximum
 const wk=[];for(let i=0;i<keys.length;i+=7){const s=keys.slice(i,i+7);let m=0,mk=s[0];s.forEach(k=>{if(H[k][0]>m){m=H[k][0];mk=k}});wk.push([mk,m])}
 const svg=$('fhc'),draw=()=>{const w=svg.clientWidth||700,h=340,L=34,R=8,T=14,B=24;
  const t0=new Date(keys[0]).getTime(),t9=new Date(keys[keys.length-1]).getTime();
  const x=k=>L+(w-L-R)*(new Date(k).getTime()-t0)/(t9-t0),y=v=>T+(h-T-B)*(1-v);
  let o=[0,.25,.5,.75,1].map(v=>`<line x1="${L}" x2="${w-R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${L-6}" y="${y(v)+4}" text-anchor="end" font-size="11" fill="var(--mute)">${v*100}%</text>`).join('');
  for(let yr=1990;yr<=+keys[keys.length-1].slice(0,4);yr+=5)o+=`<text x="${x(yr+'-01-01')}" y="${h-6}" text-anchor="middle" font-size="11" fill="var(--mute)">${yr}</text>`;
  o+=wk.map(([k,v])=>v>0?`<line x1="${x(k).toFixed(1)}" x2="${x(k).toFixed(1)}" y1="${y(0)}" y2="${y(v).toFixed(1)}" stroke="var(--b3)" stroke-width="1.6"/>`:'').join('');
  const top=w<600?[]:ev.slice().sort((a,b)=>b.p-a.p).slice(0,4).sort((a,b)=>a.day<b.day?-1:1);
  o+=top.map((e,i)=>{const nm=NAMES[e.day.slice(0,7)]||dfmt(e.day,{month:'long',year:'numeric'});const xx=x(e.day);let anc=i%2?'end':'start';if(xx<w*0.25)anc='start';if(xx>w*0.85)anc='end';return `<text x="${xx+(anc=='end'?-6:6)}" y="${y(e.p)+10}" text-anchor="${anc}" font-size="12" fill="var(--ink)" paint-order="stroke" stroke="var(--bg)" stroke-width="3">${esc(nm)}</text>`}).join('');
  if(curEv)o+=`<circle cx="${x(curEv.day)}" cy="${y(curEv.p)}" r="5" fill="var(--b6)" stroke="var(--bg)" stroke-width="2"/>`;
  o+=`<rect id="fhit" x="${L}" y="${T}" width="${w-L-R}" height="${h-T-B}" fill="transparent"/>`;
  svg.setAttribute('viewBox',`0 0 ${w} ${h}`);svg.innerHTML=o;
  svg.querySelector('#fhit').onpointermove=e=>{const b=svg.getBoundingClientRect();const f=(e.clientX-b.left-L)/(w-L-R);const p=wk[Math.max(0,Math.min(wk.length-1,Math.round(f*(wk.length-1))))];tipShow(e,`<b>Week of ${esc(dfmt(p[0]))}</b><br>${pct(p[1])}% of gauges at a 1-in-100-day level`)};
  svg.querySelector('#fhit').onpointerleave=()=>$('tip').hidden=true};
 new ResizeObserver(draw).observe(svg);draw();
 $('fhfoot').textContent=`Weekly highest share. About 80 gauges reported in 1990, rising to ${n} today, so early years rest on fewer rivers.`;
 $('ev').innerHTML=ev.slice().sort((a,b)=>b.p-a.p).slice(0,10).map(e=>{const nm=NAMES[e.day.slice(0,7)];
  return `<li${e===curEv?' class="cur"':''}><b>${esc(nm||dfmt(e.day,{month:'long',year:'numeric'}))}</b><small>Peak ${esc(dfmt(e.day))}${e===curEv?' · happening now':''}</small><span class="p">${pct(e.p)}%<small>at 1-in-100</small></span></li>`}).join('');
}
function days(L){
 const k=Object.keys(L).sort();
 if(k.length<2){$('days').hidden=true;$('dayslbl').textContent='The log starts today. Each day adds a bar showing how many gauges ran high, very high and exceptional, so a storm shows up as a spike.';return}
 const mx=Math.max(4,...k.map(d=>L[d].high));
 $('days').innerHTML=k.map(d=>{const r=L[d];const seg=[[r.exc,5],[r.vhigh-r.exc,4],[r.high-r.vhigh,3]].filter(s=>s[0]>0).map(([n,b])=>`<span style="height:${n/mx*100}px;background:var(--b${b})"></span>`).join('');const dt=new Date(d+'T12:00Z');return `<div title="${esc(d)}: ${r.high} high, ${r.vhigh} very high, ${r.exc} exceptional"><em>${dt.toLocaleDateString('en-IE',{weekday:'short'})}<br>${dt.getUTCDate()}</em>${seg}<b>${r.high}</b></div>`}).join('');
 $('dayslbl').innerHTML=`<span style="display:flex;flex-wrap:wrap;gap:4px 14px;margin-top:8px">${[[5,'Exceptional'],[4,'Very high'],[3,'High']].map(([b,l])=>`<span><i style="display:inline-block;width:10px;height:10px;border-radius:2px;background:var(--b${b});margin-right:5px"></i>${l}</span>`).join('')}</span>Live readings, so short flood peaks count even when the daily average stays lower. The first week was filled from OPW's own 7-day record.`;
}

let I;
const mapEl=$('map');
mapEl.addEventListener('pointermove',e=>{const fc=e.target.closest('.fc');if(fc){const [a,b]=fc.dataset.v.split('|');tipShow(e,`<b>Forecast rain</b><br>${esc(a)} mm in the next 24 hours<br>${esc(b)} mm in the next 48 hours`);return}
 const rr=e.target.closest('.rg');if(rr){const r=(D.rain||[]).find(x=>x.no==rr.dataset.r);tipShow(e,`<b>${esc(r.name)}</b>, ${esc(r.county)}<br>${r.mm24} mm in 24 hours<br>${r.mm3} mm in the last 3 hours`);return}
 const c=e.target.closest('.g');if(!c){$('tip').hidden=true;return}const g=G[c.dataset.no];
 tipShow(e,`<b>${esc(g.name)}</b><br>${esc(g.river)}<br>${g.stale?'No recent reading':esc(BANDS[g.band])+(g.d24!=null?` · ${esc(m(g.d24))} in 24h`:'')}`)});
mapEl.addEventListener('pointerleave',()=>$('tip').hidden=true);
mapEl.addEventListener('click',e=>{const c=e.target.closest('.g');if(c)pick(c.dataset.no,true)});
document.addEventListener('click',e=>{const b=e.target.closest('.list button');if(b)pick(b.dataset.no,true)});
for(const [id,md] of [['mRiv','riv'],['mRain','rain'],['mFc','fc']])$(id).addEventListener('click',()=>{try{window.goatcounter&&window.goatcounter.count&&window.goatcounter.count({path:'map-'+md,title:'Map view: '+md,event:true})}catch(e){}mode=md;$('mRiv').setAttribute('aria-pressed',md=='riv');$('mRain').setAttribute('aria-pressed',md=='rain');$('mFc').setAttribute('aria-pressed',md=='fc');const live=current();legend(BANDS.map((_,i)=>live.filter(g=>g.band==i).length),live);drawMap()});
$('sf').addEventListener('submit',e=>{e.preventDefault();find(true)});
$('q').addEventListener('change',()=>find(true));
function find(scroll){const q=$('q').value.toLowerCase().split(' · ')[0].trim();if(!q)return;
 const g=D.gauges.find(g=>g.name.toLowerCase()==q)||D.gauges.find(g=>g.name.toLowerCase().includes(q))||D.gauges.find(g=>g.river.toLowerCase().includes(q)||g.catch.toLowerCase().includes(q));if(g)pick(g.no,scroll)}
new ResizeObserver(()=>{if(sel)drawChart()}).observe($('chart'));

const j=u=>fetch(u+'?'+Date.now()).then(r=>{if(!r.ok)throw new Error(u);return r.json()});
Promise.all([j('data.json'),j('island.json')]).then(([d,i])=>{
 D=d;I=i;D.gauges.forEach(g=>G[g.no]=g);render();
 const h=location.hash.match(/^#g-(\d+)$/);
 const first=h&&G[h[1]]?h[1]:(current().sort((a,b)=>b.rank-a.rank)[0]||D.gauges[0]).no;
 pick(first,false);
 j('spark.json').then(s=>{S=s;drawChart()}).catch(()=>{});
 j('daily.json').then(L=>{days(L);j('floodhistory.json').then(F=>floodHist(F,L)).catch(()=>{})}).catch(()=>days({}));
}).catch(e=>{$('title').textContent='River data is unavailable right now';$('lede').textContent='The latest readings could not be loaded. Try again in a few minutes.'});
addEventListener('hashchange',()=>{const h=location.hash.match(/^#g-(\d+)$/);if(h&&G[h[1]]&&h[1]!==sel)pick(h[1],true)});
}
