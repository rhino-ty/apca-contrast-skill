# apca-color-contrast

> Agent skill for color contrast: the WCAG 2.x ratio with an AA reading, APCA Lc with its Bronze role level, and the `fontLookupAPCA` minimum size, from one bundled script. It suggests the nearest passing color that keeps the hue, and audits Tailwind v4 / shadcn themes in light and dark mode.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![APCA-W3](https://img.shields.io/badge/APCA--W3-v0.1.9-green)](https://github.com/Myndex/apca-w3)

Formerly `apca-contrast` (repository `apca-contrast-skill`). The old GitHub address redirects here.

---

An LLM asked "is this grey readable on white?" tends to answer from memory: a WCAG ratio worked out in its head, an APCA threshold that sounds right, a fix that was never measured. This skill bundles a deterministic Python script (stdlib only, runs on macOS's `/usr/bin/python3`) so the agent measures instead:

- **Three readings per pair.** The WCAG 2.x ratio with an AA verdict, which is what laws and audits cite. APCA Lc with the Bronze role it reaches (body, content, large, spot), which is closer to how readable the text is. And the minimum font size per weight from `fontLookupAPCA()`, ported from `apca-w3@0.1.9`.
- **A fix, not just a verdict.** `--suggest` finds the nearest color that passes: it keeps the hue, moves OKLCH lightness, keeps the color inside sRGB, and re-measures the value it prints.
- **Whole-theme audits.** `--from-tailwind globals.css` reads light and dark tokens (`.dark`, `[data-theme=dark]`, `prefers-color-scheme`), resolves `var()`, blends translucent surfaces over the right page color, and checks muted text on the surfaces it actually sits on.

## Install

```bash
npx skills add rhino-ty/apca-color-contrast -g   # all projects (~/.claude/skills)
npx skills add rhino-ty/apca-color-contrast      # this project only (.claude/skills)
```

Or as a Claude Code plugin from the [rhino-ty/skills](https://github.com/rhino-ty/skills) marketplace:

```
/plugin marketplace add rhino-ty/skills
/plugin install apca-color-contrast@rhino-ty
```

If you installed the old `apca-contrast` plugin, `/plugin marketplace update rhino-ty` moves it to the new name.

Commands below assume a global install at `~/.claude/skills/apca-color-contrast/`. To check it works:

```bash
python3 ~/.claude/skills/apca-color-contrast/scripts/apca.py "#737373" "#fff" --size 14
# Lc:         +72.9  (BoW)
# Verdict:    Text ≥19px @ 400wt
# WCAG 2.x:   4.74:1  (AA: 4.5 text, 3 large text; UI 3:1 is WCAG 2.1+)
# WCAG AA:    pass at 14px @ 400 (needs 4.5:1)
# APCA Bronze: Lc 72.9 reaches 'content' (Lc 60); body 75 · content 60 · large 45 · spot 30
```

## Usage from Claude Code

Ask in plain words, for example:

- "이 회색 글자 흰 배경에서 잘 읽혀?" / "is this text readable?"
- "다크 모드 토큰 대비 봐 주고 고칠 색도 알려 줘"
- "공공기관 납품인데 웹 접근성 검수 기준으로 대비 확인해 줘"
- "muted-foreground 가 14px medium 에서 통과해?"

Or run the script:

```bash
SCRIPT=~/.claude/skills/apca-color-contrast/scripts/apca.py

python3 $SCRIPT "#8b949e" "#fff" --size 14 --weight 400      # one pair
python3 $SCRIPT --suggest "#8b949e" "#fff" --size 14          # nearest passing color
python3 $SCRIPT --from-tailwind app/globals.css --suggest     # whole theme, with fixes
python3 $SCRIPT --tokens app/globals.css --batch pairs.json   # pairs named by token
python3 $SCRIPT --reverse "#fff" 75                           # neutral grey for a target Lc
python3 $SCRIPT --matrix "oklch(0.5 0.1 200)" "#fff"          # size × weight grid
```

Add `--json` to any command for structured output. Exit codes: 0 measured, 1 nothing measured or no color found, 2 unreadable color or file.

## The three readings

| Reading | Rule | Use it for |
|---|---|---|
| WCAG AA | 4.5:1 for text, 3:1 for large text (18pt ≈ 24px, or 14pt ≈ 18.66px bold). Without `--size` it says `text`, `large only` or `fail` | Compliance. ADA, Section 508, EN 301 549 and KWCAG all cite WCAG 2.x |
| APCA Bronze | \|Lc\| 90 preferred body text, 75 minimum body text, 60 minimum other content text, 45 large text, 30 minimum for any text, 15 the invisibility point | Design and readability. Catches what the ratio misses in dark mode and on saturated mid-tones |
| fontLookupAPCA | Minimum px per weight for this Lc | The strictest view. Below 14.5px at weight 400 no color passes it |

They disagree often, which is why the script prints all three:

| Pair | WCAG 2.x | APCA Lc |
|---|---|---|
| `#767676` on white | 4.54:1, AA text | +71.6, content |
| `#767676` on black | 4.62:1, AA text | −30.1, spot only |
| white on `#F97316` | 2.80:1, fails | −58.4, large |
| shadcn dark `muted-foreground` on `background` | 7.66:1, AA text | −51.2, large |

## `--suggest`

```bash
python3 $SCRIPT --suggest "#e8590c" "#fff" --size 16 --weight 600
# text #e8590c → oklch(0.587 0.178 41.7) (#ce4c00): Lc +70.3, 4.50:1, meets WCAG 4.5:1 + APCA Bronze content Lc 60, chroma reduced to stay in sRGB
```

- `--target both` (default) means WCAG AA for that size and weight plus APCA Bronze for `--role` (body, content, large, spot; default content, or large for WCAG large text). `--target wcag` or `apca` checks one side. `--target lookup` uses the font table and will push small text toward black.
- `--change bg` moves the background. When no text color with that hue can pass (white text on orange), the script prints a background alternative.
- In a theme audit, `--suggest` prints one value per failing token that passes on every surface the token was measured on.

## Theme audits

`--from-tailwind` reads:

- `:root`, `:host`, `html` for light. `.dark`, `[data-theme=dark]`, `html.dark` and `@media (prefers-color-scheme: dark)` for dark, in CSS cascade order. Without any dark source it says so instead of repeating the light table.
- `var()` references, resolved through the file, `@theme`, and the project's `node_modules/tailwindcss/theme.css`. Values it cannot read (`color-mix()`, a missing token) are listed as `skipped`, never dropped silently.
- shadcn v3 bare HSL channels (`--primary: 222.2 47.4% 11.2%`).

It measures `foreground`, `muted-foreground`, `primary` and `destructive` on `--background` (change with `--bg-token`), every `X-foreground` on `X`, and `muted-foreground` on card, popover, secondary and accent. `border` is reported as decorative and not judged. `input` and `ring` show their ratio against 3:1, which WCAG 2.1 SC 1.4.11 requires when that line is the control's only cue.

A worked report on the shadcn neutral theme is in [`examples/sample-audit-report.md`](examples/sample-audit-report.md).

## Color notations

Hex (`#fff`, `#ffffff80`), `rgb()` / `rgba()` (0–255 numbers or percentages), `hsl()` / `hsla()`, `oklch()`, `oklab()`, `color(srgb | srgb-linear | display-p3 | rec2020 …)`, and the 148 CSS named colors. `display-p3` uses the sRGB transfer curve and `rec2020` a pure 2.4 gamma, as CSS Color 4 defines them. Wide-gamut results are clipped to sRGB.

Not supported, with an error and exit 2: `lab()`, `lch()`, `hwb()`, `color-mix()`, relative color syntax, `none` components.

## Limits

- **Neither metric is the whole story.** Contrast is one part of readability, next to typeface, line height and layout. APCA ignores the typeface (its reference font is Barlow), and neither metric models color vision deficiency or viewing conditions.
- **APCA is not a standard.** The WCAG 3 drafts leave the contrast method "to be determined" and do not name APCA. The ARC Bronze, Silver and Gold levels are marked draft/beta. Chrome DevTools offers APCA as an opt-in setting with an older lookup table than apca-w3 0.1.9, so its sizes can differ from this script's.
- **Translucent colors** are blended before measuring: text alpha as apca-w3 `alphaBlend()` does, a translucent background over white for a single pair or over the mode's page background in a theme audit. Over images, gradients or blur the result needs a manual check.
- **Color alone** (WCAG 1.4.1) is not checked. The script does not simulate color vision deficiency.
- **Below Lc 5** the lookup reports do-not-use for every weight. Upstream `fontLookupAPCA()` returns weight labels as sizes there, which this port does not copy.

## APCA and its license

The APCA core, the `fontMatrixAscend` / `fontDeltaAscend` tables and the `fontLookupAPCA()` interpolation are ported from [`Myndex/apca-w3@0.1.9`](https://github.com/Myndex/apca-w3), whose README says the base constants `0.0.98G-4g` "remain fixed". The port matches apca-w3 on 20,771 color pairs and 1,839 lookup values (the only differences are the documented Below Lc 5 case).

That code is not under this repository's MIT license. Its LICENSE.md limits use to predicting contrast for web content, prohibits commercial use without a written and signed license agreement except as provided by the W3 cooperative agreement for web content, prohibits uses such as medical, automotive and aerospace, permits the APCA names only for code that is correctly implemented, maintained and up to date, and requires written consent for the APCA logos. Myndex's [minimum compliance](https://github.com/Myndex/SAPC-APCA/blob/master/documentation/minimum_compliance.md) page treats "APCA" as a trademark with conditions on its use. Read both before using this skill commercially. This README states what those documents say and gives no legal opinion.

> APCA is a method for predicting text contrast on self-illuminated displays for web-based content. Some use-cases are prohibited by license, including the following: use in medical, clinical evaluation, human safety related, aerospace, transportation, automotive, military applications, are strictly prohibited without a specific license in writing granting such use.

More on APCA: [Why APCA](https://git.apcacontrast.com/documentation/WhyAPCA). Questions and issues about APCA itself: [SAPC-APCA discussions](https://github.com/Myndex/SAPC-APCA/discussions).

Bundled references:

- [`references/APCA-ALGORITHM.md`](references/APCA-ALGORITHM.md): the math, every constant, common reimplementation bugs, how APCA differs from the WCAG 2.x ratio.
- [`references/FONT-LOOKUP-TABLE.md`](references/FONT-LOOKUP-TABLE.md): how to read `fontMatrixAscend`, the 999 / 777 sentinels, the interpolation.

## Repository layout

```
apca-color-contrast/
├── SKILL.md             # skill manifest (frontmatter + instructions)
├── scripts/
│   ├── apca.py          # CLI: parsers, APCA core, WCAG, suggest, theme audit
│   └── _tables.py       # fontMatrixAscend / fontDeltaAscend, named colors, gamut matrices
├── examples/
│   ├── sample-globals.css       # shadcn/ui neutral theme
│   ├── sample-batch.json        # mixed-notation batch input
│   └── sample-audit-report.md   # worked audit report
├── references/
│   ├── APCA-ALGORITHM.md
│   └── FONT-LOOKUP-TABLE.md
├── CHANGELOG.md
├── LICENSE              # MIT (this repository's own code)
└── NOTICE               # third-party attribution and license terms
```

Version history is in [CHANGELOG.md](CHANGELOG.md).

## Contributing

Issues and PRs are welcome. Open areas: CSS-in-JS and Style Dictionary token sources, `lab()` / `lch()` input, color vision deficiency simulation for status colors, and sampling text over gradients.

## Related skills

- [indie-game-design](https://github.com/rhino-ty/indie-game-design): game design for solo indie teams, with balancing calculators
- [k-law-assistant](https://github.com/rhino-ty/k-law-assistant): Korean statutes in force today, from law.go.kr
- [polymedia-review-skill](https://github.com/rhino-ty/polymedia-review-skill): Socratic review notes for books, games, movies and music (Obsidian)
- [review-myblog-converter](https://github.com/rhino-ty/review-myblog-converter): turn review notes into Naver Blog, Tistory or Velog posts
- [web-project-plan](https://github.com/rhino-ty/web-project-plan): structured interview to scaffold a new app project

All of them are in the [rhino-ty/skills](https://github.com/rhino-ty/skills) marketplace.

## License

MIT for this repository's own code, see [LICENSE](LICENSE). The APCA constants and tables come from `Myndex/apca-w3` under its own terms, recorded in [NOTICE](NOTICE).
