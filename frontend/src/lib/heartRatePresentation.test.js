import test from 'node:test';
import assert from 'node:assert/strict';
import { FC_COLOR_LEGEND, heartRatePresentation } from './heartRatePresentation.js';

const presented = value => heartRatePresentation(value, { profile: true });

test('FC keeps the established exact boundary comparisons, before display rounding', () => {
  const cases = [
    [24.999, '<25', 'red', 'Consigna baja'],
    [25, '25', 'cyan', 'Por debajo de referencia'],
    [25.001, '>25', 'cyan', 'Por debajo de referencia'],
    [59.999, '<60', 'cyan', 'Por debajo de referencia'],
    [60, '60', 'green', 'Dentro de referencia'],
    [60.001, '>60', 'green', 'Dentro de referencia'],
    [99.999, '<100', 'green', 'Dentro de referencia'],
    [100, '100', 'green', 'Dentro de referencia'],
    [100.001, '>100', 'orange', 'Por encima de referencia'],
    [199.999, '<200', 'orange', 'Por encima de referencia'],
    [200, '200', 'orange', 'Por encima de referencia'],
    [200.001, '>200', 'red', 'Consigna alta']
  ];
  for (const [input, value, tone, label] of cases)
    assert.deepEqual(presented(input), { value, tone, label }, String(input));
});

test('FC legend describes each shared category with five immutable entries', () => {
  assert.deepEqual(FC_COLOR_LEGEND.map(({ tone, range }) => [tone, range]), [
    ['cyan', '25 a <60 lpm'], ['green', '60–100 lpm'],
    ['orange', '>100 a 200 lpm'], ['red', '<25 o >200 lpm'],
    ['neutral', 'Sin FC válida']
  ]);
  assert.ok(Object.isFrozen(FC_COLOR_LEGEND));
  for (const item of FC_COLOR_LEGEND) {
    assert.ok(Object.isFrozen(item));
    assert.ok(item.meaning.length > 0);
  }
  for (const input of [24, 25, 59, 60, 100, 101, 200, 201, null, NaN])
    assert.equal(FC_COLOR_LEGEND.filter(item => item.tone === presented(input).tone).length, 1);
});

test('FC absence, nonfinite data and unusable estimates retain the neutral reason', () => {
  for (const value of [null, undefined, NaN, Infinity, -Infinity, 0, -1, '75'])
    assert.deepEqual(heartRatePresentation(value, { profile: true, reason: 'No disponible' }),
      { value: '—', tone: 'neutral', label: 'No disponible' });
  assert.deepEqual(heartRatePresentation(75, { usable: false, profile: true, reason: 'Señal interrumpida' }),
    { value: '—', tone: 'neutral', label: 'Señal interrumpida' });
  assert.deepEqual(heartRatePresentation(75), { value: '75', tone: 'neutral', label: 'Sin perfil' });
});

test('FC preserves Spanish one-decimal display and has no category boundary at 120', () => {
  assert.deepEqual(presented(118.26), { value: '118,3', tone: 'orange', label: 'Por encima de referencia' });
  for (const value of [119.999, 120, 120.001]) {
    assert.deepEqual(presented(value), { value: '120', tone: 'orange', label: 'Por encima de referencia' });
    assert.deepEqual(heartRatePresentation(value, { profile: false }),
      { value: '120', tone: 'neutral', label: 'Sin perfil' });
  }
});
