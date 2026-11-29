# Operacinės sistemos projektas

Martynas Masionis, Artūras Kovtun

Šis projektas aprašo operacinę sistemą (toliau – OS), kuri dirba mūsų realioje mašinoje (RM), aprašytoje 1 laboratorinio darbo projekte (`1lab/VM_RM_projektas.pdf`). Jame pasakyta, kaip veikia RM, VM, puslapiavimas, kanalai, pertraukimai ir programų failai, todėl čia to nekartojame, tik nurodome, kur OS su šiais mechanizmais susiduria.

OS kuriame kaip lygiagrečių procesų, besivaržančių dėl resursų, rinkinį. Toliau aprašome:

- branduolį: proceso ir resurso deskriptorius, primityvus, planuotoją ir paskirstytojus (1–3 skyriai);
- visus resursus (4 skyrius) ir visus procesus (5 skyrius);
- kaip vartotojo programa patenka į sistemą, kaip ji vykdoma ir kaip pateikiami rezultatai (6 skyrius);
- kaip OS dirba su RM įrenginiais (7 skyrius) ir failų sistemą (8 skyrius).

---

## 1. Pagrindiniai sprendimai

| Klausimas | Sprendimas |
|---|---|
| OS tipas | Interaktyvi multiprograminė OS. Vartotojas programas paleidžia komanda `RUN <vardas>`, o programos kitas programas paleidžia komanda `RN`. |
| Kuo vykdomi OS procesai | Užduotyje HLP/ALP naudoti negalima, todėl jo mašinoje nėra (1lab, 1 skyrius). Branduolys ir visų sisteminių procesų programos yra RM mašininių komandų programos supervizorinėje atmintyje (žr. 7.1). Jas vykdo tas pats RM procesorius supervizoriaus režimu (`MODE = 1`), kuriame jis nepertraukiamas (1lab, 2.2 skyrius). Vartotojo režimu vykdomos tik VM programos. |
| Procesoriaus skirstymas | Planuotojas renkasi pasiruošusį procesą su didžiausiu prioritetu. Lygių prioritetų procesai eina eilės tvarka. Sisteminių procesų prioritetai aukštesni už VM, todėl VM gauna procesorių tik tada, kai visi sisteminiai procesai užsiblokavę. Tarp VM procesorius dalijamas taimeriu `TI` (kvantas 10 taktų). |
| Vartotojo atmintis | 128 blokai. Kiekviena VM gauna 17 blokų (16 puslapių ir puslapių lentelę), todėl vienu metu telpa iki 7 VM (128 / 17). Blokai parenkami atsitiktinai. |
| Swapping'as | Mūsų užduoties variante swapping'o nėra. Jei vartotojo atminties nepakanka, programa nepaleidžiama ir apie tai pranešama (žr. 4.2). |
| Failų sistema | Diske yra plokščias katalogas (blokai 0–3) ir failai, užimantys blokus iš eilės. OS failus tik skaito. Juos įrašo modelis, ne OS (žr. 8 skyrių). |
| Įvedimas/išvedimas | Kiekvienu kanalu naudojasi tik vienas procesas: CH1 – `ReadLine`, CH2 – `PrintLine`, CH3 – `FileSystem`. Kitos dalys su įrenginiais bendrauja tik per šiuos procesus. |

---

## 2. Procesai

### 2.1. Proceso deskriptorius

Kiekvieną procesą aprašo deskriptorius. Deskriptoriai laikomi OS lentelėse supervizorinėje atmintyje (žr. 7.1).

| Laukas | Paskirtis |
|---|---|
| `ID` | vidinis vardas – unikalus numeris |
| `Vardas` | išorinis vardas, pvz. `JobGovernor SKAI` |
| `Būsena` | `RUN`, `READY`, `BLOCK`, `READYS`, `BLOCKS` (žr. 2.2) |
| `Prioritetas` | skaičius 1–100, didesnis reiškia svarbesnį |
| `Tėvas`, `Vaikai` | procesų medis |
| `CPU` | išsaugota procesoriaus būsena. VM procesui tai `R`, `IC`, `C`, `PTR`, `TI`. Sisteminiam procesui – `R`, `IC`, `C`, kur `IC` yra realus adresas jo programoje supervizorinėje atmintyje, nuo kurio jis tęs darbą |
| `Sąrašas` | sąrašas, kuriame procesas yra: pasiruošusių procesų sąrašas arba kurio nors resurso laukiančiųjų sąrašas |
| `Sukurti resursai` | resursų deskriptoriai, kuriuos sukūrė šis procesas |
| `Turimi elementai` (OA) | resursų elementai, kuriuos procesas gavo ir dar neatlaisvino |
| `Pradiniai duomenys` | elementas, perduotas kuriant procesą (pvz. `JobGovernor` gauna užduoties aprašą) |

### 2.2. Procesų būsenos

```mermaid
stateDiagram-v2
    READY --> RUN: (4) planuotojas skiria procesorių
    RUN --> READY: (2) procesorius atimtas
    RUN --> BLOCK: (1) prašė resurso ir negavo
    BLOCK --> READY: (3) resursas suteiktas
    READY --> READYS: (7) sustabdytas
    READYS --> READY: (8) aktyvuotas
    BLOCK --> BLOCKS: (5) sustabdytas
    BLOCKS --> BLOCK: (6) aktyvuotas
    BLOCKS --> READYS: (9) resursas suteiktas
    RUN --> READYS: sustabdytas vykdomas procesas
```

- `RUN` – procesas vykdomas. Procesorius vienas, todėl toks procesas visada vienas.
- `READY` – procesui trūksta tik procesoriaus.
- `BLOCK` – procesas laukia resurso.
- `READYS`, `BLOCKS` – procesą sustabdė kitas procesas. Mūsų OS sustabdomi tik VM procesai: `JobGovernor` sustabdo savo VM, kol aptarnauja jos pertraukimą. VM resursų neprašo, todėl praktiškai pasitaiko tik `READY` → `READYS` → `READY`.

### 2.3. Procesų primityvai

Visi primityvai baigiasi planuotojo iškvietimu.

1. **Kurti procesą** (`vardas`, `tėvas`, `prioritetas`, `pradiniai duomenys`, `pradinė CPU būsena`). Sukuriamas deskriptorius, kurio būsena `READY`. Jis įtraukiamas į visų procesų sąrašą, į pasiruošusių procesų sąrašą ir į tėvo vaikų sąrašą.
2. **Naikinti procesą** (`ID`).
   - Pirmiausia sunaikinami proceso vaikai (rekursyviai).
   - Toliau sunaikinami proceso sukurti resursai, o turimi pakartotinio naudojimo elementai atlaisvinami.
   - Galiausiai procesas išimamas iš visų sąrašų ir jo deskriptorius sunaikinamas.
   - Jei naikinamas vykdomas procesas, prieš tai atlaisvinamas procesorius.
