// The Python SDK section of ocx.sh, mounted at /integrations/python/ (a claim in the theme's nav.json).
import starlight from '@astrojs/starlight';
import ocxTheme from '@ocx-sh/theme/starlight';
import { defineConfig } from 'astro/config';
import starlightPydocs, { createPydocsSidebarGroup } from 'starlight-pydocs';
import ocxGroupTitles from './plugins/group-titles.mjs';
import { API_BASE, GROUPS, PACKAGE } from './reference-groups.mjs';
import { SIDEBAR } from './sidebar.mjs';

if (!GROUPS.length) throw new Error('no API groups: run `pnpm gen` first, it writes the griffe dump reference-groups.mjs packs');

const HIDDEN = createPydocsSidebarGroup();

export default defineConfig({
  base: '/integrations/python/',
  // Starlight reads it before plugins run, so the theme checks it rather than sets it.
  trailingSlash: 'always',
  devToolbar: { enabled: false },
  integrations: [
    starlight({
      title: 'ocx-sdk',
      customCss: ['./src/styles/site.css'],
      description: 'Python SDK for OCX.',
      social: [{ icon: 'github', label: 'GitHub', href: 'https://github.com/ocx-sh/ocx-sdk-python' }],
      editLink: { baseUrl: 'https://github.com/ocx-sh/ocx-sdk-python/edit/main/docs/' },
      // Fence languages carry the docs tier suffix (python-run, python-norun, bash-norun); Shiki knows none of them.
      expressiveCode: { shiki: { langAlias: { 'python-run': 'python', 'python-norun': 'python', 'bash-norun': 'bash' } } },
      plugins: [
        ocxTheme(),
        ocxGroupTitles(),
        starlightPydocs({
          packages: GROUPS.map((g) => ({
            name: PACKAGE,
            search: ['../src'],
            docstringStyle: 'google',
            // Inherited members repeat on every subclass; the base class page documents them once.
            filters: { inherited: false },
            base: `${API_BASE}/${g.slug}`,
            members: { include: g.include.map((p) => `${PACKAGE}.${p}`) },
            // Not in the sidebar (no placeholder): the API index lists the groups; prev/next walk them.
            sidebar: { label: g.label, group: HIDDEN },
            sourceLink: { host: 'github', repo: 'ocx-sh/ocx-sdk-python', root: '..' },
          })),
          // Pinned: no dump is committed, uvx fetches this griffe at build time.
          runner: { command: ['uvx', '--from', 'griffe==2.3.0', 'griffe'] },
          // One entry per group page: a per-page symbol index, inventory and llms.txt would only repeat
          // (and the symbol search inlines its index into every group's first page).
          symbolSearch: false,
          publishInventory: false,
          llmsTxt: false,
          components: { ModuleDoc: './components/ModuleDoc.astro', Signature: './components/Signature.astro', ClassDoc: './components/ClassDoc.astro' },
        }),
      ],
      sidebar: SIDEBAR,
    }),
  ],
});
