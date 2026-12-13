// The equip job (src/ours/list/job.as): the state machine that puts a plan on one double-click
// at a time, checks the result against the game's own totals, and puts the old outfit back.
// Each test builds a game, presses a button, lets the clock run and looks at what is worn.
// The inventories are the made-up ones under fixtures/.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadFixture } from './fixture.mjs';
import { createGame, InvEnum } from './fakegame.mjs';
import { assertEnded, planFor } from './expect.mjs';

const small = loadFixture('small');
const large = loadFixture('large');
const GOALS = [0, 1, 2, 3];
const NAMES = ['Best protection', 'Best charisma', 'Best stealth', 'Balanced'];
const MAX_STEPS = 60;   // the job stops asking for a next step after this many (XsEquipStep)

const change = (fx, id, fields) => ({ ...fx, items: fx.items.map((it) => (it.id === id ? { ...it, ...fields } : it)) });
const refusedClicks = (game) => game.clicks.filter((c) => c.did === 'nothing');
const clicksOn = (game, id) => game.clicks.filter((c) => c.id === id);
const describe = (game) => game.clicks.map((c) => `${c.did} ${c.name}`).join(', ');
/** In how many slots the armour worn now is not the armour worn at the start. */
function slotsThatDiffer(game, startIds) {
  const slot = (ids) => Object.fromEntries(ids.map((id) => game.item(id)).filter((it) => it.XKind === 'A').map((it) => [it.XSlot, it.Id]));
  const was = slot(startIds), now = slot(game.wornIds());
  return [...new Set([...Object.keys(was), ...Object.keys(now)])].filter((s) => was[s] !== now[s]).length;
}

for (const fx of [small, large]) {
  for (const goal of GOALS) {
    test(`${fx.name} inventory, goal ${goal}: the job ends, g_XsJob is undefined, the interval is cleared`, () => {
      const game = createGame(fx);
      game.equip(goal);
      assert.notEqual(game.job, undefined, 'the job started');
      assert.equal(game.intervals, 1);
      assert.equal(game.clock.runUntilIdle(), true, 'the job never ended');
      assertEnded(game);
      const done = game.finished();
      assert.equal(done.length, 1);
      assert.equal(done[0].goal, goal);
      assert.match(done[0].text, /^\d+ changed$/);
      assert.equal(done[0].changed, game.clicks.length);
      assert.ok(done[0].changed > 0);
      assert.equal(game.status, `${NAMES[goal]}: ${done[0].text}`);
      assert.deepEqual(refusedClicks(game), [], 'the game refused nothing: under-layers went on first');
    });
  }
}

test('every inventory, outfit and goal: no run takes more than 60 steps, and a second run changes nothing', () => {
  for (const fx of [small, large]) {
    for (const outfit of [0, 1, 2]) {
      for (const goal of GOALS) {
        const where = `${fx.name}, outfit ${outfit + 1}, goal ${goal}`;
        const game = createGame(fx, { outfit });
        assert.equal(game.run(goal), true, where);
        assertEnded(game);
        const first = game.finished()[0];
        assert.ok(first.steps <= MAX_STEPS, `${where}: ${first.steps} steps`);
        assert.equal(game.logged('stopped at the limit').length, 0, where);
        const worn = game.wornIds();
        const clicks = game.clicks.length;
        assert.equal(game.run(goal), true, where);
        assert.equal(game.finished()[1].text, '0 changed', where);
        assert.equal(game.clicks.length, clicks, where);
        assert.deepEqual(game.wornIds(), worn, where);
      }
    }
  }
});

test('a game that is slow, fails first tries and refuses a piece: still no run over 60 steps', () => {
  const hard = {
    rules: { failFirst: ['L12', 'L19', 'L23', 'L01', 'L09', 'L15'], refuse: ['L21', 'L10'], exclusive: [['L17', 'L12']] },
    lua: { delayMs: 250 },
    equipDelayMs: 400,
  };
  for (const outfit of [0, 1, 2]) {
    for (const goal of GOALS) {
      const where = `outfit ${outfit + 1}, goal ${goal}`;
      const game = createGame(large, { ...hard, outfit });
      assert.equal(game.run(goal), true, where);
      assertEnded(game);
      const done = game.finished()[0];
      assert.ok(done.steps <= MAX_STEPS, `${where}: ${done.steps} steps`);
      assert.equal(game.logged('stopped at the limit').length, 0, where);
      assert.ok(!(game.isWorn(game.item('L17')) && game.isWorn(game.item('L12'))), where);
      assert.ok(!game.isWorn(game.item('L21')) && !game.isWorn(game.item('L10')), where);
    }
  }
});

