// What the mod writes to the log besides the plan: which screen is up, when a run starts, and
// how "Set all 3" began and ended. After a crash these lines are all there is to go on, so they
// are held to here. tools/scripts/crash_report.py reads the same words (tests/test_crash_report.py).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadFixture, parseDump } from './fixture.mjs';
import { createGame, InvEnum } from './fakegame.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const lua = readFileSync(path.join(root, 'src', 'lua', 'inventory_columns.lua'), 'utf8');
const reader = readFileSync(path.join(root, 'tools', 'scripts', 'crash_report.py'), 'utf8');
const small = loadFixture('small');
const large = loadFixture('large');

test('the list says which screen it is when it becomes active', () => {
  const game = createGame(small);
  assert.deepEqual(game.screens, [['open', 'inventory']]);
  assert.deepEqual(game.asked, ['player:inventory']);
  game.g.g_Mode = InvEnum.MODE_SHOP_TRADER;
  game.g.XsAskPlayer();
  game.g.g_Mode = InvEnum.MODE_SHOP_PLAYER;
  game.g.XsAskPlayer();
  game.g.g_Mode = InvEnum.MODE_LOOT;
  game.g.XsAskPlayer();
  assert.deepEqual(game.screens.slice(1), [['open', 'trader'], ['open', 'trader'], ['open', 'list' + InvEnum.MODE_LOOT]]);
  assert.deepEqual(game.unknown, []);
});

test('going idle names the screen as it was when it became active', () => {
  const game = createGame(small);
  game.g.g_Mode = InvEnum.MODE_SHOP_TRADER;   // the game changes the mode before it deactivates the list
  game.g.XsNoteIdle();
  assert.deepEqual(game.screens, [['open', 'inventory'], ['closed', 'inventory']]);
});

test('a list that was never active says nothing when it goes idle', () => {
  const game = createGame(small);
  game.g.g_XsScreen = undefined;
  game.asked.length = 0;
  game.g.XsNoteIdle();
  assert.deepEqual(game.asked, []);
});

test('every run writes a start line before its plan and a done line after', () => {
  for (const goal of [0, 1, 2, 3]) {
    const game = createGame(large, { outfit: 1 });
    game.equip(goal);
    game.clock.runUntilIdle();
    const lines = game.log.filter((l) => /^(start|plan|done) goal /.test(l)).map((l) => l.split(' ').slice(0, 3).join(' '));
    assert.equal(lines[0], `start goal ${goal}`, `goal ${goal}`);
    assert.equal(game.logged(`start goal ${goal} outfit 1`).length, 1, `goal ${goal}`);
    assert.equal(lines[lines.length - 1], `done goal ${goal}:`, `goal ${goal}`);
  }
});

test('"Set all 3" writes how it began and how it ended', () => {
  const game = createGame(large, { outfit: 1 });
  game.equip(9);
  game.clock.runUntilIdle();
  assert.deepEqual(game.logged('all three: '), ['all three: start, home outfit 1', 'all three: done, back on outfit 1']);
  const all = game.log.filter((l) => /^(start goal|all three)/.test(l)).map((l) => l.split(',')[0]);
  assert.deepEqual(all, ['all three: start', 'start goal 0 outfit 0', 'start goal 1 outfit 1', 'start goal 2 outfit 2', 'all three: done']);
});

test('"Set all 3" says so when the inventory goes away under it', () => {
  const game = createGame(large);
  game.equip(9);
  game.clock.advance(400);
  game.g.g_ActiveState = false;
  game.clock.runUntilIdle();
  assert.equal(game.logged('all three: stopped, the inventory is not active').length, 1);
  assert.equal(game.logged('all three: done').length, 0);
});

test('"Set all 3" says so when the outfit will not switch', () => {
  const game = createGame(large, { lua: { outfitSwitch: false } });
  game.equip(9);
  game.clock.runUntilIdle();
  assert.equal(game.logged('all three: stopped, could not switch outfits').length, 1);
});

test('a dump line reads the same with the clock time the script now writes in front', () => {
  const text = readFileSync(path.join(root, 'tests', 'planner', 'fixtures', 'small.txt'), 'utf8');
  const stamped = text.split('\n').map((l) => (l.startsWith('dump ') ? '[InventoryColumns] 21:05:09 ' + l : l)).join('\n');
  assert.notEqual(stamped, text);
  assert.deepEqual(parseDump(stamped, 'stamped').items, parseDump(text, 'plain').items);
});

// ---- the script and the screen use the same words; so does the tool that reads the log ----

test('the script answers the messages the screen sends', () => {
  const job = readFileSync(path.join(root, 'src', 'ours', 'list', 'job.as'), 'utf8');
  const sent = [...job.matchAll(/ExternalInterface\.call\("onXsEvent","([a-z]+)/g)].map((m) => m[1]);
  assert.deepEqual([...new Set(sent)].sort(), ['idle', 'log', 'options', 'outfitnext', 'player', 'stats']);
  for (const word of ['"player:"', '"idle:"', '"options"', '"outfitnext"', '"log:"', '"stats:"']) {
    assert.ok(lua.includes(`== ${word}`), `inventory_columns.lua has no branch for ${word}`);
  }
});

test('every function the game calls in the script is guarded, so an error in it reaches the log', () => {
  for (const name of ['InventoryColumns:OnXsEvent', 'InventoryColumns:OnXsTransferEvent', 'InventoryColumns.Equip']) {
    const at = lua.indexOf(`function ${name}(`);
    assert.ok(at >= 0, `${name} is gone from inventory_columns.lua: update this test`);
    const body = lua.slice(at, lua.indexOf('\nend', at));
    assert.match(body, /^[^\n]*\n\s*guard\("/, `${name} must do its work inside guard(...)`);
  }
  assert.ok(lua.includes('"ERROR in " .. what'), 'guard no longer writes "ERROR in <where>"');
});

test('the build has a place to write the version, and the first line the script logs carries it', () => {
  assert.equal(lua.split('"@VERSION@"').length, 2, 'exactly one "@VERSION@" for build.py to replace');
  assert.ok(lua.includes('log("loaded " .. VERSION'));
});

test('the log reader looks for the words the script and the screen write', () => {
  for (const [word, where] of [['loaded', lua], ['open ', lua], ['closed ', lua], ['ERROR in ', lua]]) {
    assert.ok(where.includes(`"${word}`), `the script no longer writes "${word}..."`);
  }
  for (const pattern of ['loaded(?: (\\S+))?', 'open (\\S+)', 'closed (\\S+)', '(?:start|plan) goal (\\d+)', '"done goal"', '"ERROR"']) {
    assert.ok(reader.includes(pattern), `crash_report.py no longer looks for ${pattern}`);
  }
});
