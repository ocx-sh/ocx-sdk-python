#!/usr/bin/env node
/**
 * `task site:lighthouse`: builds the site, serves it with `astro preview` under its base path and
 * audits every built HTML page with Lighthouse (mobile) through lhci's assertion engine: all four
 * categories at 1 plus the budgets in ../lighthouse.budgets.mjs. Lanes and the
 * result cache are ported from ocx-sh/website `scripts/lighthouse.mjs` at commit 04f8fd6; the summary
 * comment, `--dev`, `--changed` and the example staging are left out (this site has no PR comment).
 *
 * - Lanes: `LH_SHARDS` forked processes (default `DEFAULT_LANES`, fewer when `MemAvailable` is short),
 *   each driving ONE long-lived Chrome through the Lighthouse Node API. Audits run one at a time
 *   per browser (a fresh tab each); one static server (`astro preview`) serves every lane.
 * - Median of `RETRY_RUNS` (this site's rule, not upstream's best-of): pass 1 audits every URL once
 *   across all lanes; a first run that passes settles the URL. The URLs that failed are re-audited
 *   afterwards on ONE lane (the others are shut down, so the retries run on a quiet machine; all
 *   lanes when more than `MANY_FAILED` failed) until `RETRY_RUNS` runs exist, and the URL is judged on
 *   the median of them (lhci's `computeRepresentativeRuns`).
 * - Cache: a URL whose key (`pageKey`: its HTML, every local file it pulls in, the tool versions,
 *   budgets and assertion matrix, this script and the preset) matches a previous GREEN result is
 *   skipped. A key is written the moment its URL passes (pass 1 or a retry), so a killed run keeps
 *   its greens; a failing URL is never stored. `LH_NO_CACHE=1` audits everything.
 *   Store: `site/.tmp/lhci-cache/<preset>/` (git-ignored by `site/.gitignore`).
 * - Output: one `<page>-<run>.report.json` per run in `target/reports/lighthouse/` (which the CI docs
 *   job uploads); only audited pages leave reports.
 *
 * Flags: `--no-build` reuse site/dist; `--list` print the pages and exit (no browser, no server);
 * `--only=<regex>` audit just the matching URL paths (a partial run for iterating; CI runs them all);
 * `--lane` is the internal child mode.
 * Env: `LH_SHARDS` lanes; `LH_NO_CACHE=1` skip the cache; `LH_HTML=1` adds HTML reports;
 * `CHROME_PATH` overrides Playwright's Chromium.
 */
import { fork, spawn, spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, rmSync, statSync, writeFileSync } from 'node:fs';
import Module, { createRequire } from 'node:module';
import { freemem } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { BASE, DIST, assertions, pages } from '../lighthouse.budgets.mjs';

/**
 * @typedef {{ auditId: string, auditProperty?: string, name: string, operator: string,
 *   expected: number, actual: number, values: number[], passed: boolean }} AssertionResult
 * @typedef {{ score?: number | undefined, fcp?: number | undefined, lcp?: number | undefined, tbt?: number | undefined,
 *   cls?: number | undefined, si?: number | undefined }} Metrics
 * @typedef {{ failures: string[], metrics?: Metrics }} Run one audit: its failed assertions (none = passed)
 * @typedef {{ path: string, ms: number, runs: Run[], median?: number }} Result every audit of one URL,
 *   in order; `median` indexes the run that judges it once retries ran
 */

const require = createRequire(import.meta.url);
/** `require` for modules without types; the caller casts the result. */
const load = /** @type {(id: string) => unknown} */ (require);
const SELF = fileURLToPath(import.meta.url);
const SITE = join(dirname(SELF), '..');
const PORT = 4331;
const GB = 1024 ** 3;
const PROFILES = join(SITE, '.tmp/lhci-profiles');
/** Report directory: under target/reports, which the CI docs job uploads. */
export const REPORTS = join(SITE, '..', 'target', 'reports', 'lighthouse');
export const ASSERT_MATRIX = [{ matchingUrlPattern: '.*', assertions: assertions() }];

