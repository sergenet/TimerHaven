#!/usr/bin/env node
/**
 * Builds the payload that ships inside the iOS app.
 *
 * This is a thin entry point. The link and asset rules - article repointing, the
 * -en twin for bare tool pages, root-relative rewriting, the fetch shim, data
 * refresh, the Metro manifest - live in one shared generator, vendored here
 * verbatim as scripts/app_payload.py and kept canonical in the website repo
 * (scripts/build_app_payload.py). The Android payload runs the same file with
 * --target android, so a fix to the rules cannot land on one app and miss the
 * other.
 *
 * The source tree is TimerHaven/assets/www, committed with this repo, so the
 * build needs no other checkout. Run: npm run build:app
 * Output: TimerHaven/assets/app (generated, git-ignored)
 */
'use strict';

const { spawnSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const ROOT = path.join(__dirname, '..');
const SHARED = path.join(__dirname, 'app_payload.py');
const SRC = path.join(ROOT, 'TimerHaven', 'assets', 'www');
const OUT = path.join(ROOT, 'TimerHaven', 'assets', 'app');

/** The Python 3 interpreter to run the shared generator with. */
function findPython() {
  // 'python' is the usual name on Windows and in most venvs; 'python3' is the
  // only name on macOS and many Linux images. The Windows Store stub answers to
  // 'python3' without being an interpreter, so a working --version is required.
  const candidates = process.platform === 'win32' ? ['python', 'python3'] : ['python3', 'python'];
  for (const candidate of candidates) {
    const probe = spawnSync(candidate, ['--version'], { encoding: 'utf8' });
    if (probe.error || probe.status !== 0) continue;
    const version = `${probe.stdout || ''}${probe.stderr || ''}`;
    if (/^Python 3\./m.test(version)) return candidate;
  }
  return null;
}

function main() {
  if (!fs.existsSync(SHARED)) {
    console.error(`Shared generator missing: ${SHARED}`);
    console.error('Restore it from the canonical copy in the website repo:');
    console.error('  python scripts/build_app_payload.py --install');
    process.exit(1);
  }
  if (!fs.existsSync(SRC)) {
    console.error(`Source tree missing: ${SRC}`);
    console.error('TimerHaven/assets/www is committed with this repo; restore it from git.');
    process.exit(1);
  }

  const python = findPython();
  if (!python) {
    console.error('Python 3 is required to build the payload and was not found on PATH.');
    process.exit(1);
  }

  const args = [SHARED, '--target', 'ios', '--src', SRC, '--out', OUT, ...process.argv.slice(2)];
  const run = spawnSync(python, args, { stdio: 'inherit' });
  if (run.error) {
    console.error(`Could not run ${python}: ${run.error.message}`);
    process.exit(1);
  }
  process.exit(run.status === null ? 1 : run.status);
}

main();
