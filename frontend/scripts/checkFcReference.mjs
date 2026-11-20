// E7_BROWSER_PHASE=fc-reference node frontend/scripts/checkE7OperationalViewsBrowser.mjs
import assert from 'node:assert/strict';

export async function checkFcReference({ evaluate, until, click, key, cmd, fixture, view, theme, viewport, check, shot, upload, play, pause }) {
  const trigger = '.fc-reference-trigger';
  const dialog = '.fc-reference-dialog[open]';
  const reset = `${dialog} .fc-reference-reset`;
  const resetLabel = 'Restablecer valores por defecto';
  const reference = ".fc-legend-cell[data-tone='green'] strong";
  const text = selector => evaluate(`document.querySelector(${JSON.stringify(selector)})?.textContent`);
  const enter = async () => {
    const event = { key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 };
    await cmd('Input.dispatchKeyEvent', { ...event, type: 'keyDown', text: '\r', unmodifiedText: '\r' });
    await cmd('Input.dispatchKeyEvent', { ...event, type: 'keyUp' });
  };
  const open = async () => {
    await evaluate(`document.querySelector('${trigger}').focus()`);
    await enter();
    await until(`document.querySelector('${dialog}')?.contains(document.activeElement)`);
  };
  const closed = () => until(`!document.querySelector('${dialog}') && document.activeElement.matches('${trigger}')`);
  const edit = async (name, value) => {
    await evaluate(`(() => {
      const input = document.querySelector('${dialog} [name="${name}"]');
      input.focus();
      input.select();
    })()`);
    await cmd('Input.insertText', { text: String(value) });
  };
  const fill = async (low, high) => { await edit('lower', low); await edit('upper', high); };
  const save = async () => { await click('Guardar'); await closed(); };
  const assertRange = async expected => assert.equal(await text(reference), expected);
  const reading = () => evaluate(`({
    value: document.querySelector('.fc-reading strong')?.textContent,
    tone: document.querySelector('.fc-legend-cell[aria-current=true]')?.dataset.tone
  })`);
  const defaults = '60–100 lpm';
  const selected = '70–110 lpm';

  await until(`document.querySelector('${trigger}')`);
  assert.deepEqual(await reading(), { value: '—', tone: 'neutral' });
  await open();
  assert.equal((await text(reset)).trim(), resetLabel);
  const resetDisabled = () => evaluate(`document.querySelector('${reset}').disabled`);
  assert.equal(await resetDisabled(), true);
  await fill('060', '100');
  assert.equal(await resetDisabled(), true, 'Equivalent numeric limits already match the defaults');
  await fill(70, 110);
  assert.equal(await resetDisabled(), false);
  await assertRange(defaults);
  await click('Cancelar'); await closed();
  await assertRange(defaults);
  check('Directo without samples remains unavailable. Editing and cancelling preserves the range');

  await open();
  await fill(110, 70);
  const invalid = await evaluate(`(() => {
    const form = document.querySelector('${dialog} form');
    form.requestSubmit();
    return !form.checkValidity() || Boolean(form.querySelector('[aria-invalid="true"]'));
  })()`);
  assert.ok(invalid);
  assert.ok(await evaluate(`Boolean(document.querySelector('${dialog}'))`));
  await assertRange(defaults);
  await fill(70, 110);
  await save();
  await assertRange(selected);
  assert.deepEqual(await reading(), { value: '—', tone: 'neutral' });
  check('Inverted limits prevent saving, and saving corrected limits preserves an unavailable reading');

  for (const [width, height] of [[1366, 768], [320, 740]]) {
    await viewport(width, height);
    for (const palette of ['light', 'dark']) {
      await theme(palette);
      for (const layout of ['monitor', 'focus', 'review']) {
        await view(layout);
        await assertRange(selected);
        await open();
        const fits = await evaluate(`(() => {
          const dialog = document.querySelector('${dialog}');
          const d = document.documentElement;
          const r = dialog.getBoundingClientRect();
          const fields = [...dialog.querySelectorAll('input, button')];
          return d.scrollWidth <= d.clientWidth + 1 && r.left >= 0 && r.right <= innerWidth + 1 &&
            r.top >= 0 && r.bottom <= innerHeight + 1 && fields.every(e => {
              const rect = e.getBoundingClientRect();
              return rect.width > 0 && rect.height > 0 && rect.left >= r.left && rect.right <= r.right &&
                rect.top >= r.top && rect.bottom <= r.bottom &&
                e.contains(document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2));
            });
        })()`);
        assert.ok(fits, `${width}px ${palette} ${layout}`);
        await key('Tab', 9);
        assert.ok(await evaluate(`document.querySelector('${dialog}').contains(document.activeElement)`));
        if (layout === 'monitor' && width === 1366 || layout === 'review' && width === 320) {
          await shot(`referencia-${layout}-${palette}-${width}`);
        }
        await key('Escape', 27); await closed();
      }
      check(`Saved range, form fitting, keyboard and focus in Monitor, Panorámica and Revisión at ${width}px (${palette})`);
    }
  }

  await viewport(); await view('monitor'); await theme('light');
  await open(); await click(resetLabel);
  assert.equal(await resetDisabled(), true);
  assert.deepEqual(await evaluate(`[...document.querySelectorAll('${dialog} input')].map(input => input.value)`), ['60', '100']);
  await assertRange(selected); await key('Escape', 27); await closed();
  await assertRange(selected);
  await open(); await click(resetLabel); await save(); await assertRange(defaults);
  check('Restoring defaults is a draft until saved and Escape returns focus to the opener');

  await open(); await fill(70, 110); await save();
  fixture.live();
  await until("document.querySelector('.fc-reading strong')?.textContent === '75'");
  await assertRange(selected);
  check('A range prepared before the first live samples applies to the incoming session');
  await open(); await fill(80, 110); await save();
  fixture.live(4001, 100);
  await until("document.querySelector('.pulse-metric.fc-cyan .fc-reading strong')?.textContent === '75'");
  assert.deepEqual(await reading(), { value: '75', tone: 'cyan' });
  check('A live 75 lpm estimate stays 75 and falls below the new 80–110 lpm reference');

  await click('Replay'); await upload(); await assertRange(defaults);
  await play();
  await until("document.querySelector('.pulse-metric.fc-green .fc-reading strong')?.textContent === '75'");
  await pause();
  await open(); await fill(80, 110); await save();
  assert.deepEqual(await reading(), { value: '75', tone: 'cyan' });
  check('Replay starts at the default range and recolors its paused reading independently of Directo');
  await upload();
  await until(`document.querySelector(${JSON.stringify(reference)})?.textContent === ${JSON.stringify(defaults)}`);
  check('Importing another capture with the same filename starts with the default range');

  await click('MIT-BIH');
  await until("!document.querySelector('.fc-reference-trigger')");
  check('The FC range editor is absent in the MIT-BIH library');
}
