// The stolen filter: the hand button at the top left of the inventory shows only stolen things.
// XsStolen... in src/ours/list/chrome.as, XsHides in src/ours/shared/ItemView.members.as, and the
// two lines in the game's InventoryData that ask it (a patch, so only their being there is tested).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { ROOT } from './as2.mjs';
import { loadFixture } from './fixture.mjs';
import { createGame, InvEnum } from './fakegame.mjs';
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

test('the button shows only what is stolen, red hand or white, and a second press shows everything', () => {
  const game = thief();
  const all = game.visible().length;
  button(game).onPress();
  assert.equal(game.visible().length, 3);
  assert.ok(game.visible().every((it) => it.Stolen > 0));
  assert.equal(game.status, 'Showing stolen only');
  assert.deepEqual(game.redraws, ['headings', 'rows'], 'headings are worked out again before the rows');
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
  assert.equal(game.g.g_Data.CurrentFilter, InvEnum.FILTER_WEAPONS, 'turning it off leaves the tab alone');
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
  ItemView.XS_STOLEN = true;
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
  assert.equal(game.g.ItemView.XS_STOLEN, false);
  assert.deepEqual(game.wornIds(), plain.wornIds());
});

test('no presses while auto equip runs, or away from the player\'s own list', () => {
  const game = thief();
  game.equip(0);
  button(game).onPress();
  assert.equal(game.g.ItemView.XS_STOLEN, false);
  assert.match(game.status, /^Busy/);
  game.clock.runUntilIdle();
  game.g.g_Mode = InvEnum.MODE_SHOP_PLAYER;
  button(game).onPress();
  assert.equal(game.g.ItemView.XS_STOLEN, false);
});

test('hiding the buttons turns the filter off with them', () => {
  const game = thief();
  button(game).onPress();
  game.g.XsApplyOptions(127, 0);
  assert.equal(button(game)._visible, false);
  assert.equal(game.g.ItemView.XS_STOLEN, false);
  game.g.XsApplyOptions(127, 1);
  assert.equal(button(game)._visible, true);
});

test('it stands clear of the auto equip buttons', () => {
  const sort = createGame(large).g.g_Content.sortContainer;
  assert.ok(sort.xsStolen._x + 36 < sort.xsAct0._x - 38);
});

test('both builds ask XsHides for the rows and for the headings, and the button has its hover text', () => {
  const read = (...p) => readFileSync(path.join(ROOT, ...p), 'utf8');
  for (const dir of [['patches', 'shared'], ['patches', 'et', 'shared']]) {
    const patch = read(...dir, 'scripts', '__Packages', 'InventoryData.as.patch');
    assert.equal(patch.split('ItemView.XsHides(child)').length - 1, 2, dir.join('/'));
  }
  assert.ok(read('src', 'localization', 'text__inventory_columns.xml').includes('<Cell>ui_xs_tip_stolen</Cell>'));
});
