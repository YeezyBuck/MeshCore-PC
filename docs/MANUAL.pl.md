# MeshCore PC: instrukcja

Ta sama treść jest w programie, w zakładce **Pomoc**. [English version](MANUAL.md)

## Pierwsze kroki

Program łączy się z Twoimi radiami MeshCore przez Bluetooth i pokazuje wiadomości, kontakty, mapę i narzędzia w przeglądarce.

**Podłączenie radia:**
- Rozłącz radio w telefonie (Bluetooth pozwala na jednego klienta naraz).
- Wejdź w **Urządzenia** i kliknij **Skanuj urządzenia BLE**.
- Wpisz PIN z ekranu radia i kliknij **Paruj (PIN)**, potem **Dodaj**.
- Poczekaj, aż kropka przy radiu zzielenieje. Wczytywanie kilkuset kontaktów trwa chwilę.

Przy wyjściu z domu **wyłącz** radio w programie (**Urządzenia → Wyłącz**), żeby telefon mógł się z nim połączyć.

Co dalej: [łączenie z radiem](#łączenie-z-radiem), [wiadomości](#wiadomości), [kontakty](#kontakty).

## Łączenie z radiem

Przy łączeniu widać etap i upływający czas: **łączę przez Bluetooth**, **czytam kanały**. Radio jest używalne zaraz potem (wiadomości, kanały, wysyłanie), a kontakty wczytują się w tle: przy radiu widać **kontakty: wczytano 174 z 350**, a kropka jest żółta, dopóki odczyt się nie skończy.

- Na samo połączenie program czeka do 40 s. Jeśli radio nie odpowiada, pojawia się błąd z podpowiedzią i odliczanie do ponowienia.
- Przycisk **Połącz ponownie** (Urządzenia) przerywa bieżącą próbę i zaczyna od zera.
- Jeśli odczyt kontaktów się urwie, program pokazuje to wprost („odczyt się urwał, ponawiam za … s”) i sam ponawia (po 2 s, potem co 5 s), a w tym czasie **niczego nie usuwa z pamięci** na podstawie niepełnej listy. W Kontaktach część pozycji może być chwilowo oznaczona „tylko u nas”, choć w radiu jest. Kontakty z kolejnych prób są **łączone**: jeśli radio w każdej próbie pomija inny zestaw, komplet uzbiera się z kilku prób. Pomaga przysunąć radio do komputera, zasilić je z ładowarki i wyłączyć Bluetooth w telefonie.

**Wolny odczyt (słaby adapter Bluetooth):** jeśli radio z kilkuset kontaktami nigdy nie dochodzi do kompletu (np. „233 z 330” za każdym razem), a inne komputery czytają je bez kłopotu, adapter w komputerze nie nadąża odbierać długiego strumienia. W **Urządzenia** zaznacz przy tym radiu **Wolny odczyt**. Program czyta wtedy radia **po jednym**, a kontakty, których strumień nie przyniósł, dobiera **pojedynczo** z krótkimi przerwami. Odczyt trwa dłużej, ale dochodzi do końca. Zwykle lepszym rozwiązaniem jest tani kluczyk USB Bluetooth 5.x.
- Radio, które trzyma telefon albo inny program, nie jest widoczne dla komputera.

**Jakość łącza Bluetooth:** przy każdym radiu widać ocenę **dobre / średnie / słabe** (trzy kreski obok nazwy u góry i kolumna **Jakość łącza BLE** w Urządzeniach). Program nie może odczytać siły sygnału połączonego radia (Windows jej nie udostępnia), więc ocenia pośrednio: **czas odpowiedzi** radia na co minutę wysyłane najtańsze polecenie (poniżej 0,5 s dobrze, powyżej 1,5 s słabo), **nieudane pomiary** z ostatnich dziesięciu, **zerwania łącza z ostatnich 30 minut** (jedno daje najwyżej „średnie”, trzy „słabe”; starsze nie obniżają oceny, licznik zaczyna od zera po każdym uruchomieniu programu, liczbę od startu widać po najechaniu myszą; rozłączenia spowodowane uśpieniem komputera nie są liczone) i **szybkość wczytania kontaktów** (poniżej 1,5 kontaktu na sekundę to najwyżej „średnie”). Zerwania są też w dzienniku zdarzeń radia. Liczby zobaczysz po najechaniu myszą.

Więcej: [kiedy coś nie działa](#kiedy-coś-nie-działa).

## Wiadomości

**Kanały** są wspólne dla wszystkich Twoich radiów: ta sama historia, niezależnie od tego, na którym miejscu kanał stoi w danym radiu. Wiadomość wysyłasz z radia wybranego na górnym pasku.

**Wiadomości prywatne** należą do klucza radia: radia z tym samym kluczem (np. V3, Lily i telefon) mają wspólne rozmowy, radio z innym kluczem ma osobne. Zobacz [klucz i tożsamość](#klucz-i-tożsamość).

**Status wiadomości prywatnej:**
- Program wysyła do 5 prób. Pierwsze dwie idą zapisaną trasą, od trzeciej kasuje trasę i wysyła flood.
- Zielone **ACK** oznacza, że odbiorca potwierdził odbiór. **Brak ACK** nie zawsze znaczy, że nie dotarło, bo samo potwierdzenie mogło zginąć.
- **Ponów (flood)** wysyła ponownie z wymuszeniem floodu.
- **Pokaż trasę na mapie** i link do analizatora pojawiają się, gdy któreś z radiów usłyszało pakiet.

**Wyszukiwanie:** pole nad listą rozmów przeszukuje całą historię (wszystkie kanały i rozmowy). Wpisz jedno lub kilka słów (wszystkie muszą wystąpić, wielkość liter i polskie znaki nie mają znaczenia), a w razie potrzeby zawęź: kanały albo prywatne, nadawca, daty od-do. Kliknięcie wyniku otwiera tę rozmowę w miejscu wiadomości i ją podświetla. Najnowsze wyniki są na górze (do 100 naraz).

**Nieprzeczytane:** licznik przy kanale albo rozmowie znika dopiero po jej otwarciu (program pamięta to po swojej stronie, więc odświeżenie strony go nie kasuje). Nowe wiadomości w otwartej rozmowie mają kolorową kreskę z lewej i linię **nowe wiadomości**. Kliknięcie w sam licznik albo **Oznacz wszystko jako przeczytane** oznacza rozmowy bez otwierania.

**„trasa zapisana” zamiast liczby hopów:** wiadomość prywatna, która dotarła zapisaną trasą (direct), ma w nagłówku „trasa zapisana” (radio podaje wtedy wartość 255). Lista przemienników zużywa się po drodze, więc ani liczby hopów, ani repeaterów nie da się odczytać; to nie błąd. Prawdziwą liczbę hopów zobaczysz przy wiadomości wysłanej flood-em (gdy trasa została unieważniona).

**Odpowiadanie na kanale:** przy wiadomości od kogoś jest przycisk **↩**. Wstawia on w polu pisania `@[Nazwa] ` (tak zwracają się do siebie ludzie i boty w MeshCore, a program rozpoznaje to jako wiadomość „do Ciebie”) i ustawia kursor za nim. Kolejne kliknięcie podmienia zwrot, nie dopisuje drugiego. Wiadomość wciąż mieści się w limicie 160 bajtów razem z nazwą.

**Wiadomości do Ciebie na kanałach:** wiadomość, w której ktoś zwraca się do Ciebie (np. odpowiedź bota z `@[nazwa]`, `@nazwa` albo samą nazwą), ma bursztynową kreskę i dopisek **↩ do Ciebie**. Odpowiedź bota **bez nazwy**, która przyszła do 45 s po Twojej wiadomości na tym samym kanale, jest oznaczona przerywaną kreską jako **prawdopodobnie do Ciebie**; jeśli w tym czasie pytał też ktoś inny, nie jest oznaczana. Przy kanale obok licznika jest znaczek **@N** z liczbą nieprzeczytanych wiadomości do Ciebie.

## Kontakty

Lista pokazuje wszystkie węzły, które program zna, i oznacza, które są w pamięci radia, a które tylko w bazie programu (radio ma limit 350 kontaktów i nadpisuje najstarsze).

- **Kontakty z:** wybierasz radio albo **wszystkie radia**. Przy wszystkich widać przy kontakcie, w których radiach jest.
- **Przywróć do radia** dopisuje węzeł znany tylko programowi z powrotem do radia.
- Gwiazdka oznacza ulubiony; ulubione radio nadpisuje na końcu.
- **Dodaj kontakt** przyjmuje link z analizatora albo kod QR i sam uzupełnia nazwę, typ i pozycję.
- **Brakujące pozycje** program uzupełnia sam z bazy węzłów i z Litescope (wysyła tylko klucz publiczny) i dopisuje do radia; ulubione zostają tylko w programie. Można to wyłączyć przełącznikiem nad listą.
- **Kopiuj ulubione do** przenosi ulubione do drugiego radia.

Ustawienia radia dotyczące kontaktów (nadpisywanie, typy, dziennik zdarzeń) są w **Urządzenia → Kontakty w radiu**.

## Pilnowane kontakty

Dzwonek **🔕 pilnuj** przy kontakcie (w Kontaktach albo nad rozmową) włącza okienko: gdy ten kontakt napisze do Ciebie wiadomość prywatną, wyskakuje okienko z treścią i polem szybkiej odpowiedzi.

- Odpowiedź wychodzi z radia, które odebrało wiadomość, i w okienku widać ACK.
- Kolejne wiadomości od tej osoby dopisują się do tego samego okienka.
- Dźwięk wyłączysz polem **dźwięk** w okienku. Gdy karta jest w tle, przeglądarka pokaże też powiadomienie systemowe (zgódź się, gdy zapyta).
- Okienko działa tylko wtedy, gdy strona programu jest otwarta.

## Kanały

Radia z tym samym kluczem mają te same kanały: kanał dodany na jednym trafia do pozostałych, gdy się połączą (w wolne miejsca, nic nie jest nadpisywane).

- **Dodanie** kanału: Urządzenia → Kanały. Nazwa z # liczy klucz z nazwy, inne nazwy wymagają klucza hex.
- **Usunięcie w programie** usuwa kanał ze wszystkich Twoich radiów. Usunięcie tylko w telefonie nie wystarczy, kanał wróci po połączeniu z komputerem.
- Test z zakładki Testy używa kanału **#bot**, gdziekolwiek stoi.
- Radio z innym kluczem ma własne kanały i nie jest synchronizowane.

## Klucz i tożsamość

Każde radio ma klucz. Dla innych użytkowników klucz to Ty.

- **Ten sam klucz** (klony): jedna tożsamość. Wiadomość prywatna może dotrzeć do kilku radiów naraz i każde odeśle ACK. Nadawca zobaczy „doręczone”, nawet jeśli telefon w tym czasie był poza zasięgiem; wiadomość czeka wtedy w programie na komputerze.
- **Inny klucz**: osobna tożsamość z własnymi rozmowami, kontaktami i kanałami.
- Wiadomości nie synchronizują się między radiami: każde ma to, co samo usłyszało. W programie widzisz wiadomości wszystkich radiów podłączonych do komputera.
- Wysyłasz zawsze z radia wybranego na górnym pasku.

## Zasięg odbioru

Mapa → **Zasięg odbioru** pokazuje, kogo Twoje radia słyszą **bezpośrednio** i z jakim SNR. Kolor punktu to najlepszy SNR (czerwony słaby, zielony dobry), grubość linii to liczba pakietów.

**Źródło** do wyboru:
- **wszystkie moje radia** albo konkretne radio: to, co ono samo słyszy (ostatni repeater na trasie pakietu i anonsy z bliska),
- **sąsiedzi repeatera: …**: lista sąsiadów odpytywanego repeatera, rysowana od jego pozycji. Repeater odpytujesz w zakładce Repeatery (**Odpytuj co…**); wymaga hasła, wystarcza hasło gościa.

**Porównanie przed i po** (np. po zmianie anteny): ustaw **znacznik zmiany: dziś**, odczekaj kilka dni, potem wybierz **Przed zmianą** albo **Różnica**. W różnicy nowo usłyszani mają niebieską obwódkę, przy pozostałych widać zmianę SNR, a ci, którzy zniknęli, mają obwódkę kropkowaną.

**Wykluczanie:** węzeł, który nie powinien się liczyć (np. radio, które stało przy komputerze), wykluczasz w jego panelu. Znika z mapy, jego historia jest kasowana i nie jest dalej liczony; **Wykluczone (N)** pozwala go przywrócić.

**Ograniczenia:** to zasięg odbioru, nie nadawania. Krótkie skróty tras (1–2 B) pasują czasem do kilku repeaterów, takich węzłów program nie zgaduje. Dane zbierają się tylko wtedy, gdy program działa; statystyki starsze niż rok są kasowane.

## Repeatery

Zakładka służy do odczytu i obsługi repeaterów przez radio (repeater nie musi być podłączony do komputera).

- **Logowanie:** hasło admina daje pełną obsługę, hasło gościa wystarcza do odczytu **statusu** i **listy sąsiadów**. Komendy i odczyt konfiguracji wymagają hasła admina.

**Gość:** repeater nie odpowiada radiu, które się do niego nie zalogowało. Wybierz repeater, wpisz hasło gościa (jeśli nie jest ustawione, zostaw pole **puste**), kliknij **Zaloguj**, a potem **Status**.

**Stan repeatera:** pod przyciskami widać kafelki (bateria, szum, błędy CRC, SNR, RSSI, czas pracy) z ostatnich zebranych próbek i jedno zdanie oceny, bez wysyłania czegokolwiek przez radio. Po najechaniu myszą na kafelek, wartość, sąsiada albo wykres widać dokładne liczby. W legendzie nad wykresami włączasz i wyłączasz poszczególne radia.
- **Błędy CRC** są dwa razy: z **24 h** (ogólny obraz i podstawa oceny) oraz z **1 h** (stan „tu i teraz”). Kafelek 1 h liczy tylko próbki z ostatniej godziny, więc szybko pokazuje chwilowe zakłócenia; potrzebuje kilku próbek, bez nich pokazuje „-”. Kolory: do 15% dobrze, powyżej 40% źle.
- **Wykresy** mają przełącznik **wygładź** (średnia krocząca, linia przechodzi przez kropki z prawdziwych pomiarów), a przedziały bez danych są zacieniowane, żeby było widać, gdzie nic nie zebrano.
- **Status:** napięcie, szum, odebrane i błędne pakiety, czas pracy. Wykresy szumu i błędów rosną z odpytywania.
- **Zakłócenia wg godziny i dnia tygodnia** (na dole zakładki): mapa cieplna szumu tła albo błędów CRC z wybranego okresu (7–90 dni), źródłem jest repeater albo jedno z Twoich radiów. Wiersze to dni tygodnia, kolumny to godziny, kolor idzie od zielonego (cicho) do czerwonego (głośno), a pod spodem i z prawej są średnie. Podsumowanie wskazuje najlepszą i najgorszą porę oraz różnicę między dniami roboczymi a weekendem. Widać dzięki temu, czy zakłócenia mają stałe pory (np. wieczorem), czy są przypadkowe. Wymaga zebranych próbek (**zbieraj status co…**).
- **Odpytuj co…** zapisuje status co jakiś czas (i raz na godzinę listę sąsiadów do statystyk zasięgu). Odpytuje **dowolne podłączone radio, które zna ten repeater** (najpierw wybrane); gdy jedno jest wyłączone albo odpada, program użyje innego i ponowi próbę po 3 minutach.
- Nie loguj się na cudzym repeaterze bez zgody właściciela.

## Topologia sieci

**Topologia** pokazuje, **kto kogo słyszy**: węzły (repeatery, pokoje i inne) połączone tam, gdzie widać, że pakiet przeszedł z jednego do drugiego. Otwórz zakładkę **Topologia**: to ta sama mapa z włączoną warstwą **Sieć (kto kogo słyszy)** (warstwę można też zaznaczyć na zakładce **Mapa**). Powstaje z dziennika odbioru (kolejni repeatery na trasie pakietu, ostatni z nich i Twoje radia, nadawca anonsu i pierwszy repeater) oraz z list sąsiadów odpytywanych repeaterów. Wszystko jest na tle mapy (offline albo OpenStreetMap), więc węzły stoją tam, gdzie są naprawdę.

- **Okres** to od 1 do 24 godzin: krótszy pokazuje stan „tu i teraz”, dłuższy ruch z całej doby. Zmiana okresu ustawia sensowny próg **pakietów na połączenie** (przy godzinie 1, przy dobie 3), który możesz zmienić; gdy ruchu jest mało, program obniża go sam do 1. Odsiewa on przypadkowe, jednorazowe połączenia. Dodatkowo: minimalny **SNR**, **tylko repeatery i pokoje** oraz **tylko szkielet** (ukrywa węzły z jednym połączeniem).
- Wielkość węzła rośnie z liczbą tras, które przez niego szły. Grubość linii to liczba pakietów, kolor to SNR tam, gdzie go znamy (zielony dobry, żółty średni, czerwony słaby, szary: brak pomiaru).
- **Kliknięcie węzła** wygasza resztę, pokazuje jego sąsiadów w panelu pod mapą i podpisuje tylko ich. Przybliżanie odsłania podpisy.
- **Węzły kluczowe:** tabela pod mapą pokazuje dla każdego repeatera, ilu znanych węzłów przestałoby być osiągalnych od Twoich radiów, gdyby on zamilkł. Czerwona obwódka na mapie oznacza, że takich jest dużo (własny repeater zwykle wygrywa, bo przez niego idzie większość ruchu).
- **Animacje:** gdy radio odbiera pakiet, po jego drodze (nadawca, kolejne repeatery, Ty) przebiega jasny impuls, a węzeł, do którego dotarł, chwilę świeci. Widać, które repeatery są teraz aktywne. Impuls rysujemy tylko tam, gdzie znamy kolejne węzły; nierozpoznany skrót przerywa drogę. Przełącznik **animacje** je wyłącza (domyślnie wyłączone, gdy system ma włączone „ogranicz ruch”).
- **Historia:** wiersz pod filtrami odtwarza pakiety z dziennika odbioru przyspieszone (od ostatniej godziny do doby; szybkość ×60 do ×7200), z suwakiem czasu i pauzą. Pokazuje pory dnia, awarie i to, czy węzeł milknie o stałych porach. Przy bardzo dużej liczbie pakietów program odtwarza co któryś (informuje o tym).

**Ograniczenia:** skrót trasy (1–2 B) bywa niejednoznaczny. Takiego repeatera program nie zgaduje, tylko przerywa łańcuch, więc część połączeń może brakować. To oszacowanie z tego, co słyszały Twoje radia, a nie pełny obraz sieci.

## Testy #bot

Zakładka Testy wysyła krótką wiadomość (np. T, P, Mt) na kanał **#bot** i czeka na odpowiedź bota. **To jest nadawanie na prawdziwym, wspólnym kanale**, więc nie rób tego bez potrzeby.

Wynik:
- **zielone**: bot odpowiedział z Twoją nazwą (w dowolnym zapisie); jeśli odpowiedziało kilka botów, widać wszystkie,
- **żółte** „prawdopodobnie do Ciebie”: bot odpowiedział bez nazwy tuż po Twoim zapytaniu. Jeśli w tym czasie pytał też ktoś inny, program to napisze,
- **czerwone** „BRAK”: w czasie nasłuchu nic nie przyszło.

Kanał musi nazywać się **#bot** (miejsce w radiu nie ma znaczenia).

## Bot na kanale

Opcjonalny **bot** odpowiada na komendy innych osób na wybranym kanale (np. `#test`). Jest **domyślnie wyłączony**, a po włączeniu **nadaje na prawdziwym, wspólnym kanale**, więc zacznij od kanału testowego.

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

**Podgląd odpowiedzi** pokazuje, co bot by odpisał, niczego nie wysyłając. **Dziennik bota** pokazuje, kto o co pytał i co bot zrobił (albo dlaczego pominął).

## Aktualizacje

Zakładka **Aktualizacje** pokazuje na górze **rodzaj instalacji**, bo każdy aktualizuje się inaczej:
- **Windows, instalacja z `install.bat`:** program **sam** co godzinę porównuje pliki z repozytorium na GitHubie (po sumach kontrolnych, bez git); gdy jest nowsza wersja, pobiera ją, instaluje i restartuje się (na 1–3 minuty): robi kopię poprzedniej, zachowuje Twoje dane i cofa zmiany przy błędzie. Nie restartuje w trakcie wysyłania wiadomości (czeka do 30 minut). Wersja, która się nie zainstalowała, nie jest ponawiana w kółko: program czeka na nowszą. Automat wyłączysz przełącznikiem **Instaluj aktualizacje automatycznie**; przycisk instaluje na żądanie. Nigdy zdalnie.
- **Serwer z Linuksem (`--auto-update`):** aktualizuje się sam. Timer co 5 minut pobiera gałąź `main`, restartuje usługę i sprawdza, czy wstała; gdy nie, wraca do poprzedniej wersji i nie ponawia felernej. Zakładka pokazuje, czy timer jest aktywny i czy któraś wersja została odrzucona. Zob. [Serwer z Linuksem](#serwer-z-linuksem).
- **Klon gita (też na Windowsie, np. wersja robocza):** aktualizujesz poleceniem `git pull` i restartem. Przycisk instalacji jest wyłączony.
- **Rozpakowany ZIP bez instalatora:** pobierz nowy ZIP i uruchom instalator (Windows: `install.bat`, Linux: `./install.sh`).

Gdy pliki na dysku są nowsze niż działający program (po `git pull` albo aktualizacji), zakładka to zauważa i prosi o **restart**: numer wersji w nagłówku zmienia się dopiero po nim.

Numer wersji (1.0.N) rośnie z każdą zmianą. Po aktualizacji program pokazuje okienko **Co nowego**, a pełna lista jest na końcu tej pomocy.

**Baza danych i przechowywanie** (karta pod aktualizacjami): pokazuje rozmiar pliku bazy, liczbę wpisów, rozmiar i najstarszy wpis każdej tabeli. Raz na dobę program sam usuwa stare wpisy **dziennika odbioru** (domyślnie starsze niż 30 dni) i **pomiarów** szumu i CRC (starsze niż 365 dni); tylko te dwie tabele rosną bez końca (mniej więcej 1 MB na dobę, ok. 300–470 MB rocznie bez przycinania). Wiadomości, węzły, kanały i zasięg zostają (zasięg ma własny limit roku). Okresy zmienisz na karcie (0 = nie przycinaj; obowiązują od następnego przycinania). **Przytnij teraz** robi to od ręki, a gdy naraz ma zniknąć dużo wpisów (5000 albo więcej), program najpierw robi kopię bazy w folderze kopii (zostają dwie ostatnie). Po przycięciu wolne miejsce w pliku jest używane ponownie, więc plik przestaje rosnąć; **Skompaktuj bazę** zmniejsza sam plik (na kilka sekund program przestaje odpowiadać i potrzebuje wolnego miejsca ok. 1,3 raza rozmiaru bazy). Przycinanie i kompaktowanie są zablokowane przy dostępie zdalnym.

## Serwer z Linuksem

Program może działać całą dobę na serwerze z Linuksem (np. maszyna wirtualna w Proxmoksie z adapterem Bluetooth) i być dostępny w przeglądarce z każdego urządzenia w sieci lokalnej: `http://ADRES_SERWERA:8765`.

- **Instalacja:** `sudo ./install.sh --server` (zwykła instalacja bez roota: `./install.sh`, start `./start.sh`). Instalator doinstaluje pakiety, utworzy usługę systemd i zapyta o hasło. Z opcją `--auto-update` serwer sam pobiera nowe wersje z GitHuba (co 5 minut) i wraca do poprzedniej, gdy nowa nie wstanie. Odinstalowanie: `./uninstall.sh`.
- **Hasło:** dostęp z sieci lokalnej wymaga logowania (min. 12 znaków; bez ustawionego hasła połączenia są odrzucane). Przeglądarka na samym serwerze nie pyta o hasło. Hasło zmienisz poleceniem `venv/bin/python server.py --set-password`.
- **Parowanie radia z PIN-em** działa też na Linuksie: Urządzenia → Skanuj → PIN → Paruj.
- Radio łączy się z jednym klientem naraz: gdy serwer trzyma radio, telefon go nie zobaczy. Dlatego każde radio dodaj tylko tam, gdzie ma działać (np. LilyGo wyłącznie na serwerze).
- Szczegóły (Bluetooth w maszynie wirtualnej, kopiowanie danych z Windowsa): `docs/LINUX.md`.

## Dostęp zdalny

Opcjonalny dostęp do programu z telefonu lub innego komputera przez tunel Cloudflare, włączany na żądanie, chroniony hasłem i TOTP. Przy dostępie zdalnym część operacji (zmiana ustawień, instalacja aktualizacji, klucze) jest zablokowana. Przeczytaj SECURITY.md w repozytorium przed włączeniem.

**Tailscale** (prywatna sieć, bez publicznego adresu) to druga, niezależna droga: wybierasz ją w instalatorze (albo instalujesz Tailscale sam), a w zakładce **Dostęp zdalny** zaznaczasz *pozwól na dostęp przez Tailscale* (wymaga hasła; domyślnie wyłączone, więc sama instalacja niczego nie otwiera). Dla HTTPS zaznacz *HTTPS przez Tailscale*. Żądania przez Tailscale mają te same zasady co tunel (hasło, blokady trybu bezpiecznego) i nie wymagają włączonego tunelu Cloudflare. Karta pokazuje, czy Tailscale jest zainstalowany i połączony, oraz adres do wpisania na telefonie.

**Instalowanie i usuwanie z programu:** karta Cloudflare ma przyciski *Zainstaluj cloudflared* (pobranie oficjalnego pliku z GitHuba do folderu bin, z sumą SHA256 i, w Windowsie, podpisem Cloudflare; bez uprawnień administratora) i *Usuń cloudflared z programu* (kasuje plik i czyści zapisany token tunelu; ten z systemu zostaje; tylko przy wyłączonym tunelu). Karta Tailscale w Windowsie ma *Zainstaluj Tailscale (winget)* (Windows poprosi o zgodę administratora), *Odłącz od MeshCore* (wyłącza dostęp i HTTPS serve, program Tailscale zostaje) i *Odinstaluj Tailscale* (tylko jeśli zainstalował go MeshCore). Na Linuksie instalacja i odinstalowanie programu Tailscale wymagają roota, więc karta podaje polecenie. Z wiersza poleceń to samo robią `install.sh --remote-only --remote ...`, `install.sh --remote-remove ...` oraz `install.bat -RemoteOnly -Remote ...` i `install.bat -RemoveRemote ...`; program odinstalowujemy tylko, gdy to MeshCore go zainstalował (znacznik w danych).

## Kiedy coś nie działa

**Radio wisi na „łączenie”:** użyj **Połącz ponownie**. Jeśli radia nie widać w skanie BLE: sprawdź zasilanie, wciśnij RST, rozłącz je w telefonie. Gdy po resecie nadal znika (nie widać go też na USB), to zwykle sprzęt: zasilanie, kabel albo gniazdo.

**Błąd „sparuj urządzenie z komputerem”:** Windows nie ma jeszcze parowania. Urządzenia → Skanuj → PIN → Paruj.

**Telefon nie łączy się z radiem:** trzyma je komputer. Kliknij przy nim **Wyłącz** w programie.

**Pusty albo dziwny wpis na liście urządzeń** (bez adresu): usuń go i dodaj radio przez skanowanie.

**Kontakty znikają z radia:** radio ma limit 350 i nadpisuje najstarsze. Program pamięta wszystkie w bazie (**Przywróć do radia**). Podgląd zdarzeń: Urządzenia → Kontakty w radiu.

**Test #bot świeci na czerwono, choć bot odpowiedział:** zobacz [Testy #bot](#testy-bot). Odpowiedź mogła być bez Twojej nazwy; sprawdź też, czy radio ma kanał o nazwie #bot.

**Brak trasy przy wiadomości:** trasę widać tylko wtedy, gdy któreś z radiów podłączonych do komputera usłyszało pakiet.

**Nie widać nowej funkcji po aktualizacji:** odśwież stronę klawiszami Ctrl+F5.

## Co nowego

**1.0.74**

- Wiadomość, która dotarła zapisaną trasą (direct), ma w nagłówku „trasa zapisana” zamiast mylącego „255 hop”; odpowiedzi bota też nie wypisują takiej wartości.

**1.0.73**

- **Dostęp zdalny przez Tailscale** (prywatna sieć) obok tunelu Cloudflare: karta w zakładce Dostęp zdalny (status, adres, przełącznik dostępu i HTTPS), wybór przy instalacji w Windowsie i Linuksie (`-Remote` / `--remote`). Domyślnie wyłączony, wymaga hasła, ma te same blokady co tunel. Dodawanie i usuwanie później: przyciski w programie (cloudflared; Tailscale w Windowsie), `--remote-only` / `--remote-remove` i `-RemoteOnly` / `-RemoveRemote` w instalatorach; odinstalowanie pyta, co zrobić z dostępem zdalnym, a program Tailscale usuwamy tylko, gdy zainstalował go MeshCore. **Baza danych:** raz na dobę program sam przycina stare wpisy dziennika odbioru (30 dni) i pomiarów (365 dni); karta „Baza danych i przechowywanie” w zakładce Aktualizacje pokazuje rozmiary, pozwala zmienić okresy, przyciąć od ręki i skompaktować plik.

**1.0.72**

- `!path`: przemiennik o nieznanej nazwie jest pokazywany jako jego skrót (np. `42b2`) zamiast „?”.

**1.0.71**

- Bot ma **twardy limit godzinowy** odpowiedzi (domyślnie 20 na godzinę, do ustawienia 1–120), liczony z bazy, więc przeżywa restart; po jego przekroczeniu bot milczy i zapisuje to w dzienniku.

**1.0.70**

- Na kanale przy wiadomości od kogoś jest przycisk **↩**: wstawia `@[Nazwa] ` w polu pisania, żeby odpowiedzieć konkretnej osobie.

**1.0.69**

- Kreator radia bota wymaga pozycji (bot bez pozycji nie ma sensu): wpisana wygrywa, w przeciwnym razie zostaje pozycja radia, potem ze źródła, a gdy jej nie ma, kreator prosi o wpisanie. Zawsze włącza udostępnianie pozycji w anonsach. Bot: opcja **odpowiadaj też na wiadomości z moich innych radiów** (domyślnie wyłączona), do testów z własnego radia; radio bota nigdy nie odpowiada samemu sobie.

**1.0.68**

- Kreator radia bota nie zeruje już udostępniania pozycji w anonsach ani telemetrii: zmienia tylko tryb dodawania kontaktów, a pozostałe ustawienia zostają takie, jakie radio miało (albo z radia źródłowego).

**1.0.67**

- `!path` częściej podaje trasę: pakiet jest szukany w dzienniku odbioru po treści wiadomości, nie tylko po liczbie hopów i SNR (na ruchliwym kanale wiele pakietów wygląda tak samo).

**1.0.66**

- Radio bota można **znaleźć, sparować i dodać prosto z zakładki Bot**; w trybie „tylko bot” od pierwszego połączenia program niczego z radia nie importuje (kontakty, wiadomości prywatne, zaległe wiadomości, obce kanały, anonsy z tabeli, dziennik odbioru w bazie). Pozycję radia można ustawić także poza kreatorem.

**1.0.65**

- **Radio tylko dla bota** i kreator **Konfiguruj radio bota…** (zakładka Bot): konfiguracja radia od A do Z (nazwa, parametry, kanały z kluczami, nowy klucz z weryfikacją, anons), zapis i odtwarzanie profilu bota. Bot odpowiada tylko na to, co usłyszało jego radio, a przy problemie (brak radia lub kanału) mówi, co jest nie tak.

**1.0.64**

- Naprawiony status „nie słyszałem żadnego powtórzenia” przy dłuższych wiadomościach (także odpowiedziach bota): echo było, ale program go nie rozpoznawał.

**1.0.63**

- Bot czeka z odpowiedzią dłużej przy większej liczbie skoków (4 s + 2 s na skok), żeby nie wchodzić w falę powtórzeń.

**1.0.62**

- Bot: **`!ping`** jest krótki (skoki i SNR), a nowa komenda **`!path`** podaje trasę przez przemienniki i odległość do pytającego, gdy da się je ustalić.

**1.0.61**

- **Bot na kanale** (zakładka Bot, domyślnie wyłączony): odpowiada na `!ping`, `!status`, `!czas`, `!help` na wybranym kanale wybranym radiem, z limitami i ochroną przed pętlą z innymi botami, z podglądem odpowiedzi i dziennikiem.

**1.0.60**

- Zakładka **Topologia** wróciła do menu jako skrót: otwiera mapę z włączoną warstwą sieci (**Mapa** z menu pokazuje samą mapę).

**1.0.59**

- **Topologia jest teraz na mapie** (zakładka Mapa, warstwa „Sieć”): usunąłem osobny, nieczytelny graf. Okres od 1 do 24 godzin (z sensownym progiem pakietów dla każdego), tabela węzłów kluczowych pod mapą.

**1.0.58**

- **Windows aktualizuje się sam:** co godzinę sprawdza GitHub, a gdy jest nowsza wersja, pobiera ją, instaluje i restartuje program (nie w trakcie wysyłania wiadomości). Przełącznik **Instaluj aktualizacje automatycznie** w zakładce Aktualizacje.

**1.0.56**

- **Animacje na mapie sieci:** impulsy biegną po łączach, gdy radio odbiera pakiet (na żywo), węzły, do których dotarł pakiet, chwilę świecą, a warstwa i zaznaczenie pojawiają się płynnie. Przełącznik **animacje** (domyślnie wyłączony przy ustawieniu systemu „ogranicz ruch”).
- **Odtwarzanie historii:** pakiety z ostatniej godziny do doby odtwarzane przyspieszone (×60 do ×7200), z suwakiem czasu i pauzą.
- Zakładka **Aktualizacje** rozróżnia rodzaj instalacji (Windows z instalatora, serwer z Linuksem, klon gita, ZIP), pokazuje stan automatycznych aktualizacji serwera i prosi o restart, gdy pliki na dysku są nowsze niż działający program.

**1.0.55**

- **Mapa: warstwa „Sieć (kto kogo słyszy)”**: połączenia między repeaterami na tle mapy z filtrami (okres, minimum pakietów, SNR, tylko repeatery, tylko szkielet); kliknięcie węzła pokazuje jego sąsiadów.
- Naprawione ukrywanie wierszy ustawień (np. zasięgu odbioru), które mimo wyłączenia pokazywały się na Mapie.

**1.0.54**

- **Wyszukiwarka wiadomości** (cała historia, kilka słów, nadawca, daty; kliknięcie otwiera rozmowę w miejscu wiadomości).
- **Topologia**: graf „kto kogo słyszy” z dziennika odbioru, z oceną węzłów kluczowych.
- **Zakłócenia wg godziny i dnia tygodnia**: mapa cieplna szumu i błędów CRC w Repeaterach.
- Poprawka **trace ze skrótem 4 B** (poprawne flagi, dopuszczalne długości 1, 2, 4, 8 B).

**1.0.53**

- **Linux**: instalator `install.sh` (zwykły i serwerowy z usługą systemd i autoaktualizacją), `start.sh`, `uninstall.sh`; nowy rozdział pomocy o serwerze i instrukcja po angielsku.

**1.0.52**

- **Repeatery**: dodatkowy kafelek **Błędy CRC (1 h)** pokazuje stan „tu i teraz”, obok dotychczasowego z 24 godzin.

**1.0.51**

- **Parowanie z PIN-em na Linuksie** (BlueZ): przycisk **Paruj (PIN)** działa teraz także tam.

**1.0.49**

- **Serwer w sieci lokalnej**: program może słuchać w sieci (zmienna `MESHCORE_HOST`), połączenia spoza komputera wymagają hasła (`--set-password`). Na Linuksie aktualizacje z GitHuba co 5 minut z automatycznym cofnięciem.

**1.0.48**

- **Wykresy repeatera**: przełącznik **wygładź**, kropki w miejscach prawdziwych pomiarów, zacieniowane przedziały bez danych, podpowiedź z najbliższą próbką.

**1.0.47**

- Status repeatera jest zbierany przez **dowolne podłączone radio, które go zna** (nie tylko skonfigurowane); wiek danych jest pokazywany dla repeatera, nie dla radia.

**1.0.46**

- **Wyłączenie radia** w trakcie łączenia przerywa łączenie (radio nie włącza się samo).

**1.0.45**

- Wiadomość do kontaktu spoza radia: program pyta, czy dodać go do radia, i wysyła.

**1.0.44**

- **Trace** jako wizualizacja: łańcuch repeaterów z kolorowymi odcinkami i SNR w obie strony, najsłabszy odcinek, automatyczne ponawianie i domyślny powrót tą samą drogą.
- Ping pokazuje próby kolorami i podpowiada, gdy repeater wymaga logowania.

**1.0.43**

- Rozłączenia spowodowane uśpieniem komputera nie obniżają już oceny łącza Bluetooth.

**1.0.42**

- **Repeatery** czytelniej: kafelki stanu z oceną (bateria, szum, błędy CRC, SNR, RSSI, czas pracy), status pogrupowany w ludzkich jednostkach, sąsiedzi z paskiem SNR i odległością.
- Wykresy: dokładne wartości po najechaniu myszą, wybór radiów w legendzie (domyślnie repeater), uśrednione linie i naprawione fałszywe piki.

**1.0.41**

- **Wolny odczyt** kontaktów (Urządzenia, przy każdym radiu): dla słabych adapterów Bluetooth, które gubią kontakty. Radia czytają się po jednym, a brakujące kontakty są dobierane pojedynczo, także gdy odczyt urwie się w połowie.
- Licznik zerwań łącza Bluetooth zaczyna od zera po każdym uruchomieniu programu.

**1.0.40**

- Wskaźnik jakości łącza Bluetooth pokazuje obecny stan: ocenę obniżają tylko zerwania z ostatnich 30 minut, nie z całej doby.

**1.0.37**

- Kontakty z kolejnych prób odczytu są łączone: gdy radio w każdej próbie pomija inny zestaw, komplet uzbiera się z kilku prób, zamiast wisieć na „330 z 330”.
- Diagnostyka nieudanego odczytu kontaktów: w konsoli i w dzienniku zdarzeń radia widać, ile kontaktów dotarło, czy radio skończyło samo, które są ostatnie i których brakuje; baner w Kontaktach podaje, na którym kontakcie odczyt się kończy.

**1.0.34**

- Szybszy odczyt kontaktów: urwany odczyt jest wykrywany po 15 s bez nowych kontaktów (a nie po minucie), komplet jest uznawany, gdy dotarły wszystkie zapowiedziane kontakty, a ponowienia idą po 2 s, potem co 5 s.

**1.0.32**

- **Jakość łącza Bluetooth** dla każdego radia: ocena dobre / średnie / słabe z czasu odpowiedzi, zerwań w 24 h i szybkości wczytania kontaktów.
- Przyczyna nieudanego odczytu kontaktów jest wypisywana w konsoli.

**1.0.31**

- Kontakty wczytują się **w tle**: radio jest używalne po kilku sekundach, postęp widać przy radiu („wczytano 174 z 350”), a przerwany odczyt jest sygnalizowany i sam ponawiany.

**1.0.30**

- Wiadomości **do Ciebie** na kanałach mają własne wyróżnienie (w każdym zapisie nazwy), odpowiedzi botów bez nazwy są oznaczane jako „prawdopodobnie do Ciebie”, a przy kanale jest licznik **@**.

**1.0.29**

- **Nieprzeczytane** zapamiętuje program: licznik znika dopiero po otwarciu rozmowy, nowe wiadomości są wyróżnione, a licznik i przycisk **Oznacz wszystko jako przeczytane** pozwalają je oznaczyć bez otwierania.

**1.0.27**

- W Pomocy przycisk **← Wróć do …** po wejściu z przycisku „?”.

**1.0.26**

- Zakładka **Pomoc** z wyszukiwarką i przyciskami „?” przy trudniejszych funkcjach.
- Okienko **Co nowego** po aktualizacji.

**1.0.25**

- **Zasięg odbioru** na mapie: kolor wg SNR, źródła (radia i odpytywane repeatery), porównanie przed i po zmianie anteny, wykluczanie węzłów.

**1.0.24**

- Łączenie z radiem: widoczny etap i czas, limit 40 s, odliczanie do ponowienia i przycisk **Połącz ponownie**.

**1.0.23**

- **Pilnowane kontakty**: dzwonek przy kontakcie i okienko z szybką odpowiedzią, dźwiękiem i powiadomieniem.

**1.0.22**

- Testy #bot rozpoznają różne sposoby zwracania się botów, pokazują wszystkie odpowiedzi i odpowiedzi „prawdopodobnie do Ciebie”.

**1.0.21**

- Radia z tym samym kluczem mają **wspólne kanały** (brakujące są dopisywane przy połączeniu).
- Historia kanałów wg klucza kanału, nie numeru miejsca.
- Nie da się dodać urządzenia bez adresu.

**1.0.20**

- **Rozmowy prywatne osobno dla każdego klucza**; w Kontaktach wybór radia albo wszystkich radiów.

**1.0.19**

- Trasa także przy ACK dostarczonym w pakiecie PATH.

**1.0.18**

- Numer wersji rośnie z każdą zmianą (1.0.N).
