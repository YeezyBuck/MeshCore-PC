"""Zrodlo tresci pomocy: z tego pliku powstaja web/help/pl.json, web/help/en.json, web/help/news.json (zakladka Pomoc, okienko
"Co nowego") oraz docs/MANUAL.pl.md i docs/MANUAL.md (python tools/build_manual.py).

Skladnia tresci: akapity oddzielone pusta linia, punkty zaczynaja sie od "- ", **pogrubienie**, `kod`, [[id|tekst]] = odnosnik do rozdzialu.
"""

SECTIONS = [
 ("start",
  "Pierwsze kroki", "Getting started",
  """Program łączy się z Twoimi radiami MeshCore przez Bluetooth i pokazuje wiadomości, kontakty, mapę i narzędzia w przeglądarce.

**Podłączenie radia:**
- Rozłącz radio w telefonie (Bluetooth pozwala na jednego klienta naraz).
- Wejdź w **Urządzenia** i kliknij **Skanuj urządzenia BLE**.
- Wpisz PIN z ekranu radia i kliknij **Paruj (PIN)**, potem **Dodaj**.
- Poczekaj, aż kropka przy radiu zzielenieje. Wczytywanie kilkuset kontaktów trwa chwilę.

Przy wyjściu z domu **wyłącz** radio w programie (**Urządzenia → Wyłącz**), żeby telefon mógł się z nim połączyć.

Co dalej: [[connect|łączenie z radiem]], [[messages|wiadomości]], [[contacts|kontakty]].""",
  """The program connects to your MeshCore radios over Bluetooth and shows messages, contacts, the map and tools in your browser.

**Connecting a radio:**
- Disconnect the radio from your phone (Bluetooth allows one client at a time).
- Open **Devices** and click **Scan for BLE devices**.
- Enter the PIN shown on the radio and click **Pair (PIN)**, then **Add**.
- Wait until the dot next to the radio turns green. Loading a few hundred contacts takes a while.

When you leave home, **switch the radio off** in the program (**Devices → Disable**) so your phone can connect to it.

Next: [[connect|connecting to a radio]], [[messages|messages]], [[contacts|contacts]]."""),

 ("connect",
  "Łączenie z radiem", "Connecting to a radio",
  """Przy łączeniu widać etap i upływający czas: **łączę przez Bluetooth**, **czytam kanały**. Radio jest używalne zaraz potem (wiadomości, kanały, wysyłanie), a kontakty wczytują się w tle: przy radiu widać **kontakty: wczytano 174 z 350**, a kropka jest żółta, dopóki odczyt się nie skończy.

- Na samo połączenie program czeka do 40 s. Jeśli radio nie odpowiada, pojawia się błąd z podpowiedzią i odliczanie do ponowienia.
- Przycisk **Połącz ponownie** (Urządzenia) przerywa bieżącą próbę i zaczyna od zera.
- Jeśli odczyt kontaktów się urwie, program pokazuje to wprost („odczyt się urwał, ponawiam za … s”) i sam ponawia (po 2 s, potem co 5 s), a w tym czasie **niczego nie usuwa z pamięci** na podstawie niepełnej listy. W Kontaktach część pozycji może być chwilowo oznaczona „tylko u nas”, choć w radiu jest. Kontakty z kolejnych prób są **łączone**: jeśli radio w każdej próbie pomija inny zestaw, komplet uzbiera się z kilku prób. Pomaga przysunąć radio do komputera, zasilić je z ładowarki i wyłączyć Bluetooth w telefonie.

**Wolny odczyt (słaby adapter Bluetooth):** jeśli radio z kilkuset kontaktami nigdy nie dochodzi do kompletu (np. „233 z 330” za każdym razem), a inne komputery czytają je bez kłopotu, adapter w komputerze nie nadąża odbierać długiego strumienia. W **Urządzenia** zaznacz przy tym radiu **Wolny odczyt**. Program czyta wtedy radia **po jednym**, a kontakty, których strumień nie przyniósł, dobiera **pojedynczo** z krótkimi przerwami. Odczyt trwa dłużej, ale dochodzi do końca. Zwykle lepszym rozwiązaniem jest tani kluczyk USB Bluetooth 5.x.
- Radio, które trzyma telefon albo inny program, nie jest widoczne dla komputera.

**Jakość łącza Bluetooth:** przy każdym radiu widać ocenę **dobre / średnie / słabe** (trzy kreski obok nazwy u góry i kolumna **Jakość łącza BLE** w Urządzeniach). Program nie może odczytać siły sygnału połączonego radia (Windows jej nie udostępnia), więc ocenia pośrednio: **czas odpowiedzi** radia na co minutę wysyłane najtańsze polecenie (poniżej 0,5 s dobrze, powyżej 1,5 s słabo), **nieudane pomiary** z ostatnich dziesięciu, **zerwania łącza z ostatnich 30 minut** (jedno daje najwyżej „średnie”, trzy „słabe”; starsze nie obniżają oceny, licznik zaczyna od zera po każdym uruchomieniu programu, liczbę od startu widać po najechaniu myszą; rozłączenia spowodowane uśpieniem komputera nie są liczone) i **szybkość wczytania kontaktów** (poniżej 1,5 kontaktu na sekundę to najwyżej „średnie”). Zerwania są też w dzienniku zdarzeń radia. Liczby zobaczysz po najechaniu myszą.

Więcej: [[trouble|kiedy coś nie działa]].""",
  """While connecting you see the stage and the elapsed time: **connecting over Bluetooth**, **reading channels**. The radio is usable right after that (messages, channels, sending) and the contacts load in the background: next to the radio you see **contacts: loaded 174 of 350** and the dot is yellow until the read is finished.

- The program waits up to 40 s for the connection itself. If the radio does not answer, you get an error with a hint and a countdown to the next try.
- The **Reconnect** button (Devices) stops the current attempt and starts from scratch.
- If the contact read is interrupted, the program says so plainly (“the read was interrupted, retrying in … s”) and retries by itself (after 2 s, then every 5 s), and in the meantime **deletes nothing from its memory** based on the incomplete list. In Contacts some entries may be temporarily marked “only here” although they are in the radio. Contacts from successive attempts are **merged**: if the radio leaves out a different set each time, the full table is collected from several attempts. It helps to move the radio closer to the computer, power it from a charger and switch Bluetooth off on your phone.

**Slow read (weak Bluetooth adapter):** if a radio with several hundred contacts never reaches the full count (e.g. “233 of 330” every time) while other computers read it without trouble, the computer's adapter cannot keep up with the long stream. In **Devices** tick **Slow read** for that radio. The program then reads radios **one at a time** and fetches the contacts the stream did not deliver **individually**, with short pauses. Reading takes longer but finishes. A cheap USB Bluetooth 5.x dongle is usually the better fix.
- A radio held by your phone or another program is not visible to the computer.

**Bluetooth link quality:** every radio shows a rating **good / fair / poor** (three bars next to its name at the top and a **BLE link quality** column in Devices). The program cannot read the signal strength of a connected radio (Windows does not provide it), so it rates the link indirectly: the **response time** of the radio to the cheapest command sent every minute (under 0.5 s is good, over 1.5 s is poor), **failed measurements** among the last ten, **link drops in the last 30 minutes** (one gives at most “fair”, three give “poor”; older ones do not lower the grade, the counter starts from zero every time the program starts, the count since start is shown on hover; disconnects caused by the computer going to sleep are not counted) and the **contact loading speed** (below 1.5 contacts per second gives at most “fair”). Drops are also in the radio's event log. Hover to see the numbers.

More: [[trouble|when something does not work]]."""),

 ("messages",
  "Wiadomości", "Messages",
  """**Kanały** są wspólne dla wszystkich Twoich radiów: ta sama historia, niezależnie od tego, na którym miejscu kanał stoi w danym radiu. Wiadomość wysyłasz z radia wybranego na górnym pasku.

**Wiadomości prywatne** należą do klucza radia: radia z tym samym kluczem (np. V3, Lily i telefon) mają wspólne rozmowy, radio z innym kluczem ma osobne. Zobacz [[identity|klucz i tożsamość]].

**Status wiadomości prywatnej:**
- Program wysyła do 5 prób. Pierwsze dwie idą zapisaną trasą, od trzeciej kasuje trasę i wysyła flood.
- Zielone **ACK** oznacza, że odbiorca potwierdził odbiór. **Brak ACK** nie zawsze znaczy, że nie dotarło, bo samo potwierdzenie mogło zginąć.
- **Ponów (flood)** wysyła ponownie z wymuszeniem floodu.
- **Pokaż trasę na mapie** i link do analizatora pojawiają się, gdy któreś z radiów usłyszało pakiet.

**Wyszukiwanie:** pole nad listą rozmów przeszukuje całą historię (wszystkie kanały i rozmowy). Wpisz jedno lub kilka słów (wszystkie muszą wystąpić, wielkość liter i polskie znaki nie mają znaczenia), a w razie potrzeby zawęź: kanały albo prywatne, nadawca, daty od-do. Kliknięcie wyniku otwiera tę rozmowę w miejscu wiadomości i ją podświetla. Najnowsze wyniki są na górze (do 100 naraz).

**Nieprzeczytane:** licznik przy kanale albo rozmowie znika dopiero po jej otwarciu (program pamięta to po swojej stronie, więc odświeżenie strony go nie kasuje). Nowe wiadomości w otwartej rozmowie mają kolorową kreskę z lewej i linię **nowe wiadomości**. Kliknięcie w sam licznik albo **Oznacz wszystko jako przeczytane** oznacza rozmowy bez otwierania.

**„trasa zapisana” zamiast liczby hopów:** wiadomość prywatna, która dotarła zapisaną trasą (direct), ma w nagłówku „trasa zapisana” (radio podaje wtedy wartość 255). Lista przemienników zużywa się po drodze, więc ani liczby hopów, ani repeaterów nie da się odczytać; to nie błąd. Prawdziwą liczbę hopów zobaczysz przy wiadomości wysłanej flood-em (gdy trasa została unieważniona).

**Odpowiadanie na kanale:** przy wiadomości od kogoś jest przycisk **↩**. Wstawia on w polu pisania `@[Nazwa] ` (tak zwracają się do siebie ludzie i boty w MeshCore, a program rozpoznaje to jako wiadomość „do Ciebie”) i ustawia kursor za nim. Kolejne kliknięcie podmienia zwrot, nie dopisuje drugiego. Wiadomość wciąż mieści się w limicie 160 bajtów razem z nazwą.

**Wiadomości do Ciebie na kanałach:** wiadomość, w której ktoś zwraca się do Ciebie (np. odpowiedź bota z `@[nazwa]`, `@nazwa` albo samą nazwą), ma bursztynową kreskę i dopisek **↩ do Ciebie**. Odpowiedź bota **bez nazwy**, która przyszła do 45 s po Twojej wiadomości na tym samym kanale, jest oznaczona przerywaną kreską jako **prawdopodobnie do Ciebie**; jeśli w tym czasie pytał też ktoś inny, nie jest oznaczana. Przy kanale obok licznika jest znaczek **@N** z liczbą nieprzeczytanych wiadomości do Ciebie.""",
  """**Channels** are shared by all your radios: the same history, whatever slot the channel sits in on a given radio. You send from the radio selected in the top bar.

**Direct messages** belong to the radio's key: radios with the same key (e.g. V3, Lily and your phone) share their conversations, a radio with a different key has its own. See [[identity|key and identity]].

**Direct message status:**
- The program makes up to 5 tries. The first two use the stored route; from the third it clears the route and sends a flood.
- A green **ACK** means the recipient confirmed reception. **No ACK** does not always mean it did not arrive, the acknowledgement itself may have been lost.
- **Retry (flood)** sends it again, forcing a flood.
- **Show route on map** and the analyzer link appear when one of the radios heard the packet.

**Search:** the box above the conversation list searches the whole history (all channels and conversations). Type one or more words (all must appear; letter case and Polish diacritics do not matter) and narrow it if you like: channels or direct, sender, dates from-to. Clicking a result opens that conversation at the message and highlights it. Newest results come first (up to 100 at a time).

**Unread:** the counter next to a channel or conversation disappears only when you open it (the program remembers this itself, so refreshing the page does not clear it). New messages in an open conversation have a coloured bar on the left and a **new messages** line. Clicking the counter itself or **Mark all as read** marks conversations without opening them.

**“saved route” instead of a hop count:** a private message that arrived over a saved route (direct) shows “saved route” in its header (the radio then reports the value 255). The list of repeaters is used up on the way, so neither the hop count nor the repeaters can be read; this is not an error. You see the real hop count on a message sent by flood (when the route was invalidated).

**Replying on a channel:** a message from someone else has a **↩** button. It inserts `@[Name] ` into the message box (the way people and bots address each other in MeshCore, which the program recognises as a message “to you”) and puts the cursor after it. Clicking again replaces the address instead of adding a second one. The message still has to fit the 160-byte limit together with the name.

**Messages to you on channels:** a message that addresses you (e.g. a bot reply with `@[name]`, `@name` or just the name) gets an amber bar and the note **↩ to you**. A bot reply **without a name** that arrives within 45 s after your own message on the same channel is marked with a dashed bar as **probably for you**; if someone else asked in that time it is not marked. Next to the counter of a channel there is an **@N** marker with the number of unread messages addressed to you."""),

 ("contacts",
  "Kontakty", "Contacts",
  """Lista pokazuje wszystkie węzły, które program zna, i oznacza, które są w pamięci radia, a które tylko w bazie programu (radio ma limit 350 kontaktów i nadpisuje najstarsze).

- **Kontakty z:** wybierasz radio albo **wszystkie radia**. Przy wszystkich widać przy kontakcie, w których radiach jest.
- **Przywróć do radia** dopisuje węzeł znany tylko programowi z powrotem do radia.
- Gwiazdka oznacza ulubiony; ulubione radio nadpisuje na końcu.
- **Dodaj kontakt** przyjmuje link z analizatora albo kod QR i sam uzupełnia nazwę, typ i pozycję.
- **Brakujące pozycje** program uzupełnia sam z bazy węzłów i z Litescope (wysyła tylko klucz publiczny) i dopisuje do radia; ulubione zostają tylko w programie. Można to wyłączyć przełącznikiem nad listą.
- **Kopiuj ulubione do** przenosi ulubione do drugiego radia.

Ustawienia radia dotyczące kontaktów (nadpisywanie, typy, dziennik zdarzeń) są w **Urządzenia → Kontakty w radiu**.""",
  """The list shows every node the program knows and marks which are in the radio's memory and which only in the program database (the radio has a limit of 350 contacts and overwrites the oldest).

- **Contacts from:** choose a radio or **all radios**. With all radios, each contact shows which radios have it.
- **Restore to radio** writes a node known only to the program back into the radio.
- A star marks a favourite; the radio overwrites favourites last.
- **Add contact** accepts an analyzer link or a QR code and fills in the name, type and position by itself.
- **Missing positions** are filled in automatically from the node database and from Litescope (only the public key is sent) and written to the radio; favourites stay only in the program. You can switch this off above the list.
- **Copy favourites to** moves favourites to another radio.

The radio's contact settings (overwrite, node types, event log) are in **Devices → Contacts in the radio**."""),

 ("watch",
  "Pilnowane kontakty", "Watched contacts",
  """Dzwonek **🔕 pilnuj** przy kontakcie (w Kontaktach albo nad rozmową) włącza okienko: gdy ten kontakt napisze do Ciebie wiadomość prywatną, wyskakuje okienko z treścią i polem szybkiej odpowiedzi.

- Odpowiedź wychodzi z radia, które odebrało wiadomość, i w okienku widać ACK.
- Kolejne wiadomości od tej osoby dopisują się do tego samego okienka.
- Dźwięk wyłączysz polem **dźwięk** w okienku. Gdy karta jest w tle, przeglądarka pokaże też powiadomienie systemowe (zgódź się, gdy zapyta).
- Okienko działa tylko wtedy, gdy strona programu jest otwarta.""",
  """The **🔕 watch** bell next to a contact (in Contacts or above a conversation) turns on a pop-up: when that contact sends you a direct message, a window appears with the text and a quick reply box.

- The reply goes out through the radio that received the message, and the window shows the ACK.
- Further messages from that person are added to the same window.
- Switch the sound off with the **sound** box in the window. When the tab is in the background the browser also shows a system notification (allow it when asked).
- The pop-up only works while the program's page is open."""),

 ("channels",
  "Kanały", "Channels",
  """Radia z tym samym kluczem mają te same kanały: kanał dodany na jednym trafia do pozostałych, gdy się połączą (w wolne miejsca, nic nie jest nadpisywane).

- **Dodanie** kanału: Urządzenia → Kanały. Nazwa z # liczy klucz z nazwy, inne nazwy wymagają klucza hex.
- **Usunięcie w programie** usuwa kanał ze wszystkich Twoich radiów. Usunięcie tylko w telefonie nie wystarczy, kanał wróci po połączeniu z komputerem.
- Test z zakładki Testy używa kanału **#bot**, gdziekolwiek stoi.
- Radio z innym kluczem ma własne kanały i nie jest synchronizowane.""",
  """Radios with the same key have the same channels: a channel added on one is added to the others when they connect (into free slots, nothing is overwritten).

- **Adding** a channel: Devices → Channels. A name starting with # derives its key from the name, other names need a hex key.
- **Deleting in the program** removes the channel from all your radios. Deleting it only on the phone is not enough, it comes back when the phone connects to the computer.
- The test in the Tests tab uses the **#bot** channel, wherever it sits.
- A radio with a different key has its own channels and is not synchronised."""),

 ("identity",
  "Klucz i tożsamość", "Key and identity",
  """Każde radio ma klucz. Dla innych użytkowników klucz to Ty.

- **Ten sam klucz** (klony): jedna tożsamość. Wiadomość prywatna może dotrzeć do kilku radiów naraz i każde odeśle ACK. Nadawca zobaczy „doręczone”, nawet jeśli telefon w tym czasie był poza zasięgiem; wiadomość czeka wtedy w programie na komputerze.
- **Inny klucz**: osobna tożsamość z własnymi rozmowami, kontaktami i kanałami.
- Wiadomości nie synchronizują się między radiami: każde ma to, co samo usłyszało. W programie widzisz wiadomości wszystkich radiów podłączonych do komputera.
- Wysyłasz zawsze z radia wybranego na górnym pasku.""",
  """Every radio has a key. To other users, the key is you.

- **The same key** (clones): one identity. A direct message can reach several radios at once and each sends an ACK. The sender sees "delivered" even if your phone was out of range at the time; the message then waits in the program on your computer.
- **A different key**: a separate identity with its own conversations, contacts and channels.
- Messages are not synchronised between radios: each has what it heard itself. In the program you see the messages of all radios connected to the computer.
- You always send from the radio selected in the top bar."""),

 ("coverage",
  "Zasięg odbioru", "Reception range",
  """Mapa → **Zasięg odbioru** pokazuje, kogo Twoje radia słyszą **bezpośrednio** i z jakim SNR. Kolor punktu to najlepszy SNR (czerwony słaby, zielony dobry), grubość linii to liczba pakietów.

**Źródło** do wyboru:
- **wszystkie moje radia** albo konkretne radio: to, co ono samo słyszy (ostatni repeater na trasie pakietu i anonsy z bliska),
- **sąsiedzi repeatera: …**: lista sąsiadów odpytywanego repeatera, rysowana od jego pozycji. Repeater odpytujesz w zakładce Repeatery (**Odpytuj co…**); wymaga hasła, wystarcza hasło gościa.

**Porównanie przed i po** (np. po zmianie anteny): ustaw **znacznik zmiany: dziś**, odczekaj kilka dni, potem wybierz **Przed zmianą** albo **Różnica**. W różnicy nowo usłyszani mają niebieską obwódkę, przy pozostałych widać zmianę SNR, a ci, którzy zniknęli, mają obwódkę kropkowaną.

**Wykluczanie:** węzeł, który nie powinien się liczyć (np. radio, które stało przy komputerze), wykluczasz w jego panelu. Znika z mapy, jego historia jest kasowana i nie jest dalej liczony; **Wykluczone (N)** pozwala go przywrócić.

**Ograniczenia:** to zasięg odbioru, nie nadawania. Krótkie skróty tras (1–2 B) pasują czasem do kilku repeaterów, takich węzłów program nie zgaduje. Dane zbierają się tylko wtedy, gdy program działa; statystyki starsze niż rok są kasowane.""",
  """Map → **Reception range** shows who your radios hear **directly** and with what SNR. The colour of a point is the best SNR (red weak, green good), line width is the number of packets.

Choose the **Source**:
- **all my radios** or one radio: what it hears itself (the last repeater on a packet's route and nearby adverts),
- **repeater neighbours: …**: the neighbour list of a repeater you query, drawn from its position. You query a repeater in the Repeaters tab (**Poll every…**); it needs a password, the guest password is enough.

**Before and after** (e.g. after changing an antenna): set the **change marker: today**, wait a few days, then choose **Before the change** or **Difference**. In the difference, newly heard nodes get a blue ring, the others show the SNR change, and nodes that disappeared get a dotted ring.

**Excluding:** a node that should not count (e.g. a radio that stood next to the computer) is excluded in its panel. It disappears from the map, its history is deleted and it is no longer counted; **Excluded (N)** lets you restore it.

**Limits:** this is reception range, not transmit range. Short route hashes (1–2 B) sometimes match several repeaters, the program does not guess such nodes. Data is collected only while the program is running; statistics older than a year are deleted."""),

 ("repeaters",
  "Repeatery", "Repeaters",
  """Zakładka służy do odczytu i obsługi repeaterów przez radio (repeater nie musi być podłączony do komputera).

- **Logowanie:** hasło admina daje pełną obsługę, hasło gościa wystarcza do odczytu **statusu** i **listy sąsiadów**. Komendy i odczyt konfiguracji wymagają hasła admina.

**Gość:** repeater nie odpowiada radiu, które się do niego nie zalogowało. Wybierz repeater, wpisz hasło gościa (jeśli nie jest ustawione, zostaw pole **puste**), kliknij **Zaloguj**, a potem **Status**.

**Stan repeatera:** pod przyciskami widać kafelki (bateria, szum, błędy CRC, SNR, RSSI, czas pracy) z ostatnich zebranych próbek i jedno zdanie oceny, bez wysyłania czegokolwiek przez radio. Po najechaniu myszą na kafelek, wartość, sąsiada albo wykres widać dokładne liczby. W legendzie nad wykresami włączasz i wyłączasz poszczególne radia.
- **Błędy CRC** są dwa razy: z **24 h** (ogólny obraz i podstawa oceny) oraz z **1 h** (stan „tu i teraz”). Kafelek 1 h liczy tylko próbki z ostatniej godziny, więc szybko pokazuje chwilowe zakłócenia; potrzebuje kilku próbek, bez nich pokazuje „-”. Kolory: do 15% dobrze, powyżej 40% źle.
- **Wykresy** mają przełącznik **wygładź** (średnia krocząca, linia przechodzi przez kropki z prawdziwych pomiarów), a przedziały bez danych są zacieniowane, żeby było widać, gdzie nic nie zebrano.
- **Status:** napięcie, szum, odebrane i błędne pakiety, czas pracy. Wykresy szumu i błędów rosną z odpytywania.
- **Zakłócenia wg godziny i dnia tygodnia** (na dole zakładki): mapa cieplna szumu tła albo błędów CRC z wybranego okresu (7–90 dni), źródłem jest repeater albo jedno z Twoich radiów. Wiersze to dni tygodnia, kolumny to godziny, kolor idzie od zielonego (cicho) do czerwonego (głośno), a pod spodem i z prawej są średnie. Podsumowanie wskazuje najlepszą i najgorszą porę oraz różnicę między dniami roboczymi a weekendem. Widać dzięki temu, czy zakłócenia mają stałe pory (np. wieczorem), czy są przypadkowe. Wymaga zebranych próbek (**zbieraj status co…**).
- **Odpytuj co…** zapisuje status co jakiś czas (i raz na godzinę listę sąsiadów do statystyk zasięgu). Odpytuje **dowolne podłączone radio, które zna ten repeater** (najpierw wybrane); gdy jedno jest wyłączone albo odpada, program użyje innego i ponowi próbę po 3 minutach.
- Nie loguj się na cudzym repeaterze bez zgody właściciela.""",
  """This tab reads and operates repeaters over the radio (the repeater does not have to be connected to the computer).

- **Login:** the admin password gives full control, the guest password is enough to read the **status** and the **neighbour list**. Commands and reading the configuration need the admin password.

**Guest:** a repeater does not answer a radio that has not logged in to it. Select the repeater, type the guest password (if none is set, leave the field **empty**), click **Log in**, then **Status**.

**Repeater health:** below the buttons you see tiles (battery, noise, CRC errors, SNR, RSSI, uptime) from the latest collected samples and a one-line verdict, without sending anything over the radio. Hover a tile, value, neighbour or chart to see exact numbers. The legend above the charts shows or hides individual radios.
- **CRC errors** appear twice: over **24 h** (the general picture, and the basis of the verdict) and over **1 h** (the "right now" state). The 1 h tile counts only samples from the last hour, so it quickly shows short disturbances; it needs a few samples and shows "-" without them. Colours: good up to 15%, poor above 40%.
- The **charts** have a **smooth** switch (a moving average, the line passes through dots at the real measurements), and periods without data are shaded so you can see where nothing was collected.
- **Status:** voltage, noise, received and erroneous packets, uptime. The noise and error charts grow with polling.
- **Interference by hour and weekday** (at the bottom of the tab): a heat map of the noise floor or CRC errors over the chosen period (7–90 days), for a repeater or one of your radios. Rows are weekdays, columns are hours, colour runs from green (quiet) to red (loud), with averages below and on the right. The summary names the best and worst time and the weekday/weekend difference, so you can see whether interference has regular times (e.g. in the evening) or is random. It needs collected samples (**collect status every…**).
- **Poll every…** records the status regularly (and once an hour the neighbour list for the range statistics). It polls **any connected radio that knows the repeater** (the selected one first); if that one is disabled or fails, the program uses another and retries after 3 minutes.
- Do not log in to someone else's repeater without its owner's permission."""),

 ("topology",
  "Topologia sieci", "Network topology",
  """**Topologia** pokazuje, **kto kogo słyszy**: węzły (repeatery, pokoje i inne) połączone tam, gdzie widać, że pakiet przeszedł z jednego do drugiego. Otwórz zakładkę **Topologia**: to ta sama mapa z włączoną warstwą **Sieć (kto kogo słyszy)** (warstwę można też zaznaczyć na zakładce **Mapa**). Powstaje z dziennika odbioru (kolejni repeatery na trasie pakietu, ostatni z nich i Twoje radia, nadawca anonsu i pierwszy repeater) oraz z list sąsiadów odpytywanych repeaterów. Wszystko jest na tle mapy (offline albo OpenStreetMap), więc węzły stoją tam, gdzie są naprawdę.

- **Okres** to od 1 do 24 godzin: krótszy pokazuje stan „tu i teraz”, dłuższy ruch z całej doby. Zmiana okresu ustawia sensowny próg **pakietów na połączenie** (przy godzinie 1, przy dobie 3), który możesz zmienić; gdy ruchu jest mało, program obniża go sam do 1. Odsiewa on przypadkowe, jednorazowe połączenia. Dodatkowo: minimalny **SNR**, **tylko repeatery i pokoje** oraz **tylko szkielet** (ukrywa węzły z jednym połączeniem).
- Wielkość węzła rośnie z liczbą tras, które przez niego szły. Grubość linii to liczba pakietów, kolor to SNR tam, gdzie go znamy (zielony dobry, żółty średni, czerwony słaby, szary: brak pomiaru).
- **Kliknięcie węzła** wygasza resztę, pokazuje jego sąsiadów w panelu pod mapą i podpisuje tylko ich. Przybliżanie odsłania podpisy.
- **Węzły kluczowe:** tabela pod mapą pokazuje dla każdego repeatera, ilu znanych węzłów przestałoby być osiągalnych od Twoich radiów, gdyby on zamilkł. Czerwona obwódka na mapie oznacza, że takich jest dużo (własny repeater zwykle wygrywa, bo przez niego idzie większość ruchu).
- **Animacje:** gdy radio odbiera pakiet, po jego drodze (nadawca, kolejne repeatery, Ty) przebiega jasny impuls, a węzeł, do którego dotarł, chwilę świeci. Widać, które repeatery są teraz aktywne. Impuls rysujemy tylko tam, gdzie znamy kolejne węzły; nierozpoznany skrót przerywa drogę. Przełącznik **animacje** je wyłącza (domyślnie wyłączone, gdy system ma włączone „ogranicz ruch”).
- **Historia:** wiersz pod filtrami odtwarza pakiety z dziennika odbioru przyspieszone (od ostatniej godziny do doby; szybkość ×60 do ×7200), z suwakiem czasu i pauzą. Pokazuje pory dnia, awarie i to, czy węzeł milknie o stałych porach. Przy bardzo dużej liczbie pakietów program odtwarza co któryś (informuje o tym).

**Ograniczenia:** skrót trasy (1–2 B) bywa niejednoznaczny. Takiego repeatera program nie zgaduje, tylko przerywa łańcuch, więc część połączeń może brakować. To oszacowanie z tego, co słyszały Twoje radia, a nie pełny obraz sieci.""",
  """**Topology** shows **who hears whom**: nodes (repeaters, rooms and others) joined wherever a packet is seen to have gone from one to the other. Open the **Topology** tab: it is the same map with the **Network (who hears whom)** layer on (you can also tick the layer on the **Map** tab). It is built from the receive log (consecutive repeaters on a packet's route, the last of them and your radios, an advert's sender and the first repeater) and from the neighbour lists of repeaters you poll. Everything is drawn over the map (offline or OpenStreetMap), so nodes stand where they really are.

- **Period** is 1 to 24 hours: a shorter one shows the state “right now”, a longer one the traffic of the whole day. Changing the period sets a sensible threshold of **packets per link** (1 for an hour, 3 for a day) that you can change; when there is little traffic the program lowers it to 1 by itself. It filters out accidental, one-off links. Also: a minimum **SNR**, **repeaters and rooms only** and **backbone only** (hides nodes with a single link).
- A node's size grows with the number of routes that went through it. Line width is the number of packets, colour is the SNR where known (green good, yellow fair, red poor, grey: no measurement).
- **Clicking a node** dims the rest, lists its neighbours in the panel below the map and labels only them. Zooming in reveals the names.
- **Key nodes:** the table below the map shows, for every repeater, how many known nodes would stop being reachable from your radios if it went silent. A red outline on the map means many (your own repeater usually wins, as most traffic goes through it).
- **Animations:** when a radio receives a packet, a bright pulse runs along its route (sender, consecutive repeaters, you) and the node it reached glows briefly. You see which repeaters are active right now. A pulse is drawn only where the next nodes are known; an unrecognised hash breaks the route. The **animations** switch turns them off (off by default when the system has “reduce motion” on).
- **History:** the row under the filters replays the packets from the receive log sped up (from the last hour up to a day; speed ×60 to ×7200), with a time slider and pause. It shows times of day, outages and whether a node goes quiet at regular times. With a very large number of packets the program plays every n-th one (and says so).

**Limits:** a route hash (1–2 B) is sometimes ambiguous. The program does not guess such a repeater but breaks the chain, so some links may be missing. This is an estimate from what your radios heard, not the complete network."""),

 ("tests",
  "Testy #bot", "#bot tests",
  """Zakładka Testy wysyła krótką wiadomość (np. T, P, Mt) na kanał **#bot** i czeka na odpowiedź bota. **To jest nadawanie na prawdziwym, wspólnym kanale**, więc nie rób tego bez potrzeby.

Wynik:
- **zielone**: bot odpowiedział z Twoją nazwą (w dowolnym zapisie); jeśli odpowiedziało kilka botów, widać wszystkie,
- **żółte** „prawdopodobnie do Ciebie”: bot odpowiedział bez nazwy tuż po Twoim zapytaniu. Jeśli w tym czasie pytał też ktoś inny, program to napisze,
- **czerwone** „BRAK”: w czasie nasłuchu nic nie przyszło.

Kanał musi nazywać się **#bot** (miejsce w radiu nie ma znaczenia).""",
  """The Tests tab sends a short message (e.g. T, P, Mt) to the **#bot** channel and waits for a bot reply. **This is transmitting on a real, shared channel**, so do not do it needlessly.

Result:
- **green**: a bot replied with your name (written in any way); if several bots replied, all are shown,
- **yellow** "probably for you": a bot replied without a name right after your query. If someone else also asked at that time, the program says so,
- **red** "NONE": nothing arrived while listening.

The channel must be called **#bot** (its slot in the radio does not matter)."""),

 ("bot",
  "Bot na kanale", "Channel bot",
  """Opcjonalny **bot** odpowiada na komendy innych osób na wybranym kanale (np. `#test`). Jest **domyślnie wyłączony**, a po włączeniu **nadaje na prawdziwym, wspólnym kanale**, więc zacznij od kanału testowego.

**Ustawienia (zakładka Bot):** radio, które odpowiada (np. LilyGo na serwerze: tylko jedno, żeby nie było podwójnych odpowiedzi), kanał, prefiks komend (domyślnie `!`), włączone komendy, repeater do komendy status i limity.

**Komendy:**
- `!ping`: krótko, jak odebrał pytanie (liczba skoków, SNR), np. `🏓 @[Tal] pong! 3 hop | SNR 7.5 dB`,
- `!path` (też `!patch` i `!trasa`): trasa przez przemienniki i odległość do pytającego, jeśli da się je ustalić, np. `📡 @[Tal] 3 hop: WAW-RAKOW > GROCHOW > Kabaty | SNR 7.5 dB | 📍 12.4 km`. Trasę podaje tylko wtedy, gdy pakiet jednoznacznie dopasowano w dzienniku odbioru (inaczej „trasa nieznana”), a odległość tylko gdy nadawca ma znaną pozycję; długie trasy są skracane, a przemiennik, którego nazwy nie znamy (albo skrót pasuje do kilku węzłów), pokazuje się jako **sam skrót** (np. `42b2`), który można sprawdzić na Letsmesh,
- `!status`: stan wskazanego repeatera z zebranych próbek (bateria, szum, błędy CRC z godziny, czas pracy, wiek danych); nic nie jest wysyłane do repeatera przez radio,
- `!czas`: godzina (czas polski),
- `!help`: lista włączonych komend.
Nieznane i wyłączone komendy są ignorowane bez odpowiedzi.

**Zasady, żeby nie szkodzić kanałowi:**
- odpowiedź na kanale najwyżej raz na 30 s (minimum 10 s) i dla jednego nadawcy raz na minutę (minimum 20 s); nad limit bot milczy i zapisuje to w dzienniku,
- **twardy limit godzinowy**: najwyżej 20 odpowiedzi na godzinę (do ustawienia, 1–120), liczony z bazy wysłanych wiadomości, więc nie zeruje się po restarcie programu; to bezpiecznik na wypadek wciągnięcia bota w wymianę z obcym botem,
- nie odpowiada nadawcom z „bot” w nazwie (można wyłączyć), nadawcom z listy ignorowanych ani samemu sobie, więc nie wejdzie w pętlę z innym botem. Wiadomości z **twoich innych radiów** (np. Lily) są domyślnie ignorowane; opcja **odpowiadaj też na wiadomości z moich innych radiów** (do testów) to zmienia, ale radio bota nigdy nie odpowiada własnym wiadomościom,
- odpowiada jedną krótką wiadomością (limit wiadomości kanałowej), po krótkiej, losowej zwłoce,
- tuż po połączeniu radia (pierwsze 30 s) nie odpowiada, bo radio oddaje wtedy zaległe wiadomości,
- nie zmienia niczego w radiach ani w repeaterach; ustawienia bota są zablokowane przy dostępie zdalnym.

**Radio tylko dla bota:** w zakładce Bot, w karcie **Radio bota**, możesz oznaczyć wybrane radio jako **tylko bot**. Takie radio nie wczytuje kontaktów (łączy się szybciej i stabilniej) i nie nadaje niczego poza odpowiedziami bota: nie wyśle wiadomości z czatu ani anonsu zbiorczego, nie weźmie udziału w testach, pingu i trace. Pozostałe radia działają jak dotąd. Gdy włączona jest opcja **odpowiadaj tylko na wiadomości usłyszane przez radio bota** (domyślnie tak), bot odpisuje tylko na to, co jego radio samo odebrało, a liczba skoków, SNR i trasa w odpowiedzi pochodzą z jego radia, nie z innego, które usłyszało wiadomość pierwsze.

**Jak dodać radio, które ma już swój klucz, tak żeby niczego z niego nie wczytać:** w zakładce Bot, w karcie **Radio bota**, użyj **Znajdź i dodaj nowe radio bota** (albo w zakładce Urządzenia zaznacz „dodawane radio jest tylko dla bota” przed dodaniem). Radio jest wtedy od **pierwszego połączenia** w trybie „tylko bot” i program z niego nie importuje: kontaktów, wiadomości prywatnych, zaległych wiadomości z kolejki radia (przyjmuje tylko świeże, do 3 minut wg znacznika nadawcy, nadawane w eterze), anonsów z jego tabeli, obcych kanałów ani swojego dziennika odbioru w bazie. W pamięci zostaje tylko to, czego bot potrzebuje (trasa, echo). Dopiero potem uruchom kreator. Jeśli radio dodano wcześniej jako zwykłe, to, co program już z niego wczytał, zostaje w bazie; tryb „tylko bot” działa od następnego połączenia.

**Kreator „Konfiguruj radio bota…”** prowadzi przez całą konfigurację radia (BLE, firmware companion), także takiego, które ma już swój klucz:
1. **Kopia zabezpieczająca** obecnego stanu radia, z kluczem prywatnym (kopie z kluczem są niedostępne przy dostępie zdalnym i nie należą do repozytorium).
2. **Nazwa** radia (np. ChairForceOneBOT), **pozycja radia** (bot bez pozycji nie ma sensu): wpisana ma pierwszeństwo; bez wpisu zostaje pozycja, którą radio już ma, a gdy radio jej nie ma, kopiowana jest ze źródła; jeśli nie ma jej nigdzie, kreator prosi o wpisanie szerokości i długości. Kreator **zawsze włącza udostępnianie pozycji w anonsach**, więc inni zobaczą ją na mapach. Opcjonalnie **skopiowanie z innego połączonego radia**: parametrów radiowych, mocy, zakresu (scope) i trybu haszy ścieżki, oraz wybranych **kanałów razem z kluczami kanałów** (bot musi mieć ten sam kanał).
3. Zawsze: wyłączone automatyczne dodawanie kontaktów i ręczny tryb dodawania, żeby radio bota nie zbierało kontaktów. Opcjonalnie **usunięcie kontaktów** z radia.
4. **Tożsamość:** zostaje obecny klucz albo **nowy klucz** (Ed25519 losowany przez program; przy losowaniu unika kolizji początku klucza ze znanymi repeaterami). Klucz prywatny zostaje na serwerze i nie jest nigdzie pokazywany. Po wgraniu radio się restartuje, a program sprawdza, czy klucz publiczny odczytany z radia zgadza się z wylosowanym.
5. Opcjonalnie **jeden anons (flood)** na końcu, żeby inni zobaczyli nowe radio. To jedyna rzecz, jaką kreator nadaje.
6. Radio zostaje oznaczone jako tylko dla bota i wskazane jako radio bota, a program zapisuje **profil bota**.

**Pozycję radia** można też zmienić w każdej chwili w karcie **Radio bota** (pola szerokość/długość i przycisk **Ustaw pozycję**), bez uruchamiania kreatora.

**Profil bota** (ustawienia, kanały i klucz) można zapisać w każdej chwili przyciskiem **Zapisz profil bota** i **odtworzyć w innym radiu** (np. po awarii): radio dostaje te same ustawienia i ten sam klucz, więc bot zachowuje tożsamość. Kreator i profile są zablokowane przy dostępie zdalnym.

**Podgląd odpowiedzi** pokazuje, co bot by odpisał, niczego nie wysyłając. **Dziennik bota** pokazuje, kto o co pytał i co bot zrobił (albo dlaczego pominął).""",
  """An optional **bot** replies to other people's commands on a chosen channel (e.g. `#test`). It is **off by default**, and once on it **transmits on a real, shared channel**, so start with a test channel.

**Settings (Bot tab):** the radio that replies (e.g. the LilyGo on the server: just one, so there are no double replies), the channel, the command prefix (default `!`), the enabled commands, the repeater for the status command and the limits.

**Commands:**
- `!ping`: briefly how it received the question (number of hops, SNR), e.g. `🏓 @[Tal] pong! 3 hop | SNR 7.5 dB`,
- `!path` (also `!patch` and `!trasa`): the route through the repeaters and the distance to the asker, when they can be worked out, e.g. `📡 @[Tal] 3 hop: WAW-RAKOW > GROCHOW > Kabaty | SNR 7.5 dB | 📍 12.4 km`. It gives the route only when the packet was matched unambiguously in the receive log (otherwise “route unknown”) and the distance only when the sender has a known position; long routes are shortened, and a repeater whose name we do not know (or whose hash matches several nodes) is shown as its **bare hash** (e.g. `42b2`), which you can look up on Letsmesh,
- `!status`: the state of the chosen repeater from the collected samples (battery, noise, CRC errors over the last hour, uptime, age of the data); nothing is sent to the repeater over the radio,
- `!czas`: the time (Polish time),
- `!help`: lists the enabled commands.
Unknown and disabled commands are ignored without a reply.

**Rules so it does not harm the channel:**
- at most one reply on the channel per 30 s (minimum 10 s) and one per sender per minute (minimum 20 s); over the limit the bot stays silent and notes it in the log,
- a **hard hourly limit**: at most 20 replies per hour (adjustable, 1–120), counted from the database of sent messages, so it does not reset when the program restarts; it is a safeguard in case the bot gets drawn into an exchange with a foreign bot,
- it does not reply to senders with “bot” in their name (can be turned off), to senders on the ignore list or to itself, so it cannot get into a loop with another bot. Messages from **your other radios** (e.g. the Lily) are ignored by default; the option **also answer messages from my other radios** (for tests) changes that, but the bot radio never answers its own messages,
- it answers with one short message (the channel message limit), after a short random delay,
- right after a radio connects (the first 30 s) it does not reply, because the radio then hands over backlog messages,
- it changes nothing in the radios or repeaters; the bot's settings are blocked over remote access.

**Bot-only radio:** in the Bot tab, in the **Bot radio** card, you can mark a radio as **bot only**. Such a radio does not load contacts (it connects faster and more reliably) and transmits nothing but the bot's replies: it will not send chat messages or a bulk advert and does not take part in tests, ping or trace. Other radios work as before. With **answer only messages heard by the bot radio itself** on (the default), the bot replies only to what its own radio received, and the hops, SNR and route in the reply come from that radio, not from another one that happened to hear the message first.

**How to add a radio that already has its own key without importing anything from it:** in the Bot tab, in the **Bot radio** card, use **Find and add a new bot radio** (or tick “the radio being added is for the bot only” in the Devices tab before adding). The radio is then in “bot only” mode from the **very first connection** and the program imports nothing from it: no contacts, no private messages, no messages queued in the radio (it accepts only fresh ones, up to 3 minutes old by the sender's timestamp, heard on air), no adverts from its table, no foreign channels and no receive log of its own in the database. Only what the bot needs stays in memory (route, echo). Only then run the wizard. If the radio was added earlier as a normal one, what the program already read from it stays in the database; the bot-only mode applies from the next connection.

**The “Set up the bot radio…” wizard** walks through the whole configuration of a radio (BLE, companion firmware), also one that already has its own key:
1. A **safety backup** of the radio's current state, including the private key (backups with the key are unavailable over remote access and do not belong in the repository).
2. The radio **name** (e.g. ChairForceOneBOT), the **radio position** (a bot without a position makes no sense): a typed one wins; if left empty the position the radio already has stays, and if the radio has none it is copied from the source; if there is none anywhere the wizard asks for latitude and longitude. The wizard **always turns on sharing the position in adverts**, so others will see it on maps. Optionally **copying from another connected radio**: radio parameters, power, scope and path hash mode, plus selected **channels with their channel keys** (the bot needs the same channel).
3. Always: automatic contact adding off and manual add mode on, so the bot radio does not collect contacts. Optionally **removing the contacts** from the radio.
4. **Identity:** keep the current key or a **new key** (Ed25519 generated by the program; while generating it avoids key prefixes that collide with known repeaters). The private key stays on the server and is never shown. After writing it the radio restarts and the program checks that the public key read back from the radio matches the generated one.
5. Optionally **one advert (flood)** at the end, so others can see the new radio. It is the only thing the wizard transmits.
6. The radio is marked bot-only and selected as the bot radio, and the program saves a **bot profile**.

The radio's **position** can also be changed at any time in the **Bot radio** card (latitude/longitude fields and the **Set position** button), without running the wizard.

The **bot profile** (settings, channels and key) can be saved at any time with **Save bot profile** and **restored to another radio** (e.g. after a failure): the radio gets the same settings and the same key, so the bot keeps its identity. The wizard and profiles are blocked over remote access.

**Reply preview** shows what the bot would answer without sending anything. **Bot log** shows who asked what and what the bot did (or why it skipped).""" ),

 ("updates",
  "Aktualizacje", "Updates",
  """Zakładka **Aktualizacje** pokazuje na górze **rodzaj instalacji**, bo każdy aktualizuje się inaczej:
- **Windows, instalacja z `install.bat`:** program **sam** co godzinę porównuje pliki z repozytorium na GitHubie (po sumach kontrolnych, bez git); gdy jest nowsza wersja, pobiera ją, instaluje i restartuje się (na 1–3 minuty): robi kopię poprzedniej, zachowuje Twoje dane i cofa zmiany przy błędzie. Nie restartuje w trakcie wysyłania wiadomości (czeka do 30 minut). Wersja, która się nie zainstalowała, nie jest ponawiana w kółko: program czeka na nowszą. Automat wyłączysz przełącznikiem **Instaluj aktualizacje automatycznie**; przycisk instaluje na żądanie. Nigdy zdalnie.
- **Serwer z Linuksem (`--auto-update`):** aktualizuje się sam. Timer co 5 minut pobiera gałąź `main`, restartuje usługę i sprawdza, czy wstała; gdy nie, wraca do poprzedniej wersji i nie ponawia felernej. Zakładka pokazuje, czy timer jest aktywny i czy któraś wersja została odrzucona. Zob. [[server|Serwer z Linuksem]].
- **Klon gita (też na Windowsie, np. wersja robocza):** aktualizujesz poleceniem `git pull` i restartem. Przycisk instalacji jest wyłączony.
- **Rozpakowany ZIP bez instalatora:** pobierz nowy ZIP i uruchom instalator (Windows: `install.bat`, Linux: `./install.sh`).

Gdy pliki na dysku są nowsze niż działający program (po `git pull` albo aktualizacji), zakładka to zauważa i prosi o **restart**: numer wersji w nagłówku zmienia się dopiero po nim.

Numer wersji (1.0.N) rośnie z każdą zmianą. Po aktualizacji program pokazuje okienko **Co nowego**, a pełna lista jest na końcu tej pomocy.

**Baza danych i przechowywanie** (karta pod aktualizacjami): pokazuje rozmiar pliku bazy, liczbę wpisów, rozmiar i najstarszy wpis każdej tabeli. Raz na dobę program sam usuwa stare wpisy **dziennika odbioru** (domyślnie starsze niż 30 dni) i **pomiarów** szumu i CRC (starsze niż 365 dni); tylko te dwie tabele rosną bez końca (mniej więcej 1 MB na dobę, ok. 300–470 MB rocznie bez przycinania). Wiadomości, węzły, kanały i zasięg zostają (zasięg ma własny limit roku). Okresy zmienisz na karcie (0 = nie przycinaj; obowiązują od następnego przycinania). **Przytnij teraz** robi to od ręki, a gdy naraz ma zniknąć dużo wpisów (5000 albo więcej), program najpierw robi kopię bazy w folderze kopii (zostają dwie ostatnie). Po przycięciu wolne miejsce w pliku jest używane ponownie, więc plik przestaje rosnąć; **Skompaktuj bazę** zmniejsza sam plik (na kilka sekund program przestaje odpowiadać i potrzebuje wolnego miejsca ok. 1,3 raza rozmiaru bazy). Przycinanie i kompaktowanie są zablokowane przy dostępie zdalnym.""",
  """The **Updates** tab shows the **installation type** at the top, because each one updates differently:
- **Windows, installed with `install.bat`:** the program **itself** compares its files with the GitHub repository every hour (by checksums, no git needed); when there is a newer version it downloads it, installs it and restarts (for 1–3 minutes): it backs up the previous one, keeps your data and rolls back on error. It does not restart while messages are being sent (it waits up to 30 minutes). A version that failed to install is not retried over and over: the program waits for a newer one. Turn the automation off with the **Install updates automatically** switch; the button installs on demand. Never remotely.
- **Linux server (`--auto-update`):** it updates itself. A timer pulls the `main` branch every 5 minutes, restarts the service and checks that it came up; if not, it goes back to the previous version and does not retry the bad one. The tab shows whether the timer is active and whether a version was rejected. See [[server|Linux server]].
- **A git clone (also on Windows, e.g. a working copy):** update with `git pull` and a restart. The install button is disabled.
- **An unpacked ZIP without the installer:** download a new ZIP and run the installer (Windows: `install.bat`, Linux: `./install.sh`).

When the files on disk are newer than the running program (after `git pull` or an update), the tab notices and asks for a **restart**: the version number in the header changes only after it.

The version number (1.0.N) grows with every change. After an update the program shows a **What's new** window, and the full list is at the end of this help.

**Database and retention** (the card below the updates): shows the size of the database file, the number of entries, and the size and oldest entry of every table. Once a day the program deletes old entries of the **receive log** (older than 30 days by default) and of the noise and CRC **measurements** (older than 365 days) by itself; only these two tables grow forever (roughly 1 MB per day, about 300–470 MB a year if never pruned). Messages, nodes, channels and coverage stay (coverage has its own one-year limit). You change the periods on the card (0 = do not prune; they apply from the next pruning). **Prune now** does it immediately, and when a lot of entries are about to disappear at once (5000 or more) the program first makes a copy of the database in the backup folder (the last two are kept). After pruning, the free space inside the file is reused, so the file stops growing; **Compact the database** shrinks the file itself (the program does not respond for a few seconds and needs free disk space of about 1.3 times the database size). Pruning and compacting are blocked over remote access."""),

 ("server",
  "Serwer z Linuksem", "Linux server",
  """Program może działać całą dobę na serwerze z Linuksem (np. maszyna wirtualna w Proxmoksie z adapterem Bluetooth) i być dostępny w przeglądarce z każdego urządzenia w sieci lokalnej: `http://ADRES_SERWERA:8765`.

- **Instalacja:** `sudo ./install.sh --server` (zwykła instalacja bez roota: `./install.sh`, start `./start.sh`). Instalator doinstaluje pakiety, utworzy usługę systemd i zapyta o hasło. Z opcją `--auto-update` serwer sam pobiera nowe wersje z GitHuba (co 5 minut) i wraca do poprzedniej, gdy nowa nie wstanie. Odinstalowanie: `./uninstall.sh`.
- **Hasło:** dostęp z sieci lokalnej wymaga logowania (min. 12 znaków; bez ustawionego hasła połączenia są odrzucane). Przeglądarka na samym serwerze nie pyta o hasło. Hasło zmienisz poleceniem `venv/bin/python server.py --set-password`.
- **Parowanie radia z PIN-em** działa też na Linuksie: Urządzenia → Skanuj → PIN → Paruj.
- Radio łączy się z jednym klientem naraz: gdy serwer trzyma radio, telefon go nie zobaczy. Dlatego każde radio dodaj tylko tam, gdzie ma działać (np. LilyGo wyłącznie na serwerze).
- Szczegóły (Bluetooth w maszynie wirtualnej, kopiowanie danych z Windowsa): `docs/LINUX.md`.""",
  """The program can run around the clock on a Linux server (e.g. a Proxmox virtual machine with a Bluetooth adapter) and be reached in a browser from any device on the local network: `http://SERVER_ADDRESS:8765`.

- **Install:** `sudo ./install.sh --server` (a plain install without root: `./install.sh`, start with `./start.sh`). The installer adds the missing packages, creates a systemd service and asks for a password. With `--auto-update` the server fetches new versions from GitHub by itself (every 5 minutes) and goes back to the previous one if the new one does not start. Uninstall: `./uninstall.sh`.
- **Password:** access from the local network requires a login (at least 12 characters; with no password set, connections are refused). A browser on the server itself is not asked. Change the password with `venv/bin/python server.py --set-password`.
- **Pairing the radio with a PIN** works on Linux too: Devices → Scan → PIN → Pair.
- A radio talks to one client at a time: when the server holds it, your phone will not see it. So add each radio only where it should run (e.g. the LilyGo only on the server).
- Details (Bluetooth in a virtual machine, copying data from Windows): `docs/LINUX.md`."""),

 ("remote",
  "Dostęp zdalny", "Remote access",
  """Opcjonalny dostęp do programu z telefonu lub innego komputera przez tunel Cloudflare, włączany na żądanie, chroniony hasłem i TOTP. Przy dostępie zdalnym część operacji (zmiana ustawień, instalacja aktualizacji, klucze) jest zablokowana. Przeczytaj SECURITY.md w repozytorium przed włączeniem.

**Tailscale** (prywatna sieć, bez publicznego adresu) to druga, niezależna droga: wybierasz ją w instalatorze (albo instalujesz Tailscale sam), a w zakładce **Dostęp zdalny** zaznaczasz *pozwól na dostęp przez Tailscale* (wymaga hasła; domyślnie wyłączone, więc sama instalacja niczego nie otwiera). Dla HTTPS zaznacz *HTTPS przez Tailscale*. Żądania przez Tailscale mają te same zasady co tunel (hasło, blokady trybu bezpiecznego) i nie wymagają włączonego tunelu Cloudflare. Karta pokazuje, czy Tailscale jest zainstalowany i połączony, oraz adres do wpisania na telefonie.

**Instalowanie i usuwanie z programu:** karta Cloudflare ma przyciski *Zainstaluj cloudflared* (pobranie oficjalnego pliku z GitHuba do folderu bin, z sumą SHA256 i, w Windowsie, podpisem Cloudflare; bez uprawnień administratora) i *Usuń cloudflared z programu* (kasuje plik i czyści zapisany token tunelu; ten z systemu zostaje; tylko przy wyłączonym tunelu). Karta Tailscale w Windowsie ma *Zainstaluj Tailscale (winget)* (Windows poprosi o zgodę administratora), *Odłącz od MeshCore* (wyłącza dostęp i HTTPS serve, program Tailscale zostaje) i *Odinstaluj Tailscale* (tylko jeśli zainstalował go MeshCore). Na Linuksie instalacja i odinstalowanie programu Tailscale wymagają roota, więc karta podaje polecenie. Z wiersza poleceń to samo robią `install.sh --remote-only --remote ...`, `install.sh --remote-remove ...` oraz `install.bat -RemoteOnly -Remote ...` i `install.bat -RemoveRemote ...`; program odinstalowujemy tylko, gdy to MeshCore go zainstalował (znacznik w danych).""",
  """Optional access to the program from a phone or another computer through a Cloudflare tunnel, started on demand and protected by a password and TOTP. Some operations (changing settings, installing updates, keys) are blocked over remote access. Read SECURITY.md in the repository before enabling it.

**Tailscale** (a private network, no public address) is a second, independent way in: choose it in the installer (or install Tailscale yourself) and in the **Remote access** tab tick *allow access through Tailscale* (needs a password; off by default, so installing alone opens nothing). For HTTPS tick *HTTPS through Tailscale*. Requests through Tailscale follow the same rules as the tunnel (password, safe-mode restrictions) and do not need the Cloudflare tunnel to be on. The card shows whether Tailscale is installed and connected, and the address to type on your phone.

**Installing and removing from the program:** the Cloudflare card has *Install cloudflared* (downloads the official file from GitHub into the bin folder, with its SHA256 and, on Windows, the Cloudflare signature checked; no administrator rights) and *Remove cloudflared from the program* (deletes the file and clears the saved tunnel token; one installed on the system stays; only while the tunnel is off). On Windows the Tailscale card has *Install Tailscale (winget)* (Windows asks for administrator approval), *Disconnect from MeshCore* (turns off access and HTTPS serve, the Tailscale program stays) and *Uninstall Tailscale* (only if MeshCore installed it). On Linux installing and uninstalling the Tailscale program need root, so the card shows the command. From the command line `install.sh --remote-only --remote ...`, `install.sh --remote-remove ...`, `install.bat -RemoteOnly -Remote ...` and `install.bat -RemoveRemote ...` do the same; the program is uninstalled only when MeshCore installed it (a marker in the data)."""),

 ("trouble",
  "Kiedy coś nie działa", "When something does not work",
  """**Radio wisi na „łączenie”:** użyj **Połącz ponownie**. Jeśli radia nie widać w skanie BLE: sprawdź zasilanie, wciśnij RST, rozłącz je w telefonie. Gdy po resecie nadal znika (nie widać go też na USB), to zwykle sprzęt: zasilanie, kabel albo gniazdo.

**Błąd „sparuj urządzenie z komputerem”:** Windows nie ma jeszcze parowania. Urządzenia → Skanuj → PIN → Paruj.

**Telefon nie łączy się z radiem:** trzyma je komputer. Kliknij przy nim **Wyłącz** w programie.

**Pusty albo dziwny wpis na liście urządzeń** (bez adresu): usuń go i dodaj radio przez skanowanie.

**Kontakty znikają z radia:** radio ma limit 350 i nadpisuje najstarsze. Program pamięta wszystkie w bazie (**Przywróć do radia**). Podgląd zdarzeń: Urządzenia → Kontakty w radiu.

**Test #bot świeci na czerwono, choć bot odpowiedział:** zobacz [[tests|Testy #bot]]. Odpowiedź mogła być bez Twojej nazwy; sprawdź też, czy radio ma kanał o nazwie #bot.

**Brak trasy przy wiadomości:** trasę widać tylko wtedy, gdy któreś z radiów podłączonych do komputera usłyszało pakiet.

**Nie widać nowej funkcji po aktualizacji:** odśwież stronę klawiszami Ctrl+F5.""",
  """**The radio is stuck on "connecting":** use **Reconnect**. If the radio does not show up in the BLE scan: check the power, press RST, disconnect it on your phone. If it keeps vanishing after a reset (and is not visible over USB either), it is usually hardware: power, cable or socket.

**Error "pair the device with the computer":** Windows has no pairing yet. Devices → Scan → PIN → Pair.

**Your phone cannot connect to the radio:** the computer is holding it. Click **Disable** next to it in the program.

**An empty or odd entry in the device list** (no address): remove it and add the radio through scanning.

**Contacts vanish from the radio:** the radio has a limit of 350 and overwrites the oldest. The program remembers all of them in its database (**Restore to radio**). Event view: Devices → Contacts in the radio.

**The #bot test is red although the bot replied:** see [[tests|#bot tests]]. The reply may have had no name in it; also check that the radio has a channel called #bot.

**No route shown for a message:** the route is shown only when one of the radios connected to the computer heard the packet.

**A new feature is not visible after an update:** refresh the page with Ctrl+F5."""),
]

