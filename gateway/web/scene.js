/* Live 3D view. Every moving message is a real one reported by the gateway. */
"use strict";
(()=>{
const COL={a:0,b:1,c:2,d:3,e:4,f:7,g:8,h:9,i:10,j:11};
const X=c=>COL[c]-5.5, Z=r=>r-15.5;

const WIRES=[
 {c:0xe0353b,n:'r',a:1,b:9,out:3.2,up:7.6,la:'+ in a1',lb:'3V3 in a9'},
 {c:0xf2c230,n:'y',a:2,b:12,out:4.6,up:8.6,la:'out in a2',lb:'4 in a12'},
 {c:0x0b0c0d,n:'k',a:3,b:30,out:7,up:9.6,la:'- in a3',lb:'GND in a30'},
 {c:0xf07a1f,n:'o',a:2,b:10,ca:'j',cb:'a',z:7,h:7.6,la:'+ in j2',lb:'3V3 in a10'},
 {c:0x2f9e58,n:'g',a:3,b:13,ca:'j',cb:'a',z:8.6,h:6.6,la:'S in j3',lb:'5 in a13'},
 {c:0x3478d4,n:'b',a:1,b:3,ca:'j',cb:'b',z:5.9,h:8.6,la:'- in j1',lb:'GND in b3'}];

/* The real board, both sensors and the six wires, already plugged in. */
function makeBoard(T,R){
 const S=new T.Group();
 const M=(color,rough=.7,metal=0)=>new T.MeshStandardMaterial({color,roughness:rough,metalness:metal});
 const m={cream:M(0xeeeae0),dark:M(0x17191b,.6),pcb:M(0x101214,.55),steel:M(0xb9bdc0,.38,.45),gold:M(0xd6b25a,.4,.5),yellow:M(0xf0c419),
  white:M(0xf4f3ee,.6),hole:M(0x24231f,1),tan:M(0xc98f3a),mod:M(0x25292b)};
 const box=(p,mat,w,h,d,x,y,z,sh=true)=>{const o=new T.Mesh(new T.BoxGeometry(w,h,d),mat);o.position.set(x,y,z);o.castShadow=sh;o.receiveShadow=true;p.add(o);return o};
 const tex=(w,d,k,draw)=>{const c=document.createElement('canvas');c.width=w*k;c.height=d*k;const g=c.getContext('2d');g.scale(k,k);draw(g);
  const t=new T.CanvasTexture(c);t.encoding=T.sRGBEncoding;t.anisotropy=R.capabilities.getMaxAnisotropy();return t};
 const F=(g,s,w=500)=>g.font=`${w} ${s}px "IBM Plex Sans",Arial,sans-serif`;

 /* Breadboard: 30 rows, a to e and f to j, two rail pairs */
 const L=-5.3,W=21.8,TOP=-.9,D=32.8;
 const bbT=tex(W,D,56,g=>{
  g.fillStyle='#eeeae0';g.fillRect(0,0,W,D);g.translate(-L,-TOP);
  g.fillStyle='#d3cec1';g.fillRect(5,TOP,1,D);
  g.fillStyle='#c9c4b6';for(const x of[-1.65,12.55])g.fillRect(x,TOP,.05,D);
  g.textAlign='center';g.textBaseline='middle';g.fillStyle='#4d4b45';F(g,.72);
  for(const k in COL){g.fillText(k,COL[k],-.05);g.fillText(k,COL[k],31)}
  F(g,.62);for(let r=1;r<=30;r++){g.fillText(r,-.95,r);g.fillText(r,11.95,r)}
  for(const[x,c]of[[-4.6,'#d5333a'],[-2.05,'#2b62b8'],[13.2,'#d5333a'],[15.8,'#2b62b8']]){g.fillStyle=c;g.fillRect(x-.05,.9,.1,29.2);
   for(const z of[.1,30.9]){g.fillRect(x-.3,z-.05,.6,.1);if(c==='#d5333a')g.fillRect(x-.05,z-.3,.1,.6)}}
 });
 const bb=new T.Group();S.add(bb);
 const topM=new T.MeshStandardMaterial({map:bbT,roughness:.75});
 const bm=new T.Mesh(new T.BoxGeometry(W,3.3,D),[m.cream,m.cream,topM,m.cream,m.cream,m.cream]);
 bm.position.set(L+W/2-5.5,-1.65,TOP+D/2-15.5);bm.castShadow=bm.receiveShadow=true;bb.add(bm);
 const pts=[];for(let r=1;r<=30;r++)for(const k in COL)pts.push([COL[k],r]);
 for(const x of[-3.8,-2.8,14,15])for(let g=0;g<5;g++)for(let i=0;i<5;i++)pts.push([x,1.5+g*6+i]);
 const holes=new T.InstancedMesh(new T.PlaneGeometry(.4,.4),m.hole,pts.length),o4=new T.Object3D();o4.rotation.x=-Math.PI/2;
 pts.forEach(([x,z],i)=>{o4.position.set(x-5.5,.012,z-15.5);o4.updateMatrix();holes.setMatrixAt(i,o4.matrix)});holes.receiveShadow=true;bb.add(holes);

 /* ESP32 board. Origin: first left pin (3V3) at breadboard surface */
 const E=new T.Group();S.add(E);
 const LP='3V3 3V3 RST 4 5 6 7 15 16 17 18 8 3 46 9 10 11 12 13 14 5Vin GND'.split(' '),
       RP='GND TX RX 1 2 42 41 40 39 38 37 36 35 0 45 48 47 21 20 19 GND GND'.split(' ');
 const BW=11.1,BD=22.25,bx=-.55,bz=-.6,BY=1.62;
 const eT=tex(BW,BD,80,g=>{g.fillStyle='#101214';g.fillRect(0,0,BW,BD);g.translate(-bx,-bz);
  g.textBaseline='middle';g.fillStyle='#f3f3ee';
  const lab=(t,x,z,al)=>{F(g,t.length>3?.4:t.length>2?.46:.62,600);g.textAlign=al;g.fillText(t,x,z)};
  LP.forEach((t,i)=>lab(t,.36,i,'left'));RP.forEach((t,i)=>lab(t,9.64,i,'right'));
  F(g,.46,600);g.textAlign='center';g.fillText('RST',8.45,7.5);g.fillText('BOOT',7.2,11.75);g.fillText('RGB',4.95,13.6);
  g.strokeStyle='#e8e8e2';g.lineWidth=.06;g.strokeRect(2.1,7.7,2.1,1.2);g.strokeRect(2.1,11.95,2.1,1.2);
 });
 const em=new T.Mesh(new T.BoxGeometry(BW,.62,BD),[m.pcb,m.pcb,new T.MeshStandardMaterial({map:eT,roughness:.5}),m.pcb,m.pcb,m.pcb]);
 em.position.set(bx+BW/2,BY-.31,bz+BD/2);em.castShadow=em.receiveShadow=true;E.add(em);
 const pin=new T.InstancedMesh(new T.BoxGeometry(.25,3.6,.25),m.gold,44),sol=new T.InstancedMesh(new T.SphereGeometry(.3,12,8),m.steel,44),
       blk=new T.InstancedMesh(new T.BoxGeometry(.98,1,.94),m.yellow,44),o3=new T.Object3D();
 for(let i=0;i<44;i++){const x=i<22?0:10,z=i%22;
  o3.scale.set(1,1,1);o3.position.set(x,-.7,z);o3.updateMatrix();pin.setMatrixAt(i,o3.matrix);
  o3.position.set(x,.5,z);o3.updateMatrix();blk.setMatrixAt(i,o3.matrix);
  o3.position.set(x,BY,z);o3.scale.set(1,.8,1);o3.updateMatrix();sol.setMatrixAt(i,o3.matrix)}
 for(const q of[pin,sol,blk]){q.castShadow=true;q.receiveShadow=true;E.add(q)}
 box(E,m.mod,7,.3,9.55,4.75,BY+.15,1.65);                       /* radio module and antenna */
 const shT=tex(6.4,6.7,100,g=>{g.fillStyle='#c3c6c8';g.fillRect(0,0,6.4,6.7);g.fillStyle='#5b6063';g.textAlign='center';
  F(g,.85,600);g.fillText('S3-N16R8',3.2,2.9);F(g,.58,600);g.fillText('WiFi+BT MODEL',3.2,4.05);F(g,.42);g.fillText('ISM 2.4GHz 802.11 b/g/n',3.2,5.6);F(g,.7,600);g.fillText('WiFi',1.5,1.4)});
 const sh=new T.Mesh(new T.BoxGeometry(6.4,.9,6.7),[m.steel,m.steel,new T.MeshStandardMaterial({map:shT,roughness:.4,metalness:.25}),m.steel,m.steel,m.steel]);
 sh.position.set(4.75,BY+.72,2.7);sh.castShadow=true;E.add(sh);
 const y0=BY+.32;for(const[x,z,w,d]of[[1.8,-1.9,.09,1.7],[2.35,-2.7,1.1,.09],[2.9,-2.2,.09,1],[3.45,-1.75,1.1,.09],[4,-2.2,.09,1],[4.55,-2.7,1.1,.09],[5.1,-2.2,.09,1],[5.65,-1.75,1.1,.09],[6.2,-2.2,.09,1],[6.7,-2.7,1,.09],[7.2,-1.9,.09,1.7]])box(E,m.gold,w,.03,d,x,y0,z,false);
 box(E,m.tan,1.5,.6,.8,3.15,BY+.3,8.3);box(E,m.tan,1.5,.6,.8,3.15,BY+.3,12.55);
 box(E,m.dark,1.4,.65,2.6,3.2,BY+.33,10.4);box(E,m.steel,.9,.15,1.2,4.4,BY+.1,10.4);for(const z of[9.5,10.4,11.3])box(E,m.steel,.8,.15,.4,2.2,BY+.1,z);
 for(const z of[8.35,10.35]){box(E,m.steel,1.5,.55,1.1,7,BY+.28,z);const b=new T.Mesh(new T.CylinderGeometry(.34,.34,.35,24),m.dark);b.position.set(7,BY+.7,z);E.add(b)}
 box(E,m.white,2,.6,2,3.1,BY+.3,14.5);const led=new T.Mesh(new T.CylinderGeometry(.75,.75,.04,32),M(0xd9d6c4,.3));led.position.set(3.1,BY+.62,14.5);E.add(led);
 for(const x of[6.3,7.35,8.4])box(E,m.white,.45,.25,.85,x,BY+.13,13.65);
 box(E,m.dark,2.1,.4,2.1,7.2,BY+.2,16.4);for(const x of[2.2,3.2,4.2])box(E,m.dark,.75,.45,1.4,x,BY+.23,16.8);
 const usb=x=>{const s=new T.Shape(),w=1.76,h=.62,r=.6;s.moveTo(-w+r,-h);s.lineTo(w-r,-h);s.absarc(w-r,0,h,-Math.PI/2,Math.PI/2);s.lineTo(-w+r,h);s.absarc(-w+r,0,h,Math.PI/2,Math.PI*1.5);
  const g=new T.Group(),a=new T.Mesh(new T.ExtrudeGeometry(s,{depth:3.6,bevelEnabled:false,curveSegments:16}),m.steel);a.castShadow=true;g.add(a);
  const i=new T.Mesh(new T.ShapeGeometry(s,16),m.hole);i.scale.set(.88,.76,1);i.position.z=3.61;g.add(i);box(g,m.dark,2.3,.22,.06,0,0,3.63,false);
  g.position.set(x,BY+.63,18.5);E.add(g)};usb(2.85);usb(7.65);

 /* White DHT22 module. Origin: middle pin (out) at breadboard surface, grille faces -x */
 const N=new T.Group();S.add(N);
 const nT=tex(4.8,12,90,g=>{g.fillStyle='#101214';g.fillRect(0,0,4.8,12);g.fillStyle='#f3f3ee';g.textAlign='center';g.textBaseline='middle';
  F(g,.8,600);g.fillText('+',1.4,10.55);g.fillText('-',3.4,10.55);F(g,.66,600);g.fillText('out',2.4,10.5);
  g.fillStyle='#c9a85a';g.beginPath();g.arc(2.4,9.1,.85,0,7);g.fill();g.fillStyle='#4b555d';g.beginPath();g.arc(2.4,9.1,.55,0,7);g.fill();
  g.strokeStyle='#e8e8e2';g.lineWidth=.06;g.strokeRect(.9,11.05,3,.9)});
 const pm=new T.Mesh(new T.BoxGeometry(.6,12,4.8),[m.pcb,new T.MeshStandardMaterial({map:nT,roughness:.5}),m.pcb,m.pcb,m.pcb,m.pcb]);
 pm.position.set(.75,6.4,0);pm.castShadow=pm.receiveShadow=true;N.add(pm);
 for(const z of[-1,0,1]){box(N,m.gold,.25,3.6,.25,0,-.8,z);box(N,m.gold,.5,.25,.25,.2,.95,z,false);box(N,m.dark,.5,.75,.95,.2,.95,z)}
 const bz2=.35,face=new T.Shape();face.moveTo(-3,0);face.lineTo(3,0);face.lineTo(3,7.9);face.lineTo(-3,7.9);face.closePath();
 const cut=(x,y,w,h)=>{const p=new T.Path();p.moveTo(x-w/2,y-h/2);p.lineTo(x-w/2,y+h/2);p.lineTo(x+w/2,y+h/2);p.lineTo(x+w/2,y-h/2);p.closePath();face.holes.push(p)};
 for(let r=0;r<5;r++){const y=2.35+r;for(const x of[-1.05,0,1.05])cut(x,y,.4,.34);for(const x of[-2.2,2.2])cut(x,y,.75,.36)}
 const body=new T.Group();
 const fr=new T.Mesh(new T.ExtrudeGeometry(face,{depth:.5,bevelEnabled:true,bevelSize:.06,bevelThickness:.06,bevelSegments:2}),m.white);fr.position.z=2.3;fr.castShadow=fr.receiveShadow=true;body.add(fr);
 box(body,m.hole,5.6,7.4,.1,0,3.95,1.9,false);box(body,m.white,6,7.9,1.9,0,3.95,.95);
 const tab=new T.Shape();tab.moveTo(-3,7.9);tab.lineTo(3,7.9);tab.lineTo(2,9.3);tab.lineTo(-2,9.3);tab.closePath();const th=new T.Path();th.absarc(0,8.5,.45,0,7);tab.holes.push(th);
 const tb=new T.Mesh(new T.ExtrudeGeometry(tab,{depth:.6,bevelEnabled:false}),m.white);tb.castShadow=true;body.add(tb);
 body.rotation.y=-Math.PI/2;body.position.set(.42,4.9,bz2);N.add(body);

 /* Blue DHT11 module. Origin: middle pin (+) at breadboard surface, grille faces +x, S towards the ESP32 */
 const B=new T.Group();S.add(B);const blue=M(0x2f9fc0,.6);
 const bT=tex(6.2,7.3,90,g=>{g.fillStyle='#101214';g.fillRect(0,0,6.2,7.3);g.fillStyle='#f3f3ee';g.textAlign='center';g.textBaseline='middle';
  F(g,.85,600);g.fillText('S',1.1,6.5);g.fillText('-',5,6.2);g.strokeStyle='#e8e8e2';g.lineWidth=.06;g.strokeRect(1.2,4.5,3.8,1)});
 const bp=new T.Mesh(new T.BoxGeometry(.6,7.3,6.2),[new T.MeshStandardMaterial({map:bT,roughness:.5}),m.pcb,m.pcb,m.pcb,m.pcb,m.pcb]);
 bp.position.set(-.75,4.05,-.4);bp.castShadow=bp.receiveShadow=true;B.add(bp);
 for(const z of[-1,0,1]){box(B,m.gold,.25,3.6,.25,0,-.8,z);box(B,m.gold,.5,.25,.25,-.2,.95,z,false);box(B,m.dark,.5,.75,.95,-.2,.95,z)}
 {const f=new T.Shape();f.moveTo(-2.5,0);f.lineTo(2.5,0);f.lineTo(2.5,6.4);f.lineTo(-2.5,6.4);f.closePath();
  const c=(x,y,w,h)=>{const p=new T.Path();p.moveTo(x-w/2,y-h/2);p.lineTo(x-w/2,y+h/2);p.lineTo(x+w/2,y+h/2);p.lineTo(x+w/2,y-h/2);p.closePath();f.holes.push(p)};
  for(let i=0;i<5;i++)for(const x of[-.95,0,.95])c(x,1.05+i*1.05,.4,.4);for(const y of[1.05,3.15,4.2])for(const x of[-2,2])c(x,y,.7,.36);
  const b=new T.Group(),q=new T.Mesh(new T.ExtrudeGeometry(f,{depth:.5,bevelEnabled:true,bevelSize:.06,bevelThickness:.06,bevelSegments:2}),blue);q.position.z=1.55;q.castShadow=q.receiveShadow=true;b.add(q);
  box(b,m.hole,4.7,6,.1,0,3.2,1.2,false);box(b,blue,5,6.4,1.2,0,3.2,.6);b.rotation.y=Math.PI/2;b.position.set(-.45,3.25,-.1);B.add(b)}

 /* Jumper wires and the breadboard rows they join */
 const wires=WIRES.map(w=>{
  const g=new T.Group();S.add(g);const ca=w.ca||'a',cb=w.cb||'a',x=X(ca),xb=X(cb);
  const ends=[[w.a,x],[w.b,xb]].map(([r,x])=>{const e=new T.Group();box(e,m.dark,.88,4.6,.88,0,2.35,0);box(e,m.steel,.25,2.4,.25,0,-1.1,0,false);e.position.set(x,0,Z(r));g.add(e);return e});
  const za=Z(w.a),zb=Z(w.b),h=w.b-w.a,q=Math.min(3,h*.25);
  const cv=new T.CatmullRomCurve3((w.z?[[x,4.6,za],[x+.2,6,za],[x+1.1,w.h,za+1.2],[x+.6,w.h,Z(w.z)-.8],[x-1.4,w.h,Z(w.z)],[xb+1,w.h,Z(w.z)],[xb-.9,w.h,(Z(w.z)+zb)/2],[xb-.3,6,zb],[xb,4.6,zb]]:[[x,4.6,za],[x-.25,6,za],[x-w.out*.6,w.up-.5,za+q*.5],[x-w.out,w.up,za+q*1.6],[x-w.out,w.up,zb-q*1.6],[x-w.out*.6,w.up-.5,zb-q*.5],[x-.25,6,zb],[x,4.6,zb]]).map(p=>new T.Vector3(...p)),false,'centripetal');
  const tm=M(w.c,.45),tg=new T.TubeGeometry(cv,120,.27,12);const tube=new T.Mesh(tg,tm);tube.castShadow=true;g.add(tube);
  return g;
 });
 E.position.set(X('b'),0,Z(9));N.position.set(X('e'),0,Z(2));B.position.set(X('f'),0,Z(2));
 led.material=new T.MeshBasicMaterial({color:0x4a5259});
 return{group:S,led:led.material};
}

const GOOD=0x58c28a,BAD=0xf0606b,WARN=0xe5b04a,IDLE=0x3d454b,BLUE=0x7db7f0;

function build(stage,open){
 const T=THREE,still=matchMedia('(prefers-reduced-motion:reduce)').matches;
 const R=new T.WebGLRenderer({antialias:true});
 R.setPixelRatio(Math.min(devicePixelRatio,2));R.outputEncoding=T.sRGBEncoding;
 R.shadowMap.enabled=true;R.shadowMap.type=T.PCFSoftShadowMap;R.shadowMap.autoUpdate=false;R.shadowMap.needsUpdate=true;
 stage.prepend(R.domElement);
 const S=new T.Scene();const L3=c=>new T.Color(c).convertSRGBToLinear();S.background=L3(0x15181a);S.fog=new T.Fog(S.background,150,300);
 const cam=new T.PerspectiveCamera(32,1,1,500),ctl=new T.OrbitControls(cam,R.domElement);
 ctl.maxPolarAngle=1.5;ctl.minDistance=25;ctl.maxDistance=260;
 S.add(new T.HemisphereLight(0xffffff,0x3a4248,.6));
 const sun=new T.DirectionalLight(0xffffff,.75);sun.position.set(-30,70,30);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);
 Object.assign(sun.shadow.camera,{left:-70,right:70,top:50,bottom:-50,near:5,far:180});sun.shadow.bias=-.0006;sun.shadow.normalBias=.05;S.add(sun);
 const floor=new T.Mesh(new T.PlaneGeometry(700,700),new T.MeshStandardMaterial({color:L3(0x2a3035),roughness:.95}));floor.rotation.x=-Math.PI/2;floor.receiveShadow=true;S.add(floor);

 const M=(c,r=.6,k=0)=>new T.MeshStandardMaterial({color:L3(c),roughness:r,metalness:k});
 const dark=M(0x4a545c,.5,.2),black=M(0x14171a,.5),steel=M(0x8f979d,.4,.4);
 const box=(p,mat,w,h,d,x,y,z)=>{const o=new T.Mesh(new T.BoxGeometry(w,h,d),mat);o.position.set(x,y,z);o.castShadow=o.receiveShadow=true;p.add(o);return o};
 const group=(x,z,turn=0)=>{const g=new T.Group();g.position.set(x,0,z);g.rotation.y=turn;S.add(g);return g};
 const paint=(m,c)=>m.color.setHex(c).convertSRGBToLinear(),glow=c=>new T.MeshBasicMaterial({color:L3(c)});

 const board=makeBoard(T,R);board.group.scale.setScalar(.8);board.group.position.set(-36,2.75,1);board.group.rotation.y=.35;S.add(board.group);

 /* Second node. It is simulated, so it is drawn as a plain see-through box and says so. */
 const sm=group(-17,-30,.2),ghost=new T.MeshStandardMaterial({color:L3(0x7db7f0),transparent:true,opacity:.45,roughness:.4});box(sm,ghost,7,3,9,0,1.6,0);box(sm,ghost,3,5,3,0,5.5,-1.5);const simM=glow(IDLE);const dot=box(sm,simM,.9,.3,.9,0,3.3,2.6);dot.castShadow=false;

 /* Gateway: a small server with a ring that marks the certificate check */
 const gw=group(0,0);box(gw,dark,11,15,10,0,7.5,0);
 const lamps=[];for(let i=0;i<4;i++){box(gw,black,9.6,2.6,.3,0,2.4+i*3.4,5.05);const l=box(gw,glow(GOOD),.7,.7,.2,-3.9,2.4+i*3.4,5.25);l.castShadow=false;lamps.push(l.material);for(let k=0;k<4;k++)box(gw,steel,.9,.25,.15,1+k*1.1,2.4+i*3.4,5.25)}
 const ring=new T.Mesh(new T.TorusGeometry(11.5,.28,12,90),glow(GOOD));ring.rotation.x=Math.PI/2;ring.position.y=.35;gw.add(ring);

 /* Mobius: a stack of storage discs */
 const mo=group(31,-17),discs=[];
 for(let i=0;i<4;i++){const c=new T.Mesh(new T.CylinderGeometry(5.6,5.6,2.6,48),M(0x2f7f86,.45,.15));c.position.y=1.4+i*3.1;c.castShadow=c.receiveShadow=true;mo.add(c);
  const e=new T.Mesh(new T.TorusGeometry(5.65,.12,8,64),glow(IDLE));e.rotation.x=Math.PI/2;e.position.y=2.7+i*3.1;mo.add(e);discs.push(e.material)}

 /* Screens with a drawing on them */
 const screen=(g,w,h,pw,ph)=>{const c=document.createElement('canvas');c.width=pw;c.height=ph;const t=new T.CanvasTexture(c);t.encoding=T.sRGBEncoding;
  box(g,black,w+1,h+1,.8,0,h/2+3,0);box(g,steel,1.6,3,.8,0,1.5,-.4);box(g,steel,w*.45,.5,4,0,.25,-.2);
  const m=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({map:t}));m.position.set(0,h/2+3,.42);g.add(m);return{ctx:c.getContext('2d'),w:pw,h:ph,tex:t}};
 const nr=group(25,13,-.15),nrS=screen(nr,15,9.4,600,376);
 const gf=group(49,1,-.4),gfS=screen(gf,17,10.6,680,424);

 function drawFlow(hot){const g=nrS.ctx;g.fillStyle='#1d2124';g.fillRect(0,0,600,376);g.strokeStyle='#2a3034';g.lineWidth=1;
  for(let i=0;i<600;i+=25){g.beginPath();g.moveTo(i,0);g.lineTo(i,376);g.stroke()}for(let i=0;i<376;i+=25){g.beginPath();g.moveTo(0,i);g.lineTo(600,i);g.stroke()}
  g.strokeStyle=hot?'#f0606b':'#8b949b';g.lineWidth=5;for(const y of[80,188,296]){g.beginPath();g.moveTo(180,188);g.bezierCurveTo(250,188,230,y,300,y);g.moveTo(430,y);g.bezierCurveTo(480,y,440,188,500,188);g.stroke()}
  const n=(x,y,w,c)=>{g.fillStyle=c;g.beginPath();g.rect(x,y-28,w,56);g.fill()};
  n(40,188,140,'#a34a4f');n(300,80,130,'#c08a3a');n(300,188,130,hot?'#f0606b':'#c08a3a');n(300,296,130,'#c08a3a');n(500,188,70,'#4c83b8');nrS.tex.needsUpdate=true}
 function drawPanel(points,now,hot){const g=gfS.ctx,W=680,H=424;g.fillStyle='#14171b';g.fillRect(0,0,W,H);g.fillStyle='#22272d';g.fillRect(16,16,W-32,250);g.fillRect(16,282,316,126);g.fillStyle=hot?'#7a2830':'#22272d';g.fillRect(348,282,316,126);
  g.strokeStyle='#343b42';g.lineWidth=2;for(let y=66;y<250;y+=50){g.beginPath();g.moveTo(30,y);g.lineTo(W-30,y);g.stroke()}
  const p=points.filter(q=>now-q[0]<180&&!q[3]);if(p.length>1){const v=p.map(q=>q[1]),lo=Math.min(...v)-1,hi=Math.max(...v)+1;g.strokeStyle='#f2a13c';g.lineWidth=5;g.lineJoin='round';g.beginPath();
   p.forEach((q,i)=>{const x=30+(q[0]-now+180)/180*(W-60),y=250-(q[1]-lo)/(hi-lo)*210;i?g.lineTo(x,y):g.moveTo(x,y)});g.stroke()}
  const l=points.at(-1);g.textAlign='center';g.textBaseline='middle';g.font='600 64px "Segoe UI",Arial';g.fillStyle='#eceeef';g.fillText(l?l[1].toFixed(1)+' °C':'No data',174,346);
  g.font='600 44px "Segoe UI",Arial';g.fillText(hot?'Alert':'Watching',506,346);gfS.tex.needsUpdate=true}

 /* Attacker: a laptop */
 const at=group(-8,30,Math.PI-.15);box(at,black,11,.6,7.5,0,.5,0);
 const lid=new T.Group();lid.position.set(0,.8,3.6);lid.rotation.x=.3;at.add(lid);box(lid,black,11,7.4,.4,0,3.7,0);
 const atM=glow(0x4a2429),face=new T.Mesh(new T.PlaneGeometry(10,6.4),atM);face.position.set(0,3.8,-.22);face.rotation.y=Math.PI;lid.add(face);

 /* Paths between them */
 const V=(x,y,z)=>new T.Vector3(x,y,z),arc=(a,b,h)=>new T.QuadraticBezierCurve3(a,V((a.x+b.x)/2,Math.max(a.y,b.y)+h,(a.z+b.z)/2),b);
 const P={sim:arc(V(-15,6,-27),V(-4,11,-5),5),esp:arc(V(-31,6,-3),V(-5.8,9,0),7),mobius:arc(V(5.8,10,-2),V(26,8,-14),6),flow:arc(V(5.8,8,3),V(18,8,12),5),graf:arc(V(32,9,12),V(42,9,4),4),
  attack:arc(V(-7,6,27),V(-2,8,6),5),attackMobius:arc(V(-2,6,28),V(26,8,-12),16)};
 const lines={};for(const k in P){const m=new T.MeshBasicMaterial({color:L3(IDLE),transparent:true,opacity:k.startsWith('attack')?0:.9});S.add(new T.Mesh(new T.TubeGeometry(P[k],60,.13,8),m));lines[k]=m}

 /* Messages */
 const ball=new T.SphereGeometry(.75,20,14),mats={good:glow(0x9be8bd),bad:glow(0xff6b76),blue:glow(BLUE)};let moving=[];
 function send(path,kind,o={}){if(still||moving.length>70)return;const m=new T.Mesh(ball,mats[kind]);m.visible=false;S.add(m);moving.push({m,c:P[path],t:-(o.wait||0),v:o.v||.75,stop:o.stop,then:o.then});wake()}

 /* Name labels. The ones that open something are buttons. */
 const tags=[];
 const tag=(name,x,y,z,act)=>{const e=document.createElement(act?'button':'div');e.className='tag3';const b=document.createElement('b'),s=document.createElement('span');b.textContent=name;e.append(b,s);if(act)e.onclick=()=>open(act);stage.append(e);
  const t={e,s,p:V(x,y,z),set(text,bad){if(s.textContent!==text)s.textContent=text;e.classList.toggle('bad',!!bad)}};tags.push(t);return t};
 const L={sim:tag('sensor02b, simulated',-17,12,-30),esp:tag('ESP32 and sensors',-38,22,-4),gw:tag('Gateway broker',0,19,0),mo:tag('Mobius platform',31,17,-17),nr:tag('Node-RED',25,16.5,13,'nodered'),gf:tag('Grafana',49,17.5,1,'grafana'),at:tag('Attacker',4,4,31)};
 const hits=[[nr,'nodered'],[gf,'grafana']],ray=new T.Raycaster();let down=null;
 const pick=e=>{const r=R.domElement.getBoundingClientRect();ray.setFromCamera({x:(e.clientX-r.left)/r.width*2-1,y:1-(e.clientY-r.top)/r.height*2},cam);const h=hits.find(([g])=>ray.intersectObject(g,true).length);return h&&h[1]};
 R.domElement.addEventListener('pointerdown',e=>{down=[e.clientX,e.clientY]});
 R.domElement.addEventListener('click',e=>{if(down&&Math.hypot(e.clientX-down[0],e.clientY-down[1])<6){const a=pick(e);if(a)open(a)}});
 R.domElement.addEventListener('pointermove',e=>{if(!e.buttons)R.domElement.style.cursor=pick(e)?'pointer':'grab'});

 /* Drawing happens only while something moves */
 let busy=false,last=0,seen=false,v3=V(0,0,0);
 function wake(){if(!busy&&seen){busy=true;last=performance.now();requestAnimationFrame(frame)}}
 function frame(t){const dt=Math.min(.05,(t-last)/1000);last=t;busy=false;if(!seen)return;
  const done=[];moving=moving.filter(q=>{q.t+=dt*(q.t<0?1:q.v);q.m.visible=q.t>=0;const k=Math.min(q.stop||1,Math.max(0,q.t));q.m.position.copy(q.c.getPoint(k));if(q.t>=(q.stop||1)){S.remove(q.m);if(q.then)done.push(q.then);return false}return true});
  done.forEach(f=>f());ctl.update();R.render(S,cam);
  const w=stage.clientWidth,h=stage.clientHeight;for(const g of tags){v3.copy(g.p).project(cam);g.e.style.visibility=v3.z<1?'visible':'hidden';const tw=g.e.offsetWidth,th=g.e.offsetHeight;
   g.e.style.transform=`translate(${Math.round(Math.max(6,Math.min(w-tw-6,(v3.x+1)/2*w-tw/2)))}px,${Math.round(Math.max(6,Math.min(h-th-6,(1-v3.y)/2*h-th/2)))}px)`}
  if(moving.length)wake()}
 ctl.addEventListener('change',wake);
 function home(){const at=V(5,3,3),half=Math.min(cam.fov*Math.PI/360,Math.atan(Math.tan(cam.fov*Math.PI/360)*cam.aspect));
  const need=Math.max(27/Math.tan(cam.fov*Math.PI/360),55/Math.tan(cam.fov*Math.PI/360)/cam.aspect);ctl.target.copy(at);cam.position.copy(V(-.12,.62,1).normalize().multiplyScalar(need*1.12)).add(at);ctl.update();wake()}
 new ResizeObserver(()=>{const w=stage.clientWidth,h=stage.clientHeight;if(!w||!h)return;R.setSize(w,h);const first=cam.userData.w!==w;cam.aspect=w/h;cam.updateProjectionMatrix();if(first){cam.userData.w=w;home()}wake()}).observe(stage);

 let prev=null;
 function update(s){
  const d=s.devices.sensor01,on=!!d&&d.online,count={};s.alerts.forEach(a=>count[a.rule]=a.count);
  const recent=new Set(s.alerts.filter(a=>s.now-a.last<12).map(a=>a.rule)),has=(...r)=>r.some(x=>recent.has(x));
  const attacker=has('no-certificate','revoked-certificate','tls-failure','ssh-guessing'),platform=has('fake-app-identity','platform-denied','platform-no-certificate','access-rules-changed'),own=has('impossible-value','topic-violation','message-flood','sensor-mismatch','bad-update');
  const sim=s.devices.sensor02b,simOn=!!sim&&sim.online,simNew=!!(prev&&sim&&prev.simLast&&sim.last!==prev.simLast);
  if(prev){
   if(simNew)send('sim','good',{then:()=>send('flow','blue',{v:1.4})});
   const more=(...r)=>r.reduce((n,x)=>n+Math.max(0,(count[x]||0)-(prev.count[x]||0)),0);
   const badOwn=more('impossible-value'),fresh=Math.min(14,Math.max(0,s.delivered-prev.delivered-(simNew?1:0))),kept=Math.min(4,Math.max(0,s.stored-prev.stored));
   for(let i=0;i<fresh;i++){const bad=i<badOwn||has('message-flood');send('esp',bad?'bad':'good',{wait:i*.07,then:()=>{if(i<3)send('flow',bad?'bad':'blue',{v:1.4,then:()=>send('graf',bad?'bad':'blue',{v:1.8})})}})}
   for(let i=0;i<kept;i++)send('mobius','good',{wait:1.35+i*.1});
   for(let i=0;i<Math.min(5,more('topic-violation'));i++)send('esp','bad',{wait:i*.15,stop:.86});
   for(let i=0;i<Math.min(5,more('no-certificate','revoked-certificate','tls-failure','ssh-guessing'));i++)send('attack','bad',{wait:i*.2,stop:.72});
   for(let i=0;i<Math.min(5,more('fake-app-identity','platform-denied','platform-no-certificate','access-rules-changed'));i++)send('attackMobius','bad',{wait:i*.2,v:.6,stop:.86});
  }
  prev={count,delivered:s.delivered,stored:s.stored,simLast:sim&&sim.last};
  paint(simM,simOn?GOOD:IDLE);paint(lines.sim,simOn?GOOD:IDLE);L.sim.set(simOn&&sim.temp!=null?`${sim.temp.toFixed(1)} °C, ${sim.humidity.toFixed(1)} %`:'Offline');
  paint(board.led,!on?BLUE:own?BAD:GOOD);
  lamps.forEach(l=>paint(l,!s.broker?IDLE:GOOD));paint(ring.material,attacker||has('topic-violation')?BAD:s.broker?GOOD:IDLE);
  discs.forEach(x=>paint(x,platform?BAD:s.platform?GOOD:IDLE));paint(atM,attacker||platform?BAD:0x4a2429);
  paint(lines.esp,on?(own?BAD:GOOD):IDLE);paint(lines.mobius,s.platform?GOOD:IDLE);paint(lines.flow,s.broker?BLUE:IDLE);paint(lines.graf,s.broker?BLUE:IDLE);
  paint(lines.attack,BAD);lines.attack.opacity=attacker?.9:0;paint(lines.attackMobius,BAD);lines.attackMobius.opacity=platform?.9:0;
  L.esp.set(!on?'Offline':`${d.temp.toFixed(1)} °C, ${d.humidity.toFixed(1)} %`,own);
  L.gw.set(attacker?'Attacker refused':has('topic-violation')?'Topic blocked':s.broker?'Certificates checked':'Offline',attacker||has('topic-violation'));
  L.mo.set(has('access-rules-changed')?'Access rules changed':platform?'Request refused':`${s.stored} readings stored`,platform);
  L.nr.set('Tap to open');L.gf.set('Tap to open');L.at.set(attacker||platform?'Active':'Quiet',attacker||platform);
  drawFlow(recent.size>0);drawPanel(d?d.points:[],s.now,recent.size>0);wake()}
 return{update,home,show(v){seen=v;if(v)wake();else{moving.forEach(q=>S.remove(q.m));moving=[]}}};
}
window.liveScene=build;
})();
