---
name: apca-color-contrast
description: Measure and fix text/background color contrast with a bundled script, not mental math. Gives the WCAG 2.x ratio with an AA reading (the legal answer), APCA Lc with its Bronze role level (the readability answer), and the fontLookupAPCA minimum size per weight. Suggests the nearest passing color that keeps the hue (OKLCH lightness), audits Tailwind v4 / shadcn globals.css in light and dark mode (var() tokens, translucent surfaces, prefers-color-scheme, text on card / muted / popover), and reads hex, rgb, hsl, oklch, oklab, color(display-p3 / rec2020 / srgb), named colors. Use when the user asks whether text is readable on a background, pastes a color pair, audits design tokens or a dark mode, prepares an accessibility review (KWCAG, ADA, Section 508, EN 301 549), or says contrast, 4.5:1, Lc, APCA, 대비, 명도 대비, 가독성, 글자색, 배경색, 잘 보여, 읽혀, 흐려 보여, 웹 접근성 검수. Not for keyboard, ARIA, focus order or other non-color accessibility checks.
---

# Color contrast: WCAG 2.x and APCA

`scripts/apca.py` (next to this file, Python stdlib only) measures every pair. Run it instead of computing contrast yourself: the WCAG ratio, APCA's soft black clamp and polarity exponents, the font lookup interpolation and oklch conversion are easy to get wrong from memory, and an LLM's remembered thresholds are often invented.

```bash
APCA="<this skill's base directory>/scripts/apca.py"
```

## Commands

```bash
python3 "$APCA" "<fg>" "<bg>" [--size 14 --weight 400]   # one pair; --matrix adds a size × weight grid
python3 "$APCA" --suggest "<fg>" "<bg>" --size 14          # nearest passing color, hue kept
python3 "$APCA" --from-tailwind <globals.css> [--suggest]  # whole theme, light + dark
python3 "$APCA" --batch pairs.json                         # [{name, fg, bg, size?, weight?}, ...]
python3 "$APCA" --tokens <theme.css> --batch pairs.json    # pairs named by token (--bg, var(--text-muted))
python3 "$APCA" --reverse <bg> <target_lc>                 # neutral grey with the smallest |Lc| >= target
```

Add `--json` when you will post-process the numbers. Exit codes: 0 measured, 1 nothing measured or no color found, 2 unreadable color or file.

- Colors: hex, `rgb()`, `hsl()`, `oklch()`, `oklab()`, `color(srgb | srgb-linear | display-p3 | rec2020 …)`, named colors, and shadcn v3 bare HSL channels in a theme file. Not supported (exits 2): `lab()`, `lch()`, `hwb()`, `color-mix()`, relative color syntax, `none`. `var()` works only inside `--from-tailwind` and `--tokens`.
- `--from-tailwind` reads `:root`, `:host`, `html`, `.dark`, `[data-theme=dark]` and `@media (prefers-color-scheme: dark)` with CSS cascade order, resolves `var()` through the file, `@theme` and the project's `node_modules/tailwindcss/theme.css`. It audits `foreground`, `muted-foreground`, `primary`, `destructive` on `--background` (change with `--bg-token`), every `X-foreground` on `X`, and `muted-foreground` on card, popover, secondary and accent. Lines starting `skipped` are tokens it could not read: measure them by hand or with `--tokens`, or name each pair they leave unmeasured, never drop them silently. Other text uses (accent or link text on the page, a token a fix changes) are not in this list: measure them with `--tokens`, and re-measure every pair a suggested token change touches.
- `--suggest` moves OKLCH lightness only, keeps hue, lowers chroma only to stay in sRGB, and re-measures the printed value. `--target both` (default) means WCAG AA for that size plus APCA Bronze for `--role` (default content, Lc 60, or large for WCAG large text). Use `--target wcag` or `apca` for one side, `--target lookup` for the strict font table. `--change bg` moves the background; when the text side cannot pass, the script prints a background alternative.

## Reading a result

Each pair gives three readings. Report them separately. Passing one is not passing the others.

