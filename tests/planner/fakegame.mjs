// A stand-in for the game, enough of it for the mod's auto equip code to run under Node.
//
// It holds an inventory (from a fixture), three outfits and a clock that only moves when a test
// moves it, and it answers what the mod asks of the game: the list's data (g_Data), the timers,
// the double-click that puts a piece on or takes it off, and the events the Lua script answers.
//
// The fake knows no more about the real game than docs/NOTES.md does. Its rules for what the game
// does on a double-click are the ones written there, and each can be switched per test (see
// RULES). When a test passes here, the mod's logic holds together under those rules; it does not
// show that the game follows them.
import { load } from './as2.mjs';
import { rows, tables } from './fixture.mjs';

// The modes are numbered as in the game (the mod asks for ranges of them); the rest is made up.
export const InvEnum = Object.freeze({
  MODE_PLAYER: 0, MODE_SHOP_PLAYER: 1, MODE_SHOP_TRADER: 2, MODE_STORE: 3, MODE_LOOT: 4,
  FILTER_ALL: 0, FILTER_WEAPONS: 1, FILTER_ARMOUR: 2, FILTER_FOOD: 3, FILTER_HORSE: 8,
});
const PLAYER_INVENTORY = 'player-inventory';

// What the game does on a double-click, as docs/NOTES.md has it ("Auto equip"). Slot numbers are
// the game's equipment slots; the fixtures list the ones they use.
const NEEDS = { 34: 32, 37: 36, 38: 36, 39: 36, 42: 41, 43: 30 };   // a piece in slot A needs one in slot B
const CLASH = { 31: [32], 32: [31, 33], 33: [32, 34], 34: [33], 35: [36], 36: [35], 40: [41], 41: [40] };
const FOOT_SUBPARTS = [53, 59];
const BARE = { conspicuousness: 80, visibility: 60 };

export const RULES = Object.freeze({
  needs: true,        // a piece whose under-layer is missing is refused; taking an under-layer off takes its pieces off
  clash: true,        // putting a piece on takes off what is worn in a slot it cannot share
  withFeet: true,     // leg armour "with feet" takes footwear and spurs off when put on, footwear takes it off,
                      // and spurs can go back on over it
  failFirst: [],      // ids: the first try to put this piece on does nothing, the second works
  refuse: [],         // ids: this piece can never be put on
  exclusive: [],      // [idA, idB] pairs: putting either on takes the other off
  takesOff: [],       // [idA, idB] pairs, one way only: putting A on takes B off
});
export const TOTALS = Object.freeze({
  bonus: 0,           // charisma the game adds on top of the clothes (perks and the like)
  cap: null,          // the game's ceiling on charisma (30 in the real game)
  penalty: {},        // id -> charisma the game takes away while that piece is worn: a rule the mod's model lacks
  changePenalty: 0,   // charisma the game takes away for every piece worn that was not worn when the game started
  adjust: null,       // any other rule: (totals, game) => totals, applied last
});
export const LUA = Object.freeze({
  answers: true,      // false: the script never answers "stats:before" and "stats:after";
                      // 'before': it answers the first question and never the second
  delayMs: 0,         // how long after the question the answer comes (0: at once, inside the call)
  outfitSwitch: true, // false: "outfitnext" is ignored
  outfitDelayMs: 100,
  charismaScale: 100, // what the script multiplies the totals by before sending them as whole
  otherScale: 10000,  // numbers; lua.test.mjs holds these against the real script
});

/** A clock that moves only when told to, with Flash's setInterval and clearInterval on it. */
export class Clock {
  constructor() {
    this.now = 0;
    this.intervals = new Map();
    this.events = [];
    this.nextId = 1;
  }

  setInterval(fn, ms) {
    const id = this.nextId++;
    this.intervals.set(id, { fn, ms: Math.max(1, Number(ms)), due: this.now + Math.max(1, Number(ms)) });
    return id;
  }

  clearInterval(id) {
    this.intervals.delete(id);
  }

  /** The fake's own one-shot events (a delayed answer); not an interval of the mod. */
  after(ms, fn) {
    this.events.push({ fn, due: this.now + ms, order: this.nextId++ });
  }

