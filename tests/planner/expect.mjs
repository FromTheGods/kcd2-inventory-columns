// Small helpers shared by the test files.
import { test } from 'node:test';
import assert from 'node:assert/strict';

/**
 * A test that is known to fail because of a defect in the mod, kept so the defect stays written
 * down and is noticed the day it is fixed.
 *
 * While the body fails an assertion, the test passes and prints the defect. When the body stops
 * failing, the test FAILS and says so: take the mark off then and make it an ordinary test.
 * The body is never bent to pass. Any error that is not a failed assertion fails the test.
 */
export function expectedFailure(name, defect, body) {
  test(`EXPECTED FAILURE (known defect): ${name}`, (t) => {
    let failure;
    try {
      body(t);
    } catch (e) {
      if (!(e instanceof assert.AssertionError)) throw e;
      failure = e;
    }
    if (!failure) {
      assert.fail('this test passes now, so the defect it stands for is gone. Take the expected-failure mark '
        + `off and keep it as an ordinary test. The defect was: ${defect}`);
    }
    t.diagnostic(`known defect: ${defect}`);
    t.diagnostic(`it still fails with: ${String(failure.message).split('\n')[0]}`);
  });
}

/** A small seeded random number generator (mulberry32), so "random" inventories are the same every run. */
export function random(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6D2B79F5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** The job is over: nothing left in g_XsJob, and no timer of the mod still running. */
export function assertEnded(game) {
  assert.equal(game.job, undefined, 'g_XsJob is still set');
  assert.equal(game.intervals, 0, 'an interval is still running');
  assert.deepEqual(game.unknown, [], 'the mod called something the fake game has no answer for');
}

// ---- looking at plans ----

export const STEALTH_NEVER = [34, 37, 38, 39, 42, 43];   // helmet, mail, plate, sleeves, leg armour, spurs (docs/NOTES.md)

/** The plan for a goal, as { slot: row } with the empty slots left out. */
export function planFor(game, goal) {
  const list = game.g.XsCandidates();
  const want = goal === 1 || goal === 2 ? game.g.XsPlanLook(list, goal) : game.g.XsPlan(list, goal);
  const out = {};
  for (const slot of Object.keys(want)) {
    if (want[slot] !== undefined) out[slot] = want[slot];
  }
  return out;
}

/** What the planner's own tables forbid: the reasons a plan breaks them, [] if none. */
export function brokenRules(game, want) {
  const clash = game.g.g_XsClash, needs = game.g.g_XsNeeds;
  const slots = Object.keys(want).map(Number);
  const feet = slots.some((s) => game.hasFeet(want[s]));
  const out = [];
  for (const s of slots) {
    if (want[s].XSlot !== s) out.push(`slot ${s} holds ${want[s].Name}, a piece for slot ${want[s].XSlot}`);
    for (const other of clash['s' + s] || []) {
      if (slots.includes(other)) out.push(`slots ${s} and ${other} are both planned, and are listed as clashing`);
    }
    const need = needs['s' + s];
    // spurs need boots, or a leg piece with feet to sit on
    if (need !== undefined && !slots.includes(need) && !(s === 43 && feet)) {
      out.push(`${want[s].Name} (slot ${s}) is planned without a piece in slot ${need}`);
    }
  }
  if (feet && slots.includes(30)) out.push('a leg piece with feet is planned together with footwear');
  return out;
}

/** What is worn, as the planner sees an outfit: { slot: row }, armour and clothing only. */
export function wornBySlot(game) {
  const now = {};
  for (const it of game.worn()) {
    if (it.XKind === 'A') now[it.XSlot] = it;
  }
  return now;
}

/**
 * True if two worn pieces sit on the same layer over one subpart. docs/NOTES.md says it is not
 * known which of the two the game shows; the planner and the fake game each take one, so their
 * sums of such an outfit need not agree.
 */
export function sameLayerTie(game) {
  const top = {};
  for (const it of game.worn()) {
    for (const [s, layer] of game.cover(it)) {
      if (top[s] === layer) return true;
      if (top[s] === undefined || layer > top[s]) top[s] = layer;
    }
  }
  return false;
}

/** A game on a random part of a fixture, dressed at random by the fake game's own rules. */
export function randomGame(createGame, fx, seed) {
  const r = random(seed);
  const items = fx.items.filter(() => r() < 0.7).map((it) => ({ ...it, worn: 0 }));
  const game = createGame({ ...fx, items });
  for (const it of [...game.items].sort(() => r() - 0.5)) {
    if (it.XKind === 'A' && r() < 0.5) game.toggle(it.Id);
  }
  game.clicks.length = 0;
  game.markStart();
  return game;
}
