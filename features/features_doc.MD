# Opis cech modelu

Ten dokument opisuje wszystkie aktywnie skonfigurowane cechy z `features/config.json` oraz sposób ich obliczania przez `features/features.py`.

## `feat_prev_group`

- **Typ:** `lag`
- **Parametr:** `lag: 1`
- **Znaczenie:** tekstowa wartość `L_GROUP` występująca dokładnie jedno losowanie wcześniej.
- **Dla wiersza N:** wartość jest pobierana z wiersza N-1.
- **Ważne:** cecha zawiera pełną wartość typu `"0_1_2_2_3_4"`, a nie wewnętrzny kod pandas. Wartości są reprezentowane jako kategoria pandas, ale ich etykiety pozostają tekstem `L_GROUP`.

## `feat_lag2_group`

- **Typ:** `lag`
- **Parametr:** `lag: 2`
- **Znaczenie:** tekstowa wartość `L_GROUP` występująca dwa losowania wcześniej.
- **Dla wiersza N:** wartość jest pobierana z wiersza N-2.
- **Ważne:** cecha zawiera pełny napis `L_GROUP`, a nie wewnętrzny kod pandas. Wartości są reprezentowane jako kategoria pandas, ale ich etykiety pozostają tekstem `L_GROUP`.

## `feat_current_year_count`

- **Typ:** `current_year_freq`
- **Znaczenie:** narastająca liczba wystąpień ostatnio zaobserwowanej grupy w bieżącym roku kalendarzowym.
- **Dla wiersza N:** najpierw pobiera stan z wiersza N-1, a następnie sprawdza, czy wiersz N-1 należy do tego samego roku co wiersz N.
- **Co liczy:** pozycję tej samej grupy w bieżących zliczeniach rocznych; np. jeśli grupa z wiersza N-1 wystąpiła dotychczas dwa razy w tym roku, cecha N wynosi 2.
- **Nowy rok:** gdy bieżący wiersz jest w innym roku niż poprzedni, wartość jest resetowana do `0.0`.
- **Przypadek graniczny:** pierwszy wiersz ma wartość `NaN`.

## `feat_prev_3years_count`

- **Typ:** `prev_years_freq`
- **Parametr:** `years_back: 3`
- **Znaczenie:** liczba wystąpień grupy z ostatnio zaobserowanego losowania we wszystkich 3 pełnych latach poprzedzających rok bieżącego wiersza.
- **Dla wiersza N:** bierze `L_GROUP` z wiersza N-1 i sumuje jego zliczenia dla lat `YEAR_LOS-3`, `YEAR_LOS-2` i `YEAR_LOS-1`.
- **Przykład:** dla wiersza z roku 2026 cecha zlicza wystąpienia tej grupy w latach 2023, 2024 i 2025.
- **Brak danych:** jeżeli grupa nie wystąpiła w tym zakresie lat, wartość wynosi `0.0`; pierwszy wiersz ma `NaN`.
- **Cel:** nadaje większą wagę grupom często obserwowanym w niedawnej historii wieloletniej.

## `feat_freq_last_15`

- **Typ:** `rolling_freq`
- **Parametr:** `window: 15`
- **Znaczenie:** ile razy grupa z ostatnio zaobserwowanego losowania wystąpiła w 15 losowaniach poprzedzających bieżący wiersz.
- **Dla wiersza N:** porównuje `L_GROUP` z wiersza N-1 z zakresem wierszy od N-15 do N-1.
- **Pierwszy wiersz:** `NaN`, ponieważ nie ma poprzedzającej historii.
- **Przykład:** wartość `3` oznacza, że ostatnia grupa pojawiła się 3 razy w ostatnich 15 losowaniach.

## `feat_freq_last_50`

- **Typ:** `rolling_freq`
- **Parametr:** `window: 50`
- **Znaczenie:** ile razy grupa z ostatnio zaobserwowanego losowania wystąpiła w 50 losowaniach poprzedzających bieżący wiersz.
- **Dla wiersza N:** porównuje `L_GROUP` z wiersza N-1 z zakresem wierszy od N-50 do N-1.
- **Dla początkowych wierszy:** zakres jest automatycznie skracany do dostępnej historii.
- **Pierwszy wiersz:** `NaN`.

## `feat_draws_since_seen`

- **Typ:** `draws_since_last`
- **Obliczanie w kodzie:** dla wiersza N pobiera `L_GROUP` z wiersza N-1 i sprawdza jego ostatnio zapamiętaną pozycję.
- **Wynik praktyczny:** dla kompletnej historii grupa z wiersza N-1 była zapisana jako obserwacja w wierszu N-1, więc wynik jest zwykle `0`.
- **Przypadek graniczny:** pierwszy wiersz ma `NaN`; wiersz, którego poprzedni `L_GROUP` jest pusty, również ma `NaN`.
- **Uwagi implementacyjne:** nazwa sugeruje odstęp od ostatniego wystąpienia bieżącej grupy, ale obecna implementacja sprawdza grupę z wiersza poprzedzającego i aktualizuje jej pozycję dopiero po obliczeniu cechy. Nie jest więc wiarygodną miarą „od ostatniego wystąpienia" w obecnej formie.