test('a second press while a job runs is ignored', () => {
  const game = createGame(large);
  game.equip(0);
  game.clock.advance(500);
  game.equip(1);
  game.equip(9);
  game.clock.runUntilIdle();
  assertEnded(game);
  assert.deepEqual(game.finished().map((d) => d.goal), [0]);
});

test('the buttons do nothing outside the player\'s own inventory, or while the list is not active', () => {
  for (const set of [(g) => { g.g.g_Mode = InvEnum.MODE_SHOP_PLAYER; }, (g) => { g.g.g_ActiveState = false; }]) {
    const game = createGame(large);
    set(game);
    for (const goal of [0, 1, 2, 3, 9, 101, 200]) game.equip(goal);
    assert.equal(game.job, undefined);
    assert.equal(game.intervals, 0);
    assert.deepEqual(game.clicks, []);
  }
});

test('on another tab the job opens the All tab first, so it sees the gear', () => {
  const plain = createGame(large);
  plain.run(0);
  const game = createGame(large);
  game.g.g_Data.CurrentFilter = InvEnum.FILTER_FOOD;
  assert.equal(game.run(0), true);
  assert.equal(game.g.g_Data.CurrentFilter, InvEnum.FILTER_ALL);
  assert.deepEqual(game.wornIds(), plain.wornIds());
});

// ---- the check against the game's own totals ----

test('charisma already 30: nothing is changed', () => {
  const game = createGame(large, { totals: { bonus: 20, cap: 30 } });
  const worn = game.wornIds();
  assert.equal(game.run(1), true);
  assertEnded(game);
  assert.equal(game.status, 'Best charisma: already 30 (maximum)');
  assert.deepEqual(game.clicks, []);
  assert.deepEqual(game.wornIds(), worn);
});

test('charisma a little under 30 is not "already 30"', () => {
  const game = createGame(large, { totals: { bonus: 8.1, cap: 30 } });
  assert.ok(game.totals().charisma < 29.995 && game.totals().charisma > 29.9);
  game.run(1);
  assert.notEqual(game.status, 'Best charisma: already 30 (maximum)');
  assert.ok(game.clicks.length > 0);
});

test('a result the game says is worse: exactly the start outfit is put back', () => {
  for (const goal of [1, 2]) {
    for (const outfit of [0, 1, 2]) {
      // The game counts every new piece against the player, a rule the mod's own sum cannot
      // know: charisma goes down, or (for stealth) the noise goes up.
      const louder = (t, g) => ({ ...t, noise: t.noise + 100 * g.worn().filter((it) => !g.startWorn.has(it.Id)).length });
      const game = createGame(large, { outfit, totals: goal === 1 ? { changePenalty: 5 } : { adjust: louder } });
      const start = game.wornIds();
      assert.equal(game.run(goal), true);
      assertEnded(game);
      const where = `goal ${goal}, outfit ${outfit + 1}: ${describe(game)}`;
      assert.equal(game.status, `${NAMES[goal]}: kept yours, none better`, where);
      assert.deepEqual(game.wornIds(), start, where);
      assert.equal(game.logged('worse than before: putting the old outfit back').length, 1, where);
      assert.ok(game.clicks.length > 0, where);
    }
  }
});

test('one piece of the plan that the game counts against the player is enough to put the outfit back', () => {
  const game = createGame(large, { totals: { penalty: { L07: 12 } } });   // the riding boots
  const start = game.wornIds();
  game.run(1);
  assert.equal(game.status, 'Best charisma: kept yours, none better');
  assert.deepEqual(game.wornIds(), start);
});

test('a better result is kept: the game\'s own total went up', () => {
  const game = createGame(large, { totals: { bonus: 3, cap: 30 } });
  const before = game.totals().charisma;
  game.run(1);
  assert.match(game.status, /^Best charisma: \d+ changed$/);
  assert.ok(game.totals().charisma > before);
  assert.equal(game.logged('check goal 1: the game says before').length, 1);
  assert.equal(game.logged('worse than before').length, 0);
});

