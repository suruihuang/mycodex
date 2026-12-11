// demo.html: one record, from a page of a paper to its mechanism label, played like a video.
// Everything on the stage is drawn by render(t) as a function of the time t in seconds, so the animation can be
// paused, scrubbed and opened at any moment (demo.html?t=18.5). Data comes from demo_data.js (make_art.py).
(() => {
  'use strict';
  const D = window.DEMO;
  const T = 36;                                   // length of the animation, seconds
  const SCENES = [                                // start time and caption of each scene
    [0, 'Input · a page of a paper'],
    [2.5, 'Searching the page for the residue'],
    [7.4, 'The sentence that names Asp164'],
    [10, 'The quote'],
    [13.5, 'Processing'],
    [22, 'Output · the mechanism, with its evidence'],
    [27, 'The site on the structure'],
    [32, 'What the mutation changes'],
  ];
  const $ = id => document.getElementById(id);
  const clamp = x => Math.max(0, Math.min(1, x));
  const ramp = (t, a, b) => clamp((t - a) / (b - a));
  const ease = x => x * x * (3 - 2 * x);
  const glide = (t, a, b) => ease(ramp(t, a, b));
  const mix = (a, b, k) => a + (b - a) * k;

  // ---- the page -------------------------------------------------------------------------------------------
  const PAGE_W = 466, PAGE_H = PAGE_W / D.paper.aspect;
  const words = D.paper.words;
  const line = words.reduce((m, w) => ({x0: Math.min(m.x0, w.box[0]), x1: Math.max(m.x1, w.box[0] + w.box[2]),
                                        y0: Math.min(m.y0, w.box[1]), y1: Math.max(m.y1, w.box[1] + w.box[3])}),
                            {x0: 1, x1: 0, y0: 1, y1: 0});
  const focus = [(line.x0 + line.x1) / 2, (line.y0 + line.y1) / 2];
  const VIEW_FULL = {s: 0.96, x: (1280 - PAGE_W * 0.96) / 2, y: 34};
  const VIEW_ZOOM = {s: 3.0, x: 640 - focus[0] * PAGE_W * 3.0, y: 330 - focus[1] * PAGE_H * 3.0};
  const VIEW_SIDE = {s: 0.56, x: 40, y: 64};
  const marks = $('marks');
  const place = (el, b, pad) => Object.assign(el.style, {left: `${(b[0] - pad) * 100}%`, top: `${(b[1] - pad * 0.4) * 100}%`,
                                                          width: `${(b[2] + 2 * pad) * 100}%`, height: `${(b[3] + pad * 0.8) * 100}%`});
  const wordMarks = words.map(w => {
    const el = document.createElement('i');
    el.className = w.text.includes('Asp164') ? 'residue' : 'word';
    place(el, w.box, 0.004);
    marks.append(el);
    return el;
  });
  const pings = [...D.paper.other_mentions, ...words.filter(w => w.text.includes('Asp164')).map(w => w.box)].map(b => {
    const el = document.createElement('i');
    el.className = 'ping';
    place(el, b, 0.006);
    marks.append(el);
    return {el, y: b[1]};
  });

  // ---- text that types itself ---------------------------------------------------------------------------------
  const typed = (parts, k) => {                    // parts: [text, class]; k: share of the characters shown
    const total = parts.reduce((n, p) => n + p[0].length, 0);
    let left = Math.round(total * clamp(k)), out = '';
    for (const [text, cls] of parts) {
      const shown = text.slice(0, left);
      left -= shown.length;
      if (shown) out += cls ? `<span class="${cls}">${shown}</span>` : shown;
    }
    return out + (k > 0 && k < 1 ? '<span class="caret"></span>' : '');
  };
  const QUOTE = [['“hGH '], ['Arg64', 'partner'], [' '], ['interacts with', 'verb'], [' '], ['Asp164', 'residue'], [' and Glu44 of the receptor.”']];
  const LOG = [
    ['Residue', [['Asp164 in the paper is D364 on chain B of PDB 1A22']], 14.4, 15.8],
    ['Interaction named', [['none: the quote says only “interacts with”']], 16.0, 17.6],
    ['Route', [['ask the agent']], 17.8, 18.6],
    ['Answer', [['electrostatic', 'answer'], [', inferred from the two charged residues']], 20.4, 21.4],
  ];
  const logRows = LOG.map(([name]) => {
    const dt = document.createElement('dt'), dd = document.createElement('dd');
    dt.textContent = name;
    $('log').append(dt, dd);
    return {dt, dd};
  });

  // ---- the structure --------------------------------------------------------------------------------------
  const canvas = $('mol'), ctx = canvas.getContext('2d');
  canvas.width = 960; canvas.height = 636;
  const smooth = pts => {                          // Catmull-Rom, four points per residue
    const out = [];
    for (let i = 0; i < pts.length - 1; i++) {
      const p0 = pts[Math.max(0, i - 1)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(pts.length - 1, i + 2)];
      for (let k = 0; k < 4; k++) {
        const u = k / 4, u2 = u * u, u3 = u2 * u;
        out.push([0, 1, 2].map(c => 0.5 * (2 * p1[c] + (p2[c] - p0[c]) * u + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * u2
                                           + (3 * p1[c] - p0[c] - 3 * p2[c] + p3[c]) * u3)));
      }
    }
    out.push(pts[pts.length - 1]);
    return out;
  };
  const CHAIN = {A: [42, 107, 179], B: [224, 138, 44]};       // hormone blue, receptor orange
  const GREY = [138, 148, 158];
  const segments = [];
  for (const [id, pieces] of Object.entries(D.chains)) {
    for (const piece of pieces) {
      if (piece.length < 2) continue;
      const s = smooth(piece);
      for (let i = 0; i < s.length - 1; i++) segments.push({a: s[i], b: s[i + 1], chain: id});
    }
  }
  const atoms = D.atoms;
  const centroid = sel => {
    const ps = atoms.filter(sel).map(a => a.p);
    return [0, 1, 2].map(c => ps.reduce((n, p) => n + p[c], 0) / ps.length);
  };
  const SITE = centroid(() => true);
  const PARTNER_C = centroid(a => a.res === 'partner'), SITE_C = centroid(a => a.res === 'site');
  const PLUS = centroid(a => a.res === 'partner' && a.el === 'N'), MINUS = centroid(a => a.res === 'site' && a.el === 'O');
  const LOST = new Set(atoms.map((a, i) => (a.res === 'site' && !['CA', 'CB'].includes(a.name) ? i : -1)).filter(i => i >= 0));
  const TILT = -0.3;
  const turn = (p, angle) => {                     // rotate about the vertical axis, then tilt; z points at the viewer
    const x = p[0] * Math.cos(angle) + p[2] * Math.sin(angle), z0 = -p[0] * Math.sin(angle) + p[2] * Math.cos(angle);
    return [x, p[1] * Math.cos(TILT) - z0 * Math.sin(TILT), p[1] * Math.sin(TILT) + z0 * Math.cos(TILT)];
  };
  // the angle at which the two residues sit side by side, partner on the left, with the site towards the viewer
  let FACE = 0, best = -1e9;
  for (let k = 0; k < 360; k++) {
    const angle = k * Math.PI / 180, p = turn(PARTNER_C, angle), s = turn(SITE_C, angle), m = turn(SITE, angle);
    const score = (s[0] - p[0]) + 0.12 * m[2] - 0.6 * Math.abs(s[2] - p[2]);
    if (score > best) { best = score; FACE = angle; }
  }
  const SPIN = 0.5, T_VIEW = 23.4, T_ZOOM0 = 27, T_ZOOM1 = 29.5;
  const angleAt = tt => {
    const arrive = FACE - 0.9;                     // where the free spin ends, a little before facing the site
    if (tt < T_ZOOM0) return arrive - SPIN * (T_ZOOM0 - tt);
    if (tt < T_ZOOM1) return mix(arrive, FACE, glide(tt, T_ZOOM0, T_ZOOM1));
    return FACE + 0.22 * Math.sin(0.9 * (tt - T_ZOOM1));
  };
  const rgb = (c, a = 1) => `rgba(${c.map(Math.round).join(',')},${a})`;
  const blend = (a, b, k) => a.map((v, i) => mix(v, b[i], k));

  function drawStructure(t, tt) {
    const W = canvas.width, Hc = canvas.height;
    ctx.clearRect(0, 0, W, Hc);
    if (t < T_VIEW) return;
    const zoom = glide(t, T_ZOOM0, T_ZOOM1), colour = glide(t, 24, 25.8);
    const scale = mix(7.4, 60, zoom), angle = angleAt(tt);
    const centre = SITE.map(v => v * zoom);
    const project = p => {
      const q = turn([p[0] - centre[0], p[1] - centre[1], p[2] - centre[2]], angle);
      return [W / 2 + q[0] * scale, Hc / 2 - q[1] * scale, q[2]];
    };
    // the two chains, far parts first and paler
    const drawn = segments.map(s => { const a = project(s.a), b = project(s.b); return {a, b, z: (a[2] + b[2]) / 2, chain: s.chain}; })
      .sort((u, v) => u.z - v.z);
    const reach = 34 * mix(1, 0.35, zoom);
    ctx.lineCap = 'round';
    for (const s of drawn) {
      const near = clamp((s.z + reach) / (2 * reach));
      const base = blend(GREY, CHAIN[s.chain], colour);
      ctx.strokeStyle = rgb(blend([255, 255, 255], base, mix(0.45, 1, near)), mix(1, 0.13, zoom));
      ctx.lineWidth = mix(2.4, 6.2, near) * mix(1, 2.6, zoom);
      ctx.beginPath(); ctx.moveTo(s.a[0], s.a[1]); ctx.lineTo(s.b[0], s.b[1]); ctx.stroke();
    }
    // a ring on the mutated residue before the camera moves in
    const ring = glide(t, 25.6, 26.2) * (1 - zoom);
    if (ring > 0) {
      const m = project(SITE);
      ctx.strokeStyle = rgb([190, 58, 102], ring); ctx.lineWidth = 3; ctx.setLineDash([7, 6]);
      ctx.beginPath(); ctx.arc(m[0], m[1], 26 + 5 * Math.sin(tt * 4), 0, 2 * Math.PI); ctx.stroke(); ctx.setLineDash([]);
    }
    const shown = glide(t, 28.4, 29.6);
    if (shown <= 0) return;
    const gone = glide(t, 32.4, 34), paired = glide(t, 29.8, 30.8) * (1 - gone);
    const pos = atoms.map(a => project(a.p));
    const alpha = i => shown * (LOST.has(i) ? 1 - gone : 1);
    ctx.lineCap = 'round';
    for (const [i, j] of D.bonds) {
      ctx.strokeStyle = rgb([124, 139, 153], Math.min(alpha(i), alpha(j))); ctx.lineWidth = 0.34 * scale;
      ctx.beginPath(); ctx.moveTo(pos[i][0], pos[i][1]); ctx.lineTo(pos[j][0], pos[j][1]); ctx.stroke();
    }
    for (const [i, j, d] of D.pairs) {
      ctx.strokeStyle = rgb([190, 58, 102], paired); ctx.lineWidth = 4; ctx.setLineDash([11, 9]); ctx.lineDashOffset = -tt * 14;
      ctx.beginPath(); ctx.moveTo(pos[i][0], pos[i][1]); ctx.lineTo(pos[j][0], pos[j][1]); ctx.stroke(); ctx.setLineDash([]);
      if (d === Math.min(...D.pairs.map(p => p[2]))) {
        ctx.fillStyle = rgb([190, 58, 102], paired); ctx.font = '700 34px system-ui, sans-serif'; ctx.textAlign = 'center';
        ctx.fillText(`${d.toFixed(1)} Å`, (pos[i][0] + pos[j][0]) / 2, (pos[i][1] + pos[j][1]) / 2 + 52);
      }
    }
    const tint = {C: [134, 149, 163], N: [42, 107, 179], O: [200, 55, 45]};
    atoms.map((a, i) => i).sort((i, j) => pos[i][2] - pos[j][2]).forEach(i => {
      const a = atoms[i], r = (a.el === 'C' ? 0.4 : 0.52) * scale, [x, y] = pos[i];
      const g = ctx.createRadialGradient(x - r * 0.35, y - r * 0.4, r * 0.1, x, y, r);
      g.addColorStop(0, rgb(blend(tint[a.el], [255, 255, 255], 0.55), alpha(i))); g.addColorStop(1, rgb(tint[a.el], alpha(i)));
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, r, 0, 2 * Math.PI); ctx.fill();
    });
    // charges, pushed apart on the screen, and the two names
    const plus = project(PLUS), minus = project(MINUS);
    const dx = plus[0] - minus[0], dy = plus[1] - minus[1], n = Math.hypot(dx, dy) || 1;
    const badge = (p, sign, colour, a, dir) => {
      const x = p[0] + dir * dx / n * 84, y = p[1] + dir * dy / n * 84 - 58;
      ctx.fillStyle = rgb([255, 255, 255], a); ctx.strokeStyle = rgb(colour, a); ctx.lineWidth = 4;
      ctx.beginPath(); ctx.arc(x, y, 25, 0, 2 * Math.PI); ctx.fill(); ctx.stroke();
      ctx.fillStyle = rgb(colour, a); ctx.font = '700 38px system-ui, sans-serif'; ctx.textAlign = 'center'; ctx.fillText(sign, x, y + 13);
    };
    badge(plus, '+', [42, 107, 179], glide(t, 29.8, 30.8), 1);
    badge(minus, '−', [200, 55, 45], paired, -1);
    // the two names, each under its own residue
    const under = res => {
      const ps = pos.filter((p, i) => atoms[i].res === res && !(res === 'site' && LOST.has(i) && gone > 0.5));
      return [ps.reduce((s, p) => s + p[0], 0) / ps.length, Math.max(...ps.map(p => p[1])) + 74];
    };
    const name = (text, [x, y], colour) => {
      ctx.font = '700 32px system-ui, sans-serif'; ctx.textAlign = 'center';
      const w = ctx.measureText(text).width + 26, cx = Math.max(w / 2 + 8, Math.min(W - w / 2 - 8, x)), cy = Math.min(Hc - 30, y);
      ctx.fillStyle = rgb([255, 255, 255], 0.86 * shown); ctx.beginPath(); ctx.roundRect(cx - w / 2, cy - 32, w, 44, 10); ctx.fill();
      ctx.fillStyle = rgb(colour, shown); ctx.fillText(text, cx, cy);
    };
    name('Arg64', under('partner'), [42, 107, 179]);
    name(gone > 0.5 ? 'Ala164' : 'Asp164', under('site'), [190, 58, 102]);
  }

  // ---- everything else, as a function of t ------------------------------------------------------------------
  const page = $('page'), stage = $('stage');
  function render(t, tt) {
    const scene = SCENES.filter(s => s[0] <= t).pop();
    $('caption').textContent = scene[1];
    stage.style.setProperty('--sat', t < 7.4 ? 0 : t < 13.5 ? mix(0, 0.55, glide(t, 7.4, 9.4)) : t < 22 ? mix(0.55, 0.8, glide(t, 13.5, 21)) : mix(0.8, 1, glide(t, 22, 25)));
    // the page: whole, then close on the sentence, then small at the side
    const a = glide(t, 5.2, 7.2), b = glide(t, 10, 12);
    const v = k => mix(mix(VIEW_FULL[k], VIEW_ZOOM[k], a), VIEW_SIDE[k], b);
    page.style.transform = `translate(${v('x')}px, ${v('y') + 26 * (1 - glide(t, 0, 1.2))}px) scale(${v('s')})`;
    page.style.opacity = glide(t, 0, 1.2);
    const sweep = ramp(t, 2.5, 5);
    $('scan').style.top = `${mix(-12, 100, sweep)}%`;
    $('scan').style.opacity = t > 2.5 && t < 5 ? 1 : 0;
    for (const p of pings) {
      const passed = t - mix(2.5, 5, p.y + 0.02);            // seconds since the scan line reached this mention
      p.el.style.opacity = passed > 0 ? clamp(1 - (passed - 1.6) / 0.8) * (1 - glide(t, 7.2, 7.8)) : 0;
    }
    wordMarks.forEach((el, i) => { el.style.opacity = 0.55 * glide(t, 7.4 + i * 0.2, 7.7 + i * 0.2); });
    $('source').style.cssText = `left:40px;top:${64 + PAGE_H * 0.56 + 10}px;opacity:${glide(t, 11.6, 12.2)}`;
    // the quote
    $('quote').style.opacity = glide(t, 11, 11.6);
    $('quote').style.transform = `translateY(${12 * (1 - glide(t, 11, 11.6))}px)`;
    $('quote-text').innerHTML = typed(QUOTE, ramp(t, 11.4, 13.2));
    // processing
    const fold = glide(t, 22, 23);
    $('work').style.opacity = glide(t, 13.3, 13.9);
    $('work').style.height = `${mix(296, 60, fold)}px`;
    $('work').style.overflow = 'hidden';
    const state = [t < 13.5 ? '' : t < 14.3 ? 'on' : 'done', t < 14.3 ? '' : t < 21.6 ? 'on' : 'done', t < 21.6 ? '' : t < 22.8 ? 'on' : 'done'];
    document.querySelectorAll('#steps li').forEach((li, i) => { li.className = state[i]; });
    logRows.forEach((row, i) => {
      const [, parts, from, to] = LOG[i];
      row.dt.style.opacity = row.dd.style.opacity = glide(t, from - 0.2, from) * (1 - fold);
      row.dd.innerHTML = typed(parts, ramp(t, from, to)).replace('<span class="answer">', '<strong>').replace('electrostatic</span>', 'electrostatic</strong>');
    });
    $('agent').style.opacity = t > 18.6 && t < 20.4 ? 1 : 0;
    // the result and the structure
    for (const [id, from] of [['result', 23], ['view', 23.4]]) {
      $(id).style.opacity = glide(t, from, from + 0.8);
      $(id).style.transform = `translateY(${16 * (1 - glide(t, from, from + 0.8))}px)`;
    }
    $('view-note').textContent = t < 27 ? 'The hormone (blue) and its receptor (orange)'
      : t < 32.4 ? 'Arg64 of the hormone and Asp164 of the receptor, 2.9 Å apart'
      : 'D364A: alanine has no charged group, so the pair is lost';
    drawStructure(t, tt);
    $('seek').value = Math.round(t / T * 1000);
    $('clock').textContent = `0:${String(Math.floor(t)).padStart(2, '0')}`;
  }

  // ---- playing ----------------------------------------------------------------------------------------------
  // "Slides" goes back to where the talk was left, when this page was opened from it (lecture.js records the place)
  try {
    const left = JSON.parse(sessionStorage.getItem('mutmech-slides-return') || 'null');
    if (left && new URL(left.href).origin === location.origin) document.querySelector('#bar a').href = left.href;
  } catch { /* opened on its own: the link stays on the start of the talk */ }

  const query = new URLSearchParams(location.search);
  let t = Math.min(T, Math.max(0, parseFloat(query.get('t')) || 0));
  let playing = !query.has('t'), idle = 0, last = null;
  const setPlaying = on => { playing = on; $('play').textContent = on ? 'Pause' : 'Play'; last = null; };
  const jump = to => { t = Math.min(T, Math.max(0, to)); idle = 0; render(t, t); };
  function frame(now) {
    if (playing) {
      const dt = last === null ? 0 : Math.min(0.1, (now - last) / 1000);
      last = now;
      if (t < T) t = Math.min(T, t + dt); else idle += dt;   // at the end the structure keeps moving
      render(t, t + idle);
    }
    requestAnimationFrame(frame);
  }
  $('play').addEventListener('click', () => { if (t >= T && !playing) jump(0); setPlaying(!playing); });
  $('again').addEventListener('click', () => { jump(0); setPlaying(true); });
  $('seek').addEventListener('input', e => { setPlaying(false); jump(e.target.value / 1000 * T); });
  addEventListener('keydown', e => {
    if (e.target.id === 'seek') return;
    const now = SCENES.filter(s => s[0] <= t + 1e-6).length - 1;
    if (e.key === ' ') { e.preventDefault(); $('play').click(); }
    else if (e.key === 'ArrowRight') jump(now + 1 < SCENES.length ? SCENES[now + 1][0] : T);
    else if (e.key === 'ArrowLeft') jump(SCENES[Math.max(0, t - SCENES[now][0] > 0.6 ? now : now - 1)][0]);
    else if (e.key === 'r' || e.key === 'R') $('again').click();
  });
  if (query.has('check')) {                       // demo.html?check=1 draws every quarter second once and reports
    let report = 'ok';
    try { for (let k = 0; k <= T * 4; k++) render(k / 4, k / 4); } catch (err) { report = `failed: ${err.message}`; }
    document.body.dataset.check = report;
  }
  const fit = () => { stage.style.transform = `scale(${Math.min(innerWidth / 1280, innerHeight / 720)})`; };
  addEventListener('resize', fit);
  fit();
  setPlaying(playing);
  render(t, t);
  requestAnimationFrame(frame);
})();
