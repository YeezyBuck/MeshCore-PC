# Third-party software / Cudze oprogramowanie

This repository contains no third-party source code and no third-party binaries. The packages below are
downloaded by `pip` from [requirements.txt](requirements.txt) and stay under their own licenses.

To repozytorium nie zawiera cudzego kodu ani cudzych programów. Poniższe pakiety pobiera `pip` na podstawie
[requirements.txt](requirements.txt); obowiązują ich własne licencje.

| Package / pakiet | Purpose / do czego | License / licencja | Source |
|---|---|---|---|
| meshcore | MeshCore companion protocol | MIT | https://github.com/meshcore-dev/meshcore_py |
| aiohttp | web server and WebSocket | Apache-2.0 AND MIT | https://github.com/aio-libs/aiohttp |
| bleak | Bluetooth Low Energy | MIT | https://github.com/hbldh/bleak |
| segno | QR code generator | BSD-3-Clause | https://github.com/heuer/segno |
| PyWinRT (`winrt-*`, Windows only) | BLE pairing with a PIN | MIT | https://github.com/pywinrt/pywinrt |

`pip` also installs the dependencies of these packages, each under its own license.
`pip` instaluje też zależności tych pakietów, każdą na jej własnej licencji.

## Optional program / program opcjonalny

**cloudflared** (Cloudflare Tunnel client, Apache-2.0) is needed only for remote access. It is **not** included:
download it yourself from https://github.com/cloudflare/cloudflared/releases. Using Cloudflare tunnels is subject
to Cloudflare's terms.

**cloudflared** (klient tunelu Cloudflare, Apache-2.0) jest potrzebny tylko do dostępu zdalnego. **Nie** jest
dołączony: pobierz go samodzielnie. Korzystanie z tuneli podlega warunkom Cloudflare.

## Names and external services / nazwy i usługi zewnętrzne

This is an **unofficial** community tool. It is not affiliated with or endorsed by the MeshCore project, Cloudflare,
Heltec, LilyGo, litescope.riko.dev or analyzer.letsmesh.net. All names belong to their owners. The app only opens
links to the two analyzer sites when you click them.

To **nieoficjalne** narzędzie społecznościowe. Nie jest związane z projektem MeshCore, Cloudflare, Heltec, LilyGo,
litescope.riko.dev ani analyzer.letsmesh.net i nie jest przez nie firmowane. Nazwy należą do właścicieli.
Aplikacja jedynie otwiera linki do analizatorów po kliknięciu.
