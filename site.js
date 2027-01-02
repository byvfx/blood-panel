{
  // The rack: one report at a time. Without this script all eight are shown.
  document.documentElement.classList.add('js');
  const tubes = [...document.querySelectorAll('.rack button')];
  const show = name => {
    for (const b of tubes) {
      b.setAttribute('aria-pressed', b.dataset.tool === name);
      document.getElementById('r-' + b.dataset.tool).hidden = b.dataset.tool !== name;
    }
  };
  for (const b of tubes) b.onclick = () => show(b.dataset.tool);
  show(tubes[0].dataset.tool);

  // The toy: each part can be swapped for a broken one, and the tests really run.
  const parts = [['>=', '>'], ['and', 'or'], ['True', 'False'], ['False', 'True']];
  const tests = [['discount(150, member=True)', 150, true, true], ['not discount(50, member=True)', 50, true, false], ['not discount(150, member=False)', 150, false, false]];
  const missing = ['discount(100, member=True)', 100, true, true];
  const code = document.getElementById('toy-code'), list = document.getElementById('toy-tests');
  const verdict = document.getElementById('verdict'), add = document.getElementById('toy-add');
  let broken = -1, added = false;
  const run = (total, member) => {
    const big = broken === 0 ? total > 100 : total >= 100;
    const ok = broken === 1 ? big || member : big && member;
    return ok ? broken !== 2 : broken === 3;
  };
  const draw = () => {
    const cut = i => `<button type="button" class="cut" data-i="${i}" aria-pressed="${broken === i}">${(broken === i ? parts[i][1] : parts[i][0]).replace('>', '&gt;')}</button>`;
    code.innerHTML = `def discount(total, member):\n    if total ${cut(0)} 100 ${cut(1)} member:\n        return ${cut(2)}\n    return ${cut(3)}`;
    const all = added ? [...tests, missing] : tests;
    const passed = all.map(([, total, member, want]) => run(total, member) === want);
    list.innerHTML = all.map(([text], i) => `<li><b class="${passed[i] ? '' : 'fail'}">${passed[i] ? 'Pass' : 'Fail'}</b><code>${text}</code></li>`).join('');
    const change = broken < 0 ? '' : `${parts[broken][0]} became ${parts[broken][1]}`;
    verdict.textContent = broken < 0 ? 'Healthy: every test passes. Now break something.'
      : passed.includes(false) ? `Caught. A test noticed that ${change}.`
      : `Survived! ${change}, and no test noticed. Nobody tested a total of exactly 100.`;
    add.disabled = added;
    add.textContent = added ? 'Test added' : 'Add the missing test';
  };
  code.onclick = event => {
    const button = event.target.closest('.cut');
    if (!button) return;
    const i = Number(button.dataset.i);
    broken = broken === i ? -1 : i;
    draw();
    code.querySelector(`[data-i="${i}"]`).focus();
  };
  add.onclick = () => { added = true; draw(); };
  draw();
}
