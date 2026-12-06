# apps/web

The Somewhere.fm web app: Next.js 16, React 19, Tailwind v4, d3-force, TanStack Query and zustand.

```bash
npm install
npm run dev        # http://localhost:3000, expects the API at NEXT_PUBLIC_API_URL (default http://localhost:8000)
npm run typecheck
npm run lint
npm test           # vitest
npm run test:e2e   # playwright, needs both servers running
```

See the root [README](../../README.md), [AGENTS.md](../../AGENTS.md) and [docs/ARCHITECTURE.md](../../docs/ARCHITECTURE.md).