/** Runs a failing URL gets in total; it is judged on the median of them. */
export const RETRY_RUNS = 3;
/** Lanes when `LH_SHARDS` is unset. */
export const DEFAULT_LANES = 3;
/** Memory one lane (Chrome + Lighthouse process) may take (measured 1.6-1.7 GB), and the headroom left untouched. */
export const LANE_BYTES = 2 * GB;
export const HEADROOM_BYTES = 3 * GB;
/** First-pass failures above which the retries use every lane: a regression, not noise. */
export const MANY_FAILED = 10;

/**
 * Lanes to start: the request, clamped so each gets `LANE_BYTES` above `HEADROOM_BYTES`; at least 1.
 * @param {number} requested
 * @param {number} availableBytes
 */
export function laneCount(requested, availableBytes) {
  const fit = Math.floor((availableBytes - HEADROOM_BYTES) / LANE_BYTES);
  return Math.max(1, Math.min(Math.floor(requested) || DEFAULT_LANES, fit));
}

/** `MemAvailable` (free + reclaimable cache); `os.freemem()` off Linux. */
function availableBytes() {
  try {
    const kb = /MemAvailable:\s+(\d+)/.exec(readFileSync('/proc/meminfo', 'utf8'))?.[1];
    if (kb) return Number(kb) * 1024;
  } catch {
    // not Linux
  }
  return freemem();
}

/**
 * Runs `fn` over `items` on `n` lanes: each lane takes the next item when its last one is done.
 * @template T, R
 * @param {T[]} items
 * @param {number} n
 * @param {(item: T, lane: number) => Promise<R>} fn
 * @returns {Promise<R[]>} results in item order
 */
export async function pool(items, n, fn) {
  /** @type {R[]} */
  const out = [];
  let next = 0;
  const lane = async (/** @type {number} */ i) => {
    while (next < items.length) {
      const at = next++;
      out[at] = await fn(/** @type {T} */ (items[at]), i);
    }
  };
  await Promise.all(Array.from({ length: Math.max(1, Math.min(n, items.length)) }, (_, i) => lane(i)));
  return out;
}

/**
 * Metrics of one report: performance score and the five numbers the score is made of.
 * @param {{ categories?: Record<string, { score?: number | null }>, audits?: Record<string, { numericValue?: number }> }} lhr
 * @returns {Metrics}
 */
export function runMetrics(lhr) {
  const num = (/** @type {string} */ id) => lhr.audits?.[id]?.numericValue;
  const round = (/** @type {number | undefined} */ v, /** @type {number} */ digits) =>
    v === undefined ? undefined : Number(v.toFixed(digits));
  return {
    score: round(lhr.categories?.performance?.score ?? undefined, 2),
    fcp: round(num('first-contentful-paint'), 0),
    lcp: round(num('largest-contentful-paint'), 0),
    tbt: round(num('total-blocking-time'), 0),
    cls: round(num('cumulative-layout-shift'), 3),
    si: round(num('speed-index'), 0),
  };
}

/**
 * The run that judges a URL: the median run once the retries ran (`median`), else the last run (the
 * only one, or the crash that ended the retries).
 * @param {Result} r
 * @returns {Run}
 */
export function judgedRun(r) {
  return r.runs[r.median ?? r.runs.length - 1] ?? { failures: ['no run'] };
}

/** @param {Result} r */
const failedOf = (r) => judgedRun(r).failures.length > 0;

/** Served path → file under `root` (`/docs/x/` → `docs/x/index.html`); `base` is the mount prefix. */
const fileOf = (/** @type {string} */ root, /** @type {string} */ path, base = '/') => {
  const rel = path.slice(base.length - 1);
  return join(root, rel.endsWith('/') ? `${rel}index.html` : rel);
};

