# EAO diagrams

Source of truth for every diagram on the Confluence EAO pages and the EAO System Atlas.

- `*.mmd`: Mermaid sources. Flowcharts share the colour classes in `_classes.mmd` (human decision, agent, system, guard).
- `P-01-roadmap.html`: the roadmap timeline (HTML, because Mermaid's gantt does not lay out legibly at this size).
- `rendered/`: SVG + PNG (2x) output. Commit these together with source changes.

```bash
npm i --prefix /tmp/mmd mermaid@11.4.1
MERMAID_JS=/tmp/mmd/node_modules/mermaid/dist/mermaid.min.js node tools/render-diagrams.cjs
```

The script exits non-zero if any diagram is wider than 1100 px. Wider diagrams get shrunk to fit a page, and their text drops below a readable size. Fix the layout (top-to-bottom, shorter labels, groups) rather than raising the limit.

Layout rules learned the hard way:
- Link groups (subgraphs) to groups, not inner nodes to outside nodes; otherwise Mermaid ignores the group's direction.
- Stack unrelated nodes in a group with invisible links (`A ~~~ B`).
- A link pointing back up (`cell -.-> HQ`) reverses ranking; use one labelled two-way link instead.
- Keep group titles short; long ones get clipped.
