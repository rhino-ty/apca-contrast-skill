# Sample audit report: shadcn/ui neutral theme

Output of this skill on shadcn/ui's default neutral theme (`examples/sample-globals.css`, values as published 2026-12-07), followed by the report an agent should write from it.

```bash
python3 scripts/apca.py --from-tailwind examples/sample-globals.css --suggest
```

## Raw output

### LIGHT mode
| Name                                          |     Lc |   WCAG2 | AA         | Bronze         | Verdict (fontLookupAPCA)
|-----------------------------------------------|--------|---------|------------|----------------|----------------------------------------
| foreground on background                      | +105.8 | 19.79:1 | text       | preferred body | Text ≥14.5px @ 400wt
| muted-foreground on background                |  +72.9 |  4.74:1 | text       | content        | Text ≥19px @ 400wt
| primary on background                         | +104.7 | 17.92:1 | text       | preferred body | Text ≥15px @ 400wt
| destructive on background                     |  +70.1 |  4.76:1 | text       | content        | Text ≥19.5px @ 400wt
| border on background                          |  +12.9 |  1.25:1 | —          | —              | non-text (decorative, not judged)
| input on background                           |  +12.9 |  1.25:1 | —          | —              | non-text: below 3:1 (fails 1.4.11 only if it is the control's only cue)
| ring on background                            |  +50.5 |  2.58:1 | —          | —              | non-text: below 3:1 (fails 1.4.11 only if it is the control's only cue)
| card-foreground on card                       | +105.8 | 19.79:1 | text       | preferred body | Text ≥14.5px @ 400wt
| popover-foreground on popover                 | +105.8 | 19.79:1 | text       | preferred body | Text ≥14.5px @ 400wt
| primary-foreground on primary                 | -103.6 | 17.17:1 | text       | preferred body | Text ≥15px @ 400wt
| secondary-foreground on secondary             |  +98.7 | 16.44:1 | text       | preferred body | Text ≥15.5px @ 400wt
| muted-foreground on muted                     |  +67.0 |  4.34:1 | large only | content        | Text ≥21.25px @ 400wt
| accent-foreground on accent                   |  +98.7 | 16.44:1 | text       | preferred body | Text ≥15.5px @ 400wt
| sidebar-foreground on sidebar                 | +102.9 | 18.96:1 | text       | preferred body | Text ≥15px @ 400wt
| sidebar-primary-foreground on sidebar-primary | -103.6 | 17.17:1 | text       | preferred body | Text ≥15px @ 400wt
| sidebar-accent-foreground on sidebar-accent   |  +98.7 | 16.44:1 | text       | preferred body | Text ≥15.5px @ 400wt
suggest: --muted-foreground: oklch(0.545 0 0) (#707070) meets WCAG 4.5:1 + APCA Bronze content Lc 60 on every surface measured (was failing on muted)

### DARK mode
| Name                                          |     Lc |   WCAG2 | AA         | Bronze         | Verdict (fontLookupAPCA)
|-----------------------------------------------|--------|---------|------------|----------------|----------------------------------------
| foreground on background                      | -104.4 | 18.96:1 | text       | preferred body | Text ≥15px @ 400wt
| muted-foreground on background                |  -51.2 |  7.66:1 | text       | large          | Text ≥31px @ 400wt
| primary on background                         |  -90.9 | 15.71:1 | text       | preferred body | Text ≥16px @ 400wt
| destructive on background                     |  -47.4 |  6.85:1 | text       | large          | Text ≥37px @ 400wt
| border on background                          |   +0.0 |  1.25:1 | —          | —              | non-text (decorative, not judged)  (translucent fg, measured as #232323)
| input on background                           |   +0.0 |  1.47:1 | —          | —              | non-text: below 3:1 (fails 1.4.11 only if it is the control's only cue)  (translucent fg, measured as #2f2f2f)
| ring on background                            |  -28.6 |  4.17:1 | —          | —              | non-text: meets 3:1
| card-foreground on card                       | -103.6 | 17.17:1 | text       | preferred body | Text ≥15px @ 400wt
| popover-foreground on popover                 | -103.6 | 17.17:1 | text       | preferred body | Text ≥15px @ 400wt
| primary-foreground on primary                 |  +89.4 | 14.23:1 | text       | body           | Text ≥16.5px @ 400wt
| secondary-foreground on secondary             | -101.5 | 14.49:1 | text       | preferred body | Text ≥15px @ 400wt
| muted-foreground on muted                     |  -48.3 |  5.85:1 | text       | large          | Text ≥35px @ 400wt
| accent-foreground on accent                   | -101.5 | 14.49:1 | text       | preferred body | Text ≥15px @ 400wt
| sidebar-foreground on sidebar                 | -103.6 | 17.17:1 | text       | preferred body | Text ≥15px @ 400wt
| sidebar-primary-foreground on sidebar-primary |  -84.1 |  6.54:1 | text       | body           | Text ≥16.75px @ 400wt
| sidebar-accent-foreground on sidebar-accent   | -101.5 | 14.49:1 | text       | preferred body | Text ≥15px @ 400wt
| muted-foreground on card                      |  -50.4 |  6.93:1 | text       | large          | Text ≥32px @ 400wt
suggest: --muted-foreground: oklch(0.779 0 0) (#b7b7b7) meets WCAG 4.5:1 + APCA Bronze content Lc 60 on every surface measured (was failing on background, muted, card)
suggest: --destructive: oklch(0.775 0.132 22.2) (#ff928f) meets WCAG 4.5:1 + APCA Bronze content Lc 60 on every surface measured (was failing on background)

note: dark tokens from: .dark

## Report

**Headline:** the theme passes WCAG 2.x AA almost everywhere, but muted text and dark `destructive` are weaker than the ratio suggests. One light pair fails AA outright.

1. **Light `muted-foreground` fails WCAG AA on `muted`** (4.34:1; `secondary` and `accent` have the same value, so the audit does not list them again). It passes on `background` (4.74:1). Muted text inside a muted panel, tab list or table header is a compliance failure. Fix: `oklch(0.545 0 0)` (`#707070`) reaches at least 4.54:1 on every surface (4.54:1 on `muted`).
2. **Dark `muted-foreground` passes WCAG with room to spare (5.85–7.66:1) but reaches only APCA Bronze "large"** (Lc −48.3 to −51.2, below the content-text floor of 60). The ratio overrates light text on dark here. For 12–14px captions, raise it: `oklch(0.779 0 0)` (`#b7b7b7`) reaches Lc 60 on every dark surface.
3. **Dark `destructive` as text** is 6.85:1 but Lc −47.4, large text only. Error messages at 14px need a lighter text shade: `oklch(0.775 0.132 22.2)` (`#ff928f`) keeps the hue and reaches Lc −60. Keep the current value for fills and icons.
4. **Controls:** light `input` (1.25:1) and `ring` (2.58:1) are below 3:1 against the page. WCAG 1.4.11 fails only if that outline is the control's only cue: an input with no fill or label box, or a focus ring that is the only focus indicator. Dark `ring` meets 3:1. `border` is decorative and not judged.

The other text pairs reach APCA Bronze "body" or better, except light `destructive` and light `muted-foreground` on `background`, which reach "content" (Lc 70–73): fine for labels and captions, short of the body-text floor of 75 for paragraphs. The font lookup column is the strict view: no pair here passes it below 14.5px at weight 400, which is a property of the lookup, not of this theme. Re-run the audit after changing tokens.
