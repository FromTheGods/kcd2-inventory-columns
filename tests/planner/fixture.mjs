// Test inventories ("fixtures"), read from the lines the mod's console command xs_dump writes.
//
// The files under fixtures/ are written by hand in that same format and are MADE UP from end to
// end: names, numbers, body subparts, what an archetype covers. They are in the repository, and
// the repository holds nothing of the game's. A real inventory is the game's data too (item
// names, their numbers, rows of the game's tables), so a real dump never goes under fixtures/.
// It goes under build/dumps/, which git ignores:
//
//   1. In the game, open the inventory, open the console and type  xs_dump
//   2. Copy kcd.log (or just its "dump" lines) to  build/dumps/<any name>.txt
//   3. node tests/planner/run.mjs   - local.test.mjs runs its tests on every file there
//
// Lines may carry whatever the game's log puts in front, and the clock time the mod writes since
// 0.12.0 ("<12:00:01> [InventoryColumns] 12:00:01 dump
// item ..."); lines without "dump " and lines starting with # are skipped.
//
//   dump begin outfit <0-2> str <n> agi <n> items <count>
//   dump imp <subpart>:<importance>,...            how much each body subpart counts (they add up to 42)
//   dump part <subpart>:<equipment part>,...      which part (legs, feet, ...) each subpart that counts
//                                                  for defence is in; dumps before 2026-12-13 have none
//   dump arch <archetype> <subpart>,<layer>,...    what a clothing archetype covers, on which layer order
//   dump item id=<Id> kind=<A|W> slot=<slot> arch=<archetype> x=<X0>,<X1>,<X2>,<X3>,<X4>,<X5>,<X6>
//             q=<quality> health=<0-1> str=<needs> agi=<needs> wclass=<weapon class> stat=<main stat>
//             worn=<outfit bits> name=<the rest of the line>
//   dump end items <count>
//
// x holds the seven column numbers as the list shows them: charisma, conspicuousness, visibility,
// noise, stab, slash, blunt; -99999 is "no such number". worn has bit 1 for outfit 1, 2 for outfit
// 2, 4 for outfit 3. In a real dump the two tables are the ones tools/scripts/gen_stats.py writes
// into the build (XS_IMP, XS_PART, XS_ARCH), the last cut down to the archetypes the pieces use.
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const HERE = path.dirname(fileURLToPath(import.meta.url));
/** Where real dumps live on a developer's machine. Never tracked (build/ is ignored). */
export const LOCAL_DUMPS = path.resolve(HERE, '..', '..', 'build', 'dumps');
const LINE = /(?:^\s*|\[InventoryColumns\] (?:\d\d:\d\d:\d\d )?)dump (begin|imp|part|arch|item|end)(?: (.*))?$/;
const ITEM = new RegExp('^id=(\\S+) kind=(\\S*) slot=(\\S+) arch=(\\S*) x=(\\S+) q=(\\S+) health=(\\S+) '
  + 'str=(\\S+) agi=(\\S+) wclass=(\\S+) stat=(\\S+) worn=(\\S+) name=(.*)$');
export const NONE = -99999;

function number(text, what, where, { optional = false } = {}) {
  if (optional && (text === 'undefined' || text === '')) return undefined;
  const n = Number(text);
  if (text === '' || !Number.isFinite(n)) throw new Error(`${where}: ${what} is not a number: ${JSON.stringify(text)}`);
  return n;
}

