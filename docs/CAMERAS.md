# Camere e profili log

Log MetaRaw legge i metadata di ogni clip e sceglie la curva e il gamut con cui il nodo decodifica il segnale in luce
lineare. Il nome del progetto era *S-Log MetaRaw*: dopo la 3.0.0 il nome visibile è **Log MetaRaw**; gli identificativi
interni (pacchetto `slogmetaraw`, id OFX `com.slogmetaraw.*`, cartelle di installazione) restano gli stessi, così i
progetti Resolve salvati continuano ad aprirsi.

## Come viene letto il profilo

Ogni lettura dichiara quanto è affidabile (campo `profile_source`, riga *Lettura del profilo* nello script, campo
*Colore* nel nodo):

| Lettura | Significato |
|---|---|
| **tarata** | un lettore specifico, provato su clip reali di quella camera |
| **compatibile** | il nome del profilo (V-Log, F-Log2, N-Log, C-Log3, LogC, HLG…) è scritto in un campo qualsiasi dei metadata QuickTime (chiavi `mdta`, atomi `udta`, box `logs`) |
| **raw** | ProRes RAW: la codifica la decide lo sviluppo di Resolve (*RAW to Log*), non la camera; il nodo assume Rec.2020 lineare (`docs/PRORES_RAW.md`) |
| **stimata** | nessun profilo nei metadata: decide la descrizione colore del codec (VUI H.264/HEVC, box `colr`, estensione MPEG-2); Rec.709 se tace |

Una lettura *stimata* senza marca né modello (registratori esterni, DV, file sconosciuti) non viene usata dal nodo: resta
la via *Spazio colore › Senza metadata › Sblocca controlli*, e lo script non corregge il Data Level.

## Camere tarate (provate su clip reali)

| Camera | Dove sono i metadata | Cosa si legge |
|---|---|---|
| Sony XAVC (FX, Alpha, handycam) | traccia `rtmd` + NRT XML | tutto, come prima |
| Panasonic DC-S5 (MOV) | chiave QuickTime `com.panasonic.Semi-Pro.metadata.xml` | V-Log / V-Gamut, ISO, Kelvin, modello, TC |
| iPhone 17 Pro con Blackmagic Camera | chiavi `com.blackmagic-design.camera.*`, box `logs` nella sample entry (`com.apple.apple-wide-gamut.apple-log`) | Apple Log 2 (curva Apple Log + Apple Wide Gamut), ISO, Kelvin, tint, shutter angle, diaframma, lente |
| DJI Osmo Action 5 Pro | traccia `djmd` (protobuf `dvtm_ac204.proto`, un messaggio per fotogramma) | modo colore (campo 2-4-1: 19 = D-Log M, 2 = D-Log, 9 = HLG), ISO 3-2-3-1, shutter 3-2-4-1, Kelvin 3-2-6-1, modello, seriale, firmware; variazioni campionate lungo la clip |

I droni DJI, il Pocket 3 e l'Osmo 360 numerano gli stessi campi in modo diverso: ISO, shutter, Kelvin e diaframma vengono
letti dal campo giusto per ogni schema secondo le tabelle di exiftool, non provate su clip vere.

L'Osmo Action 4 (`dvtm_ac203.proto`) ha gli stessi percorsi secondo le tabelle DJI di exiftool: non provata su una clip.
Il percorso del modo colore (2-4-1) è stato letto sulla clip della Action 5 Pro; DJI non lo documenta.
Un altro modello DJI con la traccia `djmd` ma uno schema diverso perde solo i campi che non tornano: un valore di tipo
inatteso (testo al posto di un numero e viceversa) o fuori scala (ISO oltre 1 000 000, Kelvin fuori da 1000-50000) viene
scartato, il resto della clip si legge (`tests/test_fuzz_cameras.py`). Ogni messaggio è letto fino a 64 KB.

## Curve e gamut del plugin

Codici di `math/Transfer.h` e `tools/gamut_matrices.py` (gli stessi in `slogmetaraw/camera.py`). Range: su quale scala
di code value è scritta la formula (`datalevel.FULL_SCALE_GAMMAS`).

