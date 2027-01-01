#!/usr/bin/env python3
"""Four failed sign-ins give no alert, five give one.   python3 test_alert_rule.py
1. runs the rule that is deployed in Node-RED on test events   2. makes real failures at the Mobius front door"""
import subprocess
import time

from cse import request

JS = r"""
const f=JSON.parse(require('fs').readFileSync('/data/flows.json')).find(n=>n.name==='rule-bruteforce');
const run=(times)=>{const s={};const context={get:k=>s[k],set:(k,v)=>{s[k]=v}};let now=0;const D={now:()=>now};
 const g=new Function('msg','context','Date',f.func);let a=[];
 times.forEach((t,i)=>{now=1e6+t*1000;const r=g({event:{type:'cse_origin_mismatch',source:'test'}},context,D);if(r)a.push('alert at failure '+(i+1)+': '+r.alert.rule)});return a.join('; ')||'no alert'};
console.log('4 failures in 40 s:      ',run([0,10,20,30]));
console.log('5 failures in 40 s:      ',run([0,10,20,30,40]));
console.log('5 failures over 80 s:    ',run([0,20,40,60,80]));
"""
now = lambda: time.strftime("%H:%M:%S", time.gmtime())
print("Alert rule check", time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()))
print("\n1. The rule deployed in Node-RED, run on test events")
print(subprocess.run(["docker", "exec", "lab7-nodered-1", "node", "-e", JS], capture_output=True, text=True, check=True).stdout.rstrip())
print("\n2. Real failures: dashboard certificate, but the request says it is the bridge")
for n in (4, 5):
    for i in range(n):
        status, rsc, _ = request("dashboard", "Cbridge", "GET", "/Mobius/sensor01/telemetry/la")
        print(f"{now()} UTC  failure {i + 1} of {n}: HTTP {status}", flush=True)
        time.sleep(1)
    if n == 4:
        print(f"{now()} UTC  waiting 70 s, so the four are forgotten", flush=True)
        time.sleep(70)
print("Expected in Grafana, RECENT ALERTS: one auth-bruteforce, at the fifth failure of the second group, none for the first.")
