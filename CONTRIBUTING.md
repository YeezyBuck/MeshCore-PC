# Contributing / Współtworzenie

Thanks for your interest! / Dziękuję za zainteresowanie!

## English

- **Bug reports and ideas:** open an [issue](https://github.com/YeezyBuck/MeshCore-PC/issues/new/choose). For **security** problems use the private *Report a vulnerability* button instead (see [SECURITY.md](SECURITY.md)).
- **Never post private data:** nothing from `data/`, no private keys, passwords, tunnel addresses or tokens. Check screenshots and logs for names, BLE addresses and your position.
- **Code changes:** fork the repository, make a focused change on a branch and open a pull request.
- **Run the tests** before opening a pull request: `python selftest_remote.py` (no radio needed), `python tools/check_i18n.py`, and `python selftest.py` if you have a radio. Changes to the interface should also be checked in a real browser.
- **Both languages:** the Polish text in the source is the key; add the English translation to `web/lang/en.json`.
- **Be careful on air:** do not add features that transmit automatically or repeatedly on shared channels without the user asking for it.
- **License:** by contributing you agree that your contribution is released under the [MIT license](LICENSE). Please follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Po polsku

- **Błędy i pomysły:** otwórz [zgłoszenie](https://github.com/YeezyBuck/MeshCore-PC/issues/new/choose). Problemy z **bezpieczeństwem** zgłaszaj prywatnie przyciskiem *Report a vulnerability* (zobacz [SECURITY.md](SECURITY.md)).
- **Nie publikuj prywatnych danych:** niczego z `data/`, kluczy prywatnych, haseł, adresów tunelu ani tokenów. Sprawdź zrzuty ekranu i logi pod kątem nazw, adresów BLE i swojej pozycji.
- **Zmiany w kodzie:** zrób fork, wprowadź jedną konkretną zmianę na osobnej gałęzi i otwórz pull request.
- **Uruchom testy** przed pull requestem: `python selftest_remote.py` (bez radia), `python tools/check_i18n.py`, a z radiem także `python selftest.py`. Zmiany w interfejsie sprawdź też w prawdziwej przeglądarce.
- **Dwa języki:** kluczem jest polski tekst w kodzie; angielskie tłumaczenie dopisz do `web/lang/en.json`.
- **Ostrożnie w eterze:** nie dodawaj funkcji, które nadają automatycznie lub seriami na wspólnych kanałach bez polecenia użytkownika.
- **Licencja:** wnosząc zmiany zgadzasz się, że będą udostępnione na [licencji MIT](LICENSE). Obowiązuje [Kodeks postępowania](CODE_OF_CONDUCT.md).
