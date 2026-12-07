// Loads the mod's own ActionScript 2 (src/ours/) as JavaScript, so it can run under Node without
// the game. The decompiler writes AS2 in a subset that is also JavaScript, so the frame code
// (whole functions and "var" lines) runs as it is. Three things are done here, to the text that is
// loaded and never to the mod's files:
//
//   1. Variables the code never declares (g_XsJob = ..., read before they are first set) are
//      declared up front. ActionScript reads an unknown name as undefined; JavaScript throws.
//   2. Class members (src/ours/shared/<Class>.members.as) are turned into assignments on a
//      constructor: "static var XS_X = ...;" becomes "ItemView.XS_X = ...;", a method becomes
//      "ItemView.prototype.XsRow = function(...)". One line in, one line out, so line numbers in
//      an error still point into the .as file.
//   3. The XS_DATA line, where the build puts the generated tables, is left empty; the test gives
//      the tables it wants (see fakegame.mjs).
//
// What stays different from the game, and cannot be fixed by rewriting:
//   - "a <= b" and "a >= b": Flash has no such instruction, the compiler writes "not (a > b)", so
//     in the game they are TRUE when a or b is undefined; in JavaScript they are false. The test
//     inventories give every piece all its numbers, so the difference never shows.
//   - "for (k in object)" walks the keys in another order in the game (unknown; not relied on).
//   - Reading a property of undefined, or calling a function that does not exist, is silently
//     nothing in the game and an error here. An error of that kind in a test points at a shim
//     that is missing, or at code that leans on the game being forgiving.
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import vm from 'node:vm';

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
export const OURS = path.join(ROOT, 'src', 'ours');
const MEMBERS_END = '.members.as';

function read(file) {
  return readFileSync(file, 'utf8').replace(/\r\n/g, '\n');
}

/** The frame code files of one screen (src/ours/<screen>/*.as), in name order. */
export function frameFiles(screen) {
  const dir = path.join(OURS, screen);
  return readdirSync(dir).filter((n) => n.endsWith('.as') && !n.endsWith(MEMBERS_END)).sort()
    .map((n) => path.join(dir, n));
}

/** The class member files (src/ours/shared/<Class>.members.as) as [class name, path] pairs. */
export function memberFiles() {
  const dir = path.join(OURS, 'shared');
  if (!existsSync(dir)) return [];
  return readdirSync(dir).filter((n) => n.endsWith(MEMBERS_END)).sort()
    .map((n) => [n.slice(0, -MEMBERS_END.length), path.join(dir, n)]);
}

/** Names the code uses as timeline variables without declaring them (g_Xs...). */
export function impliedGlobals(text) {
  return [...new Set(text.match(/\bg_Xs[A-Za-z0-9_]*\b/g) || [])].sort();
}

/** Class members, as the decompiler writes them, to JavaScript statements. Line for line. */
export function membersToJs(className, text, file = className) {
  return text.split('\n').map((line, i) => {
    let m;
    if (!line.startsWith('   ') || line.startsWith('    ')) {
      if (line.trim() === '/*XS_DATA*/') return '';
      if (line.trim() === '' || line.startsWith('    ') || line.trim().startsWith('//')) return line;
      throw new Error(`${file}:${i + 1}: not a class member line: ${line}`);
    }
    const body = line.slice(3);
    if (body.startsWith('//') || body === '{') return line;
    if (body === '}') return '   };';
    if ((m = /^var [A-Za-z0-9_]+;$/.exec(body))) return '';
    if ((m = /^static var ([A-Za-z0-9_]+);$/.exec(body))) return `   ${className}.${m[1]} = undefined;`;
    if ((m = /^static var ([A-Za-z0-9_]+) = (.*);$/.exec(body))) return `   ${className}.${m[1]} = ${m[2]};`;
    if ((m = /^static function ([A-Za-z0-9_]+)\((.*)\)$/.exec(body))) return `   ${className}.${m[1]} = function(${m[2]})`;
    if ((m = /^function ([A-Za-z0-9_]+)\((.*)\)$/.exec(body))) return `   ${className}.prototype.${m[1]} = function(${m[2]})`;
    throw new Error(`${file}:${i + 1}: not a class member line: ${line}`);
  }).join('\n');
}

/**
 * Runs the mod's code for one screen inside a fresh JavaScript world whose global object is
 * `globals` (the shims: g_Data, getTimer, flash, ...). Returns that world's global object: every
 * function and variable of the mod is a property of it, as it is of _root in the game.
 */
export function load(globals, screen = 'list') {
  const context = vm.createContext(globals);
  const frames = frameFiles(screen).map((file) => [file, read(file)]);
  const members = memberFiles().map(([name, file]) => [name, file, read(file)]);
  const names = impliedGlobals(frames.map(([, text]) => text).join('\n'));
  const prelude = ['var _root = this;']
    .concat(members.map(([name]) => `function ${name}() {}`))
    .concat(names.length ? [`var ${names.join(', ')};`] : []);
  vm.runInContext(prelude.join('\n'), context, { filename: 'as2-prelude.js' });
  for (const [name, file, text] of members) {
    vm.runInContext(membersToJs(name, text, file), context, { filename: file });
  }
  for (const [file, text] of frames) {
    vm.runInContext(text, context, { filename: file });
  }
  return vm.runInContext('this', context);
}