3. **Stabdyti procesą** (`ID`). Būsena keičiama taip: `READY`/`RUN` → `READYS`, `BLOCK` → `BLOCKS`.
4. **Aktyvuoti procesą** (`ID`). Būsena keičiama taip: `READYS` → `READY`, `BLOCKS` → `BLOCK`.

Prioritetų keitimo primityvo nereikia, nes mūsų OS prioritetai nesikeičia.

### 2.4. Planuotojas

Planuotojas kviečiamas procesų primityvų ir resursų primityvų (išskyrus „Kurti resursą“) pabaigoje:

1. Jei einamasis procesas vis dar `RUN`, jis tampa `READY` ir įrašomas į pasiruošusių procesų sąrašo galą tarp to paties prioriteto procesų.
2. Iš pasiruošusių procesų sąrašo imamas pirmas procesas su didžiausiu prioritetu.
3. Jo būsena tampa `RUN`, ir jis tęsia darbą nuo išsaugotos vietos: į procesoriaus registrus įkeliami deskriptoriaus `R`, `IC`, `C`, ir procesorius toliau supervizoriaus režimu vykdo to proceso programą. VM procesui tai reiškia grįžimą į 5.9 skyriaus 1 žingsnį, t. y. RM procesorius vėl paleidžiamas vartotojo režimu.

Pasiruošusių procesų sąrašas niekada nebūna tuščias, nes jame visada yra tuščiasis procesas `Idle`. Jis turi mažiausią prioritetą ir niekada neblokuojamas (žr. 5.11).

Sisteminis procesas procesorių praranda tik kviesdamas primityvą, nes supervizoriaus režime procesorius nepertraukiamas (1lab, 2.2 skyrius). VM procesas procesorių praranda dar ir per pertraukimą: taimerio, SI, PI arba IOI.

---

## 3. Resursai

### 3.1. Resurso deskriptorius ir elementai

| Laukas | Paskirtis |
|---|---|
| `ID`, `Vardas` | vidinis ir išorinis vardas |
| `Kūrėjas` | procesas, sukūręs resursą |
| `Pakartotinio naudojimo` | `taip` – elementus grąžina tas, kuris juos gavo (atmintis). `ne` – elementas yra pranešimas: gavėjas jį sunaudoja, o atsiranda jis tik kam nors jį atlaisvinus |
| `Elementai` | laisvų elementų sąrašas |
| `Laukiantys` | laukiančių procesų sąrašas. Kiekvienam įrašui saugoma: procesas, prašomas kiekis ir vieta, kur padėti gautus elementus |
| `Paskirstytojas` | funkcija, kuri sprendžia, kuriam laukiančiam procesui kurie elementai atiduodami |

Resurso elementas turi tokius laukus:

- `Siuntėjas` – procesas, kuris elementą atlaisvino;
- `Gavėjas` – procesas, kuriam elementas skirtas, arba „bet kas“;
- `Turinys` – pranešimo duomenys arba atminties bloko numeris.

Laukas `Gavėjas` leidžia vienu resursu siųsti adresuotus pranešimus. Pavyzdžiui, `Pertraukimas JG` atiduodamas tik tam `JobGovernor`, kurio VM įvyko pertraukimas.

### 3.2. Resursų primityvai

1. **Kurti resursą** (`vardas`, `pakartotinio naudojimo`, `elementai`, `paskirstytojas`). Deskriptorius įtraukiamas į visų resursų sąrašą ir į kūrėjo sukurtų resursų sąrašą. Planuotojas nekviečiamas.
2. **Naikinti resursą** (`vardas`). Visi laukiantys procesai atblokuojami ir negauna resurso, o deskriptorius sunaikinamas. Tada kviečiamas planuotojas. Mūsų OS šį primityvą naudoja tik `StartStop`, kai baigia darbą.
3. **Prašyti resurso** (`vardas`, `kiekis`).
   - Procesas įrašomas į laukiančių sąrašą, ir kviečiamas paskirstytojas.
   - Jei paskirstytojas prašančiajam elementų nedavė, šis tampa `BLOCK`.
   - Paskirstytojas gali atblokuoti ir kitus procesus.
   - Pabaigoje kviečiamas planuotojas.
4. **Atlaisvinti resursą** (`vardas`, `elementas`). Elementas įdedamas į laisvų elementų sąrašą, kviečiamas paskirstytojas, o po jo – planuotojas.

### 3.3. Paskirstytojai

**Standartinis paskirstytojas** naudojamas visiems resursams, išskyrus tris toliau išvardytus. Jis eina laukiančiuosius eilės tvarka (FIFO). Kiekvienam laukiančiajam jis ieško laisvo elemento, kurio `Gavėjas` yra tas procesas arba „bet kas“, ir radęs atiduoda jį bei atblokuoja procesą.

Trys resursai turi savo paskirstytojus:

- **Vartotojo atmintis** – žr. 4.2.
- **Supervizorinė atmintis** – žr. 4.3.
- **Įvesta eilutė** – žr. 4.5.

---

## 4. OS resursai

Visus resursus sukuria `StartStop` sistemos paleidimo metu ir sunaikina darbo pabaigoje, todėl jų deskriptoriai gyvuoja visą sistemos darbo laiką. Kinta tik elementai: atminties blokai paimami ir grąžinami, o pranešimai atsiranda (atlaisvinami) ir dingsta (sunaudojami).

### 4.1. Resursų suvestinė

| Nr. | Resursas | Pak. naud. | Elemento turinys | Kas atlaisvina (kuria elementą) | Kas prašo (laukia) |
|---|---|---|---|---|---|
| 1 | `OS pabaiga` | ne | – | `Shell` (komanda `EXIT`) | `StartStop` |
| 2 | `Vartotojo atmintis` | taip | bloko numeris 00–7F | `JobGovernor` (baigiant darbą) | `JobGovernor` (17 blokų) |
| 3 | `Supervizorinė atmintis` | taip | bloko numeris A0–AF | `JobGovernor` (perskaitęs failą) | `FileSystem` (failo dydis blokais) |
| 4 | `Klaviatūros įvestis` | ne | – | modelis: vartotojas paspaudė Enter | `ReadLine` |
| 5 | `Įvesta eilutė` | ne | eilutės tekstas | `ReadLine` | `Shell`, `JobGovernor` (GN) |
| 6 | `Eilutė išvedimui` | ne | tekstas; ar reikia patvirtinimo | `Shell`, `JobGovernor` | `PrintLine` |
| 7 | `Eilutė išvesta` | ne | – (adresuotas) | `PrintLine` | `JobGovernor` (PN, PD) |
| 8 | `Užduoties užklausa` | ne | `KURTI`: vardas, 16 parametrų žodžių, tėvinis JG arba „nėra“; `BAIGTA`: JG | `Shell` (RUN), `JobGovernor` (RN, pabaiga) | `MainProc` |
| 9 | `Failo užklausa` | ne | `KATALOGAS` arba `SKAITYTI` + vardas | `Shell` (DIR), `JobGovernor` | `FileSystem` |
| 10 | `Failo atsakymas` | ne | būsena; buferio blokai ir ilgis baitais arba failų vardų sąrašas (adresuotas) | `FileSystem` | `Shell`, `JobGovernor` |
| 11 | `Pertraukimas` | ne | VM, PI, SI, IOI, TI | `VirtualMachine` | `Interrupt` |
| 12 | `Pertraukimas JG` | ne | PI arba SI (adresuotas) | `Interrupt` | `JobGovernor` |
| 13 | `Vaiko pabaiga` | ne | rezultatas: 0 – gerai, 1 – nepavyko (adresuotas) | vaiko `JobGovernor` | tėvo `JobGovernor` (RN) |
| 14 | `Kanalo pabaiga` | ne | kanalo numeris (adresuotas kanalą naudojančiam procesui) | `Interrupt`, `Idle` | `ReadLine` (CH1), `PrintLine` (CH2), `FileSystem` (CH3) |
| 15 | `Naikinimo laukimas` | ne | – | niekas | `JobGovernor` baigęs darbą |

