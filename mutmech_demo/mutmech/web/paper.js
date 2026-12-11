'use strict';
// MutMech Bench, Paper view: every mutation of one paper at once. Loaded after app.js and uses its helpers
// (el, fill, api, poll, chips, kv, highlight, residueRegex, structurePanel and the 3Dmol loader).
// The find job returns the overview of mutmech/paperview.py: each mutation with its check, its passages, the route
// and, where no LLM call is needed, its labels. The page shows all of them together; only the rest goes to the model.

const MECH_VAR = {electrostatic: '--el', hydrogen_bonding: '--hb', hydrophobic: '--hy', aromatic: '--ar', steric: '--st',
  conformational: '--cf', covalent_or_metal: '--cm'};
const NAMED = {A: 'one interaction', B: 'several interactions', C: 'a contact, its type not named', D: 'no contact'};
const PAPER_CHAINS = ['#b9c6da', '#dccfb9', '#c3d6c9', '#d6c3d3'];   // pale, so the sites carry the colour
let paper = {pdf_id: null, pdb: '', cands: [], chains: [], pages: 0, picked: [], mol: null};

const mechColor = (label) => cssVar(MECH_VAR[label] || '--ot');
const primaryOf = (c) => (c.mechanism_labels || [])[0] || null;
const residueOf = (c) => +(/\d+/.exec(c.pdb_mutation) || [0])[0];
// still worth a model call: the passages do not settle it, the candidate is not doubtful, and no call has succeeded
const runnable = (c) => c.llm_needed && c.check !== 'doubtful' && !(c.run && c.run.status === 'ok');
const dotColor = (c) => (primaryOf(c) ? mechColor(primaryOf(c)) : runnable(c) ? cssVar('--muted') : null);

function labelFrom(c) {
  if (!primaryOf(c)) return '';
  if (c.run) return c.route === 'B' ? 'text, primary by the model' : 'model';
  return (c.flags || []).includes('primary_by_structure') ? 'text, primary by structure' : 'text';
}

function mechCell(c) {
  if (primaryOf(c)) return chips(c.mechanism_labels);
  if (c.run) return c.run.status === 'ok' ? el('span', {class: 'muted'}, 'no label') : stateBadge(c.run.status);
  if (!c.passages.length) return el('span', {class: 'muted'}, 'only in a table or list');
  if (c.llm_needed) return c.check === 'doubtful' ? el('span', {class: 'muted'}, 'not run: doubtful') : el('span', {class: 'state queued'}, 'needs the model');
  return el('span', {class: 'muted'}, 'no label');
}

function renderStats() {
  const C = paper.cands, n = (f) => C.filter(f).length;
  const tiles = [[C.length, 'mutations named in the paper'],
    [n((c) => c.check === 'verified'), paper.chains.length ? `verified on ${paper.pdb}` : 'verified on a structure'],
    [n((c) => primaryOf(c) && !c.run), 'labelled from the text, no model call'],
    [n((c) => primaryOf(c) && c.run), 'labelled by the model'],
    [n(runnable), 'still need the model'],
    [n((c) => !c.passages.length), 'only in a table or list']];
  $('#paper-stats').replaceChildren(...tiles.map(([k, t]) => el('div', {class: 'stat'}, el('b', {}, k), el('span', {}, t))));
}

function legendItems() {
  const count = {};
  for (const c of paper.cands) if (primaryOf(c)) count[primaryOf(c)] = (count[primaryOf(c)] || 0) + 1;
  const pending = paper.cands.filter(runnable).length, none = paper.cands.filter((c) => !dotColor(c)).length;
  return [...Object.entries(count).sort((a, b) => b[1] - a[1]).map(([m, k]) => el('li', {}, el('span', {class: 'sw', style: `background:${mechColor(m)}`}), m.replace(/_/g, ' '), el('span', {class: 'muted'}, k))),
    pending ? el('li', {}, el('span', {class: 'sw', style: `background:${cssVar('--muted')}`}), 'needs the model', el('span', {class: 'muted'}, pending)) : null,
    none ? el('li', {}, el('span', {class: 'sw hollow'}), 'no label', el('span', {class: 'muted'}, none)) : null];
}

