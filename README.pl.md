# MeshCore PC

🇵🇱 **Po polsku** · 🇬🇧 [English](README.md)

**Nieoficjalny** program na komputer do radiowych companionów [MeshCore](https://github.com/meshcore-dev/MeshCore).
Łączy się przez Bluetooth LE, a interfejs pokazuje w przeglądarce pod adresem `http://127.0.0.1:8765`. Robi to, co
aplikacja na telefonie, i dodaje narzędzia do sprawdzania, dlaczego wiadomości dochodzą (albo nie).

Interfejs jest **po polsku i po angielsku** (wybór na górnym pasku).

**Pomoc** jest w programie (zakładka *Pomoc* z wyszukiwarką, przyciski „?” przy trudniejszych funkcjach i okienko *Co nowego* po aktualizacji). Ten sam tekst jest w [instrukcji](docs/MANUAL.pl.md) ([English](docs/MANUAL.md)), generowanej przez `tools/build_manual.py` z `tools/help_src.py`.

## Możliwości

- Wiadomości na kanałach i prywatne, znaczniki nieprzeczytanych i wzmianek, licznik długości w bajtach
- **Pilnowane kontakty:** zaznacz kontakt dzwonkiem, a jego wiadomości prywatne wyskoczą w okienku z polem szybkiej odpowiedzi i statusem doręczenia, z dźwiękiem i powiadomieniem systemowym, gdy karta jest w tle (strona musi być otwarta)
- Informacja o doręczeniu: ACK dla prywatnych (do 5 prób), repeatery, które powtórzyły wiadomość na kanale
- **Kilka companionów naraz**, skanowanie, parowanie PIN-em, dodawanie i usuwanie
- **Każdy klucz to osobna tożsamość:** radia z różnymi kluczami mają osobne historie wiadomości prywatnych (radia z tym samym kluczem mają wspólną); w Kontaktach można wybrać kontakty jednego radia albo wszystkich razem
- **Ten sam klucz, te same kanały:** kanał, który ma jedno z Twoich radiów, jest dopisywany pozostałym radiom z tym samym kluczem, gdy się łączą (w wolne miejsca, nic nie jest nadpisywane); usunięcie kanału w programie usuwa go ze wszystkich. Usunięcie tylko w telefonie nie wystarczy, kanał wróci
- **Baza węzłów:** program zapamiętuje każdy usłyszany węzeł (anonsy są sprawdzane podpisem Ed25519), więc lista i mapa nie są ograniczone do tabeli 350 kontaktów w radiu; pokazuje, które węzły są w radiu, a które tylko w programie, synchronizuje się z radiem i przywraca węzeł do radia jednym kliknięciem
- Kontakty: ulubione, dodawanie z linku lub kodu QR, eksport QR, kopiowanie między urządzeniami
- **Brakujące pozycje uzupełniają się same:** kontakt bez pozycji program szuka w bazie węzłów, a w razie potrzeby w Litescope (wysyłany jest tylko publiczny klucz węzła) i dopisuje pozycję do radia (ulubione zostają tylko w programie). Dodanie kontaktu z linku z analizatora też uzupełnia nazwę, typ i pozycję. Wyłączysz to w karcie Kontakty albo kluczem `auto_position_lookup` w `config.json`
- **Kontakty w radiu:** odczyt i zmiana ustawień auto-dodawania (nadpisywanie najstarszych, typy węzłów, limit hopów, tryb ręczny), porównanie urządzeń obok siebie oraz dziennik zdarzeń radia: zniknięcia kontaktów i kanałów, zapełnienie tabeli kontaktów, restarty radia i potwierdzenie, czy przywrócony kontakt faktycznie został zapisany
- Konfiguracja urządzenia, kanały, zmienne GPS, kopie zapasowe i przywracanie
- Repeatery: status, sąsiedzi, logowanie, komendy, kopia konfiguracji, wykresy szumu i błędów CRC (24 h i 1 h) oraz **mapa cieplna zakłóceń** wg godziny i dnia tygodnia
- Opcjonalny **bot na kanale** (domyślnie wyłączony): `!ping`, `!path`, `!status`, `!czas`, `!help` na wybranym kanale, z limitami i ochroną przed pętlą
- **Wyszukiwarka wiadomości** w całej historii (słowa, nadawca, daty; otwiera rozmowę w miejscu wiadomości)
- **Topologia**: graf „kto kogo słyszy” z dziennika odbioru, z zaznaczonymi kluczowymi repeaterami; na mapie można go **animować** (impulsy na żywo wzdłuż drogi każdego odebranego pakietu) i **odtworzyć historię** dziennika przyspieszoną
- **Mapa** kontaktów słyszanych przez twoje radio: działa całkowicie offline (siatka, skala, okręgi odległości) albo z opcjonalnym tłem OpenStreetMap / OpenTopoMap / CARTO; filtry typu, czasu ostatniego odbioru i ulubionych; zapisane trasy i trasy wpisane ręcznie rysowane na mapie
- **Zasięg odbioru** na mapie: kogo słyszą Twoje radia bezpośrednio, kolor wg najlepszego SNR, grubość linii wg liczby pakietów, z dziennika odbioru i listy sąsiadów repeatera; znacznik zmiany (np. nowa antena) pozwala porównać zasięg przed i po
- Ping, wykrywanie trasy, trace przez wybrane repeatery, dziennik odbioru z linkami do analizatorów pakietów
- Opcjonalny **dostęp zdalny** przez tunel Cloudflare, włączany na żądanie, chroniony hasłem i TOTP
- Karta **Aktualizacje**: porównuje pliki programu z repozytorium na GitHub (po sumach plików, bez gita) i po potwierdzeniu instaluje nową wersję instalatorem (kopia poprzedniej wersji, dane zostają, cofnięcie przy błędzie). Tylko Windows; nigdy zdalnie

## Zrzuty ekranu

Wszystkie zrzuty pokazują **zmyślone dane demonstracyjne** (`python tools/demo_server.py`), nie prawdziwą sieć.

<p align="center">
  <img src="docs/screenshots/pl-messages-channel.jpg" width="49%" alt="Wiadomości na kanale ze statusem doręczenia: które repeatery je powtórzyły">
  <img src="docs/screenshots/pl-messages-direct.jpg" width="49%" alt="Wiadomości prywatne z ACK, ponowieniami i przyciskiem ponowienia">
</p>
<p align="center">
  <img src="docs/screenshots/pl-repeaters.jpg" width="49%" alt="Status repeatera oraz wykresy szumu i błędów">
  <img src="docs/screenshots/pl-paths-ping.jpg" width="49%" alt="Ping i trace przez wybrane repeatery, z wyszukiwaniem na liście">
</p>
<p align="center">
  <img src="docs/screenshots/pl-network-map.jpg" width="49%" alt="Warstwa sieci na mapie: kto kogo słyszy, kolor to SNR, grubość to liczba pakietów">
  <img src="docs/screenshots/pl-interference.jpg" width="49%" alt="Mapa cieplna zakłóceń wg godziny i dnia tygodnia">
</p>
<p align="center">
  <img src="docs/screenshots/pl-search.jpg" width="49%" alt="Wyszukiwarka wiadomości z podświetlonymi trafieniami">
</p>
<p align="center">
  <img src="docs/screenshots/pl-map-offline.jpg" width="49%" alt="Mapa w trybie offline: siatka, okręgi odległości i zapisana trasa z radia">
  <img src="docs/screenshots/pl-map-osm.jpg" width="49%" alt="Ta sama mapa z tłem OpenStreetMap (opcjonalnie)">
</p>
<p align="center">
  <img src="docs/screenshots/pl-contacts.jpg" width="49%" alt="Kontakty: ulubione, kody QR, dodawanie z linku">
  <img src="docs/screenshots/pl-devices.jpg" width="49%" alt="Urządzenia: parowanie, konfiguracja, kanały, kopie zapasowe">
</p>
<p align="center">
  <img src="docs/screenshots/pl-mobile.jpg" width="30%" alt="Widok dopasowany do telefonu">
</p>

## Wymagania

- Komputer z Bluetooth LE i **Python 3.11 lub nowszy**
- Co najmniej jedno radio z firmware MeshCore **companion BLE**
- Program powstał i był testowany na **Windows 11** z Pythonem 3.14, Heltec V4 i LilyGo T3-S3, firmware v1.18.0.
  Linux (Debian/Ubuntu, także jako serwer działający całą dobę) działa i ma instalator; macOS jest **nieprzetestowany**

## Instalacja i uruchomienie

### Windows (instalator)

Pobierz repozytorium (Code → Download ZIP albo `git clone https://github.com/YeezyBuck/MeshCore-PC.git`), rozpakuj i kliknij dwukrotnie
**`install.bat`**. Nie potrzeba praw administratora. Instalator:

- sprawdza **Pythona 3.11+ (64-bit)** i za twoją zgodą instaluje go dla bieżącego użytkownika (przez `winget` albo oficjalnym instalatorem
  z python.org po sprawdzeniu sumy SHA256 i podpisu);
- pozwala **wybrać folder instalacji** (domyślnie `%LOCALAPPDATA%\Programs\MeshCore-PC`);
- tworzy środowisko Python i instaluje biblioteki;
- opcjonalnie pobiera `cloudflared` (tylko do dostępu zdalnego; suma kontrolna i podpis są sprawdzane);
- tworzy skrót w menu Start (opcjonalnie na pulpicie) i wpis w *Aplikacje i funkcje*.

**Jeśli jest wcześniejsza instalacja**, instalator ją znajduje i aktualizuje w miejscu. Twoje dane (ustawienia, baza, kopie, klucze) leżą w
folderze `data` i **zostają**. Przed zmianami sprawdza, czy **baza i konfiguracja wymagają aktualizacji**, pokazuje zmiany, robi kopię w
`data\upgrade_backup`, wykonuje je i odmawia ruszania danych zapisanych przez *nowszą* wersję. Zachowuje też kopię **poprzedniej wersji programu** (3 ostatnie, w
`upgrade_backup_program`), a gdy w trakcie aktualizacji coś się nie powiedzie, **sam cofa zmiany**: pliki programu, biblioteki i, jeśli
migracja danych już ruszyła, bazę i konfigurację. Gdy znajdzie dane wcześniejszej instalacji, a
wybierzesz nowy folder, pyta, czy użyć ich w miejscu, skopiować, czy zacząć od zera. Nowa instalacja tworzy świeże dane. Odinstalowanie:
*Aplikacje i funkcje* albo `uninstall.bat`; dane zostają, chyba że poprosisz o ich usunięcie.

Bez pytań: `install.bat -Silent -InstallDir D:\MeshCore [-DataDir D:\MeshCoreData] [-ReuseData inplace|copy|new] [-DesktopShortcut] [-Remote none|cloudflare|tailscale|both]` (`-InstallCloudflared` nadal działa i znaczy `-Remote cloudflare`).
Szczegóły: `powershell Get-Help .\tools\install.ps1 -Detailed`.

### Linux (Debian/Ubuntu)

```sh
./install.sh                                # zwykła instalacja w tym folderze, start: ./start.sh
sudo ./install.sh --server --auto-update    # serwer całodobowy: usługa systemd, dostęp z sieci z hasłem, autoaktualizacja
```

Szczegóły (maszyna w Proxmoksie, Bluetooth, odinstalowanie): [docs/LINUX.md](docs/LINUX.md).

### Bez instalatora / macOS (nieprzetestowane)

W Windows można też raz uruchomić `install.bat`, a potem `start.bat`. Ręcznie:

```sh
python3 -m venv venv
venv/bin/pip install -r requirements.txt
venv/bin/python server.py
```

Pierwsze uruchomienie samo tworzy folder `data/` z pustą konfiguracją i bazą. Niczego nie trzeba edytować ręcznie.

## Pierwsze kroki

1. Rozłącz telefon od radia (BLE obsługuje jednego klienta naraz).
2. Otwórz kartę **Urządzenia** i naciśnij **Szukaj urządzeń BLE**.
3. Wpisz PIN z ekranu radia, naciśnij **Paruj (PIN)**, potem **Dodaj**.
4. Poczekaj, aż kropka przy urządzeniu zmieni się na zieloną. Wczytanie kilkuset kontaktów chwilę trwa.

Działający program trzyma połączenia Bluetooth, więc telefon nie połączy się wtedy z tymi samymi radiami.

## Ustawienia opcjonalne

`data/config.json` (przed edycją zatrzymaj program):

| Klucz | Znaczenie |
|---|---|
| `port` | lokalny port strony, domyślnie `8765` |
| `home` | `{"lat": 0.0, "lon": 0.0}` punkt odniesienia dla odległości; puste = pozycja zapisana w wybranym urządzeniu |
| `rpt_name` | nazwa kontaktu twojego domyślnego repeatera |
| `bot_channel` | zapasowy numer kanału dla karty **Testy**, używany tylko, gdy lista kanałów radia nie jest jeszcze wczytana (karta szuka kanału o nazwie `#bot`, gdziekolwiek stoi) |
| `sample_every_s` | co ile sekund zapisywać próbki szumu i liczników błędów |
| `auto_position_lookup` | `true` (domyślnie): kontaktom bez pozycji program szuka pozycji w Litescope i dopisuje ją do radia; `false` to wyłącza |

Karta **Testy** wysyła wiadomość na ten kanał i szuka odpowiedzi bota ze wzmianką o tobie. Boty i ich komendy
różnią się między sieciami. Pamiętaj, że to nadawanie na prawdziwym, wspólnym kanale radiowym.

## Dostęp zdalny (opcjonalnie)

Pobierz `cloudflared` z [oficjalnych wydań](https://github.com/cloudflare/cloudflared/releases) do folderu `bin/`
(Windows: `bin\cloudflared.exe`) albo zainstaluj w systemie. Na karcie **Dostęp zdalny** ustaw hasło (włącz też
TOTP) i naciśnij **Włącz dostęp zdalny**. Najpierw przeczytaj [SECURITY.md](SECURITY.md).

**Tailscale** (prywatna sieć, bez publicznego adresu) jest alternatywą albo dodatkiem. Wybierz go w instalatorze
(`install.bat`/`install.sh` zapytają; bez pytań: `-Remote tailscale|both` w Windowsie, `--remote tailscale|both` na Linuksie)
albo zainstaluj Tailscale sam. Na karcie **Dostęp zdalny** zaznacz *pozwól na dostęp przez Tailscale* (wymaga hasła; domyślnie
wyłączone, więc sama instalacja Tailscale niczego nie otwiera). Dla HTTPS zaznacz *HTTPS przez Tailscale*. Żądania przez
Tailscale mają te same zasady co tunel (hasło, blokady trybu bezpiecznego) i nie wymagają włączonego tunelu Cloudflare.

**Dodawanie i usuwanie później.** Na karcie **Dostęp zdalny**: *Zainstaluj cloudflared* / *Usuń cloudflared* (pobranie z oficjalnego wydania na GitHubie
do `bin/`, z sumą SHA256 i, w Windowsie, podpisem Cloudflare; bez uprawnień administratora) oraz, w Windowsie, *Zainstaluj Tailscale (winget)*
(Windows poprosi o zgodę administratora), *Odłącz od MeshCore* i *Odinstaluj Tailscale*. Na Linuksie instalacja Tailscale wymaga roota, więc karta
podaje polecenie. Z wiersza poleceń: `./install.sh --remote-only --remote tailscale|cloudflare|both` (na serwerze dodaj `--server`)
i `./install.sh --remote-remove cloudflare|tailscale|both`; w Windowsie `install.bat -RemoteOnly -Remote ...` i `install.bat -RemoveRemote ...`.
Sam program Tailscale usuwamy tylko wtedy, gdy zainstalował go nasz instalator (znacznik w `data/`); Tailscale, który miałeś wcześniej, jest tylko
odłączany od MeshCore (dostęp wyłączony, HTTPS serve zdjęty). `uninstall.sh` / `uninstall.bat` pytają, co zrobić z dostępem zdalnym.

## Twoje dane zostają u ciebie

Konfiguracja, adresy urządzeń, historia, dziennik odbioru, kopie i sekrety są tylko w `data/`, który jest wpisany
do [.gitignore](.gitignore). Repozytorium zawiera sam program. Kopie robione z kluczem prywatnym zawierają
tożsamość radia: pilnuj ich.

## Testy

```sh
venv\Scripts\python.exe selftest_remote.py   # testy zabezpieczeń, bez radia i internetu
venv\Scripts\python.exe selftest.py          # wymaga działającego programu i połączonych urządzeń; można dodać --radio
venv\Scripts\python.exe tools\check_i18n.py  # kompletność tłumaczeń
```

Aby obejrzeć interfejs bez radia: `python tools/demo_server.py` (zmyślone dane, port 8790). Zrzuty powyżej odświeża
`node tools/screenshots.mjs` (potrzebuje Node.js 22+ i Edge lub Chrome).

## Tłumaczenia

Kluczem jest polski tekst w kodzie; tłumaczenia leżą w `web/lang/<kod>.json` i są wspólne dla strony i serwera.
Nowy język: skopiuj `en.json`, przetłumacz wartości, dodaj kod do `names` i do sprawdzenia języka w
[web/i18n.js](web/i18n.js), dopisz plik do `PUBLIC_PATHS` w `remote.py` i uruchom `tools/check_i18n.py`.

## Sprawy prawne

[Licencja MIT](LICENSE) · [Współtworzenie](CONTRIBUTING.md) · [Bezpieczeństwo](SECURITY.md). Cudze pakiety: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Program jest udostępniany
bez gwarancji. Za pracę radia zgodną z prawem (częstotliwość, moc, czas nadawania) i zasadami sieci odpowiadasz ty.
Projekt nie jest związany z projektem MeshCore.