Kodėl nėra resursų „Kanalas CH1/CH2/CH3“? Kiekvienu kanalu naudojasi tik vienas procesas. Pavyzdžiui, į ekraną rašo tik `PrintLine`, o kiti procesai jam siunčia `Eilutė išvedimui`. Todėl kanalas niekada nebūna užimtas, kai jį nori paleisti jį valdantis procesas, ir `XC` užimtam kanalui (PI = 5) neįvyksta. Kanalo užklausų eilę atstoja resurso `Eilutė išvedimui` (ar `Failo užklausa`) elementų eilė.

### 4.2. Vartotojo atmintis ir jos paskirstytojas

- **Elementai.** 128 elementai, kiekvienas yra vieno vartotojo atminties bloko numeris (00–7F).
- **Kaip prašoma.** `JobGovernor` visada prašo 17 blokų: 16 puslapių ir 1 puslapių lentelei.
- **Paskirstytojas.**
  1. Jei laisvų blokų yra bent 17, iš jų **atsitiktinai** parenkami 17. Pirmas tampa puslapių lentelės bloku, kiti – puslapiais 0–F. Taip VM puslapiai išdėstomi ne iš eilės, kaip reikalauja 2lab užduotis.
  2. Jei laisvų blokų mažiau, procesas neblokuojamas. Jam atiduodamas tuščias atsakymas „nepakanka atminties“, ir `JobGovernor` praneša vartotojui, kad programa nepaleista.

Kodėl prašantis neblokuojamas? Programa, paleidusi kitą programą (`RN`), laukia jos pabaigos ir tuo metu laiko savo atmintį. Jei atminties trūktų ir prašantis būtų užblokuotas, `RN` grandinė (A paleidžia B, B paleidžia C...) galėtų užsiblokuoti amžinai, t. y. įvyktų aklavietė. Swapping'o mūsų variante nėra, todėl teisinga reakcija yra atsisakyti paleisti programą ir apie tai pranešti.

### 4.3. Supervizorinė atmintis ir jos paskirstytojas

- **Elementai.** 16 elementų – supervizorinės atminties blokai A0–AF. Juose laikomas iš disko nuskaitytas programos failas, todėl failas gali būti iki 16 blokų (1024 baitų). Demonstracinėms programoms to pakanka su atsarga: didžiausia iš jų (`KALK`) užima 6 blokus.
- **Kaip prašoma.** `FileSystem` prašo tiek blokų, kiek jų užima failas.
- **Paskirstytojas.** Jis duoda arba visus prašomus blokus, arba nė vieno. Jei blokų neužtenka, `FileSystem` blokuojasi.

Čia blokuotis saugu. Buferį `JobGovernor` laiko tik tol, kol perskaito failo tekstą (5.8, 3 žingsnis), ir tuo metu nelaukia jokio kito resurso. Todėl blokai greitai grįžta, ir aklavietė neįmanoma. Failo, didesnio nei 16 blokų, `FileSystem` neskaito (5.5, 5 žingsnis), kitaip jis užsiblokuotų amžinai.

### 4.4. Pranešimai procesams `MainProc`, `FileSystem`, `PrintLine`

Šie resursai (8, 9, 6) atstoja kreipinius į paslaugas. Klientas atlaisvina užklausos elementą. Jei jam reikia atsakymo, jis prašo adresuoto atsakymo resurso (10, 7). Kadangi elementai aptarnaujami eilės tvarka, du `JobGovernor`, kartu išvedantys tekstą, jo nesumaišo: kiekviena eilutė išvedama visa.

### 4.5. Įvesta eilutė ir jos paskirstytojas

1lab projekte (4 skyrius) nustatyta: jei kuri nors VM laukia įvedimo (GN), surinkta eilutė atiduodama jai, kitu atveju ji laikoma OS komanda. Paskirstytojas šią taisyklę įgyvendina taip:

1. Jei eilutės laukia bent vienas `JobGovernor`, ji atiduodama tam, kuris laukia ilgiausiai.
2. Kitu atveju ji atiduodama `Shell`.
3. Jei eilutės nelaukia niekas (pvz., `Shell` tuo metu vykdo `DIR`), elementas lieka sąraše ir atiduodamas pirmam, kuris jo paprašys.

Todėl kol kuri nors programa laukia skaičiaus, OS komandų (pvz. `RUN`) įvesti negalima: eilutė bus laikoma įvestu skaičiumi.

---

## 5. OS procesai

### 5.1. Procesų medis ir prioritetai

```mermaid
graph TD
    SS["StartStop (100)"] --> INT["Interrupt (90)"]
    SS --> RL["ReadLine (85)"]
    SS --> PL["PrintLine (85)"]
    SS --> FS["FileSystem (80)"]
    SS --> SH["Shell (70)"]
    SS --> MP["MainProc (70)"]
    SS --> IDLE["Idle (1)"]
    MP --> JG1["JobGovernor SKAI (60)"]
    MP --> JG2["JobGovernor MAXI (60)"]
    JG1 --> VM1["VirtualMachine SKAI (10)"]
    JG2 --> VM2["VirtualMachine MAXI (10)"]
```

| Procesas | Kas kuria | Kiek | Paskirtis |
|---|---|---|---|
| `StartStop` | įjungiama RM | 1 | sistemos paleidimas ir sustabdymas |
| `Interrupt` | `StartStop` | 1 | VM pertraukimų atpažinimas ir paskirstymas |
| `ReadLine` | `StartStop` | 1 | eilutės skaitymas iš klaviatūros (CH1) |
| `PrintLine` | `StartStop` | 1 | teksto išvedimas į ekraną (CH2) |
| `FileSystem` | `StartStop` | 1 | disko katalogo ir failų skaitymas (CH3) |
| `Shell` | `StartStop` | 1 | vartotojo komandų interpretavimas |
| `MainProc` | `StartStop` | 1 | `JobGovernor` kūrimas ir naikinimas |
| `Idle` | `StartStop` | 1 | darbas, kai visi kiti procesai užsiblokavę |
| `JobGovernor` | `MainProc` | po vieną kiekvienai užduočiai | vienos vartotojo programos užkrovimas ir aptarnavimas |
| `VirtualMachine` | `JobGovernor` | po vieną kiekvienam `JobGovernor` | vartotojo programos vykdymas |

