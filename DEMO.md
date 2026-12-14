# Demonstracja ACO: gotowe scenariusze

Każda komenda uruchamia jedno okno z dużym grafem rzeczywistej sieci (Internet Topology Zoo). Odtwarzany jest
cały przebieg: eksploracja, feromon, najlepsza trasa, awaria, adaptacja i porównanie z optimum Dijkstry.
Wszystkie scenariusze poniżej to **przebiegi z eksperymentów** (para walidacyjna, seed, scenariusz awarii
i budżet jak w walidacji strojenia albo w eksperymencie z trzema awariami). Aplikacja sama sprawdza trasy z plikami CSV
i bierze z nich oficjalnie zmierzone czasy do tabeli statystyk. Przykłady są ilustracją. Nie zastępują wyników zagregowanych (30 par × 10 seedów) i nie
dowodzą przewagi żadnego wariantu.

**Jak wybrano scenariusze:** zawsze pierwsza para walidacyjna (najniższy numer) z seedem 0, która spełnia
warunek danego zjawiska. Nie wybierano przypadków najkorzystniejszych dla ACO.

## Sterowanie

| Klawisz / przycisk | Działanie |
|---|---|
| Spacja, ▶/❚❚ | start / pauza (na starcie animacja stoi) |
| ← / → (przytrzymanie przewija), przyciski ◀ ▶ | iteracja wstecz / dalej |
| Shift + ← / → | 10 iteracji |
| ↑ / ↓, + / −, przyciski − + | tempo: 1, 2, 4, 8, 15, 30 iteracji na sekundę |
| Home / End, przyciski ⏮ ⏭ | początek / koniec |
| F | następna awaria (moment awarii, przed ruchem mrówek) |
| PageUp / PageDown, 0–3 | poprzednia / następna faza, faza o numerze |
| kliknięcie lub przeciąganie osi czasu | skok do miejsca |
| D | dodatkowy panel: ślad Dijkstry obok ACO (widok główny) |
| P | widok główny / widok porównania (Dijkstra i ACO w osobnych ramkach) |
| Z | przybliżenie tras / cała sieć |
| R | od początku z odtwarzaniem |
| Esc | wyjście |

Opcje: `--size 1600x900` (rozmiar okna), `--speed 8` (tempo startowe), `--play` (start od razu),
`--comparison` (start w widoku porównania).

**Co jest na ekranie:** fioletowe kropki i cienkie linie to rzeczywiste ścieżki mrówek z bieżącej iteracji. Ruch
między węzłami to tylko interpolacja zapisanej ścieżki. Bursztynowe łącza to feromon zostawiony przez mrówki
(grubiej i ciemniej = więcej, skala względna w fazie); na trasie ACO wystaje spod niej po obu stronach.
Czarna linia to najlepsza trasa ACO w tej fazie,
niebieska przerywana (odsunięta obok) to optimum Dijkstry, kropkowana to trasa ACO sprzed awarii, a czerwony
krzyżyk to awaria. Liczby w ms po prawej to **opóźnienie trasy** (model sieci). **Czas obliczeń** pochodzi
z oficjalnego pomiaru (serwer, jeden proces), a gdy brakuje jego plików, z pomiaru na tym komputerze. Czas animacji nie jest czasem obliczeń.

## 1. Ans: podstawowe działanie ACO i awaria łącza

```
python run_visualization.py Ans --pair 1
```

- Para walidacyjna 1: Hawaii → Denver (węzły 16 → 11), seed 0, wariant warm.
- Awaria: łącze Los Angeles – Albuquerque (14–15), wybrane z trasy Dijkstry.
- Oczekiwane: przed awarią ACO 60,37 ms = optimum (iteracja 1). Po awarii ACO 69,76 ms = nowe optimum (iteracja 2).
- Czas obliczeń (seed 0): przed awarią trasa ustalona po 0,41 ms, cały budżet 22,4 ms, Dijkstra 0,015 ms.
  Po awarii odpowiednio 1,12 ms, 23,9 ms i 0,051 ms.
- Zjawisko: eksploracja, odkładanie i parowanie feromonu, utrwalanie trasy, awaria przerywająca trasę
  i znalezienie alternatywy na małej, czytelnej sieci.

## 2. Awaria węzła

```
python run_visualization.py Geant2010 --pair 1 --failure node
```

- Geant2010, para 1: TR → RS (węzły 12 → 23), seed 0, warm.
- Awaria: węzeł RO (11), węzeł pośredni trasy Dijkstry.
- Oczekiwane: przed awarią 14,84 ms = optimum. Po awarii 15,52 ms = nowe optimum (iteracja 1).
- Zjawisko: usunięcie węzła z wszystkimi jego łączami i ich feromonem.

## 3. Geant2010: trzy kolejne awarie łączy

```
python run_visualization.py Geant2010 --pair 1 --failures 3
```

- Para 1: TR → RS, seed 0, warm, sekwencja z aco_multi_failure (awarie się kumulują):
  1. RO – HU: optimum 15,52 ms, ACO 15,52 ms (iteracja 2),
  2. BG – HU: optimum 26,78 ms, ACO 26,78 ms (iteracja 14; po drodze trasy +21,1% i +6,7%),
  3. HU – SK: optimum 30,63 ms, ACO 30,63 ms (iteracja 10).
- Wybór: pierwsza para Geant2010 z pełną sekwencją (para 0 nie ma żadnej awarii możliwej bez odcięcia celu).
- Zjawisko: kolejne adaptacje, rosnące optimum, uszkodzone łącza pozostają widoczne, a wykres zbieżności
  jest osobny dla każdej fazy.

