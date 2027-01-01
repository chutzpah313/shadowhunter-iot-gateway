/* The setup as one plan. The 3D model and the flat map both draw from this, so they always agree.
   x runs left to right, z runs from the back to the front. */
const NET={
 nodes:{
  board:{x:-38,z:3,name:'ESP32 board'},
  sim:{x:-38,z:-13,name:'sensor02b'},
  relay:{x:-20,z:3,name:'Laptop relay'},
  broker:{x:-4,z:3,name:'Mosquitto'},
  bridge:{x:10,z:3,name:'Bridge'},
  door:{x:24,z:3,name:'nginx'},
  mobius:{x:38,z:3,name:'Mobius'},
  nodered:{x:5,z:-13,name:'Node-RED',tab:'nodered'},
  grafana:{x:28,z:-13,name:'Grafana',tab:'grafana'},
  attacker:{x:-10,z:20,name:'Attacker'}},
 /* lines between them, bent like tracks on a circuit board */
 lines:{
  'board>relay':[[-38,3],[-20,3]],
  'relay>broker':[[-20,3],[-4,3]],
  'sim>broker':[[-38,-13],[-20,-13],[-4,3]],
  'broker>bridge':[[-4,3],[10,3]],
  'bridge>door':[[10,3],[24,3]],
  'door>mobius':[[24,3],[38,3]],
  'broker>nodered':[[-4,3],[-4,-4],[5,-13]],
  'nodered>grafana':[[5,-13],[28,-13]],
  'attacker>broker':[[-10,20],[-4,14],[-4,3]],
  'attacker>door':[[-10,20],[-4,14],[-4,9.2],[18,9.2],[24,3]],
  'attacker>mobius':[[-10,20],[-4,14],[-4,9.2],[18,9.2],[24,3],[38,3]]},
 vm:[-11.5,-20,46.5,10.5]};           /* everything inside this frame runs on the gateway VM */
for(const k in NET.lines){const p=NET.lines[k],s=[0];for(let i=1;i<p.length;i++)s.push(s[i-1]+Math.hypot(p[i][0]-p[i-1][0],p[i][1]-p[i-1][1]));p.at=s;p.len=s[s.length-1]}
/* point at distance d along a route such as ['board','relay','broker'] */
function along(route,d){let k;for(let i=1;i<route.length;i++){const p=NET.lines[k=route[i-1]+'>'+route[i]];if(d<=p.len||i===route.length-1){d=Math.min(d,p.len);let j=1;while(j<p.length-1&&p.at[j]<d)j++;const u=(d-p.at[j-1])/(p.at[j]-p.at[j-1]);return[p[j-1][0]+(p[j][0]-p[j-1][0])*u,p[j-1][1]+(p[j][1]-p[j-1][1])*u,Math.atan2(p[j][1]-p[j-1][1],p[j][0]-p[j-1][0])]}d-=p.len}}
const lengthOf=route=>route.slice(1).reduce((n,b,i)=>n+NET.lines[route[i]+'>'+b].len,0);

/* Messages on the move. kind: ok, bad or warn. end: what happens at the last stop */
/* half the width of each part. A message disappears inside it, and a refused one stops in front of it */
const HALF={board:8,sim:4.5,relay:4,broker:5,bridge:4,door:4,mobius:6.6,nodered:4.6,grafana:4.6,attacker:4.2};
const Flow={list:[],marks:{},t:0,hits:[],
 send(route,kind='ok',o={}){if(this.list.length>60)return;this.list.push({route,kind,d:-(o.wait||0)*(o.speed||17),len:lengthOf(route)-(o.stop?HALF[route[route.length-1]]+1.4:0),stop:!!o.stop,speed:o.speed||17,end:o.end,gone:0,done:o.done});wake()},
 mark(node,kind,secs=5){this.marks[node]={kind,until:this.t+secs};wake()},
 step(dt){this.t+=dt;for(const m of this.list){if(m.d<m.len){m.d+=m.speed*dt;if(m.d>=m.len){m.d=m.len;if(m.end)this.mark(m.route[m.route.length-1],m.end);if(m.stop)this.hits.push(m);m.done&&m.done()}}else m.gone+=dt*(m.end?1.4:4)}
  this.list=this.list.filter(m=>m.gone<1);for(const n in this.marks)if(this.marks[n].until<this.t)delete this.marks[n]},
 get busy(){return this.list.length>0||Object.keys(this.marks).length>0}};