Prioritetų logika:

- Aukščiausią prioritetą (po `StartStop`) turi `Interrupt`, nes kol jis nesuveikė, laukiantys procesai nesužino apie įvykius.
- Toliau eina įrenginius aptarnaujantys procesai. Jie tik paleidžia kanalą ir vėl užsiblokuoja, todėl kanalai kuo greičiau pradeda dirbti lygiagrečiai su kitais procesais.
- `JobGovernor` turi didesnį prioritetą už VM. Todėl VM negali tęsti darbo, kol jos pertraukimas neaptarnautas.

Toliau kiekvieno proceso programa užrašyta žingsniais, kaip paskaitose. Tai tik algoritmo aprašas: realiai kiekvienas žingsnis yra RM mašininių komandų seka supervizorinėje atmintyje. Kai procesas „prašo“ resurso, jis gali užsiblokuoti, ir tame žingsnyje jis praranda procesorių.

### 5.2. StartStop

Paskirtis – sistemos darbo pradžia ir pabaiga.

1. Sukurti visus 4 skyriaus resursus. `Vartotojo atmintis` gauna 128 laisvus blokus, `Supervizorinė atmintis` – 16 laisvų blokų.
2. Sukurti procesus `Interrupt`, `ReadLine`, `PrintLine`, `FileSystem`, `Shell`, `MainProc`, `Idle`.
3. Prašyti resurso `OS pabaiga`.
4. Sunaikinti sukurtus procesus. Primityvas „Naikinti procesą“ rekursyviai sunaikina ir visus `JobGovernor` bei VM.
5. Sunaikinti sukurtus resursus.
6. Sustabdyti RM.

### 5.3. ReadLine

Paskirtis – perkelti vartotojo surinktą eilutę iš klaviatūros į OS. Tai vienintelis procesas, valdantis CH1.

1. Prašyti `Klaviatūros įvestis`. Elementą atlaisvina modelis, kai vartotojas paspaudžia Enter (žr. 7.2).
2. Į XC sritį `0820–0823` įrašyti `ST=3` (klaviatūra), `SRC=0`, `DT=1` (atmintis), `DST=98` (klaviatūros buferis). Įvykdyti `XC 0820`.
3. Prašyti `Kanalo pabaiga` (gavėjas – CH1).
4. Perskaityti buferį `0980–098F` iki pirmo nulinio baito ir pašalinti tarpus pradžioje bei pabaigoje.
5. Jei eilutė tuščia, eiti į 1.
6. Atlaisvinti `Įvesta eilutė` su tekstu.
7. Eiti į 1.

### 5.4. PrintLine

Paskirtis – išvesti tekstą į ekraną. Tai vienintelis procesas, valdantis CH2.

1. Prašyti `Eilutė išvedimui`.
2. Tekstą padalinti dalimis po 64 simbolius (vienas blokas).
3. Kiekvienai daliai:
   1. įrašyti ją į ekrano buferį `0990–099F` (likusi bloko dalis užpildoma nuliais);
   2. į XC sritį `0824–0827` įrašyti `ST=1`, `SRC=99`, `DT=4` (ekranas), `DST=0` ir įvykdyti `XC 0824`;
   3. prašyti `Kanalo pabaiga` (gavėjas – CH2).
4. Jei siuntėjas prašė patvirtinimo, atlaisvinti `Eilutė išvesta` (gavėjas – siuntėjas).
5. Eiti į 1.

### 5.5. FileSystem

Paskirtis – failų sistemos operacijos (žr. 8 skyrių). Tai vienintelis procesas, valdantis CH3.

1. Prašyti `Failo užklausa`.
2. Perskaityti katalogą: kiekvienam `i = 0..3` XC srityje `0828` nurodyti `ST=2` (diskas), `SRC=i`, `DT=1`, `DST=9C+i`, įvykdyti `XC 0828` ir prašyti `Kanalo pabaiga` (gavėjas – CH3).
3. Jei užklausa `KATALOGAS`:
   1. surinkti visų netuščių įrašų vardus;
   2. atlaisvinti `Failo atsakymas` su vardų sąrašu (gavėjas – siuntėjas);
   3. eiti į 1.
4. Kataloge ieškoti įrašo su prašomu vardu. Jei jo nėra, atlaisvinti `Failo atsakymas` su būsena „nerastas“ (gavėjas – siuntėjas) ir eiti į 1.
5. Iš įrašo paimti pirmo bloko numerį `p`, blokų skaičių `n` ir ilgį baitais `l`. Jei `n > 16` (daugiau, nei yra buferio blokų), atlaisvinti `Failo atsakymas` su būsena „per didelis“ ir eiti į 1.
6. Prašyti `Supervizorinė atmintis`, `n` blokų.
7. Kiekvienam `i = 0..n-1` perkelti disko bloką `p+i` į gautą buferio bloką: `XC 0828` su `ST=2`, `SRC=p+i`, `DT=1`, `DST=buferis[i]`, tada prašyti `Kanalo pabaiga`.
8. Atlaisvinti `Failo atsakymas` su būsena „gerai“, buferio blokų sąrašu ir ilgiu `l` (gavėjas – siuntėjas). Buferio blokus atlaisvins gavėjas.
9. Eiti į 1.

### 5.6. Shell

Paskirtis – vartotojo komandų interpretatorius.

1. Prašyti `Įvesta eilutė`.
2. Eilutę suskaidyti į žodžius ir pagal pirmą žodį (didžiosiomis raidėmis):
   - `RUN <vardas>` – atlaisvinti `Užduoties užklausa` su `KURTI`, vardu, 16 nulinių parametrų žodžių ir tėvu „nėra“. Tai atitinka 1lab taisyklę, kad paleidžiant iš klaviatūros F blokas užpildomas nuliais.
   - `DIR`:
     1. atlaisvinti `Failo užklausa` su `KATALOGAS`;
     2. prašyti `Failo atsakymas`;
     3. atlaisvinti `Eilutė išvedimui` su vardų sąrašu.
   - `EXIT` – atlaisvinti `OS pabaiga`.
   - Kita – atlaisvinti `Eilutė išvedimui` su tekstu „Nežinoma komanda: …“.
3. Eiti į 1.

### 5.7. MainProc

Paskirtis – kurti ir naikinti `JobGovernor` procesus.

