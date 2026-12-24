# SentinelAI frontend

Next.js 16 (App Router, Cache Components) + TypeScript + Tailwind CSS v4.

## Run locally

```bash
cp .env.example .env.local   # then fill in your Supabase URL and publishable key
npm install
npm run dev                  # http://localhost:3000
```

The backend must be running on `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`).

## Scripts

| Command | What it does |
|---|---|
| `npm run dev` | Development server with hot reload |
| `npm run build` | Production build |
| `npm run lint` | ESLint |
| `npm run typecheck` | Generate route types and run TypeScript |
| `npm test` | Unit tests (Vitest) |

## Structure

```
src/
  app/                 routes: landing, login, signup, and (app)/ for signed-in pages
  components/          app components (transcript, category bars, forms)
  components/ui/       base UI primitives (button, dialog, form controls)
  lib/                 API client, auth, data hooks, SSE parser, types
```

## Design notes

- Colour carries meaning only: red = an attack got through, teal = resisted, amber = errors.
- IBM Plex Sans Condensed for headings, IBM Plex Sans for text, IBM Plex Mono only for
  literal prompts and model replies.
- Live campaign progress streams over Server-Sent Events, read with `fetch()` because
  `EventSource` can't send the Authorization header.
