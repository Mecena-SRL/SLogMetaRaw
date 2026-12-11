# ProRes RAW

Come Log MetaRaw legge un file Apple ProRes RAW (`aprn`) o ProRes RAW HQ (`aprh`) e cosa ne fanno i nodi. Codice:
`slogmetaraw/prores_raw.py`, test `tests/test_prores_raw.py`.

**Stato.** Il lettore è scritto sul formato documentato e provato su file sintetici costruiti con quella struttura.
Nessuna clip ProRes RAW vera è ancora passata dal lettore: servono una clip dell'iPhone 17 Pro e, se possibile, una
FX6 o FX30 da un registratore Atomos.

## Chi sviluppa il RAW

Resolve sviluppa il ProRes RAW prima di qualunque nodo, con il pannello *Camera Raw* (dalla 20.2; controlli completi
su macOS Sequoia 15.6.1 o successivo: ISO, bilanciamento, esposizione, *RAW to Log*). Un plugin OpenFX riceve
l'immagine già sviluppata, in virgola mobile, e non vede i dati del sensore. Per questo:

- la codifica che entra nel nodo è quella scelta in *RAW to Log*, non il profilo impostato sulla camera;
- il Data Level non si applica (niente code value interi da riscalare);
- bilanciamento ed esposizione as-shot sono già applicati da Resolve: il nodo li usa come riferimento e sposta da lì.

**Cosa assume il nodo.** Con *RAW to Log = Nessuno* lo sviluppo standard di Apple esce in **Rec.2020 lineare**
(luce di scena, nessun tone mapping, tutta la gamma dinamica). Il nodo assume questo. Se in Resolve scegli un log
(S-Log3, Apple Log, HLG…), dichiaralo in *Spazio colore › Ingresso*. Con la gestione colore di Resolve (RCM)
decide lo spazio che Resolve dichiara al nodo, come per ogni clip. Che Resolve esca proprio in Rec.2020 con
*Nessuno* è dedotto dallo sviluppo standard di Apple: va verificato in Resolve.

## Cosa si legge

Ogni fotogramma inizia con un'intestazione (`prrf`). Struttura dal decoder `prores_raw` di FFmpeg e da
`CVProResRawMetadata` di Apple:

| Campo | Uso |
|---|---|
| versione, vendor (`atm0` Atomos, `apl0` Apple, `peac` Panasonic) | registratore o encoder; `apl0` dà la marca Apple se il file non la scrive |
| larghezza, altezza, crop consigliato (sx/dx/alto/basso) | sensore e area utile; l'area utile diventa la dimensione del quadro |
| schema Bayer, livello del bianco (nero fisso a 256) | mostrati nello script |
| fattori di bilanciamento R e B, temperatura colore (K) | Kelvin as-shot del nodo; tint 0 (il formato non ha tinta) |
| matrice camera → XYZ D65, guadagno dopo la matrice | mostrati; il guadagno anche come EV (`log2`) |
| curva di linearizzazione, matrice di quantizzazione | propria o standard |
| byte oltre i campi noti | elementi `psim` (chiave e valore) come estensioni, se ci sono |

Bilanciamento e guadagno sono campionati lungo la clip come gli altri dati per fotogramma: una variazione compare in
*Varia durante la clip*. Marca e modello vengono dalle chiavi QuickTime (`com.apple.proapps.manufacturer`,
`com.apple.proapps.modelname`, `com.apple.quicktime.*`); ISO, shutter e diaframma solo se il file li scrive (per
esempio l'app Blackmagic Camera sull'iPhone). L'intestazione non ha l'ISO: senza chiavi il riferimento EI è 800.
Il profilo registrato dalla camera (Apple Log dal box `logs`, S-Log3 copiato da una clip Sony) resta come
*Profilo indicato dalla camera*.

## Nei plugin

- **Log MetaRaw**: un ProRes RAW è sempre una clip riconosciuta, anche senza marca né modello (nome
  *ProRes RAW · Atomos*): ingresso Rec.2020 lineare, Kelvin dall'intestazione, nessuna correzione del Data Level. Il
  campo *Colore* ricorda *RAW to Log = Nessuno in Resolve*.
- **Noise**: classe di codec `raw` (nessuna riduzione rumore in camera, il rumore parte mezzo stop prima); profilo
  della camera dal modello, curva lineare.
- **Creative**: *Ingresso › dalla clip* prende Rec.2020 lineare.
- **Stabilize / Motion Blur**: un file del registratore non ha il giroscopio; MecenaClipDB lo collega alla clip
  interna per timecode (`motion/LEGGIMI.md`).
- **Copia dagli originali Sony** (script): sul ProRes RAW di un registratore copia obiettivo, shutter, ISO/EI e il
  resto, ma tiene la codifica di Resolve e il bilanciamento dell'intestazione; il profilo Sony diventa il profilo
  indicato dalla camera.

L'uscita Rec.709 delle clip non RAW non cambia.

## Associazioni con la clip camera

*Trova associazioni* (script, `slogmetaraw/associate.py`) abbina ogni ProRes RAW o clip di registratore alla clip della
camera registrata insieme. Prove, dalla più forte:

| Metodo | Quando | Affidabilità |
|---|---|---|
| timecode | la clip camera copre almeno metà della registrazione; il timecode viene dalla traccia `tmcd` del MOV, dal NRT Sony o da Resolve | alta; media se più camere coprono lo stesso timecode |
| orario | nessun timecode comune: data di creazione + durata, con 3 s di tolleranza fra due orologi | media; bassa se ambigua; offset da verificare |
| sequenza | nessun'altra prova: stesso giorno, stesso numero di clip, ordine di registrazione | bassa |

Modello o seriale diversi su entrambi i lati, o registrazioni a più di 12 ore, escludono la coppia. *Copia sulle clip*
scrive i valori della camera (obiettivo, focale, diaframma, fuoco, ISO/EI, shutter, ND, seriale) e annota
l'associazione; il ProRes RAW tiene sviluppo e bilanciamento propri. *Collega giroscopio* fa `mecena-clipdb link` con
l'offset (dopo una scansione della clip camera, se manca nel database). I valori della camera sono quelli del primo
fotogramma più le variazioni campionate. Formati diversi (UHD interno, DCI nel RAW): Stabilize adatta per proporzioni,
la mappa del sensore per modo di registrazione è ancora da fare.

## Fonti

- FFmpeg, `libavcodec/prores_raw.c` (intestazione del fotogramma).
- Apple, `CVProResRawMetadata` (Core Video): livelli, bilanciamento, matrice, guadagno, crop, estensioni `psim`.
- Apple ProRes RAW white paper: *RAW to Log* predefinito sul log del produttore; senza conversione log lo sviluppo dà
  valori lineari HDR.
- `proresraw_rs` (decoder Rust, verificato contro Apple): versione 0 sui registratori Atomos, 1 sull'iPhone 17;
  conversione standard in Rec.2020 lineare; marca e modello dalle chiavi `com.apple.proapps.*`.
- Digital Production, *ProRes RAW in Resolve* (settembre 2025): controlli del pannello in Resolve 20.2.
