// The Lua script and the screen agree on how the game's totals are sent.
// The fake game stands in for the Lua script, so nothing else would notice if only one side changed.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { LUA } from './fakegame.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const lua = readFileSync(path.join(root, 'src', 'lua', 'inventory_columns.lua'), 'utf8');
const job = readFileSync(path.join(root, 'src', 'ours', 'list', 'job.as'), 'utf8');

test('the script multiplies the totals by what the screen divides them by', () => {
  const sent = lua.match(/math\.floor\(v \* \(name == "charisma" and (\d+) or (\d+)\) \+ 0\.5\)/);
  assert.ok(sent, 'the line that scales the totals in inventory_columns.lua has changed: update this test with it');
  const read = job.match(/cha:Number\(cha\) \/ (\d+),con:Number\(con\) \/ (\d+),vib:Number\(vib\) \/ (\d+),noi:Number\(noi\) \/ (\d+)\}/);
  assert.ok(read, 'the line that reads the totals in fc_xsSetStats (job.as) has changed: update this test with it');
  assert.deepEqual(read.slice(1).map(Number), [sent[1], sent[2], sent[2], sent[2]].map(Number));
});

test('the fake game sends the totals the same way', () => {
  const sent = lua.match(/and (\d+) or (\d+)\) \+ 0\.5\)/);
  assert.deepEqual([LUA.charismaScale, LUA.otherScale], [Number(sent[1]), Number(sent[2])]);
});