function renderMap() {
  const cols = [];
  for (let p = 1; p <= paper.pages; p++) {
    const here = paper.cands.map((c, i) => [c, i]).filter(([c]) => c.pages.includes(p));
    cols.push(el('div', {class: 'pcol'}, el('div', {class: 'pdots'}, here.map(([c, i]) => el('button', {type: 'button', class: `pdot${dotColor(c) ? '' : ' hollow'}`,
      style: dotColor(c) ? `--mc:${dotColor(c)}` : null, title: `${c.written} · page ${p}`, 'aria-label': `${c.written}, page ${p}`, onclick: () => jumpTo(i)}))),
      el('div', {class: 'pnum'}, p)));
  }
  $('#paper-map').replaceChildren(el('div', {class: 'pcols'}, cols), el('ul', {class: 'legend inline'}, legendItems()),
    el('p', {class: 'hint'}, 'One square per mutation on each page that names it. Click a square to find the mutation in the table.'));
}

function jumpTo(i) {
  const tr = document.getElementById(`cand-${i}`);
  if (!tr) return;
  tr.scrollIntoView({block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});
  tr.classList.add('flash');
  setTimeout(() => tr.classList.remove('flash'), 1800);
}

function focusSite(i) {
  const c = paper.cands[i];
  if (!paper.mol) return;
  paper.mol.v.zoomTo({chain: c.chain, resi: residueOf(c), byres: true, expand: 12}, 500);
  $('#paper-struct').scrollIntoView({block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});
}

function candRow(c, i) {
  const pos = c.chain ? `${c.chain}:${c.pdb_mutation}` : c.pdb_mutation;
  return el('tr', {'data-i': i, id: `cand-${i}`},
    el('td', {class: 'mono', title: c.forms.map((f) => `${f[0]} ×${f[1]}`).join(', ')}, c.written),
    el('td', {}, c.check === 'verified' ? el('button', {type: 'button', class: 'link mono', title: 'Show this site in the structure above', onclick: () => focusSite(i)}, pos)
      : el('span', {class: 'mono muted'}, c.chain ? pos : 'not placed'), c.ambiguous_chain ? el('div', {class: 'muted small'}, 'several chains match') : null),
    el('td', {}, el('span', {class: `sc ${c.check}`, title: c.check_reason}, c.check)),
    el('td', {}, `${c.count}× · p. ${c.pages.join(', ')}`),
    el('td', {}, c.route ? NAMED[c.route] : el('span', {class: 'muted'}, 'no prose passage')),
    el('td', {class: 'mech-cell'}, mechCell(c)),
    el('td', {class: 'from-cell muted'}, labelFrom(c)),
    el('td', {}, el('button', {type: 'button', class: 'small', 'aria-expanded': 'false', onclick: (e) => toggleDetails(e.currentTarget, i)}, 'Details')));
}