/** Log text (or a fixture file's text) to a fixture object. Throws with the line number on anything odd. */
export function parseDump(text, name = 'dump') {
  const fx = { name, outfit: 0, str: undefined, agi: undefined, imp: {}, part: {}, arch: {}, items: [] };
  let begun = false, ended = false, count;
  text.split(/\r?\n/).forEach((raw, i) => {
    const where = `${name}:${i + 1}`;
    if (raw.trimStart().startsWith('#')) return;
    const m = LINE.exec(raw);
    if (!m) return;
    const [, kind, rest = ''] = m;
    if (ended) throw new Error(`${where}: a dump line after "dump end"; one dump per fixture`);
    if (kind === 'begin') {
      if (begun) throw new Error(`${where}: a second "dump begin"; one dump per fixture`);
      const b = /^outfit (\S+) str (\S+) agi (\S+) items (\S+)$/.exec(rest);
      if (!b) throw new Error(`${where}: cannot read the "dump begin" line`);
      begun = true;
      fx.outfit = number(b[1], 'outfit', where);
      fx.str = number(b[2], 'str', where, { optional: true });
      fx.agi = number(b[3], 'agi', where, { optional: true });
      count = number(b[4], 'items', where);
      return;
    }
    if (!begun) throw new Error(`${where}: "dump ${kind}" before "dump begin"`);
    if (kind === 'imp') {
      for (const pair of rest.split(',')) {
        const [s, v] = pair.split(':');
        fx.imp[number(s, 'subpart', where)] = number(v, 'importance', where);
      }
    } else if (kind === 'part') {
      for (const pair of rest === '' ? [] : rest.split(',')) {
        const [s, v] = pair.split(':');
        fx.part[number(s, 'subpart', where)] = number(v, 'part', where);
      }
    } else if (kind === 'arch') {
      const [id, list = ''] = rest.split(' ');
      const nums = list.split(',').map((t) => number(t, 'cover', where));
      if (!id || nums.length % 2) throw new Error(`${where}: an archetype's cover is pairs of subpart,layer`);
      fx.arch[id] = [];
      for (let k = 0; k < nums.length; k += 2) fx.arch[id].push([nums[k], nums[k + 1]]);
    } else if (kind === 'item') {
      const p = ITEM.exec(rest);
      if (!p) throw new Error(`${where}: cannot read the "dump item" line`);
      const x = p[5].split(',').map((t) => number(t, 'x', where));
      if (x.length !== 7) throw new Error(`${where}: x needs seven numbers, has ${x.length}`);
      fx.items.push({
        id: p[1], kind: p[2], slot: number(p[3], 'slot', where), arch: p[4], x,
        q: number(p[6], 'q', where, { optional: true }), health: number(p[7], 'health', where),
        str: number(p[8], 'str', where), agi: number(p[9], 'agi', where), wclass: number(p[10], 'wclass', where),
        stat: number(p[11], 'stat', where, { optional: true }), worn: number(p[12], 'worn', where), name: p[13],
      });
    } else if (kind === 'end') {
      const e = /^items (\S+)$/.exec(rest);
      if (!e || number(e[1], 'items', where) !== count || fx.items.length !== count) {
        throw new Error(`${where}: "dump begin" promised ${count} items, ${fx.items.length} came, `
          + `"dump end" says ${e ? e[1] : '?'}; lines are missing from the log`);
      }
      ended = true;
    }
  });
  if (!begun || !ended) throw new Error(`${name}: no complete dump ("dump begin" to "dump end") in this text`);
  const ids = new Set();
  for (const it of fx.items) {
    if (ids.has(it.id)) throw new Error(`${name}: two items with the id ${it.id}`);
    ids.add(it.id);
    if (it.kind === 'A' && it.arch !== '' && !fx.arch[it.arch]) {
      throw new Error(`${name}: ${it.name} has archetype ${it.arch}, which has no "dump arch" line`);
    }
  }
  if (Object.keys(fx.imp).length === 0) throw new Error(`${name}: no "dump imp" line`);
  for (const s of Object.keys(fx.part)) {
    if (fx.imp[s] === undefined) throw new Error(`${name}: subpart ${s} has a part but no importance`);
  }
  return fx;
}

/** A fixture from tests/planner/fixtures/<name>.txt. */
export function loadFixture(name) {
  return parseDump(readFileSync(path.join(HERE, 'fixtures', name + '.txt'), 'utf8'), name);
}

/** The real inventories on this machine: every build/dumps/*.txt, read. [] where there are none. */
export function localDumps() {
  if (!existsSync(LOCAL_DUMPS)) return [];
  return readdirSync(LOCAL_DUMPS).filter((n) => n.endsWith('.txt')).sort()
    .map((n) => parseDump(readFileSync(path.join(LOCAL_DUMPS, n), 'utf8'), n.slice(0, -4)));
}

/** The three tables in the form the build gives them to the mod (see tools/scripts/gen_stats.py). */
export function tables(fx) {
  return {
    XS_ARCH: Object.entries(fx.arch).map(([id, cov]) => `${id}:${cov.map(([s, l]) => `${s}.${l}`).join(',')}`).join(';'),
    XS_IMP: Object.entries(fx.imp).map(([s, v]) => `${s}:${v}`).join(','),
    XS_PART: Object.entries(fx.part).map(([s, p]) => `${s}:${p}`).join(','),
  };
}

/** Fresh list rows for one game: the fields of a row that the mod's code reads. */
export function rows(fx, inventoryId) {
  return fx.items.map((it) => ({
    Id: it.id, Name: it.name, XKind: it.kind, XSlot: it.slot, XArch: it.arch,
    X0: it.x[0], X1: it.x[1], X2: it.x[2], X3: it.x[3], X4: it.x[4], X5: it.x[5], X6: it.x[6],
    Quality: it.q, Health: it.health, XStr: it.str, XAgi: it.agi, XWClass: it.wclass, MainStat: it.stat,
    OutfitPresence: it.worn, IsHeading: false, IsHorseEquip: false, InventoryId: inventoryId,
    Stolen: 0,
  }));
}
