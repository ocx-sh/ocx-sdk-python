// The sidebar of the IA plan (.agents/discovery/docs-plan.md). A slug is a path under docs/ without `.md`.
export const SIDEBAR = [
  { label: 'Home', link: '/' },
  { label: 'Start', items: ['guide/quickstart', 'guide/provide-ocx'] },
  {
    label: 'Guides',
    items: [
      {
        label: 'Run tools',
        items: [
          'guide/projects',
          'guide/run-pinned-tools',
          'guide/project-environment',
          'guide/pytest-fixture',
          'guide/cross-platform',
          'guide/from-subprocess',
          'guide/publish-a-package',
        ],
      },
      {
        label: 'Calls and errors',
        items: ['guide/handle-errors', 'guide/retry-calls', 'guide/session-config', 'guide/async-and-cancel', 'guide/troubleshooting'],
      },
    ],
  },
  {
    label: 'Integrate',
    items: ['guide/reproducible-ci', 'guide/hermetic-ci', 'guide/mirror-and-offline', 'guide/check-ocx-version'],
  },
  { label: 'Concepts', items: ['guide/concepts/why-a-wrapper', 'guide/concepts/concurrency', 'guide/concepts/security'] },
  { label: 'Reference', items: ['reference/api', 'reference/command-map', 'reference/environment', 'reference/exit-codes'] },
  {
    label: 'Contributing',
    items: ['contributing', 'contributing/setup', 'contributing/docs', 'contributing/generated-layer', 'contributing/releasing'],
  },
  'changelog',
];
