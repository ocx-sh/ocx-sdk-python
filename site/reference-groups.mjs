// The API reference is one starlight-pydocs entry per page of symbols, because a single generated page
// (31k DOM nodes) blows every page budget. `pack` fills pages in `__all__` order until the DOM estimate of
// `reference-dom.json` reaches its threshold; `entriesFromDump` reads the public surface from the griffe dump
// that gen-content.mjs writes first. Nothing here is edited by hand: a new public name is placed by the next build.
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export const API_BASE = 'reference/api';
export const PACKAGE = 'ocx_sdk';
export const DUMP = fileURLToPath(new URL('./node_modules/.cache/ocx-sdk-api.json', import.meta.url));

// Order of the public modules after the root (docs-plan.md "Reference"); a module not listed follows them.
const MODULE_ORDER = ['types', 'env', 'contract', 'bootstrap', 'session', 'retry', 'envmodel'];
const ROOT = '__root__';

const isPublic = (name, m) => !name.startsWith('_') && !m.is_imported && m.is_public !== false && m.kind !== 'module';

/**
 * The public surface of a griffe dump as `pack` entries, and `moved`: a root path that is documented under
 * its canonical path instead. A name public at the root and in a module (`Unknown` in `types`) is documented
 * once, under the module path, so every guide link has one target.
 */
export function entriesFromDump(dump) {
  const root = dump[PACKAGE];
  const find = (path) => (path.startsWith(`${PACKAGE}.`) ? path.split('.').slice(1).reduce((n, part) => n?.members?.[part], root) : undefined);
  const resolve = (node) => {
    let target = node;
    while (target?.kind === 'alias') target = find(target.target_path);
    return target;
  };
  const names = (node) => node.exports ?? Object.entries(node.members ?? {}).filter(([k, m]) => isPublic(k, m)).map(([k]) => k);

  const modules = [...MODULE_ORDER, ...root.exports.filter((n) => root.members[n]?.kind === 'module' && !MODULE_ORDER.includes(n))].filter((n) => root.members[n]);
  const candidates = [];
  for (const mod of [ROOT, ...modules]) {
    const node = mod === ROOT ? root : root.members[mod];
    for (const name of names(node)) {
      const target = resolve(node.members?.[name]);
      if (target?.kind === 'module') continue;
      candidates.push({ path: mod === ROOT ? name : `${mod}.${name}`, root: mod === ROOT, target });
    }
  }
  // One object reachable by two public paths: the module path wins over the root path.
  const home = new Map();
  for (const c of candidates) {
    if (!c.target) continue;
    const held = home.get(c.target.path);
    if (!held || (held.root && !c.root)) home.set(c.target.path, c);
  }
  const moved = new Map();
  const entries = [];
  for (const c of candidates) {
    const winner = c.target && home.get(c.target.path);
    if (winner && winner !== c) {
      moved.set(c.path, winner.path);
      continue;
    }
    const kind = c.target?.kind === 'class' ? 'class' : c.target?.kind === 'function' ? 'function' : 'constant';
    const members =
      kind === 'class'
        ? Object.entries(c.target.members ?? {}).filter(([k, m]) => isPublic(k, m)).map(([name, m]) => ({ name, kind: m.kind === 'function' ? 'method' : 'field' }))
        : [];
    entries.push({ path: c.path, kind, members });
  }
  return { entries, moved };
}

const kebab = (s) =>
  s.replace(/([a-z0-9])([A-Z])/g, '$1-$2').replace(/[^A-Za-z0-9]+/g, '-').replace(/^-|-$/g, '').toLowerCase();
const last = (path) => path.slice(path.lastIndexOf('.') + 1);

/**
 * Packs entries into pages, keeping their order. The cost of an entry is its own kind cost plus its members';
 * a page closes before its running total passes `threshold - pageBase`. A class dearer than a page splits at a
 * member boundary; its later parts repeat the class path and list it in `cont`. Same input, same output.
 */
export function pack(entries, dom) {
  const limit = dom.threshold - dom.pageBase;
  const { costs } = dom;
  const pages = [];
  let cur;
  const open = () => pages.push((cur = { include: [], names: [], cont: [], total: 0 }));
  const add = (page, path) => {
    const name = last(path);
    if (!page.names.includes(name)) page.names.push(name);
  };

  for (const e of entries) {
    const cost = costs[e.kind] + e.members.reduce((n, m) => n + costs[m.kind], 0);
    if (cost <= limit) {
      if (!cur || cur.total + cost > limit) open();
      cur.include.push(e.path, ...(e.members.length ? [`${e.path}.*`] : []));
      add(cur, e.path);
      cur.total += cost;
      continue;
    }
    open();
    const rest = [...e.members];
    const parts = [];
    for (let first = true; first || rest.length; first = false) {
      let total = first ? costs[e.kind] : 0;
      const take = [];
      while (rest.length && (!take.length || total + costs[rest[0].kind] <= limit)) {
        total += costs[rest[0].kind];
        take.push(rest.shift());
      }
      if (!first) open();
      cur.include.push(e.path, ...take.map((m) => `${e.path}.${m.name}`));
      if (!first) cur.cont.push(e.path);
      add(cur, e.path);
      cur.total = total;
      parts.push(cur);
    }
    for (const [i, page] of parts.entries()) page.split = { part: i + 1, of: parts.length };
  }

  const used = new Set();
  return pages.map(({ include, names, cont, split }) => {
    let slug = kebab(names[0]);
    for (let n = 2; used.has(slug); n++) slug = `${kebab(names[0])}-${n}`;
    used.add(slug);
    const label = names.length === 1 ? (split ? `${names[0]} (${split.part} of ${split.of})` : names[0]) : `${names[0]} to ${names.at(-1)}`;
    return { slug, label, include, names, ...(cont.length && { cont }) };
  });
}

const glob = (pattern, path) =>
  pattern === path || (pattern.endsWith('.*') && path.startsWith(pattern.slice(0, -1)) && !path.slice(pattern.length - 1).includes('.'));

/**
 * `locate(path)`: where a documented path lives, its group and the anchor id on that page. `path` is dotted from
 * the package root (`ocx_sdk.Ocx.invoke`). A root path that moved to a module path (`ocx_sdk.Unknown`) follows it.
 */
export function createLocate(groups, moved = new Map()) {
  return (path) => {
    const rel = path.slice(PACKAGE.length + 1);
    const head = rel.split('.', 1)[0];
    const canon = moved.has(rel) ? moved.get(rel) : moved.has(head) ? moved.get(head) + rel.slice(head.length) : rel;
    const find = (p) => {
      const own = groups.find((g) => g.include.some((pat) => glob(pat, p)));
      return own ?? (p.includes('.') ? find(p.slice(0, p.lastIndexOf('.'))) : undefined);
    };
    const group = find(canon);
    return group && { group, id: `${PACKAGE}.${canon}` };
  };
}

function load() {
  if (!existsSync(DUMP)) return { groups: [], moved: new Map() };
  const { entries, moved } = entriesFromDump(JSON.parse(readFileSync(DUMP, 'utf8')));
  const dom = JSON.parse(readFileSync(new URL('./reference-dom.json', import.meta.url), 'utf8'));
  return { groups: pack(entries, dom), moved };
}

const loaded = load();
export const GROUPS = loaded.groups;
export const locate = createLocate(GROUPS, loaded.moved);
