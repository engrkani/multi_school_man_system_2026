# EduSphere Frontend

React 19 + Vite 8 + Tailwind CSS 4 application shell for the EduSphere multi-school management platform.

## Setup

```powershell
npm install
Copy-Item .env.example .env.local
npm run dev
```

The development server runs at <http://localhost:5173>.

## Scripts

| Command | Purpose |
| --- | --- |
| `npm run dev` | Start the Vite development server |
| `npm run build` | Create a production build in `dist/` |
| `npm run preview` | Preview the production build |
| `npm run lint` | Run ESLint |
| `npm run test:run` | Run the Vitest suite once |

## Current scope

Phase 1 provides the application shell, responsive navigation, live API/database health checks, system-status screen, roadmap, and clearly marked placeholders for future modules. No business records are displayed.

See the project-level [README](../README.md) and [development progress](../docs/DEVELOPMENT_PROGRESS.md) for the full architecture, phase plan, and verification steps.
