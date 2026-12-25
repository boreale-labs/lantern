// The home page as a small Lantern app (tools/live.py, site/README.md): its button reads the demo library this site
// serves, with the requests a console would send (SPEC.md § 21): the handshake, the pages of games, then each game's
// file, whose SHA-256 is computed here and compared with the one announced. Nothing starts by itself, nothing is
// kept and nothing leaves the site; the time said is the requests' and the checks', not the pauses between the steps.
// Without script the page already shows what comes out of it.
'use strict';

(function () {
  const root = document.getElementById('how');
  // SHA-256 needs a secure context: over plain HTTP the page stays as it was built.
  if (!root || !window.crypto || !crypto.subtle || !window.fetch) return;
  const T = root.dataset;
  const base = new URL(T.demo, location.href);
  const run = root.querySelector('.live-run');
  const said = root.querySelector('.live-said');
  const games = [...root.querySelectorAll('.live-games > li')];
  const step = (n) => { root.querySelector('#live-' + n).checked = true; };
  const label = run.textContent;
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const pause = (ms) => (calm ? Promise.resolve() : new Promise((done) => { setTimeout(done, ms); }));

  // ---- What went over the wire, shortened as tools/live.py shortens it.
  const span = (css, text) => { const s = document.createElement('span'); s.className = css; s.textContent = text; return s; };
  function compact(value, out) {
    if (Array.isArray(value)) {
      out.push('[');
      value.forEach((v, i) => { if (i) out.push(', '); compact(v, out); });
      out.push(']');
    } else if (value && typeof value === 'object') {
      out.push('{ ');
      Object.entries(value).forEach(([k, v], i) => { if (i) out.push(', '); out.push(span('k', JSON.stringify(k)), ': '); compact(v, out); });
      out.push(' }');
    } else out.push(typeof value === 'string' ? span('s', JSON.stringify(value)) : String(value));
    return out;
  }
  const lines = (doc, keys, indent) => keys.filter((k) => k in doc).flatMap((k) => [indent, span('k', JSON.stringify(k)), ': ', ...compact(doc[k], []), ',\n']);
  function show(n, path, parts) {
    const wire = root.querySelector('.wire-' + n);
    wire.querySelector('.req-line').textContent = 'GET ' + new URL(path, base).pathname.replace(/([0-9a-f]{12})[0-9a-f]{52}$/, '$1…');
    if (parts) wire.querySelector('.reply').replaceChildren(...parts);
  }

  let spent = 0;
  async function timed(work) {
    const start = performance.now();
    try { return await work(); } finally { spent += performance.now() - start; }
  }
  async function get(path) {
    const answer = await fetch(new URL(path, base), { credentials: 'omit', cache: 'no-store' });
    if (!answer.ok) throw new Error(String(answer.status));
    return answer;
  }
  const json = (path) => timed(async () => {
    const doc = await (await get(path)).json();
    if (doc.schema !== 1) throw new Error('schema');   // a newer schema is not read (SPEC.md § 3.2)
    return doc;
  });

  async function read() {
    spent = 0;
    games.forEach((li) => { li.className = 'waiting'; });
    step(1);
    const hello = await json('lantern.json');
    const on = Object.fromEntries(Object.entries(hello.features).filter(([, v]) => v));
    show(1, 'lantern.json', ['{\n', ...lines(hello, ['schema', 'name', 'versions', 'platforms'], '  '),
      '  ', span('k', '"features"'), ': ', ...compact(on, []), ',\n  …\n}']);
    await pause(1100);

    step(2);
    const found = [];
    for (let page = '1'; page; ) {
      const path = `v1/apps/${T.platform}/pages/${encodeURIComponent(page)}.json`;
      const doc = await json(path);
      if (page === '1') {
        show(2, path, ['{\n  ', span('k', '"items"'), ': [\n    {\n', ...lines(doc.items[0], ['name', 'version_name', 'size', 'format', 'sha256'], '      '),
          '      …\n    }, …\n  ],\n', ...lines(doc, ['total', 'next'], '  '), '  …\n}']);
      }
      found.push(...doc.items.filter((item) => item.type === 'base'));
      page = doc.next;
    }
    for (const li of games) {
      if (found.some((item) => item.title_id === li.dataset.id)) li.className = 'listed';
      await pause(90);
    }
    await pause(900);

    step(3);
    let checked = 0;
    for (const item of found) {
      const [bytes, sum] = await timed(async () => {
        const file = await (await get(item.file)).arrayBuffer();
        return [file.byteLength, new Uint8Array(await crypto.subtle.digest('SHA-256', file))];
      });
      const hex = [...sum].map((b) => b.toString(16).padStart(2, '0')).join('');
      show(3, item.file);
      root.querySelector('.announced').textContent = item.sha256;
      root.querySelector('.computed').textContent = hex;
      if (hex !== item.sha256 || bytes !== item.size) throw new Error('sha256');
      const li = games.find((g) => g.dataset.id === item.title_id);
      if (li) li.className = 'checked';
      checked += 1;
      await pause(260);
    }
    said.textContent = T.done.replace('{n}', checked).replace('{ms}', Math.max(1, Math.round(spent)));
  }

  run.addEventListener('click', async () => {
    if (run.getAttribute('aria-disabled') === 'true') return;
    run.setAttribute('aria-disabled', 'true');
    window.borealeCount?.('run', 'demo');
    run.textContent = T.busy;
    said.textContent = '';
    try { await read(); } catch (e) {
      games.forEach((li) => { li.className = ''; });
      said.textContent = T.failed;
    }
    run.removeAttribute('aria-disabled');
    run.textContent = label;
  });
  root.querySelector('.live-go').hidden = false;
})();

// An address that names a question of the page (#own, #licences, #privacy) opens it.
(function () {
  const open = () => {
    const target = location.hash.length > 1 && document.getElementById(location.hash.slice(1));
    if (target && target.tagName === 'DETAILS') { target.open = true; target.scrollIntoView(); }
  };
  addEventListener('hashchange', open);
  open();
})();
