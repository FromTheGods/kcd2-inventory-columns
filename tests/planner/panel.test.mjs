// The Columns panel in the inventory: tick boxes for the seven columns and for the mod's buttons,
// opened by the small button left of the columns or by F11. A tick changes the list at once and
// is sent to the script as "set:<columns>:<buttons>" (columns: bit i for column i; buttons: 1 or
// 0). The script keeps it and tells the other screens: tests/test_lua_script.py covers that side.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { load, ROOT } from './as2.mjs';
import { Field, content } from './fakegame.mjs';

const InvEnum = Object.freeze({
  MODE_PLAYER: 0, MODE_LOOT: 1, MODE_STORE: 2,
  SORT_NAME_ASC: 0, SORT_PRICE_ASC: 13, SORT_COST_ASC: 15,
});
const ALL = 127;
const CHARISMA = 1;
const NOISE = 8;
const BUTTONS_ROW = 7;

/** The inventory list as the game starts it: header built, a first row seen, the list active. */
function inventory({ rowSeen = true } = {}) {
  const sent = [];
  const data = {
    CurrentSort: InvEnum.SORT_NAME_ASC,
    asked: [],
    SetSort(to) { data.asked.push(['sort', to]); data.CurrentSort = to; },
    DataChanged() { data.asked.push(['redraw']); },
  };
  const g = load({
    InvEnum,
    g_Mode: InvEnum.MODE_PLAYER,
    g_ActiveState: true,
    g_Data: data,
    g_Content: content(),
    Audio: { APSE_SORT: 'sort', Play: () => {} },
    getTimer: () => 0,
    setInterval: () => 1,
    clearInterval: () => {},
    flash: { external: { ExternalInterface: { call: (name, ...args) => { sent.push([name, ...args]); } } } },
    MovieClipLoader: class { loadClip() {} },
    TextFormat: class {},
    UpdateTabButtons: () => {},
    UpdateSortButtons: () => {},
  }, 'list');
  g.InventoryData = {
    XS_SORT_FIRST: 16,
    XS_SORT_LAST: 29,
    XsEnabled: () => g.g_Mode <= InvEnum.MODE_LOOT && g.ItemView.XS_MASK > 0,
  };
  g.XsInitHeaders();
  if (rowSeen) {
    g.XsNoteFormat(new Field());
    g.XsSay('');
    g.XsInitOutfits();
  }
  const sort = g.g_Content.sortContainer;
  const panel = () => g.g_Content.xsPanel;
  const open = () => panel() !== undefined && panel()._visible;
  /** The ticks as drawn: seven columns, then the buttons. */
  const ticks = () => [0, 1, 2, 3, 4, 5, 6, 7].map((i) => panel()['row' + i].xsOn);
  const toScript = () => sent.filter(([name, msg]) => name === 'onXsEvent' && String(msg).startsWith('set:')).map(([, msg]) => msg);
  const status = () => g.g_Content.bottomContainer.xsStatus.text;
  return { g, data, sort, panel, open, ticks, toScript, status };
}

test('the Columns button stands in the header, left of the columns, with the mod\'s other buttons', () => {
  const { g, sort } = inventory();
  assert.equal(sort.xsCols._x, 692);
  assert.ok(sort.xsCols._x - 28 > sort.xsAct3._x + 38, 'clear of the last auto equip button');
  assert.ok(sort.xsCols._x + 28 < g.ItemView.XS_LINES[0], 'and of the first column line');
  assert.equal(sort.xsCols._visible, true);
  assert.equal(sort.xsCols.tooltip, 'ui_xs_tip_columns');
  g.fc_xsSetOptions(ALL, 0);
  assert.equal(sort.xsCols._visible, false, 'hidden with the buttons');
  g.fc_xsSetOptions(ALL, 1);
  g.g_Mode = InvEnum.MODE_STORE;
  g.XsShowActions();
  assert.equal(sort.xsCols._visible, false, 'and never at a trader');
});

test('the button opens the panel with the ticks as the choice stands, and shuts it again', () => {
  const { g, sort, panel, open, ticks } = inventory();
  assert.equal(panel(), undefined, 'nothing is made until it is asked for');
  g.fc_xsSetOptions(CHARISMA | NOISE, 1);
  sort.xsCols.onPress();
  assert.equal(open(), true);
  assert.deepEqual(ticks(), [true, false, false, true, false, false, false, true]);
  sort.xsCols.onPress();
  assert.equal(open(), false);
  sort.xsCols.onPress();
  assert.equal(open(), true, 'and it is the same panel the next time');
});

