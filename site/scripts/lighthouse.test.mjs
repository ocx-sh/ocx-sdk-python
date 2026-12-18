// Offline check of the budgets and page discovery: `node --test scripts/lighthouse.test.mjs` (task site:lighthouse:test).
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, relative } from 'node:path';
import { test } from 'node:test';
import { BASE, BUDGET, CATEGORIES, assertions, pages } from '../lighthouse.budgets.mjs';
import {
  ASSERT_MATRIX,
  DEFAULT_LANES,
  HEADROOM_BYTES,
  LANE_BYTES,
  REPORTS,
  cachedKey,
  judgedRun,
  laneCount,
  pageKey,
  pending,
  pool,
  runMetrics,
  storeKey,
} from './lighthouse.mjs';

// Ceilings: ocx-sh/website tests/budgets.mjs (`content` class, HTML_GZ_MAX). Lower them, never raise.
const CEILING = { htmlBytes: 14_200, scriptBytes: 11 * 1024, totalBytes: 147 * 1024, domElements: 800 };

test('budgets never exceed the website ceilings', () => {
  for (const [k, max] of Object.entries(CEILING)) assert.ok(BUDGET[k] <= max, `${k} ${BUDGET[k]} > ${max}`);
  assert.deepEqual(Object.keys(BUDGET).sort(), Object.keys(CEILING).sort());
});

test('assertions: four categories at 1 plus every budget', () => {
  const a = assertions();
  for (const c of CATEGORIES) assert.deepEqual(a[`categories:${c}`], ['error', { minScore: 1 }]);
  assert.equal(a['dom-size'][1].maxNumericValue, BUDGET.domElements);
  assert.equal(a['total-byte-weight'][1].maxNumericValue, BUDGET.totalBytes);
  assert.equal(a['resource-summary:script:size'][1].maxNumericValue, BUDGET.scriptBytes);
  assert.equal(a['resource-summary:document:size'][1].maxNumericValue, BUDGET.htmlBytes);
  assert.deepEqual(ASSERT_MATRIX[0].assertions, a);
});

test('pages: every built HTML file, under the base path, sorted', () => {
  const dist = mkdtempSync(join(tmpdir(), 'lh-'));
  for (const f of ['index.html', '404.html', 'guide/quickstart/index.html', 'pagefind/pagefind.js']) {
    mkdirSync(join(dist, f, '..'), { recursive: true });
    writeFileSync(join(dist, f), '');
  }
  assert.deepEqual(pages(dist), [`${BASE}`, `${BASE}404.html`, `${BASE}guide/quickstart/`].sort());
  assert.throws(() => pages(join(dist, 'nope')), /missing dist/);
});

test('reports land under target/reports, which CI uploads', () => {
  const repo = join(import.meta.dirname, '..', '..');
  assert.equal(relative(repo, REPORTS), join('target', 'reports', 'lighthouse'));
});

// Ported from ocx-sh/website scripts/lighthouse.test.ts (vitest there, node:test here).
const root = mkdtempSync(join(tmpdir(), 'lh-key-'));
const put = (path, body) => {
  mkdirSync(dirname(join(root, path)), { recursive: true });
  writeFileSync(join(root, path), body);
};
put(
  'docs/p/index.html',
  '<link rel="stylesheet" href="/docs/_astro/a.css"><script type="module" src="/docs/_astro/m.js"></script>' +
    '<img src="../img.png" width="1" height="1"><a href="/docs/404.html">404</a><a href="/docs/q/">q</a>',
);
put('docs/_astro/a.css', '@font-face{src:url(./f.woff2)}');
put('docs/_astro/f.woff2', 'font');
put('docs/_astro/m.js', 'import"./c.js";const u=`/docs/_astro/lazy.js`;');
put('docs/_astro/c.js', 'chunk');
put('docs/_astro/lazy.js', 'lazy');
put('docs/img.png', 'png');
put('docs/404.html', 'other page');
put('docs/q/index.html', 'other page');
put('docs/_astro/unrelated.css', 'x{}');
const key = () => pageKey(root, '/docs/p/', 'salt');

test('pageKey changes when a file the page pulls in changes', () => {
  for (const path of ['docs/_astro/f.woff2', 'docs/_astro/c.js', 'docs/_astro/lazy.js', 'docs/img.png', 'docs/_astro/a.css']) {
    const was = key();
    put(path, `changed ${path} @font-face{src:url(./f.woff2)}`);
    assert.notEqual(key(), was, path);
  }
});

test('pageKey ignores files the page does not reference, other pages included', () => {
  const was = key();
  for (const path of ['docs/_astro/unrelated.css', 'docs/404.html', 'docs/q/index.html']) put(path, 'changed');
  assert.equal(key(), was);
});

