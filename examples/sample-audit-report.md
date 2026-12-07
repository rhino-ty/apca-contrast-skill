# Sample audit report — shadcn/ui Neutral default theme

Output of this skill against shadcn/ui's default Neutral theme (`examples/sample-globals.css`, values as published 2026-12-07), followed by the report an agent should write from it.

```bash
python3 scripts/apca.py --from-tailwind examples/sample-globals.css
```

## Raw output

### LIGHT mode

| Name                                          |     Lc |   WCAG2 | Verdict                     |
|-----------------------------------------------|--------|---------|-----------------------------|
| foreground on background                      | +105.8 | 19.79:1 | Text ≥14.5px @ 400wt        |
| muted-foreground on background                |  +72.9 |  4.74:1 | Text ≥19px @ 400wt          |
| primary on background                         | +104.7 | 17.92:1 | Text ≥15px @ 400wt          |
| destructive on background                     |  +70.1 |  4.76:1 | Text ≥19.5px @ 400wt        |
| border on background                          |  +12.9 |  1.25:1 | Fail — too low for anything |
| card-foreground on card                       | +105.8 | 19.79:1 | Text ≥14.5px @ 400wt        |
| popover-foreground on popover                 | +105.8 | 19.79:1 | Text ≥14.5px @ 400wt        |
| primary-foreground on primary                 | -103.6 | 17.17:1 | Text ≥15px @ 400wt          |
| secondary-foreground on secondary             |  +98.7 | 16.44:1 | Text ≥15.5px @ 400wt        |
| muted-foreground on muted                     |  +67.0 |  4.34:1 | Text ≥21.25px @ 400wt       |
| accent-foreground on accent                   |  +98.7 | 16.44:1 | Text ≥15.5px @ 400wt        |
| sidebar-foreground on sidebar                 | +102.9 | 18.96:1 | Text ≥15px @ 400wt          |
| sidebar-primary-foreground on sidebar-primary | -103.6 | 17.17:1 | Text ≥15px @ 400wt          |
| sidebar-accent-foreground on sidebar-accent   |  +98.7 | 16.44:1 | Text ≥15.5px @ 400wt        |

### DARK mode

| Name                                          |     Lc |   WCAG2 | Verdict                     |
|-----------------------------------------------|--------|---------|-----------------------------|
| foreground on background                      | -104.4 | 18.96:1 | Text ≥15px @ 400wt          |
| muted-foreground on background                |  -51.2 |  7.66:1 | Text ≥31px @ 400wt          |
| primary on background                         |  -90.9 | 15.71:1 | Text ≥16px @ 400wt          |
| destructive on background                     |  -47.4 |  6.85:1 | Text ≥37px @ 400wt          |
| border on background                          |   +0.0 |  1.24:1 | Fail — too low for anything |
| card-foreground on card                       | -103.6 | 17.17:1 | Text ≥15px @ 400wt          |
| popover-foreground on popover                 | -103.6 | 17.17:1 | Text ≥15px @ 400wt          |
| primary-foreground on primary                 |  +89.4 | 14.23:1 | Text ≥16.5px @ 400wt        |
| secondary-foreground on secondary             | -101.5 | 14.49:1 | Text ≥15px @ 400wt          |
| muted-foreground on muted                     |  -48.3 |  5.85:1 | Text ≥35px @ 400wt          |
| accent-foreground on accent                   | -101.5 | 14.49:1 | Text ≥15px @ 400wt          |
| sidebar-foreground on sidebar                 | -103.6 | 17.17:1 | Text ≥15px @ 400wt          |
| sidebar-primary-foreground on sidebar-primary |  -84.1 |  6.54:1 | Text ≥16.75px @ 400wt       |
| sidebar-accent-foreground on sidebar-accent   | -101.5 | 14.49:1 | Text ≥15px @ 400wt          |

## Report

**Headline:** `muted-foreground` and dark-mode `destructive` are the only text tokens that need a size rule. Everything else is fine for body text in both modes.

1. **`muted-foreground` is a different token in each mode.** Light: Lc 72.9 on background, 67.0 on `muted` (≥19–21px at 400). Dark: Lc −51.2 and −48.3 (≥31–35px at 400). The typical 12–14px caption use fails APCA in both modes, much harder in dark. On `muted` in light mode it also fails WCAG 2.x AA (4.34:1 < 4.5).
2. **Dark `destructive` text (Lc −47.4) is large-text only**, ≥37px at 400 and ≥23px at 700. Error messages set at 14px read well below the lookup. WCAG 2.x passes it at 6.85:1, a typical case of the WCAG 2.x ratio overrating light-on-dark text.
3. **`border` is non-text** (Lc 12.9 light, 0 dark). Expected for hairlines. Flag only if the same color is reused for placeholder or disabled text.

Fixes to propose: raise dark `muted-foreground` (`oklch(0.8 0 0)` reaches Lc −67, ≥21px at 400), and give dark `destructive` a lighter text shade (or reserve it for icons and borders) while keeping the current value for fills. Re-run the audit after changing tokens.
