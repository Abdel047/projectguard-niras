# Designsystem – ProjectGuard (NIRAS-inspireret)

Version 1.0, 8. december 2026. Gælder webappen (`frontend/`) og Power BI-temaet (`powerbi/`).

ProjectGuard er en eksamensprototype fra en studiegruppe på EK. Den er ikke udviklet, godkendt eller anvendt af NIRAS. Designet er *inspireret af* NIRAS' offentlige hjemmeside, så prototypen ligner et internt værktøj, NIRAS realistisk kunne tage i brug, uden at foregive at være et NIRAS-produkt.

## 1. Kilder og verifikation

| Hvad | Hvordan verificeret | Dato |
|---|---|---|
| Farver | Aflæst som CSS custom properties (`--color-*`) i stylesheets på https://www.niras.dk/ med browserens udviklerværktøj (`document.styleSheets`) | 8/12-2026 |
| Typografi | `@font-face`-regler og `--font-soho` / `--font-guardian` på samme side; computed style på `h1` (Soho Gothic Pro, vægt 900) | 8/12-2026 |
| Formsprog | Computed style på primærknappen "Se udvalgte projekter": baggrund `#58c5c7`, `border-radius: 0`, vægt 900 | 8/12-2026 |
| Logo og presse | https://www.niras.dk/om-niras/presse/ tilbyder en logopakke (rød, grå, hvid) til download; logoets SVG på forsiden har `fill="#BA1223"` | 8/12-2026 |

Der findes ingen offentlig NIRAS-designmanual. Farvenavnene nedenfor (rock, spirit, lava, life) er NIRAS' egne variabelnavne fra CSS'en. Hvor gruppen selv har afledt en tone, fx en lysere baggrund eller en mørkere tekstudgave, er det markeret **[afl]**.

## 2. Logo – beslutning

Pressesiden stiller en logopakke til rådighed, men angiver ingen vilkår for brug i tredjepartsløsninger. Billedmaterialet er derimod beskrevet som "til fri afbenyttelse". Vi bruger derfor **ikke** NIRAS' logo i webappen, i Power BI-rapporten eller på rapportens forside, for:

- logoet i et værktøj, der ligner et internt system, kan læses som et officielt NIRAS-produkt;
- pressepakken er tænkt til omtale i medier, ikke til produkter;
- projektets regler kræver dokumenteret tilladelse.

I stedet har ProjectGuard sit eget ordmærke og en neutral favicon, og alle sider viser teksten "Eksamensprototype, EK 6. semester · syntetiske data · ikke et officielt NIRAS-produkt". Får gruppen skriftlig tilladelse fra NIRAS' kommunikationsafdeling, kan logoet tilføjes uden andre ændringer.

## 3. Farver

### 3.1 Palet

| Token | Hex | Kilde | Anvendelse |
|---|---|---|---|
| rock-800 | `#333132` | [N] rock-166 (brødtekst på niras.dk) | Tekst, topbar |
| rock-500 | `#58595b` | [N] rock-155 | Sekundær tekst |
| rock-400 | `#808285` | [N] rock-144 | Kun ikke-bærende tekst (fx "–") |
| rock-300 | `#b1b3b6` | [N] rock-133 | Feltkanter, tabelhovedlinje |
| rock-200 | `#d1d3d4` | [N] rock-122 | Linjer, kortkanter |
| rock-100 | `#ececec` | [afl] | Tabelhoved, prototypebjælke |
| rock-50 | `#f5f5f5` | [afl] | Sidebaggrund |
| spirit-700 | `#004c64` | [N] spirit-366 | Primærknap, links |
| spirit-600 | `#2d657d` | [N] spirit-355 | Grafserie (fremdrift) |
| spirit-400 | `#58c5c7` | [N] blue (knapfarve på niras.dk) | Aktiv menu, fokusring, status "Aktiv" |
| spirit-100 | `#e3f3f1` | [N] spirit-311 | Lys flade |
| spirit-50 | `#f1f9f8` | [afl] | Markeret/hover-række |
| lava-600 | `#ba1223` | [N] red / lava100 (logofarve) | Høj risiko, kritisk, fejl, topstreg |
| lava-50 | `#fbeced` | [afl] | Baggrund for fejl- og alarmbeskeder |
| sun-500 | `#f68b1f` | [N] orange (`rgba(246,139,31,.8)` uden alfa) | Middel risiko (flader) |
| sun-700 | `#9a5208` | [afl] | Middel risiko (tekst) |
| life-600 | `#36706b` | [N] life-255 | Lav risiko, bekræftelser |
| life-50 | `#ebefe4` | [N] life-211 | Baggrund for bekræftelser |

Tailwinds standardfarver er slået fra i `frontend/src/index.css` (`--color-*: initial`), så kun disse tokens kan bruges.

### 3.2 Semantik

- **Rød og orange er reserveret til risiko og prioritet.** Arbejdsstatus (Åben, I gang, Afsluttet, Aktiv) vises i petrol og grå, så en åben alarm med lav prioritet ikke ligner en kritisk.
- Risikoniveauer: Høj = lava-600, Middel = sun-500, Lav = life-600. De samme hex-værdier bruges i Power BI-temaet, så webapp og dashboard taler samme visuelle sprog.
- Farve står aldrig alene: hver statusmarkør har tekst ("Høj", "Middel", "Lav"), og negative beløb har minustegn.

