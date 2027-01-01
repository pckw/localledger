# 0015 – Rename the app to LocalLedger

- **Status:** Proposed
- **Date:** 2027-01-01
- **Deciders:** Patrick

## Context

The app gets an English name: "LocalLedger" instead of "Finanzplaner". The old name is part of the data directory, the database file, environment variables, the token header, backup file names and build artifacts (ADR 0003, 0008, 0009, 0010, 0013). Databases, backups and a Raspberry Pi installation from version 1.0.0 already exist and must keep working.

## Decision

We rename everything users and developers see: app, window title, Python package and command (`localledger`), environment variables (`LOCALLEDGER_…`), token header (`X-LocalLedger-Token`), backup files (`localledger-backup-….sqlite`) and build artifacts.

For existing installations:

- **Data stays where it is.** New installations use the data directory `LocalLedger` and the file `localledger.sqlite`. If there is only a database in the old directory `Finanzplaner`, or only a `finanzplaner.sqlite` in the data directory, the app keeps using it. Nothing is moved or copied.
- **Old backups** can be restored; they are recognized by their content, not by their name.
- **Old environment variables** (`FINANZPLANER_…`) are read if the new one is not set.
- **On the Raspberry Pi**, the service, user, folders and the subpath `/finanzplaner/` keep their names, so an update works as before.

Earlier ADRs are not rewritten and keep the old name.

## Alternatives considered

- **Move the old data directory on first start** – consistent names, but risky while the old version is still open, and the old version would then start with an empty database.
- **Keep all internal names** – least effort, but two names in the code permanently.
- **Rename everything on the Pi as well** – needs a migration of service, user, data, settings and nginx configuration, with little benefit.

## Consequences

- Positive: no migration; the old and the new version can open the same data as long as the database schema is the same.
- Negative: the old name remains in a few places (fallbacks in `config.py`, files for the Raspberry Pi).
- After the update, users of the server mode have to log in again, because the cookie has a new name.
