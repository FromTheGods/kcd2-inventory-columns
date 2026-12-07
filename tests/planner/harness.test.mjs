// Tests of the harness itself: the loader, the clock, the fixture reader and the fake game's own
// rules. If these are wrong, nothing the other test files say about the mod means anything.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { frameFiles, memberFiles, impliedGlobals, membersToJs } from './as2.mjs';
import { loadFixture, parseDump } from './fixture.mjs';
import { Clock, createGame } from './fakegame.mjs';

const small = loadFixture('small');
const large = loadFixture('large');

test('the loader finds the mod\'s own files', () => {
  const names = frameFiles('list').map((f) => path.basename(f));
  for (const need of ['planner.as', 'job.as', 'chrome.as', 'dump.as']) assert.ok(names.includes(need), need);
  assert.deepEqual(memberFiles().map(([name]) => name), ['InventoryItem', 'ItemView']);
});

test('names the code never declares are found', () => {
  assert.deepEqual(impliedGlobals('g_XsJob = 1;\nif(g_XsJob == g_XsAll)\n{\n}\ng_Data.x = g_XsTimer;'),
    ['g_XsAll', 'g_XsJob', 'g_XsTimer']);
});

test('class members become assignments, line for line', () => {
  const as = ['   // note', '   var X0;', '   static var XS_NONE = -99999;', '   static var XS_MAP;', '/*XS_DATA*/',
    '   static function XsNum(s, mul)', '   {', '      return s * mul;', '   }', '   function XsApply(key)', '   {', '   }'].join('\n');
  const js = membersToJs('Item', as).split('\n');
  assert.equal(js.length, as.split('\n').length);
  assert.deepEqual(js, ['   // note', '', '   Item.XS_NONE = -99999;', '   Item.XS_MAP = undefined;', '',
    '   Item.XsNum = function(s, mul)', '   {', '      return s * mul;', '   };', '   Item.prototype.XsApply = function(key)',
    '   {', '   };']);
  assert.throws(() => membersToJs('Item', 'function Loose()\n{\n}'), /not a class member line/);
  assert.throws(() => membersToJs('Item', '   someCall();'), /not a class member line/);
});

test('the clock fires intervals in order and only when moved', () => {
  const clock = new Clock();
  const seen = [];
  const a = clock.setInterval(() => seen.push('a' + clock.now), 100);
  clock.setInterval(() => seen.push('b' + clock.now), 250);
  clock.after(100, () => seen.push('once' + clock.now));
  assert.deepEqual(seen, []);
  clock.advance(99);
  assert.deepEqual(seen, []);
  clock.advance(1);
  assert.deepEqual(seen, ['once100', 'a100']);
  clock.advance(200);
  assert.deepEqual(seen, ['once100', 'a100', 'a200', 'b250', 'a300']);
  clock.clearInterval(a);
  clock.clearInterval(undefined);
  clock.advance(300);
  assert.deepEqual(seen.slice(5), ['b500']);
  assert.equal(clock.now, 600);
  assert.equal(clock.intervals.size, 1);
});

test('an interval can clear itself, and runUntilIdle stops when none is left', () => {
  const clock = new Clock();
  let n = 0;
  const id = clock.setInterval(() => { if (++n === 3) clock.clearInterval(id); }, 120);
  assert.equal(clock.runUntilIdle(), true);
  assert.equal(n, 3);
  assert.equal(clock.now, 360);
  clock.setInterval(() => {}, 50);
  assert.equal(clock.runUntilIdle(1000), false, 'an interval that never ends is reported, not waited for');
});

test('the two made-up inventories hold the cases the tests need', () => {
  assert.equal(small.items.length, 12);
  assert.equal(large.items.filter((it) => it.kind === 'A').length, 30);
  assert.deepEqual(large.items.filter((it) => it.kind === 'W').map((it) => it.wclass), [1, 8, 4]);
  for (const fx of [small, large]) {
    assert.equal(Object.values(fx.imp).reduce((a, b) => a + b, 0), 33);
    for (const it of fx.items) {
      if (it.kind === 'A') assert.ok(fx.arch[it.arch].length > 0, it.name);
      for (const v of it.x) assert.ok(Number.isInteger(v), `${it.name}: every column number is a whole number`);
    }
  }
  const game = createGame(large);
  const feet = game.items.filter((it) => game.hasFeet(it)).map((it) => [it.Id, it.XSlot]);
  assert.deepEqual(feet, [['L01', 42], ['L30', 40]], 'a leg piece with feet in the leg armour slot, and one in the hose slot');
  const layerOn = (id, subpart) => game.cover(game.item(id)).find(([s]) => s === subpart)[1];
  assert.equal(layerOn('L10', 110), layerOn('L12', 110), 'the ring hood and the long ring shirt share the shoulders at one layer');
  assert.deepEqual([...new Set(large.items.filter((it) => it.kind === 'A').map((it) => it.slot))].sort((a, b) => a - b),
    [7, 8, 18, 22, 23, 30, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43]);
});