async function toggleDetails(btn, i) {
  const tr = btn.closest('tr'), next = tr.nextElementSibling;
  if (next && next.classList.contains('struct-row')) { next.remove(); btn.setAttribute('aria-expanded', 'false'); return; }
  const c = paper.cands[i];
  const rx = residueRegex(`${c.wild_type}${c.paper_number}${c.mutant}`, [c.paper_number]);
  const slot = el('div', {class: 'struct-slot'});
  const result = c.run && c.run.result_id;
  tr.after(el('tr', {class: 'struct-row'}, el('td', {colspan: '8'}, el('div', {class: 'detail'},
    el('section', {class: 'panel block'}, el('h3', {}, 'Check and routing'),
      kv([['Check', `${c.check}: ${c.check_reason}`], ['Written as', c.forms.map((f) => `${f[0]} ×${f[1]}`).join(', ')],
        ['The passages name', c.route ? NAMED[c.route] : null],
        ['Keyword classes', c.route ? (c.keyword_classes.length ? chips(c.keyword_classes) : 'none') : null],
        ['Structure contacts', c.route ? (c.structure_contacts ? (c.structure_contacts.length ? chips(c.structure_contacts) : 'none at the interface') : 'not looked up') : null],
        ['Model', c.route ? (c.llm_needed ? (c.run && c.run.status === 'ok' ? 'called' : 'needed') : 'not needed') : null],
        ['Evidence', c.evidence], ['Flags', c.flags && c.flags.length ? c.flags.join(', ') : null],
        ['Full result', result ? el('a', {href: '#result', onclick: (e) => { e.preventDefault(); openResult(result); }}, 'Open') : null]])),
    el('section', {class: 'panel block'}, el('h3', {}, `Passages · searched as ${THREE[c.wild_type]}${c.paper_number}`),
      c.passages.length ? c.passages.map((p) => el('blockquote', {class: 'passage'}, el('span', {class: 'pg'}, `page ${p.page} · score ${p.score}`), highlight(p.text, rx)))
        : el('p', {class: 'muted'}, 'The paper names this mutation only in a table or a list, which is not used as evidence.')),
    slot))));
  btn.setAttribute('aria-expanded', 'true');
  if (c.check === 'verified') slot.replaceChildren(await structurePanel({pdb: paper.pdb, mutation: c.mutation, paper_number: c.paper_number, result: result || null}));
}

function renderRunBar() {
  const k = paper.cands.filter(runnable).length, d = paper.cands.filter((c) => c.llm_needed && c.check === 'doubtful').length;
  $('#p-run-hint').textContent = k
    ? `${k} mutation${k === 1 ? '' : 's'} cannot be settled from the passages alone. The model reads each one's passages in its own Codex call, one after another.${d ? ` ${d} doubtful candidate${d === 1 ? ' is' : 's are'} left out.` : ''}`
    : 'Nothing is left for the model.';
  $('#p-analyze').textContent = k ? `Run the model on ${k}` : 'Run the model';
  $('#p-analyze').disabled = !k;
}

function renderOverview() {
  $('#paper-overview').hidden = !paper.cands.length;
  if (!paper.cands.length) return;
  renderStats();
  renderMap();
  $('#paper-table').tBodies[0].replaceChildren(...paper.cands.map(candRow));
  renderRunBar();
  paperStructure();
}

// one structure with every verified site, coloured by its primary mechanism
function siteGroups() {
  const groups = {};
  paper.cands.forEach((c, i) => {
    if (c.check !== 'verified') return;
    const k = `${c.chain}:${residueOf(c)}`;
    (groups[k] = groups[k] || {chain: c.chain, resi: residueOf(c), idx: []}).idx.push(i);
  });
  return Object.values(groups);
}

function renderSiteLegend() {
  const side = $('#paper-legend');
  if (!side) return;
  side.replaceChildren(el('p', {class: 'mol-note'}, 'Each ball is a residue the paper mutates, shown on the deposited structure with its own side chain. Mutant side chains are not modelled. Click one to find it in the table.'),
    el('h4', {}, 'Primary mechanism'), el('ul', {class: 'legend'}, legendItems()),
    el('h4', {}, 'Chains'), el('ul', {class: 'legend'}, paper.chains.map((c, i) => el('li', {}, el('span', {class: 'sw', style: `background:${PAPER_CHAINS[i % PAPER_CHAINS.length]}`}),
      el('b', {}, c.chain), c.protein || el('span', {class: 'muted'}, 'protein not in the numbering map'),
      c.pdb_minus_paper ? el('span', {class: 'muted'}, `· PDB = paper + ${c.pdb_minus_paper}`) : null))));
}

