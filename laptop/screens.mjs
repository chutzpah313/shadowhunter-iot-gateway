// Takes pictures with Chrome in the background.   node screens.mjs OUT_FOLDER dashboard | text FILE NAME "TITLE" ...
import { spawn } from 'node:child_process'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
const [out, mode, ...rest] = process.argv.slice(2), dir = fs.mkdtempSync(path.join(os.tmpdir(), 'shot-'));
const chrome = spawn('C:/Program Files/Google/Chrome/Application/chrome.exe', ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${dir}`, '--window-size=1936,1175', '--force-device-scale-factor=1.5', '--hide-scrollbars', 'about:blank']);
const url = await new Promise(r => chrome.stderr.on('data', d => { const m = /ws:\S+/.exec(d); if (m) r(m[0]) }));
const base = 'http://' + new URL(url).host, page = (await (await fetch(base + '/json')).json()).find(x => x.type === 'page');
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const wait = {}; ws.onmessage = e => { const d = JSON.parse(e.data); wait[d.id]?.(d.result) };
const send = (method, params = {}) => new Promise(r => { wait[++id] = r; ws.send(JSON.stringify({ id, method, params })) });
const sleep = ms => new Promise(r => setTimeout(r, ms)), js = async x => (await send('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true })).result?.value;
const shot = async (name, clip) => { const r = await send('Page.captureScreenshot', { format: 'png', ...(clip && { clip: { ...clip, scale: 1 }, captureBeyondViewport: true }) }); fs.writeFileSync(path.join(out, name + '.png'), Buffer.from(r.data, 'base64')); console.log(name) };
try {
  if (mode === 'dashboard') {
    await send('Page.navigate', { url: 'http://127.0.0.1:8091/' }); await sleep(6000);
    for (const [name, code] of rest.map(x => x.split('='))) { await js(code.replaceAll("'", '"')); await sleep(3500);
      if (await js('PANEL.state.demo')) throw Error('demo data is on'); await shot(name) }
  } else if (mode === 'scada') {      // rest: NAME "CODE" "CONDITION" ... the picture is taken when the condition is true
    await send('Emulation.setDeviceMetricsOverride', { width: 1920, height: 1080, deviceScaleFactor: 1.5, mobile: false }); await send('Page.navigate', { url: 'http://127.0.0.1:8095/' }); await sleep(5000); console.log('page open');
    for (let i = 0; i < rest.length; i += 3) { await js(rest[i + 1]); await sleep(/grafana|node-red/.test(rest[i + 1]) ? 9000 : 1500); const end = Date.now() + 100000;
      while (!(await js(rest[i + 2])) && Date.now() < end) await sleep(100);
      if (Date.now() >= end) console.log('timed out: ' + rest[i]);
      if (await js("document.querySelector('#mode').textContent") !== 'Live') throw Error('not live data'); await shot(rest[i]) }
  } else for (let i = 0; i < rest.length; i += 3) {
    const esc = s => s.replace(/[&<>]/g, c => `&#${c.charCodeAt(0)};`), text = fs.readFileSync(rest[i], 'utf8').trimEnd();
    const html = `<body style="margin:0;background:#161617;color:#e4e4e2;display:inline-block;padding:24px 28px"><div style="font:600 17px Segoe UI;margin-bottom:4px">${esc(rest[i + 2])}</div><div style="font:13px Segoe UI;color:#a5a5a0;margin-bottom:16px">Saved output: evidence/${path.basename(rest[i])}</div><pre style="font:14px/1.45 Consolas;margin:0">${esc(text)}</pre>`;
    await send('Page.navigate', { url: 'data:text/html;charset=utf-8;base64,' + Buffer.from(html).toString('base64') }); await sleep(500);
    const [width, height] = await js('[Math.ceil(document.body.getBoundingClientRect().width),Math.ceil(document.body.getBoundingClientRect().height)]');
    await shot(rest[i + 1], { x: 0, y: 0, width, height });
  }
} finally { ws.close(); chrome.kill(); await sleep(800); fs.rmSync(dir, { recursive: true, force: true, maxRetries: 5 }) }
