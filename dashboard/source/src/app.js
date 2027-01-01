/* Pages and live data. Attacks start only from the phone remote. */
(()=>{
const $=i=>document.getElementById(i),served=location.protocol==='http:'&&location.hostname==='127.0.0.1';
if(location.hostname==='localhost'){location.hostname='127.0.0.1';return}
const post=(u,d={})=>fetch(u,{method:'POST',headers:{'X-Shadowhunter':'1','Content-Type':'application/json'},body:JSON.stringify(d)}).catch(()=>{});
const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
const num=(v,d=1)=>typeof v==='number'?v.toFixed(d):'--',clock=t=>new Date(t*1000).toLocaleTimeString('en-GB'),ago=s=>s<1.5?'now':s<90?Math.round(s)+' s ago':Math.round(s/60)+' min ago';
const set=(e,t)=>{if(e.textContent!==t)e.textContent=t};
const FROM={'no-certificate':'unknown','revoked-certificate':'stolen','topic-violation':'topic','impossible-value':'value','message-flood':'flood','fake-app-identity':'fakeapp','access-rules-changed':'rules'};
const TABS=['live','sensors','alerts','system','grafana','nodered'];
let tab='',view='3d',demo=!served,info={up:false,services:{},ports:{},phone:{}},st=null,busy=null,busyT=0,caught=new Set(),seen=null,last={},made={},readAt=0;

/* ---------- drawing: only while something moves ---------- */
let on=false,prev=0;
window.wake=()=>{if(!on){on=true;prev=0;requestAnimationFrame(frame)}};
const showing=()=>tab==='live'&&!document.hidden;
function move(dt){Flow.step(dt);if(made['3d'])Model.step(dt)}
function draw(){if(!showing())return;if(view==='3d'&&made['3d'])Model.draw();if(view==='map')FlatMap.draw()}
function frame(t){if(prev&&t-prev<30){requestAnimationFrame(frame);return}const dt=prev?Math.min(.1,(t-prev)/1000):.03;prev=t;move(dt);draw();if(Flow.busy||made['3d']&&Model.moving||Model.dirty&&view==='3d'&&showing())requestAnimationFrame(frame);else on=false}

/* ---------- pages ---------- */
function go(t){if(!TABS.includes(t)||t===tab)return;tab=t;for(const b of $('tabs').children){const s=b.dataset.t===t;b.setAttribute('aria-selected',s);b.tabIndex=s?0:-1}
 for(const x of TABS)$('v-'+x).classList.toggle('on',x===t);if(t==='live')look(view);if(t==='grafana'||t==='nodered')tool(t);render();report()}
function look(v){view=v;for(const b of $('pick').children)b.setAttribute('aria-pressed',b.dataset.v===v);$('m3d').hidden=v!=='3d';$('map').hidden=v!=='map';
 if(!made[v]){try{v==='3d'?Model.make($('m3d'),go):FlatMap.make($('map'),go);made[v]=true}catch(e){console.error(e);if(v==='3d'){$('m3d').replaceChildren();document.querySelector('[data-v="3d"]').disabled=true;return look('map')}}}
 if(v==='3d')Model.size();render();Model.dirty=true;wake();report()}
$('tabs').onclick=e=>{const b=e.target.closest('button');if(b)go(b.dataset.t)};
$('tabs').onkeydown=e=>{const d={ArrowDown:1,ArrowRight:1,ArrowUp:-1,ArrowLeft:-1}[e.key];if(d){e.preventDefault();go(TABS[(TABS.indexOf(tab)+d+6)%6]);$('tabs').children[TABS.indexOf(tab)].focus()}};
$('pick').onclick=e=>{const b=e.target.closest('button');if(b)look(b.dataset.v)};
addEventListener('keydown',e=>{if(e.ctrlKey||e.metaKey||e.altKey||$('pair').open)return;if(e.key>='1'&&e.key<='6')go(TABS[e.key-1]);if(e.key==='m')look(view==='3d'?'map':'3d')});
addEventListener('resize',()=>{if(made['3d']&&view==='3d'&&tab==='live')Model.size();if(tab==='sensors')render()});document.addEventListener('visibilitychange',()=>{if(!document.hidden){Model.dirty=true;wake()}});

/* ---------- Grafana and Node-RED ---------- */
const tools={grafana:{name:'Grafana',menu:false,url(){return`http://127.0.0.1:${info.grafana}/d/grp9-soc/shadowhunter-soc?orgId=1&refresh=5s${this.menu?'':'&kiosk'}`}},nodered:{name:'Node-RED',url:()=>`http://127.0.0.1:${info.nodered}/`}};
function tool(k,again){const t=tools[k],box=$('v-'+k),off=box.querySelector('.down'),up=info.services[k]!=null;
 if(!up){if(!off.childNodes.length){off.append(el('h2','',t.name+' is not running'),el('p','',!served?'Start the dashboard with start.py to see '+t.name+' here.':t.name+' runs on your gateway VM. Start the VM and wait about a minute. This page opens it by itself.'))}off.hidden=false;t.was=false;return}
 const a=box.querySelector('a');a.href=t.url();if(t.was&&!again)return;t.was=true;let f=box.querySelector('iframe');if(!f){f=el('iframe');f.title=t.name;off.before(f)}f.src=t.url();off.hidden=true}
for(const k in tools){const box=$('v-'+k);box.querySelector('[data-again]').onclick=()=>tool(k,true)}
$('v-grafana').querySelector('[data-menu]').onclick=e=>{tools.grafana.menu=!tools.grafana.menu;e.target.textContent=tools.grafana.menu?'Hide menu':'Show menu';tool('grafana',true)};

/* ---------- attacks ---------- */
let sayT=0;function say(t){set($('say'),t);clearTimeout(sayT);if(t)sayT=setTimeout(()=>say(''),9000)}
function hold(k,s){busy=k;clearTimeout(busyT);busyT=setTimeout(()=>{busy=null;report()},s*1000);report()}
function play(k){if(busy||!demo)return;Demo.fire(k);hold(k,6);tick()}
/* what an alert looks like on the model and the map */
const OUT=['attacker','broker'],halt=(r,k='bad',o)=>Flow.send(r,k,{end:k,stop:true,...o}),PLAY={
 'no-certificate':()=>{for(let i=0;i<3;i++)halt(OUT,'bad',{wait:i*.8})},'tls-failure':()=>halt(OUT),'revoked-certificate':()=>halt(OUT),'ssh-guessing':()=>halt(OUT),
 'topic-violation':a=>halt(way(a.source)),
 'impossible-value':a=>halt([...way(a.source),'bridge','door'],'warn'),
 'message-flood':a=>{for(let i=0;i<14;i++)Flow.send(way(a.source),'warn',{end:'warn',wait:i*.22,speed:24})},
 'fake-app-identity':()=>halt(['attacker','door']),'platform-no-certificate':()=>halt(['attacker','door']),'platform-denied':()=>halt(['attacker','door']),
 'access-rules-changed':()=>Flow.send(['attacker','mobius'],'warn',{end:'warn',speed:24}),
 'device-offline':a=>Flow.mark(a.source==='sensor02b'?'sim':'board','warn'),'sensor-mismatch':()=>Flow.mark('board','warn'),'bad-update':()=>Flow.mark('board','bad')};
const LOOK={'no-certificate':'broker','tls-failure':'broker','revoked-certificate':'broker','topic-violation':'broker','message-flood':'broker','impossible-value':'bridge','fake-app-identity':'door','platform-no-certificate':'door','platform-denied':'door','access-rules-changed':'mobius'};
const way=d=>d==='sensor02b'?['sim','broker']:['board','relay','broker'];

/* ---------- live data ---------- */
async function tick(){
 if(served){try{info=await(await fetch('/api/state',{signal:AbortSignal.timeout(4000)})).json()}catch{info={...info,up:false,lost:true,services:{}}}}
 if(demo&&!Demo.on){Demo.on=true;Demo.start()}
 const s=demo?Demo.state():info.up?info.state:null;if(s)follow(s);st=s||(demo?null:info.state);render();if(tab==='grafana'||tab==='nodered')tool(tab)}
function follow(s){const first=!seen;seen=seen||{};
 for(const a of[...s.alerts].reverse()){const k=a.rule+'|'+a.source,was=seen[k];if(!first&&(was==null||a.last>was+2.5)){PLAY[a.rule]?.(a);if(made['3d']&&LOOK[a.rule])Model.focus(LOOK[a.rule]);const n=FROM[a.rule];if(n){caught.add(n);if(!demo)hold(n,5);report()}}if(was==null||a.last>was+2.5)seen[k]=a.last}
 for(const n in s.devices){const d=s.devices[n];if(!first&&d.last>(last[n]||0)){readAt=performance.now();const p=d.points[d.points.length-1];if(!(p&&p[3])&&d.rate<=s.limit)Flow.send([...way(n),'bridge','door','mobius'],d.problem?'warn':'ok',{done:null}),Flow.send(['broker','nodered','grafana'],'ok',{wait:lengthOf(way(n))/17})}last[n]=d.last}}
function change(v){demo=v;Demo.on=false;seen=null;last={};caught.clear();busy=null;Flow.list=[];Flow.marks={};say('');tick();report()}
$('demo').onclick=()=>served&&change(!demo);$('try').onclick=()=>change(true);

/* ---------- filling the pages ---------- */
function rows(s){const a=s.devices.sensor01,b=s.devices.sensor02b,r=[];
 if(a){r.push({id:'s1',n:'White sensor',on:a.online,t:a.temp,h:a.humidity,d:a,p:a.points,c:'--s1'});r.push({id:'s2',n:'Blue sensor',on:a.online&&a.temp2!=null,t:a.temp2,h:a.humidity2,d:a,p:a.points2||[],c:'--s2',second:true})}
 if(b)r.push({id:'s3',n:b.hardware?'sensor02b':'sensor02b, simulated',on:b.online,t:b.temp,h:b.humidity,d:b,p:b.points,c:'--s3'});return r}
function render(){const s=st,live=demo||info.up,R=s?rows(s):[],b=s?.devices.sensor01,boardOn=live&&!!b?.online,ph=info.phone||{};
 set($('f1'),demo?'Demo data':info.lost?'start.py closed':info.up?'Live':'Gateway off');$('f1').className=demo?'warnt':info.up?'good':'badt';set($('f2'),demo?'Demo':boardOn?'Online':'Silent');$('f2').className=boardOn&&!demo?'good':'dim';set($('f3'),ph.paired?'Paired':ph.ready?'Ready':'Hotspot off');$('f3').className=ph.paired?'good':'dim';
 set($('demo'),demo?'Stop demo data':'Show demo data');$('demo').hidden=!served;$('phone').hidden=$('f3').hidden=$('f4').hidden=!served;
 const recent=s&&live?s.alerts.filter(a=>s.now-a.last<12&&a.rule!=='device-offline'):[];set($('n'),recent.length?String(recent.length):'');
 if(tab==='live'){
  const a=recent[0];$('try').hidden=live;
  set($('s1'),!live?(info.lost?'The dashboard was closed':'The gateway is off'):a?a.title:!boardOn?'The board is silent':'Secure');$('s1').className=!live?'':a?(a.blocked?'badt':'warnt'):boardOn?'good':'warnt';
  set($('s2'),(demo?'Demo data, not real. ':'')+(!live?(info.lost?'Run start.py again on the laptop.':'Start the VM and run demo.py to see your real board, or look around with demo data.'):a?(a.blocked?'The gateway blocked it. ':'The gateway noticed it. ')+a.detail+'.':!boardOn?'Power the ESP32 and turn on Mobile hotspot.':`Last reading ${ago(s.now-b.last)}. All messages come from known devices.`));
  const strip=R.map(r=>[r.n,r.on&&live?num(r.t)+' °C':'--',r.on&&live?num(r.h,r.second?0:1)+' %':'']);while(strip.length<3)strip.push([['White sensor','Blue sensor','sensor02b'][strip.length],'--','']);
  strip.push(['Stored in Mobius',s&&live?String(s.stored):'--',''],['Refused',s&&live?String(s.blocked):'--',''],['Messages in 10 s',b&&live?String(b.rate):'--',s&&live?'limit '+s.limit:'']);
  const box=$('strip');while(box.children.length<strip.length){const d=el('div');d.append(el('span'),el('strong'),el('em'));box.append(d)}strip.forEach((x,i)=>x.forEach((t,j)=>set(box.children[i].children[j],t)));
  const V=view==='3d'?Model:FlatMap;if(made[view]){const off=live?'':'off',o=(up,t)=>live&&up?t:'';
   V.label('board',boardOn?num(b.temp)+' °C':'no reading',boardOn?num(b.humidity)+' %':'',boardOn?'ok':'off');const q=s?.devices.sensor02b,qo=live&&q?.online;V.label('sim',qo?num(q.temp)+' °C, simulated':'simulated','',qo?'ok':'off');
   V.label('relay',boardOn?'passes messages on':'','',boardOn?'ok':'off');V.label('broker',o(s?.broker,'checks certificates'),'',o(s?.broker,1)?'ok':'off');V.label('bridge',o(s?.broker,'checks values'),'',o(s?.broker,1)?'ok':'off');V.label('door',o(s?.platform,'checks app identity'),'',o(s?.platform,1)?'ok':'off');V.label('mobius',s&&live?s.stored+' stored':'','',o(s?.platform,1)?'ok':'off');
   V.label('nodered',demo||info.services.nodered!=null?'tap to open':'off','',demo||info.services.nodered!=null?'ok':'off');V.label('grafana',demo||info.services.grafana!=null?'tap to open':'off','',demo||info.services.grafana!=null?'ok':'off');V.label('attacker',busy?'attacking':'quiet','','off');
   if(view==='3d'){const k=live&&b?b.last+'':'x';if(Model.gk!==k){Model.gk=k;Model.paintGraf(b?.points,live)}}if(!on&&(Model.dirty||view==='map'))wake()}}
 if(tab==='sensors'){const T=$('t-dev').tBodies[0];T.replaceChildren(...(R.length?R.map(r=>{const tr=el('tr'),n=el('td');const k=el('i','key');k.style.background=`var(${r.c})`;n.append(k,r.n);const ok=live&&r.on;tr.append(n,el('td','num',ok?num(r.t)+' °C':'--'),el('td','num',ok?num(r.h,r.second?0:1)+' %':'--'),el('td','num',ok?String(r.d.rate):'--'),el('td','num',ok&&r.d.rssi?r.d.rssi+' dBm':'--'),el('td','num',r.d.last?ago(s.now-r.d.last):'--'),el('td',ok?(r.d.problem?'warnt':'good'):'dim',ok?(r.d.problem?'Not stored, '+r.d.problem:'Online'):'Silent'));return tr}):[one(7,'No readings yet. Start the gateway, or show demo data.')]));
  const L=$('leg');if(L.childElementCount!==R.length)L.replaceChildren(...R.map(r=>{const d=el('span'),k=el('i','key');k.style.background=`var(${r.c})`;d.append(k,r.n);return d}));
  const now=s?.now||0;chart($('c1'),'Temperature, °C, last 3 minutes',R.map(r=>({n:r.n,c:r.c,p:r.p.filter(p=>!p[3]).map(p=>[p[0],p[1]])})),now,{min:2});chart($('c2'),'Humidity, %, last 3 minutes',R.map(r=>({n:r.n,c:r.c,p:r.p.filter(p=>p[2]!=null).map(p=>[p[0],p[2]])})),now,{min:6});
  chart($('c3'),`Messages in 10 seconds. An alert starts above ${s?.limit||10}`,R.filter(r=>!r.second).map(r=>({n:r.id==='s1'?'ESP32 board':r.n,c:r.c,p:r.d.rates})),now,{zero:true,limit:s?.limit||10,span:120,whole:true})}
 if(tab==='alerts'){const A=s?s.alerts:[];$('t-al').tBodies[0].replaceChildren(...(A.length?A.map(a=>{const tr=el('tr'),w=el('td');w.append(el('b','',a.title),el('div','dim',a.detail));tr.append(el('td','num',clock(a.at)),w,el('td','',a.source),el('td',a.blocked?'good':'warnt',a.blocked?'Blocked':'Flagged'),el('td','num',String(a.count)));return tr}):[one(5,'No alerts. Start an attack from your phone to see one.')]));
  $('log').replaceChildren(...(s?.log.length?s.log.slice(0,40).map(x=>{const l=el('li');l.append(el('time','',clock(x.at)),el('span',{good:'good',bad:'badt',warn:'warnt'}[x.tone]||'',x.text));return l}):[el('li','empty','Nothing logged yet')]))}
 if(tab==='system'){const v=info.services,p=info.ports,ok=(x,t)=>[x,x?t||'Running':'Off'],g=info.up?info.state:null,at=k=>info.vm?'Gateway VM, port '+(p[k]||k):'Gateway VM';
  const L=[['ESP32 board','Reads two sensors and signs in with its own certificate','Your desk',null,ok(!!g?.devices.sensor01?.online,g?.devices.sensor01?.rssi?`Online, WiFi ${g.devices.sensor01.rssi} dBm`:'Online')],['Laptop relay','Passes encrypted messages from the hotspot to the VM','This laptop',null,ok(!!g?.devices.sensor01?.online,'Passing messages')],['Mosquitto','Checks certificates and topics',at('8883'),null,ok(!!g?.broker,'Connected')],['nginx and Mobius','Check the app identity and store readings',at('mobius'),v.mobius,ok(v.mobius!=null,g?.platform?'Storing readings':'Running, nothing stored lately')],['Detection','Finds attacks and raises alerts',at('dashboard'),v.dashboard,ok(info.up)],['Node-RED','Runs the monitoring flow',at('nodered'),v.nodered,ok(v.nodered!=null)],['Grafana','Shows the history',at('grafana'),v.grafana,ok(v.grafana!=null)],['Phone remote','Starts the attacks','Your phone',null,ok(!!info.phone?.paired,'Paired')]];
  $('t-sys').tBodies[0].replaceChildren(...L.map(([n,d,w,ms,[u,t]])=>{const r=el('tr');r.append(el('td','',n),el('td','dim',d),el('td','',w),el('td','num',ms!=null?ms+' ms':'--'),el('td',u?'good':'dim',t));r.firstChild.style.fontWeight=600;return r}));set($('sysnote'),demo&&served?'This page always shows the real system, also while demo data is on.':!served?'Start the dashboard with start.py to check the real system.':'')}}
const one=(n,t)=>{const r=el('tr'),d=el('td','empty',t);d.colSpan=n;r.append(d);return r};

/* ---------- line charts ---------- */
const hover={};
function chart(box,title,S,now,o){S=S.filter(s=>s.p.length);const W=box.clientWidth||600,H=168,l=44,r=14,t=10,b=26,span=o.span||180,N='http://www.w3.org/2000/svg',k=box.id;
 if(!box.dataset.ok){box.dataset.ok=1;box.append(el('h3'),document.createElementNS(N,'svg'),el('div','tip'));box.lastChild.hidden=true;const s=box.children[1];s.setAttribute('role','img');s.addEventListener('pointermove',e=>{hover[k]=e.clientX-s.getBoundingClientRect().left;box.redraw()});s.addEventListener('pointerleave',()=>{delete hover[k];box.redraw()})}
 box.redraw=()=>chart(box,title,S,now,o);set(box.children[0],title);const s=box.children[1],tip=box.children[2];s.setAttribute('viewBox',`0 0 ${W} ${H}`);s.setAttribute('aria-label',title);s.replaceChildren();const E=(n,a,x)=>{const e=document.createElementNS(N,n);for(const q in a)e.setAttribute(q,a[q]);if(x!=null)e.textContent=x;s.append(e);return e};
 const v=S.flatMap(s=>s.p.map(p=>p[1]));if(!v.length){E('text',{x:l,y:H/2},'No readings yet');tip.hidden=true;return}
 let lo=o.zero?0:Math.min(...v),hi=Math.max(...v,o.limit||-1e9);if(!o.zero&&hi-lo<o.min){const m=(hi+lo)/2;lo=m-o.min/2;hi=m+o.min/2}const raw=(hi-lo)/3,e=10**Math.floor(Math.log10(raw)),step=[1,2,5,10].map(x=>x*e).find(x=>x>=raw);lo=Math.floor(lo/step)*step;hi=Math.ceil(hi/step)*step;
 const X=q=>l+(1-(now-q)/span)*(W-l-r),Y=q=>t+(hi-q)/(hi-lo)*(H-t-b);for(let q=lo;q<=hi+step/9;q+=step){E('line',{x1:l,x2:W-r,y1:Y(q),y2:Y(q),class:'grid'});E('text',{x:l-9,y:Y(q)+5,'text-anchor':'end'},step<1?q.toFixed(1):String(Math.round(q)))}
 for(let q=0;q<=span;q+=60)E('text',{x:X(now-q),y:H-5,'text-anchor':q===0?'end':q===span?'start':'middle'},q?`${q/60} min ago`:'now');if(o.limit){E('line',{x1:l,x2:W-r,y1:Y(o.limit),y2:Y(o.limit),class:'lim'})}
 for(const q of S){let d='',was=0;for(const p of q.p)if(now-p[0]<=span){d+=(was&&p[0]-was<25?'L':'M')+X(p[0]).toFixed(1)+' '+Y(p[1]).toFixed(1);was=p[0]}E('path',{d,fill:'none',stroke:`var(${q.c})`,'stroke-width':2,'stroke-linejoin':'round'})}
 if(hover[k]==null){tip.hidden=true;return}const at=now-(1-(Math.max(l,Math.min(W-r,hover[k]))-l)/(W-l-r))*span,near=S.map(q=>[q,q.p.reduce((a,p)=>Math.abs(p[0]-at)<Math.abs(a[0]-at)?p:a)]).filter(([,p])=>Math.abs(p[0]-at)<12);if(!near.length){tip.hidden=true;return}
 const hx=X(near[0][1][0]);E('line',{x1:hx,x2:hx,y1:t,y2:H-b,class:'cross'});tip.replaceChildren(el('div','dim num',clock(near[0][1][0])),...near.map(([q,p])=>{E('circle',{cx:X(p[0]),cy:Y(p[1]),r:4,fill:`var(${q.c})`,stroke:'#161617','stroke-width':2});const d=el('div'),i=el('i','key');i.style.background=`var(${q.c})`;d.append(i,el('b','',o.whole?String(p[1]):num(p[1])),q.n);return d}));tip.hidden=false;tip.style.left=Math.min(hx+12,W-tip.offsetWidth)+'px'}

/* ---------- phone remote ---------- */
let sent='';function report(){if(!served)return;const d={busy,caught:[...caught],demo},k=JSON.stringify(d);if(k!==sent){sent=k;post('/api/state',d)}}
async function pair(){let d;try{d=await(await fetch('/api/pair')).json()}catch{return}const q=qrcode(0,'M');q.addData(d.url);q.make();const n=q.getModuleCount(),c=$('qr'),k=Math.floor(300/(n+8)),o=Math.floor((300-n*k)/2),g=c.getContext('2d');g.fillStyle='#fff';g.fillRect(0,0,300,300);g.fillStyle='#000';for(let y=0;y<n;y++)for(let x=0;x<n;x++)if(q.isDark(y,x))g.fillRect(o+x*k,o+y*k,k,k);
 c.style.display=d.ready&&!d.paired?'block':'none';set($('pw'),d.paired?'A phone is paired. Other phones are refused.':d.ready?"Join this laptop's hotspot on your phone, then scan the code with the camera. Only the first phone is accepted.":'Turn on Mobile hotspot in Windows first. The code appears here when it is on.')}
$('phone').onclick=()=>{$('pair').showModal();pair()};$('shut').onclick=()=>$('pair').close();$('newp').onclick=async()=>{await post('/api/new-phone');pair()};
if(served){const es=new EventSource('/api/events');es.onopen=()=>{sent='';report()};es.onmessage=e=>{const d=JSON.parse(e.data);
 if(d.kind==='fire')play(d.attack);
 if(d.kind==='started')hold(d.attack,40);
 if(d.kind==='result'&&busy===d.attack){if(/^Press BOOT/.test(d.text)){busy=null;clearTimeout(busyT);report()}else hold(d.attack,2)}
 if(d.kind==='paired'||d.kind==='phone-ready'){if($('pair').open)pair();if(d.kind==='paired')setTimeout(()=>$('pair').close(),1200)}
 if(d.kind==='intruder')say('A phone without the right code was refused.')}}
window.PANEL={go,look,play,change,tick,frame(n=1){for(let i=0;i<n;i++)move(1/30);draw()},get state(){return{tab,view,demo,busy,caught:[...caught],flow:Flow.list.length,say:$('say').textContent}}};
document.fonts.ready.then(()=>Promise.all(['400','500','600'].map(w=>document.fonts.load(w+' 20px "IBM Plex Sans"')))).finally(()=>{const h=location.hash.slice(1);go(TABS.includes(h)?h:'live');tick();setInterval(tick,1000)});
})();
