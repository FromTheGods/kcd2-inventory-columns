// The console command xs_dump (src/ours/list/dump.as) and the reader that turns its log lines
// into a test inventory (fixture.mjs): what the mod writes, the reader must read back unchanged.
// That is what lets a real kcd.log be dropped into build/dumps/ and used as an inventory.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadFixture, parseDump } from './fixture.mjs';
import { createGame, InvEnum } from './fakegame.mjs';
import { assertEnded } from './expect.mjs';

const small = loadFixture('small');
const large = loadFixture('large');

/** Run xs_dump in a game and give back its lines as a game log would hold them. */
function dump(game) {
  game.equip(200);
  assert.equal(game.intervals, 1, 'the dump waits one moment, for the All tab to fill');
  game.clock.runUntilIdle();
  assertEnded(game);
  const lines = game.logged('dump ');
  assert.ok(lines.every((line) => line.startsWith('dump ')), 'every line starts "dump "');
  return lines.map((line, i) => `<12:00:${String(i % 60).padStart(2, '0')}> [InventoryColumns] ${line}`).join('\r\n');
}

const tables = (fx) => ({ outfit: fx.outfit, str: fx.str, agi: fx.agi, imp: fx.imp, part: fx.part, arch: fx.arch });
const byId = (fx) => [...fx.items].sort((a, b) => (a.id < b.id ? -1 : 1));

for (const fx of [small, large]) {
  test(`${fx.name} inventory: what xs_dump writes reads back as the same inventory`, () => {
    const game = createGame(fx);
    const back = parseDump(dump(game), 'log');
    assert.deepEqual(tables(back), tables(fx));
    assert.deepEqual(byId(back), byId(fx), 'every piece, with every number');
    assert.equal(game.status, `Wrote ${fx.items.length} pieces to the log`);
    assert.deepEqual(game.clicks, [], 'a dump changes nothing');
  });
}

test('the dump lists armour first and then the weapons', () => {
  const back = parseDump(dump(createGame(large)), 'log');
  assert.deepEqual(back.items.map((it) => it.kind).join(''), 'A'.repeat(30) + 'WWW');
  const blade = back.items.find((it) => it.id === 'W1');
  assert.deepEqual([blade.wclass, blade.stat, blade.arch, blade.slot, blade.name], [1, 70, '', 0, 'Short blade']);
});

test('a dump of a dump is the same again, from any outfit', () => {
  const first = parseDump(dump(createGame(large, { outfit: 2 })), 'first');
  assert.equal(first.outfit, 2);
  const second = parseDump(dump(createGame(first)), 'second');
  assert.deepEqual(tables(second), tables(first));
  assert.deepEqual(second.items, first.items);
});

test('an inventory read from a dump plans and equips like the one it was taken from', () => {
  const copy = parseDump(dump(createGame(large)), 'copy');
  for (const goal of [0, 1, 2, 3]) {
    const a = createGame(large), b = createGame(copy);
    a.run(goal);
    b.run(goal);
    assert.deepEqual(b.wornIds(), a.wornIds(), `goal ${goal}`);
    assert.equal(b.status, a.status);
  }
});

test('other people\'s gear, horse gear and headings are not written', () => {
  const game = createGame(small);
  const cap = game.item('s02');
  game.items.push({ ...cap, Id: 'theirs', InventoryId: 'trader' }, { ...cap, Id: 'h', IsHeading: true },
    { ...cap, Id: 'horse', IsHorseEquip: true }, { ...cap, Id: 'blade', XKind: 'W', XSlot: 0, XArch: '', InventoryId: 'trader' });
  const back = parseDump(dump(game), 'log');
  assert.deepEqual(byId(back), byId(small));
});

test('with another tab open, the dump opens the All tab first', () => {
  const game = createGame(large);
  game.g.g_Data.CurrentFilter = InvEnum.FILTER_ARMOUR;
  const back = parseDump(dump(game), 'log');
  assert.equal(game.g.g_Data.CurrentFilter, InvEnum.FILTER_ALL);
  assert.equal(back.items.length, large.items.length, 'weapons too');
});

test('no dump while a job runs, and no job is disturbed by asking', () => {
  const plain = createGame(large);
  plain.run(0);
  const game = createGame(large);
  game.equip(0);
  game.clock.advance(300);
  game.equip(200);
  game.clock.runUntilIdle();
  assertEnded(game);
  assert.deepEqual(game.logged('dump '), []);
  assert.equal(game.status, plain.status);
});