test('stealth: a result worse by 0.3 of a point is seen, and the old outfit is put back', () => {
  // The script sends the three stealth numbers in ten-thousandths of the game's fraction. When
  // it sent hundredths, noise came in whole points and a change of 0.3 was rounded away.
  for (const [what, worse] of [['noise', { noise: 20.3 }], ['conspicuousness', { conspicuousness: 40.3 }], ['visibility', { visibility: 40.3 }]]) {
    const changed = (g) => g.wornIds().join() !== [...g.startWorn].sort().join();
    const fixed = { charisma: 5, conspicuousness: 40, visibility: 40, noise: 20 };
    const game = createGame(large, { totals: { adjust: (_t, g) => (changed(g) ? { ...fixed, ...worse } : fixed) } });
    const start = game.wornIds();
    assert.equal(game.run(2), true);
    assertEnded(game);
    const said = /before (-?[\d.]+) after (-?[\d.]+)$/.exec(game.logged('check goal 2')[0]);
    assert.ok(Math.abs((Number(said[1]) - Number(said[2])) - 0.3) < 0.006, `${what}: the job saw ${said[1]} and ${said[2]}`);
    assert.equal(game.status, 'Best stealth: kept yours, none better', what);
    assert.deepEqual(game.wornIds(), start, what);
  }
});

test('stealth: a result better by 0.3 of a point is kept', () => {
  const changed = (g) => g.wornIds().join() !== [...g.startWorn].sort().join();
  const fixed = { charisma: 5, conspicuousness: 40, visibility: 40, noise: 20 };
  const game = createGame(large, { totals: { adjust: (_t, g) => (changed(g) ? { ...fixed, noise: 19.7 } : fixed) } });
  game.run(2);
  assertEnded(game);
  assert.match(game.status, /^Best stealth: \d+ changed$/);
});

test('the console command xs_test_restore runs best charisma and then puts the old outfit back', () => {
  const game = createGame(large);
  const start = game.wornIds();
  game.equip(101);
  game.clock.runUntilIdle();
  assertEnded(game);
  assert.equal(game.status, 'Best charisma: kept yours, none better');
  assert.deepEqual(game.wornIds(), start);
});

// ---- the put-back, when it cannot be done in full ----

test('a put-back with one piece permanently refused says the old outfit is not fully back, 1 piece differs', () => {
  // the buckle shoes are worn at the start, come off for the riding boots, and never go on again
  const game = createGame(large, { totals: { changePenalty: 5 }, rules: { refuse: ['L06'] } });
  const start = game.wornIds();
  assert.equal(game.run(1), true);
  assertEnded(game);
  assert.equal(game.status, 'Best charisma: old outfit not fully back, 1 piece differs');
  assert.deepEqual(start.filter((id) => !game.wornIds().includes(id)), ['L06']);
  assert.equal(clicksOn(game, 'L06').length, 2, 'it was tried twice, not more');
});

test('a put-back with two pieces refused counts both', () => {
  const game = createGame(large, { totals: { changePenalty: 5 }, rules: { refuse: ['L06', 'L27'] } });
  game.run(1);
  assert.equal(game.status, 'Best charisma: old outfit not fully back, 2 pieces differ');
});

test('a put-back that leaves a new piece on says so, instead of "kept yours"', () => {
  // Here the game lets a quilted jack stay on over a tunic, which the mod's list of slots that
  // cannot be shared does not expect. Putting the tunic back does not take the jack off, so
  // one slot holds something it did not hold at the start.
  const game = createGame(small, { totals: { changePenalty: 5 }, rules: { clash: false } });
  const start = game.wornIds();
  game.run(1);
  assertEnded(game);
  assert.deepEqual(game.wornIds().filter((id) => !start.includes(id)), ['s05'], 'the jack is still on');
  assert.equal(game.status, 'Best charisma: old outfit not fully back, 1 piece differs');
});

