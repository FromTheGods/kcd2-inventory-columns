// Tests on REAL inventories, which are the game's data and so are never in the repository.
//
// They run on every file under build/dumps/ (git ignores build/). Where that folder is empty or
// missing, as on GitHub, this file registers no tests at all. To add one:
//
//   1. In the game, open the inventory, open the console and type  xs_dump
//   2. Copy kcd.log (or just its "dump" lines) to  build/dumps/<any name>.txt
//   3. node tests/planner/run.mjs
//
// The made-up inventories under fixtures/ carry the tests of the mod's logic. What only real
// data can show is here: that the readings in docs/NOTES.md come out, and that the planner and
// the job hold up on gear as the game really has it.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { ROOT } from './as2.mjs';
import { localDumps, tables } from './fixture.mjs';
import { createGame } from './fakegame.mjs';
import { planFor, brokenRules, wornBySlot, sameLayerTie, randomGame, assertEnded } from './expect.mjs';

const GOALS = [0, 1, 2, 3];
const GENERATED = path.join(ROOT, 'src', 'generated', 'XsData.snippet');

for (const fx of localDumps()) {
  const label = `build/dumps/${fx.name}`;

  test(`${label}: the body is the one docs/NOTES.md describes (35 subparts, 42 in all)`, () => {
    assert.equal(Object.keys(fx.imp).length, 35);
    assert.equal(Object.values(fx.imp).reduce((a, b) => a + b, 0), 42);
    const game = createGame(fx);
    assert.equal(game.g.XsLook({}, 1), 0, 'naked: charisma 0');
    assert.equal(game.g.XsLook({}, 2), 400 - 80 - 60, 'naked: conspicuousness 80, visibility 60');
    assert.equal(game.g.InventoryItem.XS_IMP_TOTAL, 42, 'the mod\'s own count, made when it first reads the tables');
  });

  test(`${label}: its tables are the ones this machine's build would use`, (t) => {
    if (!existsSync(GENERATED)) {
      t.skip('src/generated/XsData.snippet has not been made here (tools/scripts/gen_stats.py)');
      return;
    }
    const text = readFileSync(GENERATED, 'utf8');
    const arch = Object.fromEntries(/XS_ARCH = "(.*)";/.exec(text)[1].split(';').map((row) => row.split(':')));
    const mine = tables(fx);
    // the game hands the importances out in no fixed order; compare them as a set
    assert.deepEqual(mine.XS_IMP.split(',').sort(), /XS_IMP = "(.*)";/.exec(text)[1].split(',').sort());
    if (mine.XS_PART !== '') {
      assert.deepEqual(mine.XS_PART.split(',').sort(), /XS_PART = "(.*)";/.exec(text)[1].split(',').sort());
    }
    for (const row of mine.XS_ARCH.split(';')) {
      const [id, cover] = row.split(':');
      assert.equal(cover, arch[id], `archetype ${id}`);
    }
  });

  test(`${label}: a padded jacket with noise 31 that covers 20 of the 42 gives noise 15 (docs/NOTES.md)`, (t) => {
    const game = createGame(fx);
    const covered = (it) => game.cover(it).reduce((sum, [s]) => sum + (fx.imp[s] || 0), 0);
    const jacket = game.items.find((it) => it.XKind === 'A' && it.X3 === 31 && covered(it) === 20);
    if (!jacket) {
      t.skip('no such piece in this inventory');
      return;
    }
    const sum = 400 - game.g.XsLook({ [jacket.XSlot]: jacket }, 2);
    const withoutNoise = (20 * (jacket.X1 + jacket.X2) + 22 * 140) / 42;
    assert.equal(Math.round(sum - withoutNoise), 15);
  });

  test(`${label}: every goal on every outfit ends cleanly, within 60 steps, and a second run changes nothing`, () => {
    for (const outfit of [0, 1, 2]) {
      for (const goal of GOALS) {
        const where = `outfit ${outfit + 1}, goal ${goal}`;
        const game = createGame(fx, { outfit });
        assert.equal(game.run(goal), true, where);
        assertEnded(game);
        const first = game.finished()[0];
        assert.match(first.text, /^\d+ changed$/, where);
        assert.ok(first.steps <= 60, `${where}: ${first.steps} steps`);
        assert.deepEqual(game.clicks.filter((c) => c.did === 'nothing'), [], where);
        const clicks = game.clicks.length;
        game.run(goal);
        assert.equal(game.clicks.length, clicks, `${where}: the second run clicked again`);
      }
    }
  });

  test(`${label}: no plan breaks the planner's own tables, on 100 random parts of it`, () => {
    for (let seed = 1; seed <= 100; seed++) {
      const game = randomGame(createGame, fx, seed);
      const now = wornBySlot(game);
      for (const goal of GOALS) {
        const want = planFor(game, goal);
        assert.deepEqual(brokenRules(game, want), [], `seed ${seed}, goal ${goal}`);
        if (goal === 1 || goal === 2) {
          assert.ok(game.g.XsLook(want, goal) >= game.g.XsLook(now, goal), `seed ${seed}, goal ${goal}: the plan scores below what is worn`);
        }
      }
    }
  });

  test(`${label}: the planner's sum of an outfit is the fake game's`, () => {
    let compared = 0;
    for (let seed = 1; seed <= 100; seed++) {
      const game = randomGame(createGame, fx, 500 + seed);
      if (sameLayerTie(game)) continue;
      compared++;
      const worn = game.worn();
      const real = game.totals();
      const def = game.defence();
      const charisma = game.g.XsLook(wornBySlot(game), 1) - def * 0.00001 - worn.length * 0.000001;
      assert.ok(Math.abs(charisma - real.charisma) < 1e-9, `seed ${seed}: ${charisma} and ${real.charisma}`);
      const guard = game.g.XsLook(wornBySlot(game), 0) - real.charisma * 0.001 - worn.length * 0.000001;
      assert.ok(Math.abs(guard - def) < 1e-6, `seed ${seed}: defence ${guard} and ${def}`);
    }
    assert.ok(compared > 0);
  });
}
