// The planner (src/ours/list/planner.as): which pieces it picks for a goal. Nothing is put on
// here; the plan itself is looked at. The inventories are the made-up ones under fixtures/.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { loadFixture } from './fixture.mjs';
import { createGame } from './fakegame.mjs';
import { planFor, brokenRules, wornBySlot, sameLayerTie, randomGame, STEALTH_NEVER } from './expect.mjs';

const small = loadFixture('small');
const large = loadFixture('large');
const GOALS = [0, 1, 2, 3];

// ---- small changes to an inventory, for one test ----
const change = (fx, id, fields) => ({ ...fx, items: fx.items.map((it) => (it.id === id ? { ...it, ...fields } : it)) });
const without = (fx, ...ids) => ({ ...fx, items: fx.items.filter((it) => !ids.includes(it.id)) });
const withItems = (fx, ...items) => ({ ...fx, items: [...fx.items, ...items] });
const defence = (stab, slash, blunt, it) => ({ x: [...it.x.slice(0, 4), stab, slash, blunt] });
const piece = (fx, id) => fx.items.find((it) => it.id === id);
const names = (want) => Object.fromEntries(Object.entries(want).map(([slot, it]) => [slot, it.Name]));

for (const fx of [small, large]) {
  for (const outfit of [0, 1, 2]) {
    test(`${fx.name} inventory, outfit ${outfit + 1}: no plan breaks the planner's own tables`, () => {
      for (const goal of GOALS) {
        const game = createGame(fx, { outfit });
        const want = planFor(game, goal);
        assert.ok(Object.keys(want).length > 0, `goal ${goal} plans nothing at all`);
        assert.deepEqual(brokenRules(game, want), [], `goal ${goal}`);
      }
    });
  }
}

test('200 random inventories and outfits: no plan breaks the planner\'s own tables', () => {
  for (let seed = 1; seed <= 200; seed++) {
    const game = randomGame(createGame, seed % 3 === 0 ? small : large, seed);
    for (const goal of GOALS) {
      assert.deepEqual(brokenRules(game, planFor(game, goal)), [], `seed ${seed}, goal ${goal}, wearing ${game.wornNames().join(', ')}`);
    }
  }
});

test('stealth never plans helmet, mail, plate, sleeves, leg armour or spurs', () => {
  for (const fx of [small, large]) {
    for (const outfit of [0, 1, 2]) {
      const slots = Object.keys(planFor(createGame(fx, { outfit }), 2)).map(Number);
      assert.deepEqual(slots.filter((s) => STEALTH_NEVER.includes(s)), []);
    }
  }
});

test('stealth never plans those pieces from any random outfit either, worn or not', () => {
  // XsPlanLook keeps the worn outfit when no plan beats it. A worn helmet must not ride through on that.
  for (let seed = 1; seed <= 300; seed++) {
    const game = randomGame(createGame, seed % 3 === 0 ? small : large, 5000 + seed);
    const slots = Object.keys(planFor(game, 2)).map(Number);
    assert.deepEqual(slots.filter((s) => STEALTH_NEVER.includes(s)), [], `seed ${seed}, wearing ${game.wornNames().join(', ')}`);
  }
});

test('stealth takes a worn helmet off even when its numbers beat a bare head', () => {
  // A quiet, dark helmet worn over its hood scores better than no helmet by the planner's sum,
  // so "keep what is worn when no plan beats it" would keep it. Stealth never wears a helmet.
  const quiet = change(large, 'L23', { x: [11, 2, 2, 0, 125, 90, 33], worn: 1 });
  const hood = large.items.find((it) => it.slot === 32);
  const fx = { ...quiet, items: quiet.items.filter((it) => it.id === 'L23' || it.id === hood.id).map((it) => ({ ...it, worn: 1 })) };
  const game = createGame(fx, { outfit: 0 });
  assert.deepEqual(game.wornNames().sort(), ['Great helm', hood.name].sort());
  const slots = Object.keys(planFor(game, 2)).map(Number);
  assert.deepEqual(slots.filter((s) => STEALTH_NEVER.includes(s)), []);
});

test('charisma and stealth: a plan that differs from what is worn scores higher, by the planner\'s own sum', () => {
  let differed = 0;
  const ids = (w) => Object.keys(w).filter((s) => w[s] !== undefined).map((s) => `${s}:${w[s].Id}`).sort().join(' ');
  for (let seed = 1; seed <= 200; seed++) {
    const game = randomGame(createGame, seed % 3 === 0 ? small : large, 1000 + seed);
    const now = wornBySlot(game);
    for (const goal of [1, 2]) {
      const plan = planFor(game, goal);
      if (ids(plan) === ids(now)) continue;
      differed++;
      // stealth takes a worn helmet or mail off whatever the sum says; the game's own number judges that
      if (goal === 2 && Object.keys(now).some((s) => STEALTH_NEVER.includes(Number(s)))) continue;
      const planned = game.g.XsLook(plan, goal), worn = game.g.XsLook(now, goal);
      assert.ok(planned > worn, `seed ${seed}, goal ${goal}: planned ${planned}, worn ${worn} (${game.wornNames().join(', ')})`);
    }
  }
  assert.ok(differed > 100, `only ${differed} of 400 plans differed from the worn outfit: the test is not looking at much`);
});