test('pageKey changes with the salt and with the page itself', () => {
  const was = key();
  assert.notEqual(pageKey(root, '/docs/p/', 'other'), was);
  put('docs/p/index.html', 'changed');
  assert.notEqual(key(), was);
});

test('pageKey under a base path maps served paths onto the directory', () => {
  const base = '/b/';
  put('x/index.html', '<link href="/b/_astro/s.css"><link href="/other/o.css">');
  put('_astro/s.css', 'a{}');
  const k = () => pageKey(root, '/b/x/', 'salt', base);
  const was = k();
  put('_astro/s.css', 'b{}');
  assert.notEqual(k(), was);
});

test('pool runs every item once on at most n lanes, results in item order', async () => {
  let running = 0;
  let peak = 0;
  const lanes = new Set();
  const items = Array.from({ length: 10 }, (_, i) => i);
  const out = await pool(items, 3, async (item, lane) => {
    lanes.add(lane);
    peak = Math.max(peak, ++running);
    await new Promise((r) => setTimeout(r, (item % 3) * 5));
    running--;
    return item * 2;
  });
  assert.deepEqual(out, items.map((i) => i * 2));
  assert.equal(peak, 3);
  assert.deepEqual([...lanes].sort(), [0, 1, 2]);
});

test('pool starts no more lanes than items', async () => {
  const lanes = new Set();
  await pool(['a'], 4, (_, lane) => Promise.resolve(lanes.add(lane)));
  assert.deepEqual([...lanes], [0]);
});

test('laneCount: request, default, memory clamp, starved host', () => {
  const room = (lanes) => HEADROOM_BYTES + lanes * LANE_BYTES;
  assert.equal(laneCount(5, room(8)), 5);
  assert.equal(laneCount(NaN, room(8)), DEFAULT_LANES);
  assert.equal(laneCount(5, room(2) + 1), 2);
  assert.equal(laneCount(5, 0), 1);
});

const metrics = (score) => ({ score, fcp: 800, lcp: 1000, tbt: 50, cls: 0.01, si: 900 });
const pass = () => ({ failures: [], metrics: metrics(1) });
const fail = (...failures) => ({ failures, metrics: metrics(0.99) });

test('runMetrics reads the score and the five audits, rounded', () => {
  const num = (numericValue) => ({ numericValue });
  assert.deepEqual(
    runMetrics({
      categories: { performance: { score: 0.994 } },
      audits: {
        'first-contentful-paint': num(812.4),
        'largest-contentful-paint': num(1500.6),
        'total-blocking-time': num(0),
        'cumulative-layout-shift': num(0.01234),
        'speed-index': num(900),
      },
    }),
    { score: 0.99, fcp: 812, lcp: 1501, tbt: 0, cls: 0.012, si: 900 },
  );
  assert.equal(runMetrics({}).lcp, undefined);
});

test('judgedRun: the median run once retries ran, else the last run (crash included)', () => {
  const runs = [fail('a', 'b'), pass(), fail('a')];
  assert.equal(judgedRun({ path: '/', ms: 0, runs, median: 2 }), runs[2]);
  assert.equal(judgedRun({ path: '/', ms: 0, runs: [runs[0]] }), runs[0]);
  const crash = { failures: ['lighthouse error: boom'] };
  assert.equal(judgedRun({ path: '/', ms: 0, runs: [runs[0], crash] }), crash);
  assert.deepEqual(judgedRun({ path: '/', ms: 0, runs: [] }).failures, ['no run']);
});

test('cache: read, write, and pending skips only a recorded green key', () => {
  const dir = mkdtempSync(join(tmpdir(), 'lh-cache-'));
  const keys = new Map([['/a/', 'k1'], ['/b/', 'k2']]);
  assert.equal(cachedKey(dir, '/a/'), undefined);
  assert.deepEqual(pending(['/a/', '/b/'], keys, dir, false), ['/a/', '/b/']);
  storeKey(dir, '/a/', 'k1');
  assert.equal(cachedKey(dir, '/a/'), 'k1');
  assert.deepEqual(pending(['/a/', '/b/'], keys, dir, false), ['/b/']);
  assert.deepEqual(pending(['/a/', '/b/'], keys, dir, true), ['/a/', '/b/'], 'LH_NO_CACHE audits everything');
  keys.set('/a/', 'k1-changed');
  assert.deepEqual(pending(['/a/'], keys, dir, false), ['/a/'], 'a changed key audits again');
  rmSync(dir, { recursive: true });
});