### 3.3 Kontrast (WCAG 2.1)

Beregnet med WCAG-formlen for relativ luminans.

| Forgrund på baggrund | Kontrast | Krav | Resultat |
|---|---|---|---|
| rock-800 på hvid | 12,9:1 | 4,5:1 | Bestået |
| rock-500 på hvid | 7,0:1 | 4,5:1 | Bestået |
| rock-500 på rock-50 | 6,4:1 | 4,5:1 | Bestået |
| rock-400 på hvid | 3,9:1 | 4,5:1 | **Ikke bestået** – bruges derfor ikke til bærende tekst |
| hvid på spirit-700 (primærknap) | 9,5:1 | 4,5:1 | Bestået |
| lava-700 på hvid | 6,6:1 | 4,5:1 | Bestået |
| lava-700 på lava-50 | 5,7:1 | 4,5:1 | Bestået |
| sun-700 på hvid | 5,9:1 | 4,5:1 | Bestået |
| life-700 på hvid | 5,7:1 | 4,5:1 | Bestået |
| life-700 på life-50 | 4,9:1 | 4,5:1 | Bestået |
| hvid på spirit-400 | 2,1:1 | 4,5:1 | **Ikke bestået** – derfor er primærknappen spirit-700 og ikke NIRAS' lyse knapfarve |
| rock-300 på rock-800 (topbar) | 6,2:1 | 4,5:1 | Bestået |

Linjen "Fremdrift" i projektgrafen brugte først `#58c5c7`, som kun har 2,1:1 mod hvid. Det er under 3:1-kravet til grafiske elementer, så den er skiftet til spirit-600.

## 4. Typografi

NIRAS bruger **Soho Gothic Pro** til brødtekst og overskrifter og **Guardian Egyptian** til citater. Begge er kommercielle skrifter, så de indlejres ikke. ProjectGuard bruger den samme fallback-stak som niras.dk: `"Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`. På NIRAS' egne Windows-pc'er vil appen derfor se ud, som niras.dk gør, når webfonten ikke er indlæst.

| Element | Størrelse | Vægt |
|---|---|---|
| Sidetitel (h1) | 24 px | 700 |
| Sektionstitel | 14 px | 700 |
| Brødtekst, tabelceller | 14 px | 400 |
| Etiketter, tabelhoved, hjælpetekst | 12 px | 600–700 |
| KPI-værdi | 20 px, tabelcifre | 700 |

Tal vises med `tabular-nums` og dansk formatering (`da-DK`): "273,8 mio. kr.", "45 %".

## 5. Komponenter og layout

| Komponent | Regel |
|---|---|
| Topbar | rock-800 med 4 px lava-streg øverst (NIRAS' logofarve som accent, ikke logo). Vandret menu; aktiv side markeres med 4 px spirit-400-understregning. På mobil scroller menuen vandret i stedet for at blive gemt i en burger. |
| Prototypebjælke | Grå bjælke øverst på alle sider, også login. |
| Kort | Hvid flade, 1 px rock-200-kant, ingen skygge, ingen afrunding. |
| KPI | Kompakt: etiket, værdi, evt. forklaring. 3 px topkant: rock-800 neutral, lava ved negativ udvikling, life ved positiv. Ingen ikoner. |
| Tabeller | Hoved i rock-100 med fed rock-700-tekst; tynde rækkelinjer; tal højrestillet; hover i spirit-50. |
| Statusmarkør | Lille kvadrat i statusfarve plus tekst. Ingen "pille"-badges. |
| Knapper | Primær: spirit-700, hvid fed tekst, kantet. Sekundær: hvid med rock-800-kant. |
| Filtre | Samme filterbjælke på alle listesider (hvid, kantet), og hvert filter har en tilgængelig etiket (`aria-label`). |
| Beskeder | Venstrekant på 4 px i semantisk farve og lys baggrund (fejl, advarsel, bekræftelse). |
| Grafer | Ingen animation (`isAnimationActive={false}`); gitterlinjer i rock-200; aksetekst rock-500; risikofarver som i 3.2. |
| Fokus | 2 px spirit-400-outline på alle fokuserbare elementer. |

Bevidst fravalgt: gradienter, skygger, afrundede kort, animationer og dekorative ikoner. Hensigten er et roligt, tabeltungt arbejdsværktøj til projektledere og controllere.

## 6. Power BI

Temaet `powerbi/ProjectGuard_NIRAS_theme.json` bruger de samme tokens:

- `dataColors` starter med spirit-700, spirit-400, rock-500 og life-600;
- `good`/`neutral`/`bad` er life-600 / sun-500 / lava-600;
- tekst er rock-800 på hvid;
- visuals har ingen skygge og ingen afrunding.

## 7. Kendte begrænsninger

- Farverne er aflæst fra hjemmesidens CSS, ikke fra en officiel designmanual. NIRAS kan have andre regler for interne værktøjer.
- De afledte toner [afl] er gruppens egne og er ikke godkendt af NIRAS.
- Uden Soho Gothic Pro er typografien kun en tilnærmelse.
- Kontrasten er beregnet for farvepar. Der er ikke lavet en fuld WCAG-audit med skærmlæser.
