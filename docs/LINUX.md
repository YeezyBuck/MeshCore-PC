# MeshCore PC na serwerze z Linuksem (np. maszyna wirtualna w Proxmoksie)

[English version](LINUX.en.md)

Program działa przez całą dobę na serwerze, łączy się z radiem po Bluetooth (BLE), a Ty otwierasz go
w przeglądarce z dowolnego urządzenia w sieci lokalnej: `http://ADRES_SERWERA:8765`.

## 0. Szybka instalacja (skrypt)

Po pobraniu repozytorium (`git clone https://github.com/YeezyBuck/MeshCore-PC.git`) albo rozpakowaniu ZIP-a:

```bash
cd MeshCore-PC          # albo folder z ZIP-a
./install.sh            # zwykła instalacja (jak install.bat w Windowsie); start: ./start.sh
sudo ./install.sh --server --auto-update    # serwer: usługa w tle, start z systemem, hasło, aktualizacje z GitHuba
./uninstall.sh          # odinstalowanie (dane w data/ zostają; --purge-data usuwa i je)
```

Skrypt doinstaluje brakujące pakiety (`apt`: python3, python3-venv, bluez, a z `--auto-update` także git i curl), utworzy
środowisko `venv`, zainstaluje zależności i w trybie `--server` zapyta o hasło do panelu, założy usługę systemd `meshcore`
i wypisze adres do wpisania w przeglądarce. Opcje: `--port N`, `--user NAZWA` (konto usługi), `--no-password`, `--remote none|cloudflare|tailscale|both` (dostęp spoza domu: bez opcji instalator zapyta), `--yes`,
`--service NAZWA`, `--repo URL`. Instalator zna tylko `apt` (Debian, Ubuntu i pochodne); na innych systemach doinstaluj
pakiety ręcznie. Sparowanie radia z PIN-em robisz potem w panelu (Urządzenia → „Paruj (PIN)”).
Sekcje 2–5a poniżej opisują to samo krok po kroku, ręcznie.

## 1. Maszyna wirtualna i Bluetooth

1. Maszyna z Debianem 12 (albo Ubuntu 22.04+). Wystarczy 1 CPU, 1 GB RAM, 8 GB dysku.
2. Bluetooth serwera przekaż do maszyny jako **urządzenie USB** (Proxmox: Hardware → Add → USB Device →
   wybierz adapter Bluetooth po ID producenta i produktu). Wbudowane Bluetooth jest zwykle takim urządzeniem USB.
   Adapter w VM dostaje wyłączność: host przestaje go używać.
3. Radio (LilyGo) ma stać w zasięgu BLE serwera (kilka metrów, bez grubych ścian).

Uwaga: obrazy „cloud” Debiana mają jądro **bez Bluetooth**. W takiej maszynie zainstaluj zwykłe jądro
(`sudo apt install linux-image-amd64`), usuń jądro `*-cloud-*` i zrestartuj. Adaptery z układem Realtek
(np. TP-Link UB500) potrzebują jeszcze firmware: włącz w `/etc/apt/sources.list.d/debian.sources` komponent
`non-free-firmware` i zainstaluj `firmware-realtek`.

## 2. Instalacja

```bash
sudo apt install -y bluez python3-venv git
git clone https://github.com/YeezyBuck/MeshCore-PC.git ~/meshcore && cd ~/meshcore
python3 -m venv venv && venv/bin/pip install -r requirements.txt
```

Moduły `winrt-*` z `requirements.txt` instalują się tylko w Windowsie, na Linuksie są pomijane.

## 3. Hasło (obowiązkowe przy dostępie z sieci)

Program nasłuchuje domyślnie tylko na `127.0.0.1`. Żeby był dostępny z sieci lokalnej, ustaw
`MESHCORE_HOST=0.0.0.0` (poniżej w usłudze). Każde połączenie spoza serwera wymaga wtedy logowania,
a bez ustawionego hasła jest odrzucane. Hasło ustawia się na serwerze:

```bash
venv/bin/python server.py --set-password
```

(co najmniej 12 znaków; kod TOTP można włączyć potem w zakładce „Dostęp zdalny”). Przeglądarka na samym
serwerze (127.0.0.1) nie wymaga logowania.

Sieć lokalną bez logowania można włączyć wyłącznie świadomie, zmienną `MESHCORE_LAN_OPEN=1`. Nie zalecamy.