| Codice | Curva | Range | Fonte |
|---|---|---|---|
| 11 | V-Log | Full | Panasonic V-Log/V-Gamut reference manual (via colour-science) |
| 12 | Apple Log | Video | Apple Log Profile white paper, 2023; Apple Log 2 usa la stessa curva |
| 13 | D-Log M | Video | **nessuna formula DJI**: tabella a 17 nodi della curva Osmo Action 6 misurata con ColorChecker (`jens-krause/dlogm-dctl` v1.3), grigio 18% a 0.414; errore 0,8/1023 rms dalla misura |
| 14 | D-Log | Full | DJI D-Log/D-Gamut white paper, 2017 |
| 15, 16 | F-Log, F-Log2 | Full | Fujifilm F-Log/F-Log2 data sheet |
| 17 | N-Log | Full | Nikon N-Log specification, 2018 |
| 18, 19 | C-Log2, C-Log3 | Video | Canon Log white paper v1.2 (riflettanza / 0.9) |
| 20 | LogC3 (EI 800) | Full | ARRI ALEXA LogC curve |
| 21 | LogC4 | Full | ARRI LogC4 specification, 2022 |
| 22 | Log3G10 | Full | RED white paper (IPP2) |
| 23 | BMD Film Gen 5 | Full | Blackmagic Generation 5 Color Science, 2021 |
| 24 | HLG | Video | BT.2100 inversa dell'OETF, scalata in modo che il 38% del segnale sia il grigio 18% (BT.2408) |
| 25 | D-Log 2 | Full | **nessun documento DJI trovato**: costanti dell'IDT pubblico `AJ3DVFX/dji-dlog2-to-aces-idt` (MIT), grigio 18% a 312/1023; da confrontare con la CST di Resolve (`docs/DJI_LOG.md`, §4) |

| Codice | Gamut | Fonte |
|---|---|---|
| 11 | V-Gamut | Panasonic |
| 12 | Apple Wide Gamut | Apple (primarie nel builtin OpenColorIO `AppleCameras.cpp`) |
| 13 | D-Gamut | DJI white paper |
| 14 | Cinema Gamut | Canon |
| 15, 16 | ARRI Wide Gamut 3, 4 | ARRI |
| 17 | REDWideGamutRGB | RED |
| 18 | Blackmagic Wide Gamut Gen 5 | Blackmagic |
| 19 | DJI D-Log M Gamut | **dedotto**: matrice nativo → Rec.709 della Action 6 ricavata dalla LUT DJI OA6 (`jens-krause/dlogm-dctl`); DJI non pubblica il gamut |
| 20 | D-Gamut2 | **dedotto**: matrice D-Gamut2 → AP0 dello stesso IDT (4 cifre) senza l'adattamento CAT02 |

Il punto di grigio 18% di ogni curva (codifica di 0.18) coincide con i valori pubblicati dai produttori: V-Log 0.423,
Apple Log 0.488, F-Log 0.459, N-Log 0.364, C-Log2 0.398, C-Log3 0.343, LogC3 0.391, LogC4 0.278, Gen 5 0.384.

Camere del 2026 (stato al 25/12/2026, nessuna provata su una clip vera): **DJI Osmo Pocket 4P** in D-Log 2, curva 25 quando
il nome del profilo è nei metadata (il codice del modo colore nella traccia `djmd` non è noto); **Nikon ZR** con firmware
2.00, che registra Log3G10 / REDWideGamutRGB anche in H.265: curva 22 e gamut 17, se il nome è nei metadata; **Sony FX5**:
lettore Sony `rtmd`, tre ISO base (800, 4000, 12800), nel nodo Noise usa ancora il profilo generico S-Log3.

## D-Log M: stato e prossimo passo

DJI distribuisce solo LUT D-Log M → Rec.709; la curva e il gamut non sono pubblicati e DaVinci Resolve 21.1 non ha
D-Log M nel Color Space Transform. La LUT è usata solo come **riferimento** per capire la codifica, mai applicata:

- **curva** (dal 24/11/2026): D-Log M non è una log ma una curva a S; nessuna formula chiusa la segue entro il rumore
  di misura, quindi il plugin usa una tabella a 17 nodi (log2 della luce ai codici i/16) della curva Action 6 misurata
  con ColorChecker. Sostituisce il fit di Freeman (grigio 0.400, nessuna spalla: −0,4 stop a codice 1.0);
