# Operacinės sistemos modelis

Martynas Masionis, Artūras Kovtun

Paleidimas: `python3 main.py` (Python 3, papildomų bibliotekų nereikia).

Realizuotas 3 laboratorinio darbo projektas (`3lab/OS_projektas.md`).

## Failai

- `memory.py`, `cpu.py`, `devices.py` – RM aparatūra iš 2lab (nepakeista)
- `kernel.py` – branduolys: proceso ir resurso deskriptoriai, procesų ir resursų primityvai, planuotojas, paskirstytojai (projekto 2–3 skyriai)
- `processes.py` – OS resursų sąrašas ir visų procesų programos: StartStop, Interrupt, ReadLine, PrintLine, FileSystem, Shell, MainProc, Idle, JobGovernor, VirtualMachine (projekto 4–5 skyriai)
- `machine.py` – reali mašina: atmintis, procesorius, kanalai, diskas, branduolys
- `main.py` – komandinės eilutės sąsaja
- `programos/` – programų paketas, kurį modelis įrašo į diską

## Kaip modeliuojami procesai

Kiekvieno OS proceso programa yra Python generatorius (ne gija ir ne procesas).
Kiekvienas `yield` yra kreipinys į branduolio primityvą, pvz. `yield request('Įvesta eilutė')`.
Vienas modelio žingsnis:

- jei vykdomas procesas yra VM vartotojo režimu – RM procesorius įvykdo vieną VM komandą;
- kitu atveju einamojo proceso programa vykdoma iki kito kreipinio į primityvą, primityvas įvykdomas, o jo pabaigoje kviečiamas planuotojas.

Kiekvienas žingsnis išvedamas ekrane, todėl matyti visi kreipiniai į primityvus ir procesoriaus perjungimai.

## Naudojimas

- `RUN SKAI`, `DIR`, `EXIT`, skaičiai programai – eilutės klaviatūrai. Kelias eilutes galima atskirti `;`.
- tuščia eilutė – vienas žingsnis, `.s 20` – 20 žingsnių (rodomos ir VM komandos)
- `.r` – vykdyti, kol OS neturi darbo (laukia įvedimo)
- `.p` – procesai, `.res` – resursai, `.m 98` – RM atminties blokas, `.v` – rodyti VM komandas vykdant `.r`

## Demonstracijos

| Ką rodo | Įvestis |
|---|---|
| Multiprogramiškumas, taimeris (round robin tarp VM) | `RUN CIKL;RUN CIKL`, `.r` – skaičiai išvedami pakaitomis |
| Programa laukia įvedimo, kitos tuo metu dirba | `RUN CIKL;RUN SKAI;RUN CIKL`, `.r`, `.p`, tada `3`, `.r`, `4`, `.r` |
| RN su parametrais, laukimas vaiko pabaigos | `RUN SKAI`, `.r`, `6`, `.r`, `7`, `.r` |
| Atminties trūkumas (swapping'o nėra) | `RUN REKU`, `.r` – 7 VM telpa, 8-ajai pranešama „Nepakanka atminties“, tėvas gauna R=1 |
| Failų sistema | `DIR`, `RUN NERA` |
| Klaidos (PI) | `RUN FAKT` ir `13` – perpildymas; `RUN KALK`, `5`, `4`, `0` – dalyba iš nulio |
| Netinkama įvestis GN metu | `RUN ZENK`, `abc` |

## Pakeitimai, palyginus su projektu

1. **OS procesų programos parašytos Python kalba**, o ne RM mašininiu kodu supervizorinėje atmintyje. Jos vis tiek dirba su RM per tas pačias sritis: `XC` parametrai `0820/0824/0828`, `RI` rezultatas `0805`, išsaugoti VM registrai `0800–0804`, buferiai `98`, `99`, `9C–9F`, `A0–AF`.
2. **Kanalas perduoda bloką iš karto** (kaip 2lab) ir nustato IOI. OS kanalo pabaigą vis tiek pastebi taip, kaip aprašyta projekte: per VM pertraukimą (`Interrupt`) arba `RI` (`Idle`).
3. **Klaviatūros įvestis, įvesta VM dirbant vartotojo režimu**, planuotojo nekviečia: `ReadLine` tampa pasiruošęs ir gauna procesorių po artimiausio VM pertraukimo (ne vėliau kaip po kvanto). Kai dirba sisteminis procesas arba `Idle`, planuotojas kviečiamas iš karto.
4. **Ekranui tekstas siunčiamas UTF-8 koduote**, kad būtų rodomos lietuviškos raidės.
