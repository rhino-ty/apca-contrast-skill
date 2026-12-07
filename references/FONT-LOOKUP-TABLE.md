# fontLookupAPCA reference

`scripts/_tables.py` holds `fontMatrixAscend` and `fontDeltaAscend` from `apca-w3@0.1.9`, and `apca.font_lookup()` ports the upstream `fontLookupAPCA()` function. This page explains what the numbers mean and how the lookup reads them.

## What it answers

Given `|Lc|`, the minimum font size in px for each weight 100–900. The reference font upstream is Barlow; other faces with a different x-height or stroke need judgment.

It does not say what the text is for. Role floors (Lc 75 for body text, 60 for other content text, 45 for large text) come from APCA's Bronze simple mode and must hold as well.

## Table shape and cell values

- 25 rows: Lc 0, 10, 15, 20, 25, …, 125 (no row 5)
- 9 columns: weights 100 … 900
- `999`: too low contrast, do not use for anything
- `777`: non-text and spot text only at this weight
- any other number: minimum px

```
 Lc \ wt | 100  200  300  400  500  600  700  800  900
---------------------------------------------------------
   45    | 108   96   72   42   32   28   24   24   24
   75    |  60   42   24   18   16   15   14   16   18
   90    |  48   32   21   16  15.5 14.5  14   16   18
  105    |  39   25   18  14.5  14   13   12   16   18
```

Sizes rise again at 800–900 in the upper rows. Upstream does not explain why. Read it as data and do not smooth it.

## How the lookup works (upstream algorithm)

1. `c = |Lc|`, unrounded. The sign only says polarity.
2. Row = the one for `floor(c / 5) × 5` (Lc 5–9.99 uses row 0, 10–14.99 row 10, and so on).
3. `adj = (c − rowLc) × 0.2`, between 0 and 1: how far into the row `c` sits.
4. For each weight, with `cell` from fontMatrixAscend and `delta` from fontDeltaAscend:
   - `cell` is 777 or 999: keep it
   - `c < 14.5`: 999
   - `c < 29.5`: 777 (this overrides the numeric cells in row 25)
   - `cell > 24`: `round(cell − delta × adj)` (whole px)
   - otherwise: `cell − floor(2 × delta × adj) × 0.5` (0.5px steps)

Worked example, `Lc −68.541`, weight 400: row 65, `adj = 0.708`, cell 21.75, delta 2.25 → `21.75 − floor(3.19) × 0.5 = 20.25px`.

Reading a cell directly (no interpolation) is always conservative but can be far off on steep rows: at Lc 44, weight 400, the cell says 60px and the interpolated answer is 46px.

## Deliberate deviation

For `0 < c < 5`, upstream's `floor(c × 0.2)` is 0, which points at the header row, so it returns the weight labels (500, 600 … 900) as sizes for heavy weights. The port returns 999 for all weights.

## Weights between the hundreds

Variable-font weights such as 450 have no column. The script snaps to the nearest column. Checking the next lighter column (400 for 450) is the conservative choice.

## Verifying against upstream

```
https://unpkg.com/apca-w3@0.1.9/src/apca-w3.js
```

Both arrays in `_tables.py` match that file value for value. A difference is a bug here.