  #next(limit) {
    let best = null;
    for (const [id, t] of this.intervals) {
      if (t.due <= limit && (!best || t.due < best.due || (t.due === best.due && id < best.id))) best = { due: t.due, id, t };
    }
    for (const e of this.events) {
      if (e.due <= limit && (!best || e.due < best.due || (e.due === best.due && best.t))) best = { due: e.due, e };
    }
    return best;
  }

  /** Move the clock on by ms, firing everything that falls due, in order. */
  advance(ms) {
    const end = this.now + ms;
    for (let guard = 0; guard < 1000000; guard++) {
      const next = this.#next(end);
      if (!next) break;
      this.now = next.due;
      if (next.e) {
        this.events.splice(this.events.indexOf(next.e), 1);
        next.e.fn();
      } else {
        next.t.due += next.t.ms;
        next.t.fn();
      }
    }
    this.now = end;
  }

  /** Run until no interval is left (the mod has finished) or limitMs has passed. Returns true if it finished. */
  runUntilIdle(limitMs = 600000) {
    const end = this.now + limitMs;
    while (this.intervals.size > 0 || this.events.length > 0) {
      let due = Infinity;
      for (const t of this.intervals.values()) due = Math.min(due, t.due);
      for (const e of this.events) due = Math.min(due, e.due);
      if (due > end) {
        this.now = end;
        return false;
      }
      this.advance(due - this.now);
    }
    return true;
  }
}

/** Just enough of a movie clip for the mod to build its buttons and labels on. Draws nothing. */
export class Clip {
  constructor(name, parent) {
    this._name = name;
    this._parent = parent;
    this._x = 0; this._y = 0; this._xscale = 100; this._yscale = 100; this._visible = true; this._width = 100;
  }

  createEmptyMovieClip(name) {
    this[name] = new Clip(name, this);
    return this[name];
  }

  createTextField(name) {
    this[name] = new Field();
  }

  duplicateMovieClip(name) {
    this._parent[name] = new Clip(name, this._parent);
    return this._parent[name];
  }

  getInstanceAtDepth() { return undefined; }
  clear() {} beginFill() {} endFill() {} moveTo() {} lineTo() {} lineStyle() {} setMask() {} gotoAndStop() {}
}

export class Field {
  constructor() {
    this.text = ''; this.textWidth = 0; this._x = 0; this._width = 100; this.embedFonts = false;
  }

  getNewTextFormat() { return { font: 'test font', size: 20 }; }
  getTextFormat() { return { align: 'left' }; }
  setNewTextFormat() {} setTextFormat() {}
}

/** The list screen's own clips, as far as the mod builds on them. */
export function content() {
  const root = new Clip('content', null);
  const sort = root.createEmptyMovieClip('sortContainer');
  for (let i = 1; i <= 6; i++) sort.createEmptyMovieClip('sort' + i);
  const bottom = root.createEmptyMovieClip('bottomContainer');
  bottom.createEmptyMovieClip('weight').tField = new Field();
  root.createEmptyMovieClip('parentList').createEmptyMovieClip('inside');
  return root;
}

/**
 * A game with the fixture's inventory and the mod's list code loaded and started.
 *
 *   options.rules, options.totals, options.lua   see RULES, TOTALS and LUA; give only what differs
 *   options.outfit        which outfit is on (default: the fixture's)
 *   options.equipDelayMs  how long a double-click takes to show in the list (default 0: at once)
 */
export function createGame(fixture, options = {}) {
  return new Game(fixture, options);
}

