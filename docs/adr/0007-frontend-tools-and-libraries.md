# 0007 – Frontend tools and libraries

- **Status:** Accepted
- **Date:** 2026-12-19
- **Deciders:** Patrick

## Context

ADR 0004 specifies React + TypeScript with Vite. The concept (section 3.2) names further building blocks only as a suggestion and defers the exact selection to the project setup (AP0). During setup, two points emerged that need a decision:

- The current Vite template uses **oxlint** instead of ESLint. The concept and AGENTS.md call for ESLint.
- **TypeScript 7** (the new version written in Go) is not yet supported by `typescript-eslint` (supported up to `< 6.1`). Type-aware linting (e.g. forbidding `any`, unsafe assignments) needs `typescript-eslint`, however.

## Decision

Tools (implemented in AP0):

- **pnpm** as the package manager, version pinned via `packageManager` in `frontend/package.json`
- **Vite** as build tool and dev server, `base: './'`, so that the backend can serve the build
- **TypeScript 6.0** in `strict` mode; switch to TypeScript 7 as soon as `typescript-eslint` supports it
- **ESLint** (flat config) with `typescript-eslint` (`strictTypeChecked`), `eslint-plugin-react-hooks` and `eslint-plugin-react-refresh`; `no-explicit-any` as an error
- **Vitest** with **jsdom** and **Testing Library** for component tests
- Node.js 24 (LTS) in CI

Libraries for later work packages (added with the respective package):

- **TanStack Query** for server state (AP8 onwards)
- **TanStack Table** for the transaction list (AP9)
- **Apache ECharts** for charts (AP10)
- **Mantine** as the component kit (AP8 onwards)
- **openapi-typescript** for generating the API types (`pnpm gen:api`, AP6)

## Alternatives considered

- **oxlint (Vite template default)** – very fast and compatible with TypeScript 7, but without full type-aware linting; deviates from the concept.
- **TypeScript 7 + ESLint without type information** – latest compiler version, but weaker lint rules (e.g. no check for unsafe use of `any`).
- **npm instead of pnpm** – no additional installation needed, but slower; the concept and AGENTS.md call for pnpm.
- **MUI / Chakra instead of Mantine**, **Recharts instead of ECharts** – possible; Mantine and ECharts cover table surroundings, forms and charts with little effort of our own.

## Consequences

- Positive: Strict type and lint checks from the first frontend code; the tools match the concept and AGENTS.md.
- Negative: TypeScript stays on 6.0 for now; switching to 7 later is a small step of its own.
- pnpm must be installed locally (e.g. `npm install -g pnpm` or Homebrew), since newer Node versions no longer ship Corepack.
