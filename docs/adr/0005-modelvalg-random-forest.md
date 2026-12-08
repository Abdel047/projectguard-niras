# ADR-0005: Random forest med EAC-regel som baseline

**Status:** Accepteret · **Dato:** 2026-12-08

## Kontekst
Målet er at forudsige, om et projekt ender med en omkostning over working budget × 1,05 (antagelse A4), ud fra månedlige snapshots. Data er syntetiske (seed 42, A8). Projekter har mange snapshots, så snapshots fra samme projekt må ikke optræde i både træning og test.

## Beslutning
Sammenligning af tre tilgange med `GroupKFold` på projekt-id og et projekt-opdelt testsæt (560 træningsprojekter / 240 testprojekter): (1) simple regler (rapporteret EAC > budget; CPI < 0,9), (2) logistisk regression, (3) random forest. Random forest valgt (`budget-overrun-1.0.0`), fordi den på testsættet havde højest ROC-AUC (0,815 mod 0,802 for logistisk regression og 0,748 for EAC-reglen), lavest Brier-score (0,172) og fandt overskridelser tidligst (median ved 34 % fremdrift mod 71 % for EAC-reglen). Kilde: `ml/reports/evaluation.json`.

## Alternativer
- **Logistisk regression:** næsten lige så god og lettere at forklare; fravalgt med lille margin. Kan være det bedre valg på rigtige data, hvis forklarbarhed vægtes højest.
- **Gradient boosting / neurale netværk:** fravalgt; mere komplekse at forklare og forsvare uden dokumenteret gevinst på dette datasæt.
- **Kun regelbaseret:** fravalgt som eneste metode (lav recall: 0,311), men bevaret som baseline-flag i hver vurdering.

## Konsekvenser
+ Modellens merværdi i forhold til en simpel regel kan måles og vises.
− Alle tal gælder syntetiske data og siger intet om NIRAS' faktiske projekter. Modellen skal gentrænes og valideres på historiske data, før den bruges.
