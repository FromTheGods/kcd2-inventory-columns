// "Transfer all items" on the chest and loot screen moves what shows: src/ours/transfer/all.as,
// and the three lines in the game's own amount box functions that ask it (a patch).
// The script's half of it, the key, is in tests/test_lua_script.py.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { ROOT, load } from './as2.mjs';
import { InvEnum } from './fakegame.mjs';

const row = (Id, more) => ({ Id, StackIds: [], OutfitPresence: 0, ...more, GetStackIds() { return [this.Id, ...this.StackIds].join('|'); } });

/** The chest screen with these rows showing on each side, and a clock that is moved by hand. */
function chest(found, mine = []) {
  const calls = [];
  const views = [mine, found];
  const datas = views.map((rows) => ({
    CurrentFilter: InvEnum.FILTER_ALL,
    get FocusedItem() { return rows.find((r) => !r.IsHeading); },
    GetViewArray: () => rows,
    Childrens: { Contain: (id) => rows.some((r) => r.Id === id) },
  }));
  const timers = new Map();
  const clock = { now: 0 };
  const g = load({
    InvEnum: { ...InvEnum, TRANSFER_IDX_FIRST: 0, TRANSFER_IDX_SECOND: 1 },
    g_Mode: InvEnum.MODE_STORE,
    g_Idx: 1,
    g_ModalDialogAmount: undefined,
    g_ModalDialogInfo: undefined,
    GetData: (k) => datas[k],
    getTimer: () => clock.now,
    setInterval: (f) => { timers.set(timers.size + 1, f); return timers.size; },
    clearInterval: (id) => { timers.delete(id); },
    flash: { external: { ExternalInterface: { call: (...args) => { calls.push(args); } } } },
  }, 'transfer');
  const tick = (ms = 50) => { clock.now += ms; [...timers.values()].forEach((f) => f()); };
  return { g, datas, views, calls, timers, tick, said: () => calls.splice(0) };
}
const FOUND = () => [{ IsHeading: true, Id: 'h' }, row('a', { StackIds: ['a2', 'a3'] }), row('b')];

test('the screen tells the script the side in view and whether something is left out', () => {
  const { g, datas, said } = chest(FOUND());
  g.fc_xsAskAll();
  assert.deepEqual(said(), [['onXsEvent', 'side:1:0', 0]], 'everything shows');
  for (const setting of [1, 2]) {
    g.ItemView.XS_STOLEN = setting;
    g.fc_xsAskAll();
    assert.deepEqual(said(), [['onXsEvent', 'side:1:1', 0]]);
  }
  g.ItemView.XS_STOLEN = 0;
  datas[1].CurrentFilter = InvEnum.FILTER_WEAPONS;
  g.fc_xsAskAll();
  assert.deepEqual(said(), [['onXsEvent', 'side:1:1', 0]]);
  g.g_Idx = 0;
  g.fc_xsAskAll();
  assert.deepEqual(said(), [['onXsEvent', 'side:0:0', 0]], 'a tab on the other side leaves nothing out on this one');
});

test('a held key moves every row that shows, piles whole, with the amount answered and no box', () => {
  const { g, views, tick, timers, said } = chest(FOUND());
  g.fc_xsTransfer(1);
  assert.deepEqual(said(), [['onFocusChanged', 'a|a2|a3|b', false, false, 1], ['onDoubleClicked', 'a|a2|a3|b', 1]]);
  tick();
  assert.deepEqual(said(), [], 'nothing is confirmed before the game has asked');
  assert.equal(g.XsAmountAsked(164), true);
  assert.equal(g.g_XsMove.max, 164);
  tick();
  assert.deepEqual(said(), [['onAmountDialogConfirmClicked']]);
  tick();
  assert.deepEqual(said(), [], 'confirmed once');
  views[1].splice(1, 2, row('left'));
  assert.equal(g.XsAmountShut(), true);
  tick();
  assert.deepEqual(said(), [['onFocusChanged', 'left', false, false, 1]], 'one row is picked again');
  assert.equal(timers.size, 0);
  assert.equal(g.XsAmountAsked(5), false, 'the next amount box is the player\'s');
  assert.equal(g.XsAmountShut(), false);
});