- **gamut**: primarie R 0.771/0.319, G 0.283/0.730, B 0.123/0.028, D65, dalla matrice che la LUT OA6 implica (LUT
  separabile, residuo 0,004). Sostituisce le primarie di Freeman. La LUT "Action 5 Pro" / "Pocket 3" è la LUT Mavic 3
  Pro 2023, non separabile: `tools/lut_gamut.py` su quella dà primarie instabili;
- **limite**: misura di una sola camera (Action 6). Per Action 4/5 Pro, Pocket 3 e droni è la stima migliore
  disponibile, non una taratura (analisi in `docs/DJI_LOG.md`).

Ricerca completa per camera (D-Log, D-Log M, D-Log2, percorsi `djmd` dei droni, lacune): `docs/DJI_LOG.md`.

Resta da verificare: una clip della Osmo Action 4 e una serie di esposizioni di un ColorChecker (o cartoncino grigio) a
±1 stop, per fissare grigio e matrice su una misura e non su una LUT. I file LUT non sono nel repository.

## Verifica su clip reali (3.1.1)

Un fotogramma per camera decodificato fuori da Resolve (code value del file, matrice YCbCr dichiarata) e passato per la
matematica del nodo:

| Camera | Range del file | Nero misurato | Esito |
|---|---|---|---|
| Panasonic DC-S5, V-Log, H.264 4:2:2 | Full (flag VUI) | Y min 136 (V-Log: 128) | curva e matrice V-Gamut uguali al reference manual Panasonic (0.423 / 128 / 602; matrice a 6 cifre); WB di ripresa 4000 K sotto luce diurna: muri a xy 0.295, 0.331 (≈ 7700 K rispetto a D65), immagine fredda per scelta di ripresa, non per la decodifica |
| iPhone, Apple Log | Video | Y min 119 | neutri e incarnati plausibili |
| DJI Osmo Action 5 Pro, D-Log M | Video | Y min 46 | muro grigio a xy 0.320, 0.336, Y 0.18 (con la curva e il gamut di Freeman, prima del 24/11/2026) |

Con la S5 conta il Data Level: il file è Full; se Resolve lo decodifica Video il bianco 90% sale di +0,37 stop, il nero
va sotto zero e la saturazione cresce. Lo script imposta Data Level = Full; con Data Level su Auto il nodo non corregge.
Lo script non imposta ancora *Input Color Space* per le camere non Sony (in RCM la clip resta Rec.709 per Resolve):
i nomi Resolve di V-Log, Apple Log e D-Log M non sono stati verificati.

## Colori misurati

Spunta *Spazio colore › Ingresso › Colori misurati* del Develop: corregge i colori di una camera con la sua misura su
una ColorChecker, come l'equalizzazione piatta di un microfono misurato. Subito dopo la decodifica il nodo applica una
matrice 3×3 in XYZ (D65) che conserva il bianco: il grigio, l'esposizione e il bilanciamento non cambiano, cambiano
solo i colori. Ogni camera ha una matrice per luce misurata (diurna, tungsteno); il nodo le interpola in mired sui
Kelvin di ripresa, come i due illuminanti di un profilo DNG. Spenta (di serie) l'immagine è identica al bit, Rec.709
compreso. La riga *Misura* dice a quali luci è stata misurata la camera e l'errore medio della carta (CIEDE2000) prima e
dopo; per una camera senza misura la spunta resta inattiva.

**Camere misurate: nessuna (11/12/2026).** La spunta si attiva solo con una misura verificabile, e per le camere
prioritarie non ne esiste una pubblica:

