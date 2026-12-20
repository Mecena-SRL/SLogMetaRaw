# Bracketing: la clip letta a più EI e fusa per zone

**Tone mapping › Bracketing** (gruppo *Bracketing*, sotto *Spazio colore*) rilegge la stessa clip a più EI, come un
bracketing fatto in ripresa, e fonde le letture in **luce lineare di scena**: ogni zona prende la lettura che la espone
meglio. Dopo la fusione l'immagine resta lineare e di scena, e la converti come con *Nessuno (CST)* nello **Spazio
colore e Gamma** d'uscita che scegli: S-Log3, ACEScct / ACES AP0, DaVinci WG / Intermediate, Rec.709.

Una clip registra una sola esposizione: le letture **non aggiungono gamma dinamica**. La distribuiscono per zone,
come farebbe un tecnico che sceglie un EI diverso per ombre, incarnato e alte luci.

## Il pannello

| Controllo | Cosa fa |
|---|---|
| **Letture** | `2: medio + luci`, `2: ombre + medio`, `3: ombre, medio, luci` (default), `5: anche ombre profonde e luci estreme` |
| **EI letture** | l'EI di ogni lettura, dall'EI del nodo: *Ombre EI 3200 · Medio EI 800 · Luci EI 200* |
| **Ombre**, **Ombre profonde** | stop sopra l'EI del nodo (0…+4, 0…+6; le profonde almeno quanto Ombre) |
| **Medio** | è l'EI del nodo (*Esposizione*): grigio e incarnato non si muovono |
| **Luci**, **Luci estreme** | stop sotto l'EI del nodo (−4…0, −6…0; le estreme almeno quanto Luci) |
| **False color** accanto a ogni lettura | la zona di quella lettura con la scala di *Esposizione* (verde grigio, rosa incarnato, giallo/rosso clip, blu/viola nero), il resto in grigio scuro. Uno solo per volta, come gli altri false color |
| **Fusione locale** | 0…100, default 70. Come il merge HDR in camera: ogni zona sceglie la lettura guardando i pixel vicini, così i dettagli conservano il loro contrasto. 0 = fusione globale, pixel per pixel |
| **Morbidezza** | larghezza dei passaggi fra le letture. 0 = il passaggio più stretto che resta naturale |
| **Key (alpha)** | Ombre, Medio o Luci: il nodo scrive nell'alpha la zona di quella lettura, con i bordi morbidi della fusione. L'immagine non cambia |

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
  ≥ 0,3 (`SM_BK_MIN_SLOPE`), qualunque valore abbiano i cursori. Il test lo verifica su 300 pannelli casuali e sui
  valori estremi.
- **Fusione globale** (Fusione locale = 0): operatore puntuale, entra nella LUT esportata. Nei passaggi il contrasto
  locale scende fino al 30%: è il limite descritto in [TONE_MAPPING.md](TONE_MAPPING.md).
- **Fusione locale** (`math/BracketLocal.h`, modello `tests/model/bracket_local.py`): come il merge HDR di una camera,
  ogni pixel legge le letture dalla luminanza del suo intorno. L'intorno è un filtro guidato sugli stop (He et al.
  2013), calcolato su una griglia alta 270 celle qualunque sia il formato (proxy e render uguali) e riportato a piena
  risoluzione guidato dal pixel stesso (fast guided filter). I bordi più forti di mezzo stop fanno da confine: niente
  aloni attorno a finestre e lampade. L'intorno non si allontana mai più di 2 stop dal pixel, e grigio, incarnato,
  zone piatte restano come nella fusione globale. Gira uguale su CPU, Metal e OpenCL (test GPU = CPU).
- La LUT esportata usa sempre la fusione globale (una LUT non vede i vicini), e non contiene la Key (non ha alpha).
  Anche *Generate LUT* di Resolve sul nodo non può riprodurre la fusione locale.

## Verso Rec.709

Le letture comprimono qualche stop, non tutto lo S-Log3: con Luci −2 una luce a +6 stop esce a circa +4, oltre il
bianco di Rec.709 (+2,5). Abbassa **Luci** (o usa 5 letture) finché il false color di Luci non mostra più il rosso,
oppure accendi **Soft Clip** in *Toni*. Scegliere Bracketing propone *Mappatura gamut = Compressione saturazione*, per i
colori saturi che il CST taglierebbe.
