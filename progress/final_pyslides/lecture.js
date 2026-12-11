const root = document.querySelector("#root");
const figureViewer = document.querySelector("#figure-viewer");
const largeFigure = document.querySelector("#large-figure");
let figureTrigger;

root.addEventListener("click", (event) => {
  const thumbnail = event.target.closest("button[data-figure]");
  if (thumbnail) {
    figureTrigger = thumbnail;
    const label = thumbnail.querySelector("img").alt;
    document.querySelector("#figure-title").textContent = label;
    largeFigure.src = thumbnail.dataset.figure;
    largeFigure.alt = label;
    document.querySelector("#original-figure").href = thumbnail.dataset.figure;
    figureViewer.showModal();
    return;
  }

  const control = event.target.closest("button[data-frame]");
  if (!control) return;
  const demo = control.closest(".lesson-demo");
  for (const button of demo.querySelectorAll("[data-frame]")) {
    button.setAttribute("aria-pressed", String(button === control));
  }
  for (const panel of demo.querySelectorAll("[data-panel]")) {
    panel.hidden = panel.dataset.panel !== control.dataset.frame;
    panel.classList.toggle("entered", !panel.hidden);
  }
});

document.querySelector("#close-figure").addEventListener("click", () => figureViewer.close());
figureViewer.addEventListener("click", (event) => {
  if (event.target === figureViewer) figureViewer.close();
});
figureViewer.addEventListener("close", () => figureTrigger?.focus());

function addChapterMenu() {
  const header = root.querySelector(".header");
  const headings = [...root.querySelectorAll(".markdown h2")];
  if (!header || headings.length < 43 || header.querySelector("#chapter-jump")) return;
  const select = document.createElement("select");
  select.id = "chapter-jump";
  select.setAttribute("aria-label", "Jump to section");
  select.add(new Option("Jump to section…", ""));
  headings.forEach((heading, index) => select.add(new Option(heading.textContent, index)));
  select.addEventListener("change", () => {
    if (select.value !== "") {
      const heading = root.querySelectorAll(".markdown h2")[Number(select.value)];
      heading?.closest(".line")?.scrollIntoView({block: "start"});
    }
    select.value = "";
  });
  header.append(select);
}

new MutationObserver(addChapterMenu).observe(root, {childList: true, subtree: true});
addChapterMenu();

let lectureTrace;
let environmentFrame;

function updateEnvironmentScope() {
  environmentFrame = undefined;
  const panel = root.querySelector('.env-panel');
  if (!panel || !lectureTrace) return;
  const stepIndex = Number(new URL(location.href).searchParams.get('step') || 0);
  const step = lectureTrace.steps[stepIndex];
  const values = Object.entries(step?.env || {}).filter(([, value]) => value !== null);
  const sourceLine = step?.stack?.at(-1)?.line_number;
  const line = [...root.querySelectorAll('.line-number')]
    .find(element => Number(element.textContent.trim()) === sourceLine)?.closest('.line');
  const bounds = line?.getBoundingClientRect();
  const headerBottom = root.querySelector('.header')?.getBoundingClientRect().bottom || 0;
  const visible = values.length > 0 && bounds && bounds.bottom > headerBottom && bounds.top < innerHeight;
  const display = visible ? '' : 'none';
  if (panel.style.display !== display) panel.style.display = display;
  for (const row of panel.querySelectorAll('tr')) {
    const label = row.querySelector('td')?.textContent.trim();
    const hidden = !values.some(([name]) => label === name);
    if (row.hidden !== hidden) row.hidden = hidden;
  }
}

function scheduleEnvironmentScope() {
  if (environmentFrame === undefined) environmentFrame = requestAnimationFrame(updateEnvironmentScope);
}

fetch(new URL(`var/traces/${new URL(location.href).searchParams.get('trace') || 'final'}.json`, document.baseURI), {cache: 'no-store'})
  .then(response => response.json())
  .then(trace => { lectureTrace = trace; scheduleEnvironmentScope(); });
