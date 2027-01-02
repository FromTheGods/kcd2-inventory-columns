// The stolen filter: the hand button at the top left of a list steps through everything,
// only stolen things, and no stolen things. XsStolen... in src/ours/list/chrome.as, XsHides in src/ours/shared/ItemView.members.as, and the
// two lines in the game's InventoryData that ask it (a patch, so only their being there is tested).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { ROOT, load } from './as2.mjs';
import { loadFixture } from './fixture.mjs';
import { createGame, InvEnum, Clip } from './fakegame.mjs';
import { assertEnded } from './expect.mjs';

const large = loadFixture('large');

/** A game where these many armour pieces and weapons are stolen. */
function thief(armour = 2, weapons = 1, options) {
  const game = createGame(large, options);
  game.items.filter((it) => it.XKind === 'A').slice(0, armour).forEach((it, i) => { it.Stolen = 1 + (i % 2); });
  game.items.filter((it) => it.XKind === 'W').slice(0, weapons).forEach((it) => { it.Stolen = 1; });
  return game;
}
const button = (game) => game.g.g_Content.sortContainer.xsStolen;

test('the button shows only what is stolen, red hand or white, a second press hides that, a third shows everything', () => {
  const game = thief();
  const all = game.visible().length;
  button(game).onPress();
  assert.equal(game.visible().length, 3);
  assert.ok(game.visible().every((it) => it.Stolen > 0));
  assert.equal(game.status, 'Showing stolen only');
  assert.deepEqual(game.redraws, ['headings', 'rows'], 'headings are worked out again before the rows');
  button(game).onPress();
  assert.equal(game.visible().length, all - 3);
  assert.ok(game.visible().every((it) => !(it.Stolen > 0)));
  assert.equal(game.status, 'Stolen things are hidden');
  button(game).onPress();
  assert.equal(game.visible().length, all);
  assert.equal(game.status, 'Showing everything');
});

test('pressed on a tab it goes to "All"; a tab picked after that narrows it; the horse tab stays', () => {
  const game = thief();
  game.g.g_Data.CurrentFilter = InvEnum.FILTER_WEAPONS;
  button(game).onPress();
  assert.equal(game.g.g_Data.CurrentFilter, InvEnum.FILTER_ALL);
  game.g.g_Data.SetFilter(InvEnum.FILTER_WEAPONS);
  assert.equal(game.visible().length, 1);
  button(game).onPress();
  assert.equal(game.g.g_Data.CurrentFilter, InvEnum.FILTER_WEAPONS, 'hiding stolen things leaves the tab alone');
  button(game).onPress();
  assert.equal(game.g.g_Data.CurrentFilter, InvEnum.FILTER_WEAPONS, 'so does showing everything');
  game.g.g_Data.CurrentFilter = InvEnum.FILTER_HORSE;
  button(game).onPress();
  assert.equal(game.g.g_Data.CurrentFilter, InvEnum.FILTER_HORSE);
  assert.equal(game.status, 'Your horse carries nothing stolen');
});

test('nothing stolen: the line says so', () => {
  const game = thief(0, 0);
  button(game).onPress();
  assert.deepEqual(game.visible(), []);
  assert.equal(game.status, 'You carry nothing stolen');
});

test('headings are never left out by it, and with the filter off nothing is', () => {
  const { ItemView } = createGame(large).g;
  assert.equal(ItemView.XsHides({ Stolen: 0 }), false);
  ItemView.XS_STOLEN = 1;
  assert.equal(ItemView.XsHides({ Stolen: 0 }), true);
  assert.equal(ItemView.XsHides({ IsHeading: true }), false);
});

test('auto equip turns the filter off first, so it finds its pieces', () => {
  const plain = thief();
  plain.run(0);
  const game = thief();
  button(game).onPress();
  game.run(0);
  assertEnded(game);
  assert.equal(game.g.ItemView.XS_STOLEN, 0);
  assert.deepEqual(game.wornIds(), plain.wornIds());
});

