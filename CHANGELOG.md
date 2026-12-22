# Changelog

All notable changes to this skill are recorded here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

The APCA core (`apca-w3@0.1.9`, constants `0.0.98G-4g`) is fixed upstream,
so most changes here are about the surrounding tooling (parsers, extractors,
readings, output) rather than the math.

## [2.0.0] — 2026-12-22

Renamed from `apca-contrast` (repository `apca-contrast-skill`) to
`apca-color-contrast`: repository, plugin and skill. The old GitHub address
redirects, and the rhino-ty marketplace maps the old plugin name to the new
one. Every 1.1.0 mode, flag and JSON key remains; some values, the border
verdict and the table header changed (see Fixed and Changed). The major
version is for the name.

### Added

- `WCAG AA` and `APCA Bronze` readings next to every pair (text, tables and
  JSON `wcag2_aa`, `apca_bronze`). With `--size` / `--weight` (or `size` /
  `weight` in a batch pair) the AA reading is pass/fail for that text, using
  WCAG large text (24px, or 18.66px bold), and JSON adds `lookup_pass`.
- `--suggest`: the nearest color that meets `--target` (default WCAG AA plus
  APCA Bronze for `--role`), keeping the OKLCH hue, lowering chroma only to
  stay in sRGB, and re-measuring the printed value. `--change bg` moves the
  background; when the text side cannot pass, a background alternative is
  printed. With `--from-tailwind`, one value per failing token that passes on
  every surface the token was measured on.
- `--tokens <css>`: measure `--batch` pairs or a single pair named by token
  (`--bg`, `var(--text-muted)`) in each mode the file defines.
- Theme audits also measure `muted-foreground` on card, popover, secondary
  and accent, and show `input` / `ring` against 3:1 (WCAG 1.4.11) as
  information.

### Fixed

- `@media (prefers-color-scheme: dark)` no longer overwrites light values.
  The theme reader strips comments, follows brace depth, reads selector lists
  (`:root, :host`), `[data-theme=dark]`, `html.dark` and a last declaration
  without `;`, and applies cascade order (specificity, then source order).
- Translucent surfaces are blended over the mode's page background, not over
  white (dark `--muted: oklch(1 0 0 / 5%)` read Lc +66.7, it is -33.5), and
  tables say `measured as #…`.
- `var()` resolves through the file, `@theme` and the project's
  `node_modules/tailwindcss/theme.css`. What it cannot read is listed as
  `skipped`. Without dark tokens the audit says so instead of repeating the
  light table. An audit that measures nothing exits 1, and a missing
  background token lists the tokens it read.
- shadcn v3 bare HSL channels (`0 0% 100%`) are read.
- `--reverse` honors background alpha.
- `rgb()` numbers are on the CSS 0–255 scale (`rgb(0.5, 0.5, 0.5)` is near
  black, not `#808080`).
- `rec2020` uses its CSS Color 4 transfer function, a pure 2.4 gamma
  (0.5 grey: `#808080` → `#787878`).
- Alpha blending rounds as apca-w3 `alphaBlend()` does (17 of 20,771 test
  pairs were one step off).

### Changed

- `border` is reported as decorative and not judged as text.
- SKILL.md, README and references rewritten around three readings: WCAG AA
  for compliance, APCA Bronze for readability, the font lookup as the strict
  view. Corrected: Lc 30 is the minimum for any text including spot-readable
  text (1.1.0 said spot text could go below it); Section 508 and AODA cite
  WCAG 2.0, the ADA Title II rule and EN 301 549 V3.2.1 cite WCAG 2.1;
  the WCAG 3 drafts leave the contrast method to be determined.
- NOTICE summarizes the upstream license and trademark conditions.

## [1.1.0] — 2026-12-07

### Fixed

- Font lookup now ports apca-w3 `fontLookupAPCA()` instead of reading the
  `fontMatrixAscend` cell at floor(Lc/5): interpolation with
  `fontDeltaAscend`, the Lc 14.5 / 29.5 sentinel rules, and the unrounded Lc.
  Lc 25–29.4 is no longer reported as text at 120px (upstream: non-text
  only); sizes drop where the old read was too strict (Lc 44 @ 400: 60px →
  46px, `#737373` on white: 19.5px → 19px).
- `--reverse` returns the grey with the smallest |Lc| at or above the target
  (white, 75: `#6f6f6f` Lc 74.8 → `#6e6e6e` Lc 75.2), tries the other
  polarity, and exits 1 with the maximum reachable |Lc| when no grey gets there.
