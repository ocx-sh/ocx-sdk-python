// Fails when a public name or member is on no built API page, a built page member is not public, or the command map lost its table. The expected set comes from the griffe
// dump gen-content.mjs wrote for the build (the same one reference-groups.mjs packs); the built pages from dist/.
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { API_BASE, DUMP, PACKAGE, entriesFromDump } from '../reference-groups.mjs';

const site = fileURLToPath(new URL('..', import.meta.url));

/** Dotted ids of every public name and public member, each under the canonical path `entriesFromDump` chose. */
export function expectedIds(dump) {
  return entriesFromDump(dump).entries.flatMap((e) => [`${PACKAGE}.${e.path}`, ...e.members.map((m) => `${PACKAGE}.${e.path}.${m.name}`)]);
}

/** Expected ids that appear on no built page. */
export const missingIds = (dump, built) => expectedIds(dump).filter((id) => !built.has(id));

/** Built ids that no public name or member accounts for. */
export const extraIds = (dump, built) => {
  const expected = new Set(expectedIds(dump));
  return [...built.keys()].filter((id) => !expected.has(id));
};

/** Problems with the built main command-map page: part 1 holds the top-level command table (a part once took its slug). */
export const commandMapGaps = (html) => (html.includes('id="top-level-commands"') ? [] : ['the command-map page lacks the "Top-level commands" table (a split part may have taken its slug)']);

/** Every `data-pydocs-path` id on the built group pages, with how many times it appears. */
export function builtIds(dist) {
  const counts = new Map();
  const dir = join(dist, API_BASE);
  for (const f of readdirSync(dir, { recursive: true, encoding: 'utf8' })) {
    if (!f.endsWith('index.html') || f.split('/').length < 2) continue;
    for (const [, id] of readFileSync(join(dir, f), 'utf8').matchAll(/data-pydocs-path="([^"]+)"/g)) {
      counts.set(id, (counts.get(id) ?? 0) + 1);
    }
  }
  return counts;
}

function main() {
  if (!existsSync(DUMP)) throw new Error(`${DUMP} is missing: \`pnpm gen\` writes it`);
  const dump = JSON.parse(readFileSync(DUMP, 'utf8'));
  const built = builtIds(join(site, 'dist'));
  const problems = [
    [`Public names and members on no built page (check site/reference-groups.mjs and starlight-pydocs)`, missingIds(dump, built)],
    [`Built page members that are not public (give the module an __all__ or hide the name)`, extraIds(dump, built)],
    [`Command map`, commandMapGaps(readFileSync(join(site, 'dist/reference/command-map/index.html'), 'utf8'))],
  ].filter(([, ids]) => ids.length);
  for (const [title, ids] of problems) console.error(`${title}:\n  ${ids.join('\n  ')}`);
  if (problems.length) process.exitCode = 1;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) main();