test('charisma and stealth: when nothing better is found, the plan is what is worn, piece for piece', () => {
  for (const goal of [1, 2]) {
    for (const outfit of [0, 1, 2]) {
      const game = createGame(large, { outfit });
      game.run(goal);
      const worn = Object.values(wornBySlot(game)).map((it) => it.Id).sort();
      const clicks = game.clicks.length;
      assert.deepEqual(Object.values(planFor(game, goal)).map((it) => it.Id).sort(), worn, `goal ${goal}, outfit ${outfit + 1}`);
      game.run(goal);
      assert.equal(game.clicks.length, clicks, 'and a run changes nothing');
      assert.equal(game.finished()[1].text, '0 changed');
    }
  }
});

test('charisma: a piece just as good as the one worn is not swapped in', () => {
  // The best outfit for charisma, but wearing a twin of its cap. The twin scores the same, so
  // there is nothing to gain; the plan keeps the twin and nothing is clicked.
  const first = createGame(large);
  first.run(1);
  const best = first.wornIds();
  assert.ok(best.includes('L25'));
  const twin = { ...piece(large, 'L25'), id: 'twin', name: 'Twin cap' };
  const dressed = withItems(large, twin);
  dressed.items = dressed.items.map((it) => ({ ...it, worn: (it.id === 'twin' || (best.includes(it.id) && it.id !== 'L25')) ? 1 : 0 }));
  const game = createGame(dressed);
  assert.equal(planFor(game, 1)[33].Id, 'twin');
  game.run(1);
  assert.deepEqual(game.clicks, []);
  assert.equal(game.status, 'Best charisma: 0 changed');
  // one that really is better is swapped in
  const better = createGame(change(dressed, 'L25', { x: [25, 88, 78, 6, 2, 2, 4] }));
  assert.equal(planFor(better, 1)[33].Id, 'L25');
});

test('the planner\'s sum of an outfit is the fake game\'s, which adds up as docs/NOTES.md says', () => {
  // The fake game adds an outfit up on its own, from the rules in the notes. The planner's XsLook
  // must give the same numbers for anything worn (plus its two small tie-breakers).
  let compared = 0, withDefence = 0;
  for (let seed = 1; seed <= 120; seed++) {
    const game = randomGame(createGame, large, 5000 + seed);
    if (sameLayerTie(game)) continue;
    compared++;
    const worn = game.worn();
    const now = wornBySlot(game);
    const def = game.defence();
    const real = game.totals();
    const where = `seed ${seed}: ${game.wornNames().join(', ')}`;
    const charisma = game.g.XsLook(now, 1) - def * 0.00001 - worn.length * 0.000001;
    assert.ok(Math.abs(charisma - real.charisma) < 1e-9, `${where}: charisma ${charisma}, the game's ${real.charisma}`);
    const seen = 400 - game.g.XsLook(now, 2) + worn.length * 0.000001;
    const realSeen = real.conspicuousness + real.visibility + real.noise;
    assert.ok(Math.abs(seen - realSeen) < 1e-9, `${where}: stealth sum ${seen}, the game's ${realSeen}`);
    const guard = game.g.XsLook(now, 0) - real.charisma * 0.001 - worn.length * 0.000001;
    assert.ok(Math.abs(guard - def) < 1e-6, `${where}: defence ${guard}, the game's ${def}`);
    const balanced = game.g.XsLook(now, 3) - worn.length * 0.000001;
    const realBalanced = def / 3 + Math.min(real.charisma, 30) * 24 - real.noise * 2;
    assert.ok(Math.abs(balanced - realBalanced) < 1e-6, `${where}: balanced ${balanced}, from the game's numbers ${realBalanced}`);
    if (def > 0) withDefence++;
  }
  assert.ok(withDefence > 30, `only ${withDefence} outfits had any defence to compare`);
  assert.ok(compared >= 60, `only ${compared} of 120 outfits could be compared`);
});

test('bare skin counts 0 for charisma, 80 and 60 for being seen (docs/NOTES.md)', () => {
  const game = createGame(large, { outfit: 2 });
  assert.equal(game.g.XsLook({}, 1), 0);
  assert.equal(game.g.XsLook({}, 2), 400 - 80 - 60);
});