async function paperStructure() {
  const host = $('#paper-struct'), sites = siteGroups(), pdb = paper.pdb;
  paper.mol = null;
  if (!paper.chains.length || !sites.length) {
    host.replaceChildren(el('section', {class: 'panel block'}, el('h3', {}, 'Structure'), el('p', {class: 'muted'}, paper.chains.length
      ? `None of these mutations could be placed on ${pdb}, so no site is drawn.`
      : `There is no cached structure for ${pdb || 'this paper'}, so the sites cannot be drawn. Add its mmCIF to a structure_dirs folder in config.toml, or type another entry above.`)));
    return;
  }
  const view = el('div', {class: 'mol', role: 'img', 'aria-label': `3D structure of ${pdb} with every verified mutation site coloured by its primary mechanism`});
  const controls = el('div', {class: 'mol-controls'});
  host.replaceChildren(el('section', {class: 'panel block struct'}, el('h3', {}, `${sites.length} mutated residues on ${pdb}`),
    el('div', {class: 'mol-grid'}, el('div', {class: 'mol-wrap'}, view, controls), el('div', {class: 'mol-side', id: 'paper-legend'}))));
  renderSiteLegend();
  if (!webglOK()) { view.replaceChildren(el('p', {class: 'mol-msg'}, 'This browser has no WebGL, so the 3D view cannot be drawn. The table below still lists every site.')); return; }
  let text;
  try {
    await load3Dmol();
    const res = await fetch(`/api/structure?pdb=${encodeURIComponent(pdb)}&format=pdb`);
    if (!res.ok) throw new Error((await res.json()).error);
    text = await res.text();
  } catch (e) { view.replaceChildren(el('p', {class: 'mol-msg'}, e.message)); return; }
  if (paper.pdb !== pdb || !view.isConnected) return;   // another paper was read meanwhile
  requestAnimationFrame(() => drawPaper(view, controls, sites, text));
}

function drawPaper(view, controls, sites, text) {
  const v = $3Dmol.createViewer(view, {backgroundColor: cssVar('--panel')});
  v.addModel(text, 'pdb');
  let labels = false;
  const paint = () => {
    v.setStyle({}, {});
    paper.chains.forEach((c, i) => v.setStyle({chain: c.chain}, {cartoon: {color: PAPER_CHAINS[i % PAPER_CHAINS.length], opacity: 0.8}}));
    v.removeAllLabels();
    for (const s of sites) {   // a ball on the alpha carbon and the side chain as sticks; unlabelled sites are drawn smaller
      const lead = s.idx.map((i) => paper.cands[i]).find(dotColor), color = lead ? dotColor(lead) : cssVar('--ot');
      v.addStyle({chain: s.chain, resi: s.resi}, {stick: {color, radius: lead ? 0.24 : 0.12}});
      v.addStyle({chain: s.chain, resi: s.resi, atom: 'CA'}, {sphere: {color, radius: lead ? 1.5 : 0.8}});
      if (labels) v.addLabel(s.idx.map((i) => paper.cands[i].written).join(', '), {fontSize: 11, fontColor: '#ffffff', backgroundColor: '#24323a', backgroundOpacity: 0.8}, {chain: s.chain, resi: s.resi, atom: 'CA'});
    }
    v.render();
  };
  for (const s of sites) v.setClickable({chain: s.chain, resi: s.resi}, true, () => jumpTo(s.idx[0]));
  const home = layFlat(v, view);
  const whole = () => { v.setView(home); v.render(); };
  const mk = (t, f, pressed) => el('button', {type: 'button', 'aria-pressed': pressed === undefined ? null : String(pressed), onclick: f}, t);
  const bLabels = mk('Labels', () => { labels = !labels; bLabels.setAttribute('aria-pressed', String(labels)); paint(); }, false);
  controls.replaceChildren(mk('Whole structure', whole), bLabels,
    mk('Save PNG', () => { v.render(); const a = el('a', {href: v.pngURI(), download: `${paper.pdb}-sites.png`}); document.body.append(a); a.click(); a.remove(); }));
  paper.mol = {v, paint};
  paint();
  whole();
}