test('the mod reads the fixture\'s tables with its own code', () => {
  const game = createGame(large);
  const item = game.g.InventoryItem;
  for (const [id, cover] of Object.entries(large.arch)) {
    assert.deepEqual([...item.XsCover(id)], cover.flat(), `archetype ${id}`);
  }
  assert.equal(item.XS_IMP_TOTAL, 33);
  assert.equal(item.XsImp()['120'], 4);
  assert.deepEqual([...item.XsCover('no such archetype')], []);
});

test('a dump that is cut short, or odd, is refused with a reason', () => {
  const good = ['dump begin outfit 0 str 5 agi 6 items 1', 'dump imp 1:2', 'dump arch 7 1,5',
    'dump item id=a kind=A slot=35 arch=7 x=1,2,3,4,5,6,7 q=2 health=0.5 str=0 agi=0 wclass=-1 stat=7 worn=1 name=A tunic',
    'dump end items 1'];
  const fx = parseDump(good.join('\n'));
  assert.equal(fx.items[0].name, 'A tunic');
  assert.deepEqual(fx.arch, { 7: [[1, 5]] });
  const without = (i) => good.filter((_line, k) => k !== i).join('\n');
  assert.throws(() => parseDump(without(4)), /no complete dump/);
  assert.throws(() => parseDump(without(3)), /lines are missing/);
  assert.throws(() => parseDump(without(2)), /no "dump arch" line/);
  assert.throws(() => parseDump(without(1)), /no "dump imp" line/);
  assert.throws(() => parseDump(without(0)), /before "dump begin"/);
  assert.throws(() => parseDump(good.join('\n').replace('x=1,2,3', 'x=1,undefined,3')), /x is not a number/);
  assert.throws(() => parseDump(good.join('\n').replace('x=1,2,3,4,5,6,7', 'x=1,2,3')), /seven numbers/);
  assert.throws(() => parseDump([...good, ...good].join('\n')), /after "dump end"/);
  assert.throws(() => parseDump('nothing here'), /no complete dump/);
});

test('a dump is found inside a real log, whatever stands in front of the lines', () => {
  const log = ['<12:00:01> [InventoryColumns] loaded', '<12:00:02> [InventoryColumns] dump begin outfit 2 str undefined agi undefined items 0',
    '<12:00:02> [InventoryColumns] dump imp 1:2,2:1', '<12:00:02> some other line', '# a comment with dump end in it',
    '<12:00:02> [InventoryColumns] dump end items 0'].join('\r\n');
  const fx = parseDump(log);
  assert.equal(fx.outfit, 2);
  assert.equal(fx.str, undefined);
  assert.deepEqual(fx.imp, { 1: 2, 2: 1 });
});

test('the fake game: a double-click needs the row focused first, and toggles', () => {
  const game = createGame(small);
  const cap = game.item('s02');
  game.g.flash.external.ExternalInterface.call('onDoubleClicked', 's02', 0);
  assert.equal(game.isWorn(cap), false);
  assert.equal(game.clicks[0].why, 'the row was not focused first');
  assert.equal(game.toggle('s02').did, 'on');
  assert.equal(game.isWorn(cap), true);
  assert.equal(game.toggle('s02').did, 'off');
  assert.equal(game.isWorn(cap), false);
});

test('the fake game: a slow click is taken for the row focused when it was made', () => {
  const game = createGame(small, { equipDelayMs: 500 });
  game.g.g_Data.FocusByKey('s02');
  game.g.flash.external.ExternalInterface.call('onDoubleClicked', 's02', 0);
  game.g.g_Data.FocusByKey('s12');
  assert.equal(game.isWorn(game.item('s02')), false, 'nothing shows yet');
  game.clock.advance(500);
  assert.equal(game.isWorn(game.item('s02')), true);
  assert.equal(game.isWorn(game.item('s12')), false);
});

