# Product

Somewhere.fm finds the people whose listening looks like yours and gives you a quiet way to reach them. Its tagline is *Someone, somewhere, listens like you.*

## Who it's for

People 18 and over who care about music more than the average app assumes. They'd rather meet one person who also loves a 400-listener band than scroll a feed. The product is not for dating or broadcasting.

## Principles

- **Explain every match.** Each score breaks down into named parts with plain sentences, such as "you both found Hiroshi Yoshimura in spring 2023".
- **Slow contact.** Postcards before chat, one at a time, with a daily limit. Nobody's contact details are shown.
- **Opt in.** Discoverability, Midnight presence, campus membership and postcards each have their own switch.
- **Honest emptiness.** When nobody is close enough, say so. Don't pad the list.
- **No audio.** The app reads listening metadata only. It never touches the music itself.

## Surfaces

| Surface | What it does | State |
| --- | --- | --- |
| Network (home) | Force-directed map of you and nearby listeners; info panel; zoom, filter, shuffle and list-view controls | built |
| Onboarding | Six steps (you, artists, songs & genres, how you listen, what you're after, your circle); draft saved locally; ends in the match reveal | built |
| Match reveal | "looking for someone like you..." sequence, then the network flies to your best match; empty state when no one passes the threshold | built |
| Parallel Lives | Daily stranger, plus parallel, rare-overlap and opposites tabs | built |
| Connection page | Score, component bars and weights, directional fit, dual timeline, discovery coincidences, same-moment test, six degrees | built |
| Midnight Radio | Live check-in (track, mood, mode), live map on a dark theme, matches refreshed by WebSocket and polling | built |
| Music DNA | Fingerprint, listening clock, evolution, constellation, metrics; posters at 1080×1920, 1080×1350 and 1080×1080; time capsules | built |
| Wrapped twin finder | Post what your Wrapped twin card said and what it would say about you; matches in both directions (mutual, could be yours, looking for you); public board with search; postcard or compare from a match; 1080×1920 story poster; fill the twin side from a screenshot, read in the browser and confirmed field by field | built (the board is seeded with simulated cards) |
| Postcards | Compose with prompt, artist, link and stamp; inbox, sent and drafts; accept, decline and reply | built (no contact exchange) |
| Campus | Community circles and members | built, shown as **unverified** |
| Archive | Saved connections and past postcards | built |
| Explorer | Weight sliders that re-rank live, plus every formula in KaTeX | built |
| Profile | CSV/JSON import with preview, screenshot OCR in the browser, provider list | import built; providers unavailable |
| Settings | Visibility switches, motion, profile, colour, JSON export, sign out, delete account | built |

## Safety

- You must be 18 or older. Onboarding blocks you if you're under 18.
- Blocking is mutual and immediate. A blocked user disappears from every surface.
- Reporting is available on every person surface.
- Postcards are rate-limited per day, and the recipient accepts or declines them.
- Midnight presence expires on its own after a few minutes without a heartbeat.
- Exports and account deletion are self-serve.

## Not built

These are deliberately left out of the prototype:

- Music provider connections. Spotify, Last.fm and Apple Music are listed and disabled.
- Campus verification by email domain.
- Contact handle exchange after a postcard is accepted.
- Concert buddy (shared events).
- Push notifications.
