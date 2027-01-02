// The player's choice of columns (xs_columns) and of the mod's buttons (xs_buttons): where the
// columns stand for a choice, what a row and the headers show, which sorts are left, and what the
// chest screen's one column steps through. The screens get the choice from the script as a
// number, bit i for column i (0 charisma, 1 conspicuousness, 2 visibility, 3 noise, 4 stab,
// 5 slash, 6 blunt); tests/test_lua_script.py covers the script's side.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { load } from './as2.mjs';

// Made-up numbers, in the game's order: its own sorts come first, the mod's are 16 to 29.
const InvEnum = Object.freeze({
  MODE_PLAYER: 0, MODE_LOOT: 1, MODE_STORE: 2,
  SORT_NAME_ASC: 0, SORT_PRICE_ASC: 13, SORT_COST_ASC: 15,
  TRANSFER_IDX_FIRST: 0, TRANSFER_IDX_SECOND: 1,
});
const ALL = 127;
const CHARISMA = 1;
const NOISE = 8;
const BLUNT = 64;

/** One list of the fake game: what it is sorted by, and what the mod asked of it. */
function fakeData(sort = InvEnum.SORT_NAME_ASC) {
  const data = {
    CurrentSort: sort,
    asked: [],
    SetSort(to) { data.asked.push(['sort', to]); data.CurrentSort = to; },
    DataChanged() { data.asked.push(['redraw']); },
  };
  return data;
}

function world(screen, extra = {}) {
  const g = load({
    InvEnum,
    g_Mode: InvEnum.MODE_PLAYER,
    g_ActiveState: true,
    Audio: { Play: () => {} },
    getTimer: () => 0,
    setInterval: () => 1,
    clearInterval: () => {},
    flash: { external: { ExternalInterface: { call: () => {} } } },
    MovieClipLoader: class { loadClip() {} },
    TextFormat: class {},
    UpdateTabButtons: () => {},
    UpdateSortButtons: () => {},
    ...extra,
  }, screen);
  // the game's class, as far as the mod's members use it (the mod's own lines in it are a patch)
  g.InventoryData = {
    XS_SORT_FIRST: 16,
    XS_SORT_LAST: 29,
    XsEnabled: () => g.g_Mode <= InvEnum.MODE_LOOT && g.ItemView.XS_MASK > 0,
  };
  return g;
}

// ---- where the columns stand ------------------------------------------------------------------

test('all seven columns: the layout is the one the mod has always had', () => {
  const g = world('list');
  const before = { x: [...g.ItemView.XS_X], lines: [...g.ItemView.XS_LINES], name: g.ItemView.XS_NAME_WIDTH };
  assert.deepEqual(before.x, [766, 842, 918, 994, 1070, 1146, 1222]);
  g.ItemView.XsLayout(ALL);
  assert.deepEqual([...g.ItemView.XS_X], before.x);
  assert.deepEqual([...g.ItemView.XS_LINES], before.lines);
  assert.equal(g.ItemView.XS_NAME_WIDTH, before.name);
});

test('some columns: they stand together at the right, in their usual order, and the name gets the room', () => {
  const g = world('list');
  g.ItemView.XsLayout(CHARISMA | NOISE | BLUNT);
  assert.deepEqual([...g.ItemView.XS_X], [1070, -1, -1, 1146, -1, -1, 1222]);
  assert.deepEqual([...g.ItemView.XS_LINES], [1032, 1108, 1184, 1260, 1360, 1442, 1524, 1606, 1716]);
  assert.equal(g.ItemView.XS_NAME_WIDTH, 1032 - 333);
  // five columns: the name is wider than with seven, by two cells
  g.ItemView.XsLayout(ALL - CHARISMA - BLUNT);
  assert.deepEqual([...g.ItemView.XS_X], [-1, 918, 994, 1070, 1146, 1222, -1]);
  assert.equal(g.ItemView.XS_NAME_WIDTH, 395 + 2 * 76);
});

