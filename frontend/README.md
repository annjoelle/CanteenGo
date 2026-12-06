# CanteenGo frontend

React + TypeScript + Vite + React Router + Redux Toolkit / RTK Query. See the root README for setup.

- `npm run dev` starts Vite on http://localhost:5173 and proxies `/api` to Uvicorn on port 8000 (`VITE_API_TARGET` overrides).
- `npm run build` type-checks and builds to `dist/`.
- `npm run lint` runs oxlint.

Design tokens live in `src/styles/tokens.css` (decisions doc §4).