test('after any put-back the status line tells the truth about what is worn', () => {
  const variants = [{}, { clash: false }, { needs: false }, { withFeet: false }, { refuse: ['L06'] }, { refuse: ['L16', 'L25'] },
    { failFirst: ['L04', 'L16', 'L06'] }, { exclusive: [['L04', 'L16']] }, { clash: false, needs: false, refuse: ['L27'] }];
  let seenBoth = 0;
  for (const rules of variants) {
    for (const goal of [1, 2]) {
      for (const outfit of [0, 1, 2]) {
        const game = createGame(large, { outfit, rules });
        if (rules.exclusive) game.item('L16').OutfitPresence &= ~1;   // an outfit the rule allows
        game.markStart();
        const start = game.wornIds();
        game.equip(100 + goal);   // run the goal, then act as if the game said "worse"
        assert.equal(game.clock.runUntilIdle(), true);
        assertEnded(game);
        const where = `${JSON.stringify(rules)}, goal ${goal}, outfit ${outfit + 1}: ${game.status}`;
        const differ = slotsThatDiffer(game, start);
        const text = game.finished()[0].text;
        if (/ changed/.test(text)) continue;   // nothing was put on, so nothing to put back
        if (differ === 0) assert.equal(text, 'kept yours, none better', where);
        else assert.equal(text, `old outfit not fully back, ${differ} ${differ === 1 ? 'piece differs' : 'pieces differ'}`, where);
        seenBoth |= differ === 0 ? 1 : 2;
      }
    }
  }
  assert.equal(seenBoth, 3, 'both endings came up');
});

// ---- pieces that will not stay on ----

test('two pieces that take each other off: one is left out, in a handful of steps', () => {
  // protection plans the ring hood (L10) and the long ring shirt (L12); here the game lets only one be worn
  const plain = createGame(large);
  plain.run(0);
  const game = createGame(large, { rules: { exclusive: [['L10', 'L12']] } });
  assert.equal(game.run(0), true);
  assertEnded(game);
  const hood = game.isWorn(game.item('L10')), shirt = game.isWorn(game.item('L12'));
  assert.ok(hood !== shirt, `one of the two is worn, not both and not neither: ${describe(game)}`);
  assert.equal(game.logged('take each other off; leaving out').length, 1);
  assert.equal(game.logged('it will be put on again').length, 1);
  const extra = game.finished()[0].steps - plain.finished()[0].steps;
  assert.ok(extra >= 1 && extra <= 5, `${extra} more steps than without the clash: ${describe(game)}`);
  assert.ok(game.clicks.length - plain.clicks.length <= 4, describe(game));
});

test('two pieces that take each other off, for charisma: the plan is made again without one', () => {
  const game = createGame(large, { rules: { exclusive: [['L17', 'L12']] } });   // fine long coat and long ring shirt
  assert.equal(game.run(1), true);
  assertEnded(game);
  assert.ok(game.isWorn(game.item('L17')) && !game.isWorn(game.item('L12')), describe(game));
  assert.ok(game.isWorn(game.item('L13')), 'the short ring shirt takes the long one\'s place');
  assert.match(game.status, /^Best charisma: \d+ changed$/);
  assert.ok(game.finished()[0].steps <= 20);
});

test('three pieces that knock each other off in a ring: a piece put on three times is left out', () => {
  // Putting the breastplate on takes the long ring shirt off, the arm plates take the breastplate
  // off, the ring shirt takes the arm plates off. No two of them take EACH OTHER off, so the
  // two-piece rule never sees it; without a limit the job would go round until step 60.
  const ring = [['L19', 'L12'], ['L21', 'L19'], ['L12', 'L21']];
  // only for goals whose plan holds all three (balanced leaves the noisy ring shirt out)
  const goals = [0, 1, 3].filter((goal) => {
    const want = planFor(createGame(large), goal);
    return ['L12', 'L19', 'L21'].every((id) => Object.values(want).some((it) => it.Id === id));
  });
  assert.deepEqual(goals.filter((goal) => goal !== 3), [0, 1]);
  for (const goal of goals) {
    const plain = createGame(large);
    plain.run(goal);
    const game = createGame(large, { rules: { takesOff: ring } });
    assert.equal(game.run(goal), true);
    assertEnded(game);
    const where = `goal ${goal}: ${describe(game)}`;
    assert.equal(game.logged('take each other off').length, 0, where);
    assert.ok(game.logged('was put on three times and keeps coming off; leaving it out and planning again').length >= 1, where);
    assert.equal(game.logged('stopped at the limit').length, 0, where);
    const done = game.finished()[0];
    assert.match(done.text, /^\d+ changed$/, where);
    assert.ok(done.steps <= plain.finished()[0].steps + 10, `${done.steps} steps: ${where}`);
    const worn = ['L12', 'L19', 'L21'].filter((id) => game.isWorn(game.item(id)));
    assert.ok(worn.length < 3, where);
    for (const id of ['L12', 'L19', 'L21']) assert.ok(clicksOn(game, id).filter((c) => c.did === 'on').length <= 3, `${id}: ${where}`);
  }
});

