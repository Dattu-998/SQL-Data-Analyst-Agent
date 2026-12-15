// Ledgerline intro: the reply picker, the safeguards figure, and section entrances.
(() => {
  const one = (s, el = document) => el.querySelector(s);
  const all = (s, el = document) => [...el.querySelectorAll(s)];

  // the three replies: pick one; the screenshot, the stage tone and the fact change together
  const stage = one('.stage');
  const pick = (name) => {
    all('[data-reply]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.reply === name)));
    all('[data-shot]').forEach((img) => img.classList.toggle('on', img.dataset.shot === name));
    all('[data-fact]').forEach((s) => { s.hidden = s.dataset.fact !== name; });
    stage.dataset.tone = name;
  };
  all('[data-reply]').forEach((b) => b.addEventListener('click', () => pick(b.dataset.reply)));
  pick('answers');

  // the figure: silent wrong rate on the 40 development questions (results/, dev runs 2026-12-05 to 12-13)
  const RUNS = [
    { name: 'Schema only', wrong: 36, note: 'With the schema only, 36 of 40 test questions' },
    { name: '+ Glossary', wrong: 18, note: 'With a business glossary, 18 of 40 test questions' },
    { name: '+ Ask or refuse', wrong: 2, note: 'With ask-or-refuse, 2 of 40 test questions' },
    { name: '+ Result checks', wrong: 3, note: 'With result checks too, 3 of 40 test questions (one more, within noise)' },
  ];
  const range = one('#guards');
  const fig = one('.rate-figure');
  const show = () => {
    const r = RUNS[Number(range.value)];
    const pct = (100 * r.wrong / 40).toFixed(1);
    one('#guards-name').textContent = r.name;
    one('#rate-value').textContent = pct;
    one('#rate-note').textContent = r.note;
    range.setAttribute('aria-valuetext', `${r.name}: ${pct} percent silently wrong`);
    fig.classList.add('bump');
    setTimeout(() => fig.classList.toggle('bump', false), 180);
  };
  range.addEventListener('input', show);
  show();

  // entrances: each section's parts rise in turn, once, as the section comes into view
  const groups = [
    ['.hero', '.hero-slip, [data-rise]'],
    ['.replies', '[data-rise], .shutter'],
    ['.rate', '[data-rise]'],
    ['.field', '.card'],
    ['.about', '[data-rise]'],
  ];
  const reveal = (root, sel) => all(sel, root).forEach((el, i) => { el.style.setProperty('--d', `${i * 80}ms`); el.classList.add('in'); });
  const roots = groups.flatMap(([r, s]) => all(r).map((el) => [el, s]));
  if (!('IntersectionObserver' in window)) { roots.forEach(([el, s]) => reveal(el, s)); return; }
  const io = new IntersectionObserver((entries) => entries.forEach((e) => {
    if (!e.isIntersecting) return;
    reveal(e.target, roots.find(([el]) => el === e.target)[1]);
    io.unobserve(e.target);
  }), { threshold: 0.15 });
  roots.forEach(([el]) => io.observe(el));
})();