## 4. Deltacom: trudniejszy przypadek

```
python run_visualization.py Deltacom --pair 1
```

- Para 1: Gulfport → Winter Haven (węzły 95 → 9), seed 0, warm.
- Awaria: łącze Mobile – Gulfport (94–95).
- Oczekiwane: przed awarią 10,37 ms = optimum, ale dopiero w iteracji 29. Po awarii 16,85 ms wobec optimum
  15,94 ms (+5,7%), czyli ACO **nie mieści się** w progu 5% w budżecie 10 × 50.
- Wybór: pierwsza para Deltacom, w której ACO przed awarią mieści się w 5%, a po awarii (warm) nie.
- Zjawisko: na Deltacom kolonia potrzebuje więcej iteracji i nie musi dojść do optimum w budżecie (sieci
  różnią się nie tylko wielkością, ale też strukturą i długością tras). W walidacji strojenia
  nastrojone ACO na Deltacom nie mieści się w 5% w około jednej trzeciej przebiegów po awarii (67,6% w progu).

## 5. Dwie konfiguracje parametrów (uzupełniająco)

```
python run_visualization.py Geant2010 --pair 1
python run_visualization.py Geant2010 --pair 1 --alpha 1 --beta 2 --q 100
```

- Ta sama para i ta sama awaria (RO – HU). Pierwsza komenda: konfiguracja nastrojona. Druga: konfiguracja
  bazowa (α 1, β 2, ρ 0,1, Q 100), też liczona w walidacji strojenia (oznaczenie „konfiguracja: bazowa”).
- Oczekiwane: nastrojona po awarii 15,52 ms = optimum (iteracja 2). Bazowa po awarii 26,78 ms
  (+72,5%), trasa ustalona już w iteracji 1 i bez zmian do końca budżetu.
- Zjawisko: przy dużym Q i α = 1 feromon szybko utrwala pierwszą znalezioną trasę. To ilustracja wyniku
  zagregowanego (walidacja strojenia, po awarii, warm i cold razem: bazowa 10–46% przebiegów w progu 5%,
  nastrojona 68–100%, zależnie od sieci), a nie jego dowód.
  Mechanizm „przedwczesnej stagnacji” jest hipotezą, której osobno nie weryfikowano.

## 6. Warm i cold (uzupełniająco, osobne uruchomienia)

```
python run_visualization.py Deltacom --pair 1 --variant cold
python run_visualization.py Geant2010 --pair 1 --failures 3 --variant cold
```

- Deltacom, para 1, cold: po awarii 16,85 ms (+5,7%), tak samo jak warm, ale znalezione w iteracji 41
  (warm: 26). Ten przypadek nie pokazuje różnicy jakości między wariantami.
- Geant2010, para 1, trzy awarie, cold: fazy 1 i 2 = optimum (iteracje 5 i 1), faza 3: 32,42 ms (+5,9%,
  iteracja 37), podczas gdy warm w fazie 3 doszedł do optimum.
- Zjawisko: cold w każdej fazie zaczyna od feromonu początkowego (na wykresie feromonu nie ma śladów
  z poprzednich faz). Pojedyncze przypadki nie rozstrzygają, który wariant jest lepszy. W wynikach
  zagregowanych różnice warm − cold zależą od sieci (Ans 0, Geant2010 i Deltacom kilka punktów procentowych),
  a wzrost przewagi warm przy kolejnych awariach na Deltacom nie jest statystycznie potwierdzony.

## Uwagi

- Własna para (`python run_visualization.py Ans 0 7`) albo inne parametry dają przebieg spoza
  eksperymentów: czasy w tabeli są wtedy mierzone na tym komputerze. Taki przebieg nie jest wynikiem eksperymentu.
- Czas Dijkstry w fazie 0 przebiegów z trzema awariami był mierzony na `restricted_view` bez uszkodzeń (dlatego jest
  około 2× większy niż w pomiarze pojedynczej awarii). Grafy po awarii to `restricted_view` w obu
  algorytmach, a na zwykłej kopii grafu oba działają szybciej.

## Zrzuty do dokumentacji

Tak powstały pliki w `analysis/zrzuty/`. Trasy i iteracje są zawsze takie same, a czasy w tabeli zależą od komputera,
jeśli w `results/` nie ma plików z oficjalnym pomiarem.

```
python run_visualization.py Geant2010 --pair 1 --at 0:3 --size 1600x900 --screenshot analysis/zrzuty/01_eksploracja.png
python run_visualization.py Geant2010 --pair 1 --at 1:0 --size 1600x900 --screenshot analysis/zrzuty/02_awaria.png
python run_visualization.py Geant2010 --pair 1 --at 1:6 --size 1600x900 --screenshot analysis/zrzuty/03_adaptacja.png
python run_visualization.py Geant2010 --pair 1 --failures 3 --at 3 --size 1600x900 --screenshot analysis/zrzuty/04_trzy_awarie.png
python run_visualization.py Geant2010 --pair 1 --at 1:4 --dijkstra --size 1600x900 --screenshot analysis/zrzuty/05_dijkstra_obok_aco.png
python run_visualization.py Deltacom --failure node --at 1:20 --size 1600x900 --screenshot analysis/zrzuty/06_deltacom_awaria_wezla.png
python run_visualization.py Geant2010 --pair 22 --seed 4 --failures 3 --variant cold --at 3 --size 1600x900 --screenshot analysis/zrzuty/07_brak_trasy.png
```