export class Game {
  constructor(fixture, options) {
    this.fixture = fixture;
    this.rules = { ...RULES, ...options.rules };
    this.totalsRule = { ...TOTALS, ...options.totals };
    this.lua = { ...LUA, ...options.lua };
    this.equipDelayMs = options.equipDelayMs ?? 0;
    this.clock = new Clock();
    this.items = rows(fixture, PLAYER_INVENTORY);
    this.byId = new Map(this.items.map((it) => [String(it.Id), it]));
    this.log = [];        // what the mod sent to the log
    this.clicks = [];     // every double-click: { at, id, name, did: 'on' | 'off' | 'nothing', why, tookOff: [names] }
    this.asked = [];      // every other event the mod raised, in order
    this.screens = [];    // ['open' | 'closed', screen name]: what the list told the script about itself
    this.unknown = [];    // calls out of the screen that the fake has no answer for
    this.redraws = [];    // what the mod asked the list to work out again
    this.focused = undefined;
    this.failedOnce = new Set();
    const game = this;
    const data = {
      CurrentFilter: InvEnum.FILTER_ALL,
      Childrens: { Call: (fn) => { for (const it of game.visible()) fn(it); } },
      GetByKey: (id) => game.visible().find((it) => String(it.Id) === String(id)),
      FocusByKey: (id) => {
        const found = data.GetByKey(id) !== undefined;
        game.focused = found ? String(id) : undefined;
        return found;
      },
      IsOwnerPlayer: (inventoryId) => inventoryId === PLAYER_INVENTORY,
      SetFilter: (filter, done) => {
        data.CurrentFilter = filter;
        if (typeof done === 'function') done();
      },
      SetSort: () => {},
      UpdateHeading: () => { game.redraws.push('headings'); },
      FilterRuleChanged: () => { game.redraws.push('rows'); },
    };
    this.g = load({
      g_Data: data,
      g_Content: content(),
      g_CurrentOutfit: options.outfit ?? fixture.outfit,
      g_ActiveState: true,
      g_Mode: InvEnum.MODE_PLAYER,
      InvEnum,
      Audio: { APSE_SORT: 'sort', Play: () => {} },
      InventoryData: { XsEnabled: () => true },
      getTimer: () => this.clock.now,
      setInterval: (fn, ms) => this.clock.setInterval(fn, ms),
      clearInterval: (id) => this.clock.clearInterval(id),
      flash: { external: { ExternalInterface: { call: (name, ...args) => this.#fromScreen(name, args) } } },
      MovieClipLoader: class { loadClip() {} },
      TextFormat: class {},
      UpdateTabButtons: () => {},
    });
    // the tables the build would put in at the XS_DATA line, cut down to what the fixture uses
    Object.assign(this.g.InventoryItem, { XS_DATA: [] }, tables(fixture));
    this.startWorn = new Set(this.worn().map((it) => it.Id));
    // what the game does when the list opens: build the header, show a first row, activate
    this.g.XsInitHeaders();
    this.g.XsNoteFormat(new Field());
    this.g.XsSay('');   // in the game the status label may not exist yet and nobody minds; see as2.mjs
    this.g.XsInitOutfits();
    this.g.XsAskPlayer();
  }

  // ---- what a test reads ----

  get outfit() { return this.g.g_CurrentOutfit; }
  get job() { return this.g.g_XsJob; }
  get status() { return this.g.g_Content.bottomContainer.xsStatus.text; }
  get intervals() { return this.clock.intervals.size; }

  item(id) {
    const it = this.byId.get(String(id));
    if (!it) throw new Error(`no item ${id} in fixture ${this.fixture.name}`);
    return it;
  }

  /** The rows the list holds under the tab that is open. */
  visible() {
    const filter = this.g ? this.g.g_Data.CurrentFilter : InvEnum.FILTER_ALL;
    // the game's class leaves out what the mod's XsHides says (see tests/planner/stolen.test.mjs)
    const items = this.g ? this.items.filter((it) => !this.g.ItemView.XsHides(it)) : this.items;
    if (filter === InvEnum.FILTER_ALL) return items;
    if (filter === InvEnum.FILTER_ARMOUR) return items.filter((it) => it.XKind === 'A');
    if (filter === InvEnum.FILTER_WEAPONS) return items.filter((it) => it.XKind === 'W');
    return [];
  }

  isWorn(it, outfit = this.outfit) { return (it.OutfitPresence & (1 << outfit)) !== 0; }
  worn(outfit = this.outfit) { return this.items.filter((it) => this.isWorn(it, outfit)); }
  wornIds(outfit = this.outfit) { return this.worn(outfit).map((it) => it.Id).sort(); }
  wornNames(outfit = this.outfit) { return this.worn(outfit).map((it) => it.Name).sort(); }
  wornInSlot(slot, outfit = this.outfit) { return this.worn(outfit).filter((it) => it.XSlot === slot); }
  logged(part) { return this.log.filter((line) => line.includes(part)); }

  /** The "done goal ..." lines the mod wrote, read apart: one per job that ended. */
  finished() {
    return this.logged('done goal ').map((line) => {
      const m = /^done goal (\d+): (.*) \[changed (\d+), refused (\d+), steps (\d+)\]$/.exec(line);
      if (!m) throw new Error('cannot read the line: ' + line);
      return { goal: Number(m[1]), text: m[2], changed: Number(m[3]), refused: Number(m[4]), steps: Number(m[5]) };
    });
  }

  // ---- what a test does ----

  /** Press an auto equip button (goal 0 to 3), as the header buttons and F6 to F9 do. */
  equip(goal) { this.g.fc_xsEquip(goal); }

  /** Start a goal and run until the mod is done. Returns true if it finished within limitMs. */
  run(goal, limitMs) {
    this.equip(goal);
    return this.clock.runUntilIdle(limitMs);
  }

  /** The game switched outfit (the player pressed the button on the character panel). */
  switchOutfit(outfit) { this.g.g_CurrentOutfit = outfit; }

  /** The player double-clicks a row by hand: on if it is off, off if it is on, by the game's rules. */
  toggle(id) {
    this.g.g_Data.FocusByKey(id);
    this.#doubleClick(String(id), true);
    return this.clicks.pop();
  }

  /** Call the outfit as it is now "what was worn when the game started" (after dressing by hand). */
  markStart() { this.startWorn = new Set(this.worn().map((it) => it.Id)); }

  // ---- the game's side ----

  cover(it) { return it.XKind === 'A' ? (this.fixture.arch[it.XArch] || []) : []; }
  hasFeet(it) {
    return it.XSlot !== 30 && it.XSlot !== 43 && this.cover(it).some(([s]) => FOOT_SUBPARTS.includes(s));
  }

  /**
   * Defence, added up the way docs/NOTES.md says the panel's armour rows are ("How the game adds
   * up defence"): on every subpart that counts, the stab, slash and blunt of every worn piece
   * that covers it, all layers; each equipment part is the importance-weighted mean of its
   * subparts; the rows, and so this total, add the parts up. Written here on its own.
   */
  defence(outfit = this.outfit) {
    const { imp, part } = this.fixture;
    const num = (v) => (v === undefined || v <= -99990 ? 0 : v);
    const onPart = {}, weightOf = {};
    for (const [s, p] of Object.entries(part)) weightOf[p] = (weightOf[p] || 0) + imp[s];
    for (const it of this.worn(outfit)) {
      if (it.XKind !== 'A') continue;
      const d = num(it.X4) + num(it.X5) + num(it.X6);
      for (const [s] of this.cover(it)) {
        const p = part[s];
        if (p !== undefined) onPart[p] = (onPart[p] || 0) + imp[s] * d;
      }
    }
    return Object.keys(onPart).reduce((sum, p) => sum + onPart[p] / weightOf[p], 0);
  }

  /**
   * The totals the player panel would show, added up the way docs/NOTES.md measured it ("How the
   * game adds up an outfit"), then bent by options.totals. Written here on its own, not taken
   * from the mod, so the two can disagree.
   */
  totals(outfit = this.outfit) {
    const imp = this.fixture.imp;
    const total = Object.values(imp).reduce((a, b) => a + b, 0);
    const top = {};
    let noise = 0;
    const num = (v, missing) => (v === undefined || v <= -99990 ? missing : v);
    for (const it of this.worn(outfit)) {
      if (it.XKind !== 'A') continue;
      let covered = 0;
      for (const [s, layer] of this.cover(it)) {
        if (imp[s] === undefined) continue;
        covered += imp[s];
        if (!top[s] || layer > top[s].layer) top[s] = { layer, it };
      }
      noise += num(it.X3, 0) * covered;
    }
    let charisma = 0, conspicuousness = 0, visibility = 0;
    for (const [s, weight] of Object.entries(imp)) {
      const it = top[s] && top[s].it;
      charisma += weight * (it ? num(it.X0, 0) : 0);
      conspicuousness += weight * (it ? num(it.X1, BARE.conspicuousness) : BARE.conspicuousness);
      visibility += weight * (it ? num(it.X2, BARE.visibility) : BARE.visibility);
    }
    const rule = this.totalsRule;
    charisma = charisma / total + rule.bonus;
    for (const it of this.worn(outfit)) {
      charisma -= rule.penalty[it.Id] || 0;
      if (!this.startWorn.has(it.Id)) charisma -= rule.changePenalty;
    }
    if (rule.cap !== null && charisma > rule.cap) charisma = rule.cap;
    const sums = { charisma, conspicuousness: conspicuousness / total, visibility: visibility / total, noise: noise / total };
    return rule.adjust ? rule.adjust(sums, this) : sums;
  }

  #fromScreen(name, args) {
    if (name === 'onDoubleClicked') {
      // the game takes the click for the row that is focused now; what it does shows later
      const id = String(args[0]);
      const focused = this.focused === id;
      if (this.equipDelayMs > 0) this.clock.after(this.equipDelayMs, () => this.#doubleClick(id, focused));
      else this.#doubleClick(id, focused);
    } else if (name === 'onXsEvent') {
      this.#script(String(args[0]));
    } else if (name !== 'onShowTooltip' && name !== 'onHideTooltip') {
      this.unknown.push([name, ...args]);
    }
    return undefined;
  }

  /** The Lua script's part (src/lua/inventory_columns.lua, OnXsEvent). */
  #script(msg) {
    if (msg.startsWith('log:')) {
      this.log.push(msg.slice(4));
      return;
    }
    this.asked.push(msg);
    if (msg === 'player' || msg.startsWith('player:')) {
      // the list became active: the script notes which screen is up and sends the two numbers
      this.screens.push(['open', msg.slice(7) || 'inventory']);
      this.g.fc_xsSetPlayer(this.fixture.str ?? 999, this.fixture.agi ?? 999);
    } else if (msg.startsWith('idle:')) {
      this.screens.push(['closed', msg.slice(5)]);
    } else if (msg === 'outfitnext') {
      if (this.lua.outfitSwitch) this.clock.after(this.lua.outfitDelayMs, () => this.switchOutfit((this.outfit + 1) % 3));
    } else if (msg.startsWith('stats:')) {
      const tag = msg.slice(6, 11) === 'after' ? 2 : 1;
      if (!this.lua.answers || (this.lua.answers === 'before' && tag === 2)) return;
      const answer = () => {
        const t = this.totals();
        // The script sends whole numbers: charisma in hundredths, and the other three, which
        // the game holds as fractions of one, in ten-thousandths (the panel shows
        // (con + 1) * 50, (vib + 1) * 50 and noi * 100, so one ten-thousandth is 0.005 or 0.01
        // of a point on the panel).
        const whole = (v, times) => Math.floor(v * times + 0.5);
        const one = this.lua.charismaScale, rest = this.lua.otherScale;
        this.g.fc_xsSetStats(tag, whole(t.charisma, one), whole(t.conspicuousness / 50 - 1, rest),
          whole(t.visibility / 50 - 1, rest), whole(t.noise / 100, rest));
      };
      if (this.lua.delayMs > 0) this.clock.after(this.lua.delayMs, answer);
      else answer();
    } else {
      this.unknown.push(['onXsEvent', msg]);
    }
  }

  #takeOff(it, tookOff) {
    if (!this.isWorn(it)) return;
    it.OutfitPresence &= ~(1 << this.outfit);
    tookOff.push(it.Name);
    if (!this.rules.needs) return;
    for (const other of this.worn()) {
      if (NEEDS[other.XSlot] !== it.XSlot || this.wornInSlot(it.XSlot).length > 0) continue;
      if (other.XSlot === 43 && this.rules.withFeet && this.worn().some((w) => this.hasFeet(w))) continue;
      this.#takeOff(other, tookOff);
    }
  }

  #doubleClick(id, focused) {
    const it = this.byId.get(id);
    const click = { at: this.clock.now, id, name: it ? it.Name : '?', did: 'nothing', why: '', tookOff: [] };
    this.clicks.push(click);
    if (!it || !focused) {
      click.why = 'the row was not focused first';
      return;
    }
    const rules = this.rules;
    if (this.isWorn(it)) {
      this.#takeOff(it, click.tookOff);
      click.tookOff.shift();
      click.did = 'off';
      return;
    }
    if (rules.refuse.includes(id)) {
      click.why = 'refused (rule)';
      return;
    }
    if (rules.failFirst.includes(id) && !this.failedOnce.has(id)) {
      this.failedOnce.add(id);
      click.why = 'first try fails (rule)';
      return;
    }
    if (it.XKind === 'W') {
      const shield = it.XWClass === 8;
      for (const other of this.worn()) {
        if (other.XKind === 'W' && (other.XWClass === 8) === shield) this.#takeOff(other, click.tookOff);
      }
      it.OutfitPresence |= 1 << this.outfit;
      click.did = 'on';
      return;
    }
    const feetWorn = this.worn().some((w) => this.hasFeet(w));
    const need = NEEDS[it.XSlot];
    if (rules.needs && need !== undefined && this.wornInSlot(need).length === 0
        && !(it.XSlot === 43 && rules.withFeet && feetWorn)) {
      click.why = `needs a piece in slot ${need}`;
      return;
    }
    const off = [...this.wornInSlot(it.XSlot)];
    if (rules.clash) for (const slot of CLASH[it.XSlot] || []) off.push(...this.wornInSlot(slot));
    for (const [a, b] of rules.exclusive) {
      if (a === id || b === id) off.push(this.item(a === id ? b : a));
    }
    for (const [a, b] of rules.takesOff) {
      if (a === id) off.push(this.item(b));
    }
    it.OutfitPresence |= 1 << this.outfit;
    if (rules.withFeet && this.hasFeet(it)) off.push(...this.wornInSlot(30), ...this.wornInSlot(43));
    if (rules.withFeet && it.XSlot === 30) off.push(...this.worn().filter((w) => this.hasFeet(w)));
    for (const other of off) {
      if (other !== it) this.#takeOff(other, click.tookOff);
    }
    click.did = 'on';
  }
}