1. Prašyti `Užduoties užklausa`.
2. Jei elementas `KURTI`, sukurti procesą `JobGovernor <vardas>` (prioritetas 60) ir kaip pradinius duomenis perduoti jam elementą (vardą, parametrus, tėvą). Eiti į 1.
3. Jei elementas `BAIGTA`, sunaikinti nurodytą `JobGovernor`. Kartu su juo sunaikinamas ir jo vaikas – VM procesas, jei jis dar yra. Eiti į 1.

### 5.8. JobGovernor

Paskirtis – užkrauti vieną vartotojo programą, sukurti jai VM ir aptarnauti visus jos kreipinius į OS (SI) bei klaidas (PI).

Pradiniai duomenys: programos vardas, 16 parametrų žodžių ir tėvinis `JobGovernor` (arba „nėra“).

```mermaid
flowchart TD
    A["1. Failo užklausa SKAITYTI"] --> B{"rastas?"}
    B -- ne --> ERR["Pabaiga(1) su pranešimu"]
    B -- taip --> C["3. Tikrinti programą, atlaisvinti buferį"]
    C -- klaida --> ERR
    C -- gerai --> D["4. Prašyti 17 vartotojo atminties blokų"]
    D -- nepakanka --> ERR
    D -- gauta --> E["5. Užpildyti puslapių lentelę ir VM atmintį"]
    E --> F["6. Sukurti VirtualMachine"]
    F --> G["7. Prašyti Pertraukimas JG"]
    G --> H["8. Stabdyti VM"]
    H --> I{"9. PI / SI?"}
    I -- "PI≠0" --> ERR
    I -- "HALT" --> OK["Pabaiga(0)"]
    I -- "GN / PN / PD / RN" --> J["aptarnauti"]
    J -- "PD be $" --> ERR
    J --> K["10. TI := kvantas, aktyvuoti VM"]
    K --> G
```

**Užkrovimas**

1. Atlaisvinti `Failo užklausa` su `SKAITYTI <vardas>`, tada prašyti `Failo atsakymas`.
2. Jei failas nerastas arba per didelis, išvesti pranešimą „Programa X nerasta diske“ (arba „per didelė“) ir pereiti į **Pabaiga(1)**.
3. Iš buferio blokų paimti `l` baitų teksto ir atlaisvinti buferio blokus (`Supervizorinė atmintis`). Tada patikrinti programą pagal 1lab 3.6 skyrių. Programa atmetama, jei:
   - eilutė neatpažinta;
   - `DW` skaičius neteisingas;
   - `DB` tekstas ilgesnis nei 4 simboliai;
   - duomenų daugiau nei 128 žodžiai arba komandų daugiau nei 112;
   - nėra `HALT`.

   Klaidos atveju išvesti pranešimą „Programa X nepaleista: <priežastis>“ ir pereiti į **Pabaiga(1)**.
4. Prašyti `Vartotojo atmintis`, 17 blokų. Jei atsakymas „nepakanka“, išvesti „Nepakanka atminties programai X“ ir pereiti į **Pabaiga(1)**.
5. Paruošti VM atmintį:
   1. gautus blokus išvalyti;
   2. lentelės bloko `i`-tajame žodyje įrašyti `i`-tojo puslapio bloko numerį;
   3. duomenis įrašyti nuo VM adreso `00`, komandas – nuo `80`, 16 parametrų žodžių – į F bloką (`F0–FF`).

   Rašoma realiais adresais `RA = 16*[16*lentelė + x1] + x2`.
6. Sukurti procesą `VirtualMachine <vardas>` (prioritetas 10) su pradine CPU būsena:
   - `R = 0`, `IC = 80`, `C = 0`, `TI = 10`;
   - `PTR = a0 a1 a2 a3`, kur `a0` – kodo blokų skaičius, `a1 = 10h`, `a2 a3` – lentelės bloko numeris.

**Pertraukimų aptarnavimas**

7. Prašyti `Pertraukimas JG` (gavėjas – šis procesas).
8. Stabdyti VM procesą. Jis tampa `READYS` ir nebegaus procesoriaus, kol `JobGovernor` aptarnauja jo kreipinį.
9. Pagal elemento turinį:
   - **PI ≠ 0** – išvesti „X: klaida – <PI tekstas>“ (neleistinas adresas, nežinomas operacijos kodas, dalyba iš nulio, perpildymas, privilegijuota komanda) ir pereiti į **Pabaiga(1)**.
   - Kitais atvejais iš VM atminties adresu `IC-1` (per puslapių lentelę) perskaityti komandą ir iš jos paimti adresą `xy`. Toliau pagal SI:
     - **SI = 1 (GN xy)**
       1. Prašyti `Įvesta eilutė`.
       2. Jei tekstas nėra sveikasis skaičius arba netelpa į 4 baitus, išvesti „Įveskite sveikąjį skaičių“ ir vėl prašyti `Įvesta eilutė`.
       3. Skaičių įrašyti į `[xy]`.
     - **SI = 2 (PN xy)** – atlaisvinti `Eilutė išvedimui` su `[xy]` dešimtainiu pavidalu ir naujos eilutės simboliu, prašant patvirtinimo. Tada prašyti `Eilutė išvesta`.
     - **SI = 3 (PD xy)**
       1. Skaityti simbolius nuo `xy` iki `$`.
       2. Jei `$` nerandamas iki `FF`, tai klaida „neleistinas adresas“ – pereiti į **Pabaiga(1)**.
       3. Kitu atveju išvesti tekstą kaip PN.
     - **SI = 4 (RN xy)**
       1. Perskaityti failo vardą `[xy]` ir savo F bloką (`F0–FF`).
       2. Atlaisvinti `Užduoties užklausa` su `KURTI`, tuo vardu, F bloko kopija ir tėvu – šiuo procesu.
       3. Prašyti `Vaiko pabaiga` (gavėjas – šis procesas).
       4. Gautą rezultatą įrašyti į VM registrą `R`: 0 – pavyko, 1 – nepavyko.
     - **SI = 5 (HALT)** – pereiti į **Pabaiga(0)**.
10. VM deskriptoriuje nustatyti `TI = 10`, aktyvuoti VM procesą ir eiti į 7.

**Pabaiga(rezultatas)**

- Sunaikinti VM procesą, jei jis sukurtas.
- Atlaisvinti 17 vartotojo atminties blokų, jei jie gauti.
- Jei tėvas yra, atlaisvinti `Vaiko pabaiga` su rezultatu (gavėjas – tėvas).
- Atlaisvinti `Užduoties užklausa` su `BAIGTA` ir šiuo procesu.
- Prašyti `Naikinimo laukimas`. Šio resurso niekas neatlaisvina, todėl procesas lieka užsiblokavęs, kol jį sunaikina `MainProc`.

### 5.9. VirtualMachine

Paskirtis – vykdyti vartotojo programą RM procesoriumi vartotojo režimu. Tai vienintelis procesas, kuris dalį laiko dirba vartotojo režimu.