test('a single thing is moved without the question: the move ends as soon as it is gone', () => {
  const { g, views, tick, timers, said } = chest([row('a')]);
  g.fc_xsTransfer(1);
  tick();
  assert.equal(timers.size, 1, 'still there: the game has not got to it');
  views[1].length = 0;
  said();
  tick();
  assert.equal(timers.size, 0);
  assert.deepEqual(said(), [['onFocusChanged', '', false, false, 1]]);
  assert.equal(g.XsAmountAsked(14), false, 'an amount box right after it is the player\'s');
});

test('a thing the game will not move: the move ends by itself after a second', () => {
  const { g, tick, timers, said } = chest([row('a')]);
  g.fc_xsTransfer(1);
  said();
  tick(900);
  assert.equal(timers.size, 1);
  tick(200);
  assert.equal(timers.size, 0);
  assert.deepEqual(said(), [['onFocusChanged', 'a', false, false, 1]]);
});

test('a tap moves the picked row only, and the amount box is the player\'s', () => {
  const { g, timers, said } = chest(FOUND());
  g.fc_xsTransfer(0);
  assert.deepEqual(said(), [['onFocusChanged', 'a|a2|a3', false, false, 1], ['onDoubleClicked', 'a', 1]]);
  assert.equal(g.XsAmountAsked(14), false);
  assert.equal(timers.size, 0);
});

test('what is in an outfit stays with the player', () => {
  const { g, said } = chest([], [row('worn', { OutfitPresence: 2 }), row('spare')]);
  g.g_Idx = 0;
  g.fc_xsTransfer(1);
  assert.deepEqual(said()[1], ['onDoubleClicked', 'spare', 0]);
  const only = chest([], [row('worn', { OutfitPresence: 1 })]);
  only.g.g_Idx = 0;
  only.g.fc_xsTransfer(1);
  assert.deepEqual(only.said(), [], 'nothing to move: nothing is asked of the game');
});

test('nothing starts over an open box or a move that is still going, and opening a chest ends a move', () => {
  const { g, said, timers } = chest(FOUND());
  for (const box of ['g_ModalDialogAmount', 'g_ModalDialogInfo']) {
    g[box] = {};
    g.fc_xsTransfer(1);
    g.fc_xsTransfer(0);
    g[box] = undefined;
  }
  assert.deepEqual(said(), []);
  g.fc_xsTransfer(1);
  said();
  g.fc_xsTransfer(1);
  g.fc_xsTransfer(0);
  assert.deepEqual(said(), []);
  g.XsMoveEnd();
  assert.equal(timers.size, 0);
  assert.equal(g.g_XsMove, undefined);
});

test('the game\'s own script asks us about its amount box, in both builds, and the screen offers the calls', () => {
  for (const dir of [['patches'], ['patches', 'et']]) {
    const patch = readFileSync(path.join(ROOT, ...dir, 'transfer', 'scripts', 'frame_1', 'DoAction.as.patch'), 'utf8');
    for (const line of ['if(XsAmountAsked(max))', 'if(XsAmountShut())', 'return g_XsMove.max;']) {
      assert.ok(patch.includes(line), dir.join('/') + ': ' + line);
    }
  }
  const xml = readFileSync(path.join(ROOT, 'patches', 'uielements', 'ItemTransfer.xml.patch'), 'utf8');
  for (const name of ['fc_xsAskAll', 'fc_xsTransfer', 'onXsEvent']) {
    assert.ok(xml.includes('"' + name + '"'), name);
  }
  const headers = readFileSync(path.join(ROOT, 'src', 'ours', 'transfer', 'headers.as'), 'utf8');
  assert.match(headers, /function XsOpened\(\)\s*\{\s*XsMoveEnd\(\);/);
});
