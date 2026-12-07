// Język interfejsu. Tekst polski w kodzie jest kluczem, tłumaczenia leżą w lang/<kod>.json (ten sam plik czyta serwer).
// Nowy język: dodaj lang/<kod>.json i wpis w I18N.names.
const I18N_V = (() => { try { return new URL(document.currentScript.src).searchParams.get('v') || ''; } catch (e) { return ''; } })();  // wersja plikow z adresu skryptu (serwer ja dokleja)
const I18N = {
  names: {pl: 'Polski', en: 'English'},
  dict: {},
  lang: (() => {
    let l = null;
    try { l = localStorage.getItem('mc_lang'); } catch (e) {}
    if (!l) { const m = /(?:^|; )mc_lang=(\w+)/.exec(document.cookie); l = m && m[1]; }
    if (!l) l = (navigator.language || '').toLowerCase().startsWith('pl') ? 'pl' : 'en';
    return l === 'pl' || l === 'en' ? l : 'en';
  })(),
  remember() {
    try { localStorage.setItem('mc_lang', this.lang); } catch (e) {}
    document.cookie = 'mc_lang=' + this.lang + '; path=/; max-age=31536000; SameSite=Lax';  // dla komunikatów serwera
  },
  locale() { return this.lang === 'pl' ? 'pl-PL' : 'en-GB'; },
  // tłumaczy stały HTML: węzły tekstowe oraz atrybuty placeholder i title
  translateDom(root) {
    if (this.lang === 'pl') return;
    const norm = s => s.replace(/\s+/g, ' ').trim();
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let n = walker.nextNode(); n; n = walker.nextNode()) {
      if (n.parentElement && ['SCRIPT', 'STYLE'].includes(n.parentElement.tagName)) continue;
      const hit = this.dict[norm(n.nodeValue)];
      if (hit !== undefined) n.nodeValue = n.nodeValue.match(/^\s*/)[0] + hit + n.nodeValue.match(/\s*$/)[0];
    }
    root.querySelectorAll('[placeholder],[title],[aria-label]').forEach(e => ['placeholder', 'title', 'aria-label'].forEach(a => {
      const v = e.getAttribute(a); if (v && this.dict[norm(v)] !== undefined) e.setAttribute(a, this.dict[norm(v)]);
    }));
  },
  async init(select) {
    this.remember();
    document.documentElement.lang = this.lang;
    if (this.lang !== 'pl') {
      try { this.dict = await (await fetch('/static/lang/' + this.lang + '.json' + (I18N_V ? '?v=' + I18N_V : ''))).json(); } catch (e) { console.error('i18n', e); }
      this.translateDom(document.body);
    }
    if (select) {
      Object.entries(this.names).forEach(([code, name]) => select.add(new Option(name, code, false, code === this.lang)));
      select.onchange = () => { this.lang = select.value; this.remember(); location.reload(); };
    }
  },
};
function t(text, values) {
  const out = I18N.dict[text] ?? text;
  return values ? out.replace(/\{(\w+)\}/g, (m, k) => k in values ? values[k] : m) : out;
}