test('the step limit: a put-back that goes round in circles stops at 60 steps and says what differs', () => {
  // Shoes and gloves that take each other off, both worn at the start (set by hand; the game
  // would not allow it). The put-back has no "three times" rule, so only the step limit ends it.
  const game = createGame(large, { totals: { changePenalty: 5 }, rules: { takesOff: [['L06', 'L27'], ['L27', 'L06']] } });
  assert.equal(game.run(1), true, 'the job never ended');
  assertEnded(game);
  assert.equal(game.logged('stopped at the limit of 60 steps').length, 1);
  assert.equal(game.finished()[0].steps, MAX_STEPS + 1);
  assert.equal(game.status, 'Best charisma: old outfit not fully back, 1 piece differs');
});

test('the step limit: past 60 steps the job stops where it is and says so', () => {
  // No rule set here drives a run forward past 60 steps any more (see the test above this one
  // for the put-back). So the step count is set by hand, a few pieces into the run.
  const game = createGame(large);
  game.equip(0);
  game.clock.advance(700);
  assert.ok(game.clicks.length >= 2 && game.job !== undefined);
  game.job.steps = MAX_STEPS;
  assert.equal(game.clock.runUntilIdle(), true);
  assertEnded(game);
  assert.equal(game.logged('stopped at the limit of 60 steps').length, 1);
  assert.match(game.status, /^Best protection: \d+ changed, stopped at the step limit$/);
  assert.ok(!game.isWorn(game.item('L01')), 'the plan was not finished');
  assert.ok(game.clicks.length <= 4, 'and nothing more was clicked');
});

test('the step limit: a run that only waits for the game\'s totals past step 60 is not called stopped', () => {
  // The step count goes up on every tick, the ticks spent waiting for the totals too. A run whose
  // plan is finished has nothing left over, however high the count.
  const game = createGame(large, { lua: { delayMs: 600 } });
  game.equip(1);
  for (let i = 0; i < 400 && !(game.job && game.job.endAt !== undefined); i++) game.clock.advance(60);
  assert.ok(game.job && game.job.endAt !== undefined, 'the job never got to its check');
  game.job.steps = MAX_STEPS + 5;
  assert.equal(game.clock.runUntilIdle(), true);
  assertEnded(game);
  assert.equal(game.logged('stopped at the limit').length, 0);
  assert.match(game.status, /^Best charisma: \d+ changed$/);
});

test('one put-on leaves out one piece: the two-piece rule and the "three times" rule do not both fire', () => {
  // The long ring shirt goes on for the third time and takes the ring collar off, and the collar
  // is on record as having taken the shirt off before. The two cannot be worn together: the
  // collar (the lower score) is left out. The shirt must not be left out as well for its third
  // put-on. The moment is set up by hand; no rule set of the fake game leads to it.
  const game = createGame(large);
  game.equip(0);
  const job = game.job, shirt = game.item('L12'), collar = game.item('L26');
  assert.ok(game.g.XsScore(collar, 0) < game.g.XsScore(shirt, 0));
  shirt.OutfitPresence |= 1 << game.outfit;
  assert.ok(!game.isWorn(collar));
  job.wornBefore = { [collar.Id]: collar };
  job.pushes = { [`${collar.Id}>${shirt.Id}`]: true };
  job.ons = { [shirt.Id]: 2 };
  job.pendingId = shirt.Id; job.pendingWorn = false; job.phase = 2; job.pendingAt = game.g.getTimer();
  game.g.XsEquipStep();
  assert.deepEqual(Object.keys(job.banned), [String(collar.Id)]);
  assert.equal(game.logged('take each other off').length, 1);
  assert.equal(game.logged('was put on three times').length, 0);
});

// ---- leg armour with feet ----

test('goal 0: leg armour with feet ends worn together with spurs and without shoes', () => {
  for (const outfit of [0, 1, 2]) {
    const game = createGame(large, { outfit });
    assert.equal(game.run(0), true);
    assertEnded(game);
    const where = `outfit ${outfit + 1}: ${describe(game)}`;
    assert.ok(game.isWorn(game.item('L01')), where);
    assert.ok(game.isWorn(game.item('L09')), where);
    assert.deepEqual(game.wornInSlot(30), [], where);
  }
});

