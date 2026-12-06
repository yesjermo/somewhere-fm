# Brand

## The mark

The mark is an **s** drawn as one connection line between two listeners. The line is the violet you see between people in the network, and the dots are the people. It's two equal arcs, symmetric under a 180° turn, so neither person is on top.

| file | use |
| --- | --- |
| `packages/design-system/brand/mark.svg` | master mark, day (violet line, ink dots), transparent |
| `packages/design-system/brand/mark-midnight.svg` | on dark: soft-violet line, off-white dots |
| `packages/design-system/brand/icon.svg` | small-size cut for favicons: 1.25× scale, heavier line, warm-white tile |

Geometry in a 256 box: path `M161.8 79.7 A36 36 0 1 0 128 128 A36 36 0 1 1 94.2 176.3`, stroke 20 with round caps, dots r=17. The same numbers live in `apps/web/lib/brand.ts`, so React and canvas draw the same mark.

## Wordmark

Set as `somewhere•fm` in the sans stack (Helvetica Neue, then Geist), weight 500, tracking −0.035em, all lowercase. The period is a violet dot, 0.2em across. Screen readers get the plain text "somewhere.fm". In the app use `<Wordmark />` or `<Mark />` from `components/brand/Logo.tsx`. The line colour comes from `--brand-line`, which switches to `#9B80F2` on midnight; the dots follow the text colour.

## Colour

| name | hex | where |
| --- | --- | --- |
| violet | `#7954EC` | line, period, connections |
| soft violet | `#9B80F2` | line on dark backgrounds |
| ink | `#222222` | dots, text |
| paper | `#F8F8F4` | backgrounds, icon tiles |
| night | `#111218` | midnight backgrounds |

## Rules

- Keep clear space of at least one dot diameter around the mark.
- Don't recolour the dots violet, rotate the mark, or outline it.
- Don't use the mark below 16px. Under 48px, use `icon.svg`.
- On photos, put the mark on a paper or night tile.

## Generated files

`npm --prefix apps/web run brand:icons` renders these from the masters:
- `app/icon.svg`
- `app/favicon.ico` (16/32/48)
- `app/apple-icon.png` (180)
- `app/opengraph-image.png` (1200×630)
- `public/icon-192.png`, `icon-512.png` and `icon-maskable-512.png`, used by `app/manifest.ts`

Re-run it after changing a master.
