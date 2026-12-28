# PrintMate

🇬🇧 [Read this in English](README.en.md)

[![Release](https://img.shields.io/github/v/release/Sipper2901/PrintMate)](https://github.com/Sipper2901/PrintMate/releases)

**Hvad koster dit 3D-print, og er der filament nok?** PrintMate følger dine printere, trækker filamentet fra rullen og regner prisen ud på hvert print.

<img src="docs/nu.png" width="260" alt="Printere og ruller"> <img src="docs/prints.png" width="260" alt="Prints med pris"> <img src="docs/pris.png" width="260" alt="Pris og salgspris">

## Hvad den kan

- 🖨️ **Alle 3D-printere.** Med integration, kun med en strømmåler eller helt uden forbindelse.
- 🧵 **Styr på filamentet.** Se, hvad der er tilbage på hver rulle, og hvor den sidder. Du kan også veje dig frem.
- ⚠️ **Besked før det går galt.** Få at vide, når en rulle snart er tom, eller når der mangler filament til det print, der kører.
- 💰 **Pris på hvert print:** filament, strøm og slid på printeren. Mislykkede prints tæller som spild.
- 🏷️ **Salgspris.** Læg løn, spild, avance og moms til, også pr. stk.
- 📄 **Læs filen fra sliceren.** Vælg en gcode, bgcode eller 3mf, så kommer gram og tid selv. Husk filen, så bliver filamentet trukket fra, når den er printet.
- 🎨 **Flere farver.** Op til 32 pladser, fx en AMS eller en Prusa XL med fem hoveder.
- 🔔 **Besked på telefonen**, når et print er færdigt, med pris og tid.
- 💾 **Eksport og import** af det hele som én fil.
- 🎨 **Dit eget udseende.** Tryk på paletten øverst, og vælg farve, stil og lys eller mørk. Det følger dig på alle skærme.

## Hvilke printere?

| Din printer | Sådan virker den |
|---|---|
| Bambu Lab, PrusaLink, OctoPrint, Moonraker (Klipper), Elegoo, Creality og andre med en integration i Home Assistant | PrintMate finder printeren og dens sensorer selv. Du kan altid rette dem |
| En printer med en strømmåler, fx et smart stik | PrintMate ser på strømmen, hvornår den printer |
| En printer uden noget | Du skriver prints ind selv, eller lader en automatisering gøre det |

Hvor meget filament der er brugt, kommer fra det første af disse, der findes:

1. En fil, du har bedt PrintMate huske under **Pris**.
2. Printerens egen sensor. Bambu Lab og Klipper har sådan en. Mange andre har ikke.
3. Dig. PrintMate viser printet under *Mangler filament*, og du skriver gram.

## Sammen med de andre Mate-apps

- 🛒 **[MenuMate](https://github.com/Sipper2901/MenuMate):** Næsten tomme ruller kommer selv på indkøbslisten.
- ⚡ **[WattMate](https://github.com/Sipper2901/WattMate):** Se det billigste tidspunkt til et langt print, og få besked, når det er nu.
- 🔧 **[FixMate](https://github.com/Sipper2901/FixMate):** Få en opgave efter et antal printtimer, fx smør akserne.
- 📦 **[PostMate](https://github.com/Sipper2901/PostMate):** Er der filament i pakken, åbner PrintMate med navnet udfyldt.

Du behøver ikke de andre apps. Er en af dem ikke installeret, vises det, der hører til den, slet ikke.

## Installation

1. Åbn Marketplace (tidligere HACS) i Home Assistant, tryk på de tre prikker, og vælg **Brugerdefinerede repositories**.
2. Tilføj `https://github.com/Sipper2901/PrintMate` som **Integration**, hent PrintMate, og genstart. Kræver Home Assistant 2026.2 eller nyere.
3. Gå til **Indstillinger → Enheder og tjenester → Tilføj integration**, og vælg **PrintMate**.
4. Åbn **PrintMate** i menuen, og vælg elpris og telefoner under tandhjulet. Har du [WattMate](https://github.com/Sipper2901/WattMate), så vælg *Elpris nu* derfra.
5. Tilføj dine ruller og din printer, og tryk på pladserne for at vælge, hvilken rulle der sidder hvor.

## Handlinger

| Handling | Hvad den gør |
|---|---|
| `printmate.add_print` | Skriver et print ned. `spool` er rullens navn og `grams` det, der blev brugt. Valgfrit `printer`, `name`, `hours` og `failed` |
| `printmate.get_spools` | Svarer med alle ruller, og hvad der er tilbage. Valgfrit `material` |

Hændelsen `printmate_print_done` sendes, når et print er færdigt. Der er også sensorer for filament tilbage, ruller der snart er tomme, prints og pris denne måned.

## Godt at vide

- **Et afbrudt print** regnes ud fra, hvor langt det nåede i procent. Det er et skøn, så ret det, hvis det betyder noget.
- **Farver og hoveder:** Den første farve i sliceren hører til plads 1, den næste til plads 2 osv. Vælger du en anden rulle under **Pris**, før du husker filen, bruges dens plads.
- **Uden strømmåler** bruges det antal watt, du selv skriver.
- **Salgsprisen er et regnestykke** og ikke rådgivning. Er du ikke momsregistreret, så skriv 0 i moms.
- Filer fra sliceren bliver læst på din skærm og ikke sendt nogen steder.
- Kun administratorer kan ændre printere og indstillinger. Alle kan rette ruller og prints.
- Alt bliver i dit hjem. PrintMate bruger ingen sky og ingen konto.