test('one column: the name is no wider than the game makes it', () => {
  const g = world('list');
  g.ItemView.XsLayout(NOISE);
  assert.deepEqual([...g.ItemView.XS_X], [-1, -1, -1, 1222, -1, -1, -1]);
  assert.deepEqual([...g.ItemView.XS_LINES], [1184, 1260, 1360, 1442, 1524, 1606, 1716]);
  assert.equal(g.ItemView.XS_NAME_WIDTH, 700);
});

test('no column: none has a place', () => {
  const g = world('list');
  g.ItemView.XsLayout(0);
  assert.deepEqual([...g.ItemView.XS_X], [-1, -1, -1, -1, -1, -1, -1]);
  assert.deepEqual([...g.ItemView.XS_LINES], [1260, 1360, 1442, 1524, 1606, 1716]);
});

// ---- a row --------------------------------------------------------------------------------------

/** A row clip as the game makes it: six cells at the game's own places, and room for ours. */
function fakeRow() {
  const cell = (x) => ({ _x: x, _y: 12, tField: {} });
  const mc = {
    outfitPresence: cell(1000), amount: cell(1141), health: cell(1423), weight: cell(1564), price: cell(1705),
    stat: {
      ...cell(1282),
      duplicateMovieClip(name) { mc[name] = { tField: {}, _visible: false }; },
    },
  };
  return mc;
}
const HOME = [1000, 1141, 1282, 1423, 1564, 1705];
const six = (mc) => [mc.outfitPresence._x, mc.amount._x, mc.stat._x, mc.health._x, mc.weight._x, mc.price._x];
const shown = (mc) => [0, 1, 2, 3, 4, 5, 6].map((i) => (mc['xs' + i] && mc['xs' + i]._visible ? mc['xs' + i]._x : null));

function rowWorld() {
  const texts = [];
  const g = world('list', {
    TextExtension: { setText: (text, field) => { field.text = text; texts.push(text); } },
    ColorScheme: { Get: () => 0, T_FOCUS: 1, T_LIGHT: 2, T_DARK: 3 },
  });
  g.lines = [];
  g.XsLines = (wide) => g.lines.push(wide);
  g.XsNoteFormat = () => {};
  g.XsInitOutfits = () => {};
  const view = new g.ItemView();
  const item = { X0: 5, X1: 10, X2: 15, X3: 20, X4: 25, X5: 30, X6: 35 };
  const choose = (mask) => { g.ItemView.XS_MASK = mask; g.ItemView.XsLayout(mask); };
  return { g, view, item, choose, texts };
}

test('a row shows the chosen columns only, each with its own number', () => {
  const { view, item, choose } = rowWorld();
  const mc = fakeRow();
  choose(CHARISMA | NOISE);
  view.XsRow(mc, item);
  assert.deepEqual(shown(mc), [1146, null, null, 1222, null, null, null]);
  assert.equal(mc.xs0.tField.text, '5');
  assert.equal(mc.xs3.tField.text, '20');
  assert.equal(mc.xs1, undefined, 'a cell for a column that does not show is never made');
  assert.deepEqual(six(mc), [1310, 1401, 1483, 1565, 1661, 1781], 'the six game cells stand at the mod\'s places');
});

test('a row follows a change of choice: more columns, fewer, none and back', () => {
  const { g, view, item, choose } = rowWorld();
  const mc = fakeRow();
  choose(CHARISMA);
  view.XsRow(mc, item);
  assert.deepEqual(shown(mc), [1222, null, null, null, null, null, null]);
  choose(ALL);
  view.XsRow(mc, item);
  assert.deepEqual(shown(mc), [766, 842, 918, 994, 1070, 1146, 1222]);
  choose(BLUNT);
  view.XsRow(mc, item);
  assert.deepEqual(shown(mc), [null, null, null, null, null, null, 1222]);
  choose(0);
  view.XsRow(mc, item);
  assert.deepEqual(shown(mc), [null, null, null, null, null, null, null]);
  assert.deepEqual(six(mc), HOME, 'with no column the six cells are back where the game had them');
  assert.equal(g.lines.at(-1), false, 'and the column lines are asked back too');
  choose(ALL);
  view.XsRow(mc, item);
  assert.deepEqual(shown(mc), [766, 842, 918, 994, 1070, 1146, 1222]);
  assert.deepEqual(six(mc), [1310, 1401, 1483, 1565, 1661, 1781]);
});

