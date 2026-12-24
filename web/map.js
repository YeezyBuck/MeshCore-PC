// Mapa kontaktów: własny, lekki renderer (projekcja Web Mercator, canvas), bez bibliotek.
// Tryb offline rysuje siatkę, skalę i okręgi odległości; opcjonalnie tło z kafelków (OpenStreetMap, OpenTopoMap, CARTO).
// Kafelki pobiera przeglądarka, więc dopiero po włączeniu tła serwer kafelków widzi adres IP i oglądany obszar.
// adres z sieci prywatnej (ten komputer, serwer w LAN): Referer 'origin' jest bezpieczny i OSM go wymaga; publiczny adres tunelu nie jest wysylany
const privateHost = /^(localhost|127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|\[?::1\]?$|.+\.(local|home\.arpa|lan)$)/i.test(location.hostname);
const MAP = (() => {
  const COLOR = {1: '#58a6ff', 2: '#3fb950', 3: '#d29922', 4: '#bc8cff'};
  const BG = {
    osm: {url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', max: 19, attr: '© OpenStreetMap contributors', link: 'https://www.openstreetmap.org/copyright'},
    topo: {url: 'https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png', sub: 'abc', max: 17, attr: '© OpenStreetMap contributors, SRTM | © OpenTopoMap (CC-BY-SA)', link: 'https://opentopomap.org/about'},
    dark: {url: 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}.png', sub: 'abcd', max: 20, attr: '© OpenStreetMap contributors © CARTO', link: 'https://carto.com/attributions', native: 'dark'},
  };
  const PL_MAP = 'https://mapa.meshcorepolska.org/';
  const dark = () => { const t = document.documentElement.dataset.theme || 'dark'; return t === 'dark' || (t === 'auto' && !!window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches); };
  const saved = (() => { try { return JSON.parse(localStorage.getItem('mc_map') || '{}'); } catch (e) { return {}; } })();
  const S = Object.assign({lat: 52, lon: 19, z: 6}, saved.view || {});
  const opt = Object.assign({types: {1: true, 2: true, 3: true, 4: true}, age: 0, src: '', fav: false, chat: false, q: '', bg: 'off', dim: dark(), cov: false, covdev: 'all', covper: 7, covmode: 'now', net: false, nethrs: 24, netmin: 5, netrep: true, netleaf: true, netsnr: -99, anim: !(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches)}, saved, {view: undefined});
  if (!BG[opt.bg]) opt.bg = 'off';
  let cv, g, W = 0, H = 0, dpr = 1, items = [], hover = null, sel = null, route = null, raf = 0, ready = false, hadView = !!saved.view, dragged = false;
  const tiles = new Map();
  // ---------------------------------------------------------------- zasięg odbioru
  const cov = {rows: new Map(), before: new Map(), lost: [], nopos: [], ignored: [], sources: [], mark: null, stats: null};
  const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const snrColor = v => { const tt = Math.max(0, Math.min(1, (v + 10) / 22)), [a, b, u] = tt < .5 ? [hex('#f0605a'), hex('#d29922'), tt * 2] : [hex('#d29922'), hex('#3fb950'), (tt - .5) * 2];
    return 'rgb(' + a.map((x, i) => Math.round(x + (b[i] - x) * u)).join(',') + ')'; };
  const covOn = () => opt.cov && cov.stats;
  async function loadCov() {
    if (!opt.cov) return;
    const dev = opt.covdev || 'all', per = +opt.covper || 7, t1 = Date.now() / 1000;
    const q = w => api('coverage', {device: dev, from: w[0], to: w[1]});
    let nowW = [t1 - per * 86400, t1], befW = null;
    const r0 = await api('coverage', {device: dev, from: t1 - 60, to: t1}); cov.mark = r0.mark; cov.sources = r0.sources || [];
    if (opt.covmode !== 'now' && !cov.mark) { opt.covmode = 'now'; }
    if (opt.covmode === 'before') nowW = [cov.mark - per * 86400, cov.mark];
    if (opt.covmode === 'diff') { nowW = [cov.mark, t1]; befW = [cov.mark - (t1 - cov.mark), cov.mark]; }
    const r = await q(nowW); cov.rows = new Map(r.nodes.map(n => [n.key, n])); cov.nopos = r.nopos; cov.ignored = r.ignored || []; cov.origin = r.origin || null;
    cov.before = new Map(); cov.lost = [];
    if (befW) { const b = await q(befW); cov.before = new Map(b.nodes.map(n => [n.key, n])); cov.lost = b.nodes.filter(n => !cov.rows.has(n.key)); }
    const far = r.nodes.reduce((m, n) => Math.max(m, n.dist || 0), 0), avg = r.nodes.length ? r.nodes.reduce((a, n) => a + n.snr_best, 0) / r.nodes.length : null;
    cov.stats = {n: r.nodes.length, far, avg, nopos: r.nopos.length};
    covUi(); redraw();
  }
  function covUi() {
    $('#mcovbox').hidden = !opt.cov;
    [['now', 'mcovnow'], ['before', 'mcovbefore'], ['diff', 'mcovdiff']].forEach(([m, id]) => { $('#' + id).classList.toggle('cur', opt.covmode === m); $('#' + id).disabled = m !== 'now' && !cov.mark; });
    $('#mcovper').value = String(opt.covper);
    const s = cov.stats, d = $('#mcovdev'), cur = opt.covdev || 'all';
    const devs = cov.sources.filter(x => x.kind === 'dev'), rpts = cov.sources.filter(x => x.kind === 'rpt');
    d.innerHTML = ''; d.append(el('option', {value: 'all', textContent: t('wszystkie moje radia')}));
    devs.forEach(x => d.append(el('option', {value: x.id, textContent: t('radio: {name}', {name: x.name})})));
    rpts.forEach(x => d.append(el('option', {value: x.id, textContent: t('sąsiedzi repeatera: {name}', {name: x.name})})));
    d.value = [...d.options].some(o => o.value === cur) ? cur : 'all';
    const nm = cov.nopos.map(n => n.name).join(', ');
    $('#mcovinfo').textContent = !s ? '' : [t('słychać: {n}', {n: s.n}), t('najdalej: {km} km', {km: s.far.toFixed(1)}), s.avg != null ? t('średni SNR: {db} dB', {db: s.avg.toFixed(1)}) : '',
      s.nopos ? t('bez pozycji: {n}', {n: s.nopos}) : '', cov.mark ? t('znacznik: {d}', {d: new Date(cov.mark * 1000).toLocaleDateString(I18N.locale())}) : t('brak znacznika zmiany')].filter(Boolean).join(' · ');
    $('#mcovinfo').title = nm ? t('Słyszane, ale bez znanej pozycji: {list}', {list: nm}) : '';
    $('#mcovign').hidden = !cov.ignored.length; $('#mcovign').textContent = t('Wykluczone ({n})', {n: cov.ignored.length});
  }
  function drawCoverage(css, ink) {
    if (!covOn()) return;
    const refs = cov.origin ? [cov.origin] : ownPoints(), maxN = Math.max(1, ...[...cov.rows.values()].map(n => n.n));
    [...cov.rows.values()].forEach(n => {
      const [x, y] = toScreen(n.lat, n.lon); n.sx = x; n.sy = y;
      refs.forEach(p => { const [rx, ry] = toScreen(p.lat, p.lon); g.strokeStyle = snrColor(n.snr_best); g.globalAlpha = .6; g.lineWidth = 1 + 3.2 * Math.log1p(n.n) / Math.log1p(maxN);
        g.beginPath(); g.moveTo(rx, ry); g.lineTo(x, y); g.stroke(); g.globalAlpha = 1; });
    });
    cov.lost.forEach(n => { const [x, y] = toScreen(n.lat, n.lon); g.setLineDash([3, 3]); g.strokeStyle = css.getPropertyValue('--mute'); g.lineWidth = 1.5; g.beginPath(); g.arc(x, y, 7, 0, 7); g.stroke(); g.setLineDash([]);
      g.textAlign = 'left'; label(n.name + ' ' + t('(zniknął)'), x + 10, y + 4, css); });
    cov.rows.forEach(n => {
      g.fillStyle = snrColor(n.snr_best); g.strokeStyle = css.getPropertyValue('--panel') || '#000'; g.lineWidth = 2; g.beginPath(); g.arc(n.sx, n.sy, 7, 0, 7); g.fill(); g.stroke();
      if (opt.covmode === 'diff' && !cov.before.has(n.key)) { g.strokeStyle = '#58a6ff'; g.lineWidth = 3; g.beginPath(); g.arc(n.sx, n.sy, 11, 0, 7); g.stroke(); }
      const b = cov.before.get(n.key), dl = opt.covmode === 'diff' && b ? n.snr_best - b.snr_best : null;
      label(n.name + (dl != null && Math.abs(dl) >= .5 ? ' ' + (dl > 0 ? '+' : '') + dl.toFixed(1) : '') + (opt.covmode === 'diff' && !b ? ' ' + t('(nowy)') : ''), n.sx + 10, n.sy + 4, css);
    });
    // legenda
    const lx = W - 210, ly = H - 46, gr = g.createLinearGradient(lx, 0, lx + 120, 0); gr.addColorStop(0, snrColor(-10)); gr.addColorStop(.5, snrColor(1)); gr.addColorStop(1, snrColor(12));
    g.fillStyle = css.getPropertyValue('--panel'); g.globalAlpha = .85; g.fillRect(lx - 8, ly - 20, 206, 56); g.globalAlpha = 1;
    g.fillStyle = gr; g.fillRect(lx, ly, 120, 8); g.fillStyle = ink; g.font = '11px sans-serif'; g.textAlign = 'left';
    g.fillText('SNR −10', lx, ly + 22); g.textAlign = 'right'; g.fillText('+12 dB', lx + 120, ly + 22); g.textAlign = 'left';
    g.fillText(t('grubość linii = liczba pakietów'), lx, ly - 6);
  }
  const netTip = it => { const n = netOn() && net.nodes.get(it.key); return n ? ' · ' + t('przez niego tras: {n}', {n: n.through}) : ''; };
  const covTip = it => { const n = covOn() && cov.rows.get(it.key); return n ? ' · SNR ' + n.snr_best + ' dB · ' + t('pakiety: {n}', {n: n.n}) : ''; };

  // ---------------------------------------------------------------- sieć: kto kogo słyszy (graf z dziennika odbioru na tle mapy)
  const net = {raw: null, nodes: new Map(), edges: [], shown: new Set(), info: null};
  const NET_MIN = {1: 1, 3: 1, 6: 2, 12: 2, 24: 3};  // domyślny próg pakietów na połączenie dla okresu w godzinach
  const netOn = () => opt.net && net.raw;
  async function loadNet() {
    if (!opt.net) return;
    const get = () => api('topology', {days: (+opt.nethrs || 24) / 24, min_n: +opt.netmin || 3});
    net.raw = await get(); netBuild();
    if (net.edges.length < 3 && opt.netmin > 1) { opt.netmin = 1; net.raw = await get(); netBuild(); save(); }  // mało ruchu (np. jedno radio, krótki okres): obniżamy próg zamiast pokazywać pustą mapę
    net.fade = performance.now(); netUi(); redraw();
  }
  function netBuild() {
    const d = net.raw; if (!d) return;
    const byKey = new Map(items.map(i => [i.key, i])), mePt = ownPoints()[0] || null, nodes = new Map(), nopos = new Set();
    d.nodes.forEach(n => {
      const it = byKey.get(n.key), pos = n.key === 'me' ? mePt : it ? {lat: it.lat, lon: it.lon} : (n.lat != null ? {lat: n.lat, lon: n.lon} : null);
      if (n.key !== 'me' && opt.netrep && !(n.type === 2 || n.type === 3)) return;
      if (!pos) { nopos.add(n.key); return; }
      nodes.set(n.key, Object.assign({}, n, pos));
    });
    let edges = d.edges.filter(e => nodes.has(e.a) && nodes.has(e.b) && (e.snr == null || e.snr >= opt.netsnr));
    if (opt.netleaf) for (let pass = 0; pass < 1; pass++) {  // ukrywamy węzły z jednym połączeniem (jednorazowo, bez kaskady): zostaje szkielet
      const deg = new Map(); edges.forEach(e => { deg.set(e.a, (deg.get(e.a) || 0) + 1); deg.set(e.b, (deg.get(e.b) || 0) + 1); });
      const keep = k => k === 'me' || (deg.get(k) || 0) >= 2 || (sel && sel.key === k);
      const next = edges.filter(e => keep(e.a) && keep(e.b)); if (next.length === edges.length) break; edges = next;
    }
    const used = new Set(); edges.forEach(e => { used.add(e.a); used.add(e.b); });
    net.nodes = new Map([...nodes].filter(([k]) => used.has(k) && k !== 'me')); net.edges = edges; net.me = nodes.get('me') || null;
    net.shown = new Set(net.nodes.keys());
    net.info = {nodes: net.nodes.size, edges: edges.length, nopos: [...nopos].filter(k => d.nodes.find(n => n.key === k && (n.type === 2 || n.type === 3))).length, paths: d.paths};
  }
  function netUi() {
    $('#mnetbox').hidden = !opt.net; $('#mnethint').hidden = !opt.net; $('#mrpbox').hidden = !opt.net; $('#manim').checked = !!opt.anim;
    $('#mnetper').value = String(opt.nethrs); $('#mnetmin').value = String(opt.netmin); $('#mnetrep').checked = !!opt.netrep; $('#mnetleaf').checked = !!opt.netleaf; $('#mnetsnr').value = String(opt.netsnr);
    keyTable(); const i = net.info;
    $('#mnetinfo').textContent = !i ? '' : [t('węzłów: {n}', {n: i.nodes}), t('połączeń: {n}', {n: i.edges}), i.nopos ? t('repeaterów bez pozycji: {n}', {n: i.nopos}) : '', t('tras w dzienniku: {n}', {n: i.paths})].filter(Boolean).join(' · ');
  }
  function keyTable() {  // repeatery, bez których odpadają od nas inne węzły, i te, przez które idzie najwięcej tras
    const card = $('#mkeycard'), box = $('#mkey'); card.hidden = !opt.net || !net.raw; box.innerHTML = ''; if (card.hidden) return;
    const top = net.raw.nodes.filter(n => n.type === 2 || n.type === 3).sort((a, b) => b.cut - a.cut || b.through - a.through).slice(0, 12);
    if (!top.length) { box.append(el('p', {className: 'mute', textContent: t('Za mało danych. Zmniejsz próg pakietów albo wydłuż okres.')})); return; }
    const tb = el('table'); tb.append(el('tr', {}, ...[t('Repeater'), t('Tras przez niego'), t('Połączeń'), t('Bez niego odpada od Ciebie')].map(x => el('th', {textContent: x}))));
    top.forEach(n => { const r = el('tr', {style: 'cursor:pointer'}, el('td', {textContent: n.name}), el('td', {textContent: n.through}), el('td', {textContent: n.deg}), el('td', {textContent: n.cut ? n.cut + ' ' + t('węzłów') : '-', style: n.cut >= 3 ? 'color:var(--bad);font-weight:bold' : ''}));
      r.onclick = () => { const o = items.find(i => i.key === n.key); if (o) select(o, true); }; tb.append(r); });
    box.append(tb, el('p', {className: 'mute', textContent: t('„Bez niego odpada”: ilu znanych węzłów przestałoby być osiągalnych od Twoich radiów, gdyby ten repeater zamilkł (według połączeń z tego okresu). To oszacowanie z dziennika odbioru, nie pewnik.')}));
  }
  function neighbours(key) {
    return net.edges.filter(e => e.a === key || e.b === key).map(e => ({e, o: e.a === key ? e.b : e.a})).map(x => ({...x, n: x.o === 'me' ? net.me : net.nodes.get(x.o)})).filter(x => x.n).sort((a, b) => b.e.n - a.e.n);
  }
  function drawNet(css, ink) {
    if (!netOn()) return;
    const T = performance.now(), sk = sel && net.shown.has(sel.key) ? sel.key : (sel && sel.key === 'me' ? 'me' : null), near = new Set(sk ? [sk] : []);
    if (sk !== net.skSeen) { net.skSeen = sk; net.skT = T; }
    const fa = opt.anim ? Math.min(1, (T - (net.fade || 0)) / 450) : 1, kd = opt.anim ? Math.min(1, (T - (net.skT || 0)) / 220) : 1;  // wejście warstwy i wygaszanie reszty po kliknięciu
    if (fa < 1 || (sk && kd < 1)) redraw();
    const P = k => { const n = k === 'me' ? net.me : net.nodes.get(k); return n ? toScreen(n.lat, n.lon) : null; };
    const maxN = Math.max(1, ...net.edges.map(e => e.n)), snrC = v => v == null ? '#8d96a8' : snrColor(v);
    [...net.edges].sort((a, b) => a.n - b.n).forEach(e => {
      const a = P(e.a), b = P(e.b); if (!a || !b) return; const on = !sk || e.a === sk || e.b === sk; if (on && sk) { near.add(e.a); near.add(e.b); }
      g.strokeStyle = snrC(e.snr); g.globalAlpha = fa * (on ? .6 + (sk ? .35 * kd : 0) : .6 - .55 * kd); g.lineWidth = (on && sk ? 1.5 : 0.8) + 3 * Math.log1p(e.n) / Math.log1p(maxN);
      g.beginPath(); g.moveTo(a[0], a[1]); g.lineTo(b[0], b[1]); g.stroke();
    });
    g.globalAlpha = 1;
    const maxT = Math.max(1, ...[...net.nodes.values()].map(n => n.through)), boxes = [], put = (txt, x, y) => {  // etykiety bez nakładania
      g.font = '12px sans-serif'; const w = g.measureText(txt).width, r = [x, y - 10, x + w, y + 3];
      if (boxes.some(q => r[0] < q[2] && r[2] > q[0] && r[1] < q[3] && r[3] > q[1])) return false; boxes.push(r); label(txt, x, y, css); return true; };
    const nodes = [...net.nodes.values()].sort((a, b) => a.through - b.through);
    nodes.forEach(n => {
      const [x, y] = toScreen(n.lat, n.lon); n.sx = x; n.sy = y; if (x < -20 || x > W + 20 || y < -20 || y > H + 20) return;
      const dim = sk && !near.has(n.key), r = n.type === 2 || n.type === 3 ? 4 + 7 * Math.sqrt(n.through / maxT) : 3.5;
      g.globalAlpha = fa * (dim ? 1 - .88 * kd : 1); g.fillStyle = COLOR[n.type] || COLOR[1]; g.strokeStyle = n.cut >= 3 ? '#f85149' : n.cut >= 1 ? '#d29922' : css.getPropertyValue('--panel') || '#000'; g.lineWidth = n.cut ? 2.4 : 1.5;
      shape(n.type === 2 ? 0 : n.type, x, y, r); g.fill(); g.stroke(); g.globalAlpha = 1;
    });
    g.textAlign = 'left';
    [...nodes].reverse().forEach(n => {  // najważniejsze etykiety pierwsze
      if (n.sx == null || n.sx < -20 || n.sx > W + 20 || n.sy < -20 || n.sy > H + 20) return;
      const want = n.key === (sel && sel.key) || n === hover || (sk && near.has(n.key)) || n.cut >= 3 || (S.z >= 9 && n.through >= 0.1 * maxT) || (S.z >= 11);
      if (want && !(sk && !near.has(n.key))) put(n.name, n.sx + 9, n.sy + 4);
    });
    drawAnim(css);
    // legenda
    const lx = W - 226, ly = H - 66, gr = g.createLinearGradient(lx, 0, lx + 120, 0); gr.addColorStop(0, snrColor(-10)); gr.addColorStop(.5, snrColor(1)); gr.addColorStop(1, snrColor(12));
    g.fillStyle = css.getPropertyValue('--panel'); g.globalAlpha = .88; g.fillRect(lx - 8, ly - 20, 222, 76); g.globalAlpha = 1;
    g.fillStyle = gr; g.fillRect(lx, ly, 120, 8); g.fillStyle = ink; g.font = '11px sans-serif'; g.textAlign = 'left';
    g.fillText('SNR −10', lx, ly + 22); g.textAlign = 'right'; g.fillText('+12 dB', lx + 120, ly + 22); g.textAlign = 'left';
    g.fillText(t('grubość linii = liczba pakietów'), lx, ly - 6);
    g.strokeStyle = '#f85149'; g.lineWidth = 2.4; g.beginPath(); g.arc(lx + 6, ly + 40, 5, 0, 7); g.stroke(); g.fillStyle = ink; g.fillText(t('bez niego odpadają inne węzły'), lx + 16, ly + 44);
  }
  function netPanel(box, it) {
    const nb = neighbours(it.key); if (!nb.length) return;
    const nd = net.nodes.get(it.key); if (nd) box.append(el('div', {className: 'mute', textContent: [t('przez niego tras: {n}', {n: nd.through}), nd.cut ? t('bez niego odpada od Ciebie: {n}', {n: nd.cut}) : ''].filter(Boolean).join(' · '), style: 'margin-top:6px'}));
    const tb = el('table', {style: 'margin-top:6px'}); tb.append(el('tr', {}, el('th', {textContent: t('Sąsiad')}), el('th', {textContent: t('Pakiety')}), el('th', {textContent: 'SNR'})));
    nb.slice(0, 12).forEach(({e, n}) => { const r = el('tr', {style: 'cursor:pointer'}, el('td', {textContent: n.name}), el('td', {textContent: e.n}), el('td', {textContent: e.snr != null ? e.snr + ' dB' : '-'}));
      r.onclick = () => { const o = items.find(i => i.key === n.key); if (o) select(o, true); }; tb.append(r); });
    box.append(tb);
  }

  // ---------------------------------------------------------------- animacje: impulsy wzdłuż drogi pakietu (na żywo i z historii)
  const anim = {pulses: [], glow: new Map(), raf: 0, last: 0};
  const rp = {data: null, playing: false, simT: 0, i: 0, last: 0, from: 0, to: 0, spd: 300, seen: 0};
  const netPt = k => k === 'me' ? net.me : net.nodes.get(k);
  function pulseChain(chain, force) {  // chain: klucze węzłów po kolei (null = nierozpoznany skrót: tam łańcuch się urywa)
    if (!netOn() || !(force || opt.anim) || document.hidden) return;
    const T = performance.now();
    chain.slice(0, -1).forEach((a, i) => { const b = chain[i + 1]; if (a && b && netPt(a) && netPt(b)) anim.pulses.push({a, b, t0: T + i * 320, dur: 520}); });
    if (anim.pulses.length > 160) anim.pulses.splice(0, anim.pulses.length - 160);
    animStart();
  }
  function animStart() { if (!anim.raf) anim.raf = requestAnimationFrame(animFrame); }
  function animFrame(ts) {
    anim.raf = 0; if (ts - anim.last < 30) { animStart(); return; } anim.last = ts;
    replayStep(performance.now()); draw();
    if (anim.pulses.length || anim.glow.size || rp.playing) animStart();
  }
  function drawAnim(css) {
    const T = performance.now(), live = [];
    anim.pulses.forEach(p => {
      const k = (T - p.t0) / p.dur; if (k >= 1) { anim.glow.set(p.b, {v: Math.min(2.5, ((anim.glow.get(p.b) || {}).v || 0) * .5 ** ((T - ((anim.glow.get(p.b) || {}).t || T)) / 1500) + 1), t: T}); return; }
      live.push(p); if (k < 0) return;
      const A = netPt(p.a), B = netPt(p.b); if (!A || !B) return;
      const [x1, y1] = toScreen(A.lat, A.lon), [x2, y2] = toScreen(B.lat, B.lon), e = k * k * (3 - 2 * k), x = x1 + (x2 - x1) * e, y = y1 + (y2 - y1) * e;
      g.globalAlpha = .85 * (1 - k * .5); g.strokeStyle = '#ffffff'; g.lineWidth = 2.4; g.beginPath(); g.moveTo(x1, y1); g.lineTo(x, y); g.stroke();
      g.globalAlpha = 1; g.fillStyle = '#ffffff'; g.shadowColor = '#9ecbff'; g.shadowBlur = 10; g.beginPath(); g.arc(x, y, 3.6, 0, 7); g.fill(); g.shadowBlur = 0;
    });
    anim.pulses = live; g.globalAlpha = 1;
    anim.glow.forEach((gl, k) => {  // pierścień wokół węzła, do którego dotarł pakiet; wygasa i pokazuje, które węzły są teraz aktywne
      const v = gl.v * .5 ** ((T - gl.t) / 1500), n = netPt(k); if (v < .05 || !n) { if (v < .05) anim.glow.delete(k); return; }
      const [x, y] = toScreen(n.lat, n.lon); g.strokeStyle = '#9ecbff'; g.globalAlpha = Math.min(1, v) * .9; g.lineWidth = 2; g.beginPath(); g.arc(x, y, 7 + 9 * Math.min(1.5, v), 0, 7); g.stroke(); g.globalAlpha = 1;
    });
  }
  const fmtClock = ts => new Date(ts * 1000).toLocaleString(I18N.locale(), {day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit'});
  async function rpLoad() {
    const per = +$('#mrper').value * 3600, to = Date.now() / 1000, from = to - per;
    $('#mrclock').textContent = t('wczytuję…');
    const d = await api('topo_replay', {from, to}); rp.data = d; rp.from = from; rp.to = to; rp.simT = from; rp.i = 0; rp.seen = 0; anim.pulses = []; anim.glow.clear();
    $('#mrpos').value = 0; $('#mrclock').textContent = t('pakietów: {n}', {n: d.pk.length}) + (d.sampled ? ' ' + t('(co {k}-ty z {total})', {k: Math.ceil(d.total / d.pk.length), total: d.total}) : '');
  }
  async function rpToggle() {
    if (rp.playing) { rp.playing = false; $('#mrplay').textContent = '▶ ' + t('Odtwórz'); return; }
    if (!rp.data) await rpLoad();
    if (rp.simT >= rp.to) { rp.simT = rp.from; rp.i = 0; anim.glow.clear(); }
    rp.playing = true; rp.last = performance.now(); rp.spd = +$('#mrspd').value; $('#mrplay').textContent = '⏸ ' + t('Pauza'); animStart();
  }
  function replayStep(T) {
    if (!rp.playing || !rp.data) return;
    rp.simT += (T - rp.last) / 1000 * rp.spd; rp.last = T;
    const pk = rp.data.pk, keys = rp.data.keys; let spawned = 0;
    while (rp.i < pk.length && pk[rp.i][0] <= rp.simT) { if (spawned < 10) { pulseChain(pk[rp.i][1].map(ix => ix < 0 ? null : keys[ix]), true); spawned++; } rp.i++; rp.seen++; }
    $('#mrpos').value = Math.round(Math.min(1, (rp.simT - rp.from) / (rp.to - rp.from)) * 1000);
    $('#mrclock').textContent = fmtClock(Math.min(rp.simT, rp.to)) + ' · ' + t('pakietów: {n}', {n: rp.seen});
    if (rp.simT >= rp.to) { rp.playing = false; $('#mrplay').textContent = '▶ ' + t('Odtwórz'); }
  }
  function rpSeek(v) {
    if (!rp.data) return; rp.simT = rp.from + v / 1000 * (rp.to - rp.from); anim.pulses = []; anim.glow.clear();
    const pk = rp.data.pk; let lo = 0, hi = pk.length; while (lo < hi) { const m = (lo + hi) >> 1; pk[m][0] < rp.simT ? lo = m + 1 : hi = m; } rp.i = lo; rp.seen = lo; rp.last = performance.now();
    $('#mrclock').textContent = fmtClock(rp.simT) + ' · ' + t('pakietów: {n}', {n: rp.seen}); redraw();
  }

  const save = () => { try { localStorage.setItem('mc_map', JSON.stringify({...opt, view: S})); } catch (e) {} };
  const world = z => 256 * 2 ** z;
  const px = (lon, z = S.z) => (lon + 180) / 360 * world(z);
  const py = (lat, z = S.z) => { const s = Math.sin(Math.max(-85, Math.min(85, lat)) * Math.PI / 180); return (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * world(z); };
  const lonOf = (x, z = S.z) => x / world(z) * 360 - 180;
  const latOf = (y, z = S.z) => { const n = Math.PI - 2 * Math.PI * y / world(z); return 180 / Math.PI * Math.atan(0.5 * (Math.exp(n) - Math.exp(-n))); };
  const toScreen = (lat, lon) => [W / 2 + px(lon) - px(S.lon), H / 2 + py(lat) - py(S.lat)];
  const fromScreen = (x, y) => [latOf(py(S.lat) + (y - H / 2)), lonOf(px(S.lon) + (x - W / 2))];
  const km = (a, b) => { const r = Math.PI / 180, dp = (b.lat - a.lat) * r, dl = (b.lon - a.lon) * r;
    const h = Math.sin(dp / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dl / 2) ** 2; return 12742 * Math.asin(Math.sqrt(h)); };
  const maxZ = () => (BG[opt.bg] ? BG[opt.bg].max : 18);
  const redraw = () => { if (!raf) raf = requestAnimationFrame(draw); };

  // pozycja własna: wybrane urządzenie, w drugiej kolejności "home" z konfiguracji
  function own() {
    const d = state.devices.find(x => x.id === state.sel), pick = x => x && (x.lat || x.lon) ? {lat: x.lat, lon: x.lon, name: x.node_name || x.name} : null;
    return pick(d) || pick(state.devices.find(x => x.lat || x.lon)) || (state.home ? {lat: state.home.lat, lon: state.home.lon, name: t('Ja')} : null);
  }
  const ownPoints = () => { const seen = new Set(), out = []; state.devices.forEach(d => { if ((d.lat || d.lon) && !seen.has(d.lat + ',' + d.lon)) { seen.add(d.lat + ',' + d.lon); out.push({lat: d.lat, lon: d.lon, name: d.node_name || d.name}); } });
    if (!out.length && state.home) out.push({lat: state.home.lat, lon: state.home.lon, name: t('Ja')}); return out; };

  function visible(it) {
    if (!opt.types[it.type] && !(it.type > 4 && opt.types[1])) return false;
    if (opt.src && (opt.src === 'radio') !== it.in_radio) return false;
    if (opt.fav && !it.fav) return false;
    if (opt.chat && !it.chat) return false;
    if (opt.age && (!it.last_advert || Date.now() / 1000 - it.last_advert > opt.age * 86400)) return false;
    return !opt.q || it.fl.includes(fold(opt.q));
  }

  // ---------------------------------------------------------------- rysowanie
  function drawTiles(bg) {
    const zi = Math.min(Math.max(0, Math.round(S.z)), bg.max), k = 2 ** (S.z - zi), size = 256 * k, n = 2 ** zi;
    const cx = px(S.lon, zi), cy = py(S.lat, zi), x0 = Math.floor((cx - W / 2 / k) / 256), x1 = Math.floor((cx + W / 2 / k) / 256);
    const y0 = Math.floor((cy - H / 2 / k) / 256), y1 = Math.floor((cy + H / 2 / k) / 256);
    g.save();
    if (opt.dim && !bg.native && dark()) g.filter = 'invert(1) hue-rotate(180deg) brightness(.82) contrast(.92)';
    for (let x = x0; x <= x1; x++) for (let y = Math.max(0, y0); y <= Math.min(n - 1, y1); y++) {
      const xx = ((x % n) + n) % n, id = zi + '/' + xx + '/' + y; let im = tiles.get(id);
      if (!im) {
        im = new Image(); im.referrerPolicy = privateHost ? 'origin' : 'no-referrer';  // serwer kafelków (OSM) wymaga Referera; adres publiczny (tunel) mu nie wycieka
        im.onload = redraw; im.onerror = () => { im.bad = true; };
        im.src = bg.url.replace('{s}', bg.sub ? bg.sub[(xx + y) % bg.sub.length] : '').replace('{z}', zi).replace('{x}', xx).replace('{y}', y);
        tiles.set(id, im); if (tiles.size > 500) tiles.delete(tiles.keys().next().value);
      }
      if (im.complete && im.naturalWidth) g.drawImage(im, W / 2 + (x * 256 - cx) * k, H / 2 + (y * 256 - cy) * k, size + 0.6, size + 0.6);
    }
    g.restore();
  }

  function drawGrid(line, mute) {
    const steps = [0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 30], pxPerDeg = world(S.z) / 360;
    const step = steps.find(s => s * pxPerDeg >= 90) || 30, [latT, lonL] = fromScreen(0, 0), [latB, lonR] = fromScreen(W, H);
    g.strokeStyle = line; g.fillStyle = mute; g.lineWidth = 1; g.font = '11px sans-serif'; g.beginPath();
    for (let lon = Math.ceil(lonL / step) * step; lon <= lonR; lon += step) { const [x] = toScreen(S.lat, lon); g.moveTo(x, 0); g.lineTo(x, H); }
    for (let lat = Math.ceil(latB / step) * step; lat <= latT; lat += step) { const [, y] = toScreen(lat, S.lon); g.moveTo(0, y); g.lineTo(W, y); }
    g.stroke();
    const fmt = v => (Math.round(v * 1000) / 1000) + '°';
    for (let lon = Math.ceil(lonL / step) * step; lon <= lonR; lon += step) g.fillText(fmt(lon), toScreen(S.lat, lon)[0] + 3, H - 4);
    for (let lat = Math.ceil(latB / step) * step; lat <= latT; lat += step) g.fillText(fmt(lat), 4, toScreen(lat, S.lon)[1] - 3);
  }

  function drawRings(ref, mute) {
    if (!ref) return;
    const mpp = 156543.03392 * Math.cos(ref.lat * Math.PI / 180) / 2 ** S.z, [cx, cy] = toScreen(ref.lat, ref.lon);
    g.strokeStyle = mute; g.fillStyle = mute; g.lineWidth = 1; g.font = '11px sans-serif'; g.setLineDash([4, 5]); let n = 0;
    for (const r of [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000]) { const rp = r * 1000 / mpp; if (rp < 45 || rp > Math.max(W, H) * 1.5 || n >= 4) continue; n++;
      g.beginPath(); g.arc(cx, cy, rp, 0, 7); g.globalAlpha = 0.5; g.stroke(); g.globalAlpha = 1; g.fillText(r + ' km', cx + rp * 0.707 + 3, cy - rp * 0.707 - 3); }
    g.setLineDash([]);
  }

  function drawScale(ink) {
    const mpp = 156543.03392 * Math.cos(S.lat * Math.PI / 180) / 2 ** S.z; let m = 1;
    for (const v of [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000, 100000, 200000, 500000, 1000000]) { m = v; if (v / mpp >= 80) break; }
    const len = m / mpp, y = H - 16; g.strokeStyle = ink; g.fillStyle = ink; g.lineWidth = 2; g.font = '11px sans-serif';
    g.beginPath(); g.moveTo(12, y - 4); g.lineTo(12, y); g.lineTo(12 + len, y); g.lineTo(12 + len, y - 4); g.stroke();
    g.fillText(m >= 1000 ? m / 1000 + ' km' : m + ' m', 16, y - 6);
  }

  function shape(type, x, y, r) {
    g.beginPath();
    if (type === 2) { g.moveTo(x, y - r - 1); g.lineTo(x + r + 1, y + r); g.lineTo(x - r - 1, y + r); g.closePath(); }
    else if (type === 3) g.rect(x - r, y - r, 2 * r, 2 * r);
    else if (type === 4) { g.moveTo(x, y - r - 1); g.lineTo(x + r + 1, y); g.lineTo(x, y + r + 1); g.lineTo(x - r - 1, y); g.closePath(); }
    else g.arc(x, y, r, 0, 7);
  }

  function label(text, x, y, css) {
    g.font = '12px sans-serif'; g.lineWidth = 3; g.strokeStyle = css.getPropertyValue('--bg'); g.fillStyle = css.getPropertyValue('--ink'); g.lineJoin = 'round';
    g.strokeText(text, x, y); g.fillText(text, x, y);
  }

  function draw() {
    raf = 0; if (!g || !W) return;
    const css = getComputedStyle(document.documentElement), line = css.getPropertyValue('--line'), mute = css.getPropertyValue('--mute'), ink = css.getPropertyValue('--ink');
    g.setTransform(dpr, 0, 0, dpr, 0, 0); g.fillStyle = css.getPropertyValue('--bg'); g.fillRect(0, 0, W, H);
    const bg = BG[opt.bg]; if (bg) drawTiles(bg); else drawGrid(line, mute);
    const ref = own(); drawRings(bg ? null : ref, mute);
    // trasa
    if (route && route.pts.length > 1) {
      g.strokeStyle = '#ff7b72'; g.lineWidth = 3; g.lineJoin = 'round'; g.setLineDash([8, 5]); g.beginPath();
      route.pts.forEach((p, i) => { const [x, y] = toScreen(p.lat, p.lon); i ? g.lineTo(x, y) : g.moveTo(x, y); }); g.stroke(); g.setLineDash([]);
      route.pts.forEach((p, i) => { const [x, y] = toScreen(p.lat, p.lon); g.fillStyle = '#ff7b72'; g.beginPath(); g.arc(x, y, 5, 0, 7); g.fill(); label((i + 1) + ' ' + p.name, x + 8, y - 8, css); });  // numer i nazwa zawsze: podpis kontaktu nie pojawia się przy każdym przybliżeniu ani filtrze
    }
    // kontakty
    const now = Date.now() / 1000, vis = items.filter(visible).sort((a, b) => a.fav - b.fav);
    vis.forEach(it => {
      const [x, y] = toScreen(it.lat, it.lon); it.sx = x; it.sy = y; it.on = x > -20 && x < W + 20 && y > -20 && y < H + 20;
      if (!it.on) return;
      if (covOn() && cov.rows.has(it.key)) { const n = cov.rows.get(it.key); it.sx = n.sx = x; it.sy = n.sy = y; return; }
      if (netOn() && net.shown.has(it.key)) return;  // te rysuje warstwa sieci
      const age = it.last_advert ? (now - it.last_advert) / 86400 : 99; g.globalAlpha = covOn() || netOn() ? 0.15 : age < 1 ? 1 : age < 7 ? 0.8 : age < 30 ? 0.55 : 0.3;
      g.fillStyle = g.strokeStyle = COLOR[it.type] || COLOR[1]; shape(it.type, x, y, it.type === 2 ? 5 : 4.5);
      if (it.in_radio) g.fill(); else { g.lineWidth = 1.6; g.stroke(); }  // pusty znacznik = tylko w bazie programu, nie ma go w radiu
      if (it.fav) { g.strokeStyle = ink; g.lineWidth = 1.5; g.stroke(); }
      g.globalAlpha = 1;
    });
    vis.forEach(it => { if (it.on && !netOn() && !(covOn() && cov.rows.has(it.key) && it !== sel) && !(covOn() && it !== hover && it !== sel) && (S.z >= 10 || (it.fav && S.z >= 7) || it === hover || it === sel)) label(it.name, it.sx + 8, it.sy + 4, css); });
    drawCoverage(css, ink); drawNet(css, ink);
    if (sel && sel.on && visible(sel)) { g.strokeStyle = '#ff7b72'; g.lineWidth = 2; g.beginPath(); g.arc(sel.sx, sel.sy, 11, 0, 7); g.stroke(); }
    // własne urządzenia
    ownPoints().forEach(p => { const [x, y] = toScreen(p.lat, p.lon); g.strokeStyle = '#f0883e'; g.fillStyle = '#f0883e'; g.lineWidth = 2;
      g.beginPath(); g.arc(x, y, 8, 0, 7); g.stroke(); g.beginPath(); g.arc(x, y, 3, 0, 7); g.fill(); g.textAlign = 'right'; label(p.name, x - 11, y - 9, css); g.textAlign = 'left'; });
    drawScale(ink);
    [1, 2, 3, 4].forEach(k => { $('#mn' + k).textContent = '(' + items.filter(i => (i.type === k) || (k === 1 && i.type > 4)).length + ')'; });
    $('#mcount').textContent = t('{n} z {total}', {n: vis.length, total: items.length});
  }

  // ---------------------------------------------------------------- widok
  function zoomAt(x, y, z) {
    z = Math.max(2, Math.min(maxZ(), z)); const [lat, lon] = fromScreen(x, y); S.z = z;
    S.lon = lonOf(px(lon) - (x - W / 2)); S.lat = latOf(py(lat) - (y - H / 2)); save(); redraw();
  }
  function center(lat, lon, z) { S.lat = lat; S.lon = lon; if (z) S.z = Math.min(z, maxZ()); save(); redraw(); }
  function fit() {
    const ref = own(), vis = items.filter(visible); let pts = netOn() ? [...net.nodes.values()].map(n => ({lat: n.lat, lon: n.lon})) : vis.map(i => ({lat: i.lat, lon: i.lon}));
    if (ref) { const near = pts.filter(p => km(ref, p) <= 150); pts = (near.length >= 3 ? near : pts).concat([ref]); }
    if (!pts.length) return;
    const lats = pts.map(p => p.lat), lons = pts.map(p => p.lon), w = px(Math.max(...lons), 0) - px(Math.min(...lons), 0), h = py(Math.min(...lats), 0) - py(Math.max(...lats), 0);
    const z = Math.min(maxZ(), Math.max(2, Math.log2(Math.min((W - 90) / Math.max(w, 1e-6), (H - 90) / Math.max(h, 1e-6)))));
    center(latOf((py(Math.max(...lats), 0) + py(Math.min(...lats), 0)) / 2, 0), (Math.min(...lons) + Math.max(...lons)) / 2, Math.min(z, 15));
  }
  function resize() {
    const wrap = $('#mapwrap'); if (!wrap) return; dpr = devicePixelRatio || 1; W = wrap.clientWidth; H = wrap.clientHeight;
    if (!W || !H) return; cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); redraw();
  }
  function hit(x, y) {
    let best = null, bd = 12 * 12;
    items.forEach(it => { if (!it.on || !visible(it) || (netOn() && !net.shown.has(it.key))) return; const d = (it.sx - x) ** 2 + (it.sy - y) ** 2; if (d <= bd) { bd = d; best = it; } });
    return best;
  }

  // ---------------------------------------------------------------- trasy
  const byHash = (h, near) => { h = h.toLowerCase(); const c = items.filter(i => i.key.startsWith(h));
    return c.length ? c.sort((a, b) => km(near || a, a) - km(near || a, b))[0] : null; };
  function setRoute(pts, missing) {
    if (pts.length < 2) { route = null; $('#mmsg').textContent = missing && missing.length ? t('nie znaleziono pozycji: {list}', {list: missing.join(', ')}) : ''; redraw(); return; }
    let total = 0; for (let i = 1; i < pts.length; i++) total += km(pts[i - 1], pts[i]);
    route = {pts, km: total};
    $('#mmsg').textContent = t('Trasa: {route}', {route: pts.map(p => p.name).join(' → ')}) + ' · ' + t('{n} km po linii prostej', {n: total.toFixed(1)}) +
      (missing && missing.length ? ' · ' + t('nie znaleziono pozycji: {list}', {list: missing.join(', ')}) : '');
    const lats = pts.map(p => p.lat), lons = pts.map(p => p.lon);
    if (!pts.some(p => { const [x, y] = toScreen(p.lat, p.lon); return x < 0 || y < 0 || x > W || y > H; })) redraw();
    else center((Math.min(...lats) + Math.max(...lats)) / 2, (Math.min(...lons) + Math.max(...lons)) / 2, Math.max(2, S.z - 1));
  }
  async function drawSaved(it) {  // zapisana w radiu trasa do kontaktu: ja → repeatery → kontakt
    const r = await api('contact_raw', {device: curDev().id, key: it.key}), pts = [], missing = [], me = own(); if (me) pts.push(me);
    (r.path_resolved || []).forEach(h => { const c = byHash(h.hash, pts[pts.length - 1]); c ? pts.push({lat: c.lat, lon: c.lon, name: c.name}) : missing.push(h.hash); });
    pts.push({lat: it.lat, lon: it.lon, name: it.name});
    if (pts.length === (me ? 2 : 1) && !(r.path_resolved || []).length) toast(t('Zapisana trasa: {path}', {path: t('flood (brak zapisanej trasy)')}));
    setRoute(pts, missing);
  }
  function drawText(txt) {  // nazwy lub początki kluczy po przecinku
    const pts = [], missing = [];
    txt.split(/[,;>→]+/).map(s => s.trim()).filter(Boolean).forEach(tok => {
      const prev = pts[pts.length - 1], c = /^[0-9a-f]{2,64}$/i.test(tok) ? byHash(tok, prev) : (items.find(i => fold(i.name) === fold(tok)) || items.find(i => i.fl.includes(fold(tok))));
      c ? pts.push({lat: c.lat, lon: c.lon, name: c.name}) : missing.push(tok);
    });
    setRoute(pts, missing);
  }
  function drawHops() {
    const pts = [], missing = [], me = own(); if (me) pts.push(me);
    state.hops.forEach(k => { const c = items.find(i => i.key === k); c ? pts.push({lat: c.lat, lon: c.lon, name: c.name}) : missing.push(k.slice(0, 6)); });
    if (me && pts.length > 1) pts.push(me);
    setRoute(pts, missing);
  }

  // ---------------------------------------------------------------- panel szczegółów
  function panel(it) {
    const box = $('#mpanel'); box.innerHTML = ''; box.hidden = !it; if (!it) return;
    const when = it.last_advert ? fmtT(it.last_advert) : '-', dist = it.dist != null ? it.dist.toFixed(1) + ' km / ' + Math.round(it.az) + '°' : '-';
    const cv0 = covOn() && cov.rows.get(it.key);
    if (cv0) box.append(el('div', {textContent: t('Zasięg odbioru: najlepszy SNR {best} dB, średni {avg} dB, pakietów: {n}, ostatnio {when}', {best: cv0.snr_best, avg: cv0.snr_avg, n: cv0.n, when: fmtT(cv0.last)}) + (cv0.direct ? ' · ' + t('słyszany bezpośrednio') : '')}));
    box.append(el('h3', {textContent: (it.fav ? '★ ' : '') + it.name + ' (' + typeName(it.type) + ')'}),
      el('div', {className: 'mute', textContent: [t('klucz: {key}', {key: it.key.slice(0, 12)}), it.lat.toFixed(5) + ', ' + it.lon.toFixed(5), t('Odległość / azymut') + ': ' + dist,
        t('Ostatni anons') + ': ' + when, t('Trasa') + ': ' + (!it.in_radio ? '-' : it.path < 0 ? 'flood' : it.path + ' hop'), it.in_radio ? t('w radiu') : t('tylko u nas')].join(' · ')}));
    const b = (txt, fn, cls = '') => { const x = el('button', {className: 'b s ' + cls, textContent: t(txt)}); x.onclick = () => act(x, fn); return x; };
    const row = el('div', {className: 'row', style: 'margin-top:8px'});
    if (!it.in_radio) row.append(b('Przywróć do radia', () => restoreNode(it, () => open())));
    if (it.in_radio && (it.type === 1 || it.type === 2)) row.append(b('Napisz', async () => { state.dm = it.key.slice(0, 12); state.dmName = it.name; showTab('msg'); }));
    if (it.in_radio) row.append(b('Ping/trasa', async () => { state.netTarget = it.key; showTab('net'); }), b('Pokaż zapisaną trasę', () => drawSaved(it)));
    row.append(b('Wyśrodkuj', async () => center(it.lat, it.lon, Math.max(S.z, 12))));
    if (cv0) row.append(b('Wyklucz z zasięgu', async () => {
      if (!confirm(t('Wykluczyć {name} z zasięgu? Zniknie z mapy i statystyk, jego dotychczasowa historia zasięgu zostanie skasowana i nie będzie dalej liczony. Możesz go potem przywrócić.', {name: it.name}))) return;
      const r = await api('coverage_exclude', {key: it.key, on: true}); toast(t('Wykluczono {name} (skasowano wpisów: {n})', {name: it.name, n: r.removed})); sel = null; panel(null); await loadCov();
    }));
    if (it.in_radio && it.type === 2) row.append(b('Dodaj do trace', async () => { state.hops.push(it.key); toast(t('Dodano {name}', {name: it.name})); }));
    row.append(linkEl(liteUrl(it.key), 'Litescope'), linkEl(`${PL_MAP}?lat=${it.lat.toFixed(5)}&lon=${it.lon.toFixed(5)}&zoom=14`, t('Mapa MeshCore Polska'), t('Otwiera zewnętrzną stronę mapa.meshcorepolska.org z tą pozycją')));
    box.append(row);
    if (netOn()) netPanel(box, it);
  }
  function select(it, pan) { sel = it; if (opt.net && net.raw) netBuild(); panel(it); if (it && pan) center(it.lat, it.lon, Math.max(S.z, 12)); redraw(); }

  // ---------------------------------------------------------------- zdarzenia
  // link do zewnętrznej mapy (bez pobierania jej danych): aktualny środek i przybliżenie
  const plLink = () => `${PL_MAP}?lat=${S.lat.toFixed(4)}&lon=${S.lon.toFixed(4)}&zoom=${Math.max(3, Math.min(18, Math.round(S.z)))}`;
  function syncUi() {
    [1, 2, 3, 4].forEach(k => { $('#mt' + k).checked = !!opt.types[k]; }); $('#mage').value = String(opt.age); $('#msrc').value = opt.src; $('#mfav').checked = opt.fav; $('#mchat').checked = opt.chat; $('#mfind').value = opt.q;
    $('#mcov').checked = !!opt.cov; $('#mnet').checked = !!opt.net; $('#mbg').value = opt.bg; $('#mdim').checked = opt.dim; $('#mdimrow').hidden = !(BG[opt.bg] && !BG[opt.bg].native); bgNote();
  }
  function bgNote() {
    const bg = BG[opt.bg], a = $('#mattr'); a.innerHTML = ''; a.hidden = !bg;
    $('#mbgnote').textContent = bg ? t('Kafelki mapy pobiera twoja przeglądarka z serwera zewnętrznego: widzi on twój adres IP i oglądany obszar.') : '';
    if (bg) a.append(el('a', {href: bg.link, target: '_blank', rel: 'noopener noreferrer', textContent: bg.attr}));
  }
  function bind() {
    cv = $('#mapcv'); g = cv.getContext('2d');
    const wrap = $('#mapwrap'), tip = $('#mtip'), ptr = new Map(); let start = null, pinch = 0;
    new ResizeObserver(resize).observe(wrap);
    cv.addEventListener('pointerdown', e => { cv.setPointerCapture(e.pointerId); ptr.set(e.pointerId, [e.offsetX, e.offsetY]); start = [e.offsetX, e.offsetY]; dragged = false; cv.style.cursor = 'grabbing';
      if (ptr.size === 2) { const [a, b] = [...ptr.values()]; pinch = Math.hypot(a[0] - b[0], a[1] - b[1]); } });
    cv.addEventListener('pointermove', e => {
      if (ptr.has(e.pointerId)) {
        const prev = ptr.get(e.pointerId); ptr.set(e.pointerId, [e.offsetX, e.offsetY]);
        if (ptr.size === 2) { const [a, b] = [...ptr.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) zoomAt((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, S.z + Math.log2(d / pinch)); pinch = d; dragged = true; return; }
        const dx = e.offsetX - prev[0], dy = e.offsetY - prev[1];
        if (Math.abs(e.offsetX - start[0]) + Math.abs(e.offsetY - start[1]) > 4) dragged = true;
        if (dragged) { S.lon = lonOf(px(S.lon) - dx); S.lat = latOf(py(S.lat) - dy); redraw(); }
      } else {
        const h = hit(e.offsetX, e.offsetY); if (h !== hover) { hover = h; redraw(); }
        tip.style.display = h ? 'block' : 'none'; cv.style.cursor = h ? 'pointer' : 'grab';
        if (h) { tip.textContent = h.name + ' · ' + typeName(h.type) + (h.dist != null ? ' · ' + h.dist.toFixed(1) + ' km' : '') + covTip(h) + netTip(h); tip.style.left = Math.min(e.offsetX + 12, W - tip.offsetWidth - 4) + 'px'; tip.style.top = Math.max(e.offsetY - 28, 2) + 'px'; }
      }
    });
    const up = e => { ptr.delete(e.pointerId); pinch = 0; cv.style.cursor = 'grab'; if (!ptr.size) { save(); if (!dragged) select(hit(e.offsetX, e.offsetY), false); } };
    cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
    cv.addEventListener('pointerleave', () => { tip.style.display = 'none'; if (hover) { hover = null; redraw(); } });
    cv.addEventListener('wheel', e => { e.preventDefault(); zoomAt(e.offsetX, e.offsetY, S.z - e.deltaY * 0.002); }, {passive: false});
    cv.addEventListener('dblclick', e => zoomAt(e.offsetX, e.offsetY, S.z + 1));
    $('#mzin').onclick = () => zoomAt(W / 2, H / 2, S.z + 1); $('#mzout').onclick = () => zoomAt(W / 2, H / 2, S.z - 1);
    $('#mpl').addEventListener('click', () => { $('#mpl').href = plLink(); });  // adres liczony w chwili kliknięcia
    $('#mfit').onclick = fit; $('#mhome').onclick = () => { const o = own(); o ? center(o.lat, o.lon, Math.max(S.z, 11)) : toast(t('Brak własnej pozycji (ustaw ją w zakładce Urządzenia).'), true); };
    [1, 2, 3, 4].forEach(k => { $('#mt' + k).onchange = e => { opt.types[k] = e.target.checked; save(); redraw(); }; });
    $('#mage').onchange = e => { opt.age = +e.target.value; save(); redraw(); };
    $('#msrc').onchange = e => { opt.src = e.target.value; save(); redraw(); };
    $('#mfav').onchange = e => { opt.fav = e.target.checked; save(); redraw(); };
    $('#mchat').onchange = e => { opt.chat = e.target.checked; save(); redraw(); };
    $('#mfind').oninput = e => { opt.q = e.target.value; save(); redraw(); };
    $('#mbg').onchange = e => { opt.bg = e.target.value; if (S.z > maxZ()) S.z = maxZ(); syncUi(); save(); redraw(); };
    $('#mdim').onchange = e => { opt.dim = e.target.checked; save(); redraw(); };
    const covGo = () => loadCov().catch(e => toast(e.message, true));
    const netGo = () => loadNet().catch(e => toast(e.message, true));
    $('#mcov').onchange = e => { opt.cov = e.target.checked; if (opt.cov) opt.net = false; save(); syncUi(); netUi(); covUi(); renderNav(); if (opt.cov) covGo(); else redraw(); };
    $('#mnet').onchange = e => { opt.net = e.target.checked; if (opt.net) opt.cov = false; save(); syncUi(); covUi(); renderNav(); if (opt.net) netGo(); else { netUi(); redraw(); } };
    $('#mnetper').onchange = e => { opt.nethrs = +e.target.value; opt.netmin = NET_MIN[opt.nethrs] || 3; save(); netUi(); netGo(); };  // krótszy okres = mniej pakietów, więc niższy próg
    $('#mnetmin').onchange = e => { opt.netmin = +e.target.value; save(); netGo(); };
    $('#mnetsnr').onchange = e => { opt.netsnr = +e.target.value; save(); netBuild(); netUi(); redraw(); };
    $('#mnetrep').onchange = e => { opt.netrep = e.target.checked; save(); netBuild(); netUi(); redraw(); };
    $('#manim').onchange = e => { opt.anim = e.target.checked; if (!opt.anim) { anim.pulses = []; anim.glow.clear(); } save(); redraw(); };
    $('#mrplay').onclick = () => act($('#mrplay'), rpToggle);
    $('#mrper').onchange = () => { rp.playing = false; rp.data = null; $('#mrplay').textContent = '▶ ' + t('Odtwórz'); $('#mrclock').textContent = ''; $('#mrpos').value = 0; };
    $('#mrspd').onchange = () => { rp.spd = +$('#mrspd').value; };
    $('#mrpos').oninput = e => rpSeek(+e.target.value);
    $('#mnetleaf').onchange = e => { opt.netleaf = e.target.checked; save(); netBuild(); netUi(); redraw(); };
    $('#mcovdev').onchange = e => { opt.covdev = e.target.value; save(); covGo(); };
    $('#mcovper').onchange = e => { opt.covper = +e.target.value; save(); covGo(); };
    [['mcovnow', 'now'], ['mcovbefore', 'before'], ['mcovdiff', 'diff']].forEach(([id, m]) => { $('#' + id).onclick = () => { opt.covmode = m; save(); covGo(); }; });
    $('#mcovign').onclick = () => {
      const list = el('div', {style: 'display:flex;flex-direction:column;gap:8px'});
      cov.ignored.forEach(x => { const bt = el('button', {className: 'b s', textContent: t('Przywróć')}); bt.onclick = () => act(bt, async () => { await api('coverage_exclude', {key: x.key, on: false}); closeModal(); await loadCov(); toast(t('Przywrócono {name}: liczony od nowa', {name: x.name})); });
        list.append(el('div', {className: 'row'}, el('span', {textContent: x.name + ' · ' + x.key.slice(0, 8)}), bt)); });
      openModal(t('Wykluczone z zasięgu'), list);
    };
    $('#mcovmark').onclick = () => act($('#mcovmark'), async () => { await api('coverage_mark_set', {on: true}); toast(t('Znacznik zmiany ustawiony na dziś')); await loadCov(); });
    $('#mdraw').onclick = () => act($('#mdraw'), async () => drawText($('#mroute').value));
    $('#mroute').onkeydown = e => { if (e.key === 'Enter') $('#mdraw').click(); };
    $('#mhops').onclick = () => drawHops();
    $('#mclr').onclick = () => { route = null; $('#mmsg').textContent = ''; redraw(); };
  }

  async function open() {
    if (!ready) { bind(); ready = true; }
    syncUi(); resize();
    const list = (await api('nodes', {device: curDev().id})).nodes, peers = (await api('dm_peers').catch(() => [])).map(p => p.peer);
    items = list.filter(c => c.lat || c.lon).map(c => ({...c, fl: fold(c.name) + ' ' + c.key.slice(0, 12), chat: peers.some(p => c.key.startsWith(p))}));
    if (opt.cov) await loadCov().catch(e => toast(e.message, true)); else covUi();
    if (opt.net) await loadNet().catch(e => toast(e.message, true)); else netUi();
    if (!hadView) { fit(); hadView = true; }
    const want = state.mapSel && items.find(i => i.key === state.mapSel); state.mapSel = null;
    const mr = state.msgRoute; state.msgRoute = null;
    if (want) { opt.q = ''; Object.keys(opt.types).forEach(k => { opt.types[k] = true; }); opt.age = 0; opt.src = ''; opt.fav = false; opt.chat = false; syncUi(); select(want, true); }
    else { sel = sel && items.find(i => i.key === sel.key) || null; panel(sel); }
    redraw();
    if (mr) drawMessageRoute(mr);
  }
  function drawMessageRoute(mr) {  // trasa przychodzącej wiadomości: nadawca → repeatery → ja
    const pts = [], missing = [], me = own();
    const from = items.find(i => i.key.startsWith(mr.peer));
    const peerPt = from ? {lat: from.lat, lon: from.lon, name: from.name} : null;
    if (!from) missing.push(mr.peerName || mr.peer.slice(0, 6));
    if (!me) missing.push(t('moje radio (brak pozycji)'));
    if (mr.rev) { if (me) pts.push(me); } else if (peerPt) pts.push(peerPt);  // wyslana: ja → repeatery → odbiorca, przychodzaca: nadawca → repeatery → ja
    mr.hops.forEach(h => { const c = byHash(h.hash, pts[pts.length - 1]); c ? pts.push({lat: c.lat, lon: c.lon, name: c.name}) : missing.push(h.name && h.name !== '?' ? h.name : h.hash); });
    if (mr.rev) { if (peerPt) pts.push(peerPt); } else if (me) pts.push(me);
    setRoute(pts, missing);
    if (pts.length < 2) toast(t('Nie da się narysować trasy: znam za mało pozycji. Brakuje: {list}. Węzły bez współrzędnych lub jeszcze nieznane w bazie nie mają punktu na mapie (baza uzupełnia się z odbieranych anonsów).', {list: missing.join(', ')}), true);
    else if (missing.length) toast(t('Narysowano część trasy; nie znam pozycji: {list}', {list: missing.join(', ')}));
  }
  const useNet = on => { opt.net = !!on; if (on) opt.cov = false; save(); };
  return {open, redraw, resize, useNet, netActive: () => !!opt.net, clearSel: () => select(null, false), pulse: chain => { if (!rp.playing) pulseChain(chain); }};
})();