| Reading | Rule | Question it answers |
|---|---|---|
| WCAG AA | 4.5:1 for text, 3:1 for large text (18pt ≈ 24px, or 14pt ≈ 18.66px bold). Without `--size`: `text`, `large only` or `fail` | Does it meet the standard laws and audits cite? |
| APCA Bronze | \|Lc\| 90 preferred body text, 75 minimum body text (paragraphs), 60 minimum other content text, 45 large text (about 36px, or 24px bold), 30 minimum for any text including spot-readable text, 15 the invisibility point for non-text | Is it comfortable to read for this role? |
| fontLookupAPCA | Minimum px per weight for this Lc (reference font Barlow) | How large must it be? The strictest reading |

- APCA Lc is signed: + is dark text on light, − is light text on dark. Keep the sign when quoting (`Lc -51.2`).
- The font lookup is strict. No color pair passes below these sizes: weight 400 14.5px, 500 14px, 600 13px, 700 12px for dark text on white. White on black allows 500 13.5px, 600 12.5px, 700 11.5px. For smaller text say no color passes the lookup, and do not invent an Lc that would. These floors are for pure black or white text: before suggesting a size or weight for a given color, read that pair's `Min font size per weight` from the script.
- Below Lc 30, say "fails", not a number to one decimal.
- `border` is reported as decorative and not judged. `input` and `ring` show their WCAG ratio against 3:1, which WCAG 2.1 SC 1.4.11 requires only when that line is the control's only visual cue.

## Reporting

- Lead with what fails, for which use (size, weight, role) and in which mode, then the fix. A table alone is not an answer.
- Say once how the numbers were measured: WCAG 2.x ratio and APCA-W3 0.1.9 Lc from the bundled script.
- For a design or readability question, lead with APCA Bronze. For compliance, audit, public-sector delivery, KWCAG, ADA, Section 508 or EN 301 549, lead with WCAG AA: every one of them cites WCAG 2.x, none accepts APCA.
- Say where the two disagree. WCAG overrates light text on dark (shadcn dark `muted-foreground`: 7.66:1 but Lc -51.2) and underrates white on saturated mid-tones (white on `#F97316`: 2.80:1 but Lc -58.4).
- Put each token's light and dark values side by side, and measure text on the surface it actually sits on: shadcn's light `muted-foreground` passes on `background` (4.74:1) and fails on `muted` (4.34:1).
- Give a fix with `--suggest` and the target it meets. Offer the background side when the text cannot pass. `--suggest` keeps the hue, so "cannot pass" means no color of that hue: measure black and white text too before saying the text color cannot change.
- Compliance facts: Section 508 and AODA cite WCAG 2.0, which has no 3:1 rule for UI components (that is 1.4.11, WCAG 2.1+). The ADA Title II rule and EN 301 549 V3.2.1 cite WCAG 2.1 AA. KWCAG 2.2 asks 4.5:1, or 3:1 for 18pt or bold 14pt text. The WCAG 3 drafts leave the contrast method "to be determined" and do not name APCA.
- Color alone must not carry meaning (WCAG 1.4.1). This script does not simulate color vision deficiency: for status colors, say so and suggest a second cue.

## Limits to mention when they apply

- **Translucent colors:** text alpha is blended over the background as apca-w3 `alphaBlend()` does. A translucent background is blended over the layer underneath: white for a single pair, the mode's page background in a theme audit. Tables say `measured as #…`. Over images, gradients or blur the backdrop varies: say it needs a manual check.
- **Wide gamut:** `display-p3`, `rec2020` and out-of-gamut `oklch` are clipped per channel to sRGB before measuring (in the Tailwind v4 palette this moves Lc by at most 0.38).
- **Weights:** 100–900 in steps of 100; check a variable 450 at 400.
- **Below Lc 5** the lookup reports do-not-use. Upstream returns weight labels there, which this port does not copy.

APCA background: [Why APCA](https://git.apcacontrast.com/documentation/WhyAPCA), questions at [SAPC-APCA discussions](https://github.com/Myndex/SAPC-APCA/discussions). The math is in `references/APCA-ALGORITHM.md`, the lookup in `references/FONT-LOOKUP-TABLE.md`.
