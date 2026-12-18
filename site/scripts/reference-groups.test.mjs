import assert from 'node:assert/strict';
import { test } from 'node:test';
import { commandMapGaps, expectedIds, extraIds, missingIds } from './check-reference.mjs';
import { createLocate, entriesFromDump, pack } from '../reference-groups.mjs';

const dom = { threshold: 100, pageBase: 0, costs: { class: 10, function: 5, constant: 2, method: 5, field: 2 }, source: 'test' };
const cls = (path, n, kind = 'field') => ({ path, kind: 'class', members: Array.from({ length: n }, (_, i) => ({ name: `m${i}`, kind })) });
const leaf = (path, kind) => ({ path, kind, members: [] });

const placed = (groups) => groups.flatMap((g) => g.names);

test('pack keeps the entry order and closes a page before the threshold', () => {
  // a = 10 + 2*20 = 50, b = 50, c = 10: a and b fill the 100 budget exactly, c opens page 2.
  const groups = pack([cls('A', 20), cls('B', 20), cls('C', 0)], dom);
  assert.deepEqual(groups.map((g) => g.names), [['A', 'B'], ['C']]);
  assert.deepEqual(groups[0].include, ['A', 'A.*', 'B', 'B.*']);
  assert.deepEqual(groups[1].include, ['C']);
});

test('pack puts a class that does not fit the rest of a page on the next one', () => {
  const groups = pack([cls('A', 25), cls('B', 20)], dom);
  assert.deepEqual(groups.map((g) => g.names), [['A'], ['B']]);
});

test('pack splits a class over the budget at a member boundary and marks the later parts cont', () => {
  // X = 10 + 100 * 2 = 210 > 100: parts of 45, 50 and 5 members.
  const groups = pack([cls('X', 100), leaf('f', 'function')], dom);
  assert.equal(groups.length, 3);
  assert.equal(groups[0].cont, undefined);
  assert.deepEqual(groups[1].cont, ['X']);
  assert.deepEqual(groups[2].cont, ['X']);
  assert.ok(groups.every((g) => g.include[0] === 'X'), 'every part names the class header');
  const members = groups.flatMap((g) => g.include.filter((p) => p.startsWith('X.')));
  assert.equal(new Set(members).size, 100);
  assert.deepEqual(members, Array.from({ length: 100 }, (_, i) => `X.m${i}`), 'members keep their order');
  assert.deepEqual(groups[2].names, ['X', 'f'], 'the next entry fills the last part');
  assert.ok(groups[0].label.endsWith('(1 of 3)'));
});

test('pack places every name on one page, with unique slugs, and is deterministic', () => {
  const entries = [cls('Ocx', 70), cls('types.Ocx', 3), leaf('MIN_SUPPORTED', 'constant'), cls('Big', 90), leaf('ensure', 'function')];
  const a = pack(entries, dom);
  assert.deepEqual(a, pack(entries, dom));
  assert.equal(new Set(a.map((g) => g.slug)).size, a.length);
  for (const e of entries) {
    const pages = a.filter((g) => g.include.includes(e.path) && !g.cont?.includes(e.path));
    assert.equal(pages.length, 1, `${e.path} header is on ${pages.length} pages`);
  }
  assert.deepEqual([...new Set(placed(a))], ['Ocx', 'Ocx', 'MIN_SUPPORTED', 'Big', 'ensure'].filter((n, i, all) => all.indexOf(n) === i));
});

test('pack never loops on a member dearer than a page', () => {
  const groups = pack([{ path: 'K', kind: 'class', members: [{ name: 'a', kind: 'method' }, { name: 'b', kind: 'method' }] }], { ...dom, threshold: 3 });
  assert.equal(groups.length, 2);
});

