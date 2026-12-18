// Select text, comment on it. Comments live in comments.json, through scripts/comments.py.
(() => {
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const CSS_PAGE = `
#cm-toggle,#cm-add{position:fixed;z-index:5;font:500 .88rem var(--font-body);background:var(--panel);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:6px 12px;cursor:pointer}
#cm-toggle{top:12px;right:16px}
#cm-add{background:var(--accent);color:var(--bg);border-color:var(--accent)}
#cm-panel{position:fixed;z-index:4;top:0;right:0;width:340px;max-width:100vw;height:100%;overflow-y:auto;background:var(--panel);border-left:1px solid var(--line);padding:56px 16px 24px;font-size:.92rem;line-height:1.45}
#cm-panel blockquote{margin:0 0 8px;padding-left:10px;border-left:3px solid #e0a800;color:var(--muted);cursor:pointer;max-height:4.4em;overflow:hidden;overflow-wrap:anywhere}
#cm-panel .cm{padding:14px 0;border-bottom:1px solid var(--line)}
#cm-panel .cm.hit{background:color-mix(in srgb,#e0a800 14%,transparent)}
#cm-panel .resolved{opacity:.6}
#cm-panel .msg{margin:6px 0;white-space:pre-wrap;overflow-wrap:anywhere}
#cm-panel .msg b{font-weight:600}
#cm-panel .agent b{color:var(--accent)}
#cm-panel textarea{width:100%;min-height:64px;font:inherit;color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:6px;padding:8px;resize:vertical}
#cm-panel button{font:inherit;font-size:.85rem;background:none;border:0;color:var(--muted);text-decoration:underline;cursor:pointer;padding:4px 10px 4px 0}
#cm-panel .err{color:var(--accent)}
@media (min-width:1100px){body.cm-open .layout{margin-right:340px}}`;
const CSS_MARK = '::highlight(cm){background-color:rgba(224,168,0,.32)}';
document.head.append(el('style', {textContent: CSS_PAGE + CSS_MARK}));

const toggle = el('button', {id: 'cm-toggle', textContent: 'Comments'});
const add = el('button', {id: 'cm-add', textContent: 'Comment', hidden: true});
const compose = el('div'), list = el('div');
const panel = el('aside', {id: 'cm-panel', hidden: true}, compose, list);
document.body.append(panel, toggle, add);

let all = [], raw = '', online = false, picked = null, found = [];
const hooked = new WeakSet();

// The visible page: an article here, or the body of a framed explainer.
function scope() {
  const v = document.querySelector('[data-view]:not([hidden])'), f = v.querySelector('iframe');
  if (!f) return {page: v.dataset.view, root: v, win: window, x: 0, y: 0};
  const d = f.contentDocument;
  if (!d || !d.body || d.URL === 'about:blank') return null;
  const r = f.getBoundingClientRect();
  return {page: v.dataset.view, root: d.body, win: f.contentWindow, x: r.x, y: r.y};
}
function textNodes(root) {
  const w = root.ownerDocument.createTreeWalker(root, 4), out = [];
  while (w.nextNode()) if (!w.currentNode.parentElement.closest('script,style,annotation')) out.push(w.currentNode);
  return out;
}
function capture(root, range) {
  let text = '', a = -1, b = 0;
  for (const n of textNodes(root)) {
    if (range.intersectsNode(n)) {
      const s = n === range.startContainer ? range.startOffset : 0, e = n === range.endContainer ? range.endOffset : n.length;
      if (e > s) { if (a < 0) a = text.length + s; b = text.length + e; }
    }
    text += n.data;
  }
  if (a < 0 || !text.slice(a, b).trim()) return null;
  while (/\s/.test(text[a])) a++;
  while (/\s/.test(text[b - 1])) b--;
  let section = '';
  for (const h of root.querySelectorAll('h1,h2,h3')) if (range.comparePoint(h, 0) <= 0) section = h.textContent.trim();
  return {quote: text.slice(a, b), before: text.slice(Math.max(0, a - 40), a), section};
}
function locate(root, c) {
  const ns = textNodes(root), text = ns.map(n => n.data).join('');
  let best = -1, score = -1;
  for (let i = text.indexOf(c.quote); i >= 0; i = text.indexOf(c.quote, i + 1)) {
    let k = 0;
    while (k < c.before.length && text[i - 1 - k] === c.before[c.before.length - 1 - k]) k++;
    if (k > score) { score = k; best = i; }
  }
  if (best < 0) return null;
  const r = root.ownerDocument.createRange(), end = best + c.quote.length;
  let pos = 0, started = false;
  for (const n of ns) {
    if (!started && best < pos + n.length) { r.setStart(n, best - pos); started = true; }
    if (end <= pos + n.length) { r.setEnd(n, end - pos); break; }
    pos += n.length;
  }
  return r;
}

async function api(body) {
  const res = await fetch('/api/comments', body && {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  const data = await res.json();
  if (!res.ok) throw Error(data.error);
  return data;
}
async function send(body, box) {
  try { update(await api(body), true); return true; }
  catch (e) { box.querySelector('.err')?.remove(); box.append(el('div', {className: 'err', textContent: 'Not saved. Is the comment server running?'})); return false; }
}
function update(data, force) {
  const now = JSON.stringify(data);
  if (now === raw && online && !force) return;
  // never redraw under a half-written reply
  if (!force && [...list.querySelectorAll('textarea')].some(t => t.value)) return;
  raw = now; all = data; online = true; draw();
}
async function poll() {
  if (document.hidden) return;
  try { update(await api()); } catch { if (online || !raw) { online = false; raw = ' '; draw(); } }
}
function open(on) { panel.hidden = !on; document.body.classList.toggle('cm-open', on); }
function box(label, save) {
  const t = el('textarea', {placeholder: label, ariaLabel: label});
  const go = el('button', {textContent: 'Save'});
  const wrap = el('div', {}, t, go);
  go.onclick = () => t.value.trim() && save(t.value, wrap);
  t.onkeydown = e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) go.click(); };
  return {wrap, t};
}
function draw() {
  const s = scope(); if (!s) return;
  hook(s);
  const mine = all.filter(c => c.page === s.page), n = all.filter(c => c.status === 'open').length;
  toggle.textContent = online ? `Comments (${n})` : 'Comments off';
  found = []; list.replaceChildren();
  if (!online) list.append(el('p', {textContent: 'To comment, start the server and open the address it prints: ' + "__SERVE__"}));
  else if (!mine.length) list.append(el('p', {textContent: 'No comments on this page yet. Select some text to add one.'}));
  for (const c of [...mine].sort((a, b) => (a.status !== 'open') - (b.status !== 'open'))) {
    const r = locate(s.root, c), card = el('div', {className: 'cm ' + c.status});
    const q = el('blockquote', {textContent: c.quote, title: r ? 'Go to this text' : 'This text has changed since the comment'});
    q.onclick = () => r && r.startContainer.parentElement.scrollIntoView({block: 'center'});
    card.append(q);
    if (!r) card.append(el('small', {textContent: 'This text is no longer on the page.'}));
    for (const m of c.thread) card.append(el('div', {className: 'msg ' + m.by}, el('b', {textContent: m.by === 'user' ? 'You: ' : 'Agent: '}), m.text));
    const reply = el('button', {textContent: 'Reply'}), done = el('button', {textContent: c.status === 'open' ? 'Resolve' : 'Reopen'}), del = el('button', {textContent: 'Delete'});
    reply.onclick = () => { const b = box('Your reply', (text, w) => send({action: 'reply', id: c.id, text}, w)); reply.replaceWith(b.wrap); b.t.focus(); };
    done.onclick = () => send({action: 'status', id: c.id, status: c.status === 'open' ? 'resolved' : 'open'}, card);
    del.onclick = () => confirm('Delete this comment?') && send({action: 'delete', id: c.id}, card);
    card.append(reply, done, del); list.append(card);
    if (r && c.status === 'open') found.push({r, card});
  }
  const others = {};
  for (const c of all) if (c.page !== s.page && c.status === 'open') others[c.page] = (others[c.page] || 0) + 1;
  for (const [p, k] of Object.entries(others)) list.append(el('p', {}, el('a', {href: '#' + p, textContent: `${k} on "${document.querySelector(`.side a[href="#${p}"]`)?.textContent || p}"`})));
  if (s.win.Highlight) s.win.CSS.highlights.set('cm', new s.win.Highlight(...found.map(f => f.r)));
}
function hook(s) {
  const d = s.root.ownerDocument;
  if (hooked.has(d)) return;
  hooked.add(d);
  if (d !== document) d.head.append(Object.assign(d.createElement('style'), {textContent: CSS_MARK}));
  let timer;
  d.addEventListener('selectionchange', () => { clearTimeout(timer); timer = setTimeout(pick, 150); });
  d.addEventListener('scroll', () => add.hidden = true, true);
  d.addEventListener('click', e => {
    if (!d.getSelection().isCollapsed) return;
    const hit = found.find(f => f.r.startContainer.ownerDocument === d && [...f.r.getClientRects()].some(q => e.clientX >= q.left && e.clientX <= q.right && e.clientY >= q.top && e.clientY <= q.bottom));
    if (!hit) return;
    open(true); list.querySelectorAll('.hit').forEach(x => x.classList.remove('hit'));
    hit.card.classList.add('hit'); hit.card.scrollIntoView({block: 'nearest'});
  });
}
function pick() {
  add.hidden = true;
  const s = scope(); if (!s || !online) return;
  const sel = s.win.getSelection();
  if (sel.isCollapsed || !sel.rangeCount) return;
  const range = sel.getRangeAt(0);
  if (!s.root.contains(range.startContainer)) return;
  const got = capture(s.root, range); if (!got) return;
  picked = {...got, page: s.page};
  const r = range.getBoundingClientRect();
  add.hidden = false;
  add.style.left = Math.max(8, Math.min(s.x + r.left, innerWidth - 110)) + 'px';
  add.style.top = Math.max(8, Math.min(s.y + r.bottom + 8, innerHeight - 44)) + 'px';
}
add.onmousedown = e => e.preventDefault();
add.onclick = () => {
  const p = picked; add.hidden = true; open(true);
  const b = box('Your comment or question', async (text, w) => { if (await send({action: 'add', ...p, text}, w)) compose.replaceChildren(); });
  const cancel = el('button', {textContent: 'Cancel'}); cancel.onclick = () => compose.replaceChildren();
  b.wrap.append(cancel);
  compose.replaceChildren(el('blockquote', {textContent: p.quote}), b.wrap); b.t.focus();
};
toggle.onclick = () => open(panel.hidden);
addEventListener('hashchange', () => { add.hidden = true; setTimeout(draw); });
document.querySelectorAll('iframe').forEach(f => f.addEventListener('load', () => draw()));
poll(); setInterval(poll, 4000);
})();
