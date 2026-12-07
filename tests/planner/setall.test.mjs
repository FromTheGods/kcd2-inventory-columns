// "Set all 3" (F10): XsAllStart and XsAllStep in src/ours/list/job.as walk the three outfits,
// run each outfit's goal there, and come back to the outfit they started from.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadFixture } from './fixture.mjs';
import { createGame } from './fakegame.mjs';
import { assertEnded } from './expect.mjs';

const large = loadFixture('large');
const count = (list, what) => list.filter((m) => m === what).length;

for (const home of [0, 1, 2]) {
  test(`from outfit ${home + 1}: the run visits all three outfits and ends on the one it started from`, () => {
    const game = createGame(large, { outfit: home });
    // what each outfit should end up wearing: its own goal, run there by itself, without weapons
    const alone = [0, 1, 2].map((outfit) => {
      const one = createGame(large, { outfit });
      one.g.XsEquipGoal(outfit, true);
      one.clock.runUntilIdle();
      return one.wornIds();
    });
    game.equip(9);
    assert.equal(game.intervals, 1);
    assert.equal(game.clock.runUntilIdle(), true, 'the run never ended');
    assertEnded(game);
    assert.equal(game.g.g_XsAll, undefined);
    assert.equal(game.status, 'All three outfits set');
    assert.equal(game.outfit, home, 'back on the outfit it started from');
    assert.deepEqual(game.finished().map((d) => d.goal), [0, 1, 2], 'outfit 1 protection, 2 charisma, 3 stealth');
    for (const outfit of [0, 1, 2]) assert.deepEqual(game.wornIds(outfit), alone[outfit], `outfit ${outfit + 1}`);
    assert.deepEqual(game.clicks.filter((c) => c.id.startsWith('W')), [], 'weapons are left alone in this run');
    // "next outfit" is pressed to get to outfit 1, twice more to pass 2 and 3, and then home
    // again from outfit 3; never twice for one step
    assert.equal(count(game.asked, 'outfitnext'), (3 - home) % 3 + 2 + (home + 1) % 3);
  });
}

test('the goal picked beside each outfit\'s shield is the one run there', () => {
  const game = createGame(large);
  // press the first outfit's picker three times: protection -> charisma -> stealth -> balanced
  const picker = game.g.g_Content.bottomContainer.xsPick0;
  for (let i = 0; i < 3; i++) picker.onPress();
  assert.equal(game.status, 'Outfit 1: Balanced');
  game.equip(9);
  game.clock.runUntilIdle();
  assertEnded(game);
  assert.deepEqual(game.finished().map((d) => d.goal), [3, 1, 2]);
});

test('"Set all 3" in the bottom bar starts the same run', () => {
  const game = createGame(large);
  game.g.g_Content.bottomContainer.xsAll.onPress();
  assert.notEqual(game.g.g_XsAll, undefined);
  game.clock.runUntilIdle();
  assert.equal(game.status, 'All three outfits set');
});

test('the game never switches outfit: the run gives up and says so', () => {
  const game = createGame(large, { lua: { outfitSwitch: false } });
  game.equip(9);
  assert.equal(game.clock.runUntilIdle(), true);
  assertEnded(game);
  assert.equal(game.g.g_XsAll, undefined);
  assert.equal(game.status, 'Could not switch outfits');
  assert.equal(count(game.asked, 'outfitnext'), 8, 'asked eight times, 1.2 s apart');
  assert.deepEqual(game.finished().map((d) => d.goal), [0], 'the outfit that was on was still done');
});

test('a second F10, or a button, while the run is on does nothing', () => {
  const game = createGame(large);
  game.equip(9);
  game.clock.advance(5000);
  game.equip(9);
  game.equip(3);
  game.clock.runUntilIdle();
  assertEnded(game);
  assert.deepEqual(game.finished().map((d) => d.goal), [0, 1, 2]);
});

test('the list closing mid-run stops the run', () => {
  const game = createGame(large);
  game.equip(9);
  game.clock.advance(200);
  game.clock.runUntilIdle(4000);   // somewhere inside the first outfit's job
  game.g.g_ActiveState = false;
  assert.equal(game.clock.runUntilIdle(120000), true);
  assert.equal(game.g.g_XsAll, undefined);
  assert.equal(game.intervals, 0);
});