const member = (kind) => ({ kind, is_imported: false, is_public: true });
const alias = (target_path) => ({ kind: 'alias', target_path });
const klass = (path, members) => ({ kind: 'class', path, members });
const dump = {
  ocx_sdk: {
    kind: 'module',
    path: 'ocx_sdk',
    exports: ['__version__', 'types', 'Ocx', 'Unknown', 'Gone'],
    members: {
      __version__: member('attribute'),
      types: {
        kind: 'module',
        path: 'ocx_sdk.types',
        exports: ['Unknown', 'Report'],
        members: {
          Unknown: alias('ocx_sdk._generated.wire.Unknown'),
          Report: alias('ocx_sdk._generated.types.Report'),
        },
      },
      Ocx: alias('ocx_sdk._generated.commands.Ocx'),
      Unknown: alias('ocx_sdk._generated.wire.Unknown'),
      Gone: alias('somewhere_else.Gone'),
      _generated: {
        kind: 'module',
        path: 'ocx_sdk._generated',
        members: {
          commands: { kind: 'module', members: { Ocx: klass('ocx_sdk._generated.commands.Ocx', { about: member('function'), _hidden: member('function'), _: member('attribute'), version: { ...member('attribute') }, helper: { kind: 'function', is_imported: true } }) } },
          wire: { kind: 'module', members: { Unknown: klass('ocx_sdk._generated.wire.Unknown', { value: member('attribute') }) } },
          types: { kind: 'module', members: { Report: klass('ocx_sdk._generated.types.Report', { exit_code: member('attribute'), kw_only: member('attribute') }) } },
        },
      },
    },
  },
};

test('entriesFromDump walks __all__ in order and drops private and imported members', () => {
  const { entries } = entriesFromDump(dump);
  assert.deepEqual(entries.map((e) => e.path), ['__version__', 'Ocx', 'Gone', 'types.Unknown', 'types.Report']);
  assert.deepEqual(entries.map((e) => e.kind), ['constant', 'class', 'constant', 'class', 'class']);
  const ocx = entries.find((e) => e.path === 'Ocx');
  assert.deepEqual(ocx.members, [{ name: 'about', kind: 'method' }, { name: 'version', kind: 'field' }]);
  assert.deepEqual(entries.find((e) => e.path === 'types.Report').members.map((m) => m.name), ['exit_code', 'kw_only'], 'keyword-only fields are members');
});

test('a name public at the root and in types lives on the types path', () => {
  const { entries, moved } = entriesFromDump(dump);
  assert.equal(entries.filter((e) => e.path.endsWith('Unknown')).length, 1);
  assert.equal(moved.get('Unknown'), 'types.Unknown');
});

test('locate follows a member to its page, a moved name to its canonical page, and an unknown symbol to nothing', () => {
  const { entries, moved } = entriesFromDump(dump);
  const locate = createLocate(pack(entries, dom), moved);
  assert.ok(locate('ocx_sdk.Ocx.about').group.include.includes('Ocx.about') || locate('ocx_sdk.Ocx.about').group.include.includes('Ocx.*'));
  assert.equal(locate('ocx_sdk.Unknown').id, 'ocx_sdk.types.Unknown');
  assert.equal(locate('ocx_sdk.NoSuchSymbol'), undefined);
});

test('check-reference: the expected ids are every public name and member under its canonical path', () => {
  assert.deepEqual(expectedIds(dump), [
    'ocx_sdk.__version__',
    'ocx_sdk.Ocx',
    'ocx_sdk.Ocx.about',
    'ocx_sdk.Ocx.version',
    'ocx_sdk.Gone',
    'ocx_sdk.types.Unknown',
    'ocx_sdk.types.Unknown.value',
    'ocx_sdk.types.Report',
    'ocx_sdk.types.Report.exit_code',
    'ocx_sdk.types.Report.kw_only',
  ]);
});

test('check-reference: a public member on no built page is reported', () => {
  const built = new Map(expectedIds(dump).map((id) => [id, 1]));
  assert.deepEqual(missingIds(dump, built), []);
  built.delete('ocx_sdk.types.Report.kw_only');
  built.delete('ocx_sdk.Gone');
  assert.deepEqual(missingIds(dump, built), ['ocx_sdk.Gone', 'ocx_sdk.types.Report.kw_only']);
});

test('check-reference: a rendered member that is not public is reported', () => {
  const built = new Map(expectedIds(dump).map((id) => [id, 1]));
  assert.deepEqual(extraIds(dump, built), []);
  built.set('ocx_sdk.Ocx._hidden', 1);
  built.set('ocx_sdk.session.helper', 2);
  assert.deepEqual(extraIds(dump, built), ['ocx_sdk.Ocx._hidden', 'ocx_sdk.session.helper']);
});

test('check-reference: the built command map must hold its intro and top-level table', () => {
  const ok = '<h2 id="top-level-commands">Top-level commands</h2><table></table>';
  assert.deepEqual(commandMapGaps(ok), []);
  assert.equal(commandMapGaps('<h1>Command map: Index commands</h1>').length, 1);
});