test('no column from the start: the row is left exactly as the game made it', () => {
  const { view, item, choose } = rowWorld();
  const mc = fakeRow();
  choose(0);
  view.XsRow(mc, item);
  assert.deepEqual(six(mc), HOME);
  assert.deepEqual(shown(mc), [null, null, null, null, null, null, null]);
  // a second row, first seen after the columns come on, still gives the game's places to go back to
  const other = fakeRow();
  choose(ALL);
  view.XsRow(other, item);
  choose(0);
  view.XsRow(other, item);
  assert.deepEqual(six(other), HOME);
});

// ---- the sorts ----------------------------------------------------------------------------------

test('a sort by a column that does not show is not offered', () => {
  const g = world('list');
  g.ItemView.XS_MASK = CHARISMA | NOISE;
  const ok = (sort) => g.ItemView.XsSortShown(sort);
  assert.deepEqual([16, 17, 18, 19, 20, 21, 22, 23, 24, 29].map(ok),
    [true, true, false, false, false, false, true, true, false, false]);
  assert.ok(ok(InvEnum.SORT_NAME_ASC) && ok(InvEnum.SORT_PRICE_ASC), 'the game\'s own sorts always are');
  g.ItemView.XS_MASK = 0;
  assert.equal(ok(16), false);
  g.ItemView.XS_MASK = ALL;
  g.g_Mode = InvEnum.MODE_STORE;
  assert.equal(ok(16), false, 'nor in a screen where the mod shows no columns at all');
});

test('next and previous sort step over the columns that do not show', () => {
  const g = world('list');
  const skip = (sort, dir) => g.ItemView.XsSkip(sort, dir);
  g.ItemView.XS_MASK = CHARISMA | NOISE;
  assert.equal(skip(16, 1), 16, 'a sort that shows is kept');
  assert.equal(skip(18, 1), 22, 'forward from charisma: on to noise');
  assert.equal(skip(21, -1), 17, 'back from noise: on to charisma');
  assert.equal(skip(24, 1), InvEnum.SORT_NAME_ASC, 'forward past the last one: the game\'s first sort');
  assert.equal(skip(29, -1), 23, 'back from the game\'s first sort: the last column that shows');
  g.ItemView.XS_MASK = NOISE;
  assert.equal(skip(16, 1), 22);
  assert.equal(skip(21, -1), InvEnum.SORT_PRICE_ASC, 'back past the first one: the game\'s last sort');
  g.ItemView.XS_MASK = 0;
  assert.equal(skip(16, 1), InvEnum.SORT_NAME_ASC);
  assert.equal(skip(29, -1), InvEnum.SORT_PRICE_ASC);
  g.ItemView.XS_MASK = ALL;
  for (let s = 16; s <= 29; s += 1) assert.equal(skip(s, 1), s);
  assert.equal(skip(InvEnum.SORT_PRICE_ASC, -1), InvEnum.SORT_PRICE_ASC, 'the game\'s own sorts are not touched');
});

// ---- the inventory screen takes the choice -------------------------------------------------------

