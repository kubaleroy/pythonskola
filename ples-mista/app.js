(() => {
  // Where the server is. Empty = same server that serves this page.
  // When the page is hosted elsewhere, open it as  index.html?api=https://muj-server.cz
  const params = new URLSearchParams(location.search);
  const API = (params.get('api') || '').replace(/\/$/, '');
  const SVGNS = 'http://www.w3.org/2000/svg';
  const $ = (id) => document.getElementById(id);

  let token = localStorage.getItem('ples-token');
  if (!token) {
    const b = new Uint8Array(18); crypto.getRandomValues(b);
    token = Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('');
    localStorage.setItem('ples-token', token);
  }

  // Access code (when the server has PLES_CODE): the class link is https://…/?k=CODE.
  // The code is remembered on this device and taken out of the address bar,
  // so it doesn't end up in screenshots or in links people copy.
  let code = params.get('k') || localStorage.getItem('ples-code') || '';
  if (params.has('k')) {
    localStorage.setItem('ples-code', code);
    params.delete('k');
    history.replaceState(null, '', location.pathname + (params.toString() ? `?${params}` : '') + location.hash);
  }
  const baseHeaders = () => ({ 'X-Token': token, ...(code ? { 'X-Code': code } : {}) });

  // Shows the code box; resolves once a code has been typed in.
  let codeReady = null;
  function needCode() {
    $('codebox').hidden = false;
    if (!codeReady) codeReady = new Promise((resolve) => {
      $('code-form').onsubmit = (e) => {
        e.preventDefault();
        const v = $('code-in').value.trim();
        if (!v) return;
        code = v; localStorage.setItem('ples-code', v);
        $('codebox').hidden = true; codeReady = null; resolve();
      };
    });
    return codeReady;
  }

  let layout = null;
  let state = { version: 0, seats: {}, mine: [], locked: false, maxSeats: 10 };
  let floorIdx = Number(localStorage.getItem('ples-floor') || 0);
  let openTable = null;          // table id shown in the sheet
  let adminKey = sessionStorage.getItem('ples-admin') || '';
  const tableIndex = {};         // id -> {table, floor, floorIdx}

  // ---------- helpers ----------
  const el = (tag, attrs = {}, parent) => {
    const n = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (parent) parent.appendChild(n);
    return n;
  };
  const initials = (name) => name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join('');
  const seatIds = (t) => Array.from({ length: t.seats }, (_, i) => `${t.id}-${i + 1}`);
  const seatLabel = (sid) => { const [t, n] = sid.split('-'); return `stůl ${t}, židle ${n}`; };
  const where = (sid) => `${tableIndex[sid.split('-')[0]].floor.name === 'Balkon' ? 'balkon · ' : ''}stůl ${sid.replace('-', '/')}`;
  const freeWord = (n) => (n === 1 ? 'volné' : n >= 2 && n <= 4 ? 'volná' : 'volných');
  const listky = (n) => (n === 1 ? '1 lístek' : n >= 2 && n <= 4 ? `${n} lístky` : `${n} lístků`);
  const norm = (s) => String(s || '').replace(/\s+/g, ' ').trim().toLocaleLowerCase('cs');

  // ---------- names and tickets ----------
  // With a ticket list on the server, everyone picks their name from it and may hold
  // as many seats as they have seated tickets. Without one, the name is typed freely.
  const ticketMode = () => Array.isArray(state.tickets);
  const getName = () => (ticketMode() ? $('name-pick').value : $('name').value.replace(/\s+/g, ' ').trim());
  const ticketsOf = (name) => { const p = (state.tickets || []).find((x) => norm(x.n) === norm(name)); return p ? p.s : null; };
  const allowance = () => (ticketMode() ? ticketsOf(getName()) || 0 : state.maxSeats);

  let namesSig = '';
  function renderNames() {
    const on = ticketMode();
    $('name').hidden = on; $('name-pick').hidden = !on;
    $('sheet-name').hidden = on; $('sheet-name-pick').hidden = !on;
        if (!on) { $('ticketinfo').hidden = true; return; }
    const people = [...state.tickets].sort((a, b) => a.n.localeCompare(b.n, 'cs'));
    const sig = JSON.stringify(people);
    if (sig !== namesSig) {
      namesSig = sig;
      const wanted = $('name-pick').value || localStorage.getItem('ples-name') || '';
      for (const sel of [$('name-pick'), $('sheet-name-pick')]) {
        sel.length = 1;  // keep "— vyber své jméno —"
        for (const p of people) sel.add(new Option(`${p.n} (${listky(p.s)})`, p.n));
      }
      const match = people.find((p) => norm(p.n) === norm(wanted));
      $('name-pick').value = match ? match.n : '';
    }
    const name = getName(), n = ticketsOf(name);
    const info = $('ticketinfo');
    info.hidden = !name;
    if (name) {
      info.className = 'ticketinfo' + (n ? '' : ' warn');
      info.textContent = n ? `Vybráno ${state.mine.length} z ${n}` : 'Nemáš lístky. ';
      if (!n && state.ticketsForm) {
        const a = document.createElement('a');
        a.href = state.ticketsForm; a.target = '_blank'; a.rel = 'noopener noreferrer';
        a.textContent = 'Zapsat lístky ↗';
        info.appendChild(a);
      }
    }
  }

  // "Write down your tickets first": shown instead of booking when someone has none or too few.
  function showTickets(message) {
    $('tix-msg').textContent = message;
    const form = $('tix-form');
    form.hidden = !state.ticketsForm;
    if (state.ticketsForm) form.href = state.ticketsForm;
    if ($('sheet').open) $('sheet').close();
    if (!$('tix').open) $('tix').showModal();
  }
  $('tix-close').onclick = () => $('tix').close();
  $('tix').addEventListener('click', (e) => { if (e.target === $('tix')) $('tix').close(); });
  $('tix-check').onclick = async () => {
    const before = ticketsOf(getName()) || 0;
    try {
      apply(await api('/api/tickets/refresh', { method: 'POST', body: {} }));
      const now = ticketsOf(getName()) || 0;
      if (now > before) { $('tix').close(); toast(`Máš ${listky(now)}.`); }
      else toast('Zatím nic, zkus to za pár minut.', true);
    } catch (e) { toast(e.message, true); }
  };
  function ticketProblem(adding) {
    if (!ticketMode()) return '';
    const name = getName(), n = ticketsOf(name) || 0;
    if (!n) return 'Nemáš zapsané lístky.';
    if (adding && state.mine.length >= n) {
      return `Všechny tvoje lístky (${n}) už mají místo.`;
    }
    return '';
  }

  let toastTimer;
  function toast(msg, err = false) {
    const t = $('toast'); t.textContent = msg; t.className = 'show' + (err ? ' err' : '');
    clearTimeout(toastTimer); toastTimer = setTimeout(() => (t.className = err ? 'err' : ''), 3500);
  }

  async function api(path, opts = {}) {
    const headers = { ...baseHeaders(), ...(opts.body ? { 'Content-Type': 'application/json' } : {}), ...(opts.headers || {}) };
    const r = await fetch(API + path, { ...opts, headers, body: opts.body ? JSON.stringify(opts.body) : undefined });
    const data = await r.json().catch(() => ({}));
    if (data.code === 'access') needCode();
    if (!r.ok) throw Object.assign(new Error(data.error || `Chyba serveru (${r.status})`), { code: data.code });
    return data;
  }

  // Chair positions in the table's own coordinates: half on each long side.
  function chairPositions(t, size) {
    const per = Math.ceil(t.seats / 2), out = [];
    const vertical = t.h >= t.w, len = vertical ? t.h : t.w, off = (vertical ? t.w : t.h) / 2 + size * 0.75;
    for (let i = 0; i < t.seats; i++) {
      const side = i < per ? -1 : 1, k = i < per ? i : i - per, cnt = i < per ? per : t.seats - per;
      const along = -len / 2 + (len * (k + 0.5)) / cnt;
      out.push(vertical ? [side * off, along] : [along, side * off]);
    }
    return out;
  }

  // ---------- map: drawing ----------
  const svg = $('map');

  function drawMap() {
    const floor = layout.floors[floorIdx];
    svg.textContent = '';
    const defs = el('defs', {}, svg);
    const hatch = el('pattern', { id: 'hatch', width: 8, height: 8, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)' }, defs);
    el('rect', { width: 8, height: 8, class: 'hatch-bg' }, hatch);
    el('line', { x1: 0, y1: 0, x2: 0, y2: 8, class: 'hatch-line' }, hatch);
    const steps = el('pattern', { id: 'steps', width: 5, height: 5, patternUnits: 'userSpaceOnUse' }, defs);
    el('rect', { width: 5, height: 5, class: 'steps-bg' }, steps);
    el('line', { x1: 0, y1: 0, x2: 5, y2: 0, class: 'steps-line' }, steps);

    for (const d of floor.decor) {
      if (d.type === 'area') {
        el('polygon', { points: d.points, class: `area ${d.cls}` }, svg);
        if (d.label) {
          const xy = d.points.split(' ').map((p) => p.split(',').map(Number));
          const cx = xy.reduce((s, p) => s + p[0], 0) / xy.length, cy = xy.reduce((s, p) => s + p[1], 0) / xy.length;
          el('text', { x: cx, y: cy, class: `alabel ${d.cls}` }, svg).textContent = d.label;
        }
      } else if (d.type === 'label') {
        el('text', { x: d.x, y: d.y, class: `glabel g-${d.group}` }, svg).textContent = d.text;
      } else if (d.type === 'split') {  // a line between places on different floors
        el('polyline', { points: d.points, class: 'split' }, svg);
        if (d.label) el('text', { class: 'slabel', transform: `translate(${d.x} ${d.y}) rotate(${d.rot || 0})` }, svg).textContent = d.label;
      }
    }

    const cs = floor.chair || 6;
    for (const t of floor.tables) {
      const g = el('g', { transform: `translate(${t.x} ${t.y}) rotate(${t.rot || 0})` }, svg);
      const chairs = chairPositions(t, cs);
      const upright = t.rot ? `rotate(${-t.rot})` : '';
      if (!t.pick) {
        g.setAttribute('class', `ctx g-${t.group || 'x'}`);
        for (const [cx, cy] of chairs) el('rect', { x: cx - cs / 2, y: cy - cs / 2, width: cs, height: cs, rx: cs / 4, class: 'c' }, g);
        el('rect', { x: -t.w / 2, y: -t.h / 2, width: t.w, height: t.h, rx: 1.5, class: 't' }, g);
        el('text', { class: 'cid', transform: upright }, g).textContent = t.id;
        continue;
      }
      g.setAttribute('class', 'tbl');
      g.dataset.table = t.id;
      g.setAttribute('role', 'button');
      g.setAttribute('tabindex', '0');
      g.setAttribute('aria-label', `Stůl ${t.id}`);
      const pad = cs * 1.6;
      el('rect', { x: -t.w / 2 - pad, y: -t.h / 2 - pad, width: t.w + 2 * pad, height: t.h + 2 * pad, class: 'hit' }, g);
      el('rect', { x: -t.w / 2, y: -t.h / 2, width: t.w, height: t.h, rx: 2, class: 't' }, g);
      chairs.forEach(([cx, cy], i) => {
        const sid = `${t.id}-${i + 1}`;
        const c = el('rect', { x: cx - cs / 2, y: cy - cs / 2, width: cs, height: cs, rx: cs / 4, class: 'chair', 'data-seat': sid }, g);
        el('text', { x: cx, y: cy, class: 'ini', 'data-ini': sid, transform: t.rot ? `rotate(${-t.rot} ${cx} ${cy})` : '' }, g);
        c.appendChild(el('title', {})).textContent = seatLabel(sid);
      });
      el('text', { class: 'id', transform: upright }, g).textContent = t.id;
      g.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openSheet(t.id); } });
    }
    paintMap();
  }

  // ---------- map: pan and zoom ----------
  let view = null;              // the part of the floor that is shown, in map units
  const views = {};             // remembered per floor
  const bounds = () => { const [x, y, w, h] = layout.floors[floorIdx].viewBox.split(' ').map(Number); return { x, y, w, h }; };
  const aspect = () => (svg.clientHeight || 1) / (svg.clientWidth || 1);
  const scale = () => svg.clientWidth / view.w;   // screen pixels per map unit

  function clampView() {
    const b = bounds(), ar = aspect();
    const maxW = Math.max(b.w, b.h / ar) * 1.05, minW = 90;
    view.w = Math.min(maxW, Math.max(minW, view.w));
    view.h = view.w * ar;
    const cx = Math.min(b.x + b.w, Math.max(b.x, view.x + view.w / 2));
    const cy = Math.min(b.y + b.h, Math.max(b.y, view.y + view.h / 2));
    view.x = cx - view.w / 2; view.y = cy - view.h / 2;
  }
  function applyView() {
    clampView();
    svg.setAttribute('viewBox', `${view.x} ${view.y} ${view.w} ${view.h}`);
    svg.classList.toggle('zoomed-out', scale() < 1.15);
    views[floorIdx] = { ...view };
  }
  function fitRect(r, pad = 0) {
    const ar = aspect();
    let w = r.w + 2 * pad, h = r.h + 2 * pad;
    if (h / w > ar) w = h / ar; else h = w * ar;
    view = { x: r.x + r.w / 2 - w / 2, y: r.y + r.h / 2 - h / 2, w, h };
    applyView();
  }
  const fitAll = () => fitRect(bounds());
  const fitOurs = () => { const f = layout.floors[floorIdx].focus; f ? fitRect({ x: f[0], y: f[1], w: f[2], h: f[3] }) : fitAll(); };
  function zoomAt(factor, px, py) {
    view.x = px - (px - view.x) / factor; view.y = py - (py - view.y) / factor;
    view.w /= factor; view.h /= factor;
    applyView();
  }
  const zoomCenter = (factor) => zoomAt(factor, view.x + view.w / 2, view.y + view.h / 2);
  function toMap(clientX, clientY) {
    const r = svg.getBoundingClientRect();
    return [view.x + ((clientX - r.left) / r.width) * view.w, view.y + ((clientY - r.top) / r.height) * view.h];
  }
  function showTableOnMap(tid) {
    const { table } = tableIndex[tid];
    const w = Math.max(view.w, 120);
    view = { x: table.x - w / 2, y: table.y - (w * aspect()) / 2, w, h: w * aspect() };
    applyView();
  }

  // Drag to move, pinch or wheel to zoom, tap a table to open it.
  const pointers = new Map();
  let moved = false, pinch = null;
  svg.addEventListener('pointerdown', (e) => {
    svg.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY });
    if (pointers.size === 1) moved = false;
    if (pointers.size === 2) {
      const [a, b] = [...pointers.values()];
      pinch = { dist: Math.hypot(a.x - b.x, a.y - b.y), view: { ...view }, mid: toMap((a.x + b.x) / 2, (a.y + b.y) / 2) };
      moved = true;
    }
  });
  svg.addEventListener('pointermove', (e) => {
    const p = pointers.get(e.pointerId);
    if (!p) return;
    const r = svg.getBoundingClientRect();
    if (pointers.size === 1) {
      if (!moved && Math.hypot(e.clientX - p.x0, e.clientY - p.y0) > 6) moved = true;
      if (moved) {
        view.x -= ((e.clientX - p.x) / r.width) * view.w;
        view.y -= ((e.clientY - p.y) / r.height) * view.h;
        applyView();
      }
    }
    p.x = e.clientX; p.y = e.clientY;
    if (pointers.size === 2 && pinch) {
      const [a, b] = [...pointers.values()];
      const f = Math.hypot(a.x - b.x, a.y - b.y) / pinch.dist;
      const fx = ((a.x + b.x) / 2 - r.left) / r.width, fy = ((a.y + b.y) / 2 - r.top) / r.height;
      view.w = pinch.view.w / f; view.h = pinch.view.h / f;
      view.x = pinch.mid[0] - fx * view.w; view.y = pinch.mid[1] - fy * view.h;
      applyView();
    }
  });
  const endPointer = (e) => {
    if (!pointers.has(e.pointerId)) return;
    pointers.delete(e.pointerId);
    if (pointers.size < 2) pinch = null;
    if (e.type !== 'pointerup' || moved || pointers.size) return;
    // a tap
    const hit = document.elementFromPoint(e.clientX, e.clientY);
    const g = hit && hit.closest && hit.closest('.tbl');
    if (scale() < 1.15) zoomAt(2.4, ...toMap(e.clientX, e.clientY));   // too small to aim: zoom in first
    else if (g) openSheet(g.dataset.table);
  };
  svg.addEventListener('pointerup', endPointer);
  svg.addEventListener('pointercancel', endPointer);
  svg.addEventListener('wheel', (e) => { e.preventDefault(); zoomAt(e.deltaY < 0 ? 1.25 : 0.8, ...toMap(e.clientX, e.clientY)); }, { passive: false });
  $('zoom-in').onclick = () => zoomCenter(1.5);
  $('zoom-out').onclick = () => zoomCenter(1 / 1.5);
  $('zoom-all').onclick = fitAll;
  $('zoom-ours').onclick = fitOurs;
  let resizeTimer;
  window.addEventListener('resize', () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (!view) return;
      const cx = view.x + view.w / 2, cy = view.y + view.h / 2;
      view.h = view.w * aspect(); view.x = cx - view.w / 2; view.y = cy - view.h / 2;
      applyView();
    }, 100);
  });

  // ---------- seat helpers ----------
  const who = (sid) => { const s = state.seats[sid]; return s ? (s.g || s.n) : ''; };
  const openPeople = new Set();  // students whose seat list is expanded
  const whoLong = (sid) => { const s = state.seats[sid]; return s ? (s.g ? `${s.g} (${s.n})` : s.n) : ''; };
  const isMine = (sid) => state.mine.includes(sid);
  const freeAt = (t) => seatIds(t).filter((s) => !state.seats[s]).length;

  function paintMap() {
    svg.querySelectorAll('.chair').forEach((c) => {
      const sid = c.dataset.seat, w = who(sid);
      c.setAttribute('class', 'chair' + (isMine(sid) ? ' mine' : w ? ' taken' : ''));
      c.querySelector('title').textContent = seatLabel(sid) + (w ? ` – ${whoLong(sid)}` : ' – volné');
      svg.querySelector(`[data-ini="${sid}"]`).textContent = w ? initials(state.seats[sid].n) : '';  // who booked it
    });
    const hasSeats = state.mine.length > 0;
    svg.querySelectorAll('.tbl').forEach((g) => {
      const tid = g.dataset.table, { table } = tableIndex[tid];
      g.classList.toggle('full', freeAt(table) === 0);
      g.classList.toggle('sel', tid === openTable);
      g.classList.toggle('minet', seatIds(table).some(isMine));
    });
  }

  function drawTabs() {
    const tabs = $('tabs'); tabs.textContent = '';
    layout.floors.forEach((f, i) => {
      const all = f.tables.filter((t) => t.pick).flatMap(seatIds);
      const free = all.filter((s) => !state.seats[s]).length;
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'tab'; b.setAttribute('role', 'tab'); b.setAttribute('aria-selected', i === floorIdx);
      const nm = document.createElement('span'); nm.textContent = f.name;
      const sm = document.createElement('small'); sm.textContent = `${free} z ${all.length} volných`;
      b.append(nm, sm);
      b.onclick = () => {
        if (i === floorIdx) return;
        floorIdx = i; localStorage.setItem('ples-floor', i);
        drawTabs(); drawMap(); renderChips();
        if (views[i]) { view = { ...views[i] }; applyView(); } else fitOurs();
      };
      tabs.appendChild(b);
    });
  }

  // The bookable tables of this floor as buttons: easier than aiming at the map on a phone.
  function renderChips() {
    const box = $('chips'); box.textContent = '';
    const hasSeats = state.mine.length > 0;
    const tables = layout.floors[floorIdx].tables.filter((t) => t.pick).sort((a, b) => a.id - b.id);
    for (const t of tables) {
      const free = freeAt(t);
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'chip' + (seatIds(t).some(isMine) ? ' mine' : free ? '' : ' full');
      const n = document.createElement('b'); n.textContent = t.id;
      const s = document.createElement('span'); s.textContent = free ? `${free} ${freeWord(free)}` : 'plno';
      b.append(n, s);
      b.title = `Stůl ${t.id}`;
      b.onclick = () => { showTableOnMap(t.id); openSheet(t.id); };
      box.appendChild(b);
    }
  }

  // ---------- side panel ----------
  function renderSide() {
    const all = Object.keys(tableIndex).flatMap((id) => seatIds(tableIndex[id].table));
    const taken = all.filter((s) => state.seats[s]).length;
    $('s-free').textContent = all.length - taken;
    $('s-taken').textContent = taken;
    $('s-bar').style.width = `${all.length ? (100 * taken) / all.length : 0}%`;

    const box = $('mine');
    box.textContent = '';
    if (!state.mine.length) {
      box.className = 'mine';
      box.textContent = state.locked ? 'Výběr míst je uzavřený.' : 'Zatím nemáš místo.';
    } else {
      box.className = 'mine has';
      const head = document.createElement('div'); head.className = 'minehead';
      const n = state.mine.length;
      head.textContent = n === 1 ? 'Tvoje místo' : `Tvoje místa (${n})`;
      box.appendChild(head);
      const ul = document.createElement('ul'); ul.className = 'myseats';
      for (const sid of state.mine) {
        const li = document.createElement('li');
        const w = document.createElement('button'); w.type = 'button'; w.className = 'where';
        w.textContent = where(sid); w.title = 'Ukázat v plánku';
        w.onclick = () => showTable(sid.split('-')[0]);
        const nm = document.createElement('button'); nm.type = 'button'; nm.className = 'guest';
        const s = state.seats[sid];
        nm.textContent = s.g || `${s.n} (ty)`;
        nm.title = 'Změnit, kdo tu sedí';
        nm.onclick = () => editGuest(sid);
        const x = document.createElement('button'); x.type = 'button'; x.className = 'rm'; x.textContent = '✕';
        x.title = 'Uvolnit toto místo'; x.setAttribute('aria-label', `Uvolnit ${seatLabel(sid)}`);
        x.onclick = () => release(sid);
        if (state.locked) { x.hidden = true; nm.disabled = true; }
        li.append(w, nm, x);
        ul.appendChild(li);
      }
      box.appendChild(ul);
      if (!state.locked) {
        const p = document.createElement('p'); p.className = 'tip';
        const max = allowance();
        p.textContent = n < max
          ? `Můžeš přidat ještě ${max - n}.`
          : n > max && ticketMode() ? `Máš víc míst než lístků (${max}), uvolni ${n - max}.` : '';
        if (p.textContent) box.appendChild(p);
      }
    }

    // one row per student; click to see their seats
    const q = $('search').value.trim().toLocaleLowerCase('cs');
    const lc = (x) => x.toLocaleLowerCase('cs');
    const groups = new Map();
    for (const sid of Object.keys(state.seats)) {
      if (!tableIndex[sid.split('-')[0]]) continue;
      const n = state.seats[sid].n;
      if (!groups.has(n)) groups.set(n, []);
      groups.get(n).push(sid);
    }
    const byTable = (a, b) => a.localeCompare(b, 'cs', { numeric: true });
    const people = [...groups]
      .map(([name, sids]) => ({ name, sids: sids.sort(byTable) }))
      .filter((g) => !q || lc(g.name).includes(q)
        || g.sids.some((sid) => sid.split('-')[0] === q || lc(state.seats[sid].g || '').includes(q)))
      .sort((a, b) => a.name.localeCompare(b.name, 'cs'));
    const ul = $('people'); ul.textContent = '';
    if (!people.length) {
      const li = document.createElement('li'); li.className = 'empty';
      li.textContent = q ? 'Nikdo takový.' : 'Zatím nikdo.';
      ul.appendChild(li);
    }
    for (const g of people) {
      const li = document.createElement('li');
      const d = document.createElement('details');
      if (g.sids.some(isMine)) d.className = 'me';
      d.open = openPeople.has(g.name) || (!!q && !lc(g.name).includes(q));
      const sum = document.createElement('summary');
      const nm = document.createElement('span'); nm.textContent = g.name;
      const k = g.sids.length;
      const cnt = document.createElement('span'); cnt.className = 'count';
      cnt.textContent = `${k} ${k === 1 ? 'místo' : k < 5 ? 'místa' : 'míst'}`;
      sum.append(nm);
      const pt = payTag(g.name);
      if (pt) sum.append(pt);
      sum.append(cnt);
      sum.onclick = () => { if (d.open) openPeople.delete(g.name); else openPeople.add(g.name); };  // before it toggles
      const seats = document.createElement('ul'); seats.className = 'pseats';
      for (const sid of g.sids) {
        const row = document.createElement('li');
        const w = document.createElement('span'); w.className = 'where'; w.textContent = where(sid);
        const who = document.createElement('span'); who.textContent = state.seats[sid].g || g.name;
        row.append(w, who);
        row.onclick = () => showTable(sid.split('-')[0]);
        seats.appendChild(row);
      }
      d.append(sum, seats);
      li.appendChild(d);
      ul.appendChild(li);
    }
  }

  // who paid: set by the admin, shown to everyone as a small tag (notes stay in the admin window)
  const PAID = { yes: 'zaplaceno', part: 'částečně' };
  function payTag(name) {
    const st = (state.paid || {})[name];
    if (!PAID[st]) return null;
    const t = document.createElement('span'); t.className = `paytag ${st}`; t.textContent = PAID[st];
    return t;
  }

  function showTable(tid) {
    const info = tableIndex[tid];
    if (info.floorIdx !== floorIdx) { floorIdx = info.floorIdx; localStorage.setItem('ples-floor', floorIdx); drawTabs(); drawMap(); renderChips(); }
    showTableOnMap(tid);
    const g = svg.querySelector(`[data-table="${tid}"]`);
    g.classList.remove('flash'); void g.getBBox(); g.classList.add('flash');
    $('mapcard').scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  // ---------- sheet ----------
  function openSheet(tid) {
    openTable = tid;
    $('sheet-guest').value = '';
    renderSheet();
    if (!$('sheet').open) $('sheet').showModal();
    paintMap();
  }

  function seatButton(sid, n) {
    const w = who(sid), mine = isMine(sid), hasSeats = state.mine.length > 0;
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'seat ' + (mine ? 'mine' : w ? 'taken' : 'free');
    const s1 = document.createElement('small'); s1.textContent = `Židle ${n}`;
    const s2 = document.createElement('span');
    if (mine) s2.textContent = state.seats[sid].g || `${state.seats[sid].n} (ty)`;
    else if (w) s2.textContent = whoLong(sid);
    else if (adminPick && adminKey) s2.textContent = adminPick.from ? 'Přesunout sem' : `Sem: ${adminPick.guest || adminPick.name}`;
    else if (state.locked) s2.textContent = 'volné';
    else if (!hasSeats) s2.textContent = 'Vybrat';
    else if (state.mine.length >= allowance()) s2.textContent = 'volné';
    else s2.textContent = '+ Přidat';
    b.append(s1, s2);
    if (!w && adminPick && adminKey) b.onclick = () => adminPlace(sid);
    else if (!w && !state.locked) b.onclick = () => claim(sid);
    if (mine && !state.locked) {
      const a = document.createElement('button'); a.type = 'button'; a.className = 'adm'; a.textContent = 'uvolnit';
      a.onclick = (e) => { e.stopPropagation(); release(sid); };
      b.appendChild(a);
    } else if (w && adminKey) {
      const a = document.createElement('button'); a.type = 'button'; a.className = 'adm'; a.textContent = 'uvolnit (správce)';
      a.onclick = (e) => { e.stopPropagation(); adminRelease(sid, whoLong(sid)); };
      const m = document.createElement('button'); m.type = 'button'; m.className = 'adm ok'; m.textContent = 'přesunout';
      m.onclick = (e) => { e.stopPropagation(); startPick({ from: sid }); };
      b.append(a, m);
    }
    return b;
  }

  function renderSheet() {
    if (!openTable) return;
    const { table, floor } = tableIndex[openTable];
    const hasSeats = state.mine.length > 0;
    const free = freeAt(table);
    $('sheet-title').textContent = `Stůl ${table.id}`;
    $('sheet-note').textContent = `${floor.name} · ${free ? `${free} z ${table.seats} židlí ${freeWord(free)}` : 'stůl je plný'}`
      + (state.locked ? ' · výběr je uzavřený' : '');
    $('sheet-namefield').hidden = !!getName();
    const canAdd = !state.locked && hasSeats && free > 0 && state.mine.length < allowance();
    $('sheet-guestfield').hidden = !canAdd;

    // chairs drawn on both sides of the table, like in the hall
    const ids = seatIds(table), per = Math.ceil(ids.length / 2);
    const left = $('sheet-left'), right = $('sheet-right');
    left.textContent = ''; right.textContent = '';
    ids.forEach((sid, i) => (i < per ? left : right).appendChild(seatButton(sid, i + 1)));
    $('sheet-table').textContent = table.id;
  }

  $('sheet').addEventListener('close', () => { openTable = null; paintMap(); });
  $('sheet').addEventListener('click', (e) => { if (e.target === $('sheet')) $('sheet').close(); });

  // ---------- actions ----------
  async function claim(sid) {
    let name = getName();
    if (!name) {
      name = ticketMode() ? $('sheet-name-pick').value : $('sheet-name').value.replace(/\s+/g, ' ').trim();
      if (name.length < 2) {
        $('sheet-namefield').hidden = false; (ticketMode() ? $('sheet-name-pick') : $('sheet-name')).focus();
        toast(ticketMode() ? 'Vyber jméno.' : 'Napiš jméno.', true); return;
      }
      if (ticketMode()) $('name-pick').value = name; else $('name').value = name;
      localStorage.setItem('ples-name', name);
      renderNames();
    }
    const adding = state.mine.length > 0;
    const problem = ticketProblem(adding);
    if (problem) return showTickets(problem);
    const guest = adding ? $('sheet-guest').value.replace(/\s+/g, ' ').trim() : '';
    try {
      apply(await api('/api/claim', { method: 'POST', body: { seat: sid, name, guest } }));
      $('sheet-guest').value = '';
      if (adding) {
        toast(`Přidáno: ${seatLabel(sid)}${guest ? ` pro ${guest}` : ''}.`);
      } else {
        toast(`Hotovo: ${seatLabel(sid)}.`);
        setTimeout(() => $('sheet').open && $('sheet').close(), 600);
      }
    } catch (e) {
      if (e.code === 'tickets') return showTickets(e.message);
      toast(e.message, true);
    }
  }

  async function release(sid) {
    const s = state.seats[sid];
    const label = s && s.g ? `${seatLabel(sid)} (${s.g})` : seatLabel(sid);
    if (!confirm(`Uvolnit místo ${label}?`)) return;
    try { apply(await api('/api/release', { method: 'POST', body: { seat: sid } })); toast('Místo uvolněno.'); }
    catch (e) { toast(e.message, true); }
  }

  async function editGuest(sid) {
    const s = state.seats[sid];
    const v = prompt(`Kdo sedí na ${seatLabel(sid)}? (prázdné = ty)`, s.g || '');
    if (v === null) return;
    try { apply(await api('/api/guest', { method: 'POST', body: { seat: sid, guest: v.replace(/\s+/g, ' ').trim() } })); }
    catch (e) { toast(e.message, true); }
  }

  async function adminRelease(sid, label) {
    if (!confirm(`Uvolnit místo ${seatLabel(sid)} (${label})?`)) return;
    try { await api('/api/admin/release', { method: 'POST', body: { seat: sid }, headers: adminHeaders() }); toast('Uvolněno.'); }
    catch (e) { toast(e.message, true); }
  }

  // name: remember it, and update existing reservations if the name changes
  $('name').value = localStorage.getItem('ples-name') || '';
  let renameTimer;
  $('name-pick').addEventListener('change', async () => {
    localStorage.setItem('ples-name', getName());
    renderNames(); renderSide(); renderSheet();
    const cur = state.mine.length && state.seats[state.mine[0]].n;
    if (cur && getName() && cur !== getName()) {
      try { apply(await api('/api/rename', { method: 'POST', body: { name: getName() } })); }
      catch (e) { if (e.code === 'tickets') showTickets(e.message); else toast(e.message, true); }
    }
  });
  $('name').addEventListener('input', () => {
    localStorage.setItem('ples-name', getName());
    clearTimeout(renameTimer);
    renameTimer = setTimeout(async () => {
      const cur = state.mine.length && state.seats[state.mine[0]].n;
      if (cur && getName().length >= 2 && cur !== getName()) {
        try { apply(await api('/api/rename', { method: 'POST', body: { name: getName() } })); }
        catch (e) { toast(e.message, true); }
      }
    }, 900);
  });
  $('search').addEventListener('input', renderSide);

  // ---------- admin window (small "správce" link at the bottom, or the page with ?admin) ----------
  // The password goes in a header, never in the address, so it stays out of history and logs.
  const adminHeaders = () => ({ 'X-Admin': adminKey });
  let adminInfo = null;
  let adminPay = {};  // name -> {st, note, ts}, notes included
  let adminTab = 'seats';
  async function adminCheck(pw) {
    const r = await api('/api/admin/check', { method: 'POST', body: {}, headers: { 'X-Admin': pw } });
    adminInfo = r.tickets || null;
    adminPay = r.payments || {};
  }
  function adminShow() {
    const on = !!adminKey;
    $('admin-login').hidden = on; $('admin-on').hidden = !on;
    if (on) renderAdmin(); else $('admin-pw').focus();
  }
  async function openAdmin() {
    if (!$('admin').open) $('admin').showModal();
    if (adminKey) {
      try { await adminCheck(adminKey); } catch { adminKey = ''; sessionStorage.removeItem('ples-admin'); }
    }
    adminShow();
  }
  function renderAdmin() {
    if (!adminKey || !$('admin').open) return;
    const taken = Object.keys(state.seats).length;
    const total = Object.keys(tableIndex).reduce((n, id) => n + tableIndex[id].table.seats, 0);
    let status = `Obsazeno ${taken} z ${total} míst.`;
    if (adminInfo && adminInfo.source) {
      const mins = adminInfo.loaded ? Math.round((Date.now() / 1000 - adminInfo.loaded) / 60) : null;
      status += ` Lístky: ${adminInfo.names} lidí` + (mins === null ? '' : `, načteno před ${mins} min`) + '.';
      if (adminInfo.error) status += ` Poslední načtení selhalo: ${adminInfo.error}`;
    }
    $('admin-status').textContent = status;
    renderAdminNames();
    for (const [t, id] of [['seats', 'admin-tab-seats'], ['pay', 'admin-tab-pay']]) $(id).setAttribute('aria-selected', String(adminTab === t));
    $('admin-seats').hidden = adminTab !== 'seats'; $('admin-seats-list').hidden = adminTab !== 'seats';
    $('admin-pay').hidden = adminTab !== 'pay';
    if (adminTab === 'pay') { renderPay(); return; }

    const q = $('admin-search').value.trim().toLocaleLowerCase('cs');
    const groups = new Map();
    for (const sid of Object.keys(state.seats)) {
      const n = state.seats[sid].n;
      if (!groups.has(n)) groups.set(n, []);
      groups.get(n).push(sid);
    }
    const ul = $('admin-list'); ul.textContent = '';
    const names = [...groups.keys()].sort((a, b) => a.localeCompare(b, 'cs'))
      .filter((n) => !q || n.toLocaleLowerCase('cs').includes(q)
        || groups.get(n).some((sid) => sid.split('-')[0] === q || (state.seats[sid].g || '').toLocaleLowerCase('cs').includes(q)));
    if (!names.length) {
      const li = document.createElement('li'); li.className = 'empty'; li.textContent = q ? 'Nikdo takový.' : 'Zatím nikdo.';
      ul.appendChild(li);
    }
    for (const name of names) {
      const sids = groups.get(name).sort((a, b) => a.localeCompare(b, 'cs', { numeric: true }));
      const li = document.createElement('li');
      const head = document.createElement('div'); head.className = 'ahead';
      const nm = document.createElement('b'); nm.textContent = name;
      const lim = ticketMode() ? ticketsOf(name) : null;
      const cnt = document.createElement('span'); cnt.className = 'count';
      cnt.textContent = lim === null ? `${sids.length}` : `${sids.length} / ${lim}`;
      if (lim !== null && sids.length > lim) cnt.classList.add('over');
      const all = document.createElement('button'); all.type = 'button'; all.className = 'adm'; all.textContent = 'uvolnit vše';
      all.onclick = () => adminReleaseMany(sids, name);
      const add = document.createElement('button'); add.type = 'button'; add.className = 'adm ok'; add.textContent = '+ místo';
      add.onclick = () => startPick({ name, guest: '' });
      head.append(nm);
      const pt = payTag(name);
      if (pt) head.append(pt);
      head.append(cnt, add, all);
      const seats = document.createElement('ul'); seats.className = 'aseats';
      for (const sid of sids) {
        const row = document.createElement('li');
        const w = document.createElement('button'); w.type = 'button'; w.className = 'where'; w.textContent = where(sid);
        w.onclick = () => { $('admin').close(); showTable(sid.split('-')[0]); };
        const who = document.createElement('span'); who.textContent = state.seats[sid].g || name;
        const mv = document.createElement('button'); mv.type = 'button'; mv.className = 'adm ok'; mv.textContent = 'přesunout';
        mv.onclick = () => startPick({ from: sid });
        const x = document.createElement('button'); x.type = 'button'; x.className = 'adm'; x.textContent = 'uvolnit';
        x.onclick = () => adminRelease(sid, whoLong(sid));
        row.append(w, who, mv, x);
        seats.appendChild(row);
      }
      li.append(head, seats);
      ul.appendChild(li);
    }
    const missing = ticketMode() ? state.tickets.filter((p) => p.s > 0 && !groups.has(p.n)).map((p) => p.n) : [];
    $('admin-missing').textContent = missing.length
      ? `Ještě bez místa (${missing.length}): ${missing.sort((a, b) => a.localeCompare(b, 'cs')).join(', ')}` : '';
  }
  function renderPay() {
    const q = $('admin-search').value.trim().toLocaleLowerCase('cs');
    const people = new Map();  // name -> seated tickets (null = not in the list)
    if (ticketMode()) for (const p of state.tickets) people.set(p.n, p.s);
    for (const sid of Object.keys(state.seats)) if (!people.has(state.seats[sid].n)) people.set(state.seats[sid].n, null);
    for (const n of Object.keys(adminPay)) if (!people.has(n)) people.set(n, null);
    const seatsOf = {};
    for (const sid of Object.keys(state.seats)) seatsOf[state.seats[sid].n] = (seatsOf[state.seats[sid].n] || 0) + 1;
    const stOf = (n) => (adminPay[n] || {}).st || '';
    const all = [...people.keys()];
    const yes = all.filter((n) => stOf(n) === 'yes').length, part = all.filter((n) => stOf(n) === 'part').length;
    $('pay-sum').textContent = `Zaplaceno ${yes}, částečně ${part}, zatím ne ${all.length - yes - part} (z ${all.length}).`;
    const ul = $('pay-list');
    const focused = ul.contains(document.activeElement) ? document.activeElement.dataset.name : null;
    if (focused) return;  // don't rebuild under the admin's cursor while typing a note
    ul.textContent = '';
    const names = all.filter((n) => !q || n.toLocaleLowerCase('cs').includes(q)
      || ((adminPay[n] || {}).note || '').toLocaleLowerCase('cs').includes(q))
      .sort((a, b) => a.localeCompare(b, 'cs'));
    if (!names.length) {
      const li = document.createElement('li'); li.className = 'empty'; li.textContent = q ? 'Nikdo takový.' : 'Zatím nikdo.';
      ul.appendChild(li);
    }
    for (const n of names) {
      const li = document.createElement('li');
      const nm = document.createElement('div'); nm.className = 'pname';
      const b = document.createElement('b'); b.textContent = n;
      const small = document.createElement('small');
      const t = people.get(n), k = seatsOf[n] || 0;
      small.textContent = (t === null ? 'není v seznamu lístků' : listky(t)) + `, ${k} ${k === 1 ? 'místo' : k >= 2 && k <= 4 ? 'místa' : 'míst'}`;
      nm.append(b, small);
      const sel = document.createElement('select'); sel.dataset.name = n; sel.setAttribute('aria-label', `Platba – ${n}`);
      for (const [v, label] of [['', 'nezaplaceno'], ['part', 'částečně'], ['yes', 'zaplaceno']]) sel.add(new Option(label, v));
      sel.value = stOf(n); sel.className = sel.value;
      const note = document.createElement('input'); note.type = 'text'; note.maxLength = 120; note.dataset.name = n;
      note.placeholder = 'Poznámka (kolik, kdy, komu…)'; note.value = (adminPay[n] || {}).note || '';
      note.setAttribute('aria-label', `Poznámka k platbě – ${n}`);
      const save = async () => {
        const st = sel.value, nt = note.value.replace(/\s+/g, ' ').trim();
        const cur = adminPay[n] || { st: '', note: '' };
        if (cur.st === st && (cur.note || '') === nt) return;
        try {
          const r = await api('/api/admin/paid', { method: 'POST', body: { name: n, st, note: nt }, headers: adminHeaders() });
          adminPay = r.payments || {};
          toast(`${n}: ${st === 'yes' ? 'zaplaceno' : st === 'part' ? 'zaplaceno částečně' : 'nezaplaceno'}${nt ? ' · ' + nt : ''}`);
          sel.blur(); note.blur();
          apply(r.state);
          renderAdmin();
        } catch (e) { toast(e.message, true); }
      };
      sel.onchange = save;
      note.onchange = save;
      note.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); save(); } };
      li.append(nm, sel, note);
      ul.appendChild(li);
    }
  }
  async function adminReleaseMany(sids, name) {
    if (!confirm(`Uvolnit všechna místa (${sids.length}) – ${name}?`)) return;
    try {
      for (const sid of sids) await api('/api/admin/release', { method: 'POST', body: { seat: sid }, headers: adminHeaders() });
      toast('Uvolněno.');
    } catch (e) { toast(e.message, true); }
  }
  // Placing someone: the admin window closes, free chairs in the table popup become targets.
  let adminPick = null;  // {from: seat} to move one seat, or {name, guest} to add seats
  function startPick(pick) {
    adminPick = pick;
    if ($('admin').open) $('admin').close();
    const bar = $('pickbar');
    bar.hidden = false;
    $('pickbar-text').textContent = pick.from
      ? `Přesouváš ${where(pick.from)} (${whoLong(pick.from)}). Klepni na stůl a vyber volnou židli.`
      : `Přidáváš místa pro ${pick.name}${pick.guest ? ` (${pick.guest})` : ''}. Klepni na stůl a vyber volné židle.`;
    $('pickbar-done').textContent = pick.from ? 'Zrušit' : 'Hotovo';
    renderSheet();
  }
  function endPick() {
    adminPick = null;
    $('pickbar').hidden = true;
    renderSheet();
  }
  async function adminPlace(sid) {
    const pick = adminPick;
    try {
      if (pick.from) {
        apply(await api('/api/admin/move', { method: 'POST', body: { seat: pick.from, to: sid }, headers: adminHeaders() }));
        toast(`Přesunuto: ${seatLabel(sid)}.`);
        endPick();
      } else {
        apply(await api('/api/admin/claim', { method: 'POST', body: { seat: sid, name: pick.name, guest: pick.guest }, headers: adminHeaders() }));
        toast(`Přidáno: ${seatLabel(sid)} – ${pick.guest || pick.name}.`);
        pick.guest = '';  // the next seats are "host" unless renamed
        startPick(pick);
      }
    } catch (e) { toast(e.message, true); }
  }
  $('pickbar-done').onclick = () => { endPick(); openAdmin(); };
  $('admin-add').onsubmit = (e) => {
    e.preventDefault();
    const name = (ticketMode() ? $('admin-name').value : $('admin-name-text').value).replace(/\s+/g, ' ').trim();
    if (name.length < 2) { toast('Vyber jméno.', true); return; }
    const guest = $('admin-guest').value.replace(/\s+/g, ' ').trim();
    $('admin-guest').value = '';
    startPick({ name, guest });
  };
  let adminNamesSig = '';
  function renderAdminNames() {
    const on = ticketMode();
    $('admin-name').hidden = !on; $('admin-name-text').hidden = on;
    if (!on) return;
    const people = [...state.tickets].sort((a, b) => a.n.localeCompare(b.n, 'cs'));
    const sig = JSON.stringify(people);
    if (sig === adminNamesSig) return;
    adminNamesSig = sig;
    const sel = $('admin-name'), keep = sel.value;
    sel.length = 1;
    for (const p of people) sel.add(new Option(`${p.n} (${listky(p.s)})`, p.n));
    sel.value = keep;
  }

  $('admin-open').onclick = openAdmin;
  $('admin-close').onclick = () => $('admin').close();
  $('admin').addEventListener('click', (e) => { if (e.target === $('admin')) $('admin').close(); });
  $('admin-search').addEventListener('input', renderAdmin);
  $('admin-tab-seats').onclick = () => { adminTab = 'seats'; renderAdmin(); };
  $('admin-tab-pay').onclick = async () => {
    adminTab = 'pay';
    try { await adminCheck(adminKey); } catch (e) { toast(e.message, true); }  // fresh notes from other admins
    renderAdmin();
  };
  $('admin-logout').onclick = () => {
    adminKey = ''; sessionStorage.removeItem('ples-admin'); $('admin-pw').value = ''; adminShow(); renderSheet();
  };
  $('export').onclick = async () => {
    try {
      const r = await fetch(`${API}/api/admin/export`, { method: 'POST', headers: { ...baseHeaders(), ...adminHeaders() } });
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || `Chyba serveru (${r.status})`);
      const url = URL.createObjectURL(await r.blob());
      const a = document.createElement('a');
      a.href = url; a.download = 'ples-mista.csv';
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
    } catch (e) { toast(e.message, true); }
  };
  $('admin-login').onsubmit = async (e) => {
    e.preventDefault();
    const pw = $('admin-pw').value;
    try {
      await adminCheck(pw);
      adminKey = pw; sessionStorage.setItem('ples-admin', pw); $('admin-pw').value = ''; adminShow(); renderSheet();
    } catch (err) { toast(err.message, true); }
  };
  if (params.has('admin')) openAdmin();

  // ---------- live updates ----------
  function apply(s) {
    const changed = s.version !== state.version || (s.mine || []).join() !== state.mine.join();
    state = { ...s, mine: s.mine || [] };
    if (!changed) return;
    renderNames(); paintMap(); drawTabs(); renderChips(); renderSide(); renderSheet(); renderAdmin();
    const banner = $('banner');
    banner.hidden = !s.locked;
    banner.textContent = s.locked ? 'Výběr míst je uzavřený.' : '';
  }

  function setLive(ok) {
    const l = $('live');
    l.className = 'live ' + (ok ? 'on' : 'off');
    l.textContent = ok ? 'živě' : 'bez spojení…';
  }

  async function poll() {
    for (;;) {
      try {
        const r = await fetch(`${API}/api/state?since=${state.version}`, { headers: baseHeaders(), cache: 'no-store' });
        if (!r.ok) {
          const d = await r.json().catch(() => ({}));
          if (d.code === 'access') { setLive(false); await needCode(); continue; }
          throw new Error(d.error || r.status);
        }
        setLive(true);
        apply(await r.json());
      } catch (e) {
        setLive(false);
        await new Promise((res) => setTimeout(res, 3000));
      }
    }
  }

  // ---------- start ----------
  (async function start() {
    try {
      const r = await fetch(`${API}/layout.json`, { cache: 'no-store' });
      layout = await r.json();
    } catch (e) {
      setLive(false);
      const b = $('banner'); b.hidden = false;
      b.textContent = 'Plánek se nenačetl.';
      return;
    }
    if (layout.venue) $('venue').textContent = layout.venue;
    layout.floors.forEach((floor, fi) => floor.tables.forEach((t) => {
      if (t.pick) tableIndex[t.id] = { table: t, floor, floorIdx: fi };
    }));
    if (!(floorIdx in layout.floors)) floorIdx = 0;
    drawTabs(); drawMap(); renderChips(); renderSide();
    fitOurs();
    poll();
  })();
})();
