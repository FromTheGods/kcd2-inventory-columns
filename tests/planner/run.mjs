// Runs every *.test.mjs in this folder with Node's own test runner:  node tests/planner/run.mjs
//
// The same as  node --test "tests/planner/*.test.mjs"  on a recent Node. Written out as a script
// because older Node versions and some shells disagree on how to name a folder of tests, and
// because finding no test files must be an error, not a pass.
import { readdirSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const here = path.dirname(fileURLToPath(import.meta.url));
const files = readdirSync(here).filter((name) => name.endsWith('.test.mjs')).sort().map((name) => path.join(here, name));
if (files.length === 0) {
  console.error('no *.test.mjs files in ' + here);
  process.exit(1);
}
const done = spawnSync(process.execPath, ['--test', ...files], { stdio: 'inherit' });
process.exit(done.status === null ? 1 : done.status);
