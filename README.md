# MeshCore PC

🇬🇧 **English** · 🇵🇱 [Po polsku](README.pl.md)

An **unofficial** desktop client for [MeshCore](https://github.com/meshcore-dev/MeshCore) companion radios. It
connects over Bluetooth LE and shows its interface in your web browser at `http://127.0.0.1:8765`. It does what the
phone app does and adds tools for finding out why your messages do (or do not) get through.

The interface is available in **English and Polish** (selector in the top bar).

## Features

- Channel and direct messages, unread and mention markers, byte-accurate length counter
- **Watched contacts:** mark a contact with the bell and its direct messages pop up in a window with a quick-reply box and delivery status, with a sound and a system notification when the tab is in the background (the page has to be open)
- Delivery information: ACK for direct messages (up to 5 tries), repeaters that repeated a channel message
- **Several companions at once**, scan, PIN pairing, add and remove
- **Each key is a separate identity:** radios with different keys have separate direct-message histories (radios sharing a key share one); the Contacts tab can show the contacts of one chosen radio or of all of them together
- **Same key, same channels:** a channel that one of your radios has is added to your other radios with the same key when they connect (into free slots, nothing is overwritten); deleting a channel in the program removes it from all of them. Deleting it only on the phone is not enough, it will come back
- **Node database:** remembers every node it hears (adverts are checked against their Ed25519 signature), so the list and the map are not limited to the radio's 350-contact table; shows which nodes are in the radio and which only in the program, syncs with the radio, and restores a node to the radio with one click
- Contacts: favourites, adding by link or QR code, QR export, copying between devices
- **Missing positions are filled in automatically:** a contact without a position is looked up in the node database and, if needed, on Litescope (only the node's public key is sent), and the position is written to the radio (favourites are kept in the program only). Adding a contact from an analyzer link also completes its name, type and position. Can be switched off in the Contacts tab or with `auto_position_lookup` in `config.json`
- **Contacts in the radio:** read and change the radio's auto-add settings (overwrite oldest, node types, hop limit, manual mode), compare your devices side by side, and keep a log of radio events: contacts or channels that disappeared, the contact table filling up, radio restarts, and whether a restored contact was really saved
- Device configuration, channels, GPS variables, backup and restore
- Repeaters: status, neighbours, login, commands, configuration copy, noise and CRC error charts
- **Map** of the contacts your radio has heard: works fully offline (grid, scale, distance rings) or with an optional OpenStreetMap / OpenTopoMap / CARTO background; filters by type, last heard and favourites; stored paths and typed routes drawn on the map
- **Reception range** on the map: who your radios hear directly, coloured by the best SNR with line width by packet count, from the receive log and the repeater's neighbour list; set a change marker (e.g. a new antenna) and compare before and after
- Ping, path discovery, trace through chosen repeaters, receive log with links to packet analyzers
- Optional **remote access** through a Cloudflare tunnel, started on demand, protected by password and TOTP
- **Updates** tab: compares the program files with the GitHub repository (by file checksums, no git needed) and, after your confirmation, installs the new version with the installer (backup of the previous version, your data kept, rollback on error). Windows only; never available over remote access

## Screenshots

All screenshots show **made-up demo data** (`python tools/demo_server.py`), not a real network.

<p align="center">
  <img src="docs/screenshots/en-messages-channel.jpg" width="49%" alt="Channel messages with delivery status: which repeaters repeated them">
  <img src="docs/screenshots/en-messages-direct.jpg" width="49%" alt="Direct messages with ACK, retries and a retry button">
</p>
<p align="center">
  <img src="docs/screenshots/en-repeaters.jpg" width="49%" alt="Repeater status and noise / error charts">
  <img src="docs/screenshots/en-paths-ping.jpg" width="49%" alt="Ping and trace through chosen repeaters, with list search">
</p>
<p align="center">
  <img src="docs/screenshots/en-map-offline.jpg" width="49%" alt="Map in offline mode: grid, distance rings and a stored path drawn from the radio">
  <img src="docs/screenshots/en-map-osm.jpg" width="49%" alt="The same map with an OpenStreetMap background (optional)">
</p>
<p align="center">
  <img src="docs/screenshots/en-contacts.jpg" width="49%" alt="Contacts: favourites, QR codes, adding by link">
  <img src="docs/screenshots/en-devices.jpg" width="49%" alt="Devices: pairing, configuration, channels, backups">
</p>
<p align="center">
  <img src="docs/screenshots/en-mobile.jpg" width="30%" alt="Phone-sized layout">
</p>

## Requirements

- A computer with Bluetooth LE and **Python 3.11 or newer**
- One or more radios with MeshCore **companion BLE** firmware
- Developed and tested on **Windows 11** with Python 3.14, Heltec V4 and LilyGo T3-S3, firmware v1.18.0.
  Linux and macOS are **untested**; pairing from inside the app works on Windows only (elsewhere pair the radio
  with your system tools first)

## Install and run

### Windows (installer)

Download the repository (Code → Download ZIP, or `git clone https://github.com/YeezyBuck/MeshCore-PC.git`), unpack it and
double-click **`install.bat`**. No administrator rights are needed. The installer:

- checks for **Python 3.11+ (64-bit)** and, with your consent, installs it for the current user (via `winget`, or the official
  installer from python.org after checking its SHA256 and signature);
- lets you **choose the install folder** (default `%LOCALAPPDATA%\Programs\MeshCore-PC`);
- creates the Python environment and installs the libraries;
- optionally downloads `cloudflared` (only for remote access; checksum and signature are verified);
- creates a Start menu shortcut (optional desktop one) and an entry in *Apps & features*.

**If a previous installation exists**, the installer finds it and updates it in place. Your data (settings, database, backups, keys) lives
in the `data` folder and is **kept**. Before changing anything it checks whether the **database and configuration need updating**, shows the
changes, makes a copy in `data\upgrade_backup`, applies them, and refuses to touch data written by a *newer* version. It also keeps a copy of the **previous program version** (last 3, in
`upgrade_backup_program`) and, if anything fails during the update, **rolls back automatically**: program files, libraries and, if the data
migration had already started, the database and configuration. If it finds data of a
previous installation but you pick a new folder, it asks whether to use that data in place, copy it, or start fresh. A new installation creates
fresh data. Uninstall from *Apps & features* or with `uninstall.bat`; your data is kept unless you ask to delete it.

Unattended: `install.bat -Silent -InstallDir D:\MeshCore [-DataDir D:\MeshCoreData] [-ReuseData inplace|copy|new] [-DesktopShortcut] [-InstallCloudflared]`.
Details: `powershell Get-Help .\tools\install.ps1 -Detailed`.

### Without the installer / Linux / macOS (untested)

On Windows you can also run `install.bat` once and then `start.bat`. Manually:

```sh
python3 -m venv venv
venv/bin/pip install -r requirements.txt
venv/bin/python server.py
```

The first start creates the `data/` folder with an empty configuration and database. Nothing has to be edited by hand.

## First steps

1. Disconnect your phone from the radio (BLE allows one client at a time).
2. Open the **Devices** tab, press **Scan for BLE devices**.
3. Enter the PIN shown on the radio, press **Pair (PIN)**, then **Add**.
4. Wait until the dot next to the device turns green. Loading a few hundred contacts takes a while.

While the program runs it keeps the Bluetooth connections, so the phone cannot connect to the same radios.

## Optional settings

`data/config.json` (stop the program before editing):

| Key | Meaning |
|---|---|
| `port` | local web port, default `8765` |
| `home` | `{"lat": 0.0, "lon": 0.0}` reference point for distances; empty = position stored in the selected device |
| `rpt_name` | name of your default repeater contact |
| `bot_channel` | fallback channel index for the **Tests** tab, used only while the radio's channel list is not loaded yet (the tab looks for the channel named `#bot`, wherever it sits) |
| `sample_every_s` | how often noise and error counters are sampled |
| `auto_position_lookup` | `true` (default): contacts without a position are looked up on Litescope and the position is written to the radio; `false` turns it off |

The **Tests** tab sends a message on that channel and looks for a reply from a bot that mentions you. Such bots and
their commands differ between networks. Remember that it transmits on a real, shared radio channel.

## Remote access (optional)

Download `cloudflared` from the [official releases](https://github.com/cloudflare/cloudflared/releases) into the
`bin/` folder (Windows: `bin\cloudflared.exe`) or install it on your system. Set a password in the **Remote access**
tab (enable TOTP too) and press **Enable remote access**. Read [SECURITY.md](SECURITY.md) first.

## Your data stays yours

Configuration, device addresses, history, receive log, backups and secrets are stored only in `data/`, which is
listed in [.gitignore](.gitignore). The repository contains the program only. Backups made with the private key
option contain your radio identity: keep them safe.

## Tests

```sh
venv\Scripts\python.exe selftest_remote.py   # security tests, no radio and no internet needed
venv\Scripts\python.exe selftest.py          # needs the running program and connected devices; add --radio
venv\Scripts\python.exe tools\check_i18n.py  # translation completeness
```

To try the interface without a radio: `python tools/demo_server.py` (made-up data, port 8790). The screenshots above are
regenerated with `node tools/screenshots.mjs` (needs Node.js 22+ and Edge or Chrome).

## Translations

Polish text in the source is the key; translations are in `web/lang/<code>.json`, shared by the page and the server.
To add a language, copy `en.json`, translate the values, add the code to `names` and to the language check in
[web/i18n.js](web/i18n.js), add the file to `PUBLIC_PATHS` in `remote.py`, and run `tools/check_i18n.py`.
Source code comments are mostly in Polish.

## Legal

[MIT License](LICENSE) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md). Third-party packages: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The software is
provided without warranty. You are responsible for operating your radios according to the law in your country
(frequency, power, duty cycle) and the rules of the network you use. Not affiliated with the MeshCore project.