1. VM registrus `R`, `IC`, `C`, `PTR`, `TI` iš deskriptoriaus įrašyti į sisteminę sritį `0800–0804` ir įvykdyti `IRET`. Procesorius pereina į vartotojo režimą (`MODE = 0`) ir vykdo VM komandas, kol įvyksta pertraukimas.
2. Įvykus pertraukimui, procesorius pats įrašo registrus į `0800–0804`, nustato `MODE = 1` ir `IC = 0810`. Čia prasideda OS pertraukimų apdorojimo kodas, kuris:
   1. nukopijuoja `0800–0804` į VM deskriptorių;
   2. įvykdo `RI 0805`, kad gautų PI, SI, IOI (registrai išvalomi).
3. Atlaisvinti `Pertraukimas` su VM, PI, SI, IOI ir TI. Kadangi `Interrupt` prioritetas didesnis, VM čia netenka procesoriaus.
4. Eiti į 1.

VM pati nežino, kad buvo sustabdyta: kai `JobGovernor` ją aktyvuoja, ji tiesiog tęsia nuo 4 žingsnio.

### 5.10. Interrupt

Paskirtis – nustatyti, kas įvyko, ir pranešti tam, kam tai rūpi.

1. Prašyti `Pertraukimas`.
2. Jei `IOI ≠ 0`, jį išskaidyti į bitus (1 – CH1, 2 – CH2, 4 – CH3). Kiekvienam baigusiam kanalui atlaisvinti `Kanalo pabaiga` (gavėjas – tą kanalą valdantis procesas).
3. Jei `PI ≠ 0` arba `SI ≠ 0`:
   1. surasti VM tėvą `JobGovernor`;
   2. atlaisvinti `Pertraukimas JG` su PI ir SI (gavėjas – tas `JobGovernor`);
   3. eiti į 1.
4. Jei `TI = 0` (baigėsi kvantas), VM deskriptoriuje nustatyti `TI = 10`. VM jau yra `READY` sąrašo gale tarp kitų VM, todėl procesorių gaus kita VM – taip veikia laiko kvantų skirstymas (round robin).
5. Eiti į 1.

Taimerio ir IOI pertraukimų `JobGovernor` negauna, nes jie su konkrečia programa nesusiję.

### 5.11. Idle

Paskirtis – užimti procesorių, kai visi kiti procesai užsiblokavę, ir pastebėti kanalų darbo pabaigą.

1. Įvykdyti `RI 0805`.
2. Jei `IOI ≠ 0`, kiekvienam baigusiam kanalui atlaisvinti `Kanalo pabaiga` (kaip `Interrupt` 2 žingsnyje).
3. Eiti į 1.

Kodėl to reikia? Pertraukimai tikrinami tik vartotojo režimu (1lab, 2.2 skyrius). Jei jokia VM nevykdoma, IOI liktų nepastebėtas. Tada `Idle` tikrina kanalus pats, komanda `RI`. Kai `Idle` dirba, kitus procesus paruošti gali tik du įvykiai:

- kanalo pabaiga – ją pastebi pats `Idle`;
- klaviatūros įvestis – modelis atlaisvina `Klaviatūros įvestis`, ir planuotojas `Idle` išstumia.

---

## 6. Vartotojo užduoties kelias sistemoje

### 6.1. Užduoties būsenos

1. **Failas diske.** Programos tekstas įrašytas modelio (žr. 8 skyrių).
2. **Komanda.** Vartotojas surenka `RUN SKAI`. Eilutė per CH1 patenka į klaviatūros buferį, `ReadLine` iš jos padaro `Įvesta eilutė`, o `Shell` – `Užduoties užklausa`.
3. **Užduotis – resursas.**
   - `MainProc` sukuria `JobGovernor`.
   - `JobGovernor` per `FileSystem` gauna failą supervizorinėje atmintyje (CH3).
   - `JobGovernor` patikrina failą, gauna 17 vartotojo atminties blokų ir perkelia programą į VM atmintį.
4. **Užduotis – procesas.** `JobGovernor` sukuria `VirtualMachine`, kuri vykdo programą. Įvedimas ir išvedimas vyksta per `JobGovernor`, `ReadLine` ir `PrintLine`.
5. **Pabaiga.**
   - Įvykus `HALT` arba klaidai, `JobGovernor` sunaikina VM ir atlaisvina atmintį.
   - Jei programą paleido kita programa, `JobGovernor` praneša tėvui rezultatą.
   - Pabaigoje `MainProc` sunaikina `JobGovernor`.

Rezultatai pateikiami ekrane. Ten išvedama programos išvestis (PN, PD) ir OS pranešimai apie klaidas.

### 6.2. Resursų ir procesų sąveika

```mermaid
graph LR
    KB(["klaviatūra"]) -. Klaviatūros įvestis .-> RL[ReadLine]
    RL -- Įvesta eilutė --> SH[Shell]
    RL -- Įvesta eilutė --> JG[JobGovernor]
    SH -- Užduoties užklausa --> MP[MainProc]
    JG -- "Užduoties užklausa (RN, BAIGTA)" --> MP
    MP -. kuria / naikina .-> JG
    JG -. kuria / naikina .-> VM[VirtualMachine]
    SH -- Failo užklausa --> FS[FileSystem]
    JG -- Failo užklausa --> FS
    FS -- Failo atsakymas --> JG
    FS -- Failo atsakymas --> SH
    VM -- Pertraukimas --> INT[Interrupt]
    INT -- Pertraukimas JG --> JG
    INT -- Kanalo pabaiga --> RL
    INT -- Kanalo pabaiga --> PL
    INT -- Kanalo pabaiga --> FS
    SH -- Eilutė išvedimui --> PL[PrintLine]
    JG -- Eilutė išvedimui --> PL
    PL -- Eilutė išvesta --> JG
    JG -- Vaiko pabaiga --> JG
    SH -- OS pabaiga --> SS[StartStop]
```

### 6.3. Pavyzdys: `RUN SKAI` (įvedus 6 ir 7)