new MutationObserver(scheduleEnvironmentScope).observe(root, {childList: true, subtree: true, attributes: true});
addEventListener('scroll', scheduleEnvironmentScope, {passive: true, capture: true});
addEventListener('resize', scheduleEnvironmentScope);
addEventListener('popstate', scheduleEnvironmentScope);

// The bar at the top of the talk shows where it stands: the part and the section that were last reached, by step in
// presentation mode and by scrolling otherwise. final.css reads both from <html>.
let progressFrame;

function updateProgress() {
  progressFrame = undefined;
  const header = root.querySelector('.header');
  if (header) document.documentElement.style.setProperty('--fx-header', `${Math.round(header.getBoundingClientRect().height)}px`);
  // in presentation mode the lines not yet shown are cloaked, and the last one shown is where the talk stands;
  // otherwise it is the last one scrolled past the middle of the window
  const stepping = new URL(location.href).searchParams.get('animate') === '1' || Boolean(root.querySelector('.line.cloaked'));
  const atEnd = scrollY + innerHeight >= document.documentElement.scrollHeight - 4;
  const reached = selector => [...root.querySelectorAll(selector)]
    .filter(element => stepping ? !element.closest('.line.cloaked') : atEnd || element.getBoundingClientRect().top < innerHeight * 0.5).at(-1);
  const section = reached('.fx-sec');
  const part = reached('.fx-part');
  // a part banner that comes after the last section reached has no section on show yet
  const opening = part && (!section || (section.compareDocumentPosition(part) & Node.DOCUMENT_POSITION_FOLLOWING));
  const html = document.documentElement;
  const index = part?.dataset.part ?? '';
  if (html.dataset.part !== index) html.dataset.part = index;
  const here = opening ? part.querySelector('strong').textContent.trim() : section ? [...section.children].map(child => child.textContent.trim()).join(' · ') : '';
  const value = JSON.stringify(here);
  if (html.style.getPropertyValue('--fx-here') !== value) html.style.setProperty('--fx-here', value);
}

function scheduleProgress() {
  if (progressFrame === undefined) progressFrame = requestAnimationFrame(updateProgress);
}

new MutationObserver(scheduleProgress).observe(root, {childList: true, subtree: true, attributes: true, attributeFilter: ['class']});
addEventListener('scroll', scheduleProgress, {passive: true, capture: true});
addEventListener('resize', scheduleProgress);
scheduleProgress();

// Leaving for the animated demo and coming back. The link to the demo records where the talk stands: the address,
// which holds the step in presentation mode, and the scroll position, which is all there is when reading. The demo's
// "Slides" link returns to that address, and the scroll position is put back once the lines are on the page.
const RETURN_KEY = 'mutmech-slides-return';
addEventListener('click', event => {
  if (event.target.closest?.('a.fx-demo')) sessionStorage.setItem(RETURN_KEY, JSON.stringify({href: location.href, y: scrollY}));
}, {capture: true});

const leftAt = (() => { try { return JSON.parse(sessionStorage.getItem(RETURN_KEY) || 'null'); } catch { return null; } })();
if (leftAt && leftAt.href === location.href) {
  sessionStorage.removeItem(RETURN_KEY);
  const started = performance.now();
  let touched = false;
  for (const kind of ['wheel', 'keydown', 'pointerdown', 'touchstart']) addEventListener(kind, () => { touched = true; }, {once: true, passive: true, capture: true});
  // the page grows as the lines and figures arrive; scroll as soon as it is tall enough, and once more after the
  // figures have settled, unless the reader has moved in the meantime
  const restore = () => {
    if (touched) return;
    if (document.documentElement.scrollHeight - innerHeight >= leftAt.y - 2) {
      scrollTo(0, leftAt.y);
      document.documentElement.dataset.returned = String(leftAt.y);
      setTimeout(() => { if (!touched) scrollTo(0, leftAt.y); }, 500);
    } else if (performance.now() - started < 5000) requestAnimationFrame(restore);
  };
  requestAnimationFrame(restore);
}
