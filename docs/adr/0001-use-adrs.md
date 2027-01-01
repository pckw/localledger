# 0001 – Record architecture decisions as ADRs

- **Status:** Accepted
- **Date:** 2026-12-19
- **Deciders:** Patrick

## Context

The project is developed over a longer period and partly with coding agents. Decisions on technology and structure should remain traceable so that later changes happen deliberately and not by accident.

## Decision

We record architecture decisions as Architecture Decision Records (ADR) in Markdown format in `docs/adr/`, following the template `0000-template.md`. ADRs are in German, numbered consecutively and versioned in the repository. `AGENTS.md` refers to them so that agents read them before larger changes.

> Note, 2026-12-31: All documentation, including the ADRs, was translated into English. New ADRs are written in English.

## Alternatives considered

- **Decisions only in the concept document** – quickly becomes cluttered, history gets lost.
- **Wiki/external tool** – not next to the code, not readily readable for agents.

## Consequences

- Positive: The reasoning is preserved; agents and humans have a shared reference.
- Negative: Some additional effort for every larger decision.
