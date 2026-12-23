"""What runs inside the software's page while a person shows the export once: it reports each click and typed field.

The report goes to the Connector on the same computer (a Playwright binding), never to a server. For every element it
gives the steadiest way to find it again: a test id, a fixed id or name, its exact words, and only then its place."""

SCRIPT = r"""
(() => {
  if (window.__sentriaTeach) return;
  window.__sentriaTeach = true;
  const tidy = s => (s || '').replace(/\s+/g, ' ').trim();
  const steady = v => v && v.length < 60 && !/\d{3,}|^:|[0-9a-f]{8,}|^(radix|mui|headlessui|react)/i.test(v);
  const quote = v => v.replace(/\\/g, '\\\\').replace(/"/g, '\\"');
  const seen = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden'; };
  const only = css => { try { return document.querySelectorAll(css).length === 1; } catch { return false; } };
  const words = el => el.tagName === 'INPUT' ? (/^(submit|button)$/.test(el.type) ? tidy(el.value) : '') : tidy(el.innerText);
  const sameWords = text => [...document.querySelectorAll('body *')].filter(e => !/^(SCRIPT|STYLE)$/.test(e.tagName) && words(e) === text && ![...e.children].some(c => words(c) === text)).length;
  const place = el => {
    const parts = [];
    for (let e = el; e && e !== document.documentElement; e = e.parentElement) {
      const same = e.parentElement ? [...e.parentElement.children].filter(x => x.tagName === e.tagName) : [e];
      parts.unshift(e.tagName.toLowerCase() + (same.length > 1 ? `:nth-of-type(${same.indexOf(e) + 1})` : ''));
    }
    return 'css=html > ' + parts.join(' > ');
  };
  const find = el => {
    for (const a of ['data-testid', 'data-test', 'id', 'name', 'aria-label', 'placeholder', 'autocomplete']) {
      const v = el.getAttribute(a), css = `${el.tagName.toLowerCase()}[${a}="${quote(v || '')}"]`;
      if (steady(v) && only(css)) return css;
    }
    const text = words(el);
    if (text && text.length <= 40 && !/\d{3,}/.test(text) && sameWords(text) === 1) return `text="${quote(text)}"`;
    if (el.type === 'password' && only('input[type="password"]')) return 'input[type="password"]';
    return place(el);
  };
  const digits = () => [...document.querySelectorAll('button, [role=button], a, td, div, span')].filter(e => /^\d$/.test(words(e)) && seen(e) && !e.children.length).length;
  // One-digit boxes: some say maxlength=1, others are only narrow and hold one character.
  const isBox = el => el.tagName === 'INPUT' && !/^(button|submit|checkbox|radio|file|hidden)$/.test(el.type) && (el.maxLength === 1 || (el.getBoundingClientRect().width < 90 && el.value.length <= 1));
  const boxes = () => [...document.querySelectorAll('input')].filter(e => seen(e) && isBox(e)).length;
  const asking = () => [...document.querySelectorAll('input[type=password]')].some(seen) || boxes() >= 4 || digits() >= 10;
  const tell = m => window.sentriaSeen({ ...m, host: location.hostname, top: window.top === window, asking: asking() });
  const field = el => el.matches?.('input:not([type=button]):not([type=submit]):not([type=checkbox]):not([type=radio]):not([type=file]), textarea');
  document.addEventListener('input', e => {
    const el = e.composedPath()[0];
    if (!e.isTrusted || !field(el)) return;
    const pin = isBox(el) && boxes() >= 4;
    tell({ kind: 'typed', selector: find(el), value: el.value, secret: el.type === 'password' && !pin, box: pin,
           number: /numeric|tel|number/.test(el.inputMode + el.type) || el.autocomplete === 'one-time-code' });
  }, true);
  document.addEventListener('change', e => {
    const el = e.composedPath()[0];
    if (e.isTrusted && el.tagName === 'SELECT') tell({ kind: 'select', selector: find(el), value: tidy(el.selectedOptions[0]?.label) });
  }, true);
  document.addEventListener('keydown', e => {
    const el = e.composedPath()[0];
    if (e.isTrusted && e.key === 'Enter' && field(el)) tell({ kind: 'enter', selector: find(el) });
  }, true);
  document.addEventListener('click', e => {
    if (!e.isTrusted) return;
    const hit = e.composedPath()[0], el = hit.closest?.('a, button, [role=button], [role=menuitem], [role=link], [role=tab], [role=option], label, li, [onclick], input, select') || hit;
    if (field(el) || el.tagName === 'SELECT' || el.tagName === 'HTML' || el.tagName === 'BODY') return;
    const text = words(el).slice(0, 60);
    tell({ kind: 'click', keyed: e.detail === 0, selector: find(el), text: text || tidy(el.getAttribute('aria-label') || el.title || ''), digit: /^\d$/.test(words(hit)) && digits() >= 10 ? words(hit) : '' });
  }, true);
})();
"""