function listWorld(sort) {
  const clip = (x) => ({ _x: x, _visible: true });
  const sortContainer = {};
  HOME.forEach((x, i) => { sortContainer['sort' + (i + 1)] = clip(x); });
  for (let i = 0; i < 7; i += 1) sortContainer['sort' + (8 + i)] = clip(0);
  for (let i = 0; i < 4; i += 1) sortContainer['xsAct' + i] = clip(0);
  sortContainer.xsStolen = clip(0);   // the stolen filter's button: tests/planner/stolen.test.mjs
  sortContainer.xsCols = clip(0);   // the Columns panel's button: tests/planner/panel.test.mjs
  const bottomContainer = { xsPick0: clip(0), xsPick1: clip(0), xsPick2: clip(0), xsAll: clip(0), xsStatus: clip(0) };
  const data = fakeData(sort);
  const g = world('list', { g_Data: data, g_Content: { sortContainer, bottomContainer } });
  g.g_XsSortHome = [...HOME];
  g.XsPlaceHeaders();
  const heads = () => [8, 9, 10, 11, 12, 13, 14].map((n) => (sortContainer['sort' + n]._visible ? sortContainer['sort' + n]._x : null));
  const game6 = () => [1, 2, 3, 4, 5, 6].map((n) => sortContainer['sort' + n]._x);
  const buttons = () => [sortContainer.xsAct0, sortContainer.xsAct3, bottomContainer.xsPick0, bottomContainer.xsPick2, bottomContainer.xsAll]
    .map((c) => c._visible);
  return { g, data, heads, game6, buttons, bottomContainer };
}

test('the inventory screen: the headers stand over the chosen columns', () => {
  const { g, data, heads, game6 } = listWorld();
  assert.deepEqual(heads(), [766, 842, 918, 994, 1070, 1146, 1222]);
  assert.deepEqual(game6(), [1310, 1401, 1483, 1565, 1661, 1781]);
  g.fc_xsSetOptions(CHARISMA | NOISE, 1);
  assert.deepEqual(heads(), [1146, null, null, 1222, null, null, null]);
  assert.deepEqual(game6(), [1310, 1401, 1483, 1565, 1661, 1781]);
  assert.deepEqual(data.asked, [['redraw']], 'and the rows are drawn again');
  assert.equal(g.g_XsLinesWide, undefined, 'and the column lines are placed again with the next row');
});

test('the inventory screen with no column looks as the game made it, and comes back', () => {
  const { g, heads, game6 } = listWorld();
  g.fc_xsSetOptions(0, 1);
  assert.deepEqual(heads(), [null, null, null, null, null, null, null]);
  assert.deepEqual(game6(), HOME);
  g.fc_xsSetOptions(ALL, 1);
  assert.deepEqual(heads(), [766, 842, 918, 994, 1070, 1146, 1222]);
  assert.deepEqual(game6(), [1310, 1401, 1483, 1565, 1661, 1781]);
});

test('the inventory screen: a list sorted by a column that goes away is sorted by name', () => {
  const { g, data } = listWorld(22);   // by noise
  g.fc_xsSetOptions(ALL - NOISE, 1);
  assert.deepEqual(data.asked, [['sort', InvEnum.SORT_NAME_ASC]]);
  data.asked.length = 0;
  data.CurrentSort = 16;               // by charisma, which stays
  g.fc_xsSetOptions(CHARISMA, 1);
  assert.deepEqual(data.asked, [['redraw']]);
});

test('the inventory screen: told the same choice again, it does nothing', () => {
  const { g, data } = listWorld();
  g.fc_xsSetOptions(ALL, 1);
  g.fc_xsSetOptions(ALL, 1);
  assert.deepEqual(data.asked, []);
  g.fc_xsSetOptions(NOISE, 1);
  g.fc_xsSetOptions(NOISE, 1);
  assert.deepEqual(data.asked, [['redraw']]);
});

test('the inventory screen: a choice that is no number shows everything', () => {
  for (const bad of [undefined, 'x', -1, 128, NaN]) {
    const { g, heads } = listWorld();
    g.fc_xsSetOptions(NOISE, 1);
    g.fc_xsSetOptions(bad, 1);
    assert.deepEqual(heads(), [766, 842, 918, 994, 1070, 1146, 1222], String(bad));
  }
});