| Žingsnis | Kas vyksta |
|---|---|
| 1 | Vartotojas surenka `RUN SKAI`. Modelis atlaisvina `Klaviatūros įvestis`. |
| 2 | `ReadLine` paleidžia CH1, gauna `Kanalo pabaiga` ir atlaisvina `Įvesta eilutė` = „RUN SKAI“. Jokio `JobGovernor` nėra, todėl eilutė tenka `Shell`. |
| 3 | `Shell` atlaisvina `Užduoties užklausa` (KURTI, SKAI, nuliai, tėvas „nėra“). `MainProc` sukuria `JobGovernor SKAI`. |
| 4 | `JobGovernor SKAI` → `Failo užklausa`. `FileSystem` per CH3 nuskaito katalogą, gauna 3 blokus supervizorinės atminties (SKAI užima 3 disko blokus, 130 baitų) ir nuskaito failą. `JobGovernor` gauna `Failo atsakymas`. |
| 5 | `JobGovernor` patikrina programą (7 duomenų žodžiai, 14 komandų), atlaisvina buferį ir gauna 17 atsitiktinių vartotojo atminties blokų. Tada užpildo lentelę ir VM atmintį ir sukuria `VirtualMachine SKAI`. |
| 6 | VM vykdo `GNF0`, įvyksta SI = 1. `Interrupt` → `Pertraukimas JG`. `JobGovernor` sustabdo VM ir prašo `Įvesta eilutė`. |
| 7 | Vartotojas surenka `6`. `ReadLine` → `Įvesta eilutė`. Jos laukia `JobGovernor SKAI`, todėl eilutė tenka jam (ne `Shell`). `JobGovernor` įrašo 6 į `F0` ir aktyvuoja VM. Su `GNF1` ir 7 viskas vyksta taip pat. |
| 8 | VM vykdo `LRF0`, `ADF1`, `SR06`, tada `PD00` (SI = 3). `JobGovernor` → `Eilutė išvedimui` „Suma: “ ir laukia `Eilutė išvesta`. Toliau `PN06` → „13“. Ekrane: `Suma: 13`. Taip pat išvedama `Sandauga: 42`. |
| 9 | Taimerio pertraukimų šiame pavyzdyje nebūna: tarp dviejų SI pertraukimų įvykdomos daugiausia 4 komandos, o po kiekvieno SI `JobGovernor` vėl nustato `TI = 10`. Jie įvyktų programoje su ilgesniu ciklu (pvz. `FAKT`). |
| 10 | `RN05` (SI = 4): `JobGovernor SKAI` perskaito `[05]` = „MAXI“ ir F bloką (F0 = 6, F1 = 7). Tada atlaisvina `Užduoties užklausa` (KURTI, MAXI, F blokas, tėvas – JG SKAI) ir laukia `Vaiko pabaiga`. |
| 11 | `MainProc` sukuria `JobGovernor MAXI`, kuris užkrauna MAXI (kaip 4–5 žingsniuose). Jo F bloke yra 6 ir 7. MAXI išveda `Didesnis: 7` ir įvykdo `HALT`. |
| 12 | `JobGovernor MAXI` sunaikina savo VM ir atlaisvina 17 blokų. Tada atlaisvina `Vaiko pabaiga` (0) tėvui ir `Užduoties užklausa` (BAIGTA), o `MainProc` jį sunaikina. |
| 13 | `JobGovernor SKAI` gauna `Vaiko pabaiga`, įrašo `R = 0` ir aktyvuoja VM. VM vykdo `HALT` → **Pabaiga(0)** → `MainProc` sunaikina `JobGovernor SKAI`. |

Ekrane bus:

```
Suma: 13
Sandauga: 42
Didesnis: 7
```

---

## 7. OS ir RM įrenginių sąveika

### 7.1. Supervizorinės atminties išdėstymas

| Adresai | Blokai | Paskirtis |
|---|---|---|
| `0800–0804` | 80 | pertraukimo metu išsaugoti R, IC, C, PTR, TI (nustato RM, 1lab) |
| `0805–0807` | 80 | `RI` rezultatas: PI, SI, IOI |
| `0810–081F` | 81 | pertraukimų apdorojimo programos pradžia (1lab); iš čia peršokama į OS programą |
| `0820–082B` | 82 | `XC` parametrų sritys: `0820` – ReadLine, `0824` – PrintLine, `0828` – FileSystem |
| `0830–097F` | 83–97 | OS lentelės: procesų ir resursų deskriptoriai, sąrašai |
| `0980–098F` | 98 | klaviatūros buferis (CH1 → ReadLine) |
| `0990–099F` | 99 | ekrano buferis (PrintLine → CH2) |
| `09C0–09FF` | 9C–9F | disko katalogo kopija (FileSystem) |
| `0A00–0AFF` | A0–AF | resursas `Supervizorinė atmintis` – failų buferiai |
| `0B00–0BFF` | B0–BF | OS programa: branduolys (primityvai, planuotojas, paskirstytojai) ir sisteminių procesų programos |

Kiekvienas kanalą valdantis procesas turi savo XC sritį ir savo buferį, todėl jie vienas kitam netrukdo (žr. 10 skyrių).

### 7.2. Klaviatūra (CH1)

- Vartotojas surenka eilutę (iki 64 simbolių) ir paspaudžia Enter. Eilutė patenka į klaviatūros įrenginio buferį, o modelis atlaisvina `Klaviatūros įvestis`.
- Tai vienintelis resursas, kurį atlaisvina ne OS procesas. Jis atstoja klaviatūros pertraukimą, kurio mūsų RM neturi (IOI praneša tik apie kanalo darbo pabaigą).
- `ReadLine` paleidžia CH1 (`ST=3, DT=1, DST=98`). Kanalas perkelia eilutę į bloką 98, baigęs nustato `IOI = 1`.

### 7.3. Ekranas (CH2)

`PrintLine` įrašo tekstą į bloką 99 ir paleidžia CH2 (`ST=1, SRC=99, DT=4`). Kanalas išveda simbolius iki nulinio baito arba bloko pabaigos, baigęs nustato `IOI = 2`.

### 7.4. Kietasis diskas (CH3)

`FileSystem` paleidžia CH3 (`ST=2, SRC=disko blokas, DT=1, DST=atminties blokas`). Vienu paleidimu perkeliamas vienas blokas, o baigus nustatomas `IOI = 4`.

### 7.5. Kanalo pabaigos pastebėjimas

Kanalas dirba lygiagrečiai su procesoriumi. Kol procesas laukia `Kanalo pabaiga`, procesorius atitenka kitiems procesams, dažniausiai VM. IOI pastebimas vienu iš dviejų būdų:

- jei vykdoma VM – vartotojo režimo pertraukimu (`VirtualMachine` → `Pertraukimas` → `Interrupt`);
- jei VM nevykdoma – komanda `RI`, kurią vykdo `Idle`.

Abiem atvejais RM pati sudeda kelių kanalų IOI reikšmes, o OS jas išskaido bitais.

### 7.6. Taimeris

Kvantą (`TI = 10`) VM deskriptoriuje nustato `JobGovernor`, kai sukuria VM ir kai aptarnauja jos kreipinį, ir `Interrupt`, kai kvantas baigiasi. Po IOI pertraukimo VM tęsia su likusiu kvantu. `IRET` reikšmę iš `0804` įrašo į registrą `TI`. Kai `TI = 0`, įvyksta pertraukimas, o planuotojas procesorių atiduoda kitai pasiruošusiai VM.

### 7.7. Puslapiavimas

- Kai vykdoma VM, adresus verčia RM aparatūra pagal `PTR`.
- Kai `JobGovernor` skaito ar rašo VM atmintį (GN, PN, PD, RN, užkrovimas), jis tą pačią formulę taiko programiškai.

---

## 8. Failų sistema

### 8.1. Disko struktūra

Diskas turi 256 blokus po 16 žodžių (64 baitai).