// ---- protection and balanced: legs and footwear are one choice ----

test('leg armour with feet that beats plain legs and boots together: no boots, spurs kept', () => {
  for (const goal of [0, 3]) {
    const want = names(planFor(createGame(large), goal));
    assert.equal(want[42], 'Leg plates with feet', `goal ${goal}`);
    assert.equal(want[41], 'Quilted hose');
    assert.equal(want[30], undefined, 'no footwear under leg plates with feet');
    assert.equal(want[43], 'Spurs');
    assert.equal(want[40], undefined);
  }
});

test('protection: leg plates with feet beat plain leg plates and boots with a little more on paper', () => {
  // Seen in the game on 2026-12-13: half plate legs (88/63/24) and boots were kept over leg
  // plates with feet (87/63/22), because the old sum added the pieces' own numbers. The game's
  // leg row went from 118/102/54 to 200/163/74 with the plates with feet on: they cover the feet
  // as well as the legs, and the feet count in that row as much as the legs do.
  let fx = change(large, 'L01', defence(87, 63, 22, piece(large, 'L01')));
  fx = change(fx, 'L02', defence(88, 63, 24, piece(large, 'L02')));
  // and plates on the thighs only, the case it was first taken for
  const thighs = { ...change(fx, 'L02', { arch: '272' }), arch: { ...fx.arch, 272: [[150, 14], [151, 14]] } };
  for (const [what, inv] of [['plain leg plates', fx], ['thigh plates', thighs]]) {
    for (const goal of [0, 3]) {
      const want = names(planFor(createGame(inv), goal));
      assert.equal(want[42], 'Leg plates with feet', `${what}, goal ${goal}`);
      assert.equal(want[30], undefined, `${what}, goal ${goal}: no footwear under leg plates with feet`);
      assert.equal(want[43], 'Spurs', `${what}, goal ${goal}`);
    }
  }
});

test('weak leg armour with feet and strong boots: the plain legs and the boots are kept', () => {
  // The leg plates with feet are a little better than the plain ones, but not by as much as a
  // very strong pair of boots is worth (they cover the shins as well as the feet); wearing the
  // plates with feet would mean giving the boots up.
  const plain = piece(large, 'L02');
  let fx = change(large, 'L01', defence(plain.x[4] + 3, plain.x[5] + 2, plain.x[6] + 1, piece(large, 'L01')));
  fx = change(fx, 'L07', defence(60, 70, 50, piece(large, 'L07')));
  const want = names(planFor(createGame(fx), 0));
  assert.equal(want[42], 'Leg plates');
  assert.equal(want[30], 'Riding boots');
  assert.equal(want[43], 'Spurs');
  // with no footwear worth that much, the same leg plates with feet are worth it
  const weak = change(without(fx, 'L06', 'L08'), 'L07', defence(1, 1, 1, piece(large, 'L07')));
  const weakBoots = names(planFor(createGame(weak), 0));
  assert.equal(weakBoots[42], 'Leg plates with feet');
  assert.equal(weakBoots[30], undefined);
});

test('without leg armour with feet: plain leg plates, boots, and spurs on the boots', () => {
  const want = names(planFor(createGame(without(large, 'L01')), 0));
  assert.equal(want[42], 'Leg plates');
  assert.equal(want[30], 'Riding boots');
  assert.equal(want[43], 'Spurs');
});

test('hose with feet is never planned together with boots', () => {
  // no padded hose here, so the choice is among the plain hose slot's pieces
  const base = without(large, 'L03');
  const weak = names(planFor(createGame(base), 0));
  assert.ok(weak[40] === 'Soft dark hose' || weak[40] === 'Brown hose', `weak hose with feet: plain hose and boots win, not ${weak[40]}`);
  assert.equal(weak[30], 'Riding boots');
  const strong = change(base, 'L30', defence(40, 40, 40, piece(large, 'L30')));
  for (const goal of [0, 3]) {
    const want = names(planFor(createGame(strong), goal));
    assert.equal(want[40], 'Footed hose', `goal ${goal}`);
    assert.equal(want[30], undefined, 'no boots over hose with feet');
    assert.equal(want[43], 'Spurs', 'spurs sit on the feet of the hose');
  }
  // charisma and stealth, with the footed hose made the finest and the quietest hose there is
  const fine = change(base, 'L30', { x: [30, 0, 0, 0, 3, 3, 4] });
  for (const goal of GOALS) {
    for (const outfit of [0, 1, 2]) {
      const game = createGame(fine, { outfit });
      const want = planFor(game, goal);
      assert.deepEqual(brokenRules(game, want), [], `goal ${goal}, outfit ${outfit + 1}`);
      assert.ok(!(want[40] && want[40].Id === 'L30' && want[30]), `goal ${goal}, outfit ${outfit + 1}: footed hose with boots`);
    }
  }
});