test('the fake game: under-layers, clashing slots and leg armour with feet', () => {
  const game = createGame(large, { outfit: 2 });
  assert.deepEqual(game.wornNames(), ['Brass ring']);
  assert.equal(game.toggle('L19').why, 'needs a piece in slot 36', 'a breastplate without a quilted jack is refused');
  assert.equal(game.toggle('L14').did, 'on');
  assert.equal(game.toggle('L19').did, 'on');
  assert.deepEqual(game.toggle('L16').tookOff, ['Quilted jack', 'Breastplate'], 'a tunic takes the jack off, and the breastplate with it');
  assert.equal(game.toggle('L09').why, 'needs a piece in slot 30', 'spurs without boots are refused');
  game.toggle('L07');
  game.toggle('L09');
  game.toggle('L03');
  assert.deepEqual(game.toggle('L01').tookOff.sort(), ['Riding boots', 'Spurs'], 'leg plates with feet take boots and spurs off');
  assert.equal(game.toggle('L09').did, 'on', 'spurs go back on over leg plates with feet');
  assert.deepEqual(game.toggle('L06').tookOff, ['Leg plates with feet'], 'shoes take the leg plates with feet off');
  assert.ok(game.isWorn(game.item('L09')), 'and the spurs stay, now on the shoes');
  assert.deepEqual(game.toggle('L30').tookOff.sort(), ['Buckle shoes', 'Quilted hose', 'Spurs'], 'hose with feet does the same');
  const outfitOne = createGame(large, { outfit: 0 });
  assert.ok(!outfitOne.isWorn(outfitOne.item('L09')), 'another outfit is untouched');
});

test('the fake game: the rules that are switched on per test', () => {
  const game = createGame(large, {
    outfit: 2,
    rules: { failFirst: ['L11'], refuse: ['L25'], exclusive: [['L10', 'L26']], takesOff: [['L27', 'L29']], needs: false },
  });
  assert.equal(game.toggle('L11').did, 'nothing');
  assert.equal(game.toggle('L11').did, 'on');
  assert.equal(game.toggle('L25').did, 'nothing');
  assert.equal(game.toggle('L25').did, 'nothing');
  game.toggle('L26');
  assert.deepEqual(game.toggle('L10').tookOff, ['Fine hood', 'Ring collar']);
  assert.deepEqual(game.toggle('L26').tookOff, ['Ring hood']);
  assert.equal(game.toggle('L19').did, 'on', 'with the under-layer rule off, a breastplate goes on alone');
  assert.deepEqual(game.toggle('L27').tookOff, ['Brass ring'], 'one piece takes another off ...');
  assert.deepEqual(game.toggle('L29').tookOff, [], '... but not the other way round');
});

test('the fake game: weapons go on and off, a shield beside a blade', () => {
  const game = createGame(large);
  assert.equal(game.toggle('W1').did, 'on');
  assert.equal(game.toggle('W2').did, 'on');
  assert.deepEqual(game.toggle('W3').tookOff, ['Short blade']);
  assert.ok(game.isWorn(game.item('W2')));
});

test('the fake game: totals added up by the rule in docs/NOTES.md', () => {
  const game = createGame(large, { outfit: 2 });
  game.toggle('L29');
  assert.deepEqual(game.totals(), { charisma: 0, conspicuousness: 80, visibility: 60, noise: 0 }, 'bare skin: 0, 80 and 60');
  game.toggle('L14');   // the quilted jack covers 13 of the 33: chest 4, back 3, belly 2, arms 4
  const jack = game.item('L14');
  assert.equal(game.totals().noise, jack.X3 * 13 / 33, 'noise counts for what the piece covers');
  assert.equal(game.totals().charisma, jack.X0 * 13 / 33, 'charisma is that of what shows; bare skin counts 0');
  assert.equal(game.totals().conspicuousness, (jack.X1 * 13 + 80 * 20) / 33);
  game.toggle('L17');   // the long coat lies over all of the jack
  assert.equal(game.totals().charisma, game.item('L17').X0 * 21 / 33, 'the jack is hidden under the coat');
  assert.ok(game.totals().noise > jack.X3 * 13 / 33, 'but is still heard');
  const capped = createGame(large, { totals: { bonus: 20, cap: 30 } });
  assert.equal(capped.totals().charisma, 30);
  const penalised = createGame(large, { totals: { penalty: { L17: 4 } } });
  assert.equal(penalised.totals().charisma, createGame(large).totals().charisma - 4);
});
