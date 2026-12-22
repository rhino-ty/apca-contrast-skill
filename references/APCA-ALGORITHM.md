# APCA-W3 algorithm reference

This document explains how APCA computes its `Lc` score, why the algorithm exists, and what each constant means. Read this before tweaking the script or before defending a finding to a stakeholder who's used to WCAG 2.x ratios.

> APCA is a method for predicting text contrast on self-illuminated displays for web-based content. Some use-cases are prohibited by license, including the following: use in medical, clinical evaluation, human safety related, aerospace, transportation, automotive, military applications, are strictly prohibited without a specific license in writing granting such use.
>
> (Disclaimer required by Myndex's minimum compliance document wherever the APCA math is shown. More: [Why APCA](https://git.apcacontrast.com/documentation/WhyAPCA).)

## How APCA differs from WCAG 2.x

WCAG 2.x's contrast ratio (the `4.5:1`, `3:1`, `7:1` numbers) was defined in 2008. APCA was designed around three points where the ratio departs from perception:

1. **The ratio misjudges dark colors.** `(L_lighter + 0.05) / (L_darker + 0.05)` is a simple luminance ratio with a fixed flare term, so it overrates contrast between two dark colors (light-grey text on a dark theme scores well) and underrates white on saturated mid-tones. Both formulas use the same Rec.709 channel weights; the difference is in how luminance turns into perceived contrast.
2. **It is symmetric.** WCAG 2.x ratio doesn't distinguish dark-on-light from light-on-dark. APCA does — they are perceptually different and require different math.
3. **It ignores font size and weight.** WCAG 2.x has only two thresholds (`4.5:1` for normal text, `3:1` for "large text" defined as 18pt ≈ 24px regular or 14pt ≈ 18.7px bold). APCA acknowledges that perceived contrast varies continuously with size and weight, and provides a 25-row × 9-column lookup table mapping `Lc` → minimum size per weight.

APCA was the contrast method in early WCAG 3 working drafts and was removed from the July 2023 draft. The current [WCAG 3 Working Draft](https://www.w3.org/TR/wcag-3.0/) (September 2026) and Editor's Draft (December 2026) say text contrast must meet a "contrast measure to be determined", with an editor's note that "the contrast algorithm used in WCAG 3 is yet to be determined"; neither names APCA. Treat APCA as a strong design signal, not a settled standard.

Tool support as of December 2026: Chrome DevTools has an APCA setting, off by default, and uses an older lookup table than apca-w3 0.1.9 (rows from 12px to 120px), so its size thresholds can differ from this skill's.

## The signed Lc score

APCA returns a single number, **`Lc`**, from about **−107.9** (white on black) to **+106.0** (black on white).

- **Positive** = dark text on light background (BoW: "Black on White")
- **Negative** = light text on dark background (WoB: "White on Black")
- **Magnitude** = perceived contrast strength

The sign is meaningful: BoW and WoB are not symmetric in human perception, and APCA uses *different exponents* for each polarity. Don't strip the sign blindly. Reports should preserve it; conformance lookups use the absolute value.

## Algorithm steps (apca-w3 v0.1.9, constants `0.0.98G-4g`)

### 1. sRGB → APCA luminance Y

For each channel `c ∈ {R, G, B}` in 0–1 sRGB:

```
Y = 0.2126729 · R^2.4
  + 0.7151522 · G^2.4
  + 0.0721750 · B^2.4
```

Note: APCA uses a **single 2.4 exponent** for the entire channel, not the piecewise sRGB transfer function with its linear segment near zero. This is intentional — APCA's near-black handling is done separately by the soft black clamp (step 2), not the gamma decode. This is one of the most common "bugs" in third-party APCA reimplementations: applying the standard sRGB EOTF here produces subtly wrong results.

### 2. Soft black clamp

For both `Y_text` and `Y_bg`:

```
if Y < 0.022:   Y = Y + (0.022 - Y)^1.414
```

Below `Y = 0.022` (a neutral grey of about 52/255), human contrast perception flattens. The clamp prevents the algorithm from claiming infinite contrast against pure black.

### 3. Polarity-dependent SAPC

If `Y_bg > Y_text` (dark text on light bg, BoW):

```
SAPC = (Y_bg^0.56 − Y_text^0.57) · 1.14
Lc   = 0   if SAPC < 0.10
       (SAPC − 0.027) · 100  otherwise
```

If `Y_text > Y_bg` (light text on dark bg, WoB):

```
SAPC = (Y_bg^0.65 − Y_text^0.62) · 1.14
Lc   = 0   if SAPC > -0.10
       (SAPC + 0.027) · 100  otherwise
```

### 4. The constants

| Constant      | Value  | Role                                                   |
| ------------- | ------ | ------------------------------------------------------ |
| `mainTRC`     | 2.4    | Channel gamma decode exponent                          |
| `R/G/B coef`  | 0.2127 / 0.7152 / 0.0722 | Luminance weights (Rec.709 D65)      |
| `normBG`      | 0.56   | BoW background exponent                                |
| `normTXT`     | 0.57   | BoW text exponent                                      |
| `revBG`       | 0.65   | WoB background exponent                                |
| `revTXT`      | 0.62   | WoB text exponent                                      |
| `blkThrs`     | 0.022  | Soft black threshold                                   |
| `blkClmp`     | 1.414  | Black-clamp exponent (approximately √2)                |
| `loClip`      | 0.10   | Low-contrast clip floor                                |
| `loBoWoffset` | 0.027  | BoW low-contrast smoothing offset                      |
| `loWoBoffset` | 0.027  | WoB low-contrast smoothing offset                      |
| `scaleBoW`    | 1.14   | BoW gain                                               |
| `scaleWoB`    | 1.14   | WoB gain                                               |
| `deltaYmin`   | 0.0005 | Minimum |Y_bg − Y_text| to compute (else Lc = 0)      |

These are the `0.0.98G-4g` constants (February 2021), which the apca-w3 README says "remain fixed". Any APCA implementation claiming these values produces identical Lc up to floating-point round-off. If you compare this skill's output to another tool and the numbers disagree by more than ~0.1, one of the implementations is wrong.

## What APCA does NOT do

A short list of every APCA tool's blind spots — not just this implementation's. Knowing these protects you from over-claiming what an APCA pass means.

### Standards / legal

- **APCA is not law, and not in the current WCAG 3 draft either.** The regimes in force cite WCAG 2.x: Section 508 and AODA cite WCAG 2.0 AA (which has no 1.4.11 non-text rule), the ADA Title II rule and EN 301 549 V3.2.1 cite WCAG 2.1 AA, KWCAG 2.2 asks 4.5:1 (3:1 for 18pt or bold 14pt text). No law found accepts APCA. Production audits should pair APCA (for design quality) with a WCAG 2.x ratio check (for compliance).
- **No exact mapping to WCAG 2.x.** There is no `Lc → ratio` formula. The two disagree in both directions: light grey on a dark theme can reach 6.85:1 at Lc −47.4, while white on `#F97316` is 2.80:1 at Lc −58.4. A token can pass one and fail the other. That's by design (the algorithms model contrast differently), not a bug.

### Algorithm scope

- **Alpha is a pre-step, not part of the contrast math.** apca-w3 0.1.9 ships `alphaBlend()`, which blends a translucent text color over the background in sRGB before measuring; this skill does the same. When the content behind the layer varies (hero images, video), any single number is an estimate.
- **Translucent backgrounds** have no rule in apca-w3. This skill blends them over the layer underneath (white for a single pair, the mode's page background in a theme audit). That is this skill's assumption.
- **Wide gamut.** apca-w3 0.1.9 has `displayP3toY()` for Display-P3 input, with its exponent marked "Pending evaluation" upstream. This skill does not use it: it decodes `display-p3` with the sRGB curve and `rec2020` with a pure 2.4 gamma (CSS Color 4), then clips to sRGB, so saturated P3 colors can score differently than upstream.
- **It does not model HDR or new display technologies.** The 2.4 gamma exponent, the soft-black clamp, and the perceptual coefficients were tuned for SDR sRGB at typical office viewing conditions. HDR (PQ/HLG) content, OLED sub-pixel light bleed, and very-low-brightness modes (e-paper, transflective LCD) are out of scope.
- **Below Lc 30, quote "fails", not a decimal.** Lc 30 is the minimum for any text, and Lc 15 the invisibility point. A precise number below 30 implies a distinction no guideline draws.
- **The constants have not changed since 2021.** `0.0.98G-4g`, February 2021; the latest npm release is 0.1.9 (July 2022). Stable for reproducibility, but the model does not track evidence published since.

### Vision diversity

- **Single perceptual model.** APCA was tuned to predict readability for a single hypothetical "average user" — normal trichromatic vision, no significant impairment, average lighting. It does not differentiate:
  - Color blindness (deuteranopia, protanopia, tritanopia) — affects perceived contrast on red/green pairs especially
  - Low vision (cataract, macular degeneration, glaucoma) — affects required Lc thresholds substantially
  - Age-related changes (presbyopia, reduced retinal sensitivity)
  - Cognitive disabilities (dyslexia) — readability depends on more than contrast (font, spacing, layout)
- **Single viewing condition.** Outdoor sunlight, dim evening, fluorescent office, OLED brightness mode all produce different effective contrast on the same token pair. APCA averages.

### Contrast is not readability

- **Typography matters as much as contrast.** Two faces at the same size and Lc can read differently because of x-height, stroke width and counter shape. APCA's lookup assumes its reference font (Barlow) and treats every face the same. The minimum px values from `fontMatrixAscend` should be treated as floors, not optima — the right *comfortable* size depends on the actual face.
- **Layout factors are out of scope.** Line-height, tracking, line length, paragraph spacing, surrounding visual noise, animation — all affect readability and none are inputs to APCA.
- **Variable-font weights aren't first-class.** APCA's table only knows the 100/200/.../900 grid. Variable-font weight 450 has no defined cell. This skill snaps to the nearest standard weight, which is conservative but imprecise for designs that deliberately use intermediate weights.
- **Font rendering varies by platform.** macOS subpixel rendering, Windows ClearType, Android system rendering, and various SVG/canvas paths produce different effective stroke contrast from the same font file. APCA cannot account for this.

### Ecosystem

- **Tool maturity.** Most mainstream design and dev tools (Figma's contrast checker, axe-core, WAVE) use the WCAG 2.x ratio, and Chrome DevTools has APCA only as an opt-in setting. APCA is available in plugins and CLI tools but isn't yet "what the room is using." Adopting APCA internally has an onboarding cost — designers and engineers need to learn what `Lc 75` means versus the (deceptively) intuitive `4.5:1`.
- **Replacement for user testing? No.** APCA quantifies *predicted readability under typical viewing conditions*. It is a model, not a measurement. Real user testing — especially with members of disability communities — remains the highest-fidelity signal. APCA helps you avoid catching obvious failures in review; it does not replace iterative validation with real users.

## Further reading

- [APCA documentation hub](https://git.apcacontrast.com/) — the canonical reference site.
- [Myndex/SAPC-APCA](https://github.com/Myndex/SAPC-APCA) — algorithm derivation and historical context.
- [Myndex/apca-w3](https://github.com/Myndex/apca-w3) — the npm-published reference implementation this skill ports.
- [SAPC-APCA discussions](https://github.com/Myndex/SAPC-APCA/discussions) — the upstream forum for questions, comments and issues.