test('protection and balanced: no other hose, leg armour, footwear and spurs score higher than the plan', () => {
  // The climb changes one slot at a time. Here every choice for the five leg and foot slots is
  // tried with the rest of the plan kept, and none that the planner's own tables allow beats it.
  const LEGS = [30, 40, 41, 42, 43];
  let tried = 0;
  for (let seed = 1; seed <= 150; seed++) {
    const fx = seed % 2 ? large : without(large, 'L01', 'L30');
    const game = randomGame(createGame, fx, 9000 + seed);
    const list = game.g.XsCandidates().filter((it) => game.g.XsUsable(it));
    for (const goal of [0, 3]) {
      const want = planFor(game, goal);
      const mine = game.g.XsLook(want, goal);
      let combos = [{ ...want }];
      for (const slot of LEGS) delete combos[0][slot];
      for (const slot of LEGS) {
        const options = [undefined, ...list.filter((it) => it.XSlot === slot)];
        combos = combos.flatMap((w) => options.map((it) => (it === undefined ? w : { ...w, [slot]: it })));
      }
      for (const w of combos) {
        if (brokenRules(game, w).length > 0) continue;
        tried++;
        const v = game.g.XsLook(w, goal);
        assert.ok(v <= mine + 0.0001, `seed ${seed}, goal ${goal}: ${JSON.stringify(names(w))} scores ${v}, the plan ${mine}`);
      }
    }
  }
  assert.ok(tried > 1000, `only ${tried} choices were tried`);
});

test('padded hose wins a tie with plain hose', () => {
  const padded = piece(large, 'L03');
  const same = { ...padded, id: 'same', name: 'Plain hose, just as good', slot: 40, arch: '260', worn: 0 };
  const fx = { ...large, items: [{ ...padded, worn: 0 }, same] };
  for (const goal of [0, 3]) {
    const game = createGame(fx, { outfit: 2 });
    assert.equal(game.g.XsScore(game.item('L03'), goal), game.g.XsScore(game.item('same'), goal));
    const want = planFor(game, goal);
    assert.equal(want[41].Id, 'L03');
    assert.equal(want[40], undefined);
  }
});

// ---- the rest ----

test('a ring hood and a long ring shirt are planned together (the game wears both)', () => {
  const want = names(planFor(createGame(large), 0));
  assert.equal(want[23], 'Ring hood');
  assert.equal(want[37], 'Long ring shirt');
});

test('pieces the player cannot use are left out: worn out, too heavy, too fiddly', () => {
  const body = (fx) => planFor(createGame(fx), 0)[38].Name;
  assert.equal(body(large), 'Breastplate');
  assert.equal(body(change(large, 'L19', { health: 0.05 })), 'Plated vest', 'under 10% condition');
  assert.equal(body(change(large, 'L19', { str: large.str + 1 })), 'Plated vest', 'needs more strength');
  assert.equal(body(change(large, 'L19', { agi: large.agi + 1 })), 'Plated vest', 'needs more agility');
  assert.equal(body(change(large, 'L19', { str: large.str })), 'Breastplate', 'needs exactly the strength there is');
  // a worn-out piece that is on already stays in the running
  assert.equal(planFor(createGame(change(large, 'L17', { health: 0.05 })), 1)[7].Name, 'Fine long coat');
});

test('only the player\'s own wearable gear is a candidate', () => {
  const game = createGame(large);
  game.item('L19').InventoryId = 'the horse';
  game.item('L20').IsHorseEquip = true;
  game.items.push({ ...game.item('L21'), Id: 'belt', Name: 'Belt', XSlot: 44 }, { ...game.item('L21'), Id: 'head', IsHeading: true });
  const ids = [...game.g.XsCandidates()].map((it) => it.Id);
  assert.equal(ids.length, 30 - 2, 'the 30 pieces of armour less the two taken away; no weapons');
  for (const id of ['L19', 'L20', 'belt', 'head', 'W1']) assert.ok(!ids.includes(id), id);
});

test('weapons: one-handed blade and shield, or the two-handed blade if it is a fifth better', () => {
  const pick = (fx) => {
    const res = createGame(fx).g.XsWeaponPlan();
    return [res.main && res.main.Name, res.shield && res.shield.Name];
  };
  assert.deepEqual(pick(large), ['Short blade', 'Round shield'], '78 is not 20% over 70');
  assert.deepEqual(pick(change(large, 'W3', { x: [-99999, -99999, -99999, -99999, 75, 85, 25] })), ['Long blade', undefined]);
  assert.deepEqual(pick(without(large, 'W1')), ['Long blade', undefined]);
  assert.deepEqual(pick(without(large, 'W1', 'W3')), [undefined, 'Round shield']);
});
