// Robi zrzuty ekranu do README z serwera demo (zmyslone dane). Wymaga Node.js 22+ i przegladarki Edge lub Chrome.
//   python tools/demo_server.py          (w drugim oknie)
//   node tools/screenshots.mjs           -> docs/screenshots/{en,pl}-*.jpg
// Przegladarke mozna wskazac zmienna BROWSER.
import {spawn} from 'node:child_process';
import {mkdirSync, mkdtempSync, writeFileSync, existsSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join, dirname} from 'node:path';
import {fileURLToPath} from 'node:url';

const OUT = join(dirname(fileURLToPath(import.meta.url)), '..', 'docs', 'screenshots');
const URL_ = process.env.DEMO_URL || 'http://127.0.0.1:8790/';
const BROWSER = process.env.BROWSER || ['C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  '/usr/bin/google-chrome', '/usr/bin/chromium', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'].find(existsSync);
if (!BROWSER) throw new Error('Nie znaleziono przegladarki: ustaw BROWSER');
mkdirSync(OUT, {recursive: true});
const port = 9336, sleep = ms => new Promise(r => setTimeout(r, ms));
const proc = spawn(BROWSER, ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${mkdtempSync(join(tmpdir(), 'mcshot-'))}`, '--no-first-run', 'about:blank']);
let target;
for (let i = 0; i < 40 && !target; i++) { await sleep(500); try { target = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page'); } catch {} }
const ws = new WebSocket(target.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map();
ws.onmessage = ev => { const m = JSON.parse(ev.data); if (m.id) { pend.get(m.id)?.(m); pend.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({id: i, method, params})); });
const js = async x => { const r = await send('Runtime.evaluate', {expression: x, returnByValue: true, awaitPromise: true}); if (r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception.description); return r.result.result.value; };
await send('Page.enable'); await send('Runtime.enable');
await send('Emulation.setEmulatedMedia', {features: [{name: 'prefers-color-scheme', value: 'dark'}]});

async function shot(name, {full = false, maxH = 1500, width = 1280, height = 760, mobile = false} = {}) {
  await send('Emulation.setDeviceMetricsOverride', {width, height, deviceScaleFactor: mobile ? 2 : 1, mobile});
  await sleep(500);
  let clip;
  if (full) { const h = Math.min(await js('document.documentElement.scrollHeight'), maxH); clip = {x: 0, y: 0, width, height: h, scale: 1}; }
  const r = await send('Page.captureScreenshot', {format: 'jpeg', quality: 80, ...(clip ? {clip, captureBeyondViewport: true} : {})});
  writeFileSync(join(OUT, name + '.jpg'), Buffer.from(r.result.data, 'base64'));
  console.log('zapisano', name);
}
const wait = async cond => { for (let i = 0; i < 40; i++) { if (await js(cond)) return; await sleep(250); } };

for (const lang of ['en', 'pl']) {
  await send('Page.navigate', {url: URL_}); await sleep(1500);
  await js(`localStorage.setItem('mc_lang','${lang}')`);
  await send('Page.navigate', {url: URL_}); await sleep(2500);
  await js(`state.sel='a';renderDevs()`);

  await js(`state.chan=1;state.dm=null;showTab('msg')`); await sleep(1200);
  await shot(`${lang}-messages-channel`);
  await js(`state.dm=state.contacts.length?null:null;api('dm_peers').then(p=>{state.dm=p[0].peer;state.dmName=p[0].name;showTab('msg')})`); await sleep(1500);
  await shot(`${lang}-messages-direct`);
  await js(`state.dm=null;showTab('con')`); await sleep(1500);
  await js(`(()=>{const s=document.querySelector('#csrc');s.value='only';s.dispatchEvent(new Event('input'))})()`); await sleep(1200);
  await shot(`${lang}-contacts`, {full: true, maxH: 900});
  await js(`(()=>{const s=document.querySelector('#csrc');s.value='';s.dispatchEvent(new Event('input'))})()`);
  await js(`localStorage.removeItem('mc_map')`);
  await js(`state.mapSel=state.contacts.find(c=>c.name==='Old-Tower-RPT').key;showTab('map')`); await sleep(2500);
  await js(`[...document.querySelectorAll('#mpanel button')].find(b=>/zapisaną trasę|stored path/i.test(b.textContent)).click()`); await sleep(1200);
  await js(`document.querySelector('#mfit').click()`); await sleep(500);
  await shot(`${lang}-map-offline`, {full: true, maxH: 1250});
  await js(`(()=>{const s=document.querySelector('#mbg');s.value='osm';s.dispatchEvent(new Event('change'))})()`); await sleep(6000);
  await shot(`${lang}-map-osm`, {full: true, maxH: 1250});
  await js(`localStorage.removeItem('mc_map')`);
  await js(`showTab('dev')`); await sleep(2500);
  await shot(`${lang}-devices`, {full: true, maxH: 1900});
  await js(`showTab('rpt')`); await sleep(2000);
  await js(`document.querySelector('#rstat').click()`); await wait(`document.querySelector('#rout').innerText.length>20`); await sleep(500);
  await shot(`${lang}-repeaters`, {full: true, maxH: 1650});
  await js(`$('#hmet').value='noise'; document.querySelector('#hmap').closest('.card').scrollIntoView()`); await sleep(800);
  await shot(`${lang}-interference`, {height: 520});
  await js(`window.scrollTo(0,0); localStorage.removeItem('mc_map'); showTab('map')`); await sleep(2000);
  await js(`$('#mnet').checked=true; $('#mnet').onchange({target:$('#mnet')})`); await wait(`document.querySelector('#mnetinfo').innerText.length>5`); await sleep(500);
  await js(`MAP.clearSel(); $('#mclr').click(); $('#mbg').value='off'; $('#mbg').onchange({target:$('#mbg')}); $('#mnetleaf').checked=false; $('#mnetleaf').onchange({target:$('#mnetleaf')}); $('#mnetrep').checked=false; $('#mnetrep').onchange({target:$('#mnetrep')})`); await sleep(500);
  await js(`document.querySelector('#mfit').click()`); await sleep(800);
  await shot(`${lang}-network-map`, {full: true, maxH: 1250});
  await js(`localStorage.removeItem('mc_map')`);
  await js(`window.scrollTo(0,0); showTab('topo')`); await wait(`document.querySelectorAll('#tsvg circle').length>5`); await sleep(800);
  await shot(`${lang}-topology`, {full: true, maxH: 900});
  await js(`state.chan=1;state.dm=null;showTab('msg')`); await sleep(1200);
  await js(`$('#sq').value='radio'; searchMsgs()`); await wait(`document.querySelectorAll('#sres .sr').length>0`); await sleep(500);
  await shot(`${lang}-search`, {full: true, maxH: 900});
  await js(`document.querySelector('#sres').hidden=true`);
  await js(`showTab('net')`); await sleep(2000);
  await js(`(()=>{const f=document.querySelector('#nfind');f.value='hill';f.dispatchEvent(new InputEvent('input'));document.querySelector('#ncount').value='3';document.querySelector('#nping').click()})()`);
  await wait(`document.querySelector('#nout').innerText.length>20`);
  await js(`(()=>{state.hops=[];const s=document.querySelector('#hopsel');const add=n=>{const o=[...s.options].find(o=>o.textContent.startsWith(n));s.value=o.value;document.querySelector('#hopadd').click()};add('Demo-Hill');add('Old-Tower');add('Demo-Hill');document.querySelector('#trace').click()})()`);
  await wait(`document.querySelector('#tout').innerText.length>20`); await sleep(500);
  await shot(`${lang}-paths-ping`, {full: true, maxH: 900});
  await js(`state.chan=1;state.dm=null;showTab('msg')`); await sleep(1200);
  await shot(`${lang}-mobile`, {width: 390, height: 780, mobile: true});
}
ws.close(); proc.kill(); process.exit(0);