// ponytail: a textual scan, not a parser. Catches quoted, url() and import paths with an
// extension; misses paths built at runtime (Pagefind's `${base}pagefind.js`, loaded only on
// interaction, which Lighthouse never does). Add a manifest walk if a gated page ever needs one.
const REF = /["'`(=\s,]((?:\.{1,2})?\/[\w\-./@~%+]+\.\w+)/g;
const FOLLOW = /\.(?:css|m?js)$/;

/**
 * Cache key of one page: `salt`, its HTML, and every local file it references, transitively
 * through CSS and JS (other pages excluded).
 * @param {string} root directory served at `base`
 * @param {string} path page path, e.g. `/docs/components/tabs/`
 * @param {string} salt see `salt()`
 * @param {string} [base] mount prefix of `root` in served paths; a reference outside it is not local
 */
export function pageKey(root, path, salt, base = '/') {
  const hash = createHash('sha256').update(salt);
  const queue = [path];
  const seen = new Set(queue);
  for (const p of queue) {
    const bytes = readFileSync(fileOf(root, p, base));
    hash.update(`\0${p}\0`).update(bytes);
    if (p !== path && !FOLLOW.test(p)) continue;
    for (const [, ref = ''] of bytes.toString('utf8').matchAll(REF)) {
      const url = new URL(ref, `http://x${p}`);
      const dep = decodeURIComponent(url.pathname);
      if (url.origin !== 'http://x' || !dep.startsWith(base) || dep.endsWith('.html') || seen.has(dep)) continue;
      seen.add(dep);
      if (statSync(fileOf(root, dep, base), { throwIfNoEntry: false })?.isFile()) queue.push(dep);
    }
  }
  return hash.digest('hex');
}

/**
 * Everything besides the page that decides a result: tool versions, budgets and assertion matrix,
 * this runner, the preset and the browser build.
 * @param {string} preset
 * @param {string} chromePath
 */
function salt(preset, chromePath) {
  const hash = createHash('sha256');
  for (const f of [
    'node_modules/lighthouse/package.json',
    'node_modules/@lhci/cli/package.json',
    'lighthouse.budgets.mjs',
    'scripts/lighthouse.mjs',
  ])
    hash.update(readFileSync(join(SITE, f)));
  return hash.update(`\0${preset}\0${chromePath}\0${JSON.stringify(ASSERT_MATRIX)}`).digest('hex');
}

const slug = (/** @type {string} */ path) => path.replace(/^\/|\/$/g, '').replace(/[^\w.-]+/g, '_') || 'index';

/**
 * The key recorded green for `path`, or undefined.
 * @param {string} dir
 * @param {string} path
 */
export function cachedKey(dir, path) {
  try {
    return readFileSync(join(dir, `${slug(path)}.key`), 'utf8');
  } catch {
    return undefined;
  }
}

/**
 * Records `key` as green for `path`; call it for a pass only.
 * @param {string} dir
 * @param {string} path
 * @param {string} key
 */
export function storeKey(dir, path, key) {
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, `${slug(path)}.key`), key);
}

/**
 * The URLs to audit: all with `noCache`, else those whose key is not recorded green.
 * @param {string[]} urls
 * @param {Map<string, string>} keys
 * @param {string} dir
 * @param {boolean} noCache
 */
export function pending(urls, keys, dir, noCache) {
  return noCache ? urls : urls.filter((u) => cachedKey(dir, u) !== keys.get(u));
}

async function waitFor(url) {
  for (let i = 0; i < 100; i++) {
    try {
      if ((await fetch(url)).ok) return;
    } catch {
      // not up yet
    }
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`preview did not come up at ${url}`);
}

