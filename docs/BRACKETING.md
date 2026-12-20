# Bracketing: la clip letta a più EI e fusa per zone

**Tone mapping › Bracketing** (gruppo *Bracketing*, sotto *Spazio colore*) rilegge la stessa clip a più EI, come un
bracketing fatto in ripresa, e fonde le letture in **luce lineare di scena**: ogni zona prende la lettura che la espone
meglio. Dopo la fusione l'immagine resta lineare e di scena, e la converti come con *Nessuno (CST)* nello **Spazio
colore e Gamma** d'uscita che scegli: S-Log3, ACEScct / ACES AP0, DaVinci WG / Intermediate, Rec.709.

Una clip registra una sola esposizione: le letture **non aggiungono gamma dinamica**. La distribuiscono per zone,
come farebbe un tecnico che sceglie un EI diverso per ombre, incarnato e alte luci.

## Il pannello

Pochi controlli, di proposito. La fusione (come si passa da una lettura all'altra, quanto guarda i pixel vicini) è
scelta una volta per tutte dove resta naturale su qualunque scena: nessun valore del pannello può invertire o
appiattire l'immagine.

| Controllo | Cosa fa |
|---|---|
| **Letture** | quante letture fondere, scelte dalla scena (tabella sotto). Default *3 letture* |
| **Scarto** | stop fra una lettura e l'altra, come lo scarto EV del bracketing in camera: 1…3, default 2. Con 5 letture le esterne sono a doppio scarto |
| **EI letture** | l'EI di ogni lettura, dall'EI del nodo: *Ombre EI 3200 · Medio EI 800 · Luci EI 200* |
| **False color** | *Spento* o una lettura (Ombre profonde, Ombre, Medio, Luci, Luci estreme): la sua zona con la scala di *Esposizione* (verde grigio, rosa incarnato, giallo/rosso clip, blu/viola nero), il resto in grigio scuro. Uno solo per volta, come gli altri false color |
| **Key (alpha)** | Ombre, Medio o Luci: il nodo scrive nell'alpha la zona di quella lettura, con i bordi morbidi della fusione. L'immagine non cambia |

Il *Medio* è sempre l'EI del nodo (*Esposizione*): grigio e incarnato non si muovono.

### Quale impostazione, in due prove

| Letture | Quando |
|---|---|
| **2 letture: salva le luci** | esterni, cielo, finestre che bruciano, ombre già buone |
| **2 letture: apre le ombre** | interni bui, controluce morbido, luci già buone |
| **3 letture** | contrasto forte da tutte e due le parti: il punto di partenza per quasi tutto |
| **5 letture** | notte con lampioni o insegne, sole in campo, finestra e stanza buia insieme |

| Scarto | Effetto |
|---|---|
| **1** | leggero, quasi invisibile: per riprese già equilibrate |
| **2** | va bene quasi sempre |
| **3** | scene estreme, più compressione |

1. Parti da *3 letture*, Scarto 2.
2. False color su **Luci**: se c'è ancora rosso, alza lo Scarto o passa a 5 letture. False color su **Ombre**: se c'è
   ancora viola, lo stesso. Poi spegni il false color.

La fusione è fissa: **locale al 70%** (sotto) con i passaggi più stretti che restano naturali. È il valore che sulle
clip di prova conserva il contrasto dei dettagli senza aloni né aspetto "HDR".

### Key verso un nodo Noise

In Resolve: tasto destro sul nodo › **Use OFX Alpha**, poi collega l'uscita alpha del nodo all'ingresso key di un altro
nodo (per esempio *Log MetaRaw Noise*): il denoise lavora solo nelle ombre. *Da verificare in Resolve: il nome della voce
del menu e il passaggio dell'alpha di un OFX sono documentati per altri plugin, non ancora provati con questo.*

## Come è fatto

`math/Bracket.h`, modello di riferimento `tests/model/bracket.py`, test `tests/test_bracketing.py`.

- Dopo esposizione e bilanciamento, prima di Toni, Compressione gamut e conversione d'uscita: i Toni lavorano
  sull'immagine già fusa, sempre in lineare.
- Ogni pixel riceve **un solo guadagno in stop**, uguale sui tre canali, che dipende dalla sua luminanza: tinta e
  saturazione restano. Dentro una zona il guadagno è costante (la zona conserva il suo contrasto); fra due letture passa
  dall'una all'altra con uno smoothstep.
- **Grigio e incarnato** (da −1 a +1,3 stop dal grigio 18%) restano esattamente sull'EI del nodo.
- **Niente può rompere l'immagine**: ogni passaggio è largo abbastanza perché la curva salga sempre con pendenza
  ≥ 0,3 (`SM_BK_MIN_SLOPE`). Il test lo verifica su ogni impostazione del pannello (4 Letture × Scarto 1…3) e, per
  la funzione interna `sm_set_bracket`, su 300 combinazioni casuali di stop.
- **Fusione globale**: operatore puntuale, è quella della LUT esportata. Nei passaggi il contrasto
  locale scende fino al 30%: è il limite descritto in [TONE_MAPPING.md](TONE_MAPPING.md).
- **Fusione locale** (`math/BracketLocal.h`, modello `tests/model/bracket_local.py`, `SM_BK_LOCAL` = 0,7): come il
  merge HDR di una camera, ogni pixel legge le letture dalla luminanza del suo intorno. L'intorno è un filtro guidato
  sugli stop (He et al.
  2013), calcolato su una griglia alta 270 celle qualunque sia il formato (proxy e render uguali) e riportato a piena
  risoluzione guidato dal pixel stesso (fast guided filter). I bordi più forti di mezzo stop fanno da confine: niente
  aloni attorno a finestre e lampade. L'intorno non si allontana mai più di 2 stop dal pixel, e grigio, incarnato,
  zone piatte restano come nella fusione globale. Gira uguale su CPU, Metal e OpenCL (test GPU = CPU).
- La LUT esportata usa sempre la fusione globale (una LUT non vede i vicini), e non contiene la Key (non ha alpha).
  Anche *Generate LUT* di Resolve sul nodo non può riprodurre la fusione locale.

## Verso Rec.709

Le letture comprimono qualche stop, non tutto lo S-Log3: con Scarto 2 una luce a +6 stop esce a circa +4, oltre il
bianco di Rec.709 (+2,5). Alza lo **Scarto** o usa 5 letture finché il false color di Luci non mostra più il rosso,
oppure accendi **Soft Clip** in *Toni*. Scegliere Bracketing propone *Mappatura gamut = Compressione saturazione*, per i
colori saturi che il CST taglierebbe.
