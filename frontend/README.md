# Distributed AuthLab frontend

React and TypeScript operator interface. The browser is an untrusted client; route visibility and form validation are UX only. Authorization and scope checks remain in the FastAPI backend.

## Development

Use Node.js `^22.22.2`, `^24.15.0` or `>=26` and npm 11 or newer. The current implementation was exercised on Windows with Node 24.15.0 and npm 11.12.1. Development is native on Windows without WSL; the same static frontend build is intended for macOS and Linux.

From this directory:

```powershell
npm ci
npm run dev
```

Vite binds to `127.0.0.1:5173`. It proxies `/api` and `/health` to `http://127.0.0.1:8000`. To use a different backend address, set the non-secret Vite server setting `AUTHLAB_DEV_API_TARGET` before starting Vite. For a same-origin API path other than `/api`, set the non-secret client setting `VITE_API_BASE_URL`; it accepts a relative path only, never an origin or credential. Do not put secrets in any Vite variable. The backend must be running for authentication; resource pages show explicit empty states until their APIs exist.

Validate changes with:

```powershell
npm run typecheck
npm run lint
npm test
npm run build
npm audit
```

`package-lock.json` is authoritative; use `npm ci` for repeatable installs. The production build writes only to ignored `dist/`.

## Session and API boundary

The typed API client uses `credentials: "same-origin"`, a 10-second default timeout, AbortController cancellation, safe JSON serialization, and generic errors. TanStack Query calls `/api/auth/me` on startup and then `POST /api/auth/session/csrf` to rotate and reacquire a CSRF token after reload. This endpoint validates the `Origin` header against same-origin or explicitly configured CORS origins, requires the HttpOnly session cookie, stores only the CSRF digest, and returns `Cache-Control: no-store`. The CSRF value stays in the in-memory session query cache and is sent in `X-CSRF-Token` for logout. It is not written to localStorage or sessionStorage. A 401 clears the in-memory session and principal-scoped query cache and returns to login; a login 401 does not dispatch a session-expired redirect. Login/logout also clear cached data belonging to a previous principal. A 403 maps to an access-denied message.

The login form uses Zod and React Hook Form for feedback. The backend remains authoritative. API errors are mapped to generic messages for 401, 403, 404, 409, 422, server, network, timeout, and cancellation; response bodies are not displayed. Password recovery UI is an informational handoff until its full frontend flow is integrated.

## Visual system and accessibility

The interface uses a dark, low-glare workspace palette with mint accents, compact data surfaces, clear status labels, and system fonts. Layouts reflow at 1050px, 760px, and 420px; the mobile sidebar becomes a focusable overlay control. Components include semantic headings, navigation landmarks, form labels, visible focus rings, reduced-motion support, accessible status/alert regions, and empty/loading/error states. `jest-axe` checks the public login shell and the shared empty state.

Dashboard metrics and resource tables contain no sample records. Recharts is lazy-loaded and renders an explicit empty state when there are no API points. Create/filter/pagination actions remain unavailable until corresponding backend operations exist; the UI does not claim success for them.

## Scope

This UI is for owned, synthetic, or formally authorized environments only. It does not define target authorization, worker limits, or campaign scope; those checks belong to the backend and future integration stages. The frontend has no Docker or Linux-only dependency and does not require Kali for development.
