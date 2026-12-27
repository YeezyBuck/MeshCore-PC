# MeshCore PC on a Linux server (e.g. a Proxmox virtual machine)

[Wersja polska](LINUX.md)

The program runs around the clock on a server, talks to the radio over Bluetooth LE (BLE), and you open it in a
browser from any device on the local network: `http://SERVER_ADDRESS:8765`.

## 0. Quick install (script)

After downloading the repository (`git clone https://github.com/YeezyBuck/MeshCore-PC.git`) or unpacking the ZIP:

```bash
cd MeshCore-PC          # or the folder from the ZIP
./install.sh            # plain install (like install.bat on Windows); start with ./start.sh
sudo ./install.sh --server --auto-update    # server: background service, starts with the system, password, updates from GitHub
./uninstall.sh          # uninstall (your data in data/ stays; --purge-data removes it too)
```

The script installs missing packages (`apt`: python3, python3-venv, bluez, and with `--auto-update` also git and curl),
creates the `venv` environment, installs the dependencies and, in `--server` mode, asks for the panel password, creates
the `meshcore` systemd service and prints the address to open in a browser. Options: `--port N`, `--user NAME`
(service account), `--no-password`, `--remote none|cloudflare|tailscale|both` (access from outside the home: the installer asks when it is not given), `--yes`, `--service NAME`, `--repo URL`. The installer only knows `apt` (Debian,
Ubuntu and derivatives); on other systems install the packages by hand. You pair the radio with its PIN afterwards in
the panel (Devices → "Pair (PIN)"). Sections 2–5a below describe the same thing step by step, by hand.

## 1. Virtual machine and Bluetooth

1. A machine with Debian 12 (or Ubuntu 22.04+). 1 CPU, 1 GB RAM and 8 GB of disk are enough.
2. Pass the server's Bluetooth to the machine as a **USB device** (Proxmox: Hardware → Add → USB Device → pick the
   Bluetooth adapter by vendor and product ID). Built-in Bluetooth is usually such a USB device. The adapter belongs
   exclusively to the VM: the host stops using it.
3. The radio (LilyGo) must be within BLE range of the server (a few metres, no thick walls).

Note: Debian "cloud" images have a kernel **without Bluetooth**. In such a machine install the regular kernel
(`sudo apt install linux-image-amd64`), remove the `*-cloud-*` kernel and reboot. Adapters with a Realtek chip
(e.g. TP-Link UB500) also need firmware: enable the `non-free-firmware` component in
`/etc/apt/sources.list.d/debian.sources` and install `firmware-realtek`.

## 2. Installation

```bash
sudo apt install -y bluez python3-venv git
git clone https://github.com/YeezyBuck/MeshCore-PC.git ~/meshcore && cd ~/meshcore
python3 -m venv venv && venv/bin/pip install -r requirements.txt
```

The `winrt-*` modules in `requirements.txt` install on Windows only and are skipped on Linux.

## 3. Password (mandatory for network access)

By default the program listens on `127.0.0.1` only. To make it reachable from the local network set
`MESHCORE_HOST=0.0.0.0` (in the service below). Every connection from outside the server then requires a login, and
with no password set it is refused. Set the password on the server:

```bash
venv/bin/python server.py --set-password
```

(at least 12 characters; you can turn on TOTP later in the "Remote access" tab). A browser on the server itself
(127.0.0.1) does not ask for a login.

The local network can be opened without a login only deliberately, with `MESHCORE_LAN_OPEN=1`. We do not recommend it.

## 4. Pairing the radio (once, with a PIN)

Easiest: Devices tab → "Pair (PIN)" (it works on Linux too). By hand, if that does not work:

```bash
bluetoothctl
  power on
  agent KeyboardOnly
  default-agent
  scan on          # wait for MeshCore-... and copy the address (AA:BB:...)
  scan off
  pair AA:BB:CC:DD:EE:FF    # type the PIN shown on the radio's screen
  trust AA:BB:CC:DD:EE:FF
  quit
```

Then add the radio in the Devices tab (the scan finds it over BLE) or type its address.
The radio talks to one BLE client at a time, so a phone and the server cannot use it simultaneously.

## 5. System service

`/etc/systemd/system/meshcore.service` (change the user and paths):

```ini
[Unit]
Description=MeshCore PC
After=network-online.target bluetooth.service
Wants=bluetooth.service

[Service]
User=USER
WorkingDirectory=/home/USER/meshcore
Environment=MESHCORE_HOST=0.0.0.0
ExecStart=/home/USER/meshcore/venv/bin/python server.py
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload && sudo systemctl enable --now meshcore
journalctl -u meshcore -f
```

## 5a. Automatic updates (optional, recommended)

The server can fetch new versions from GitHub (branch `main`) by itself: after each `git push` it installs them
within a few minutes and restarts the service. If the new version does not start, it goes back to the previous one.

```bash
cd ~/meshcore && git init -q && git remote add origin https://github.com/YeezyBuck/MeshCore-PC.git
git fetch -q origin main && git reset -q --hard origin/main      # leaves data/ and venv/ alone (they are in .gitignore)
sudo cp tools/linux/meshcore-update.service tools/linux/meshcore-update.timer /etc/systemd/system/
echo 'USER ALL=(root) NOPASSWD: /usr/bin/systemctl restart meshcore' | sudo tee /etc/sudoers.d/meshcore-update
sudo systemctl daemon-reload && sudo systemctl enable --now meshcore-update.timer
journalctl -u meshcore-update -n 20     # what it did last
```

(in the `.service` file and in `sudoers` replace `meshcore`/`USER` with your user). Needs `sudo apt install git curl`.

## 6. Moving data from Windows

Stop the program on Windows and copy the `data\` folder to `~/meshcore/data/` (database, configuration, backups).
Radio addresses in `data/config.json` on Windows are MAC addresses; on Linux they are often stored the same way
(`AA:BB:...`), and if they differ, fix them in the Devices tab.

## 7. Access from outside your home (optional)

The "Remote access" tab has two independent ways in: the Cloudflare tunnel (`cloudflared` in `bin/` or on the system) and Tailscale (a private network). The installer asks which to install (or use `--remote ...`): it downloads `cloudflared` into `bin/` and installs Tailscale with the official script (as root, after you confirm) and asks you to sign in with a link. Installing opens nothing: you turn on Tailscale access in the tab ("allow access through Tailscale", needs a password; tick "HTTPS through Tailscale" for HTTPS too). Adding and removing later: `./install.sh --server --remote-only --remote tailscale|cloudflare|both` installs only the chosen extra (no packages, no service restart) and `./install.sh --server --remote-remove cloudflare|tailscale|both` removes it (the Tailscale program only if this installer installed it: marker `data/.installed_by_meshcore.tailscale`; a Tailscale you had before is only disconnected from MeshCore). `uninstall.sh` asks what to do with remote access. The Remote access tab can download and remove `cloudflared` by itself; Tailscale on Linux needs root, so the tab shows the command. The Cloudflare tunnel: The tunnel has its
own, stricter rules (pairing, restoring backups etc. are blocked). With a named tunnel (a token) enter the host name
too (the same as in the Cloudflare panel), otherwise the tunnel does not start.
