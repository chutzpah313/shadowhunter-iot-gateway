/* The flat map: the same plan from straight above. */
const FlatMap={
 make(box,open){const K=14,P=([x,z])=>[(x*K).toFixed(1),(z*K).toFixed(1)].join(','),N='http://www.w3.org/2000/svg',S=(p,t,a={},text)=>{const e=document.createElementNS(N,t);for(const k in a)e.setAttribute(k,a[k]);if(text!=null)e.textContent=text;p.append(e);return e};
  const s=this.svg=S(box,'svg',{viewBox:'-645 -292 1310 640',role:'img','aria-label':'Map of the setup. Readings go from the board through the laptop relay, Mosquitto, the bridge and nginx into Mobius. Mosquitto also feeds Node-RED and Grafana.'});
  const[a,b,c,d]=NET.vm;S(s,'rect',{x:a*K,y:b*K,width:(c-a)*K,height:(d-b)*K,class:'vm'});S(s,'text',{x:a*K+12,y:b*K+26,class:'zone'},'Gateway VM');
  for(const k in NET.lines)S(s,'polyline',{points:NET.lines[k].map(P).join(' '),class:'line'+(k.startsWith('attacker')?' out':'')});
  this.links=S(s,'g');this.nodes={};this.K=K;
  for(const k in NET.nodes){const n=NET.nodes[k],w=k==='sim'?208:172,h=k==='board'?84:62,g=S(s,'g',{transform:`translate(${n.x*K},${n.z*K})`,class:'node '+k});
   S(g,'rect',{x:-w/2,y:-h/2,width:w,height:h});S(g,'circle',{cx:-w/2+15,cy:-h/2+21,r:5});S(g,'text',{x:-w/2+28,y:-h/2+27,class:'n'},n.name);
   const v=S(g,'text',{x:-w/2+14,y:-h/2+50,class:'v'}),v2=k==='board'?S(g,'text',{x:-w/2+14,y:-h/2+71,class:'v'}):null;
   if(n.tab){g.setAttribute('tabindex',0);g.setAttribute('role','link');g.setAttribute('aria-label','Open '+n.name);g.onclick=()=>open(n.tab);g.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();open(n.tab)}}}
   this.nodes[k]={g,v,v2,text:''}}
  this.dots=S(s,'g');this.pool=[]},
 label(k,a,b,tone=''){const n=this.nodes[k],t=a+'|'+b+tone;if(!n||n.text===t)return;n.text=t;n.v.textContent=a;if(n.v2)n.v2.textContent=b||'';n.tone=tone;this.paint(k)},
 paint(k){const n=this.nodes[k],m=Flow.marks[k];n.g.setAttribute('class',`node ${k} ${m?m.kind:n.tone||''}`)},
 draw(){for(const k in this.nodes)this.paint(k);let i=0;for(const m of Flow.list){if(m.d<0)continue;let c=this.pool[i];if(!c){c=document.createElementNS('http://www.w3.org/2000/svg','rect');c.setAttribute('width',16);c.setAttribute('height',10);c.setAttribute('x',-8);c.setAttribute('y',-5);this.dots.append(c);this.pool.push(c)}
   const[x,z,r]=along(m.route,m.d);c.setAttribute('class','msg '+m.kind);c.setAttribute('transform',`translate(${x*this.K},${z*this.K}) rotate(${r*57.296})`);c.setAttribute('opacity',Math.max(0,1-m.gone));i++}
  for(;i<this.pool.length;i++)this.pool[i].setAttribute('opacity',0)}};