## 4. Sparowanie radia (jednorazowo, z PIN-em)

Najprościej: zakładka Urządzenia → „Paruj (PIN)” (działa też na Linuksie). Ręcznie, gdyby to nie zadziałało:

```bash
bluetoothctl
  power on
  agent KeyboardOnly
  default-agent
  scan on          # poczekaj na MeshCore-... i skopiuj adres (AA:BB:...)
  scan off
  pair AA:BB:CC:DD:EE:FF    # wpisz PIN pokazany na ekranie radia
  trust AA:BB:CC:DD:EE:FF
  quit
```

Potem dodaj radio w zakładce Urządzenia (skan znajdzie je po BLE) albo wpisz jego adres.
Radio łączy się z jednym klientem BLE naraz, więc telefon i serwer nie mogą używać go jednocześnie.

## 5. Usługa systemowa

`/etc/systemd/system/meshcore.service` (zmień użytkownika i ścieżki):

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

## 5a. Automatyczne aktualizacje (opcjonalnie, zalecane)

Serwer może sam pobierać nowe wersje z GitHuba (gałąź `main`): po każdym `git push` w ciągu kilku minut
instaluje je i restartuje usługę. Gdy nowa wersja nie wstanie, wraca do poprzedniej.

```bash
cd ~/meshcore && git init -q && git remote add origin https://github.com/YeezyBuck/MeshCore-PC.git
git fetch -q origin main && git reset -q --hard origin/main      # nie rusza data/ ani venv/ (są w .gitignore)
sudo cp tools/linux/meshcore-update.service tools/linux/meshcore-update.timer /etc/systemd/system/
echo 'USER ALL=(root) NOPASSWD: /usr/bin/systemctl restart meshcore' | sudo tee /etc/sudoers.d/meshcore-update
sudo systemctl daemon-reload && sudo systemctl enable --now meshcore-update.timer
journalctl -u meshcore-update -n 20     # co robił ostatnio
```

(w pliku `.service` oraz w `sudoers` zamień `meshcore`/`USER` na swojego użytkownika). Wymaga `sudo apt install git curl`.

## 6. Przeniesienie danych z Windowsa

Zatrzymaj program na Windowsie i skopiuj folder `data\` do `~/meshcore/data/` (baza, konfiguracja, kopie).
Adresy radiów w `data/config.json` w Windowsie to adresy MAC; na Linuksie bywają zapisane tak samo
(`AA:BB:...`), a jeśli się różnią, popraw je w zakładce Urządzenia.

## 7. Dostęp spoza domu (opcjonalnie)

Zakładka „Dostęp zdalny” ma dwie niezależne drogi: tunel Cloudflare (`cloudflared` w `bin/` albo w systemie) i Tailscale (prywatna sieć). Instalator zapyta, którą zainstalować (albo `--remote ...`): `cloudflared` pobiera do `bin/`, a Tailscale instaluje oficjalnym skryptem (jako root, po potwierdzeniu) i prosi o zalogowanie linkiem. Sama instalacja niczego nie otwiera: dostęp przez Tailscale włączasz w zakładce („pozwól na dostęp przez Tailscale”, wymaga hasła; dla HTTPS zaznacz też „HTTPS przez Tailscale”). Dodawanie i usuwanie później: `./install.sh --server --remote-only --remote tailscale|cloudflare|both` doinstaluje tylko wybrany dodatek (bez pakietów i restartu usługi), a `./install.sh --server --remote-remove cloudflare|tailscale|both` go usuwa (program Tailscale tylko wtedy, gdy zainstalował go ten instalator: znacznik `data/.installed_by_meshcore.tailscale`; wcześniej zainstalowany Tailscale jest tylko odłączany od MeshCore). `uninstall.sh` pyta, co zrobić z dostępem zdalnym. Zakładka „Dostęp zdalny” potrafi pobrać i usunąć `cloudflared` sama; Tailscale na Linuksie wymaga roota, więc zakładka podaje polecenie. Tunel Cloudflare: Tunel ma osobne,
bezpieczniejsze reguły (zablokowane parowanie, przywracanie kopii itd.). Przy tunelu z kontem (token) wpisz też nazwę hosta
(taką jak w panelu Cloudflare), inaczej tunel się nie uruchomi. Program `cloudflared` może leżeć w `bin/` albo w systemie.
