# UI baseline freeze — 2026-09-08

Working-tree archive:

`C:\Users\glitt\Downloads\STUDIO-CINEMA-CONTROL-BY-HIOP-WORKING-TREE-ARCHIVE-2026-09-07.zip`

SHA-256:

`0ebc667a40383a5029d198640db94239a3e5727863a479e1457f4224d0a03a67`

## Chosen baseline

`index.before-layout-repair.html`

Why:

- After encoding, syntax, and IBM-restore backups
- Single `<style>` block, zero `!important`
- Extracted JavaScript `node --check` **JS_OK**
- Same script body as the later stacked-CSS `index.html` (10795 chars)
- Does not contain the second `HIOP LAYOUT REPAIR` override block

Rejected as live UI:

- `index.before-mojibake-repair.html` — broken ternary JS
- `index.before-runtime-syntax-fix.html` — broken ternary JS
- then-current `index.html` — 2 style blocks, 65 `!important` layout overrides

Exact frozen copy:

`index.FROZEN-BASELINE-2026-09-08.html` (SHA-256 prefix `482a50c644257d71`, identical to the layout-repair backup)

## Working `index.html` deltas from freeze (merged into the original stylesheet, no second block)

1. Flattened HUD pills: `border-radius:999px` → `4px` (`.autoPill`, `.runtimePill`, `.stateTag`)
2. IBM option remains **disabled**; label uses an em dash, not `?`

Cinematic background file was not regenerated: `assets/cinematic-stage.png`
