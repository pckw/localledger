# 0013 – Server mode on the home network with a password

- **Status:** Accepted
- **Date:** 2026-12-28
- **Deciders:** Patrick

## Context

The app is to run on a Raspberry Pi 3 (1 GB RAM, Debian) and be usable in the browser on the home network, but not from the internet. So far, it is a desktop app whose API binds only to `127.0.0.1` (ADR 0004) and whose session token is in the freely accessible `index.html` (ADR 0008). On a network, that is not enough: any device could fetch the page and with it the token.

## Decision

We add a **server mode** `finanzplaner --serve`. The desktop app remains unchanged and still binds only to `127.0.0.1`.

- **Network:** The server listens on all IPv4 addresses (port 8080, `FINANZPLANER_PORT`), not on IPv6, because devices often have public addresses there. Requests from non-private addresses are rejected; systemd filters in addition.
- **Login:** One shared password. Without logging in, only the login page is available, and thus no session token either. Only a scrypt hash is stored, in a separate file in the data directory; it is not part of the backup. The server does not start without a password.
- **Session:** Cookie with `HttpOnly` and `SameSite=Strict`, valid for seven days, in memory only. The token from ADR 0008 is still additionally required for the API and serves as CSRF protection. After five failed attempts, a device is locked out for one minute.
- **Hostnames:** Allowed are IP addresses, the device name with common home network suffixes, and `FINANZPLANER_HOSTNAMES` (protection against DNS rebinding).
- **Distribution:** An archive with the built frontend and source code, installed with uv as a systemd service under its own user. pywebview and GTK are not installed there.
- **HTTP without TLS** on the home network.
- **Backup:** The browser downloads the backup; no copy remains on the server. The native dialog from ADR 0009 still applies to the desktop app. Safety copies made before a restore are still in the `Sicherungen` folder on the server.
- **Subpath (optional):** nginx on the same device distributes `http://raspberrypi/<app>/` to the apps; Finanzplaner is under `/finanzplaner/`. nginx removes the subpath and adjusts redirects; the app uses relative addresses and needs no setting. The real device address arrives via `X-Forwarded-For`; the server trusts this header only from `127.0.0.1`.

## Alternatives considered

- **No password, home network only:** more convenient, but every device and every guest on the Wi-Fi would see all transactions.
- **HTTPS with a self-issued certificate:** protects against eavesdropping, but every device would have to set up the certificate as trusted, otherwise the browser warns. Can be added later.
- **Only via SSH tunnel or VPN:** very secure, but cumbersome on phones and tablets.
- **Login only in the reverse proxy (Basic Auth):** the app would be unprotected on its port and not usable without a proxy.
- **A separate hostname per app** (`finanzplaner.…`): separates apps cleanly in the browser, but needs a DNS server on the home network or entries on every device.
- **Docker or PyInstaller build:** Docker costs memory on the Pi 3, PyInstaller would have to be built on ARM.

## Consequences

- Positive: Usable on all devices on the home network, without a new runtime dependency.
- Negative: The password and transactions travel unencrypted over the home network.
- Negative: Port forwarding, a tunnel or a proxy without `X-Forwarded-For` would weaken the protection; the guide points this out.
- Negative: To the browser, apps under the same hostname are one website. An insecure app there could access the logged-in Finanzplaner.
- There are no separate users. With simultaneous changes, the last one wins. Still only one process accesses the SQLite file (ADR 0003).
- The desktop app and the server have separate data; moving is done via backup and restore (ADR 0009).
- The downloaded backup also travels unencrypted over the home network and is stored unencrypted on the device.
- Follow-up work: logout button, adapt concept 3.4 after acceptance.