test('no presses while auto equip runs', () => {
  const game = thief();
  game.equip(0);
  button(game).onPress();
  assert.equal(game.g.ItemView.XS_STOLEN, 0);
  assert.match(game.status, /^Busy/);
  game.clock.runUntilIdle();
});

for (const mode of ['MODE_SHOP_PLAYER', 'MODE_SHOP_TRADER']) {
  test('at a trader it works the same, without a status line: ' + mode, () => {
    const game = thief();
    button(game).onPress();
    game.g.g_Mode = InvEnum[mode];
    game.g.XsShowActions();
    assert.equal(game.g.ItemView.XS_STOLEN, 0, 'a list that becomes a trader\'s starts with everything');
    assert.equal(button(game)._visible, true);
    const said = game.status;
    button(game).onPress();
    assert.equal(game.visible().length, 3);
    assert.equal(game.status, said);
    game.g.XsShowActions();
    assert.equal(game.g.ItemView.XS_STOLEN, 1, 'the same list again keeps it');
    game.g.XsApplyOptions(127, 0);
    assert.equal(button(game)._visible, false);
    assert.equal(game.g.ItemView.XS_STOLEN, 0);
  });
}

test('at a trader what is picked to sell or buy always shows; elsewhere a marked row is like any other', () => {
  const game = thief();
  const { ItemView } = game.g;
  for (const mode of ['MODE_SHOP_PLAYER', 'MODE_SHOP_TRADER', 'MODE_PLAYER']) {
    game.g.g_Mode = InvEnum[mode];
    for (const [setting, left] of [[1, 0], [2, 1]]) {
      ItemView.XS_STOLEN = setting;
      assert.equal(ItemView.XsHides({ Stolen: left, IsSelected: true }), mode === 'MODE_PLAYER', mode + ' ' + setting);
      assert.equal(ItemView.XsHides({ Stolen: left, IsSelected: false }), true);
      assert.equal(ItemView.XsHides({ Stolen: 1 - left, IsSelected: false }), false);
    }
  }
});

test('the hover text says the setting, and changes at once while the mouse is on the button', () => {
  const game = thief();
  const calls = [];
  game.g.flash.external.ExternalInterface.call = (...args) => { calls.push(args); };
  const hand = button(game);
  assert.equal(hand.tooltip, 'ui_xs_tip_stolen');
  const tips = () => calls.splice(0).filter((c) => /Tooltip/.test(c[0]));
  hand.onRollOver();
  hand.onPress();
  assert.deepEqual(tips(), [['onShowTooltip', 'ui_xs_tip_stolen'], ['onHideTooltip', 'ui_xs_tip_stolen'],
    ['onShowTooltip', 'ui_xs_tip_stolen_only']]);
  hand.onRollOut();
  assert.deepEqual(tips(), [['onHideTooltip', 'ui_xs_tip_stolen_only']]);
});

// ---- the chest and loot screen ------------------------------------------------------------------

/** The chest screen as its script sets it up, with a list of tabs asked and redraws per side. */
function chest() {
  const order = [];
  const side = (k) => ({
    CurrentFilter: InvEnum.FILTER_ALL,
    UpdateHeading() { order.push(k + ' headings'); },
    FilterRuleChanged() { order.push(k + ' rows'); },
    SetFilter(to) { this.CurrentFilter = to; order.push(k + ' tab ' + to); },
    DataChanged() {},
  });
  const datas = [side(0), side(1)];
  const mcs = [new Clip(), new Clip()];
  mcs.forEach((mc) => mc.createEmptyMovieClip('sortContainer'));
  const g = load({
    InvEnum,
    g_Mode: InvEnum.MODE_STORE,
    g_Idx: 1,
    GetMc: (k) => mcs[k],
    GetData: (k) => datas[k],
    Audio: { Play: () => {} },
    flash: { external: { ExternalInterface: { call: () => {} } } },
    MovieClipLoader: class { loadClip() {} },
    UpdateTabButtons: () => {},
  }, 'transfer');
  g.InventoryData = { XS_SORT_FIRST: 16, XS_SORT_LAST: 29, XsEnabled: () => true };
  g.XsInitHeaders();
  g.XsOpened();
  const hands = mcs.map((mc) => mc.sortContainer.xsStolen);
  return { g, datas, hands, order };
}