async function main() {
  const t0 = Date.now();
  const args = process.argv.slice(2);
  if (!args.includes('--no-build') && !args.includes('--list')) {
    const build = spawnSync('pnpm', ['build'], { cwd: SITE, stdio: 'inherit' });
    if (build.status !== 0) throw new Error('site build failed');
  }
  const only = args.find((a) => a.startsWith('--only='))?.slice(7);
  const list = pages().filter((path) => !only || new RegExp(only).test(path));
  if (args.includes('--list')) return console.log(list.join('\n'));

  const preset = 'mobile';
  const chromePath = process.env.CHROME_PATH || (await import('playwright-core')).chromium.executablePath();
  const key = salt(preset, chromePath);
  const cacheDir = join(SITE, '.tmp/lhci-cache', preset);
  const keys = new Map(list.map((u) => [u, pageKey(DIST, u, key, BASE)]));
  const todo = pending(list, keys, cacheDir, process.env.LH_NO_CACHE === '1');
  rmSync(REPORTS, { recursive: true, force: true });
  mkdirSync(REPORTS, { recursive: true });

  const n = Math.min(laneCount(Number(process.env.LH_SHARDS), availableBytes()), todo.length);
  console.log(`lighthouse (${preset}): ${list.length - todo.length} cached green, ${todo.length} to audit on ${n} lane(s)`);
  /** @type {Result[]} */
  let results = [];
  const keep = (/** @type {string} */ path) => storeKey(cacheDir, path, keys.get(path) ?? '');
  if (todo.length) results = await audit(todo, n, preset, chromePath, keep);

  const failed = results.filter(failedOf);
  const cached = list.length - todo.length;
  const runs = results.reduce((s, r) => s + r.runs.length, 0);
  console.log(
    `\nlighthouse: ${list.length} page(s): ${results.length - failed.length} passed, ${cached} passed (cached), ${failed.length} failed; ` +
      `audited ${results.length} (${runs} run(s)) on ${n} lane(s), ${cached} from the cache, in ${((Date.now() - t0) / 1000).toFixed(0)} s`,
  );
  if (!failed.length) return;
  console.error(`\n${failed.length} URL(s) failed (median of ${RETRY_RUNS} runs; the median run shown):`);
  for (const r of failed)
    console.error(
      `  ${r.path} ${JSON.stringify(judgedRun(r).metrics ?? {})}\n${judgedRun(r)
        .failures.map((f) => `    ${f}`)
        .join('\n')}`,
    );
  process.exitCode = 1;
}

/**
 * Pass 1: one run per URL on `n` lanes. Pass 2: the URLs that failed, on a single lane (all `n` when
 * more than `MANY_FAILED` failed) with the remaining runs; the other lanes are shut down first.
 * @param {string[]} todo
 * @param {number} n
 * @param {string} preset
 * @param {string} chromePath
 * @param {(path: string) => void} keep called the moment a URL passes, in either pass
 * @returns {Promise<Result[]>}
 */
