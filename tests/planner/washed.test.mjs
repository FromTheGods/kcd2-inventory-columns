// "Outfit 2: charisma 25, 30 if washed": the status line after best charisma (F7) or "Set all 3"
// (F10) when dirt is what holds charisma down. XsWashNote in src/ours/list/job.as, and the
// charisma a piece has once clean, XWash, in src/ours/shared/InventoryItem.members.as.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadFixture } from './fixture.mjs';
import { createGame } from './fakegame.mjs';
import { assertEnded } from './expect.mjs';

const large = loadFixture('large');

/** A game whose clothes would each gain `gain` charisma from a wash. */
function dirty(gain, options) {
  const game = createGame(large, options);
  for (const it of game.items) if (it.XKind === 'A') it.XWash = it.X0 + gain;
  return game;
}
/** The charisma the outfit that is on would have, washed, by the fake game's own sum. */
function washedTotal(game, outfit) {
  const was = game.items.map((it) => it.X0);
  for (const it of game.items) if (it.XWash !== undefined) it.X0 = it.XWash;
  const total = game.totals(outfit).charisma;
  game.items.forEach((it, i) => { it.X0 = was[i]; });
  return total;
}

test('best charisma says what washing the clothes would give', () => {
  const game = dirty(5, { outfit: 1, totals: { bonus: 3, cap: 30 } });
  assert.equal(game.run(1), true);
  assertEnded(game);
  const now = Math.round(game.totals().charisma), clean = Math.round(washedTotal(game));
  assert.ok(clean > now && now < 30, 'the test inventory has something to gain');
  assert.equal(game.status, `Outfit 2: charisma ${now}, ${clean} if washed`);
  assert.match(game.finished()[0].text, /^\d+ changed$/, 'the log keeps the count');
});

test('a second run, with nothing to change, says it too', () => {
  const game = dirty(5, { totals: { cap: 30 } });
  game.run(1);
  const first = game.status;
  game.run(1);
  assert.equal(game.finished()[1].text, '0 changed');
  assert.match(first, /if washed$/);
  assert.equal(game.status, first);
});

test('the promise stops at 30, the most the game allows', () => {
  const game = dirty(100, { totals: { cap: 30 } });
  game.run(1);
  assert.match(game.status, /, 30 if washed$/);
});

test('nothing to gain, or less than a point: the line is the count, as before', () => {
  for (const gain of [0, 0.4]) {
    const game = dirty(gain);
    game.run(1);
    assert.match(game.status, /^Best charisma: \d+ changed$/, `gain ${gain}`);
  }
});

test('charisma already 30, no answer from the script, a refused piece, another goal: no promise', () => {
  const full = dirty(5, { totals: { bonus: 100, cap: 30 } });
  full.run(1);
  assert.equal(full.status, 'Best charisma: already 30 (maximum)');
  const silent = dirty(5, { lua: { answers: false } });
  silent.run(1);
  assert.match(silent.status, /^Best charisma: \d+ changed$/);
  const half = dirty(5, { lua: { answers: 'before' } });
  half.run(1);
  assert.ok(half.finished()[0].changed > 0);
  assert.match(half.status, /^Best charisma: \d+ changed$/, 'the number from before is another outfit\'s');
  const probe = createGame(large);
  probe.run(1);
  const refused = dirty(5, { rules: { refuse: [probe.clicks.find((c) => c.did === 'on').id] } });
  refused.run(1);
  assert.match(refused.status, /refused/);
  for (const goal of [0, 2, 3]) {
    const game = dirty(5);
    game.run(goal);
    assert.doesNotMatch(game.status, /washed/, `goal ${goal}`);
  }
});

test('"Set all 3" ends with the charisma outfit\'s line, whichever outfit it started from', () => {
  for (const outfit of [0, 1, 2]) {
    const game = dirty(5, { outfit, totals: { cap: 30 } });
    game.run(9);
    assertEnded(game);
    const now = Math.round(game.totals(1).charisma), clean = Math.round(washedTotal(game, 1));
    assert.equal(game.status, `Outfit 2: charisma ${now}, ${clean} if washed`, `from outfit ${outfit + 1}`);
  }
});

test('a row\'s charisma falls with dirt and blood; its washed charisma does not', () => {
  const { InventoryItem } = createGame(large).g;
  InventoryItem.XS_MAP = null;
  InventoryItem.XS_DATA = ['ui_test~icon|A|50|0|0|0|1|1|1|1|7|0||1'];   // made up: base charisma 50
  const row = (fields) => {
    const it = new InventoryItem();
    Object.assign(it, { IconId: 'icon', Weight: 1, Quality: 3, Health: 1, Dirt: 0, Blood: 0 }, fields);
    it.XsApply('ui_test');
    return [it.X0, it.XWash];
  };
  assert.deepEqual(row({}), [36, 36]);
  assert.deepEqual(row({ Dirt: 0.5 }), [21, 36]);
  assert.deepEqual(row({ Dirt: 0.5, Blood: 1 }), [19, 36]);
  assert.ok(row({ Dirt: 0.5, Health: 0 })[1] < 36, 'washing does not mend wear');
});