test('a click on a column\'s row turns that column off or on, at once, and tells the script', () => {
  const { g, data, panel, ticks, toScript } = inventory();
  g.XsPanelToggle();
  panel().row3.onPress();
  assert.equal(g.ItemView.XS_MASK, ALL - NOISE);
  assert.deepEqual([...g.ItemView.XS_X], [842, 918, 994, -1, 1070, 1146, 1222], 'the list is laid out again');
  assert.deepEqual(data.asked, [['redraw']]);
  assert.deepEqual(ticks(), [true, true, true, false, true, true, true, true]);
  assert.deepEqual(toScript(), ['set:' + (ALL - NOISE) + ':1']);
  panel().row3.onPress();
  panel().row0.onPress();
  assert.equal(g.ItemView.XS_MASK, ALL - CHARISMA);
  assert.deepEqual(toScript(), ['set:119:1', 'set:127:1', 'set:126:1']);
  assert.deepEqual(ticks(), [false, true, true, true, true, true, true, true]);
});

test('every row has its own column', () => {
  for (let i = 0; i < 7; i += 1) {
    const { g, panel, toScript } = inventory();
    g.XsPanelToggle();
    panel()['row' + i].onPress();
    assert.equal(g.ItemView.XS_MASK, ALL - 2 ** i, 'row ' + i);
    assert.deepEqual(toScript(), ['set:' + (ALL - 2 ** i) + ':1']);
  }
});

test('all seven columns can be ticked off, and the list is then as the game made it', () => {
  const { g, panel, ticks, toScript } = inventory();
  g.XsPanelToggle();
  for (let i = 0; i < 7; i += 1) panel()['row' + i].onPress();
  assert.equal(g.ItemView.XS_MASK, 0);
  assert.deepEqual(ticks(), [false, false, false, false, false, false, false, true]);
  assert.equal(toScript().at(-1), 'set:0:1');
});

test('the last row hides the mod\'s buttons: the panel stays, and the status line says how to get back', () => {
  const { g, sort, panel, open, ticks, toScript, status } = inventory();
  g.XsPanelToggle();
  panel()['row' + BUTTONS_ROW].onPress();
  assert.equal(sort.xsAct0._visible, false);
  assert.equal(sort.xsCols._visible, false);
  assert.equal(open(), true, 'so the tick can be put back');
  assert.deepEqual(ticks(), [true, true, true, true, true, true, true, false]);
  assert.deepEqual(toScript(), ['set:127:0']);
  assert.equal(status(), 'Buttons hidden. F11 opens this.');
  panel()['row' + BUTTONS_ROW].onPress();
  assert.equal(sort.xsAct0._visible, true);
  assert.deepEqual(toScript(), ['set:127:0', 'set:127:1']);
});

test('F11 opens and shuts the panel, with the buttons hidden too', () => {
  const { g, open } = inventory();
  g.fc_xsSetOptions(ALL, 0);
  g.fc_xsPanel();
  assert.equal(open(), true);
  g.fc_xsPanel();
  assert.equal(open(), false);
});

test('F11 does nothing in a list that is not the inventory, or not the active one', () => {
  const { g, open, panel } = inventory();
  g.g_Mode = InvEnum.MODE_STORE;
  g.fc_xsPanel();
  assert.equal(panel(), undefined);
  g.g_Mode = InvEnum.MODE_PLAYER;
  g.g_ActiveState = false;
  g.fc_xsPanel();
  assert.equal(panel(), undefined);
  g.g_ActiveState = true;
  g.fc_xsPanel();
  assert.equal(open(), true);
});

test('the panel shuts when the list stops being the active one, and when the list becomes another screen', () => {
  const { g, open } = inventory();
  g.XsPanelToggle();
  g.XsNoteIdle();
  assert.equal(open(), false);
  g.XsPanelToggle();
  g.g_Mode = InvEnum.MODE_STORE;
  g.XsShowActions();
  assert.equal(open(), false);
});

test('while auto equip runs a click changes nothing, and the status line says why', () => {
  for (const busy of ['g_XsJob', 'g_XsAll']) {
    const { g, data, panel, toScript, status } = inventory();
    g.XsPanelToggle();
    g[busy] = { goal: 1 };
    panel().row0.onPress();
    panel()['row' + BUTTONS_ROW].onPress();
    assert.equal(g.ItemView.XS_MASK, ALL, busy);
    assert.deepEqual(data.asked, [], busy);
    assert.deepEqual(toScript(), [], busy);
    assert.match(status(), /^Busy\. Try again after auto equip\.$/, busy);
  }
});

test('a click in a list that is not active changes nothing', () => {
  const { g, panel, toScript } = inventory();
  g.XsPanelToggle();
  g.g_ActiveState = false;
  panel().row0.onPress();
  assert.equal(g.ItemView.XS_MASK, ALL);
  assert.deepEqual(toScript(), []);
});

test('the ticks follow a choice that comes from the script while the panel is open', () => {
  const { g, ticks } = inventory();
  g.XsPanelToggle();
  g.fc_xsSetOptions(NOISE, 0);    // typed in the console
  assert.deepEqual(ticks(), [false, false, false, true, false, false, false, false]);
});

test('the script\'s answer to a click, the same choice back, changes nothing more', () => {
  const { g, data, panel } = inventory();
  g.XsPanelToggle();
  panel().row0.onPress();
  g.fc_xsSetOptions(ALL - CHARISMA, 1);
  assert.deepEqual(data.asked, [['redraw']]);
});

