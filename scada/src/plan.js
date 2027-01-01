/* One plan of the factory and its network. The flat diagram and the 3D view use the same names. */
const ROUTES={s1:['s1','broker','values','door','mobius'],s2:['s2','broker','values','door','mobius'],out:['out','broker'],app:['out','door'],admin:['out','mobius']};
const P2={ /* flat diagram, lines between named places */
 's1>broker':[[690,176],[690,338],[318,338],[318,414]],'s2>broker':[[1010,176],[1010,322],[302,322],[302,414]],'broker>values':[[395,446],[455,446]],'values>door':[[625,446],[685,446]],'door>mobius':[[855,446],[915,446]],
 'out>broker':[[118,446],[225,446]],'out>door':[[64,478],[64,532],[770,532],[770,478]],'out>mobius':[[64,478],[64,532],[1000,532],[1000,478]]};
/* 3D view, in metres: x to the right, y up, z to the front. Sensors and strangers reach the gateway by WiFi, through the access point on the mast */
const AP=[-.3,4,2.5],IN=[AP,[-.3,2.45,2.5],[-.3,2.45,3.4],[1.2,2.45,3.4]];
const P3={'s1>broker':[[-3,2.1,-7.7],...IN],'s2>broker':[[12.7,2.1,-4.4],...IN],'broker>values':[[1.2,2.45,3.4],[4.7,2.45,3.4]],'values>door':[[4.7,2.45,3.4],[8.2,2.45,3.4]],'door>mobius':[[8.2,2.45,3.4],[11.6,2.45,3.4]],
 'out>broker':[[-7.5,1.7,9.6],...IN],'out>door':[[-7.5,1.7,9.6],[-5.4,.12,7.4],[8.2,.12,7.4],[8.2,.12,4.1]],'out>mobius':[[2.2,1.2,5.75],[2.2,.12,5.1],[11.6,.12,5.1],[11.6,.12,4.1]]};
const far=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]));
for(const P of[P2,P3])for(const k in P){const p=P[k];p.at=[0];for(let i=1;i<p.length;i++)p.at.push(p.at[i-1]+far(p[i],p[i-1]))}
/* place at step n (0 to route length) on either plan */
function where(P,r,n){n=Math.max(0,n);let i=Math.min(r.length-2,Math.floor(n)),p=P[r[i]+'>'+r[i+1]],d=(n-i)*p.at[p.at.length-1],j=1;while(j<p.length-1&&p.at[j]<d)j++;const u=Math.min(1,(d-p.at[j-1])/(p.at[j]-p.at[j-1]));return p[j].map((v,c)=>p[j-1][c]+(v-p[j-1][c])*u)}
/* the corners passed on the way to step n, and the place reached */
function path(P,r,n){const o=[];for(let i=0;i<r.length-1&&i<n;i++){const p=P[r[i]+'>'+r[i+1]],d=(n-i)*p.at[p.at.length-1];p.forEach((v,j)=>{if(p.at[j]<=d)o.push(v)})}o.push(where(P,r,n));return o}

/* the flat diagram */
const Flat={make(box){const N='http://www.w3.org/2000/svg',S=(p,t,a={},x)=>{const e=document.createElementNS(N,t);for(const k in a)e.setAttribute(k,a[k]);if(x!=null)e.textContent=x;p.append(e);return e};this.S=S;
 const s=this.svg=S(box,'svg',{viewBox:'0 0 1200 556',role:'img','aria-label':'Food packing factory with a packing hall and a dry storeroom. Sensor readings go to the gateway and then to Mobius.'}),q=(d,c='q')=>S(s,'path',{d,class:c}),t=(x,y,v,c='d',a='start')=>S(s,'text',{x,y,class:c,'text-anchor':a},v);
 q('M150 20H1180V290H150ZM850 20V200M850 262V290','h');t(166,46,'Packing hall');t(866,46,'Dry storeroom');
 /* filling machine, conveyor through the wall, cartons, racks with pallets */
 q('M196 74h92l-26 44h-40z');q('M206 118h72v82h-72z');q('M218 134h48v26h-48z','h');q('M206 200v74M278 200v74','w');
 q('M184 238h744v14h-744z');for(let x=196;x<924;x+=22)S(s,'circle',{cx:x,cy:245,r:3.4,class:'q'});for(const x of[320,470,640,800,900])q(`M${x} 252v22`,'w');
 for(const x of[300,326,352])q(`M${x} 226h14v12h-14z`);q('M392 176h96v62h-96z');q('M408 190h40v18h-40z','h');for(const x of[520,576,632,730,786,880])q(`M${x} 210h34v28h-34zM${x+17} 210v8`);
 for(const y of[150,212,274])q(`M1112 ${y}h56`,'w');q('M1112 120v154M1168 120v154','w');for(const y of[122,184,246])q(`M1118 ${y}h20v26h-20zM1142 ${y}h20v26h-20z`);
 /* network */
 q('M210 366H1180V498H210Z','h');t(226,390,'Gateway');t(24,390,'Outside');for(const k in P2)S(s,'polyline',{points:P2[k].map(p=>p.join()).join(' '),class:k.startsWith('out')?'w out':'w'});
 this.n={};const node=(k,x,y,w,a,b)=>{const g=S(s,'g');S(g,'rect',{x,y,width:w,height:64,class:'n'});S(g,'text',{x:x+14,y:y+27},a);const v=S(g,'text',{x:x+14,y:y+49,class:'d'},b);this.n[k]={g,v,x,y,w}};
 node('out',24,414,94,'Unknown','');node('broker',225,414,170,'Mosquitto','certificate, topic');node('values',455,414,170,'Bridge','value, rate');node('door',685,414,170,'nginx','app identity');node('mobius',915,414,170,'Mobius','');
 const tag=(k,x,a)=>{const g=S(s,'g');S(g,'rect',{x,y:68,width:182,height:108,class:'tagb'});S(g,'text',{x:x+14,y:92,class:'d'},a);const v=[0,1].map(i=>S(g,'text',{x:x+14,y:122+i*28,class:'v'}));this.n[k]={g,v,x,y:68,w:182,t:g.children[1]}};tag('s1',599,'ESP32');tag('s2',919,'Sensor 2, simulated');
 this.hot=S(s,'g');this.dots=S(s,'g')},
 draw(flows,story){const S=this.S;for(const k in this.n)this.n[k].g.setAttribute('class',story&&story.at===k&&story.done?'hot':'');this.hot.replaceChildren();this.dots.replaceChildren();
  if(story?.route){const pts=path(P2,story.route,story.n).map(p=>p.map(v=>v.toFixed(1)).join());S(this.hot,'polyline',{points:pts.join(' '),class:'path'});const[x,y]=where(P2,story.route,story.n);if(!story.done)S(this.dots,'rect',{x:x-7,y:y-7,width:14,height:14,fill:'var(--al)'})}
  if(story?.done&&this.n[story.at]){const n=this.n[story.at],g=S(this.hot,'g',{class:'badge'}),w=84;S(g,'rect',{x:n.x+n.w-w,y:n.y-13,width:w,height:26});S(g,'text',{x:n.x+n.w-w/2,y:n.y+5,'text-anchor':'middle'},story.word)}
  for(const f of flows){const[x,y]=where(P2,f.route,f.n);if(f.n>0)S(this.dots,'rect',{x:x-5,y:y-5,width:10,height:10,fill:f.bad?'var(--al)':'var(--flow)'})}}};
