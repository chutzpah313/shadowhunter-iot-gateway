/* Demo data. Makes the same kind of state as the gateway, only inside this page. Always labelled as demo data. */
const Demo={on:false,id:1,
 start(){const now=Date.now()/1000;this.s={delivered:0,blocked:0,stored:0,devices:{},alerts:[],log:[],at:{}};this.quiet=0;
  for(const[n,hw]of[['sensor01',true],['sensor02b',false]]){const d=this.s.devices[n]={online:true,hardware:hw,rssi:hw?-54:null,problem:null,fw:hw?1:null,points:[],points2:[],times:[],rates:[],last:now};
   for(let t=now-180;t<now;t+=5){this.read(n,t);d.rates.push([t,Math.min(2,d.rates.length+1)])}}
  this.s.delivered=72;this.s.stored=72;this.log('Demo data started')},
 noise(n,t){const k=n==='sensor01'?0:2;return[27.4+k*.9+Math.sin(t/47+k)*.5+Math.sin(t/13+k*2)*.18,58-k*3+Math.sin(t/61+k)*1.8]},
 read(n,t,temp){const d=this.s.devices[n],[a,b]=this.noise(n,t),r=x=>Math.round(x*10)/10,bad=temp!=null;d.last=t;d.times.push(t);d.points.push([t,bad?temp:r(a),r(b),bad]);
  if(!bad){d.temp=r(a);d.humidity=r(b);if(n==='sensor01'){d.temp2=r(a+.8);d.humidity2=Math.round(b-6);d.points2.push([t,d.temp2,d.humidity2])}}
  this.s.delivered++;if(!bad)this.s.stored++},
 log(text,tone=''){this.s.log.unshift({id:++this.id,at:Date.now()/1000,text,tone});this.s.log.length=Math.min(60,this.s.log.length)},
 alert(rule,title,source,detail,blocked,n=1){const now=Date.now()/1000,a=this.s.alerts.find(a=>a.rule===rule&&now-a.last<15);if(a){a.count+=n;a.last=now;return}
  this.s.alerts.unshift({id:++this.id,at:now,last:now,rule,title,source,detail,blocked,count:n});if(blocked)this.s.blocked+=n},
 fire(k){const T=(ms,f)=>setTimeout(()=>this.on&&f(),ms);({
  unknown:()=>{this.alert('no-certificate','Unknown client refused','gateway','The client had no certificate',true,3);this.log('Broker refused a client with no certificate','good')},
  stolen:()=>{this.alert('revoked-certificate','Bad certificate refused','gateway','The certificate is revoked or not from our CA',true);this.log('Broker refused the revoked sensor02','good')},
  topic:()=>{this.alert('topic-violation','Wrong topic blocked','sensor01','Tried to use campus/sensor02b/telemetry',true);this.log('sensor01 tried a topic it does not own','warn')},
  value:()=>{this.read('sensor01',Date.now()/1000,99.9);this.alert('impossible-value','Impossible reading','sensor01','99.9 °C is outside -10 to 60 °C',false);this.log('sensor01 sent 99.9 °C. Flagged as impossible','bad')},
  flood:()=>{for(let i=0;i<36;i++)T(i*130,()=>{this.read('sensor01',Date.now()/1000);const n=this.s.devices.sensor01.times.filter(t=>t>Date.now()/1000-10).length;if(n>10)this.alert('message-flood','Message flood','sensor01','More than 10 messages in 10 s. Normal is about 2',false)})},
  fakeapp:()=>{this.alert('fake-app-identity','Fake app identity blocked','dashboard','Certificate says dashboard, request says bridge',true);this.log('Mobius front door refused the fake bridge app','good')},
  rules:()=>{this.alert('access-rules-changed','Access rules changed','Mobius','The telemetry access rules were edited',false);this.log('Mobius reported a change to acp-telemetry','bad');T(3500,()=>this.log('Mobius access rules restored','good'))}})[k]()},
 state(){const now=Date.now()/1000,s=this.s;
  if(Math.floor(now)!==this.sec){this.sec=Math.floor(now);if(this.sec%5===0)this.read('sensor01',now);if(this.sec%5===2)this.read('sensor02b',now);
   for(const n in s.devices){const d=s.devices[n];d.times=d.times.filter(t=>now-t<=10);d.rate=d.times.length;d.rates.push([now,d.rate]);for(const k of['points','points2','rates'])d[k]=d[k].filter(p=>now-p[0]<=180)}}
  return{now,broker:true,platform:true,limit:10,window:10,delivered:s.delivered,blocked:s.blocked,stored:s.stored,attack:s.alerts.some(a=>now-a.last<12),devices:s.devices,alerts:s.alerts.slice(0,30),log:s.log}}};
