# MOLO 9 – Specifiche per disegnare i fondali

Questa scheda serve a chi disegna il fondale del livello (tu, un artista, o un'IA da convertire).
Se rispetti tutte le regole del punto 1, il file entra nel gioco così com'è.
Se non le rispetti, si può comunque convertire, ma qualcosa cambierà (colori, dettagli).

File di supporto in questa cartella:
- `modello_livello_2560x224.png` – il livello a grandezza reale con griglia 8×8, zone e ondate: usalo come livello di riferimento sotto il disegno.
- `guida_schermata.png` – una schermata ingrandita 3× con l'eroe in scala ai due bordi della zona camminabile.
- `colori_megadrive.png` – tutti i 512 colori che il Mega Drive può mostrare.

---

## 1. Regole rigide (limiti dell'hardware)

### Dimensioni
| Cosa | Misura |
|---|---|
| Schermo | 320 × 224 pixel |
| Livello (piano davanti, "piano A") | **2560 × 224 pixel** = 320 × 28 tile |
| Cielo / sfondo lontano ("piano B") | **512 × 224 pixel**, deve ripetersi senza giunture a destra/sinistra |
| Tile | 8 × 8 pixel: tutto è fatto di quadratini 8×8 allineati alla griglia che parte da (0,0) |

Si disegna a **1 pixel = 1 pixel**: niente immagini grandi da rimpicciolire, niente sfocature, niente antialiasing automatico.

### Colori
- Il Mega Drive ha 9 bit di colore: ogni canale R, G, B ha **solo 8 livelli**: `0, 36, 72, 108, 144, 180, 216, 252`.
  Qualsiasi altro valore verrà arrotondato al più vicino.
- Il fondale ha **2 palette da 16 voci**: la voce 0 di ogni palette è "trasparente", quindi **15 colori utili per palette, 30 in tutto**.
  Le altre 2 palette della console sono degli sprite (eroe e nemici) e non si toccano.
- **Ogni tile 8×8 usa una sola palette**: in un quadratino 8×8 possono stare al massimo 15 colori, tutti della stessa palette.
  Esempio: palette 0 = mattoni, legno, luci calde, grigi; palette 1 = cielo, blu, neon, metalli freddi.
  Un tile che mescola un mattone (palette 0) e un neon blu (palette 1) **non è possibile**: il confine tra le due zone deve cadere sulla griglia 8×8.
- Il cielo (piano B) usa una di quelle stesse due palette (oggi la palette 1).
- Niente trasparenze parziali, niente sfumature morbide: solo colori pieni. Per i passaggi graduali si usano fasce di colore e, poco, il retino (dithering).

### Quanti tile diversi
La memoria video è piccola. Il gioco carica i tile mentre scorri, ma:
- in **qualunque tratto largo 336 pixel** (42 colonne di tile) ci possono essere al massimo **~650 tile diversi** tra loro;
- un tile identico a un altro, anche **specchiato orizzontalmente**, non costa nulla;
- il cielo (512×224) deve stare sotto **~250 tile diversi** in tutto.

In pratica: zone a tinta unita, mattoni, assi, lastre e motivi che si ripetono ogni 8/16/32/64 pixel costano pochissimo; rumore casuale, gradienti ovunque e retino sparso dappertutto fanno esplodere il conto.
Se il conto sfora, lo strumento di conversione fonde i tile più rari con i più simili e compaiono difetti: meglio progettare pensando alla ripetizione.

### Formato del file consegnato (ideale)
- PNG **indicizzato a 8 bit**, 2560 × 224.
- Indici **0–15 = palette 0**, **16–31 = palette 1**. Indice 0 = trasparente (si vede il cielo del piano B).
- Colori della palette esattamente sui livelli 0/36/72/.../252.
- Cielo: PNG indicizzato 512 × 224 con la sola palette del cielo.

Formato accettato comunque: PNG a colori normale (RGB). Lo converto io, ma la scelta delle palette e dei tile la farà il programma, non l'artista.

---

## 2. Composizione della scena (vale per questo gioco)

Guardando la schermata dall'alto in basso:

| Righe (pixel) | Cosa c'è |
|---|---|
| 0–23 | **Coperte dall'HUD** (barre di energia, punteggio). Solo cielo o cime dei tetti: niente di importante. |
| 24–127 | **Facciate degli edifici**, viste di fronte: porte, vetrine, finestre, insegne, tubi, scale antincendio. |
| 128 | **Base dei muri** (linea dove il muro tocca il marciapiede). |
| 132–216 | **Zona dei piedi**: dove camminano i personaggi. Marciapiede, strada, pavimento del molo. |
| 216–223 | Bordo inferiore: continua il pavimento. |

### Scala
- I personaggi sono alti **~88–92 pixel** (testa ai piedi). L'eroe è largo ~30 px.
- Una porta è alta circa **100–110 px**, una finestra 20–30 px, un marciapiede ~40 px di profondità, un cordolo 6 px.
- Le facciate sono viste **frontalmente** (nessuna prospettiva sui muri).
- Il pavimento è visto **leggermente dall'alto**: le linee orizzontali si allargano scendendo, le fughe verticali convergono verso un punto sopra lo schermo (centro schermo, ~400 px più in alto).
- Davanti ai personaggi non deve esserci nulla di disegnato nel piano A (ciò che è disegnato sta sempre *dietro* gli sprite). Colonne o oggetti in primo piano si possono fare, ma vanno segnati a parte: chiedimelo.

### Struttura del livello 1 ("Il porto", 2560 px)
| Pixel | Zona | Cosa serve |
|---|---|---|
| 0–1023 | Strada del porto | Bar, negozi, magazzini; marciapiede + strada |
| 1024–1791 | Deposito container | Container impilati, cancello all'ingresso (x=1024); piazzale |
| 1792–2559 | Molo | Ringhiera, mare, lampioni, bitte; assi di legno. Qui c'è il boss |

Le ondate di nemici bloccano la telecamera a x = 0, 480, 960, 1480, 2240: in quei punti lo schermo resta fermo a lungo, quindi sono i posti migliori per i dettagli più belli.

Cambi di zona: alle x = 1024 e 1792 serve un elemento di passaggio (cancello, muro, varco).

---

## 3. Stile (per avvicinarsi alla qualità dei grandi picchiaduro 16-bit)

1. **Rampe di colore con cambio di tinta**: ogni materiale ha 4–6 toni; quelli scuri tendono al blu/viola, quelli chiari al giallo/caldo. Mai solo "più scuro/più chiaro" dello stesso colore.
2. **Contorni scuri da 1 px** sulle forme principali (non neri puri: il tono più scuro della rampa).
3. **Luce da una direzione costante** (es. dall'alto a sinistra) più le luci locali: lampioni, vetrine, neon. Bordo chiaro di 1 px sui lati illuminati, ombra di 1 px sotto ogni sporgenza.
4. **Dettagli e usura**: mattoni scheggiati, macchie, manifesti strappati, graffiti, sacchi, casse, bidoni, tombini, crepe. Ogni 64–128 px qualcosa di interessante.
5. **Retino con moderazione**: solo nei passaggi tra due toni, a scacchiera regolare, mai sparso.
6. **Piani di profondità**: muro → oggetti appoggiati → marciapiede → cordolo → strada. Le ombre degli edifici e degli oggetti sul pavimento danno volume.
7. **Contrasto con i personaggi**: lo sfondo dev'essere più scuro e meno saturo degli sprite, specialmente nella zona dei piedi, così i lottatori si leggono bene.
8. **Pensare a moduli**: disegnare pezzi (finestra, tratto di muro, lampione) su griglia 8×8 e ripeterli/variarli, invece di 2560 px tutti diversi.

---

## 4. Consegna
Metti i file in `res/gfx/` come `level.png` (2560×224) e `sky.png` (512×224), oppure mandameli e li inserisco io.
Poi: `python3 tools/pack_level.py` e `./build.sh`. Lo script dice quanti tile servono per ogni tratto di schermo.