NEWS = [
 ("1.0.74", ["Wiadomość, która dotarła zapisaną trasą (direct), ma w nagłówku „trasa zapisana” zamiast mylącego „255 hop”; odpowiedzi bota też nie wypisują takiej wartości."],
            ["A message that arrived over a saved route (direct) shows “saved route” in its header instead of the misleading “255 hop”; bot replies no longer print such a value either."]),
 ("1.0.73", ["**Dostęp zdalny przez Tailscale** (prywatna sieć) obok tunelu Cloudflare: karta w zakładce Dostęp zdalny (status, adres, przełącznik dostępu i HTTPS), wybór przy instalacji w Windowsie i Linuksie (`-Remote` / `--remote`). Domyślnie wyłączony, wymaga hasła, ma te same blokady co tunel. Dodawanie i usuwanie później: przyciski w programie (cloudflared; Tailscale w Windowsie), `--remote-only` / `--remote-remove` i `-RemoteOnly` / `-RemoveRemote` w instalatorach; odinstalowanie pyta, co zrobić z dostępem zdalnym, a program Tailscale usuwamy tylko, gdy zainstalował go MeshCore. **Baza danych:** raz na dobę program sam przycina stare wpisy dziennika odbioru (30 dni) i pomiarów (365 dni); karta „Baza danych i przechowywanie” w zakładce Aktualizacje pokazuje rozmiary, pozwala zmienić okresy, przyciąć od ręki i skompaktować plik."],
            ["**Remote access through Tailscale** (a private network) next to the Cloudflare tunnel: a card in the Remote access tab (status, address, access and HTTPS switches), chosen at install time on Windows and Linux (`-Remote` / `--remote`). Off by default, needs a password and has the same restrictions as the tunnel. Adding and removing later: buttons in the program (cloudflared; Tailscale on Windows), `--remote-only` / `--remote-remove` and `-RemoteOnly` / `-RemoveRemote` in the installers; uninstalling asks what to do with remote access, and the Tailscale program is removed only if MeshCore installed it. **Database:** once a day the program prunes old receive log entries (30 days) and measurements (365 days) by itself; the “Database and retention” card in the Updates tab shows the sizes, lets you change the periods, prune right away and compact the file."]),
 ("1.0.72", ["`!path`: przemiennik o nieznanej nazwie jest pokazywany jako jego skrót (np. `42b2`) zamiast „?”."],
            ["`!path`: a repeater with an unknown name is shown as its hash (e.g. `42b2`) instead of “?”."]),
 ("1.0.71", ["Bot ma **twardy limit godzinowy** odpowiedzi (domyślnie 20 na godzinę, do ustawienia 1–120), liczony z bazy, więc przeżywa restart; po jego przekroczeniu bot milczy i zapisuje to w dzienniku."],
            ["The bot has a **hard hourly reply limit** (20 per hour by default, adjustable 1–120), counted from the database so it survives a restart; once exceeded the bot stays silent and notes it in the log."]),
 ("1.0.70", ["Na kanale przy wiadomości od kogoś jest przycisk **↩**: wstawia `@[Nazwa] ` w polu pisania, żeby odpowiedzieć konkretnej osobie."],
            ["On a channel, a message from someone else has a **↩** button: it inserts `@[Name] ` in the message box to reply to that person."]),
 ("1.0.69", ["Kreator radia bota wymaga pozycji (bot bez pozycji nie ma sensu): wpisana wygrywa, w przeciwnym razie zostaje pozycja radia, potem ze źródła, a gdy jej nie ma, kreator prosi o wpisanie. Zawsze włącza udostępnianie pozycji w anonsach. Bot: opcja **odpowiadaj też na wiadomości z moich innych radiów** (domyślnie wyłączona), do testów z własnego radia; radio bota nigdy nie odpowiada samemu sobie."],
            ["The bot radio wizard requires a position (a bot without a position makes no sense): a typed one wins, otherwise the radio's own stays, then the source's, and if there is none it asks you to enter one. It always turns on sharing the position in adverts. Bot: the option **also answer messages from my other radios** (off by default), for tests from your own radio; the bot radio never answers itself."]),
 ("1.0.68", ["Kreator radia bota nie zeruje już udostępniania pozycji w anonsach ani telemetrii: zmienia tylko tryb dodawania kontaktów, a pozostałe ustawienia zostają takie, jakie radio miało (albo z radia źródłowego)."],
            ["The bot radio wizard no longer resets location sharing in adverts or telemetry: it changes only the contact add mode and leaves the other settings as the radio had them (or as the source radio has them)."]),
 ("1.0.67", ["`!path` częściej podaje trasę: pakiet jest szukany w dzienniku odbioru po treści wiadomości, nie tylko po liczbie hopów i SNR (na ruchliwym kanale wiele pakietów wygląda tak samo)."],
            ["`!path` gives the route more often: the packet is looked up in the receive log by the message text, not only by hop count and SNR (on a busy channel many packets look alike)."]),
 ("1.0.66", ["Radio bota można **znaleźć, sparować i dodać prosto z zakładki Bot**; w trybie „tylko bot” od pierwszego połączenia program niczego z radia nie importuje (kontakty, wiadomości prywatne, zaległe wiadomości, obce kanały, anonsy z tabeli, dziennik odbioru w bazie). Pozycję radia można ustawić także poza kreatorem."],
            ["The bot radio can be **found, paired and added straight from the Bot tab**; in “bot only” mode the program imports nothing from the radio from the very first connection (contacts, private messages, queued messages, foreign channels, adverts from its table, the receive log in the database). The radio position can also be set outside the wizard."]),
 ("1.0.65", ["**Radio tylko dla bota** i kreator **Konfiguruj radio bota…** (zakładka Bot): konfiguracja radia od A do Z (nazwa, parametry, kanały z kluczami, nowy klucz z weryfikacją, anons), zapis i odtwarzanie profilu bota. Bot odpowiada tylko na to, co usłyszało jego radio, a przy problemie (brak radia lub kanału) mówi, co jest nie tak."],
            ["**Bot-only radio** and the **Set up the bot radio…** wizard (Bot tab): full configuration of a radio (name, parameters, channels with keys, a new key with verification, advert), saving and restoring a bot profile. The bot answers only what its own radio heard and says what is wrong when it cannot (no radio or channel)."]),
 ("1.0.64", ["Naprawiony status „nie słyszałem żadnego powtórzenia” przy dłuższych wiadomościach (także odpowiedziach bota): echo było, ale program go nie rozpoznawał."],
            ["Fixed the “no repeat heard” status for longer messages (including bot replies): the echo was there but the program did not recognise it."]),
 ("1.0.63", ["Bot czeka z odpowiedzią dłużej przy większej liczbie skoków (4 s + 2 s na skok), żeby nie wchodzić w falę powtórzeń."],
            ["The bot waits longer before replying when the message came over more hops (4 s + 2 s per hop), so it does not collide with the wave of repeats."]),
 ("1.0.62", ["Bot: **`!ping`** jest krótki (skoki i SNR), a nowa komenda **`!path`** podaje trasę przez przemienniki i odległość do pytającego, gdy da się je ustalić."],
            ["Bot: **`!ping`** is short (hops and SNR) and the new **`!path`** command gives the route through the repeaters and the distance to the asker when they can be worked out."]),
 ("1.0.61", ["**Bot na kanale** (zakładka Bot, domyślnie wyłączony): odpowiada na `!ping`, `!status`, `!czas`, `!help` na wybranym kanale wybranym radiem, z limitami i ochroną przed pętlą z innymi botami, z podglądem odpowiedzi i dziennikiem."],
            ["**Channel bot** (Bot tab, off by default): answers `!ping`, `!status`, `!czas`, `!help` on a chosen channel with a chosen radio, with limits and protection against loops with other bots, with a reply preview and a log."]),
 ("1.0.60", ["Zakładka **Topologia** wróciła do menu jako skrót: otwiera mapę z włączoną warstwą sieci (**Mapa** z menu pokazuje samą mapę)."],
            ["The **Topology** tab is back in the menu as a shortcut: it opens the map with the network layer on (**Map** from the menu shows the plain map)."]),
 ("1.0.59", ["**Topologia jest teraz na mapie** (zakładka Mapa, warstwa „Sieć”): usunąłem osobny, nieczytelny graf. Okres od 1 do 24 godzin (z sensownym progiem pakietów dla każdego), tabela węzłów kluczowych pod mapą."],
            ["**Topology is now on the map** (Map tab, “Network” layer): the separate, hard-to-read graph is gone. A period from 1 to 24 hours (with a sensible packet threshold for each), a key-nodes table below the map."]),
 ("1.0.58", ["**Windows aktualizuje się sam:** co godzinę sprawdza GitHub, a gdy jest nowsza wersja, pobiera ją, instaluje i restartuje program (nie w trakcie wysyłania wiadomości). Przełącznik **Instaluj aktualizacje automatycznie** w zakładce Aktualizacje."],
            ["**Windows updates itself:** every hour it checks GitHub and, when a newer version exists, downloads it, installs it and restarts the program (not while messages are being sent). An **Install updates automatically** switch in the Updates tab."]),
 ("1.0.56", ["**Animacje na mapie sieci:** impulsy biegną po łączach, gdy radio odbiera pakiet (na żywo), węzły, do których dotarł pakiet, chwilę świecą, a warstwa i zaznaczenie pojawiają się płynnie. Przełącznik **animacje** (domyślnie wyłączony przy ustawieniu systemu „ogranicz ruch”).", "**Odtwarzanie historii:** pakiety z ostatniej godziny do doby odtwarzane przyspieszone (×60 do ×7200), z suwakiem czasu i pauzą.", "Zakładka **Aktualizacje** rozróżnia rodzaj instalacji (Windows z instalatora, serwer z Linuksem, klon gita, ZIP), pokazuje stan automatycznych aktualizacji serwera i prosi o restart, gdy pliki na dysku są nowsze niż działający program."],
            ["**Animations on the network map:** pulses travel along the links when a radio receives a packet (live), nodes a packet reached glow briefly, and the layer and selection fade in smoothly. An **animations** switch (off by default when the system says “reduce motion”).", "**History replay:** packets from the last hour up to a day played back sped up (×60 to ×7200), with a time slider and pause.", "The **Updates** tab tells the installation types apart (Windows installer, Linux server, git clone, ZIP), shows the state of the server's automatic updates and asks for a restart when the files on disk are newer than the running program."]),
 ("1.0.55", ["**Mapa: warstwa „Sieć (kto kogo słyszy)”**: połączenia między repeaterami na tle mapy z filtrami (okres, minimum pakietów, SNR, tylko repeatery, tylko szkielet); kliknięcie węzła pokazuje jego sąsiadów.", "Naprawione ukrywanie wierszy ustawień (np. zasięgu odbioru), które mimo wyłączenia pokazywały się na Mapie."],
            ["**Map: a “Network (who hears whom)” layer**: links between repeaters over the map with filters (period, minimum packets, SNR, repeaters only, backbone only); clicking a node shows its neighbours.", "Fixed hiding of settings rows (e.g. reception range) that stayed visible on the Map even when turned off."]),
 ("1.0.54", ["**Wyszukiwarka wiadomości** (cała historia, kilka słów, nadawca, daty; kliknięcie otwiera rozmowę w miejscu wiadomości).", "**Topologia**: graf „kto kogo słyszy” z dziennika odbioru, z oceną węzłów kluczowych.", "**Zakłócenia wg godziny i dnia tygodnia**: mapa cieplna szumu i błędów CRC w Repeaterach.", "Poprawka **trace ze skrótem 4 B** (poprawne flagi, dopuszczalne długości 1, 2, 4, 8 B)."],
            ["**Message search** (the whole history, several words, sender, dates; a click opens the conversation at the message).", "**Topology**: a “who hears whom” graph from the receive log, with a rating of key nodes.", "**Interference by hour and weekday**: a heat map of noise and CRC errors in Repeaters.", "Fix for **trace with a 4 B hash** (correct flags, lengths 1, 2, 4, 8 B allowed)."]),
 ("1.0.53", ["**Linux**: instalator `install.sh` (zwykły i serwerowy z usługą systemd i autoaktualizacją), `start.sh`, `uninstall.sh`; nowy rozdział pomocy o serwerze i instrukcja po angielsku."],
            ["**Linux**: the `install.sh` installer (plain, and server mode with a systemd service and auto-update), `start.sh`, `uninstall.sh`; a new help chapter about the server and an English guide."]),
 ("1.0.52", ["**Repeatery**: dodatkowy kafelek **Błędy CRC (1 h)** pokazuje stan „tu i teraz”, obok dotychczasowego z 24 godzin."],
            ["**Repeaters**: an extra **CRC errors (1 h)** tile shows the “right now” state next to the existing 24 h one."]),
 ("1.0.51", ["**Parowanie z PIN-em na Linuksie** (BlueZ): przycisk **Paruj (PIN)** działa teraz także tam."],
            ["**Pairing with a PIN on Linux** (BlueZ): the **Pair (PIN)** button now works there too."]),
 ("1.0.49", ["**Serwer w sieci lokalnej**: program może słuchać w sieci (zmienna `MESHCORE_HOST`), połączenia spoza komputera wymagają hasła (`--set-password`). Na Linuksie aktualizacje z GitHuba co 5 minut z automatycznym cofnięciem."],
            ["**Server on the local network**: the program can listen on the network (`MESHCORE_HOST`), connections from other computers need a password (`--set-password`). On Linux, updates from GitHub every 5 minutes with an automatic rollback."]),
 ("1.0.48", ["**Wykresy repeatera**: przełącznik **wygładź**, kropki w miejscach prawdziwych pomiarów, zacieniowane przedziały bez danych, podpowiedź z najbliższą próbką."],
            ["**Repeater charts**: a **smooth** switch, dots at the real measurements, shaded periods without data, a tooltip with the nearest sample."]),
 ("1.0.47", ["Status repeatera jest zbierany przez **dowolne podłączone radio, które go zna** (nie tylko skonfigurowane); wiek danych jest pokazywany dla repeatera, nie dla radia."],
            ["The repeater status is collected through **any connected radio that knows it** (not only the configured one); the age of the data is shown per repeater, not per radio."]),
 ("1.0.46", ["**Wyłączenie radia** w trakcie łączenia przerywa łączenie (radio nie włącza się samo)."],
            ["**Disabling a radio** while it is connecting cancels the connection (the radio no longer switches itself back on)."]),
 ("1.0.45", ["Wiadomość do kontaktu spoza radia: program pyta, czy dodać go do radia, i wysyła."],
            ["A message to a contact that is not in the radio: the program asks whether to add it to the radio, and sends it."]),
 ("1.0.44", ["**Trace** jako wizualizacja: łańcuch repeaterów z kolorowymi odcinkami i SNR w obie strony, najsłabszy odcinek, automatyczne ponawianie i domyślny powrót tą samą drogą.", "Ping pokazuje próby kolorami i podpowiada, gdy repeater wymaga logowania."],
            ["**Trace** is now drawn as a chain of repeaters with coloured links and SNR both ways, the weakest link, automatic retries and returning the same way by default.", "Ping shows the attempts in colour and explains when a repeater needs a login."]),
 ("1.0.43", ["Rozłączenia spowodowane uśpieniem komputera nie obniżają już oceny łącza Bluetooth."],
            ["Disconnects caused by the computer going to sleep no longer lower the Bluetooth link grade."]),
 ("1.0.42", ["**Repeatery** czytelniej: kafelki stanu z oceną (bateria, szum, błędy CRC, SNR, RSSI, czas pracy), status pogrupowany w ludzkich jednostkach, sąsiedzi z paskiem SNR i odległością.", "Wykresy: dokładne wartości po najechaniu myszą, wybór radiów w legendzie (domyślnie repeater), uśrednione linie i naprawione fałszywe piki."],
            ["**Repeaters** are easier to read: health tiles with a verdict (battery, noise, CRC errors, SNR, RSSI, uptime), status grouped in human units, neighbours with an SNR bar and distance.", "Charts: exact values on hover, pick radios in the legend (the repeater by default), averaged lines and fixed false spikes."]),
 ("1.0.41", ["**Wolny odczyt** kontaktów (Urządzenia, przy każdym radiu): dla słabych adapterów Bluetooth, które gubią kontakty. Radia czytają się po jednym, a brakujące kontakty są dobierane pojedynczo, także gdy odczyt urwie się w połowie.", "Licznik zerwań łącza Bluetooth zaczyna od zera po każdym uruchomieniu programu."],
            ["**Slow read** of contacts (Devices, per radio): for weak Bluetooth adapters that lose contacts. Radios are read one at a time and missing contacts are fetched individually, also when the read breaks off halfway.", "The Bluetooth link drop counter starts from zero every time the program starts."]),
 ("1.0.40", ["Wskaźnik jakości łącza Bluetooth pokazuje obecny stan: ocenę obniżają tylko zerwania z ostatnich 30 minut, nie z całej doby."],
            ["The Bluetooth link indicator shows the current state: only drops from the last 30 minutes lower the grade, not the whole day."]),
 ("1.0.37", ["Kontakty z kolejnych prób odczytu są łączone: gdy radio w każdej próbie pomija inny zestaw, komplet uzbiera się z kilku prób, zamiast wisieć na „330 z 330”.", "Diagnostyka nieudanego odczytu kontaktów: w konsoli i w dzienniku zdarzeń radia widać, ile kontaktów dotarło, czy radio skończyło samo, które są ostatnie i których brakuje; baner w Kontaktach podaje, na którym kontakcie odczyt się kończy."],
            ["Contacts from successive read attempts are merged: when the radio leaves out a different set each time, the full table is collected from several attempts instead of hanging at “330 of 330”.", "Diagnostics for a failed contact read: the console and the radio's event log show how many contacts arrived, whether the radio finished by itself, which were the last ones and which are missing; the banner in Contacts says at which contact the read ends."]),
 ("1.0.34", ["Szybszy odczyt kontaktów: urwany odczyt jest wykrywany po 15 s bez nowych kontaktów (a nie po minucie), komplet jest uznawany, gdy dotarły wszystkie zapowiedziane kontakty, a ponowienia idą po 2 s, potem co 5 s."],
            ["Faster contact reading: an interrupted read is detected after 15 s without new contacts (instead of a minute), a read is accepted as complete when all announced contacts have arrived, and retries come after 2 s, then every 5 s."]),
 ("1.0.32", ["**Jakość łącza Bluetooth** dla każdego radia: ocena dobre / średnie / słabe z czasu odpowiedzi, zerwań w 24 h i szybkości wczytania kontaktów.", "Przyczyna nieudanego odczytu kontaktów jest wypisywana w konsoli."],
            ["**Bluetooth link quality** for every radio: a good / fair / poor rating from the response time, drops in 24 h and the contact loading speed.", "The reason for a failed contact read is printed in the console."]),
 ("1.0.31", ["Kontakty wczytują się **w tle**: radio jest używalne po kilku sekundach, postęp widać przy radiu („wczytano 174 z 350”), a przerwany odczyt jest sygnalizowany i sam ponawiany."],
            ["Contacts load **in the background**: the radio is usable after a few seconds, progress is shown next to the radio (“loaded 174 of 350”), and an interrupted read is reported and retried automatically."]),
 ("1.0.30", ["Wiadomości **do Ciebie** na kanałach mają własne wyróżnienie (w każdym zapisie nazwy), odpowiedzi botów bez nazwy są oznaczane jako „prawdopodobnie do Ciebie”, a przy kanale jest licznik **@**."],
            ["Messages **to you** on channels have their own highlight (in any way of writing the name), nameless bot replies are marked “probably for you”, and a channel shows an **@** counter."]),
 ("1.0.29", ["**Nieprzeczytane** zapamiętuje program: licznik znika dopiero po otwarciu rozmowy, nowe wiadomości są wyróżnione, a licznik i przycisk **Oznacz wszystko jako przeczytane** pozwalają je oznaczyć bez otwierania."],
            ["**Unread** is remembered by the program: the counter goes away only when you open the conversation, new messages are highlighted, and the counter and the **Mark all as read** button let you clear them without opening."]),
 ("1.0.27", ["W Pomocy przycisk **← Wróć do …** po wejściu z przycisku „?”."],
            ["A **← Back to …** button in Help after opening it from a “?” button."]),
 ("1.0.26", ["Zakładka **Pomoc** z wyszukiwarką i przyciskami „?” przy trudniejszych funkcjach.", "Okienko **Co nowego** po aktualizacji."],
            ["A **Help** tab with search and “?” buttons next to the trickier features.", "A **What's new** window after an update."]),
 ("1.0.25", ["**Zasięg odbioru** na mapie: kolor wg SNR, źródła (radia i odpytywane repeatery), porównanie przed i po zmianie anteny, wykluczanie węzłów."],
            ["**Reception range** on the map: colour by SNR, sources (radios and polled repeaters), before and after an antenna change, excluding nodes."]),
 ("1.0.24", ["Łączenie z radiem: widoczny etap i czas, limit 40 s, odliczanie do ponowienia i przycisk **Połącz ponownie**."],
            ["Connecting to a radio: visible stage and time, a 40 s limit, a countdown to the retry and a **Reconnect** button."]),
 ("1.0.23", ["**Pilnowane kontakty**: dzwonek przy kontakcie i okienko z szybką odpowiedzią, dźwiękiem i powiadomieniem."],
            ["**Watched contacts**: a bell next to a contact and a pop-up with quick reply, sound and notification."]),
 ("1.0.22", ["Testy #bot rozpoznają różne sposoby zwracania się botów, pokazują wszystkie odpowiedzi i odpowiedzi „prawdopodobnie do Ciebie”."],
            ["#bot tests recognise the different ways bots address you, show all replies and “probably for you” replies."]),
 ("1.0.21", ["Radia z tym samym kluczem mają **wspólne kanały** (brakujące są dopisywane przy połączeniu).", "Historia kanałów wg klucza kanału, nie numeru miejsca.", "Nie da się dodać urządzenia bez adresu."],
            ["Radios with the same key share their **channels** (missing ones are added on connect).", "Channel history follows the channel key, not the slot number.", "A device without an address can no longer be added."]),
 ("1.0.20", ["**Rozmowy prywatne osobno dla każdego klucza**; w Kontaktach wybór radia albo wszystkich radiów."],
            ["**Direct messages per key**; in Contacts you can choose one radio or all radios."]),
 ("1.0.19", ["Trasa także przy ACK dostarczonym w pakiecie PATH."],
            ["A route is also shown for an ACK delivered in a PATH packet."]),
 ("1.0.18", ["Numer wersji rośnie z każdą zmianą (1.0.N)."],
            ["The version number grows with every change (1.0.N)."]),
]