- `--from-tailwind` audits each `X-foreground` on its own surface `X`
  instead of on `--background`, and `.dark` inherits tokens it does not
  redeclare.
- An unparseable color exits 2 with a one-line error instead of a traceback.

### Added

- WCAG 2.x ratio next to every Lc (text, table and JSON `wcag2_ratio`).

### Changed

- Verdicts state only the lookup size (`Text ≥19px @ 400wt`); the old
  body/large/headline labels were not from APCA.
- SKILL.md cut from 153 to 50 lines; stale claims (APCA in WCAG 3, no alpha in
  apca-w3, APCA-P3 pending, MIT upstream license) corrected across the docs.
- Examples regenerated from the current shadcn neutral theme.

## [1.0.1] — 2026-12-07

### Added

- `.claude-plugin/plugin.json`, so the skill installs as a Claude Code plugin from the `rhino-ty/skills` marketplace.

### Fixed

- `scripts/apca.py` no longer crashes with `ModuleNotFoundError: _tables`
  under `python3 -I` (isolated mode). The script now puts its own directory
  (from `__file__`) on `sys.path` before importing `_tables`. Output is
  unchanged: `#000`/`#fff` → Lc +106.0, `#fff`/`#000` → −107.9,
  `#888`/`#fff` → +63.1.

### Changed

- README install section lists both scopes:
  `npx skills add rhino-ty/apca-contrast-skill -g` (all projects) and
  without `-g` (this project only). Example paths are labeled as `-g`
  paths, with the project-install folder given alongside.
- SKILL.md resolves the script through an `APCA` variable set for the
  global or project install folder, instead of a hardcoded
  `~/.claude/skills/apca-contrast/` path.
- LICENSE and NOTICE copyright holder reads `Taeyeon Yoon (rhino-ty)`.

## [1.0.0] — 2026-05-01

### Added

- APCA-W3 v0.1.9 core algorithm (`apca_lc`) with constants frozen at `0.0.98G-4g`.
- Official `fontMatrixAscend` lookup table from `Myndex/apca-w3@0.1.9`, ported verbatim.
- 8 CSS color notations:
  - Hex (3/4/6/8 digit forms)
  - `rgb()` / `rgba()` (legacy comma and modern space-separated)
  - `hsl()` / `hsla()` (with deg/rad/turn hue units)
  - `oklch()` / `oklab()` (CSS Color Module Level 4)
  - `color()` with `srgb`, `srgb-linear`, `display-p3`, `rec2020` color spaces
  - 148 named colors (CSS Color Module Level 4, including `rebeccapurple` and `transparent`)
- `--from-tailwind` mode: auto-extracts `:root` and `.dark` blocks from Tailwind v4 `globals.css` and audits all common semantic tokens (`foreground`, `muted-foreground`, `primary`, `secondary-foreground`, `accent-foreground`, `destructive`, `card-foreground`, `popover-foreground`, `border`) side-by-side against `--background` (or override with `--bg-token`).
- `--batch` mode supporting two input shapes (explicit pairs list, or shared-background tokens map).
- `--reverse` mode: binary-search a neutral-grey foreground that hits a target |Lc| on a given background.
- `--matrix` flag: render the size×weight pass/fail grid for typical body sizes (12/14/16/18/24/32 px) × weights (400/500/600/700).
- `--json` flag for machine-readable output across all modes.
- Alpha compositing (foreground over background in sRGB) with explicit `⚠ unofficial` warning per APCA spec.
- Wide-gamut → sRGB conversion (Display-P3, Rec.2020) via D65 matrices, clamped to sRGB gamut.
- `examples/sample-globals.css` (shadcn Neutral default theme), `examples/sample-batch.json`, and a worked `examples/sample-audit-report.md`.
- `references/APCA-ALGORITHM.md` and `references/FONT-LOOKUP-TABLE.md` deep-reference docs.

### Notes

- This is the first public release. Algorithm output is byte-for-byte identical to `Myndex/apca-w3@0.1.9` for any input both implementations accept (modulo float round-off in the last decimal of Lc).
- Python stdlib only — no `pip install` required.

[2.0.0]: https://github.com/rhino-ty/apca-color-contrast/compare/v1.1.0...v2.0.0
[1.1.0]: https://github.com/rhino-ty/apca-color-contrast/compare/v1.0.1...v1.1.0
[1.0.1]: https://github.com/rhino-ty/apca-color-contrast/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/rhino-ty/apca-color-contrast/releases/tag/v1.0.0