test('the chest screen: one press filters both sides, the one in view last', () => {
  const { g, datas, hands, order } = chest();
  assert.deepEqual(hands.map((h) => h._visible), [true, true]);
  assert.deepEqual(order, [], 'opening with it off draws nothing again');
  datas[1].CurrentFilter = InvEnum.FILTER_WEAPONS;
  hands[1].onPress();
  assert.equal(g.ItemView.XS_STOLEN, 1);
  assert.deepEqual(order, ['0 headings', '0 rows', '1 headings', '1 tab ' + InvEnum.FILTER_ALL]);
  order.length = 0;
  g.g_Idx = 0;
  for (const setting of [2, 0]) {
    order.length = 0;
    hands[0].onPress();
    assert.equal(g.ItemView.XS_STOLEN, setting);
    assert.deepEqual(order, ['1 headings', '1 rows', '0 headings', '0 rows']);
  }
  assert.deepEqual(hands.map((h) => h.tooltip), ['ui_xs_tip_stolen', 'ui_xs_tip_stolen']);
});

test('the chest screen opens with the filter off, and hiding the buttons takes it away', () => {
  const { g, hands } = chest();
  hands[0].onPress();
  g.XsOpened();
  assert.equal(g.ItemView.XS_STOLEN, 0);
  hands[0].onPress();
  g.fc_xsSetOptions(127, 0);
  assert.deepEqual(hands.map((h) => h._visible), [false, false]);
  assert.equal(g.ItemView.XS_STOLEN, 0);
  g.XsOpened();
  assert.deepEqual(hands.map((h) => h._visible), [false, false], 'the choice holds when it opens again');
  g.fc_xsSetOptions(127, 1);
  assert.deepEqual(hands.map((h) => h._visible), [true, true]);
});

test('a chest closed with the mouse on the button opens again without a hover text', () => {
  const { g, hands } = chest();
  hands[1].onRollOver();
  hands[1].onPress();
  const calls = [];
  g.flash.external.ExternalInterface.call = (...args) => { calls.push(args[0]); };
  g.XsOpened();
  assert.equal(hands[1].tooltip, 'ui_xs_tip_stolen');
  assert.deepEqual(calls, []);
});

test('the game\'s chest script calls us on opening, in both builds', () => {
  for (const dir of [['patches'], ['patches', 'et']]) {
    const patch = readFileSync(path.join(ROOT, ...dir, 'transfer', 'scripts', 'frame_1', 'DoAction.as.patch'), 'utf8');
    assert.ok(patch.includes('+   XsOpened();'), dir.join('/'));
  }
});

test('hiding the buttons turns the filter off with them', () => {
  const game = thief();
  button(game).onPress();
  game.g.XsApplyOptions(127, 0);
  assert.equal(button(game)._visible, false);
  assert.equal(game.g.ItemView.XS_STOLEN, 0);
  game.g.XsApplyOptions(127, 1);
  assert.equal(button(game)._visible, true);
});

test('it stands clear of the auto equip buttons', () => {
  const sort = createGame(large).g.g_Content.sortContainer;
  assert.ok(sort.xsStolen._x + 36 < sort.xsAct0._x - 38);
});

test('both builds ask XsHides for the rows and for the headings, and the button has its hover texts', () => {
  const read = (...p) => readFileSync(path.join(ROOT, ...p), 'utf8');
  for (const dir of [['patches', 'shared'], ['patches', 'et', 'shared']]) {
    const patch = read(...dir, 'scripts', '__Packages', 'InventoryData.as.patch');
    assert.equal(patch.split('ItemView.XsHides(child)').length - 1, 2, dir.join('/'));
  }
  for (const key of ['ui_xs_tip_stolen', 'ui_xs_tip_stolen_only', 'ui_xs_tip_stolen_hidden']) {
    assert.ok(read('src', 'localization', 'text__inventory_columns.xml').includes('<Cell>' + key + '</Cell>'), key);
  }
});
