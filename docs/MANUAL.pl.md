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

**Nieprzeczytane:** licznik przy kanale albo rozmowie znika dopiero po jej otwarciu (program pamięta to po swojej stronie, więc odświeżenie strony go nie kasuje). Nowe wiadomości w otwartej rozmowie mają kolorową kreskę z lewej i linię **nowe wiadomości**. Kliknięcie w sam licznik albo **Oznacz wszystko jako przeczytane** oznacza rozmowy bez otwierania.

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
- **Status:** napięcie, szum, odebrane i błędne pakiety, czas pracy. Wykresy szumu i błędów rosną z odpytywania.
- **Odpytuj co…** zapisuje status co jakiś czas (i raz na godzinę listę sąsiadów do statystyk zasięgu).
- Nie loguj się na cudzym repeaterze bez zgody właściciela.

## Testy #bot

Zakładka Testy wysyła krótką wiadomość (np. T, P, Mt) na kanał **#bot** i czeka na odpowiedź bota. **To jest nadawanie na prawdziwym, wspólnym kanale**, więc nie rób tego bez potrzeby.

Wynik:
- **zielone**: bot odpowiedział z Twoją nazwą (w dowolnym zapisie); jeśli odpowiedziało kilka botów, widać wszystkie,
- **żółte** „prawdopodobnie do Ciebie”: bot odpowiedział bez nazwy tuż po Twoim zapytaniu. Jeśli w tym czasie pytał też ktoś inny, program to napisze,
- **czerwone** „BRAK”: w czasie nasłuchu nic nie przyszło.

Kanał musi nazywać się **#bot** (miejsce w radiu nie ma znaczenia).

## Aktualizacje

Zakładka **Aktualizacje** porównuje pliki programu z repozytorium na GitHubie (po sumach kontrolnych, bez git) i po potwierdzeniu instaluje nową wersję: robi kopię poprzedniej, zachowuje Twoje dane i cofa zmiany przy błędzie. Tylko Windows, nigdy zdalnie.

Numer wersji (1.0.N) rośnie z każdą zmianą. Po aktualizacji program pokazuje okienko **Co nowego**, a pełna lista jest na końcu tej pomocy.

## Dostęp zdalny

Opcjonalny dostęp do programu z telefonu lub innego komputera przez tunel Cloudflare, włączany na żądanie, chroniony hasłem i TOTP. Przy dostępie zdalnym część operacji (zmiana ustawień, instalacja aktualizacji, klucze) jest zablokowana. Przeczytaj SECURITY.md w repozytorium przed włączeniem.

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