test('the buttons can be switched off and on; the status line stays', () => {
  const { g, buttons, bottomContainer } = listWorld();
  g.fc_xsSetOptions(ALL, 1);
  assert.deepEqual(buttons(), [true, true, true, true, true]);
  g.fc_xsSetOptions(ALL, 0);
  assert.deepEqual(buttons(), [false, false, false, false, false]);
  assert.equal(bottomContainer.xsStatus._visible, true, 'so a key press still says what it did');
  g.fc_xsSetOptions(ALL, 1);
  assert.deepEqual(buttons(), [true, true, true, true, true]);
  g.g_Mode = InvEnum.MODE_STORE;
  g.XsShowActions();
  assert.deepEqual(buttons(), [false, false, false, false, false], 'never at a trader, as before');
});

// ---- the chest and loot screen -------------------------------------------------------------------

function chestWorld() {
  const head = () => {
    const h = { _visible: false, mark: { clear() {}, beginFill() {}, moveTo() {}, lineTo() {}, endFill() {} } };
    for (let i = 0; i < 7; i += 1) h['icon' + i] = { _visible: false };
    return h;
  };
  const lists = [{ sortContainer: { xsHead: head(), xsStolen: {} } }, { sortContainer: { xsHead: head(), xsStolen: {} } }];
  const datas = [fakeData(), fakeData()];
  const g = world('transfer', {
    g_Mode: InvEnum.MODE_LOOT,
    GetMc: (i) => lists[i],
    GetData: (i) => datas[i],
  });
  g.g_XsShown = 0;
  g.XsLabels();
  g.XsShowHeaders();
  const icon = (k) => [0, 1, 2, 3, 4, 5, 6].filter((i) => lists[k].sortContainer.xsHead['icon' + i]._visible);
  const headUp = () => lists.map((l) => l.sortContainer.xsHead._visible);
  return { g, datas, icon, headUp };
}

test('the chest screen: its one column shows a chosen number and steps through the chosen ones', () => {
  const { g, datas, icon, headUp } = chestWorld();
  assert.deepEqual(headUp(), [true, true]);
  assert.deepEqual(icon(0), [0]);
  g.fc_xsSetOptions(NOISE | BLUNT, 1);
  assert.equal(g.g_XsShown, 3, 'charisma does not show any more: on to the next that does');
  assert.deepEqual(icon(0), [3]);
  assert.deepEqual(icon(1), [3]);
  assert.deepEqual(datas[0].asked, [['redraw']]);
  // a click on the header sorts by the column showing, the next click by the next chosen one
  g.XsPress(0);
  assert.deepEqual(datas[0].asked.at(-1), ['sort', 22]);
  g.XsPress(0);
  assert.deepEqual(datas[0].asked.at(-1), ['sort', 28], 'noise, then blunt');
  g.XsPress(0);
  assert.deepEqual(datas[0].asked.at(-1), ['sort', 22], 'and round again');
});

test('the chest screen with one column chosen stays on it', () => {
  const { g, datas } = chestWorld();
  g.fc_xsSetOptions(CHARISMA, 1);
  datas[1].CurrentSort = 16;
  g.XsPress(1);
  assert.deepEqual(datas[1].asked.at(-1), ['sort', 16]);
});

test('the chest screen with no column has no header of ours, and gets it back', () => {
  const { g, headUp, datas } = chestWorld();
  datas[1].CurrentSort = 18;
  g.fc_xsSetOptions(0, 1);
  assert.deepEqual(headUp(), [false, false]);
  assert.deepEqual(datas[1].asked, [['sort', InvEnum.SORT_NAME_ASC]], 'a list sorted by one of ours is sorted by name');
  g.fc_xsSetOptions(ALL, 1);
  assert.deepEqual(headUp(), [true, true]);
});