| Blokai | Turinys |
|---|---|
| 0–3 | katalogas: 16 įrašų po 4 žodžius |
| 4–FF | failų turinys |

Katalogo įrašą sudaro 4 žodžiai:

| Žodis | Turinys |
|---|---|
| 0 | failo vardas – 4 simboliai, papildyti tarpais. Tuščią įrašą žymi nuliai |
| 1 | pirmo bloko numeris |
| 2 | blokų skaičius |
| 3 | failo ilgis baitais (paskutinis blokas gali būti neužpildytas) |

Failą sudaro programos tekstas (1lab 3.6 formatas). Eilutės atskirtos simboliu LF. Rašydamas failą į diską, modelis pašalina komentarus ir tuščias eilutes, kad failas užimtų mažiau blokų.

### 8.2. Paskirstymas ir operacijos

- **Paskirstymas.** Failas užima blokus iš eilės, todėl jam aprašyti pakanka pirmo bloko ir blokų skaičiaus. Fragmentacijos problemos nėra, nes failus įrašo tik modelis, sistemos paleidimo metu, ir jie nekeičiami.
- **Ribos.** Vardų erdvė plokščia (be katalogų medžio). Failų gali būti iki 16, nes tiek įrašų telpa kataloge.
- **Operacijos.** Visas jas atlieka tik `FileSystem`:
  - `KATALOGAS` – grąžina visų failų vardus (komanda `DIR`);
  - `SKAITYTI vardas` – suranda įrašą ir nuskaito failą į supervizorinės atminties buferį.
- **Katalogas skaitomas per naują kiekvienai užklausai.** Tai kainuoja 4 bloko perdavimus, tačiau taip OS visada mato tikrą disko turinį, net jei modelis įrašytų naują failą sistemai jau veikiant.
- **Rašymo nėra.** Užduotyje nurodyta, kad programos į diską patenka modelio priemonėmis, todėl OS failų nerašo ir netrina.

---

## 9. Užduoties reikalavimų atitikimas

| Reikalavimas | Kur projekte |
|---|---|
| Kokie procesai, kas juos kuria, paskirtis, veikimas | 5.1 lentelė ir 5.2–5.11 |
| Kokius resursus procesai kuria ir kokių laukia | 4.1 lentelė ir procesų žingsniai 5 skyriuje |
| Kaip ir kada OS sąveikauja su įrenginiais | 7 skyrius ir procesai `ReadLine`, `PrintLine`, `FileSystem`, `Interrupt`, `Idle` |
| Kaip programa patenka į sistemą, vykdoma, pateikiami rezultatai | 6 skyrius |
| Failų sistema | 8 skyrius ir procesas `FileSystem` |
| Swapping'as | variante nėra; atminties trūkumas – 4.2 |
| Interaktyvumas (RUN) ir programų paleidimas iš programos (RN) su parametrais | `Shell`, `JobGovernor` SI = 4, 6.3 žingsniai 10–13 |
| Puslapių transliacija, nenuoseklūs puslapiai | 4.2, `JobGovernor` 5 žingsnis, 7.7 |
| Taimeris | 5.10 ir 7.6 |

---

## 10. Pakeitimai, palyginus su 1lab ir 2lab

1. **RN grąžina rezultatą po vaiko pabaigos.** Tėvo programa laukia, kol baigsis vaiko programa, kaip ir 2lab realizacijoje. `R = 0`, jei vaikas baigė `HALT`. `R = 1`, jei jo nepavyko paleisti (nėra failo, klaida programoje, nepakanka atminties) arba jis baigė darbą su klaida (PI). 1lab projekte nebuvo pasakyta, kada R nustatomas, o 2lab realizacijoje `R = 0` nustatomas iš karto, kai vaikas užkraunamas.
2. **Kiekvienas kanalą valdantis procesas turi savo XC sritį** (`0820`, `0824`, `0828`) vietoje vienos 2lab srities `0808`. 2lab OS buvo viena nuosekli programa ir kanalus naudojo po vieną, o čia trys procesai gali kanalus paleisti vienu metu. Klaviatūros, ekrano ir katalogo buferių adresai lieka tie patys kaip 2lab.
3. **Taimerio ir IOI pertraukimus aptarnauja `Interrupt`, ne `JobGovernor`**, nes jie nesusiję su konkrečios programos kreipiniu į OS.
4. **Atminties trūkumas neblokuoja** (4.2). Taip išvengiama aklavietės RN grandinėse.
5. **Klaviatūros įvykį atlaisvina modelis** (7.2), nes RM neturi klaviatūros pertraukimo.
6. **Katalogo įraše yra ketvirtas žodis – failo ilgis baitais** (8.1). 1lab projekte buvo tik vardas, pirmas blokas ir dydis blokais. Ilgis reikalingas, nes paskutinis failo blokas gali būti neužpildytas. 2lab realizacijoje jis jau naudojamas.
7. **Kol programa laukia skaičiaus (GN), įvesta eilutė visada atiduodama jai** (4.5), kaip nustatyta 1lab 4 skyriuje. 2lab realizacijoje komanda `RUN` buvo atpažįstama ir tokiu metu.
8. **Failų buferiams skirta 16 blokų (`A0–AF`).** 2lab realizacijoje failas buvo skaitomas nuo bloko `A0` be ribos. HLP/ALP naudoti negalima, todėl OS programa yra mašininio kodo programa ir jai reikia vietos supervizorinėje atmintyje (`B0–BF`). Dėl to failas gali užimti iki 16 blokų.

---

## 11. Kaip projektą būtų galima keisti

- **Nauja Shell komanda** (pvz., `PS` – procesų sąrašas, arba `KILL <vardas>`). Pakanka papildyti `Shell` 2 žingsnį. `KILL` atlaisvintų `Užduoties užklausa` su `BAIGTA` ir nurodytu `JobGovernor`. Jei to `JobGovernor` laukia tėvas, `MainProc` turėtų dar atlaisvinti `Vaiko pabaiga` (1) tėvui.
- **Swapping'as.**
  1. Pridėti procesą `Swapper` ir resursą `Disko vieta`.
  2. Kai `Vartotojo atmintis` paskirstytojas neturi 17 blokų, jis siunčia `Swapper` užklausą.
  3. `Swapper` sustabdo ilgiausiai laukiančią VM (pvz., tėvą, laukiantį `Vaiko pabaiga`), per CH3 įrašo jos 16 puslapių į diską ir atlaisvina blokus.
  4. Prieš aktyvuojant tokią VM, jos puslapius reikia sugrąžinti.
- **Failų rašymas.** `FileSystem` gautų užklausą `RAŠYTI`, katalogas būtų papildomas, o laisvi disko blokai taptų resursu `Disko blokai`. CH3 jau veikia abiem kryptimis (1lab 2.5).
- **Kitas planavimas.** Užtenka pakeisti planuotojo 2 žingsnį, pavyzdžiui, mažinti VM prioritetą kiekvieną kartą, kai ji išnaudoja kvantą.
