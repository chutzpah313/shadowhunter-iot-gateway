/* The real board: YD-ESP32-23, both sensors, breadboard and wires. Model from our own wiring guide. */
function buildBoard(S,R){
 const T=THREE,COL={a:0,b:1,c:2,d:3,e:4,f:7,g:8,h:9,i:10,j:11},X=c=>COL[c]-5.5,Z=r=>r-15.5;
 const M=(color,rough=.7,metal=0)=>new T.MeshStandardMaterial({color,roughness:rough,metalness:metal});
const WIRES=[
 {c:0xe0353b,n:'r',a:1,b:9,out:3.2,up:7.6,la:'+ in a1',lb:'3V3 in a9'},
 {c:0xf2c230,n:'y',a:2,b:12,out:4.6,up:8.6,la:'out in a2',lb:'4 in a12'},
 {c:0x0b0c0d,n:'k',a:3,b:30,out:7,up:9.6,la:'- in a3',lb:'GND in a30'},
 {c:0xf07a1f,n:'o',a:2,b:10,ca:'j',cb:'a',z:7,h:7.6,la:'+ in j2',lb:'3V3 in a10'},
 {c:0x2f9e58,n:'g',a:3,b:13,ca:'j',cb:'a',z:8.6,h:6.6,la:'S in j3',lb:'5 in a13'},
 {c:0x3478d4,n:'b',a:1,b:3,ca:'j',cb:'b',z:5.9,h:8.6,la:'- in j1',lb:'GND in b3'}];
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
  const strips=[[w.a,ca],[w.b,cb]].map(([r,k])=>{const s=new T.Mesh(new T.PlaneGeometry(4.9,.86),new T.MeshBasicMaterial({color:w.n==='k'?0x3f474d:w.c,transparent:true,opacity:.6}));
   s.rotation.x=-Math.PI/2;s.position.set(X(k==='j'?'h':'c'),.008,Z(r));s.renderOrder=1;S.add(s);return s});
  return{g,ends,tube,strips,total:tg.index.count};
 });

 /* USB cable for the last step */
 const U=new T.Group();S.add(U);box(U,m.dark,4.4,2.3,7,0,0,4.2);box(U,m.steel,3.1,.8,1.4,0,0,.1);
 {const c=new T.CatmullRomCurve3([[0,0,7.5],[0,0,11],[1,-2.5,16],[6,-4.6,22],[16,-4.6,27],[60,-4.6,30]].map(p=>new T.Vector3(...p)));const t=new T.Mesh(new T.TubeGeometry(c,90,.62,14),m.dark);t.castShadow=true;U.add(t)}

 for(const w of wires)w.strips.forEach(s=>s.visible=false);
 E.position.set(X('b'),0,Z(9));N.position.set(X('e'),0,Z(2));B.position.set(X('f'),0,Z(2));
 U.position.set(X('b')+7.65,BY+.63,Z(9)+22.1);
 return{led,ledAt:new T.Vector3(X('b')+3.1,BY+1,Z(9)+14.5)};
}