/** A row clip as the game makes it, as far as a row with no column of ours is touched. */
function gameRow() {
  const cell = (x) => ({ _x: x, _y: 12, tField: new Field() });
  return { outfitPresence: cell(1000), amount: cell(1141), stat: cell(1282), health: cell(1423), weight: cell(1564), price: cell(1705) };
}

/**
 * The kept choice as the screen holds it before it has drawn a row. (The screen is told through
 * XsApplyOptions; Flash ignores its writes to the bottom bar's pieces, which are not made yet,
 * where JavaScript stops on them.)
 */
function keptChoice(g, mask, buttons) {
  g.ItemView.XS_MASK = mask;
  g.ItemView.XsLayout(mask);
  g.g_XsButtons = buttons !== 0;
}

/** The game draws its first row. (The status line is made first: Flash ignores a write to it before that.) */
function firstRow(g) {
  const makeBar = g.XsInitOutfits;
  g.XsInitOutfits = () => { g.XsSay(''); makeBar(); };
  new g.ItemView().XsRow(gameRow(), {});
  g.XsInitOutfits = makeBar;
}

// Seen in game, build 0.14.0 (2026-12-25): with all eight ticks off, F11 did nothing once the
// inventory had been shut and opened again. The font was only noted from a row with a column of
// ours in it, and no row had one.
test('with nothing ticked from the start the panel still opens: a row without our columns gives the font', () => {
  const { g, open, ticks, status } = inventory({ rowSeen: false });
  keptChoice(g, 0, 0);
  firstRow(g);
  g.fc_xsPanel();
  assert.equal(open(), true);
  assert.deepEqual(ticks(), [false, false, false, false, false, false, false, false]);
  g.XsPanelPress(BUTTONS_ROW);
  assert.deepEqual(ticks(), [false, false, false, false, false, false, false, true]);
  g.XsPanelPress(BUTTONS_ROW);
  assert.equal(status(), 'Buttons hidden. F11 opens this.');
});

test('with no column but the buttons on, the outfit pickers and "Set all 3" are there from the first row', () => {
  const { g } = inventory({ rowSeen: false });
  keptChoice(g, 0, 1);
  const bar = g.g_Content.bottomContainer;
  assert.equal(bar.xsAll, undefined);
  firstRow(g);
  assert.equal(bar.xsPick0._visible && bar.xsPick1._visible && bar.xsPick2._visible && bar.xsAll._visible, true);
});

test('before the list has drawn a row there is no font for the labels: no panel, and no error', () => {
  const { g, panel } = inventory({ rowSeen: false });
  g.XsPanelToggle();
  assert.equal(panel(), undefined);
  g.XsNoteIdle();
});

test('the panel covers the list under it, so a click on the panel is not a click on a row', () => {
  const { g, panel } = inventory();
  g.XsPanelToggle();
  assert.equal(typeof panel().bg.onPress, 'function');
  assert.equal(panel().onPress, undefined, 'a press on the panel itself would take the rows\' clicks');
  for (let i = 0; i < 8; i += 1) assert.equal(typeof panel()['row' + i].onPress, 'function');
});

// ---- the screen, its definition and the script agree ---------------------------------------------

const read = (...parts) => readFileSync(path.join(ROOT, ...parts), 'utf8');

test('the script reads the message the way the panel writes it', () => {
  assert.ok(read('src', 'ours', 'list', 'chrome.as').includes('"set:" + mask + ":" + buttons'),
    'the line that sends the choice in XsPanelPress (chrome.as) has changed: update this test with it');
  assert.ok(read('src', 'lua', 'inventory_columns.lua').includes('"^set:(%d+):([01])$"'),
    'the line that reads the choice in setFromPanel (inventory_columns.lua) has changed: update this test with it');
});

test('F11 reaches the panel: the script calls the function the screen\'s definition names', () => {
  assert.ok(read('src', 'lua', 'inventory_columns.lua').includes('UIAction.CallFunction("ApseInventoryList", -1, "XsPanel")'));
  assert.ok(read('patches', 'uielements', 'ApseInventoryList.xml.patch').includes('<function name="XsPanel" funcname="fc_xsPanel"/>'));
  assert.match(read('src', 'ours', 'list', 'job.as'), /^function fc_xsPanel\(\)/m);
  assert.ok(read('src', 'localization', 'text__inventory_columns.xml').includes('<Cell>ui_xs_tip_columns</Cell>'),
    'the hover text of the Columns button');
});

test('what the panel says in the status line fits before the money in the bottom bar', () => {
  // about 36 letters show at the size the status line is drawn in (seen in game 1.5.6, 2026-12-25)
  const said = [...read('src', 'ours', 'list', 'chrome.as').matchAll(/function XsPanelPress[\s\S]*$/g)][0][0]
    .match(/XsSay\("([^"]*)"\)/g).map((s) => s.slice(7, -2));
  assert.equal(said.length, 2);
  for (const text of said) assert.ok(text.length <= 36, text);
});
