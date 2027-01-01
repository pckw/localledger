# LocalLedger on the Raspberry Pi

LocalLedger runs as a service on the Pi and can be reached in the browser on the home network, protected by a password ([ADR 0013](adr/0013-server-mode-on-home-network.md)).

Requirements: Raspberry Pi 3 or newer with **64-bit** Debian or Raspberry Pi OS (`getconf LONG_BIT` prints `64`), SSH access and a user with `sudo`. During installation, the Pi downloads Python and libraries from the internet; it needs no internet access in operation.

In the commands, replace `benutzer` and `raspberrypi` with your own user and the hostname or IP address of the Pi.

The service, its user, its folders and the subpath on the Pi are still called `finanzplaner`, the former name of the app, so that existing installations can be updated ([ADR 0015](adr/0015-rename-to-localledger.md)).

## 1. Build the package on the Mac and copy it

In the project folder:

```bash
./deploy/raspberry-pi/paket.sh
```

```bash
scp deploy/raspberry-pi/dist/localledger-server.tar.gz benutzer@raspberrypi:
```

The frontend is built on the Mac because the Pi 3 is short on memory for that.

## 2. Install on the Pi

```bash
ssh benutzer@raspberrypi
```

Then on the Pi:

```bash
tar -xzf localledger-server.tar.gz
```

```bash
sudo ./localledger-server/install.sh
```

The script asks for a new password (at least 10 characters), sets up autostart and prints the address at the end, e.g. `http://192.168.178.50:8080/`. Usually `http://raspberrypi.local:8080/` works as well.

To keep the address the same, configure the router to always assign the same IPv4 address to the Pi.

## 3. Transfer data from the Mac

1. In the desktop app, save a backup under "Sicherung" (backup).
2. Log in to the Pi in the browser, open "Sicherung" and restore the file.

After that, work only on the Pi. The desktop app and the Pi have separate databases and do not synchronize.

## 4. Not reachable from the internet

- Set up **no port forwarding** and no "exposed host" for the Pi in the router. Keep automatic port forwarding (UPnP) switched off for the Pi.
- In addition, the service listens on IPv4 only. The app and systemd only accept connections from private addresses (`10.x`, `172.16–31.x`, `192.168.x`).
- Do not put a tunnel or any proxy other than the one from step 5 in front of it: otherwise all requests would appear to come from the home network.

To check: switch off Wi-Fi on your phone and open `http://<public-IP>:8080/`. No page may appear.

The connection on the home network is **not encrypted** (HTTP). Anyone who can eavesdrop on the same network sees the password and the transactions. So use a password that is not used anywhere else, and only let guests onto the guest Wi-Fi.

## 5. Set up a subpath (optional)

After this, the app is available at `http://raspberrypi/finanzplaner/`, and further apps can get their own subpaths. nginx accepts the requests on port 80 and forwards them.

1. Repeat steps 1 and 2 with the current version. Older versions of the app do not work under a subpath.
2. On the Pi, check whether port 80 is free. The command may only print the header line:

   ```bash
   sudo ss -ltnp 'sport = :80'
   ```

3. Install nginx:

   ```bash
   sudo apt-get install -y nginx
   ```

4. Copy the configuration from the unpacked package:

   ```bash
   sudo cp -r ~/localledger-server/nginx/heimnetz.d /etc/nginx/
   ```

   ```bash
   sudo cp ~/localledger-server/nginx/heimnetz /etc/nginx/sites-available/heimnetz
   ```

5. Enable the new site and disable the nginx example site:

   ```bash
   sudo ln -s /etc/nginx/sites-available/heimnetz /etc/nginx/sites-enabled/heimnetz
   ```

   ```bash
   sudo rm /etc/nginx/sites-enabled/default
   ```

6. Check and apply. The second part only runs if the check succeeds:

   ```bash
   sudo nginx -t && sudo systemctl reload nginx
   ```

7. Open `http://raspberrypi/finanzplaner/` in the browser and log in.

The old address with `:8080` keeps working. If `/etc/default/finanzplaner` contains a different port, it must also be set in `/etc/nginx/heimnetz.d/finanzplaner.conf`.

### Further apps

Create one file per app, e.g. `/etc/nginx/heimnetz.d/notizen.conf` for an app on port 8090:

```nginx
location = /notizen {
    return 301 /notizen/;
}

location /notizen/ {
    proxy_pass http://127.0.0.1:8090/;
    proxy_redirect / /notizen/;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $remote_addr;
}
```

Then run `sudo nginx -t && sudo systemctl reload nginx`. Not every app can cope with a subpath. Often there is a setting for it called "Base URL" or "Base Path". Some apps then expect the subpath to be kept: in that case, write `proxy_pass` without the trailing slash and omit `proxy_redirect`.

To the browser, all apps under `http://raspberrypi/` are one website. An insecure app could therefore access the logged-in LocalLedger. So only install apps here that you trust.

## Operation

| Task | Command on the Pi |
|---|---|
| Status | `systemctl status finanzplaner` |
| Messages | `sudo journalctl -u finanzplaner -n 50` |
| Restart | `sudo systemctl restart finanzplaner` |
| Change password | `sudo /opt/finanzplaner/bin/finanzplaner-passwort` |
| Change port or hostnames | `sudo nano /etc/default/finanzplaner`, then restart |

A new login is required after a restart and after seven days. After five wrong passwords, the device is locked out for one minute.

**Updating:** Repeat steps 1 and 2. Data and password are kept; the script makes a copy of the database beforehand.

**Backup:** In the browser, under "Sicherung", click "Sicherung herunterladen" (download backup). The file ends up in the device's download folder; no copy remains on the Pi. SD cards fail, so download a backup regularly and keep it in a safe place. The file is not encrypted.

The automatic copies made before a restore and before an update are on the Pi under `/var/lib/finanzplaner/Sicherungen/`.

**Removing:** `sudo systemctl disable --now finanzplaner`, then delete `/etc/systemd/system/finanzplaner.service`, `/etc/default/finanzplaner` and `/opt/finanzplaner`. The data is in `/var/lib/finanzplaner`.
