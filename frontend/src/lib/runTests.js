// Each file runs in a fresh process with its own heap limit.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const source = fileURLToPath(new URL('../', import.meta.url));
const files = readdirSync(source, { recursive: true }).filter(file => file.endsWith('.test.js')).sort();
if (!files.length) throw new Error('No se encontraron archivos *.test.js en frontend/src');

const totals = { tests: 0, pass: 0, fail: 0, cancelled: 0, skipped: 0, todo: 0 };
const reports = mkdtempSync(join(tmpdir(), 'ecg-frontend-tap-'));
try {
  for (const [index, file] of files.entries()) {
    // Keep Node's case-level TAP separate from arbitrary output written by the suite.
    const report = join(reports, `${index}.tap`);
    const result = spawnSync(process.execPath, [
      '--max-old-space-size=1024', '--test-reporter=tap', `--test-reporter-destination=${report}`, join(source, file),
    ], { stdio: 'inherit', timeout: 120000 });
    const tap = existsSync(report) ? readFileSync(report, 'utf8') : '';
    process.stdout.write(tap);
    if (result.error || result.status !== 0) {
      throw new Error(`Failed file: ${file} (${result.error?.message ?? result.signal ?? result.status})`);
    }
    const counts = Object.fromEntries(Array.from(
      tap.matchAll(/^# (tests|pass|fail|cancelled|skipped|todo) (\d+)$/gm),
      ([, key, value]) => [key, Number(value)]
    ));
    if (Object.keys(totals).some(key => counts[key] === undefined) || counts.tests === 0) {
      throw new Error(`El archivo ${file} terminó sin un recuento TAP de casos`);
    }
    if (counts.fail || counts.cancelled) throw new Error(`Hay casos fallidos o cancelados en ${file}`);
    if (counts.pass === 0) throw new Error(`Ningún caso aprobado en ${file}`);
    for (const key of Object.keys(totals)) totals[key] += counts[key];
  }
} finally {
  rmSync(reports, { recursive: true, force: true });
}

console.log(`Frontend · ${files.length} archivos · ${totals.tests} casos · ${totals.pass} aprobados · ` +
  `${totals.fail} fallidos · ${totals.cancelled} cancelados · ${totals.skipped} omitidos · ${totals.todo} pendientes`);
