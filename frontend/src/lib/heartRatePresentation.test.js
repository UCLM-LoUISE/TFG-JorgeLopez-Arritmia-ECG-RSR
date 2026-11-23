import test from 'node:test';
import assert from 'node:assert/strict';
import { DEFAULT_FC_REFERENCE, FC_COLOR_LEGEND, fcColorLegend, formatFcRange, heartRatePresentation, parseFcReferenceDraft } from './heartRatePresentation.js';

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

test('editable FC reference requires two ordered whole numbers strictly within the fixed project limits', () => {
  for (const [lower, upper] of [[26, 27], [26, 199], [60, 100], [198, 199]]) {
    assert.deepEqual(parseFcReferenceDraft({ lower: String(lower), upper }), { reference: { lower, upper }, errors: {} });
  }
  for (const value of [null, undefined, '', '   ', '1e2', '+60', '60,1', '60.1', '0x3c', true, 30.5, Infinity, -Infinity, NaN]) {
    const { reference, errors } = parseFcReferenceDraft({ lower: value, upper: 120 });
    assert.equal(reference, null);
    assert.ok(errors.lower);
    assert.ok(!errors.upper);
  }
  for (const [lower, upper, field] of [[25, 100, 'lower'], [199, 100, 'lower'], [26, 26, 'upper'],
    [90, 70, 'upper'], [75, 75, 'upper'], [80, 200, 'upper']]) {
    const { reference, errors } = parseFcReferenceDraft({ lower, upper });
    assert.equal(reference, null);
    assert.ok(errors[field]);
  }
  assert.deepEqual(Object.keys(parseFcReferenceDraft({}).errors).sort(), ['lower', 'upper']);
});

test('one custom interval governs the displayed FC, legend and rounding on both sides', () => {
  const reference = { lower: 70, upper: 110 };
  assert.equal(formatFcRange(reference), '70–110 lpm');
  assert.deepEqual(fcColorLegend(reference).map(item => item.range),
    ['25 a <70 lpm', '70–110 lpm', '>110 a 200 lpm', '<25 o >200 lpm', 'Sin FC válida']);
  for (const [value, display, expected] of [
    [24.99, '<25', 'red'], [25, '25', 'cyan'], [59.999, '60', 'cyan'],
    [69.999, '<70', 'cyan'], [70, '70', 'green'], [70.001, '>70', 'green'],
    [109.999, '<110', 'green'], [110, '110', 'green'], [110.001, '>110', 'orange'],
    [200, '200', 'orange'], [200.001, '>200', 'red'], [null, '—', 'neutral']
  ]) {
    const reading = heartRatePresentation(value, { profile: true, reference });
    assert.equal(reading.value, display);
    assert.equal(reading.tone, expected);
  }
  assert.deepEqual(DEFAULT_FC_REFERENCE, { lower: 60, upper: 100 });
  assert.deepEqual(fcColorLegend(), FC_COLOR_LEGEND);
});
