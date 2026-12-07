# Brand

## The mascot

Two doodle listeners share a pair of earbuds, and the cable runs down into a heart. One face is blue and one is pink, with a note and two sparkles above. It's drawn like a marker sketch: thick round-capped ink lines, head loops that don't quite close, and fills set a few units off the line like a cheap print. It's our own drawing, made in the loose hand-drawn spirit of the "find my wrapped twin" doodles, and it copies none of that creator's characters or lettering.

| file | use |
| --- | --- |
| `packages/design-system/brand/mark.svg` | full mascot, day (ink #222, violet cable), transparent |
| `packages/design-system/brand/mark-midnight.svg` | on dark: off-white ink, soft-violet cable |
| `packages/design-system/brand/icon.svg` | small-size cut: bigger faces, heavier lines, no note or sparkles, on a paper tile |
| `packages/design-system/brand/lettering.svg` | the hand-lettered wordmark alone |
| `packages/design-system/brand/lockup.svg` | mascot + lettering side by side |
| `packages/design-system/brand/lockup-midnight.svg` | the lockup on dark backgrounds (README dark mode) |

## Wordmark

`somewhere.fm` is hand-lettered: one stroke per letter, stroke 7 with round caps, each letter tilted and bounced a little. The letters cycle through violet, blue, green, pink, orange and purple, and the period is a violet dot. A one-colour version uses the ink colour throughout. Screen readers get the plain text "somewhere.fm".

All of this artwork lives as data in `apps/web/lib/brand.ts`, and it's the single source. React (`<Wordmark />`, `<Mark />` and `<Lettering />` in `components/brand/Logo.tsx`), the canvas posters (`drawLockup`) and the generated masters all draw from it. Don't edit the SVGs in `packages/design-system/brand/` by hand. In the DOM the ink follows the text colour and the cable and period follow `--brand-line`, which switches to `#9B80F2` on midnight. `<Wordmark />` uses the small mascot cut below about 72px.

## Colour

| name | hex | where |
| --- | --- | --- |
| violet | `#7954EC` | cable, period, first letter, connections |
| soft violet | `#9B80F2` | cable and period on dark backgrounds |
| ink | `#222222` | mascot lines, text |
| blue · green · pink · orange · purple | `#3FA7E8` `#4CC47A` `#FF7FAF` `#FF8A4C` `#B06BEB` | lettering, heart, sparkles |
| face blue · face pink | `#8CCBF3` `#FFB3CF` | the two faces |
| paper | `#F8F8F4` | backgrounds, icon tiles |
| night | `#111218` | midnight backgrounds |

## Rules

- Keep clear space around the mascot of at least one face's width ÷ 4.
- Keep the faces blue (left) and pink (right). Don't rotate, outline or drop-shadow the artwork, and don't redraw the lettering in a font.
- Under 72px use the small cut (`icon.svg`, or `<Mark small />`). Don't go below 16px.
- On photos, put the mascot on a paper or night tile.

## Generated files

`npm --prefix apps/web run brand:icons` (Node 22.18+, which imports `lib/brand.ts` directly) writes the five masters above and renders these:
- `app/icon.svg`
- `app/favicon.ico` (16/32/48)
- `app/apple-icon.png` (180)
- `app/opengraph-image.png` (1200×630)
- `public/icon-192.png`, `icon-512.png` and `icon-maskable-512.png`, used by `app/manifest.ts`

Re-run it after changing `lib/brand.ts`.