## `feat_day_of_week`

- **Typ:** `day_of_week`
- **Znaczenie:** dzień tygodnia daty losowania w numeracji `pandas`: poniedziałek = `0`, wtorek = `1`, czwartek = `3`, sobota = `5`.
- **Dla danych historycznych:** wartość pochodzi bezpośrednio z `DATE_LOS` bieżącego wiersza i jest znana przed losowaniem jako dzień jego odbycia.
- **Dla przyszłego wiersza:** zawiera dzień kolejnej daty wtorku, czwartku lub soboty.
- **W praktyce:** przyjmuje wyłącznie wartości `1`, `3` lub `5` dla poprawnych danych.

## `feat_prev_bucket_sum`

- **Typ:** `bucket_stat`
- **Parametr:** `stat: sum`, `lag: 1`
- **Obliczenia wejściowe:** każda liczba `L_1`–`L_6` jest mapowana do koszyka za pomocą `floor(L_i / 10 + 0.5)`.
- **Znaczenie:** suma sześciu koszyków z poprzedniego losowania.
- **Zakres:** teoretycznie `0`–`5` na pojedynczy koszyk i `0`–`30` dla sumy, jeżeli wszystkie dane są dostępne.
- **Przesunięcie:** wartość bieżącego wiersza pochodzi z losowania N-1.
- **Przypadek graniczny:** pierwszy wiersz i wiersz z niepełnymi danymi koszyków mają `NaN`.

## `feat_prev_bucket_span`

- **Typ:** `bucket_stat`
- **Parametr:** `stat: span`, `lag: 1`
- **Obliczenia wejściowe:** koszyki dziesiątek dla `L_1`–`L_6` obliczane jako `floor(L_i / 10 + 0.5)`.
- **Znaczenie:** różnica między największym i najmniejszym koszykiem w poprzednim losowaniu.
- **Dla wiersza N:** `max(bucketów losowania N-1) - min(bucketów losowania N-1)`.
- **Zakres:** `0`–`5` przy kompletnych danych.
- **Interpretacja:** mała wartość oznacza koncentrację liczb w jednym zakresie dziesiątek; duża wartość oznacza szerokie rozłożenie.
- **Przesunięcie:** przesunięcie o 1 losowanie eliminuje wyciek danych z bieżącego wiersza.

## `feat_prev_unique_buckets`

- **Typ:** `bucket_stat`
- **Parametr:** `stat: unique`, `lag: 1`
- **Obliczenia wejściowe:** koszyki dziesiątek dla `L_1`–`L_6` obliczane jako `floor(L_i / 10 + 0.5)`.
- **Znaczenie:** liczba różnych koszyków dziesiątek występujących w poprzednim losowaniu.
- **Zakres:** `1`–`6` przy kompletnych danych.
- **Interpretacja:** `1` oznacza wszystkie liczby z tego samego koszyka, a większa wartość oznacza większą różnorodność zakresów dziesiątek.
- **Przesunięcie:** wartość pochodzi z losowania N-1, a nie z bieżącego losowania.

## `feat_roll5_bucket_sum_mean`

- **Typ:** `bucket_rolling_mean`
- **Parametr:** `stat: sum`, `window: 5`
- **Obliczenia wejściowe:** dla każdego losowania obliczana jest suma jego 6 koszyków dziesiątek.
- **Znaczenie:** średnia sumy koszyków z 5 poprzednich losowań.
- **Dla wiersza N:** średnia sum koszyków dla wierszy N-5, N-4, N-3, N-2 i N-1.
- **Przesunięcie:** bieżące losowanie N jest wyłączone z średniej.
- **Przypadek graniczny:** cecha jest dostępna dopiero po zebraniu wymaganej liczby poprzednich obserwacji.

## Zabezpieczenie przed wyciekiem danych

- Wiersze cech są generowane z historii przesuniętej o co najmniej jeden krok.
- `lag` używa `.shift(...)` albo kodów przesuniętych o określony krok.
- Statystyki koszyków używają `shift(1)` albo średniej kroczącej z `.shift(1)`.
- `day_of_week` jest jedyną cechą znaną z góry dla bieżącego losowania.
- Sztuczny wiersz przyszłości jest tworzony wyłącznie w pamięci RAM i nie jest zapisywany do `raw_events.parquet` ani `features_cache.parquet`.