// Turn the complex by quarter turns to the orientation that fills the frame best, measured on screen from the alpha
// carbons, then zoom to fit. Returns the view, to come back to.
function layFlat(v, view) {
  v.zoomTo({hetflag: false});
  if (!v.modelToScreen) return v.getView();
  const ca = v.getModel().selectedAtoms({atom: 'CA'}), base = v.getView();
  let best = null;
  for (const turns of [[], ['x'], ['y'], ['z'], ['x', 'z'], ['y', 'z']]) {
    v.setView(base);
    for (const axis of turns) v.rotate(90, axis);
    v.render();
    const pts = ca.map((a) => v.modelToScreen({x: a.x, y: a.y, z: a.z}));
    const w = Math.max(...pts.map((q) => q.x)) - Math.min(...pts.map((q) => q.x)), h = Math.max(...pts.map((q) => q.y)) - Math.min(...pts.map((q) => q.y));
    const fit = Math.min(view.clientWidth / w, view.clientHeight / h);
    if (!best || fit > best.fit) best = {fit, view: v.getView()};
  }
  v.setView(best.view);
  v.zoom(0.84 * best.fit);
  return v.getView();
}

function renderPdbBox() {
  const box = $('#paper-pdb');
  const cands = paper.pdbCands || [];
  if (!paper.pdb) {
    box.replaceChildren(el('p', {class: 'mol-problem'}, 'No PDB entry from the paper text, its file name or the local structure cache fits these mutations, so they are not placed on a structure. Type the entry below and read the paper again.'),
      pdbTyper());
    box.hidden = false;
    return;
  }
  const chosen = cands.find((c) => c.pdb === paper.pdb);
  const sel = el('select', {id: 'p-pdb-pick', 'aria-label': 'PDB entry used'}, cands.map((c) => el('option', {value: c.pdb, selected: c.pdb === paper.pdb},
    `${c.pdb} · ${c.evidence} · ${c.sources.join(', ')}`)));
  if (!chosen) sel.prepend(el('option', {value: paper.pdb, selected: true}, `${paper.pdb} · typed`));
  sel.addEventListener('change', () => refind(sel.value));
  fill(box,
    el('div', {class: 'pdb-line'}, el('label', {class: 'field'}, el('span', {}, `PDB entry ${paper.chosenBy === 'best candidate' ? '(best candidate, chosen automatically)' : `(${paper.chosenBy})`}`), sel), pdbTyper()),
    chosen ? el('ul', {class: 'legend pdb-chains'}, chosen.chains.map((c) => el('li', {}, el('b', {}, c.chain), ' ', c.protein || el('span', {class: 'muted'}, 'protein not in the numbering map'),
      c.offset ? el('span', {class: 'muted'}, ` · PDB = paper + ${c.offset} (${c.offset_source})`) : null))) : null,
    chosen && chosen.note ? el('p', {class: 'hint'}, `Structure cache title ${chosen.note}.`) : null);
  box.hidden = false;
}

function pdbTyper() {
  const inp = el('input', {id: 'p-pdb-type', placeholder: 'e.g. 1A22', 'aria-label': 'Type a PDB entry', autocomplete: 'off', class: 'pdb-type'});
  return el('div', {class: 'pdb-typer'}, inp, el('button', {type: 'button', onclick: () => inp.value.trim() && refind(inp.value.trim())}, 'Use this entry'));
}

async function runFind(body, label) {
  const r = await api('/api/paper/find', body);
  const job = await poll(r.id, (j) => fill($('#paper-status'), el('div', {class: 'job-line'},
    el('span', {class: `state ${j.status}`}, j.status), el('span', {class: 'elapsed'}, `${(j.elapsed || 0).toFixed(1)} s`),
    j.candidates ? el('span', {class: 'muted'}, `${j.candidates.length} mutations found in ${label}${j.pdb ? `, placed on ${j.pdb}` : ''}`) : null),
    j.error ? el('p', {class: 'job-detail err'}, j.error) : null));
  if (job && job.status === 'done') {
    paper = {pdf_id: r.pdf_id || paper.pdf_id, label, pdb: job.pdb, chosenBy: job.chosen_by, pdbCands: job.pdb_candidates, cands: job.candidates,
      chains: job.chains || [], pages: job.pages || 0, picked: [], mol: null};
    history.replaceState(null, '', `?paper=${encodeURIComponent(paper.pdf_id)}&pdb=${encodeURIComponent(paper.pdb)}#paper`);  // a reload reopens this paper
    renderPdbBox();
    renderOverview();
  }
}