test('goal 0: spurs that drop when the leg armour with feet goes on are put back', () => {
  // outfit 2 wears boots and spurs; here taking the boots off leaves the spurs on, so it is the
  // leg armour going on that drops them
  const game = createGame(large, { outfit: 1, rules: { needs: false } });
  assert.equal(game.run(0), true);
  assertEnded(game);
  assert.equal(game.logged('putting on Leg plates with feet took off Spurs; it will be put on again').length, 1, describe(game));
  assert.ok(game.isWorn(game.item('L01')) && game.isWorn(game.item('L09')));
  assert.deepEqual(game.wornInSlot(30), []);
  assert.equal(game.logged('take each other off').length, 0);
  assert.equal(game.logged('three times').length, 0);
});

// ---- tries and refusals ----

test('a piece whose first try fails goes on at the second', () => {
  const plain = createGame(large);
  plain.run(0);
  const game = createGame(large, { rules: { failFirst: ['L12', 'L19'] } });
  game.run(0);
  assertEnded(game);
  assert.equal(game.status, plain.status);
  assert.match(game.status, /^Best protection: \d+ changed$/);
  assert.ok(game.isWorn(game.item('L12')) && game.isWorn(game.item('L19')));
  assert.equal(refusedClicks(game).length, 2);
});

test('a piece the game always refuses is left out and the next best takes its place', () => {
  const game = createGame(large, { rules: { refuse: ['L19'] } });   // the breastplate
  game.run(0);
  assertEnded(game);
  assert.match(game.status, /^Best protection: \d+ changed, 1 refused$/);
  assert.ok(!game.isWorn(game.item('L19')));
  assert.ok(game.isWorn(game.item('L20')), 'the plated vest is worn instead');
  assert.equal(refusedClicks(game).length, 2, 'two tries, then it is left alone');
  assert.equal(game.logged('the game refused Breastplate twice; leaving it out and planning again').length, 1);
});

test('weapons: blade and shield are put on for protection and balanced, each asked for once', () => {
  for (const goal of [0, 3]) {
    const game = createGame(large);
    game.run(goal);
    assert.ok(game.isWorn(game.item('W1')) && game.isWorn(game.item('W2')) && !game.isWorn(game.item('W3')), `goal ${goal}`);
    assert.equal(clicksOn(game, 'W1').length, 1);
    assert.equal(clicksOn(game, 'W2').length, 1);
  }
  for (const goal of [1, 2]) {
    const game = createGame(large);
    game.run(goal);
    assert.deepEqual(game.clicks.filter((c) => c.id.startsWith('W')), [], `goal ${goal} leaves weapons alone`);
  }
});

test('weapons: a weapon the game does not put on is clicked once, not twice', () => {
  // In the game a weapon double-click opens the game's own slot chooser; if the player closes
  // it, nothing is worn. The job must not open it a second time.
  const one = createGame(large, { rules: { refuse: ['W1'] } });
  assert.equal(one.run(0), true);
  assertEnded(one);
  assert.equal(clicksOn(one, 'W1').length, 1);
  assert.equal(clicksOn(one, 'W2').length, 1);
  assert.ok(one.isWorn(one.item('W2')), 'the shield still goes on');
  assert.match(one.status, /^Best protection: \d+ changed$/, 'one try that did nothing is not "refused"');
  const both = createGame(large, { rules: { refuse: ['W1', 'W2'] } });
  assert.equal(both.run(3), true);
  assertEnded(both);
  assert.equal(clicksOn(both, 'W1').length, 1);
  assert.equal(clicksOn(both, 'W2').length, 1);
  // and a slow game that shows the weapon late is not clicked again either
  const slow = createGame(large, { equipDelayMs: 1200 });
  slow.run(0);
  assert.equal(clicksOn(slow, 'W1').length, 1);
  assert.ok(slow.isWorn(slow.item('W1')));
});

test('weapons: a much better two-handed blade is taken, and the shield that is on comes off', () => {
  let fx = change(large, 'W3', { x: [-99999, -99999, -99999, -99999, 75, 90, 25] });
  fx = change(fx, 'W2', { worn: 1 });
  const game = createGame(fx);
  game.run(0);
  assertEnded(game);
  assert.ok(game.isWorn(game.item('W3')) && !game.isWorn(game.item('W2')) && !game.isWorn(game.item('W1')), describe(game));
  assert.deepEqual(clicksOn(game, 'W2').map((c) => c.did), ['off']);
});

