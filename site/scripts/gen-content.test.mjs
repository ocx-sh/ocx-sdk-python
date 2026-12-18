import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join, relative } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { SIDEBAR } from '../sidebar.mjs';
import { convert, prepare } from './gen-content.mjs';

const docs = fileURLToPath(new URL('../../docs/', import.meta.url));

// The IA plan of .agents/discovery/docs-plan.md, "IA plan for the sidebar".
const IA_SLUGS = [
  'guide/quickstart', 'guide/provide-ocx',
  'guide/projects', 'guide/run-pinned-tools', 'guide/project-environment', 'guide/pytest-fixture',
  'guide/cross-platform', 'guide/from-subprocess', 'guide/publish-a-package',
  'guide/handle-errors', 'guide/retry-calls', 'guide/session-config', 'guide/async-and-cancel', 'guide/troubleshooting',
  'guide/reproducible-ci', 'guide/hermetic-ci', 'guide/mirror-and-offline', 'guide/check-ocx-version',
  'guide/concepts/why-a-wrapper', 'guide/concepts/concurrency', 'guide/concepts/security',
  'reference/api', 'reference/command-map', 'reference/environment', 'reference/exit-codes',
  'contributing', 'contributing/setup', 'contributing/docs', 'contributing/generated-layer', 'contributing/releasing',
  'changelog',
];

const slugs = (items) => items.flatMap((i) => (typeof i === 'string' ? [i] : i.items ? slugs(i.items) : []));

const page = (src) => convert(prepare('guide/x.md', src)[0], prepare('guide/x.md', src), new Map()).text;

test('sidebar: slug set equals the IA plan, in two levels at most', () => {
  assert.deepEqual([...slugs(SIDEBAR)].sort(), [...IA_SLUGS].sort());
  const depth = (items) => 1 + Math.max(0, ...items.filter((i) => i.items).map((i) => depth(i.items)));
  assert.ok(depth(SIDEBAR) <= 3, 'groups nest at most one sub-group deep');
});

test('sidebar: every slug is a page under docs/', () => {
  const missing = IA_SLUGS.filter((s) => !existsSync(join(docs, `${s}.md`)) && !existsSync(join(docs, s, 'index.md')));
  assert.deepEqual(missing, []);
});

test('markers: output, doc, doc-norun comments go; the # doc: line stays', () => {
  const out = page(
    [
      '# T',
      '',
      '<!-- doc: quickstart -->',
      '```python-run',
      '# doc: quickstart',
      'print(1)',
      '```',
      '<!-- output: quickstart -->',
      '```text',
      '1',
      '```',
      '<!-- doc-norun: needs network -->',
      '```bash-norun',
      'curl x',
      '```',
      '<!-- /doc-norun -->',
      '',
    ].join('\n'),
  );
  assert.ok(!/<!-- /.test(out), out);
  assert.ok(out.includes('# doc: quickstart'));
  assert.ok(out.includes('```text title="Output"\n1\n```'));
  assert.ok(out.includes('```bash-norun\ncurl x\n```'));
});

test('markers: a text fence without an output marker keeps its bare fence', () => {
  assert.ok(page('# T\n\n```text\nplain\n```\n').includes('```text\nplain\n```'));
});

test('declaration lines are stripped', () => {
  const out = page('<!-- doc_type: how-to -->\n<!-- doc_tier: everyday -->\n# T\n\nBody.\n');
  assert.ok(!out.includes('doc_type') && !out.includes('doc_tier'));
  assert.ok(out.startsWith('---\ntitle: "T"\n---'));
});

test('the API index splits into parts of at most 90 rows, every group on exactly one part', () => {
  const groups = Array.from({ length: 200 }, (_, i) => ({ label: `G${i}`, slug: `g${i}`, names: [`G${i}`] }));
  const parts = prepare('reference/api.md', '# API\n\nFraming.\n\n<!-- api-index -->\n', groups);
  assert.equal(parts.length, 3);
  const rows = parts.map((p) => p.body.split('\n').filter((l) => l.startsWith('- [')));
  assert.ok(rows.every((r) => r.length <= 90));
  assert.deepEqual(rows.flat(), groups.map((g) => `- [${g.label}](${g.slug}/)`));
  assert.deepEqual(parts.map((p) => p.rel), ['reference/api.md', 'reference/api/pages-2.md', 'reference/api/pages-3.md']);
});

const mdFiles = (dir) =>
  readdirSync(dir, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? mdFiles(join(dir, e.name)) : e.name.endsWith('.md') ? [join(dir, e.name)] : []));

test('generated parts: every output page has its own URL and no back link leaves the site base', () => {
  const groups = Array.from({ length: 200 }, (_, i) => ({ label: `G${i}`, slug: `g${i}`, names: [`N${i}`] }));
  const urls = new Map();
  for (const abs of mdFiles(docs)) {
    const rel = relative(docs, abs).split('\\').join('/');
    const parts = prepare(rel, readFileSync(abs, 'utf8'), groups);
    for (const part of parts) {
      const url = part.rel.replace(/(^|\/)index\.md$/, '$1').replace(/\.md$/, '/');
      assert.ok(!urls.has(url), `${part.rel} and ${urls.get(url)} both build /${url}`);
      urls.set(url, part.rel);
      if (parts.length > 1) assert.ok(!/\]\(\/[#)]/.test(convert(part, parts, new Map()).text), `${part.rel} links to the site root`);
    }
  }
  assert.ok(urls.has('reference/command-map/') && urls.has('reference/api/pages-2/'));
});