async function audit(todo, n, preset, chromePath, keep) {
  // astro's own entry under this node, so `preview.kill()` reaches the server. `--ignore-lock` keeps it in
  // the foreground: without it astro detaches the server when it detects an agent, and the orphan keeps the port.
  const astro = join(dirname(require.resolve('astro/package.json')), 'bin/astro.mjs');
  const preview = spawn(process.execPath, [astro, 'preview', '--ignore-lock', '--host', '127.0.0.1', '--port', String(PORT)], {
    cwd: SITE,
    stdio: 'ignore',
  });
  rmSync(PROFILES, { recursive: true, force: true }); // left by a killed run
  /** @type {import('node:child_process').ChildProcess[]} */
  let children = [];

  /**
   * `runs` audits of `path` on one lane (one, when `from` is 1); report files number from `from`.
   * @param {import('node:child_process').ChildProcess} child
   * @param {string} path
   * @param {number} runs
   * @param {number} from
   * @returns {Promise<Result>}
   */
  const runOn = (child, path, runs, from) =>
    new Promise((resolve) => {
      /** @type {(failure: string) => void} */
      const fail = (failure) => resolve({ path, ms: 0, runs: [{ failures: [failure] }] });
      if (!child.connected) return fail('lane is gone');
      const onExit = (/** @type {number | null} */ code) => fail(`lane exited (${code}) mid-audit`);
      child.once('exit', onExit);
      child.once('message', (m) => {
        child.off('exit', onExit);
        resolve(/** @type {Result} */ (m));
      });
      child.send({ url: `http://127.0.0.1:${PORT}${path}`, path, runs, from });
    });
  const secs = (/** @type {Result} */ r) => `${(r.ms / 1000).toFixed(1)} s`;

  try {
    await waitFor(`http://127.0.0.1:${PORT}${BASE}`);
    children = Array.from({ length: n }, (_, i) =>
      fork(SELF, ['--lane'], {
        env: { ...process.env, LH_PRESET: preset, LH_CHROME: chromePath, LH_LANE: String(i) },
      }),
    );
    const first = await pool(todo, n, async (path, i) => {
      const r = await runOn(/** @type {import('node:child_process').ChildProcess} */ (children[i]), path, 1, 1);
      const why = failedOf(r) ? `; run 1 failed: ${judgedRun(r).failures.join('; ')}` : '';
      console.log(`${failedOf(r) ? 'retry' : 'pass'} ${path} (${secs(r)}${why})`);
      if (!failedOf(r)) keep(path);
      return r;
    });

    const failedFirst = first.filter(failedOf);
    // ponytail: serial retry pass; per-URL CPU pinning if contention still shows. Above MANY_FAILED it is a
    // regression, not noise, so every lane retries or the job crawls.
    const width = RETRY_RUNS < 2 ? 0 : failedFirst.length > MANY_FAILED ? n : 1;
    const live = children.filter((c) => c.connected);
    const use = live.slice(0, width);
    for (const c of live.slice(width)) c.disconnect();
    const pairs = await pool(use.length ? failedFirst : [], use.length, async (r, i) => {
      const lane = /** @type {import('node:child_process').ChildProcess} */ (use[i]);
      const more = await runOn(lane, r.path, RETRY_RUNS - 1, r.runs.length + 1);
      /** @type {Result} */
      const all = { path: r.path, ms: r.ms + more.ms, runs: [...r.runs, ...more.runs], ...(more.median === undefined ? {} : { median: more.median }) };
      console.log(`${failedOf(all) ? 'FAIL' : 'pass'} ${r.path} (${all.runs.length} runs, ${secs(all)})`);
      if (!failedOf(all)) keep(r.path);
      return /** @type {[string, Result]} */ ([r.path, all]);
    });
    const retried = new Map(pairs);
    return first.map((r) => retried.get(r.path) ?? r);
  } finally {
    for (const c of children) if (c.connected) c.disconnect();
    preview.kill();
  }
}

