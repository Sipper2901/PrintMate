# PrintMate

🇬🇧 [Read this in English](README.en.md)

[![Release](https://img.shields.io/github/v/release/Sipper2901/PrintMate)](https://github.com/Sipper2901/PrintMate/releases)

**Hvad koster dit 3D-print, og er der filament nok?** PrintMate følger dine printere, trækker filamentet fra rullen og regner prisen ud på hvert print.

<img src="docs/nu.png" width="260" alt="Printere og ruller"> <img src="docs/prints.png" width="260" alt="Prints med pris"> <img src="docs/pris.png" width="260" alt="Pris og salgspris">

## Hvad den kan

- 🖨️ **Alle 3D-printere.** Med integration, kun med en strømmåler eller helt uden forbindelse.
- 🧵 **Styr på filamentet.** Se, hvad der er tilbage på hver rulle, og hvor den sidder. Du kan også veje dig frem.
- 💨 **Tørring af filament.** PrintMate ved, hvor længe hver slags kan ligge åben, og siger til, når en rulle bør tørres, med temperatur og timer. Tryk *Tørret*, når det er gjort.
- 🏷️ **Mærker til rullerne.** Print et QR-mærke til hver rulle under **Filament**. Scan det med telefonen, så ser du, hvad der er tilbage, og kan sætte rullen i en printer med ét tryk. Et NFC-mærke kan bruges på samme måde.
- ⚠️ **Besked før det går galt.** Få at vide, når en rulle snart er tom, eller når der mangler filament til det print, der kører.
- 📋 **Printkø.** Læg prints i kø, så finder PrintMate en rulle, der rækker, en ledig printer og det billigste tidspunkt med [WattMate](https://github.com/Sipper2901/WattMate). Du får besked, når det er tid. Du starter selv printet.
- 📦 **Bestillinger.** Skriv op, hvem der skal have hvad, prisen, fristen, og om det er betalt. Du får besked dagen før fristen, hvis det ikke er printet. Under **Pris** kan du lave en bestilling direkte fra salgsprisen.
- 📄 **Prisoverslag.** Lav et pænt overslag til den, der har bestilt: print det, gem det som PDF, eller kopiér det som en besked. Det kan laves fra en bestilling eller direkte fra **Pris**, også med et billede af modellen. Hvad det koster dig selv, kommer ikke med.
- 💵 **Hvad tjener du på det?** Vælg bestillingen på printet, så trækkes filament, strøm og slid fra prisen, også for de prints, der gik galt. Printer du bestillingen fra køen, sker det af sig selv. Beløbet er før moms og skat.
- 🔩 **Dyser og plader.** Se, hvilken dyse og plade der sidder i printeren, og hvor mange timer de har kørt. Få besked, når de bør skiftes, og tryk *Den er skiftet*.
- 📷 **Kamera og pause.** Se printet på kortet og i beskeden, og sæt det på pause derfra, når printerens integration har kamera og knapper.
- 🛑 **Gået i stå.** Få besked med det samme, når printeren selv går på pause.
- 🎙️ **Spørg Assist:** *Hvor langt er printet?*, *Hvor meget filament er der tilbage?* eller *Sæt printeren på pause*.
- 💰 **Pris på hvert print:** filament, strøm og slid på printeren. Mislykkede prints tæller som spild.
- 🪙 **Budget.** Skriv, hvad I vil bruge på filament og strøm om måneden. Se, hvor meget der er tilbage, og få besked, når 80 % er brugt, og når det hele er.
- 🏷️ **Salgspris.** Læg løn, spild, avance og moms til, også pr. stk.
- 📄 **Læs filen fra sliceren.** Vælg en gcode, bgcode eller 3mf, så kommer gram og tid selv. Husk filen, så bliver filamentet trukket fra, når den er printet.
- 🧊 **Se en 3D-model, før du slicer.** Vælg en STL eller 3MF under **Pris**, og få et billede, mål og et groft skøn over filament og pris.
- 🎨 **Flere farver.** Op til 32 pladser, fx en AMS eller en Prusa XL med fem hoveder.
- 🔔 **Besked på telefonen**, når et print er færdigt, med pris og tid.
- 📷 **Billede af hvert print.** Har printeren et kamera, bliver der taget et billede, når printet er slut. Du kan også selv sætte et på.
- 📊 **Hvor tit går det galt?** Se for hvert materiale og hver printer, hvor mange prints der er mislykket, og hvad det har kostet. Vælg også, **hvorfor** det gik galt, fx at det løsnede sig fra pladen. Så ser du, hvad der driller mest, og får et råd. Årsagen kan vælges direkte i beskeden på telefonen.
- 💾 **Eksport og import** af det hele som én fil. Billederne er kun med i den samlede backup under ✨.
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

Åbn en rulle under **Filament**. **Print igen med resten** viser op til ti tidligere vellykkede print med én rulle, samme materiale og diameter og 10 % ekstra filament. Tjek den aktuelle vægt og slicerens tal inden start.

## ✨ Alle Mate-apps under ét

Åbn **✨ → Tilpas forsiden**. Vælg favoritter, stor tekst, enkel visning, dagens plan og månedens besparelse. Valgene gælder alle opdaterede Mate-apps for din bruger i denne browser. Enkel visning gemmer de øvrige genveje under **Alle funktioner**. Brug **Nulstil visning** for at vende tilbage.

Tryk på ✨ øverst. Menuen er den samme i alle syv apps og viser kun det, dine apps kan bruge.

- ☀️ **I dag.** Det vigtigste fra alle apps ét sted. Om aftenen viser den også, hvad der er åbent eller tændt, før I går i seng.
- 📷 **Scan hvad som helst.** Tag et billede af en kvittering, en flaske, en rulle filament, en pakkebesked eller et typeskilt, så åbner den rigtige app med felterne udfyldt. Det kræver en AI, der kan se billeder. Billedet sendes kun til den, du har valgt i Home Assistant.
- 🎉 **Gæster** og 🧳 **Vi rejser.** Ét tryk gør alle apps klar til gæsterne eller sætter hjemmet på pause, til I er hjemme igen.
- 💰 **Sparet.** Hvad apps'ene har sparet dig for denne måned og i år. Skøn er markeret.
- 🔔 **Beskeder.** Ro om natten, vent til jeg er hjemme, og flere beskeder samlet til én. Røg, vand, ure og andet, der haster, kommer altid igennem.
- 🔎 **Søg i det hele.** Skriv fx *boremaskine*, så leder den i alle dine Mate-apps på én gang.
- 📅 **Ugens overblik.** Affald, aftaler, opgaver, aftensmad, fødselsdage og garanti de næste syv dage. Vælg en telefon, så kommer det også som én besked om ugen.
- ↩️ **Fortryd.** Når du sletter noget, er der en knap til at lægge det tilbage lige bagefter.
- 🚀 **Kom i gang.** Se, hvad appen selv har fundet i dit Home Assistant, og sæt det op med ét tryk.
- 🌙 **Godnat.** Det sidste, før I går i seng: hvad der er åbent eller tændt, hvad der sker i morgen, og hvad der skal op af fryseren.
- 🩺 **Sundhedstjek.** Ét tryk viser, om alle apps har det godt, og hvad du kan gøre, hvis noget driller. Kan en app ikke gemme eller hente data i et døgn, får du besked på den telefon, du vælger.
- 💾 **Backup af alle apps.** Ét tryk giver én fil med det hele fra alle dine Mate-apps, også fotos, kvitteringer og 3D-modeller. Når du henter den ind igen, ser du først, hvad der er i den, og vælger, hvilke apps den skal bruges til. Adgangskoder og nøgler er ikke med. Gem filen et sted, hvor kun du kan komme til den.
- 🗓️ **Backup af sig selv.** Slå det til, så bliver der gemt en backup hver uge i mappen `mates_backup` ved siden af din opsætning, og de fire nyeste bliver gemt. Tryk *Prøv*, så ser du, om den kan bruges, uden at noget bliver ændret. Tag en kopi ned på din computer en gang imellem, for mappen ligger på den samme disk.

Går noget galt i længere tid, fx fordi en valgt telefon ikke findes mere, eller en printers enhed er slettet, står det under **Indstillinger → Reparationer** i Home Assistant. Det forsvinder af sig selv, når det er i orden igen.

### Spørg Mate og privatliv

Åbn ✨ → Spørg Mate. Prøv fx *Hvad sker der i morgen?* eller *Hvad haster?* Du kan også vælge en af de seks knapper. Svarene bruger det overblik, som allerede er hentet. Spørgsmålet bliver i browseren. Sammenfald betyder samme starttid i ugeoversigten. Assistenten ændrer ingen indstillinger.

Under ✨ → Privatliv kan du se den valgte billedtjeneste. Tjek den før du scanner. Den kan sende billeder uden for hjemmet. Mate holder op til fire midlertidige scanninger i hukommelsen. Hver scanning kan kun bruges af samme bruger og i højst fem minutter. En bon, der er sendt videre til en app, følger den apps opbevaring.

Til en fælles skærm kan du skjule detaljer i kortet. Det er en visningsindstilling. Brug en konto med passende rettigheder på delte enheder.

```yaml
type: custom:mates-card
private: true
```

Opdatér alle installerede Mate-apps sammen, genstart Home Assistant og genindlæs browseren. Gendannelse kræver, at du bekræfter dit valg. Hvis en anden fil er blevet åbnet, eller der er gået en time, skal du vælge filen igen. Opbevar backupfiler privat. Brug kun opdigtede oplysninger i fejlrapporter.

### Planlæg på tværs af apps

Åbn **✨ → Fælles planer**, vælg Gæster, Inden ferien eller Vedligeholdelse, og vælg en dato inden for de næste syv dage. Listen tilpasser sig de tilsluttede apps og viser dagens punkter fra ugeoversigten. Pilen åbner en app, hvis den har sit eget panel.

Et flueben ændrer kun listen. Som standard gemmes flueben for din bruger i denne browser. Uden lokal lagring gælder de kun i det åbne vindue.

**På flere enheder** kan du vælge **Synkronisering på denne enhed → Slå synkronisering til** i Fælles planer på hver enhed med samme Home Assistant-konto. Lokale flueben føjes til kontoens eksisterende trin. Home Assistant gemmer kun de afkrydsede trin med dato og liste pr. konto, uden aftaletekster. Vinduet viser i dag og de næste seks dage.

Når synkronisering er slået til, vises nye flueben og fjernede markeringer automatisk i åbne lister på samme konto. Vælg **Vis kun det, der mangler** for at skjule de færdige trin. Slå filteret fra for at rette et flueben.

Du kan også vælge **Hent seneste flueben**. Ved forbindelsesfejl skal du hente de seneste flueben og tjekke ændringen. **Brug kun denne browser** starter en tom lokal liste og bevarer kontoens trin. Opdatér alle installerede Mate-apps og genstart Home Assistant, hvis valget mangler.

I **✨ → Ugen** kan du filtrere efter app og se samtidige starttider. Markeringen kræver samme dato og klokkeslæt i mindst to apps. Den tager ikke højde for varighed.

### Adgang til fællesmenuen

Som Home Assistant-administrator kan du åbne ✨ → Privatliv → Adgang til fællesmenuen. Vælg en konto og gem ét af disse valg.

- **Almindelig adgang** er standard for eksisterende og nye konti.
- **Kun antal** viser hvor mange punkter der er vigtige i dag. Serveren udelader detaljer og afviser handlinger, søgning og scanning i fællesmenuen.
- **Kun antal i 1, 8 eller 24 timer** lukker automatisk adgangen bagefter.
- **Ingen adgang** lukker også for antallet.

Valget gælder ✨ og mates-card på tværs af de opdaterede apps. Administratorer har altid adgang. Indstillingerne begrænser ikke adgangen direkte til hver app, til notifikationer eller til resten af Home Assistant. Luk åbne visninger efter en ændring, da allerede hentede oplysninger kan være synlige indtil næste indlæsning. Opdatér alle installerede Mate-apps sammen før brug.

Vælg ✨ → Prøv med eksempler for at finde sammenfald i en fiktiv kalender uden at ændre noget i hjemmet.

I **Sundhedstjek** kan du kopiere en rapport med faste kategorier og antal. Den udelader navne, enheds-id’er og logtekst. Læs den før deling.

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

- **Fejlrapport:** driller noget, så åbn *Indstillinger → Enheder & tjenester → PrintMate → ⋮ → Download diagnostik*. Filen viser, hvordan appen er sat op, men ingen navne, adresser, noter eller koder.
- **Et afbrudt print** regnes ud fra, hvor langt det nåede i procent. Det er et skøn, så ret det, hvis det betyder noget.
- **Farver og hoveder:** Den første farve i sliceren hører til plads 1, den næste til plads 2 osv. Vælger du en anden rulle under **Pris**, før du husker filen, bruges dens plads.
- **Uden strømmåler** bruges det antal watt, du selv skriver.
- **Salgsprisen er et regnestykke** og ikke rådgivning. Er du ikke momsregistreret, så skriv 0 i moms.
- **Skønnet for en 3D-model** regner med 0,9 mm væg, bund og top og det fyld, du skriver. Støtte er ikke med, og timerne skriver du selv. Slice modellen for at få de rigtige tal.
- Filer bliver læst på din skærm og ikke sendt nogen steder.
- Kun administratorer kan ændre printere og indstillinger. Alle kan rette ruller, prints og bestillinger.
- Alt bliver i dit hjem. PrintMate bruger ingen sky og ingen konto.

## Kom i gang med ✨

Vælg **Kom i gang** for at prøve en fiktiv dag og vælge begynder- eller ekspertvisning i fællesmenuen. Brug **Tilpas** for at ændre valget.

**Samspil** samler dagens aftaler, vigtige beskeder og dine forfaldne PostMate-opgaver. Tilknyt din bruger til en person for at få egne opgaver med. Se drikke til madplanen, eller vælg gæstemenuen. Indtast varighed, kWh og frist for at få et prisforslag fra WattMate til madlavning eller print. Intet starter automatisk. Navnematch mellem reservedele og printmodeller skal kontrolleres manuelt. FixMate-opgaver kan ses i RoomMate, når rummet har det tilknyttede område. Opdatér de tilsluttede apps for at få alle forslag.

**Mine data** kan kopiere visning, portionsmålinger, modeller, arbejdsliste, lager og projekter mellem enheder. Sammenlign kopierne, gem den valgte liste på din konto, og hent den på en anden enhed i samme installation. Åbn listen igen. Overførslen er manuel og erstatter hele den valgte kopi.

## Sikrere ændringer

I de fem lister kan du slå automatisk synkronisering til pr. enhed og liste. Det gælder hele listen på din konto, mens den er åben. Der tjekkes ved ændringer, ved genforbindelse og hvert 30. sekund i en synlig fane. Ved konflikt bevares begge kopier. Vælg den rigtige via **✨ → Mine data** og genåbn listen. Visningsvalg overføres manuelt.

**Fortryd** henter den seneste lokale kopi. Reparation af en ulæselig liste beholder den beskadigede kopi lokalt og bruger den forrige liste eller en tom liste. Synkronisering slås fra ved reparation.

Før gendannelse via fællesmenuen gemmes en særskilt, kontrolleret sikkerhedskopi af de aktuelle appdata i installationen. Den erstattes ved næste gendannelse og påvirker ikke de ugentlige kopier. Lokale browserlister er ikke med i appbackuppen.

## Forslag til dig

Printtjek viser mulig mangel fra mindst tre registrerede print på en spole, typiske fejl og billigere spoler med samme materiale. Kontrollér profil og kompatibilitet.

Vælg **Vis først** eller **Skjul typen** i planlæggeren. Valg huskes lokalt pr. bruger og kan nulstilles. Forslag beregnes uden ekstern AI og sender ingen notifikationer.

## Tilpas planlæggeren

Åbn **Kom i gang → Prøv demo** for at øve dig med fiktive data. Luk demoen for at vende tilbage. **Begynder** samler de fleste afsnit, og **Ekspert** åbner alle. Tryk på ☆ ved et afsnit for at få en genvej. Stor tekst, høj kontrast og genveje huskes for din bruger i denne browser.

### Flyt din visning

Under **Kom i gang → Flyt eller nulstil visning** kan du hente genveje, tilstand, tekststørrelse og kontrast til en JSON-fil. Indlæs den i samme app på en anden enhed. Filen indeholder ingen lister eller bruger-id'er. Et skift eller en nulstilling kan fortrydes, mens planlæggeren er åben.

## Planlægger og personlige data

Du kan vælge at synkronisere visning og familieprofiler på tværs af enheder på din egen konto. Listen med kaldenavne, interesser og smag er fælles for Mate-appene for samme bruger. Kladder til listefelter gemmes i browseren. Under **Lokal sikkerhedskopi** kan du eksportere og gendanne en enkelt liste. Filen indeholder privat tekst. Gendannelse slår listesynkronisering fra.

Under **Pris pr. vellykket print** kan du tilpasse materialepris, tid, effekt, strømpris, slid og forventet fejlprocent. Beregningen antager, at hvert mislykket forsøg koster lige så meget som et færdigt print.
