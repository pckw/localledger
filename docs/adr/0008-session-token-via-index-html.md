# 0008 – Passing the session token via the served index.html

- **Status:** Accepted
- **Date:** 2026-12-19
- **Deciders:** Patrick

## Context

The local API requires a random session token in the `X-Finanzplaner-Token` header with every request (ADR 0004, concept 3.4). This prevents other websites in the browser from using the API on `127.0.0.1`. The frontend has to learn the token at startup, both in the desktop window (pywebview) and in development mode with the Vite dev server.

## Decision

The backend generates a new random token at every start and inserts it into a placeholder when serving `index.html`:

```html
<meta name="finanzplaner-token" content="__FINANZPLANER_TOKEN__" />
```

The frontend reads the meta tag and sends the value as `X-Finanzplaner-Token`. The static files (JavaScript, CSS) need no token; `index.html` is served with `Cache-Control: no-store`.

In development mode (`uv run finanzplaner --dev`), Vite serves the page, so the placeholder remains in place. The backend then uses a fixed token from the environment variable `FINANZPLANER_DEV_TOKEN` (default `finanzplaner-dev`), and the Vite proxy adds it to the header of all `/api` requests.

## Alternatives considered

- **Passing it via the pywebview JS interface** – the token never travels over HTTP, but the frontend depends on pywebview, does not work in the browser without additional code, and the interface is only ready after loading.
- **Token in the URL fragment** (`/#token=…`) – simple, but the token is briefly in the URL and has to be removed by the frontend.
- **HttpOnly cookie with SameSite=Strict** – invisible to JavaScript, but changes the header approach, needs additional CSRF protection and makes the dev proxy more complicated.

## Consequences

- Positive: Simple, independent of pywebview, works the same in the window and in the browser, no race during loading.
- The token is in the page source. Other websites can request the page but cannot read the response without CORS permission; the host check (only `127.0.0.1`/`localhost`) prevents DNS rebinding. The token is new for every start.
- In development mode, the token is fixed and known. The dev server also binds only to `127.0.0.1`; if you like, set `FINANZPLANER_DEV_TOKEN` to a value of your own.