// ---- the script ----

test('no answer from the script: the job still finishes, without the check', () => {
  for (const goal of [1, 2]) {
    const game = createGame(large, { lua: { answers: false } });
    assert.equal(game.run(goal), true);
    assertEnded(game);
    assert.match(game.status, /: \d+ changed$/);
    assert.ok(game.clicks.length > 0);
    assert.deepEqual(game.asked.filter((m) => m.startsWith('stats:')), [`stats:before goal ${goal}`], 'asked once, not again at the end');
    assert.equal(game.logged('check goal').length, 0);
  }
});

test('an answer before but none after: the job finishes and keeps what it put on', () => {
  const game = createGame(large, { lua: { answers: 'before' }, totals: { changePenalty: 5 } });
  assert.equal(game.run(1), true);
  assertEnded(game);
  assert.match(game.status, /^Best charisma: \d+ changed$/);
  assert.equal(game.logged('check goal').length, 0);
});

test('a slow game and a slow script: same outfit as a quick one', () => {
  for (const goal of GOALS) {
    const quick = createGame(large);
    quick.run(goal);
    const slow = createGame(large, { equipDelayMs: 900, lua: { delayMs: 600 } });
    assert.equal(slow.run(goal), true);
    assertEnded(slow);
    assert.deepEqual(slow.wornIds(), quick.wornIds(), `goal ${goal}`);
    assert.equal(refusedClicks(slow).length, 0);
    assert.equal(slow.clicks.length, quick.clicks.length, 'no piece was clicked twice while the game was still thinking');
  }
});

test('a click that shows just after the job stopped waiting for it is not undone by the second try', () => {
  // The job waits 1.5 s for a double-click to show, then counts a failed try and picks the row
  // again. It looks at the row once more before the second click, so a first click that showed
  // in between (here every click takes 1.6 s) is taken as done, not clicked off again.
  // A game slower than about 1.7 s per click cannot be told from one that ignored the click.
  const quick = createGame(large);
  quick.run(0);
  const game = createGame(large, { equipDelayMs: 1600 });
  assert.equal(game.run(0), true);
  assertEnded(game);
  assert.deepEqual(game.wornIds(), quick.wornIds(), `ended with "${game.status}"`);
});

// ---- switching outfit under the job ----

test('switching outfit mid-job stops the job', () => {
  const game = createGame(large);
  game.equip(1);
  game.clock.advance(1000);
  assert.notEqual(game.job, undefined);
  game.switchOutfit(1);
  assert.equal(game.clock.runUntilIdle(), true);
  assertEnded(game);
  assert.equal(game.status, 'Best charisma: stopped, outfit was switched');
  assert.equal(game.finished()[0].text, 'stopped, outfit was switched');
});

test('switching outfit mid-job leaves the new outfit as it was, whenever the switch comes', () => {
  // The job focuses a row on one tick and double-clicks it on the next. A switch between the
  // two must not let that click land in the new outfit.
  for (const goal of GOALS) {
    let tried = 0;
    for (let at = 0; at <= 4000; at += 40) {
      const game = createGame(large);
      const other = game.wornIds(1);
      game.equip(goal);
      game.clock.advance(at);
      if (game.job === undefined) break;
      const clicks = game.clicks.length;
      game.switchOutfit(1);
      game.clock.runUntilIdle();
      assertEnded(game);
      assert.deepEqual(game.wornIds(1), other, `goal ${goal}, switch at ${at} ms`);
      assert.equal(game.clicks.length, clicks, `goal ${goal}, switch at ${at} ms: a click after the switch`);
      assert.equal(game.status, `${NAMES[goal]}: stopped, outfit was switched`);
      tried++;
    }
    assert.ok(tried > 30, `goal ${goal}: only ${tried} moments tried`);
  }
});

test('a protection run logs its plan, with each piece\'s defence and how many body parts it covers', () => {
  const game = createGame(large);
  assert.equal(game.run(0), true);
  assert.equal(game.logged('plan goal 0').length, 1);
  const legs = game.logged('Leg plates with feet [');
  assert.ok(legs.length >= 1, 'the leg plates with feet are in the plan log');
  assert.match(legs[0], / def 120\/95\/40 x2 arch 271 /);
});
