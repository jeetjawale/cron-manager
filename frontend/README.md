# cron-manager Frontend

This frontend is a Vite + React application for the `cron-manager` UI.

## Scripts

```bash
npm install
npm run dev
npm run lint
npm run build
```

## Runtime

- Development expects the Vite dev server on `http://localhost:5173`
- API requests are proxied to the Flask backend at `http://localhost:5000`
- Production builds can target a different backend with `VITE_API_URL`

## Expectations

- UI changes should keep role-based access flows intact
- Auth, onboarding, jobs, pipelines, and execution views should remain buildable without local-only hacks
- New API usage should go through `src/api.js`