| Camera | Cosa esiste | Perché non basta |
|---|---|---|
| Sony FX6 | sensibilità spettrali **misurate** della a7S III (stesso sensore riportato di FX3; FX6 non confermato da Sony), `AcademySoftwareFoundation/rawtoaces-data` v1.1.0, Apache-2.0; IDT ACES S-Log3 "da valori teorici", uguali per tutte le camere | la matrice interna camera → S-Gamut3 di Sony non è pubblica: le curve permettono una simulazione (3×3 ottimale ΔE00 medio 0,63 in D65, 0,77 in A; una sola matrice D65 usata in tungsteno 2,32), non una correzione delle clip |
| Sony FX30 | sensibilità solo **stimate** da matrici Adobe (COLOR-Lab-Eilat, arXiv 2304.11549, senza licenza); matrice DNG uguale alla a6700 | nessuna misura né di sensore né di clip |
| iPhone 17 Pro | Apple Log 2 white paper (Apple Wide Gamut R 0.725/0.301, G 0.221/0.814, B 0.068/−0.076, D65): una codifica, non una taratura; database Tominaga 2021 fermo all'iPhone 12 Pro Max | nessuna carta misurata pubblicata; un solo sviluppatore (forum Apple 854489, non verificato) riporta che Apple Log 2 ha circa 1,35× la saturazione del ProRes RAW decodificato. Pista: il ProRes RAW porta per fotogramma una matrice camera → XYZ di Apple (decoder FFmpeg `prores_raw`) |
| Osmo Action 5 Pro | un fit su ColorChecker diurna e tungsteno (`thatcherfreeman/dwg-transforms`, "DJI Action 5 D-Log M to DWG", 2025) | nessun valore dei tasselli né errore pubblicato, firmware ignoto, grigio diverso (0,350 contro 0,414), **repository senza licenza** |
| Osmo Action 4 | niente; LUT DJI propria (2023-08-02) | — |

Altre fonti controllate senza queste camere: Jiang et al. 2013 (Zenodo 3245883), Open Film Tools HdM (Sony A7r),
`ilia3101/SpectralMeasurements` (A7, A7 II), Zhao 2009, EPFL (5D Mk II), EBU Tech 3335 (nessuna FX), lab test CineD (senza
numeri di colore), `jens-krause/dlogm-dctl` (ora MIT: solo Action 6 e Osmo 360 II, nessun dato dei tasselli). Riferimento
di metodo: Academy IDT Calculator (`ampas/idt-calculator`, modalità prosumer). Ordine di grandezza atteso: su una
camera raw una buona 3×3 porta la carta sotto ΔE00 1 (Kucuk et al. 2022: 0,94; root-polinomiale 0,69).

### Misurare una camera

1. ColorChecker Classic a 24 tasselli, luce uniforme, circa un terzo dell'inquadratura; ISO nativo, profilo log,
   bilanciamento sul grigio della carta; grigio vicino al 18% della camera. Una ripresa in luce diurna e una in
   tungsteno (alogena), con il firmware annotato.
2. In Resolve: Log MetaRaw sulla clip, *Bilanciamento* As shot, *Colori misurati* spenta, *Rendering display* Nessuno,
   *Uscita* ACES AP0 / Linear; esportare uno still TIFF a 16 bit non compresso.
3. `python3 tools/camera_colour.py still.tif --angoli X,Y X,Y X,Y X,Y --kelvin 5600 --model ILME-FX6 --gamut 7`
   (angoli in senso orario dal tassello marrone scuro). Stampa la voce da aggiungere a `PROFILES` in
   `tools/camera_colour.py` con l'errore prima e dopo; poi `python3 tools/build_math.py`. `--model` è il modello come
   compare nella riga *Camera* del nodo (ILME-FX6 in «Sony ILME-FX6 (FX6)»), `--gamut` il codice della tabella sopra.

Lo strumento porta prima esposizione e bianco della carta sui tasselli neutri (il bilanciamento è del colorist, non del
profilo), poi adatta la 3×3 ai riferimenti ColorChecker "After November 2014" (X-Rite, D50, come in colour-science),
adattati a D65 con Bradford. Le carte e le clip restano fuori dal repository: entrano solo le matrici e la fonte.

## Aggiungere una camera

1. Un lettore in `slogmetaraw/vendors.py` (chiavi QuickTime/XML) o un modulo come `dji.py` (tracce per fotogramma) che
   riempia le chiavi normalizzate (`manufacturer`, `model`, `iso`, `white_balance_k`, `capture_gamma`,
   `color_primaries`, `profile_source`).
2. Se la curva è nuova: codice in coda a `math/Transfer.h`, `tests/develop_model.py`, `ColourSpaces.cpp`,
   `camera.GAMMA_CODE`; gamut in coda a `tools/gamut_matrices.py`; `python3 tools/build_math.py`; scala in
   `datalevel.FULL_SCALE_GAMMAS`; golden `params_develop.txt` aggiornato di proposito.
3. Un test con un file sintetico in `tests/test_cameras.py` (mai clip reali né dati personali nel repository).