/** Child: one Chrome for the lane's lifetime; audits the URLs the parent sends, one at a time. */
async function lane() {
  // chrome-launcher's WSL branch hands this Linux Chrome a Windows profile path (a literal
  // `\\wsl.localhost\…\AppData\…` directory in the cwd) and drops `--disable-setuid-sandbox`.
  // Chrome here is Linux: pin its `is-wsl` to false before chrome-launcher loads it.
  const isWsl = createRequire(require.resolve('chrome-launcher')).resolve('is-wsl');
  require.cache[isWsl] = Object.assign(new Module(isWsl), { filename: isWsl, loaded: true, exports: false });
  const { default: lighthouse } = await import('lighthouse');
  const { launch } = await import('chrome-launcher');
  const html = process.env.LH_HTML === '1';
  const lhciUtils = require.resolve('@lhci/utils/src/assertions.js', {
    paths: [require.resolve('@lhci/cli/package.json')],
  });
  const { getAllAssertionResults } =
    /** @type {{ getAllAssertionResults: (o: object, lhrs: object[]) => AssertionResult[] }} */ (load(lhciUtils));
  const { computeRepresentativeRuns } =
    /** @type {{ computeRepresentativeRuns: (runs: object[][][]) => object[] }} */ (
      load(lhciUtils.replace('assertions.js', 'representative-runs.js'))
    );
  // One profile per lane for the browser's lifetime, removed on every way out.
  const profile = join(PROFILES, process.env.LH_LANE ?? String(process.pid));
  const fresh = () => rmSync(profile, { recursive: true, force: true, maxRetries: 5 });
  const start = () => {
    fresh();
    mkdirSync(profile, { recursive: true });
    return launch({
      chromePath: process.env.LH_CHROME,
      chromeFlags: ['--headless=new', '--no-sandbox'],
      userDataDir: profile,
      handleSIGINT: false,
    });
  };
  let chrome = await start();
  const stop = () => {
    chrome.kill();
    fresh();
  };
  // Parent gone: nothing else holds the lane open once Chrome is down.
  process.on('disconnect', stop);
  for (const signal of /** @type {const} */ (['SIGINT', 'SIGTERM'])) {
    process.once(signal, () => {
      stop();
      process.kill(process.pid, signal);
    });
  }

  /** One audit; a crashed browser is replaced, like lhci's three attempts per run. */
  const once = async (/** @type {string} */ url) => {
    for (let attempt = 1; ; attempt++) {
      try {
        const result = await lighthouse(url, {
          port: chrome.port,
          output: html ? 'html' : 'json',
          logLevel: 'error',
          disableFullPageScreenshot: true,
        });
        if (!result) throw new Error('Lighthouse returned no result');
        return result;
      } catch (err) {
        if (attempt === 3) throw err;
        chrome.kill();
        chrome = await start();
      }
    }
  };
  const judge = (/** @type {object} */ lhr) => getAllAssertionResults({ assertMatrix: ASSERT_MATRIX }, [lhr]);

  const describe = (/** @type {AssertionResult[]} */ failed) =>
    failed.map(
      (a) =>
        `${a.auditProperty ? `${a.auditId}:${a.auditProperty}` : a.auditId} ${a.name} ${a.actual} (want ${a.operator} ${a.expected})`,
    );

  process.on('message', (m) => {
    const { url, path, runs, from } = /** @type {{ url: string, path: string, runs: number, from: number }} */ (m);
    const t0 = Date.now();
    /** @type {Run[]} */
    const done = [];
    /** @type {number | undefined} */
    let median;
    const audit = async () => {
      for (let i = 0; i < runs; i++) {
        const r = await once(url);
        const failures = describe(judge(r.lhr));
        done.push({ failures, metrics: runMetrics(/** @type {Parameters<typeof runMetrics>[0]} */ (r.lhr)) });
        const name = join(REPORTS, `${slug(path)}-${from + i}.report`);
        writeFileSync(`${name}.json`, JSON.stringify(r.lhr));
        if (html) writeFileSync(`${name}.html`, String(r.report));
        if (from + i === 1 && !failures.length) return;
      }
      if (from === 1) return;
      // Retries: the median of every run so far; the first run sits in the report file the first lane wrote.
      const lhrs = Array.from({ length: from + runs - 1 }, (_, k) =>
        JSON.parse(readFileSync(join(REPORTS, `${slug(path)}-${k + 1}.report.json`), 'utf8')),
      );
      const [rep] = computeRepresentativeRuns([lhrs.map((l) => [l, l])]);
      median = lhrs.indexOf(rep);
    };
    audit().then(
      () => process.send?.({ path, ms: Date.now() - t0, runs: done, median }),
      (/** @type {unknown} */ err) =>
        process.send?.({
          path,
          ms: Date.now() - t0,
          runs: [...done, { failures: [`lighthouse error: ${String(err)}`] }],
        }),
    );
  });
}

if (process.argv[1] === SELF) {
  const isLane = process.argv.includes('--lane');
  (isLane ? lane() : main()).catch((/** @type {unknown} */ err) => {
    console.error(`lighthouse: FAILED - ${err instanceof Error ? (err.stack ?? err.message) : String(err)}`);
    process.exitCode = 1;
    // A lane's IPC channel keeps it alive; drop it so the lane ends and the parent sees it gone.
    if (isLane) process.disconnect?.();
  });
}
