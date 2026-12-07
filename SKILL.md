---
name: apca-contrast
description: Calculate APCA Lc contrast scores (APCA-W3 v0.1.9) and look up exact pass/fail per font size and weight using the official fontLookupAPCA table, with the WCAG 2.x ratio alongside. Audits Tailwind v4 / shadcn globals.css automatically (:root and .dark side-by-side), supports every CSS color notation (hex, rgb/rgba, hsl/hsla, oklch, oklab, color() with display-p3 / rec2020 / srgb / srgb-linear, and 148 named colors), handles alpha compositing, and offers Reverse APCA (find a grey that hits a target Lc on a given background). Use this skill whenever the user asks to measure, audit, or check color contrast — design system tokens, light/dark mode color audits, the contrast part of an accessibility review, shadcn/Tailwind oklch tokens, "is this text readable on this background?" questions. Trigger even when the user only says "contrast", "Lc", "APCA", "대비", "가독성", or pastes a text/background color pair without naming APCA. Not for non-color accessibility checks (keyboard, ARIA, focus order).
---

# APCA Contrast Calculator

`scripts/apca.py` (next to this file, Python stdlib only) ports apca-w3 0.1.9, the latest release on npm (Jul 2022; algorithm constants 0.0.98G-4g). Run it instead of computing APCA yourself: the soft black clamp, polarity exponents and the interpolated font lookup are easy to get subtly wrong from memory.

```bash
APCA="<this skill's base directory>/scripts/apca.py"
```

## Commands

```bash
python3 "$APCA" "<fg>" "<bg>"                    # one pair; add --matrix for a size×weight grid
python3 "$APCA" --from-tailwind <globals.css>    # whole theme, light + dark
python3 "$APCA" --batch pairs.json               # [{name, fg, bg}, ...] or {background, tokens:{name: fg}}
python3 "$APCA" --reverse <bg> <target_lc>       # lightest-contrast grey with |Lc| >= target
```

Add `--json` to any command when you will post-process the numbers.

- Any CSS color string works (hex, `rgb()`, `hsl()`, `oklch()`, `oklab()`, `color(display-p3 …)`, named). Not supported: `var(--x)`, `none` components, relative color syntax. Resolve those first.
- Per pair the script prints signed Lc (+ = dark text on light, − = light on dark), the WCAG 2.x ratio, and the minimum px per weight 400–700 from fontLookupAPCA.
- `--from-tailwind` reads `:root` and `.dark` (dark inherits undeclared tokens from `:root`). It audits `foreground`, `muted-foreground`, `primary`, `destructive`, `border` on `--background` (change with `--bg-token card`), plus every `X-foreground` on `X` it finds (`primary-foreground` on `primary`, `muted-foreground` on `muted`, `sidebar-*` ...). Other pairs your UI actually renders (e.g. `muted-foreground` on `card`) need `--batch`.
- `--reverse` exits 1 and prints the maximum reachable |Lc| when no grey reaches the target (mid-tone backgrounds).

## Reading the result: two separate questions

1. **Is the Lc enough for this role?** APCA's Bronze simple mode (readtech.org ARC) sets the floor by role, regardless of size: Lc 90 preferred for body text, **75 minimum for body text** (paragraphs, columns), 60 minimum for other content text, 45 for large text (>36px). Below 30, text is spot/non-text only. Below 15, nothing.
2. **Is the font big and heavy enough for this Lc?** That is what the verdict and `min_size_per_weight` answer (fontLookupAPCA, reference font Barlow). `Text ≥19px @ 400wt` means 19px at weight 400 is the smallest size that passes; heavier weights pass smaller.

A token passes for a use only if both hold. Example: Lc 72.9 gives `≥19px @ 400`, so a 16px caption fails the lookup, and even at 19px+ the color misses the Lc 75 floor for body paragraphs.

## Reporting

- Lead with which tokens fail for which use (size, weight, role), not with the raw table.
- For light/dark audits, put each token's two modes side by side. Colors tuned on a light page often drop in dark mode: in shadcn's neutral theme `muted-foreground` goes from Lc 72.9 to −51.2 and `destructive` from 70.1 to −47.4.
- Say where APCA and WCAG 2.x disagree. The ratio overrates light text on dark backgrounds (Lc −47.4 at 6.85:1) and underrates white on saturated mid-tones (white on `#ff6600`: 2.93:1 but Lc −60.1).
- If the user mentions compliance, audit, KWCAG, ADA, Section 508, EN 301 549, or public-sector delivery: those cite WCAG 2.x AA (4.5:1 text, 3:1 large text and UI), not APCA. Report the WCAG 2.x column as the compliance answer and APCA as the design-quality answer. APCA is not in the current WCAG 3 draft either (removed July 2023, method still undecided).
- Quote Lc below 30 as "fails", not to one decimal: the model is least precise there.

## Implementation limits to mention when they apply

- **Alpha:** a translucent foreground is blended over the background in sRGB, the same way apca-w3's `alphaBlend()` does; a translucent background is blended over white (this script's assumption). Over images or video the real backdrop varies, so treat the number as an estimate.
- **Wide gamut:** `display-p3` and `rec2020` inputs are clipped to sRGB before measuring. apca-w3 has a `displayP3toY()` that this script does not use, so saturated P3 colors can differ from it.
- **Weights:** only 100–900 in steps of 100; other weights snap to the nearest. For a variable-font 450, check 400 to stay conservative.
- **Below Lc 5:** reported as do-not-use. Upstream returns weight labels as sizes there (a bug), which this port does not copy.