async function submitFind(e) {
  e.preventDefault();
  const err = $('#paper-error'); err.textContent = '';
  const f = $('#p-file').files[0];
  if (!f) { err.textContent = 'Choose a paper PDF.'; return; }
  $('#p-find').disabled = true;
  try { await runFind({pdf_name: f.name, pdf_b64: await readFile(f, false), pdb: $('#p-pdb').value.trim()}, f.name); }
  catch (ex) { err.textContent = ex.message; } finally { $('#p-find').disabled = false; }
}

async function refind(pdb) {
  $('#paper-error').textContent = '';
  try { await runFind({pdf_id: paper.pdf_id, pdb}, paper.label); } catch (ex) { $('#paper-error').textContent = ex.message; }
}

// rows of the running model job, in the order the mutations were submitted, back onto the overview
function applyRun(job) {
  paper.picked.forEach((i, n) => {
    const c = paper.cands[i], r = (job.rows || []).find((x) => x.row === n + 1);
    if (r) {
      c.run = {status: r.status, result_id: r.result_id};
      if (r.labels) c.mechanism_labels = r.labels.split(', ');
    } else {
      c.run = {status: job.status === 'error' ? 'error' : n === (job.rows || []).length && job.status === 'running' ? 'running' : 'queued'};
    }
    const tr = document.getElementById(`cand-${i}`);
    tr.querySelector('.mech-cell').replaceChildren(mechCell(c));
    tr.querySelector('.from-cell').textContent = labelFrom(c);
  });
  renderStats();
  renderMap();
  renderSiteLegend();
  if (paper.mol) paper.mol.paint();
}

async function submitRemaining(e) {
  e.preventDefault();
  const err = $('#paper-run-error'); err.textContent = '';
  paper.picked = paper.cands.map((c, i) => i).filter((i) => runnable(paper.cands[i]));
  if (!paper.picked.length) { err.textContent = 'Nothing is left for the model.'; return; }
  const picks = paper.picked.map((i) => ({mutation: paper.cands[i].mutation, paper_number: paper.cands[i].paper_number}));
  $('#p-analyze').disabled = true;
  try {
    const r = await api('/api/paper/analyze', {pdf_id: paper.pdf_id, pdb: paper.pdb, picks, rule: 'routing', dry_run: $('#p-dry').checked});
    await poll(r.id, (j) => {
      applyRun(j);
      fill($('#paper-status'), el('div', {class: 'job-line'}, el('span', {class: `state ${j.status}`}, j.status),
        el('span', {class: 'elapsed'}, `${(j.elapsed || 0).toFixed(1)} s`), el('span', {class: 'muted'}, `${(j.rows || []).length} of ${picks.length} ${j.summary && j.summary.dry_run ? 'prepared, dry run' : 'read by the model'}`),
        j.paused_until ? el('span', {class: 'mol-problem'}, `Codex usage limit reached, paused until ${j.paused_until}`) : null),
      j.error ? el('p', {class: 'job-detail err'}, j.error) : null);
    });
  } catch (ex) { err.textContent = ex.message; } finally { renderRunBar(); }
}

$('#paper-form').addEventListener('submit', submitFind);
$('#paper-run').addEventListener('submit', submitRemaining);

const paperQuery = new URLSearchParams(location.search);
if (!paperQuery.get('result') && paperQuery.get('paper') && location.hash === '#paper') {   // reopen the paper this address names
  paper.pdf_id = paper.label = paperQuery.get('paper');
  refind(paperQuery.get('pdb') || '');
}
