# Changelog

## Log MetaRaw 4.7.0

- **DJI D-Log 2 / D-Gamut2** (Osmo Pocket 4P): nuova curva e nuovo gamut nel Develop, nel Creative (*Ingresso (IDT)*) e
  nel Noise. Prima una clip con "D-Log 2" nei metadata veniva letta come D-Log del 2017 e usciva 1,3 stop più scura. DJI
  non pubblica un white paper: curva e primarie vengono da trascrizioni pubbliche del suo DCTL per ACES, concordi fra
  loro. Non ancora confrontate con la conversione di Resolve, né provate su una clip vera. Le voci nuove sono in fondo ai
  menu: i progetti salvati non cambiano.
- **Droni DJI e Osmo Pocket 3**: ISO, shutter, Kelvin e diaframma sono letti dal campo giusto per ogni modello (Air 3 e
  3S, Mini 4 Pro, Mavic 3, 3 Pro, Cine e 4 Pro, Avata 2, Neo, Matrice 30, Pocket 3). Prima l'ISO mancava e il Kelvin
  poteva essere un altro dato. Percorsi dalle tabelle di ExifTool, non ancora provati su clip vere.

## Final Cut Pro (beta, in sviluppo, non rilasciata)

**Provata su Final Cut Pro 13 / macOS 27, solo Develop, libreria SDR Rec.709.** Installazione: `fcp/install.sh`
(Xcode, componente Metal Toolchain e FxPlug SDK di Apple).

- **Effetto Log MetaRaw** (FxPlug 4, Metal): stessa matematica del nodo Resolve (`gen/DevelopMath.h`), pannello con le
  stesse etichette: Camera e *Leggi metadata*, Ripresa (Bilanciamento con i preset del nodo, Temperatura, Tint, EI,
  ciascuno col suo false color, uno solo alla volta), Toni (Highlights, Bianco, Soft Clip, Saturation, *Mostra tutti
  i controlli*), Spazio colore (Ingresso, Uscita) e Senza metadata. Mancano zone, data level ed effetto Detail.
- Final Cut elenca un effetto FxPlug solo attraverso un Motion Template: `fcp/make_motion_template.py` lo genera
  (`fcp/Resources/MotionTemplate.moef.in`) e lo installa nella cartella Motion Templates dell'utente.
- **Pixel**: Final Cut passa all'effetto i codici della clip elevati a 1,961 (misurato con rampe di grigio ProRes 10
  bit). Lo shader ricostruisce i codici, sviluppa come in Resolve e restituisce `o^1,961`: Final Cut mostra ed esporta
  i codici che scriverebbe il nodo. Uscita di default *Progetto* (Rec.709 / Gamma 2.4): in Final Cut dopo l'effetto
  non c'è un CST.
- **Metadata come in Resolve**: un FxPlug non vede il file della clip ma ne conosce timecode d'inizio, durata e fps.
  `slogmetaraw/fcp_catalog.py` indicizza i file delle librerie (cartelle Original Media) con quei valori e i valori di
  ripresa; l'effetto ancora *Nessun metadata* trova la sua clip e si imposta da solo. Clip senza timecode: riconosciute
  solo se durata e fps bastano a distinguerle.
- `slogmetaraw/fcp_io.py`: FCPXML per importare clip con metadata (campi personalizzati, nota, keyword) e l'effetto
  già impostato; `--apply` aggiunge l'effetto alle clip di un XML esportato da Final Cut.

## Log MetaRaw 4.6.0

- **Develop, Bracketing**: nuova voce di *Tone mapping*. La clip viene riletta a 2, 3 o 5 EI (ombre, medio, luci, più
  ombre profonde e luci estreme) e le letture sono fuse per zone in luce lineare di scena, come il bracketing in camera
  con merge HDR; poi l'uscita si sceglie come con *Nessuno (CST)*: S-Log3, ACES, DaVinci WG / Intermediate, Rec.709.
  Quattro controlli: *Letture* (con il contesto d'uso nel nome: salva le luci, apre le ombre, 3, 5 per scene estreme),
  *Scarto* in stop (1…3, default 2), *False color* di una lettura, *Key (alpha)* che manda nell'alpha la zona di Ombre,
  Medio o Luci, per esempio verso un nodo Noise che pulisce solo le ombre. Grigio e incarnato restano sull'EI del nodo;
  nessuna impostazione può invertire o appiattire l'immagine (pendenza sempre ≥ 0,3). La fusione è fissa: locale al
  70%, con un filtro guidato che segue i bordi (niente aloni), così i dettagli non si appiattiscono; la LUT esportata usa
  la fusione pixel per pixel. Gli altri tone mapping, Rec.709 compreso, non cambiano. Verificato contro il modello e su
  una clip FX6 fuori da Resolve; non ancora provato in Resolve (Metal, Use OFX Alpha). Dettagli: `docs/BRACKETING.md`.
- **GPU su Windows e Linux (OpenCL, sperimentale)**: il nodo Develop ha ora un kernel OpenCL 1.2, per schede NVIDIA, AMD
  e Intel, compilato a runtime dalla stessa matematica della CPU e di Metal. Si accende con la variabile d'ambiente
  `SLOGMETARAW_OPENCL=1` e Resolve in modalità GPU OpenCL (*Preferenze › Memoria e GPU*); senza, o in modalità CUDA, il
  nodo resta sulla CPU come prima. OpenCL è caricato all'avvio: senza driver il plugin funziona come prima. Verificato
  contro la CPU su PoCL (differenza massima 3·10⁻⁶ sui 25 casi del test Metal, nessuna FMA), non ancora in un Resolve
  vero con una GPU: per questo è spento di default (#11).
- Il controllo delle versioni (`tools/check_version.py`) segnala anche i numeri superati nella wiki.

## Log MetaRaw 4.5.1

- **Aggiornamento dalla 4.3**: il pulsante della versione di una 4.3.x scaricava il pacchetto solo audio, il primo nella
  lista della release, e il nodo restava alla 4.3. Il pacchetto solo audio si chiama ora `SLogMetaRaw-Audio-<versione>`,
  così viene dopo l'installer completo, e l'aggiornamento lo esclude per nome. Da una 4.3 il pulsante porta ora alla
  4.5.1 e scarica `SLogMetaRaw-4.5.1.dmg`; le release 4.4.0 e 4.5.0 restano con il vecchio nome.
- **Associazioni fra clip camera e clip senza dati**: *Trova associazioni* nello script abbina ogni ProRes RAW o clip di
  registratore alla clip della camera registrata insieme: timecode (letto ora anche dalla traccia timecode dei MOV di
  Atomos, iPhone, DJI), poi orari dei file, poi ordine nella giornata; modello, seriale e giorno diversi escludono la
  coppia. Ogni associazione ha metodo, offset in fotogrammi e affidabilità. *Copia sulle clip* scrive obiettivo, focale,
  diaframma, fuoco, ISO/EI e shutter della camera e annota l'associazione nelle Camera Notes; *Collega giroscopio*
  collega la clip in MecenaClipDB per Stabilize. I valori ProRes RAW (fattori di bilanciamento, matrice, estensioni)
  vanno anche nei metadata di terze parti della clip. Provato su file sintetici e sulle clip del progetto, non ancora su
  una coppia camera + Atomos vera.

## Log MetaRaw 4.5.0

- **Develop, Colori misurati**: nuova spunta in *Spazio colore › Ingresso* che corregge i colori di una camera con la
  sua misura su ColorChecker, come l'equalizzazione piatta di un microfono misurato (matrice che conserva il bianco,
  interpolata tra luce diurna e tungsteno sui Kelvin di ripresa). Si attiva solo per le camere misurate: oggi nessuna,
  perché per FX6, FX30, iPhone 17 Pro e Osmo Action 4 e 5 Pro non esistono misure pubbliche verificabili (ricerca in
  `docs/CAMERAS.md`). `tools/camera_colour.py` calcola il profilo da uno still della carta. Spenta, l'immagine non
  cambia.
- **ProRes RAW**: lo script e i nodi leggono l'intestazione di ogni fotogramma `aprn`/`aprh` (registratore o encoder,
  sensore e area utile, Bayer, livelli, bilanciamento as-shot in Kelvin e fattori R/B, matrice camera → XYZ, guadagno,
  curva) e marca e modello dalle chiavi `com.apple.proapps.*`; bilanciamento e guadagno sono campionati lungo la clip.
  Prima un ProRes RAW senza profilo nei metadata veniva preso per Rec.709. Ora il nodo assume lo sviluppo di Resolve con
  *RAW to Log = Nessuno* (Rec.2020 lineare), non corregge il Data Level e riconosce anche il file di un registratore
  senza marca né modello. La copia dagli originali Sony su un ProRes RAW tiene la codifica di Resolve. Provato su file
  sintetici, non ancora su clip vere: `docs/PRORES_RAW.md`. L'uscita Rec.709 delle clip non RAW non cambia.
- **Audio, il microfono disegnato**: in *Ripresa* il microfono in uso compare accanto al frontale del registratore se è
  corto e tozzo (U 47, C12, RCA 44 e 77, Shure 55, MD 421, AKG D 25, carbone, cristallo, electret), sotto se è lungo
  (fucile MKH 416, SM58, EV 635A, dinamico economico, tromba acustica). Nell'altro spazio la sua scheda: che microfono è
  e la sua banda. I commutatori veri (filtro dei bassi del MD 421 e del RCA 77-DX, direttività del 77-DX, del U 47 e del
  C12) sono disegnati sul corpo e si cambiano con un clic. Disegni originali dalla sagoma di ogni tipo, senza marchi.
  La finestra di *Ripresa* è più larga e più alta per farci stare il microfono.
- **Audio, Perfectone EP 6**: il selettore MESURE non copre più la targhetta.
- **Stabilize, dati movimento letti una volta sola**: Stabilize cerca prima la clip in MecenaClipDB (scritto dallo
  script con *Acquisizione profonda* o da `mecena-clipdb`) e legge l'originale solo se la clip manca o se il file è
  cambiato (stessa cartella e stesso nome, dimensione diversa). Quello che legge dall'originale lo salva nel database in
  background, senza rileggere il file: la prossima istanza, il prossimo avvio di Resolve e lo script lo trovano pronto.
  Un'istanza rimasta senza dati (originale offline, proxy) ricontrolla il database a ogni render, quindi basta lanciare
  lo script dopo aver messo l'effetto. Su una clip FX6 MXF di prova la lettura dal database non tocca l'originale,
  quella dal file ne legge circa metà. Script, strumento e plugin non si sovrascrivono più l'indice a vicenda.
## Log MetaRaw 4.4.0

- **Creative, pellicole dalle schede tecniche**: Vision3 500T, 200T, 250D, 50D, Verita 200D, Portra 160/400/800, Ektar,
  Gold, Ultramax, Ektachrome E100 e 100D, Kodachrome 64, Provia 100F, Pro 400H (e le sorelle della stessa famiglia:
  Vision2, EXR, Kodachrome, Eterna, Reala, CineStill, 43 pellicole in tutto) ora girano come pellicola vera: la luce
  della scena espone gli strati con le loro sensibilità spettrali, ogni strato si sviluppa sulla curva della sua scheda
  Kodak o Fujifilm, il negativo si stampa sulla 2383 (o sulla 2393 Premier) con i coloranti e le sensibilità misurate,
  e la copia si proietta allo xeno; il laboratorio regola le luci perché il grigio esca neutro. La stessa scena rende
  uguale da S-Log3, DaVinci WG, ACES, LogC, V-Log, Apple Log e gli altri Log: il menu *Ingresso (IDT)* li elenca tutti.
  Le luci di stampa ora vanno nel verso del laboratorio (più rosso = copia più ciano). Le pellicole storiche e il
  bianco e nero restano sul modello di prima. Fonti e cosa è dedotto: `docs/creative/SCHEDE_TECNICHE.md`. L'uscita
  Rec.709 di Log MetaRaw non cambia.
- **Setup d'epoca**: in cima al Creative una lista di catene reali, per film e per epoca: *À bout de souffle*
  (Cameflex a mano, pellicola fotografica Ilford spinta di uno stop), *Vivre sa vie*, *Le Mépris* (anamorfico 2,35),
  *Pierrot le fou* (Techniscope), *Numéro deux* (video rifilmato su 35 mm), *Accattone* e il *Vangelo* di Pasolini, il
  Cinématographe Lumière, la TV di Stato del 1954 (kinescopio) e la TV commerciale degli anni '80. Carica cinepresa,
  formato, pellicola, sviluppo, ottica, copie, riversaggio e visione, poi tutto resta modificabile. Nuove righe:
  Éclair Cameflex, Cinématographe Lumière, Ilford HPS, Eastmancolor 5251, pellicola Lumière, anamorfico Franscope. La
  stessa lista è il primo menu dei due plugin audio: registratore, microfono e nastro in *Ripresa*; banco, master,
  banda della copia e ascolto in *Mix e supporto*. Fonti, e cosa è dedotto: `docs/SETUPS.md`. L'uscita Rec.709 non cambia.
- **Audio per Logic Pro**: i due plugin audio ci sono anche come Audio Unit, per Logic Pro, GarageBand e le altre app
  Mac. L'installer Mac li propone come componente a parte, spuntato di serie; il disinstallatore li toglie.
- **Audio, frontali veri**: i due plugin audio si aprono sul frontale del registratore o del banco scelto, ricostruito
  dai manuali: gli stessi comandi, dove la macchina li aveva, con le scritte e le posizioni originali, e funzionanti.
  Il selettore di funzione del Nagra mette in TEST, RECORD o PLAYBACK; la velocità cambia il supporto; il filtro del
  Nagra 4.2, il limitatore, il livello automatico, il Dolby, il tono e l'EQ dei banchi agiscono sul suono. Ogni
  macchina ha il suo indicatore con la sua scala e il suo movimento, calcolato sul segnale: VU secondo la norma
  (99 % in 300 ms, 1,5 % di sovraelongazione), modulometro sui Nagra, occhio magico sul Geloso, lampada al neon sul
  registratore a filo, LED sul Walkman Pro e sul Mackie, quattro VU su Studer J37, Portastudio e EMI. Sotto il
  frontale restano menu e regolazioni del plugin; *Taratura meter* sceglie quale livello legge 0 VU (di serie −18 dBFS).

- **Audio, presa diretta**: nuovo *Livello di registrazione* (in *Mix e supporto* «Livello sul master»): spinge il
  supporto come sulla macchina vera, più fruscio se basso, più saturazione se alto, senza cambiare il volume. Le
  manopole di registrazione dei frontali lo muovono. Ogni comando si automatizza in Fairlight girandolo, e livelli,
  uscita e dry/wet scorrono senza scatti. Il «?» sulla targhetta racconta la storia del registratore o del banco.
  *Cosa registri* (*Cosa missi* nel mix) dice a che livello portare le punte sul meter di quella macchina, misura il
  segnale e con *Applica* imposta livello, microfono, filtro e limitatore; consiglia anche macchine e banchi d'uso.
- **Audio, il banco per ogni traccia**: in *Ripresa* ogni traccia diventa un canale del banco: ingresso stereo o mono
  (somma o un solo lato), banco scelto prima del registratore, panpot e fader del canale. Con una band si mette
  *Ripresa* su ogni strumento, ciascuno col suo microfono e registratore, e *Mix e supporto* sul bus come sezione
  master (anche lì l'ingresso può essere mono).
- **Audio, preset d'uso e suono da nuovo**: sotto il frontale, preset a categorie (Cinema, Televisione, Radio, Sala
  di registrazione, Concerto, In casa) impostano la macchina come in quella presa; *Regola livello* porta le punte
  dove andavano. I microfoni hanno i loro commutatori veri (filtro del MD 421, Voce/Musica e direttività del RCA
  77-DX, cardioide/omni del U 47, direttività del C12). Tutto parte nuovo, come suonava allora; *Usura del supporto*
  invecchia il nastro. Il nastro registra con le equalizzazioni di norma (gli acuti saturano prima), con il rumore di
  modulazione; i trasformatori dei banchi saturano nei bassi.
- **Audio, acquisizione**: in *Mix e supporto*, dopo il riversaggio, si sceglie come la copia torna nel computer: il
  lettore (piastra a cassetta, videoregistratore, giradischi, bobine, proiettore, radio) con l'azimut, il wow e il
  ronzio, e il convertitore con i suoi bit, il suo rumore e il suo taglio.

## Log MetaRaw 4.3.1

- **Audio, download a parte**: oltre al pacchetto completo, la release ha i soli plugin audio per Logic Pro,
  GarageBand, Cubase, Reaper, Ableton e le altre DAW: `LogMetaRawAudio-<versione>.dmg` (VST3 e Audio Unit, con
  installer e disinstallatore) e `LogMetaRawAudio-<versione>-windows-x64.zip` (VST3). Dentro c'è una guida dedicata di
  quattro pagine, in italiano e in inglese: installazione, dove si trovano i plugin in ogni DAW, il pannello, a che
  livello registrare, la band, il film, l'automazione e le macchine. Il controllo aggiornamenti dell'app propone sempre
  il pacchetto completo.
- **Audio, Perfectone EP 6 e AKG D 25**: nuova famiglia *Registratore a bobine sincrono (cinema)* con il Perfectone EP 6
  svizzero del 1959 (pista intera a 19,05 cm/s con pilota, VU, a batterie), usato dalla Nouvelle Vague in presa
  diretta, con il suo frontale; nuovo microfono AKG D 25, il dinamico da giraffa del 1953. Comandi e curva dedotti:
  non abbiamo trovato il manuale.
- **Audio, scelte coerenti**: nei due plugin audio ogni menu propone solo ciò che va con le scelte sopra, come nel
  Creative. In *Ripresa* i registratori sono divisi per famiglia; microfono, supporto e riduzione rumore mostrano per
  prima la dotazione del registratore («Del registratore · Nastro ¼" · 19 cm/s») e poi solo le alternative compatibili:
  un Nagra non registra su VHS, il Dolby B va sulle cassette. In *Mix e supporto* il banco decide i supporti del master
  dell'epoca, il master decide su cosa si può riversare, *Copie* si attiva con un riversaggio. I progetti salvati non
  cambiano.
- **Creative, peli, polvere e graffi più veri**: il pelo nel finestrino non è più una riga nera disegnata. Si
  assottiglia verso la punta, ha densità irregolare, ombra sfocata come sulla pellicola (più su Super 8 e sulle copie)
  e una curva morbida; a volte è arricciato o è una fibra di lanugine a due fili. La polvere ha bordi irregolari,
  granelli di ogni misura e qualche fibra; i graffi cambiano spessore e intensità lungo la riga.
- **Creative, scansione più vera**: sul bordo della pellicola compaiono le scritte del produttore, come le stampava
  in fabbrica: marca (EASTMAN prima del 1990, poi KODAK; FUJI, AGFA, ORWO…), codice della pellicola nel formato
  (5219 in 35 mm, 7219 in 16 mm), NITRATE FILM, SAFETY FILM o ESTAR secondo il supporto, numero progressivo con i
  simboli della data; dal 1990 il KeyKode con il codice a barre; sulle pellicole foto i numeri dei fotogrammi. Scure
  sul negativo; sulla copia il bordo resta chiaro e porta le scritte scure della pellicola da stampa. La luce dello scanner ha un alone intorno alle perforazioni, una
  riga luminosa sul taglio della base (più sul poliestere), cala un poco verso gli angoli; ogni perforazione è
  fustellata con qualche micron di tolleranza. Nuovo *Overscan della scansione*: quanto margine si prende oltre il
  quadro o la larghezza della pellicola.
- **Creative, colonna sonora sulle copie**: nella scansione da bordo a bordo di una copia 35 mm o 16 mm compare la
  colonna sonora, con le misure SMPTE: la pista ottica tra immagine e perforazioni (a densità variabile fino agli anni
  '50, poi ad area variabile; due piste Dolby Stereo dal 1976), dal 1993 Dolby Digital tra le perforazioni, il codice
  DTS accanto all'immagine e l'SDDS sui due bordi; dal 2004 la pista ciano delle copie a colori. In 35 mm l'immagine
  si restringe al formato Academy accanto alla pista; la copia 16 mm ha una sola fila di perforazioni. Super 8 e
  16 mm possono avere la pista magnetica. Nuovo menu *Colonna sonora della copia* (secondo l'epoca e il formato, o
  scelta a mano). Fuori dalla zona stampata la copia è chiara, come sulle copie vere.

## Log MetaRaw 4.3.0

- **Creative, supporto della pellicola**: puoi scegliere nitrato, diacetato, triacetato o poliestere, oppure lasciarlo
  decidere in base all'anno e al formato della pellicola. Il *Degrado del supporto* cambia con il materiale:
  - nitrato: l'immagine sbiadisce verso l'ambra, a macchie che partono dai bordi;
  - acetato (sindrome dell'aceto): cristalli e più oscillazione in stampa e in proiezione;
  - poliestere: resta com'è.
- **Creative, scansione con perforazioni e mascherino**: nuova *Inquadratura della scansione*, con tre scelte:
  - il quadro;
  - il quadro con i bordi del mascherino;
  - la pellicola da bordo a bordo, con le perforazioni bianche, le interlinee e i quadri vicini.
  Le misure sono quelle vere di ogni formato, dal Super 8 all'IMAX, foto comprese. Il *Mascherino della cinepresa*
  può essere squadrato, arrotondato o limato aperto fino alle perforazioni. L'oscillazione in ripresa muove il quadro
  rispetto alle perforazioni.
- **Creative, il negativo com'è**: una nuova uscita mostra il negativo colore sviluppato in trasparenza, con i colori
  complementari sulla maschera arancione e la sua grana.
- **Creative, pellicole per formato**: con una cinepresa scelta, il pannello propone solo le pellicole fatte nel suo
  formato, di tutti i produttori, con il codice di quel formato (una 16 mm mostra Vision3 500T 7219, non 5219). I
  listini completi per produttore restano a una spunta, *Tutte le pellicole, per produttore*. Una cinepresa con un solo
  formato non mostra più la scelta del formato. I grade salvati non cambiano.
- **Creative, corretto un crash**: scegliere come supporto di visione il proiettore Super 8, il Trinitron, il plasma o
  il primo LCD chiudeva Resolve (mancava il testo «Come si vede» di quei supporti). Un test ora controlla ogni voce.
- **Creative, oscillazione della pellicola rifatta**: non più una sinusoide regolare ma tre cause separate, ognuna con
  il suo carattere.
  - *Ripresa* (spunta e ampiezza): la griffa sbaglia a ogni fotogramma in verticale, il pattino fa derivare di lato.
  - *Stampa*: ogni passaggio in stampatrice aggiunge una deriva lenta (una copia di distribuzione ne ha tre).
  - *Proiezione* (spunta e ampiezza, su sala e proiettori): in sala il rocchetto ripete il salto ogni 4 fotogrammi; i
    proiettori 16 mm e Super 8 a griffa sbagliano a ogni fotogramma e muovono tutta la pellicola.
- **Creative, pelo nel finestrino**: in ripresa un pelo o un ricciolo d'emulsione entra da un bordo del finestrino e
  resta per tutta l'inquadratura, tremando appena. Quanto spesso dipende dalla cinepresa (Pathé e Krasnogorsk spesso,
  Arri 435 e IMAX quasi mai); la misura è reale (pelo 60-90 µm, ricciolo 0,1-0,25 mm), quindi pesa di più nei formati
  piccoli. È luce tolta prima della curva: resta scuro anche dopo stampa e scansione.
- **Creative, console come dispositivo di riproduzione**: NES e Master System (8 bit), Mega Drive e Super Nintendo
  (16 bit), PlayStation e Saturn (32 bit), ognuna sul televisore a tubo di casa. L'immagine diventa il quadro della
  console (risoluzione, 4:3, bordo) con i suoi colori: la tavolozza del NES ricavata dal suo segnale, 2 bit del Master
  System, i livelli del DAC del Mega Drive, 5 bit di SNES e Saturn, la retinatura della PlayStation; 240 righe con le
  righe nere fra l'una e l'altra.

## Log MetaRaw 4.2.0

- **Log MetaRaw Audio** (nuovo, VST3 per Fairlight su Mac e Windows): due plugin per il suono d'epoca.
  - *Ripresa*, sulle tracce: registratore (Geloso G.257, Nagra III e 4.2, Uher 4000 Report-L, Ampex 350, Studer J37 e
    A80, Revox A77, Philips EL 3300, Portastudio 144, Walkman Pro, Auricon, Ektasound, Handycam, fonografo Edison,
    registratore a filo), microfono (di serie o RCA 44, U 47, C12, Shure 55, SM58, MKH 416…), supporto e riduzione rumore.
  - *Mix e supporto*, su bus e master: banco (RCA BC-2B, EMI REDD.51, Neve 8078, SSL 4000 E, Mackie CR-1604), supporto
    (nastro ¼" per velocità, cassette, 78/45/33 giri, VHS, Video8, U-matic, banda ottica, Super 8, radio, telefono),
    riversaggi in più copie e ascolto (radio a valvole, transistor, juke-box, TV, sala).
  - Ogni stadio ha un interruttore; Saturazione, Rumori, Wow e flutter, Dry/wet e Uscita regolano il risultato. I valori
    sono stime da tarare a orecchio.
- **Installer a componenti**, come quello di Resolve: Log MetaRaw (script e nodi Color) è sempre installato; Stabilize e
  Motion Blur (Mac) e l'audio per Fairlight sono spuntati di serie e si possono togliere (Mac: «Personalizza»; Windows:
  «Scegli i componenti»).

- **Creative, Ingresso (IDT)**: oltre a DaVinci WG/Intermediate, S-Log3, S-Log2 e ACEScct ora anche Rec.709, ACEScg,
  ACES2065-1 e Cineon, per usarlo anche dopo un grade. Rec.709 si legge con la curva BT.709, quindi il grigio di un
  grade (0,41) diventa il 18% della pellicola. Cineon: nero a 95, bianco a 685, grigio a 468. Gli ingressi di Noise e
  Log MetaRaw non cambiano.
- **Creative, Supporto di visione**: ogni supporto ha la sua risposta, oltre alla geometria.
  - Gamma del dispositivo e nero proprio in stile BT.1886, che alza le ombre ma non i bianchi.
  - Luce della stanza e luminanza: sotto i 100 nit si percepiscono meno colore e meno contrasto.
  - Bianco in K, con l'occhio adattato in gran parte.
  - Colore, overscan e stanza: al buio il contrasto si percepisce minore.
  - La carta ha un gamut più piccolo che comprime i colori saturi.
  - Tubo PAL a 7500 K, NTSC giapponese a 9300 K con colore spinto, sala a 48 nit al buio, proiettore di casa a 15 nit e
    3200 K.
- **Pannello del supporto**: scegliere *Proiettato o visto su* (gruppo *Proiezione e visione*) carica i valori del supporto nei comandi qui sotto (Gamma, Contrasto,
  Luce della stanza, Luminanza, Stanza, Bianco, Colore, Overscan), che poi si possono cambiare. Si vedono solo le righe
  utili per quel supporto, e la riga «Come si vede» lo descrive. *Azzera comandi* riporta i valori del supporto. Un grade
  salvato con la 4.1.0 usa i valori del suo supporto. I numeri sono stime da tarare.
- **Creative, preset per dispositivo**: in cima al pannello (gruppo *Dispositivo e pellicola*) si sceglie che cosa ha
  ripreso l'immagine, poi il modello con il suo nome commerciale.
  - Cinepresa o fotocamera a pellicola: 25 macchine, dalla Pathé-Baby alla IMAX, con Bolex, Krasnogorsk-3, Arri 16SR,
    Aaton, Mitchell, Konvas, Panaflex, Arri 435, Todd-AO, Leica, Hasselblad. La macchina carica formato, instabilità del
    quadro, sfarfallio e carattere dell'obiettivo (vignettatura, aberrazione, diffusione), che restano modificabili.
  - Poi il produttore (Kodak, Fujifilm, Agfa, ORWO, Svema e Tasma, Ilford, Ferrania, Gevaert, Ansco, DuPont, CineStill,
    Lomography, Konica) e la pellicola vera: 118 pellicole, dal Vision3 500T al Kodachrome 40, dalla Double-X alla
    Pancro 30. Ognuna ha la sua grana, saturazione, contrasto, alone e dominante.
  - Un rigo dice i formati della cinepresa, dove è stata prodotta la pellicola e se in quel formato non è mai esistita.
  - Videocamera analogica (10 modelli, da Betacam SP a VHS-C e Hi8), cinema digitale (Alexa, F900, 5D Mark II, DVX100,
    VX1000) e telefoni e compatte (iPhone 3GS, PowerShot, webcam, GoPro, iPhone 15 Pro): per ora usano le tabelle di
    video e digitale esistenti.
  - *Processo a mano* è il pannello di prima, con tutti i procedimenti; i grade salvati prima restano identici.
  - Tre interruttori per le pellicole: *Curva e contrasto*, *Colore*, *Grana e texture*. Con solo la grana accesa il
    video resta com'è e prende la grana di quella pellicola su quel formato. I numeri sono stime da tarare, non profili
    misurati.
- **Creative, nastro analogico emulato**: VHS, S-VHS, Betamax, Video8, Hi8, U-matic, Betacam SP e 1 pollice non sono
  più filtri sull'immagine ma il segnale rifatto riga per riga come lo registra e lo rilegge il videoregistratore.
  - Pre-enfasi e clip del modulatore FM: i bordi grandi escono morbidi, i dettagli piccoli restano.
  - Filtri causali: sbavature, ringing e colore stanno a destra del bordo, come sul nastro.
  - Rumore FM a grana orizzontale, diverso per ogni riga di campo, tarato sul rapporto segnale/rumore del formato.
  - Colore sotto-portante (colour-under) morbido e in ritardo, con rumore e tinta che trema con il jitter.
  - Un solo errore di timebase muove le righe, la banda del cambio testina in basso e la piega in alto.
  - Dropout che restano per più campi e salgono nel quadro, coperti dalla riga sopra e senza colore.
  - Usura, Cambio testine, Instabilità, Rumore, Sbavatura colore e Nitidezza guidano le stesse grandezze fisiche.
- **Creative, sensore della videocamera** (gruppo *Segnale*, caricato dal modello di videocamera): tubi, CCD e MOS.
  - Tubi (Plumbicon, Saticon, vidicon, Newvicon): l'immagine ricorda i 3 quadri prima. La scia si vede nelle ombre e
    nei mezzitoni, le luci forti in movimento lasciano code di cometa sature; nel Plumbicon degli anni '70 la scia è
    più rossa, con bias light e ACT quasi sparisce. I tubi a strisce delle camere di casa trasformano i dettagli fini in
    chiazze di colore e il vidicon fa le alte luci verdi.
  - CCD: la striscia verticale sopra e sotto le luci fortissime (sole, fari), rosata nelle camere a un chip.
  - MOS: un disegno fisso di righe.
  - Comandi *Sensore*, *Scia del tubo*, *Code di cometa*, *Smear del CCD*; tre modelli nuovi (Panasonic WV-3110,
    PK-958, Ikegami HL-79E). Con *Processo a mano* il sensore parte da *Nessuno*: i grade di prima non cambiano.
- **Creative, digitali e telefoni emulati per modello**: ogni camera digitale scelta per modello rifà la sua catena.
  - L'immagine passa alla dimensione del sensore (176x144 del RAZR, 480 righe del 3GS e del MiniDV), con aliasing
    dove la camera saltava righe (5D Mark II, Pocket senza filtro ottico), poi torna alla dimensione del quadro.
  - Nitidezza dell'elaborazione interna prima del codec, poi blocchi 8x8 con le tabelle JPEG e colore sottocampionato
    (4:2:0, 4:2:2, 4:1:1 del DV): blocchi, aloni e colore impastato dei primi telefoni.
  - *Compressione* e *Nitidezza elettronica* guidano qualità del codec e nitidezza; la riga *Come si vede* dice
    sensore, codec e colore del modello.
  - Modelli nuovi: RED One, Canon C300, Blackmagic Pocket, Lumix GH2, Motorola RAZR V3, Sony Ericsson K800i, Nokia
    N95, Flip UltraHD, Kodak Zi8. Il digitale *a mano* resta quello di prima.
- **Creative, Riversato su** (gruppo *Proiezione e visione*): il risultato rifatto come copia su un altro supporto,
  con i difetti di quel supporto sopra quelli dell'originale (grana sopra grana).
  - Telecinema su VHS (casa) o su Betacam SP (televisione), copia VHS di terza generazione, kinescopio su 16 mm
    bianco e nero (anni '50), film-out su 35 mm (negativo e stampa).
  - La copia si guarda poi sul supporto scelto in *Proiettato o visto su*. Non vale con Uscita Log. Nessuno = come
    prima.
- **Creative, Ottica** (gruppo della texture): 14 obiettivi d'epoca, tra cui Cooke Speed Panchro, Zeiss Super Speed,
  Canon K35, Baltar, Angénieux 25-250, Panavision C e G, LOMO e Kowa anamorfici, Helios 44, Jupiter-9,
  Super-Takumar al torio, Petzval e ottica da telefono.
  - Ogni ottica carica nei comandi distorsione, bordi morbidi, vortice, velo, striscia anamorfica, vignettatura,
    aberrazione e diffusione, e porta il colore del suo vetro e dei suoi riflessi.
  - Comandi nuovi: *Distorsione*, *Bordi morbidi*, *Vortice*, *Velo* e *Striscia anamorfica*. Nessuna ottica = come
    prima. I valori sono stimati, da tarare.
- **Creative, Proiettato o visto su**: quattro supporti nuovi.
  - Proiettore Super 8: lampada calda, centro più chiaro, sfarfallio a 18 fps, quadro che balla, angoli arrotondati.
  - Televisore Trinitron: strisce continue e i due fili scuri orizzontali.
  - Televisore al plasma: formicolio nelle ombre.
  - Primo schermo LCD: nero bluastro, scia dei pixel lenti, bianco freddo e bande da 6 bit.
  - Il proiettore domestico di prima ora si chiama *16 mm*. I supporti già scelti non cambiano.

## Log MetaRaw 4.1.0

- **Log MetaRaw Creative** al posto del Detail (stesso posto nel bundle, icona numero 5): sviluppo creativo con un
  solo motore che rifà il procedimento. 16 processi: negativo colore e stampa (14 pellicole, anche Sovcolor, ORWO,
  Svema, Gevacolor; uscita Log = scansione del negativo), invertibile, bianco e nero (sensibilità e filtro di presa),
  Technicolor tre strisce e due colori, Autochrome, Dufaycolor, tre lastre e Kinemacolor (pose in sequenza che
  leggono i fotogrammi successivi), dagherrotipo, collodio, carta salata e albumina, cianotipia, platino, video
  analogico (11 formati) e camere digitali d'epoca (10). Formati da 8 mm a IMAX 15/70. Il pannello mostra solo i
  comandi del processo scelto. CPU e Metal. Zonale, Split grade, Texture, Clarity e Dehaze non ci sono più: un grade
  salvato con il Detail si apre come un Creative nuovo. I numeri sono stime dalle ricerche in `docs/creative/`, da
  tarare su riprese vere; non ancora provato in Resolve, Metal verificato solo dai test della CI macOS. Dettagli:
  `docs/CREATIVE.md`. Guide, README nelle 5 lingue e wiki aggiornati.
  Poi: 6 negativi, 3 invertibili e 3 B/N in più; 4 positivi nuovi (anche con argento trattenuto); **Generazione**
  (copia campione, di distribuzione da interpositivo e internegativo, riduzione 16 mm, controtipo) con la grana dei
  duplicati e la **grana della stampa**; **Supporto di visione** dopo l'uscita: sala, proiettore di casa, televisore a
  tubo PAL e NTSC, monitor broadcast, console portatile LCD verde, carta fotografica. Motore più veloce: sorgente
  decodificata una volta, sfocature con meno esponenziali, video analogico circa 3 volte più rapido sulla CPU.
  Poi: i duplicati perdono nitidezza; bagliore del vetro e dell'obiettivo attorno alle luci; la console tiene la scia
  del fotogramma precedente; pannello più pulito (righe senza effetto nascoste, Azzera comandi in alto, «Visto su»).

## Log MetaRaw 4.0.4

- **Motion Blur, grana del sensore preservata**: la scia non spalma più la grana (nella realtà il rumore appartiene al
  pixel, non all'oggetto che si muove). Il nodo misura il rumore del fotogramma nelle zone piatte e restituisce solo
  quella grana fine dove ha aggiunto mosso; bordi e dettagli restano mossi. Su clip già pulite dal Noise l'effetto è
  nullo. Prima le zone in movimento sembravano lisce, "di plastica", accanto a quelle ferme.

## Log MetaRaw 4.0.3

- **Noise si attiva come Log MetaRaw**: se Resolve passa al nodo uno spazio colore che il nodo non conosce (DaVinci
  YRGB e altri), ora vale la codifica della camera letta dalla clip, come in Log MetaRaw. Prima il nodo restava
  neutro con «ingresso non riconosciuto» anche su clip già lette dallo script (segnalato su una FX6). Se resta
  neutro, la riga Noise dice il nome che Resolve ha dato.
- **Rileggi metadata in cima al pannello Noise**: il tasto (prima *Leggi dati camera*, nel gruppo Profilo) sta sotto
  la riga Noise, con lo stesso nome e lo stesso comportamento di Log MetaRaw: rilegge il file, scrive nel Media
  Pool, riporta *Ingresso (IDT)* ad Automatico e riattiva il nodo.

## Log MetaRaw 4.0.2

- **Noise, zona campione** (come Neat Video): spunta **Mostra campione**, trascina nel viewer i due angoli del
  riquadro giallo e nero su una zona piatta (cielo, muro, fuori fuoco) e premi **Usa il campione**. Il nodo misura
  lì il rumore vero, banda per banda, e corregge il profilo della camera; le altre luminosità seguono la curva della
  camera. Una zona troppo piccola, bruciata o con dettaglio è rifiutata e la riga Da dice perché. Il profilo resta
  automatico dai metadata finché non usi il campione.
- **Noise, pannello più semplice**: in vista Profilo, campione, Livello rumore, Forza (Luminanza, Colore,
  Fotogrammi, Preserva dettaglio) e Vista; bande, ombre, pelle, forza temporale, ingresso e Misura dal fotogramma nel
  gruppo **Avanzate**, chiuso. I progetti salvati si riaprono con gli stessi valori.
- **Noise, taratura automatica**: se la clip non ha ancora i dati, il nodo li riprende da solo appena un altro nodo
  o lo script li registra.
- **Noise su GPU più leggero**: la soglia legge i coefficienti già calcolati (metà delle letture) e ogni canale
  risparmia due passate sull'intera immagine. Risultato identico alla CPU (verificato in CI); tempi in Resolve da
  provare.
- **Motion Blur più veloce**: chiede a Resolve solo i fotogrammi accanto (prima ne chiedeva 3 per lato, quindi
  Resolve calcolava 7 fotogrammi a monte, Stabilize compreso, per ognuno). Il contesto lontano si legge solo quando
  serve. Su Mac i buffer Metal restano pronti anche con più render in parallelo. Il calcolo è lo stesso. Da
  provare in Resolve.

## Log MetaRaw 4.0.1

- **Noise legge i dati camera**: nuovo tasto **Leggi dati camera** nel gruppo Profilo del rumore, come Rileggi
  metadata di Log MetaRaw: rilegge dal file camera, ISO, codec, bitrate e formato, li scrive nel Media Pool e
  aggiorna il profilo Automatico. All'apertura del pannello il nodo avvia da solo la lettura se la clip non ha
  ancora i dati. Prima il nodo usava solo i dati già registrati da Log MetaRaw, e quelli scritti dalle versioni
  precedenti non avevano i campi del rumore: ora sono considerati vecchi (record versione 7) e vengono riletti.
  La riga Da dice perché mancano i dati quando la lettura non riesce.

## Log MetaRaw 4.0.0

- **Log MetaRaw Noise**, terzo nodo: riduzione rumore con il profilo della camera e del formato (Sony FX6, FX30,
  iPhone 17 Pro, DJI Osmo Action 4 e 5 Pro, più le curve delle altre camere). Temporale con compensazione del
  movimento (±1-3 fotogrammi, automatico per formato) e spaziale per bande, luminanza e colore separati, più forte
  dove la camera è più rumorosa. Misura del rumore dal fotogramma, vista del rumore rimosso, protezione dettaglio e
  pelle, **Salta Noise ovunque** per lavorare veloce (si riaccende alla riapertura di Resolve). Va prima di Log
  MetaRaw. Su Mac gira tutto su GPU Metal (temporale e spaziale), altrove su CPU. Soglia sul vicinato dei
  coefficienti: più rumore tolto e più dettaglio tenuto della soglia sul singolo coefficiente. Non ancora provato
  in Resolve. Dettagli: `docs/DENOISE.md`.
- **Maschera rumore rimossa** dal nodo Develop (gruppo, controlli e calcolo): anche come nodo maschera (3.2.1) in Resolve
  l'immagine restava strana. Il modello del rumore per camera (ISO nativi, EI, codec) passa al nodo
  Noise. I progetti salvati con la maschera accesa dovrebbero riaprirsi con il nodo che sviluppa (non provato).
- **Guide** (10 pagine, prima pagina di sintesi): tolta la pagina della maschera, nuova pagina su Noise, Stabilize e
  Motion Blur, schema della catena con i 5 nodi numerati. README nelle 5 lingue, wiki e crediti (Gyroflow) aggiornati.
- **Acquisizione profonda (IMU)**, nuova spunta nella finestra (e `--deep` da riga di comando): con Mecena Motion
  installato, ogni clip letta passa anche da `mecena-clipdb`, che salva giroscopio, accelerometro, orientamento,
  tempo di lettura del sensore e obiettivo di ogni fotogramma nel **MecenaClipDB**, lo stesso database che legge
  Mecena Stabilize. Tutte le camere che Gyroflow conosce (Sony, DJI, GoPro…). Senza Mecena Motion la clip si legge
  come prima, con un avviso. Più lenta: limite 180 s per clip.
- **Un solo pacchetto**: i sorgenti di Mecena Motion (Stabilize, Motion Blur, `mecena-clipdb`, script
  Mecena ClipDB) entrano nel repository in `motion/`, e il pkg di Log MetaRaw per macOS li compila e li installa
  insieme. Stabilize e Motion Blur compaiono nella categoria OpenFX **Log MetaRaw**. Solo Mac con Apple silicon. Il
  disinstallatore toglie anche Mecena Motion e lascia il MecenaClipDB.
- **Ordine dei nodi sulle icone**: in cima a ogni icona una timeline di 5 tappe indica dove mettere il nodo: 1 Noise,
  2 Stabilize, 3 Motion Blur, 4 Log MetaRaw, 5 Detail.

## Log MetaRaw 3.2.1

- **Maschera rumore, correzione**: in Resolve il nodo con la maschera accesa mostrava un'immagine strana (a rilievo),
  perché Resolve usa l'alpha di un plugin come key del suo stesso nodo: dove l'alpha è 0 ripassa l'ingresso log, dove
  è 1 l'immagine sviluppata. Ora con Maschera su Automatica o Personalizzata il nodo diventa un **nodo maschera**:
  non sviluppa, passa l'immagine che riceve identica (bit per bit, verificato dai test) e scrive solo l'alpha. Uso:
  una copia del nodo Log MetaRaw (stesso EI) messa prima di quello che sviluppa, con la maschera accesa; la sua uscita
  alpha va all'ingresso key del nodo con Neat Video. Il nodo che sviluppa resta con la maschera spenta e non cambia.

## Log MetaRaw 3.2.0

- **Maschera rumore** (nodo Develop, gruppo nuovo): scrive nel canale alpha le zone dove la camera ha rumore all'EI
  scelto, per far lavorare Neat Video solo lì. Automatica (soglia per camera, ISO nativo, doppio ISO e codec:
  ProRes RAW e 8 bit la anticipano di mezzo stop) o Personalizzata (Inizio e Sfumatura); ogni stop di EI sopra il
  nativo la avvicina di uno stop al grigio. *Vedi maschera* la mostra. Colori invariati bit per bit. Dati e fonti:
  `docs/NOISE.md`. **Non provato in Resolve**: il collegamento alpha → key del nodo Neat Video.
- **DJI D-Log M, nuova curva e nuovo gamut**: la curva è la misura della Osmo Action 6 con ColorChecker (tabella a
  17 nodi, grigio 18% a 0.414 invece di 0.400, luci fino a +4,1 stop invece di +3,7); il gamut è quello che implica la
  LUT DJI della Action 6. Le clip D-Log M cambiano: medi circa 0,1 stop più scuri, luci alte più aperte, colori
  diversi (verdi meno spinti, blu più). Misura di una sola camera: per le altre D-Log M è la stima migliore, non una taratura (`docs/DJI_LOG.md`).
- **Tone mapping con uscita di scena**: con un rendering (ACES 2.0, Filmico, OpenDRT...) Spazio colore e Gamma di
  scena come DaVinci WG / DaVinci Intermediate non vengono più sostituiti da Rec.709 / Gamma 2.4. L'immagine resa per
  Rec.709 viaggia in quella codifica, per passarla ad altri plugin (Dehancer, ...): un CST verso Rec.709 / Gamma 2.4
  senza tone mapping la riporta identica. Uscite di schermo (Rec.709, P3, Rec.2020) invariate bit per bit.
- **Guide illustrate**: guida italiana e inglese riscritte in 10 pagine, con una prima pagina che riassume tutte le
  funzioni, grafici calcolati dai modelli del programma (`tools/make_guide_figures.py`) e spiegazioni scientifiche.
  README, wiki e crediti aggiornati.

## Log MetaRaw 3.1.2

- **DJI D-Log M**: curva di Thatcher Freeman confermata dall'asse neutro della LUT ufficiale DJI (usata come
  riferimento, non applicata). Nuovo `tools/lut_gamut.py` per ricavare le primarie da una LUT log → Rec.709; il gamut
  resta la stima di Freeman, più tenue di quello ricavato dalla LUT.

## Log MetaRaw 3.1.1

**Non provato in Resolve, Metal non eseguito** (parità CPU/modello verificata dai test).

### Uscita: tone mapping e gamut espliciti

- **Tone mapping** (era *Rendering display*, stesso parametro): Nessuno (CST), ACES 2.0, Luminanza (stile DaVinci),
  Filmico, ACES 1.3, OpenDRT. La compressione del gamut che ognuno aveva incorporata ora è visibile e si sceglie:
  - **Compressione gamut** (come *Gamut Compress Type* del Color Space Transform): Nessuna, ACES riferimento (RGC di
    ACES 1.3), ACES parametrica (soglie e limiti per ciano, magenta, giallo e potenza; i default sono il riferimento).
    In AP1, prima del tone mapping.
  - **Mappatura gamut** (come *Gamut Mapping Method*): Nessuna, Compressione saturazione: i colori vicini e oltre il
    bordo del gamut di uscita rientrano con la stessa tinta invece di tagliarsi canale per canale. Funziona anche con
    Nessuno (CST): su una V-Log verso Rec.709 il 28% dei pixel (non neri) di una clip di prova aveva un canale negativo.
  - Scegliere un tone mapping propone la coppia che aveva prima (Luminanza e Filmico: RGC + saturazione; ACES 1.3: RGC;
    gli altri: nessuna). **I nodi salvati restano identici**: al primo caricamento ricevono la coppia del loro
    rendering (versione delle impostazioni 7).
- **Correzione: con un tone mapping l'uscita è sempre uno schermo.** Con Gamma = Rec.709 (la curva di camera BT.709)
  la luce di schermo veniva codificata con l'OETF e il grigio 18% usciva a 0,29 invece di 0,38-0,39: immagine scura.
  Ora Rec.709 vale Gamma 2.4 (BT.1886); una curva o un gamut di scena (DaVinci, Linear, log, S-Gamut, ACES) diventa
  Rec.709 / Gamma 2.4 e *Rilevato* lo dice. Cambia l'aspetto dei nodi 3.1.0 che avevano quella scelta.
- *Rilevato* avvisa quando Resolve gestisce il colore (RCM, ACES) e un tone mapping è attivo: Resolve applica dopo il
  nodo la sua trasformazione d'uscita e l'immagine verrebbe trasformata due volte.
- Verificato: il grigio 18% di S-Log3, V-Log, Apple Log, DaVinci Intermediate e ACEScct esce a 0,383 (ACES 2.0,
  Luminanza, Filmico) e 0,390 (ACES 1.3) in Rec.709 / Gamma 2.4, i valori delle Output Transform ACES.

### Correzioni

- False color esposizione, correzione: sulle curve che finiscono sotto +5,5 stop (Rec.709, sRGB, gamma, HLG, F-Log,
  D-Log M) un bianco bruciato restava grigio o verde. Ora è rosso un canale in cima alla curva d'ingresso, giallo
  entro ¼ di stop, a qualunque EI; le viste di temperatura e tinta lo lasciano grigio. S-Log3, V-Log, Apple Log e le
  altre curve lunghe non cambiano.
- *Rileggi metadata* non sgancia più la clip: una rilettura lenta (oltre 2 s) o non riuscita lascia il nodo con i
  valori che aveva, invece di renderlo neutro.
- **File danneggiati o di altri modelli DJI:** un campo `djmd` di tipo o valore inatteso (modello numerico, numero
  troncato, NaN, ISO o Kelvin fuori scala) perde solo quel valore invece di dare *errore* sulla clip; un messaggio
  danneggiato costa millisecondi, non secondi. Una chiave QuickTime non testuale o un XML con DTD (entità) vengono
  ignorati. Una riga che lo script non sa comporre conta come errore di quella clip, senza fermare la lettura.
- **Panasonic più leggera:** il DC-S5 riserva 10 MB vuoti dentro `moov`; la lettura li salta (1,3 MB invece di 10,5
  MB per clip).

## Log MetaRaw 3.1.0

**S-Log MetaRaw diventa Log MetaRaw** e legge le camere oltre a Sony. Nomi interni, id dei nodi e cartelle restano gli
stessi: i progetti salvati si aprono uguali. Lo script di menu si chiama ora *Log MetaRaw*; gli installer tolgono quello
vecchio. Dettagli e fonti: `docs/CAMERAS.md`.
**Non provato in Resolve, Metal non eseguito.** La curva D-Log M è un fit della comunità, non una formula DJI.

### Uscita

- **Rendering display** (gruppo Uscita del Develop): come la scena diventa immagine per lo schermo, al posto del
  taglio netto della conversione diretta. *Nessuno (CST)* resta il default: i nodi salvati non cambiano.
  - **ACES 2.0**: Output Transform SDR 100 nit, gamut limite Rec.709, bianco D65 (stessi valori del built-in di
    OpenColorIO 2.6 entro 1e-4, verificato dai test anche su luci molto forti e colori fuori gamut).
  - **Luminanza (stile DaVinci)**: curva sulla luminanza con tinte conservate, compressione della saturazione nel gamut
    dello schermo e passaggio al bianco nelle luci. Approssima il tone mapping e gamut mapping *DaVinci* del Color Space
    Transform: la formula di Resolve non è pubblica, il risultato non è identico.
  - **Filmico**: curva per canale su un gamut ristretto, come una pellicola (idea di AgX, curva di ACES 2.0 /
    OpenDRT): le luci sature sfumano nel bianco senza bande, grigio 18% a 10 nit.
  - **Vibrance luci** (0-100, default 0): dopo il rendering ridà colore alle luci chiare e poco sature (cieli
    sovraesposti) senza spingere quelle già sature (LED); luminosità invariata, nessun canale oltre il bianco.
  - Con un rendering, Spazio colore e Gamma sono quelli dello schermo; su Timeline il nodo scrive Rec.709 / Gamma 2.4.
    Il nodo Detail va messo prima.
  - **ACES 1.3 · Gamut Compress**: Reference Gamut Compression, RRT e ODT Rec.709 100 nit (stessi valori di OpenColorIO
    entro 1e-5, verificato dai test).
  - **OpenDRT**: OpenDRT v1.1.0 di Jed Smith (GPL-3), look Standard, Rec.1886 100 nit, surround dim, parametri fissi.
    È un port del DCTL: stessi valori del DCTL originale compilato in C++ entro 5e-6, verificato dai test; non
    confrontato in Resolve.

### Lettura

- **Camere tarate su clip reali:** Panasonic DC-S5 (V-Log/V-Gamut, ISO, Kelvin), iPhone 17 Pro con Blackmagic Camera
  (Apple Log 2, ISO, Kelvin, tint, shutter, diaframma), DJI Osmo Action 5 Pro (D-Log M dal modo colore della traccia
  `djmd`, ISO, shutter e Kelvin fotogramma per fotogramma, con le variazioni durante la clip).
- **Lettura compatibile** per le camere non tarate: il nome del profilo (V-Log, F-Log/F-Log2, N-Log, C-Log2/3, LogC3/4,
  Log3G10, Film Gen 5, D-Log, HLG) cercato nei metadata; altrimenti la descrizione colore del codec. Lo script e il
  nodo dicono quale lettura è stata usata (tarata, compatibile, stimata).
- File **MOV, MPG, MTS/M2TS** accettati da script e nodo. Un file senza camera né profilo (registratore esterno, DV)
  lascia al nodo la via *Senza metadata*.
- **Script in Resolve** per tutte le camere: produttore, modello, seriale, firmware, ISO, Kelvin, tint, shutter,
  diaframma, lente, Gamma Notes e Color Space Notes, parole chiave e note di camera. Un file senza camera non viene più
  segnato come Sony e non riceve Data Level né Input Color Space; HLG imposta *Rec.2100 HLG* quando è chiesto.

### Plugin

- Ingresso: 14 curve e 9 gamut nuovi nei menu Spazio colore / Gamma (V-Log, Apple Log, D-Log M, D-Log, F-Log, F-Log2,
  N-Log, C-Log2, C-Log3, LogC3, LogC4, Log3G10, BMD Film Gen5, HLG; V-Gamut, Apple Wide Gamut, D-Gamut, Cinema Gamut,
  ARRI WG3/WG4, RED WG, BMD WG Gen5, DJI D-Log M stimato).
- Una clip Sony non log (Rec.709 da handycam) ora si sviluppa come video Rec.709 invece di lasciare il nodo neutro.

## Log MetaRaw 3.0.0

Versione maggiore: il nodo Detail diventa un laboratorio con tre metodi della camera oscura (**Zonale**, **Split
grade**, **Unito**), ognuno in tre fasi, e il pannello del nodo S-Log MetaRaw (Develop) è riorganizzato.
**Incompatibilità:** le modalità Standard e Cinematografico del Detail non esistono più; i nodi Detail salvati con la
2.4.0 si aprono come Zonale e cambiano aspetto. I nodi del Develop restano identici.
**Non provato in Resolve, Metal non eseguito** (la parità CPU è verificata dai test). La formula del Grado, i percentili
della Misura automatica e i limiti dello sviluppo sono ipotesi di questa implementazione, non verificate col BTZS né su
stampe vere. Le schermate del wiki (`09`, `14`, `16`) mostrano ancora i pannelli vecchi.

### Plugin

- **Ripresa** è un gruppo: Decodifica, Bilanciamento, Temperatura, Punto bianco, Tint, Esposizione (EI). La casella
  *False color* sta sopra Temperatura e sotto Tint ed Esposizione, con la scritta corta.
- **Punto bianco**: parametro colore con il contagocce di Resolve. Il colore scelto diventa neutro: Temperatura e Tint si
  ricavano con la stessa matematica del render (testata: il render del colore scelto esce neutro).
- **Spazio colore** sostituisce Avanzate, in tre sottogruppi: **Ingresso** (Spazio colore e Gamma separati, Rilevato,
  *Ripristina da camera*; Data level, Livello, *Ripristina da clip*), **Senza metadata**, **Uscita** (Spazio colore,
  Gamma, Dimensione LUT, Esporta LUT).
- **Toni** mostra Highlights, Bianco, Soft Clip e Saturation. Contrast, Shadows, Whites, Blacks, Vibrance e le Zone
  compaiono se il nodo le usa già o con *Mostra tutti i controlli*: nessun valore salvato cambia e l'immagine resta identica.
- **I nodi salvati restano identici.** I nomi dei parametri non cambiano. «Ingresso nodo» (una lista unica) è sostituito
  da due scelte: al primo caricamento il valore vecchio riempie Spazio colore e Gamma (versione delle impostazioni 6).
- **Clip spostata o ricollegata**: se nome e dimensione del file coincidono, Exposure e White Balance restano dove li hai
  lasciati (prima tornavano ai valori di camera perché cambiava il percorso).
- **Copia e incolla del nodo su un'altra clip**: Esposizione resta di quanti stop sopra o sotto l'EI della camera
  (non l'EI assoluto, che sposterebbe l'immagine se la camera è diversa); il bilanciamento *As shot* segue la camera
  nuova, uno *Custom* o un preset resta com'è. Toni, Zone, Spazio colore e Uscita passano invariati.

- **Detail, eliminate Standard e Cinematografico** (senza migrazione): il Detail ha ora le
  modalità Zonale, Split grade e Unito. Spariscono il gruppo Cinematografico (rapporto di luce, soggetto
  viso o paesaggio) e le Zone locali. I nodi salvati con Standard o Cinematografico si aprono come Zonale e cambiano
  aspetto; i valori dei comandi eliminati vengono ignorati.
- **Detail, Split grade** (stampa a due esposizioni): seconda modalità, con le sue fasi (*1 · Esposizioni*,
  *2 · Locale*, *3 · Presenza*) e la Guida. Misuri Ombra e Luce come nella Zonale; **Luci morbide** (esposizione
  morbida, grado 0) porta le luci sulla zona VIII e **Ombre dure** (grado 5) le ombre sulla III, in stop; il **Grado**
  esce dalla pendenza (formula da verificare su stampe vere).
  - **Unione**: *Curva* (una curva, pendenza dal rapporto) o *Due strati* (carta con strato morbido e duro, a ogni luce
    il più basso dei due).
  - **Provino**: la stessa immagine in celle con esposizioni diverse (strisce, matrice morbida × dura, unioni a
    confronto); **Usa la cella** porta quelle esposizioni nel nodo.
- **Detail, Unito** (Split grade + Auto zone + BTZS): terza modalità. **Misura automatica** (in ogni modalità) legge
  ombra e luce dall'immagine; il soggetto è confrontato con la scala della carta: lo sviluppo del negativo (N−/N+)
  porta il soggetto alla carta fin dove può, la stampa a due esposizioni dà il resto. Il Grado dice quanto fa
  ciascuno.
- **Detail, Zonale in tre fasi** (Ansel Adams: sviluppo, stampa, presenza), un nodo ciascuna in serie: scegli
  Modalità Zonale e poi **Fase**; la sezione **Guida**, in fondo al pannello, dà per ogni fase lo scopo, tre passi
  e il passo dopo (copia il nodo, incollalo dopo, cambia Fase). Un nodo nuovo parte da *1 · Sviluppo*; «Un nodo (tutte le fasi)» fa tutto insieme.
  - **Sviluppo** ha un motore nuovo: una curva sul singolo pixel, senza aloni. L'ombra misurata va esatta sulla sua
    zona, la retta ruota attorno all'ombra (N±) perché la luce arrivi sulla sua; piede e spalla morbidi verso le zone
    0 e X.
  - **Stampa**: Local Shadows, Highlights e Contrast per aree, più **Brucia i bordi** e Ampiezza bordi.
  - **Presenza**: Texture, Clarity, Dehaze. Texture e Clarity agiscono piene nelle zone II–VIII e sfumano a zero verso 0 e X, dove non c'è dettaglio da esaltare.
  - I nodi Zonale salvati con la 2.4.0 restano in un nodo solo ma **cambiano aspetto**: il vecchio motore (per aree)
    non c'è più.

### Documentazione

- README (5 lingue), guida della wiki (5 lingue) e guida PDF dell'installer (italiano e inglese) aggiornati ai nuovi
  pannelli di Develop e Detail. La guida PDF è il manuale breve dei tre strumenti: script, nodo S-Log MetaRaw, nodo Detail.
- Licenza mostrata dall'installer: tolta la versione «1.0» rimasta ferma; link al repository attuale.

### Sviluppo

- Test di compatibilità del Detail come del Develop (`params_detail_2.4.0.txt`); test della Zonale: curva puntuale,
  monotona e senza salti, fasi separate, bordi bruciati, migrazione dei nodi (impostazioni versione 2).
- Test di compatibilità: i parametri della 2.4.0 (`tests/golden/released/`) devono esistere ancora con stesso tipo,
  default, intervallo e opzioni solo in coda; test del Punto bianco sul render, di migrazione, dei controlli nascosti e
  della clip ricollegata. L'host di prova capisce i parametri colore.

## Log MetaRaw 2.4.0

Nuove modalità del nodo Detail (Cinematografico e Zonale), Ingresso e Destinazione, vista zone. Contiene anche la
2.3.4, mai pubblicata da sola. I nodi salvati restano identici. Da verificare in Resolve: comparsa dei controlli per
modalità, punti nel viewer, Misura e vista zone su Metal.

### Plugin

- Detail, nuovo gruppo in cima «Sviluppo e spazio colore»: **Modalità** (Standard, Cinematografico) con una riga che
  spiega cosa fa, **Ingresso (IDT)** (prima Avanzate › Ingresso nodo, valore salvato invariato) e **Destinazione
  (ODT)**, che fissa dove arriva il bianco (Rec.709 CST 2,5 stop, Rec.709 DRT 4,5, PQ 1000 6,5) senza convertire.
- Detail, modalità **Cinematografico** per i primi piani: misura il rapporto luce/ombra sul viso in due punti e lo
  porta al rapporto scelto (1:2, 1:4, 1:8…) tenendo ferma la luce; durezza del passaggio, Spegni sfondo, Luce sul
  soggetto; soggetto viso o paesaggio con icone. Da provare in Resolve.
- Detail, modalità **Zonale** (Ansel Adams): misuri un'ombra e una luce, collochi l'ombra su una zona (esposizione) e
  la luce sulla sua (sviluppo N+/N−). Zona V = grigio, zona 0 = nero e zona X = bianco della Destinazione: con un
  Rec.709 CST sono 7 stop, con la nuova Destinazione «Scena · DaVinci WG/Intermediate» 18.
- Detail, **Vista: zone** a colori e in grigi: la zona di ogni area dopo il nodo, sulla scala dell'uscita. Con legenda 0–X in basso, tacche di Ombra e Luce (lette e di arrivo) in Zonale e tratteggio sulle zone 0 e X, che non hanno dettaglio.
- I nodi salvati restano identici: Standard e «Dal Bianco (manuale)» sono i default.

### Script

- Dettagli della clip: le sezioni aperte o chiuse restano come le hai lasciate quando selezioni un'altra clip o
  rileggi i metadata (prima tornavano ogni volta ai valori iniziali).

### Sviluppo

- Atlante della logica (`tools/atlas/`), strumento di sviluppo non incluso nel programma: comportamenti della finestra
  collegati al codice, con riferimenti controllati dai test. Istruzioni per gli agenti in `CLAUDE.md`.
- Atlante, vista Interfaccia: finestra dello script e pannelli Develop e Detail ricostruiti dalle fonti, catalogo
  dei componenti, proposte di modifica esportabili; nuovo percorso «Detail: colore e passi».

## Log MetaRaw 2.3.4

### Plugin

- Detail su Metal: senza Dehaze, o con Dehaze e mix diverso da zero, le griglie di trasmissione `at`/`bt` non si
  allocano più (come già su CPU dalla 2.3.2). L'immagine non cambia.

## Log MetaRaw 2.3.3

Interventi rimandati dalla manutenzione del 7 ottobre (#66) e CI Windows di nuovo verde (#70). Contiene anche la
2.3.2, mai pubblicata da sola. Nessun controllo cambia, nessun valore salvato cambia, l'immagine resta identica (render
CPU del Detail verificato bit per bit con la 2.3.2).

### Plugin

- Develop e Detail: i parametri di Toni, Zone e Detail si cercano una volta alla creazione del nodo invece che per nome
  a ogni fotogramma (20 ricerche in meno per fotogramma nel Develop, 24 nel Detail).
- **Detail, passo finale più leggero (CPU)**: le coordinate bilineari si calcolano una volta per pixel per le quattro
  griglie invece di quattro volte, anche nel Dehaze; con Clarity a zero la sua griglia non si alloca né si legge.
- Linux/macOS: un lettore metadata già terminato non viene più colpito da `kill`, così un pid riusato da un altro
  processo non può riceverlo.

### Script

- **Windows: la finestra si chiude quando Resolve si chiude o va in crash.** Il controllo si basava sul cambio del
  processo padre, che su Windows non avviene mai; ora attende la fine del processo di Resolve.
- Il menu Workspace › Scripts usa la ricerca degli indirizzi locali della libreria invece di una copia propria (la
  correzione della 2.3.1 era stata fatta due volte).

### Installazione da sorgente

- **`./install.sh` non installa più un plugin di un'altra versione.** Il repository conteneva ancora il plugin
  compilato della 2.0.0: chi clonava e lanciava `install.sh` senza `make` riceveva il plugin 2.0.0 con lo script
  nuovo. Il binario non è più nel repository; `install.sh` compila il plugin da sé quando trova l'SDK OpenFX di
  Resolve e `clang++`, e se il plugin presente è di un'altra versione lo segnala e non lo installa.

### CI e rilasci

- Windows: i test degli indirizzi locali forzano la piattaforma che simulano, invece di leggere l'indirizzo reale del
  runner (#70).
- **Il `.dmg` per macOS si costruisce nel workflow di rilascio**, insieme ai pacchetti Linux e Windows, invece che a
  mano su un Mac: ogni tag `v*` produce una bozza di release completa. Il plugin è compilato con l'SDK OpenFX
  pubblico (lo stesso dei test macOS in CI), universale arm64 + x86_64 e firmato ad-hoc come prima.
- La release si pubblica anche da **Actions › Release packages › Run workflow** con la versione: il tag viene creato
  da GitHub su `main` e le note sono la sezione di questo file.

## Log MetaRaw 2.3.2

Manutenzione del 7 ottobre: stabilità del plugin e dello script, meno memoria nel Detail. Nessun controllo cambia,
nessun valore salvato cambia, l'immagine resta identica.

### Plugin

- **Controllo aggiornamenti: un errore di memoria nel thread non chiude più Resolve.** La lettura della risposta
  avveniva fuori dal `try` del thread; ora un'eccezione chiude il controllo come "non riuscito".
- **Valori `NaN`/`Infinity` nella scheda della clip ignorati**: una temperatura o un EI non finito rendeva nera
  l'immagine del nodo (ogni pixel `NaN`); ora si usano i valori predefiniti, come per i valori mancanti.
- Lettura dell'EI di riferimento alla creazione del nodo protetta come gli altri parametri.
- Linux: la pipe del processo figlio nasce già con `O_CLOEXEC`, così un altro processo avviato da Resolve nello
  stesso istante non la eredita.
- **Detail: meno memoria quando Dehaze o Clarity sono spenti.** I piani della mappa di trasmissione (Dehaze) e quelli
  di Clarity si liberano quando non servono, come già quelli del Texture (render CPU).

### Script

- **Windows: la finestra trova Python anche dentro Resolve** (stessa ricerca del plugin: `SLOGMETARAW_PYTHON`, Python
  di Resolve, Python registrati, `python` nel `PATH` escluso l'alias dello Store) e il lettore non apre più una
  finestra di console.
- Linux: il lettore parte senza `PYTHONPATH`, `PYTHONHOME`, `LD_PRELOAD` e le librerie di Resolve in
  `LD_LIBRARY_PATH`, come i processi del plugin.
- **Un lettore che si chiude su una clip è un errore su quella clip**, non più un volume "lento": prima tutte le altre
  clip dello stesso disco venivano saltate.
- Windows: lo scrittore staccato di "Rileggi metadata" ha un limite di tempo anche durante la lettura della clip (un
  disco di rete caduto lo lasciava attivo per sempre).
- `--update-check` non stampa più un traceback se `update.json` contiene una dimensione non intera.
- Una risposta tardiva del controllo aggiornamenti non può più sovrascrivere quella di un controllo più recente.
- **Meno memoria con le clip MP4 lunghe**: il bitrate si somma senza creare una tupla di un intero per fotogramma
  (circa 22 MB in meno per una clip di 3 ore a 60p).

## Log MetaRaw 2.3.1

Correzioni rimandate dall'audit del 5 ottobre (#57): processi figli, connessione a Resolve su Windows e Linux, memoria
dello script. Nessun controllo cambia, nessun valore salvato cambia, l'immagine resta identica.

### Plugin

- **Nessun lettore metadata resta vivo dopo la chiusura di Resolve**: i lettori ancora in corso quando Resolve scarica il
  plugin vengono fermati e raccolti, invece di restare processi zombie con una pipe aperta.
- **Windows: i processi figli ricevono solo i propri handle**: il lettore e il controllo aggiornamenti ereditavano tutti
  gli handle ereditabili aperti da Resolve (file, pipe); ora solo ingresso, uscita ed errori standard.
- Parametri delle zone cercati una volta alla creazione del nodo invece che a ogni fotogramma (17 ricerche per nome in
  meno per fotogramma, nel Develop e nel Detail).

### Script

- **"Rileggi metadata" si collega a Resolve anche su Windows e Linux** quando Resolve rifiuta `127.0.0.1`: il ripiego
  sugli indirizzi locali usava solo `/sbin/ifconfig`, che manca su Windows e su gran parte dei Linux. Ora usa `ip` su
  Linux e l'indirizzo della route predefinita su Windows; vale anche per il menu Workspace › Scripts.
- **Meno memoria con le clip MP4 lunghe**: gli offset dei chunk si leggono direttamente dalla tabella `stco`/`co64`
  invece di copiarli tutti in una lista (circa 20 MB in meno per una clip di 3 ore a 60p).

## Log MetaRaw 2.3.0

**DaVinci Resolve 20.** Il plugin e lo script funzionano anche con Resolve 20, che a differenza della 21 non ha un
Python suo: usano il Python 3 installato da python.org (lo stesso che serve al menu Workspace › Scripts di Resolve 20).
Questa versione contiene anche le correzioni della 2.2.2 e della 2.2.3, mai pubblicate da sole. Nessun controllo cambia,
nessun valore salvato cambia, l'immagine resta identica. **Resolve 20 non è ancora stato provato su una macchina reale.**

### Plugin

- **macOS: Python di python.org, Homebrew o Command Line Tools.** Senza il Python di Resolve 21 il nodo cerca
  `/Library/Frameworks/Python.framework`, Homebrew e i Command Line Tools. Non usa più `/usr/bin/python3`: senza i
  Command Line Tools è un segnaposto che apre la finestra "Installa strumenti" a ogni lettura dei metadata.
- **Windows: Python registrato (PEP 514).** Il nodo trova i Python 3.6+ installati da python.org o dal Microsoft Store
  anche se non sono nel `PATH` (l'installer di python.org non li aggiunge, di default). L'alias `python.exe` di
  WindowsApps, che senza il Python dello Store apre lo Store, non viene più usato.
- Se Python manca, la riga di stato dice di installarlo da python.org invece di "Python non trovato".
- **Linux: errore di `xdg-open` di nuovo visibile.** Dopo la correzione della 2.2.3 il pulsante della versione diceva
  sempre "download avviato"; ora, se `xdg-open` fallisce subito (nessun browser, nessun display), lo dice.
- Controllo aggiornamenti: il thread viene registrato nello stesso momento in cui parte, così un secondo controllo o lo
  scaricamento del plugin non possono trovarlo "mancante" mentre gira.

### Installazione

- **Windows: lo script di Resolve si installa anche senza Python nel `PATH`.** L'installer `.exe` e `install.ps1`
  copiano il menu Workspace › Scripts così com'è; lo script trova la libreria da `%APPDATA%\SLogMetaRaw\lib_path`.
  Prima, senza `python` nel `PATH`, il menu non veniva installato. `lib_path` è scritto in UTF-8, quindi un nome utente
  con accenti non lo rompe più.
- `install.sh` (macOS) usa il Python di python.org o di Homebrew quando manca quello di Resolve 21.

### CI

- I test su macOS e Windows ora bloccano la CI se falliscono (prima giravano senza poterla far fallire).
- Nuovi test: dove il plugin cerca Python su ogni sistema, launcher non renderizzato con `lib_path` (anche con BOM o
  non UTF-8), `xdg-open` che fallisce o resta in primo piano.

## Log MetaRaw 2.2.3

Correzioni di stabilità del plugin, soprattutto su Windows e Linux. Nessun controllo cambia, nessun valore salvato
cambia, l'immagine resta identica.

### Plugin

- **Windows, percorsi con accenti**: con una clip in `D:\Riprese\Caffè\…` o un profilo utente con accenti il nodo
  non trovava i metadata, e il lettore Python riceveva un percorso storpiato. File, cartelle, variabili d'ambiente,
  processi figli e la finestra "Esporta LUT" usano ora le API Unicode di Windows (#55).
- **Chiusura improvvisa di Resolve all'uscita**: un controllo aggiornamenti ancora in corso quando Resolve scarica il
  plugin viene fermato, invece di lasciare un thread attivo nel codice appena scaricato (#55).
- **"Rileggi metadata" premuto durante una lettura**: la scrittura nel Media Pool non si perde più; la lettura in corso
  si chiude e parte comunque quella che scrive in Resolve (#55).
- **Il pulsante della versione propone l'installer del sistema**: `.exe` su Windows, `.deb`, `.rpm` o `.run` su Linux,
  `.dmg` su macOS. Prima proponeva sempre il `.dmg` (#55).
- **Detail con ingresso non riconosciuto**: quando il nodo è neutro ma Resolve chiede comunque il fotogramma, l'immagine
  passa invariata (anche su Metal) invece di essere trattata come S-Log3 (#55).
- **Windows e Linux, metadata letti ma non visti dal nodo**: lo script e il plugin calcolavano il nome della scheda
  della clip in modo diverso (su Windows le barre del percorso, su Linux gli accenti scomposti), quindi il nodo non
  trovava le schede scritte dallo script né dal proprio lettore. Ora usano la stessa grafia del percorso (#57).
- **Chiusura improvvisa durante il controllo aggiornamenti**: una risposta troncata (controllo annullato o scaduto)
  faceva lanciare un'eccezione nel thread del controllo, e Resolve si chiudeva. Ora la risposta incompleta si scarta;
  il thread viene anche atteso fino alla fine prima che il plugin sia scaricato (#57).
- **Linux, il browser si chiudeva da solo**: il pulsante della versione apriva l'installer con `xdg-open` e dopo 3 s
  chiudeva il browser appena avviato. Ora il browser parte staccato (#57).
- **Meno memoria su Metal con il Detail**: i piani di lavoro di Dehaze, Clarity e Texture si liberano quando il
  controllo torna a zero, e tutti si liberano quando si chiude l'ultimo nodo Detail (fino a ~1 GB in 8K) (#57).

### Script

- Il controllo aggiornamenti dichiara il sistema nel `User-Agent` e sceglie l'installer della piattaforma; un link
  rimasto in `update.json` per un altro sistema non viene più proposto.
- **La lettura non si blocca più su un disco di rete caduto**: un lettore che non si lasciava chiudere teneva la
  finestra ferma su "Lettura metadata… n/N" (#57).
- **Windows, "scheda per il plugin non salvata"**: se il plugin stava leggendo la scheda proprio mentre lo script la
  riscriveva, la scrittura falliva. Ora riprova per mezzo secondo (#57).
- Una clip con un ritorno a capo (`\r`) nel nome non sfasa più i risultati delle clip successive.
- Esporta CSV funziona anche con progetti che hanno `: \ * ? " < > |` nel nome (Windows).
- Linux: il messaggio d'errore dello script si vede anche quando contiene `<` o `&`.

### Test

- `test_to_resolve.Detached` passa anche su Windows: la finta connessione a Resolve raggiunge il writer, che lì è un
  processo separato.
- Corretto `va_start` nel finto host di test (leggeva il valore dal parametro sbagliato).
- Nuovi test: percorsi e variabili d'ambiente con accenti, "Rileggi" durante una lettura, unload durante un controllo
  aggiornamenti, stesso nome di scheda tra plugin e script, JSON troncato, scrittura con il file occupato su Windows.

## Log MetaRaw 2.2.2

Correzioni di stabilità e memoria del plugin, e dello script su Windows e Linux. Nessun controllo cambia, nessun valore
salvato cambia, l'immagine resta identica.

### Plugin

- **Fotogramma fallito invece di un'immagine sbagliata quando la GPU è senza memoria**: se il Mac non riesce ad
  allocare un piano di lavoro del Detail, o Resolve non dà un command buffer, il nodo segnala l'errore del fotogramma
  invece di lanciare i kernel su un buffer mancante (#24).
- **Niente ricompilazioni a ripetizione se i kernel Metal non compilano**: un errore di compilazione della libreria si
  ricorda e non si ripete per ogni kernel sotto il lock globale (#24).
- **Detail su Metal più leggero**: con Dehaze la luma si aggiorna sul posto e il piano del veil-ratio riusa quello
  temporaneo, come su CPU: due piani a piena risoluzione in meno per set (~280 MB in 8K) (#24).
- **Dehaze su Metal più veloce**: la sorgente si decodifica una volta sola invece di sei (da 18 a 3 `pow` per pixel
  con la mappa di trasmissione), come già su CPU (#22).
- **Detail su CPU, memoria restituita**: i piani di Dehaze (~430 MB in 8K) e Texture si liberano quando il fotogramma
  non li usa, e i piani di lavoro si liberano quando si chiude l'ultimo nodo Detail.
- **Windows, clip oltre 2 GiB**: il nodo non trovava mai i metadata delle clip più grandi di 2 GiB (quasi tutte le
  XAVC), perché ne leggeva la dimensione a 32 bit.
- **Windows, lettore di metadata scaduto**: viene sempre chiuso, anche quando il processo non entra nel suo job.
- **Esporta LUT con un host che raccoglie da sé i processi figli**: il file scelto si salva invece di essere ignorato
  in silenzio; aprire la pagina delle release non segnala più un errore inesistente.
- **Color Space / Gamma fuori tabella** (un nodo salvato da una versione più recente): seguono il nodo invece di
  leggere oltre la fine delle tabelle.

### Script

- **Windows: "Leggi metadata" segnava ogni clip come lettura troppo lenta**: il lettore si attende ora con un thread
  invece di `select()`, che su Windows non accetta pipe.
- **Linux e Windows: una clip lenta faceva saltare tutte le altre**: i volumi si riconoscono da `/proc/self/mounts`
  (Linux) o dalla lettera del disco (Windows), così solo le clip dello stesso volume vengono saltate. Su macOS si
  riconoscono anche i volumi con le parentesi nel nome, per esempio `Card (1)`.
- **MXF interlacciati (1080i)**: un frame rate NRT come `59.94i` conta i semiquadri; durata, bitrate e campionamento
  usano ora i fotogrammi (29,97), invece di dimezzare la durata e raddoppiare il bitrate.
- Tolto codice non più usato.

## Log MetaRaw 2.2.1

Prima versione per **Linux** e **Windows** (sperimentali, render su CPU) e correzione del controllo aggiornamenti.
Su macOS nessun controllo cambia, nessun valore salvato cambia, l'immagine resta identica.

### macOS

- **"controllo non riuscito" accanto alla versione**: il progetto è passato all'organizzazione Mecena-SRL su GitHub e il
  controllo cercava ancora le release nel vecchio indirizzo (`ivan-94m/SLogMetaRaw`), che ora rimanda altrove. Il
  controllo e il link di download dell'installer usano il nuovo indirizzo. Chi ha la 2.0.1, la 2.1.x o la 2.2.0 deve
  installare questa versione a mano dal sito delle Release: da qui in poi gli aggiornamenti si vedono di nuovo.

### Linux (sperimentale)

- **Quattro modi per installarlo**: `.deb` (Ubuntu, Debian, Mint), `.rpm` (Rocky, Alma, RHEL, CentOS, Fedora), `.run`
  (qualsiasi distribuzione: `sh SLogMetaRaw-*.run`, con `--user` senza sudo e `--uninstall`) e `.tar.gz` con
  `install.sh`. Il plugin va in `/usr/OFX/Plugins`; il pacchetto mette lo script di menu in
  `/opt/resolve/Fusion/Scripts/Utility` se Resolve è lì, altrimenti `slogmetaraw-setup` lo installa per l'utente.
- **Compatibilità**: il binario è costruito contro glibc 2.28 con libstdc++ incorporata, quindi si carica su
  Rocky/Alma/RHEL 8 e successivi, Ubuntu 20.04 e successivi, Debian 10 e successivi. La libreria Python gira anche con
  Python 3.6, quello di Rocky/RHEL 8.
- **Provato in CI**: installazione e rimozione dei pacchetti su Rocky 8 e 9, Ubuntu 20.04, 22.04 e 24.04, Debian 12,
  con il plugin che si carica e la libreria che si importa con il `python3` di ciascuna. **Non provato dentro DaVinci
  Resolve.**
- Il Python che il plugin avvia non eredita le librerie di Resolve (`LD_LIBRARY_PATH`) né i suoi file aperti; la
  finestra di salvataggio di "Esporta LUT" usa zenity o kdialog.

### Windows (sperimentale)

- **Installer** `SLogMetaRaw-2.2.1-windows-x64-setup.exe` (chiede i diritti di amministratore) e archivio `.zip` con
  `install.ps1`. Serve Python nel `PATH` per creare lo script di Resolve. Il plugin va in
  `C:\Program Files\Common Files\OFX\Plugins`, lo stato in `%APPDATA%\SLogMetaRaw`.
- **Non provato dentro DaVinci Resolve.** La suite di test Python gira su Windows ma non è ancora un controllo
  bloccante.

### Libreria e script (tutti i sistemi)

- **Lettura delle clip su Windows**: senza `os.pread`, `signal.alarm` e `os.fork`, che Windows non ha. "Rileggi metadata"
  scrive in Resolve con un processo separato.
- **Lingua dell'interfaccia**: segue `LANG` su Linux e il locale su Windows (prima era sempre inglese fuori da macOS).
- **Collegamento a Resolve** da un `python3` di sistema: `DaVinciResolveScript` si cerca anche nelle cartelle di
  Resolve (`RESOLVE_SCRIPT_API` e le predefinite di ogni sistema).
- **Cartelle di stato per sistema**: `~/Library/Application Support/SLogMetaRaw` su macOS,
  `~/.local/share/SLogMetaRaw` su Linux, `%APPDATA%\SLogMetaRaw` su Windows; il plugin e la libreria usano le stesse.

### Per chi sviluppa

- Il plugin si compila anche con CMake, su Linux, Windows e macOS; la CI compila e prova ogni modifica su tutti e tre i
  sistemi e costruisce i pacchetti Linux e Windows. Il `.dmg` per Mac si costruisce ancora su un Mac con Resolve
  (`packaging/build_installer.sh`).

### Limiti noti

- Su Linux e Windows il render è solo su CPU: niente CUDA, OpenCL né Metal.
- Su Linux e Windows il pulsante della versione controlla le release ma non propone ancora l'installer per quel sistema.

## Log MetaRaw 2.2.0

Due funzioni nuove. Nessun valore salvato cambia, l'immagine resta identica.

### Plugin

- **Esporta LUT (.cube)** (#13): nel pannello S-Log MetaRaw il pulsante salva una LUT 3D con White Balance, Exposure, Toni
  e conversione Color Space / Gamma del nodo. Ingresso: il segnale che entra nel nodo; dimensione 17, 33 (default) o 65.

### Script

- **Copia dei metadata Sony su clip senza metadata** (#7): sezione a parte, abilitata da una spunta. Le clip Sony già
  lette e quelle di un registratore esterno (per esempio ProRes) si abbinano in sequenza per nome, e "Copia sulle clip"
  scrive white balance, EI, lente e il blocco in Camera Notes. Copia una tantum; il data level resta neutro.

## Log MetaRaw 2.1.2

Correzioni dello script. Nessun controllo cambia, nessun valore salvato cambia, l'immagine resta identica.

### Script

- **"'ascii' codec can't encode character" leggendo i metadata** con percorsi o valori accentati (#39): il lettore
  parte ora in modalità UTF-8, quindi funziona anche quando il Python incorporato in Resolve ha la locale ASCII.
- **Avvisi della clip tradotti anche quando contengono un valore**: "Campionamento parziale (N fotogrammi campione)",
  "NRT XML illeggibile" e "Data level" restavano in italiano perché si traducevano dopo aver inserito il numero o il
  testo. Ora la lettura salva modello e argomenti, e la finestra traduce prima di comporre il messaggio (#24).

### Lettura dei metadata

- **Timecode drop-frame (29,97/59,94 DF)**: End TC e Length si calcolano con la numerazione drop-frame quando il
  timecode della clip ha il flag DF, invece di contare non-drop (18 frame di errore ogni 10 minuti). Il timecode DF
  si mostra con il `;` prima dei frame, come in Resolve (#24).

## Log MetaRaw 2.1.1

Correzioni di stabilità e prestazioni. Nessun controllo cambia, nessun valore salvato cambia, l'immagine resta
identica.

### Plugin

- **Annullare un render del Detail su CPU è immediato**: quando Resolve abbandona il frame (scrubbing, stop del
  render), i passi rimanenti vengono saltati invece di arrivare comunque alla fine (#24).
- **Develop su CPU più leggero**: l'indirizzo della sorgente si calcola una volta per riga invece che per ogni pixel
  (#24).
- **Detail su CPU con Dehaze più veloce**: il passo finale non decodifica più la sorgente solo per controllare i pixel
  non validi (3 `pow` in meno per pixel). Immagine identica al bit.
- **Nessun processo "zombie" passando da una clip all'altra**: una lettura dei metadata ancora in corso quando si
  cambia clip ora viene raccolta (o fermata dopo 15 s) invece di restare come processo morto con una pipe aperta per
  tutta la sessione di Resolve.
- **Detail su CPU con Dehaze: due piani a piena risoluzione in meno** (circa 270 MB in 8K): la luminanza si aggiorna
  sul posto e i canali della trasmissione usano un piano libero in quel momento. Immagine identica al bit.
- **Detail su CPU, formati diversi in alternanza** (per esempio viewer HD e render 8K): ogni frame prende il set di
  lavoro della sua dimensione, invece di prendere quello grande e buttarlo, per poi riallocarlo al frame successivo.
- **Un nodo salvato da una versione più recente** con uno spazio colore fuori tabella non si dichiara più "ingresso
  noto" mentre decodifica con i valori di ripiego.
- Tolto codice non più usato.

### Lettura dei metadata

- **Box MP4 con dimensione a 64 bit corrotta** non fanno più leggere fino alla fine del file: anche loro si fermano al
  box padre.
- **Tabelle `stco`/`co64`/`stsc` troppo corte** non fanno più fallire la lettura della clip.
- **Numero di campioni assurdo** (tabella `stsz` a dimensione fissa o `Duration` NRT danneggiati) non riempie più la
  memoria: la griglia di campionamento si calcola senza costruire la lista di tutti i frame.
- **Frame rate illeggibile** nell'XML NRT (per esempio `5..94p`) fa perdere solo quel campo, non la clip.
- **MXF senza indice**: un pacchetto ANC con lunghezza danneggiata non nasconde più i pacchetti validi che lo seguono;
  la scansione non ricopia più il buffer a ogni blocco letto.
- **Box `iloc` con estensioni a larghezza zero** non tengono più la CPU occupata per minuti.
- **`Duration` o timecode NRT danneggiati** (`60x`, cifre non valide, numeri enormi) fanno perdere solo quel campo,
  non modello, timecode e gamma della clip.
- **MXF senza indice**: un pacchetto ANC con lunghezza che supera la fine del file (o della finestra di scansione) non
  nasconde più il pacchetto valido che lo segue.
- **Timecode con base non valida** (`tcFps` 0 o assurdo) non fa più fallire la lettura della clip.
- MXF senza partition pack: l'inizio del file si legge una volta sola invece di due.

### Script

- **"Rileggi metadata" su Mac con più interfacce di rete**: i tentativi sugli indirizzi locali si dividono il tempo
  concesso alla connessione invece di 1 s ciascuno, e l'errore riportato è quello vero invece di un timeout (#24).
- Tolta la voce "Shade" dai Kelvin dei preset di luce: la camera non la registra mai, quindi non veniva mai usata (#24).
- **Plugin e script che scrivono la stessa clip insieme** non si contendono più lo stesso file temporaneo della scheda.
- **Dopo un aggiornamento** la finestra non ripropone come novità la versione appena installata.
- **Clip in cartelle con lettere accentate** (`Città`, `Café`…) non interrompono più la lettura di tutte le clip: il
  lettore scambia percorsi e risultati sempre in UTF-8, qualunque sia la lingua di sistema di Resolve.
- **L'ultima clip letta non sparisce più** dall'elenco quando la lettura finisce proprio tra due aggiornamenti della
  finestra.
- **Script lanciato da dentro Resolve** (menu Workspace): il controllo "Resolve è stato chiuso?" non parte più nel
  processo di Resolve, dove poteva chiudere Resolve stesso; e si ferma quando la finestra si chiude.
- **Link di download controllato**: la finestra apre solo installer pubblicati nelle Release del progetto, come già
  faceva il plugin; `update.json` si scrive in modo atomico.
- **Lingua della finestra**: una lingua di sistema senza variante regionale (per esempio `en` prima di `it-IT`) ora
  viene riconosciuta.
- Traduzioni spagnole, portoghesi e cinesi delle voci dei dettagli che mancavano (stabilizzatore, filtro ND, preset
  di luce, frame rate…).
- Il disinstallatore non resta più in attesa all'infinito se viene eseguito senza terminale mentre Resolve è aperto.

## Log MetaRaw 2.1.0

Correzioni di stabilità e prestazioni, raccolte in una minor release. Nessun controllo cambia, nessun valore salvato
cambia, l'immagine resta identica al bit (verificato sulla pipeline CPU del Detail).

### Plugin

- **Detail su CPU più veloce, soprattutto con Dehaze**: la sorgente si decodifica una volta sola (prima fino a 6 volte per
  pixel con Dehaze attivo, #22) e i filtri verticali lavorano a blocchi di colonne invece che una colonna alla volta.
  In UHD con Dehaze, circa il 30% in meno di tempo per frame.
- **Detail su GPU non rialloca più ogni frame** quando due nodi Detail (uno con Dehaze, uno senza) o clip di risoluzioni
  diverse si alternano: restano in memoria i piani delle ultime due dimensioni di frame, invece di buttarli e
  ricrearli (fino a ~1,3 GB per frame in 8K).
- **Meno RAM dopo un render grande**: i piani di lavoro della CPU cresciuti per un frame molto più grande di quello
  corrente vengono liberati, invece di restare occupati per tutto il progetto.
- **Nessun crash possibile con valori nascosti fuori scala** (per esempio un nodo salvato da una versione più recente):
  gamut, curva e data level fuori tabella si leggono come "non noti" invece di leggere fuori dagli array.
- **Nessuna corsa tra pannello e render sui toni 1.x**: i vecchi parametri si leggono alla creazione del nodo, non
  la prima volta mentre un altro thread sta renderizzando.

### Lettura dei metadata

- **Box MP4 con dimensione corrotta** non fanno più leggere fino alla fine del file: un box figlio si ferma al padre.
- **Tabella `stsz` troncata** o **box `iinf` vuoto** non fanno più fallire la lettura della clip.
- **Profondità di bit MXF non valida** (danneggiata o assurda) non fa più fallire la clip: il data level resta non
  determinato.

### Script

- **Cambio di progetto con la finestra aperta**: la lettura usa sempre il progetto corrente, e la scrittura si rifiuta
  se il progetto è cambiato dopo la lettura, invece di scrivere su clip del progetto precedente.
- Un percorso con un a capo nel nome non sfasa più i risultati delle clip successive.
- Il messaggio "Prima premi Leggi metadata" dell'esportazione CSV ora è tradotto.
- Tolto codice non più usato.

## Log MetaRaw 2.0.1

Stabilità e prestazioni. Nessun controllo cambia, nessun valore salvato cambia, l'immagine resta identica.

### Plugin

- **Detail su GPU parte subito**: la libreria Metal si compila una volta sola per nodo, non una volta per kernel
  (11–17 compilazioni al primo frame, con il render del Develop fermo in attesa).
- **Detail su CPU non rialloca più ogni frame** i piani di lavoro (100–300 MB per frame in UHD): si riusano, e al massimo
  due set restano in memoria per tutto il progetto, qualunque sia il numero di nodi.
- **Niente più crash possibili all'apertura del progetto**: i parametri del Detail si leggono sul thread principale, non
  per la prima volta durante il render mentre il pannello li sta toccando.
- **GPU più vecchie (Mac Intel/AMD)**: la dimensione dei gruppi Metal rispetta il limite del kernel, invece di 16×16
  fisso.
- **Immagini con geometria inattesa** (bordi o passo di riga diversi tra ingresso e uscita) vengono rifiutate invece di
  scrivere fuori dal buffer.

### Lettura dei metadata

- **Nessun blocco su file troncati o corrotti**: una scansione MXF su un file che si accorcia, o una tabella `stsc`
  danneggiata, giravano all'infinito al 100% di CPU.
- **Un XML NRT danneggiato non fa più perdere la clip**: si perdono solo i suoi campi, i dati per-frame restano.
- **Box MP4 corti o mancanti** (`mdhd`, `stts`, `stsz`, `stco`/`co64`, `iinf`, `hvcC`/`avcC`/`colr`) non fanno più
  fallire la lettura.
- **Letture limitate**: una lunghezza corrotta nel file non può più caricare gigabyte in memoria.
- `iloc` versione 2 e `infe` versione 3 letti con i campi a 32 bit, come da ISO/IEC 14496-12.
- La ricerca della SPS negli MXF senza indice non riscansiona più tutto il buffer a ogni blocco.

### Installazione e repository

- Script d'installazione, `preinstall`/`postinstall` e disinstallatore di nuovo eseguibili in git; il disinstallatore
  nel DMG si apre con un doppio clic.
- Tolti dal repository gli artefatti di build (oggetti, binari di test, cache Python, staging dell'installer); aggiunto
  `.gitignore`.
- Nuovi test su clip troncate e corrotte; tolto un test della matematica dei toni 1.x che non esiste più.

## Log MetaRaw 2.0.0

Una versione maggiore, perché cambiano insieme la matematica, i controlli e il codice:

- i **Toni** sono rifatti da zero, con un Highlights che è una vera spalla filmica;
- nasce un **secondo nodo** per il recupero locale e la presenza;
- il **bilanciamento del bianco** non si inverte più in nessun punto, e la tinta della FX6 si legge giusta;
- i **false color** di temperatura e tinta si comportano come quelli di CineMatch;
- il nodo **avvisa da solo** quando esce una versione nuova;
- la lettura dei metadata è **molto più veloce** e ha limiti di tempo chiari;
- il plugin è **riscritto in moduli**.

I toni della 1.x non si possono convertire nei nuovi, e questo è il motivo del salto a 2.0.

Una premessa, che vale per tutto quello che segue. I controlli lavorano su una scienza colore applicata con rigore, e per
questo l'immagine si comporta in un modo che ricorda un file RAW. Resta però un MP4 log: nel lavoro intenso la sola
scienza colore non basta, e la mancanza di informazioni nell'immagine si fa sentire appena si forzano i limiti della
camera.

### Prima di aggiornare

- **I toni della 1.x ripartono da zero.** Highlights, Shadows, Contrast, Saturation, Color Boost e Color Recovery sono
  sostituiti da controlli nuovi, con una matematica diversa che non ha una conversione fedele. Per conservare l'aspetto di
  una clip finita, **prima di aggiornare** usa Generate LUT su quel nodo: congela il grade, senza animazioni.
- Dopo l'aggiornamento lo Stato del nodo dice cosa c'era, per esempio "Toni 1.1 azzerati (H −40, C +15)". La prima
  modifica ai nuovi toni toglie la nota.
- **Esposizione, data level, Color Space e Gamma non cambiano**: stessa matematica, stessi valori.
- **Il bilanciamento usa una curva di Planck più precisa** (vedi sotto): nei valori di ripresa non cambia niente, e negli
  spostamenti la differenza arriva al massimo a quella di circa 100 K a 5600 K, negli spostamenti più estremi.
- L'installer cancella la cache dei plugin di Resolve (`OFXPluginCacheV2.xml`), che Resolve ricostruisce al prossimo avvio.
  Senza, mostrerebbe il pannello vecchio e non vedrebbe il nodo Detail. Se installi a mano, cancellala tu. Poi riavvia
  Resolve.
- **Ogni installazione parte pulita**: il plugin e la libreria precedenti vengono sostituiti per intero (un pacchetto
  macOS aggiunge e sostituisce file, non toglie quelli vecchi) e le installazioni di sviluppo vengono tolte.
- **Il disinstallatore è rifatto**: rimuove tutte le versioni installate (1.x, 2.x, il vecchio nome SonyMeta, le
  installazioni di sviluppo) con cache, impostazioni e log; prima elenca tutto, chiede di chiudere Resolve e chiede se
  cancellare anche i CSV esportati; alla fine controlla che non sia rimasto niente. Con `--dry-run` mostra cosa
  rimuoverebbe senza toccare niente.

### Toni: esposizione per zone, con i nomi di Camera Raw

- **Contrast, Highlights, Shadows, Whites, Blacks, Vibrance, Saturation** (−100…+100), nell'ordine di Camera Raw.
- **Highlights è una spalla filmica.** In negativo comprime le alte luci con una pendenza che cala in modo continuo verso
  l'alto, come la pellicola, ACES 2.0 e AgX: a −100 il massimo che la camera registra (circa +6 stop sopra il grigio in
  S-Log3) arriva esattamente sul **Bianco**, senza velo grigio e senza clip. Grigio e toni sotto restano fermi, la pelle a
  +1 stop si sposta di 0,05 stop al massimo. Le luci più compresse vanno dolcemente verso il bianco a tinta costante
  (in Oklab): l'arancio non vira al salmone, il blu non vira al lavanda. Con un Bianco alto (DRT) −100 abbassa comunque
  il massimo di almeno 1,5 stop; con Soft Clip acceso la spalla lascia spazio al tetto. In positivo dà più stacco alle
  alte luci, con una pendenza limitata.
- **Nuovo cursore Bianco (stop)** nei Toni: dove arriva il massimo con Highlights −100 e dove Soft Clip mette il tetto.
  2,5 = il bianco di un Rec.709 con un CST senza tone mapping; con un DRT (ACES, AgX, DaVinci) va alzato a 4-5.
- Shadows e Whites sono **esposizioni per zona in stop dal grigio 18%**, come nella palette HDR di Resolve o in Base Grade
  di Baselight:
  - Shadows: sotto −1 stop, 100 = 2 stop.
  - Whites: da +3,5 stop, 100 = 1 stop.
  - Dentro la zona l'immagine si sposta come con un'esposizione e la texture resta; la compressione sta in una banda di
    transizione dichiarata.
- **Contrast** ruota attorno al Pivot con estremi limitati: a +100 la pendenza al pivot raddoppia, a −100 si dimezza. Non
  porta più l'immagine al grigio.
- **Blacks** è un velo in luce lineare: abbassa il nero fino a 3 stop o lo alza di 1, senza muovere il grigio.
- **Saturation e Vibrance** lavorano attorno alla luminanza e non dipendono più dallo spazio colore del nodo. Vibrance
  protegge gli incarnati. Un limite morbido impedisce canali negativi.
- **Un solo guadagno per pixel**, calcolato da una norma dei tre canali: la cromaticità resta, il nero assoluto resta nero.
- **Nessuna combinazione di cursori può solarizzare**, e un cursore che continua nella stessa direzione non fa mai tornare
  indietro un tono.
- Niente adattamento all'immagine (istogrammi, "auto"): darebbe flicker e non avrebbe senso dentro un LUT.
- Pulsante **Azzera toni**.
- Il nodo resta **puntuale**: Generate LUT lo esporta (consigliati 65 punti) e non può creare aloni.
- **Il costo, dichiarato**: un nodo puntuale che comprime una banda comprime anche la texture che ci sta dentro. Il
  recupero che la conserva sta nel nodo Detail.
- Tolti **Color Boost** e **Color Recovery**: le loro funzioni passano a Vibrance, alla Sat delle zone e a Soft Clip Color.

Formule, curve e ricette in `docs/TONE_MAPPING.md`.

### Nuovo gruppo Zone

- Quattro zone come nella palette HDR di Resolve: **Black, Shadow, Light e Specular**, ciascuna con Exp (stop), Sat, Range
  (bordo in stop) e Falloff (larghezza della transizione).
- **Contrast Pivot**: il tono attorno a cui ruota Contrast.
- **Soft Clip** e Soft Clip Color: ripiega le alte luci verso un tetto, al livello del Bianco, che non raggiungono mai.
  Color decide se le luci ripiegate vanno verso il bianco, come la pellicola, o tengono il loro colore. È contenimento, non
  recupero.
- **False color Zone**: colora ogni pixel con la zona che lo muove.
- Pulsante **Azzera zone**.
- I bordi di tutte le zone sono riportati attraverso il Contrast, quindi restano in stop di scena qualunque Contrast usi.

### Nuovo nodo: S-Log MetaRaw Detail

Il recupero "alla Lightroom" è per natura locale, e un nodo puntuale non lo può fare. Il nuovo nodo, nello stesso bundle,
lavora per aree su una base che rispetta i bordi:

- **Gamma dinamica**: Local Contrast, Local Highlights, Local Shadows.
- **Local Highlights è diverso dall'Highlights del nodo principale.** Comprime le grandi aree luminose (la base) con la
  stessa famiglia di spalla, ma lascia passare il dettaglio fine e lo rinforza dove la base è compressa, sopra la soglia
  del rumore: un cielo si scurisce e le nuvole tengono o guadagnano texture, come l'Highlights di Lightroom. Quello del
  nodo principale invece ammorbidisce la texture delle alte luci, come la pellicola. Anche qui le luci compresse vanno
  verso il bianco a tinta costante, e sui clip del sensore il dettaglio (che lì non c'è) sfuma. Ha il suo **Bianco
  (stop)** in Avanzate; non conosce l'EI scelto nel nodo principale, quindi se lo cambi molto correggi il Bianco.
  **Soglia bordi** decide cosa conta come dettaglio: più bassa, meno aloni e meno texture tenuta.
- **Zone locali**: le stesse zone del nodo principale, applicate alle aree invece che ai pixel.
- **Presenza**:
  - Texture: dettaglio fine; non alza la grana sotto la soglia rumore.
  - Clarity: contrasto locale a media scala.
  - Dehaze: livello e colore del velo li decidi tu, non vengono mai stimati per fotogramma, quindi niente flicker.
- Viste di controllo del **guadagno** e della **base**; pulsante **Azzera dettaglio**.
- Raggi relativi all'altezza del fotogramma: **stesso aspetto** a piena risoluzione, in proxy e nel viewer.
- Su Metal un fotogramma UHD costa 6–18 ms (misurati su Apple silicon). C'è un ripiego su CPU, bit-identico con qualsiasi
  numero di thread.
- **Dove metterlo**: dopo S-Log MetaRaw, prima di CST, LUT o DRT. È spaziale, quindi Generate LUT lo esclude insieme al
  resto del suo nodo: se esporti LUT, tienilo in un nodo dedicato.
- **Ingresso**: il nodo decodifica in luce lineare quello che riceve e lo riscrive nella stessa codifica. In automatico
  chiede lo spazio colore a Resolve; in YRGB, dove Resolve non lo dice, usa la codifica di camera della clip. La riga in
  cima dice sempre quale ha scelto. Va messo prima di qualsiasi conversione: se il nodo principale converte l'uscita
  (Color Space/Gamma diversi da Timeline), il suo campo Rilevato lo ricorda.
- **Limiti misurati e dichiarati**:
  - Local Highlights −100: sul lato scuro di un bordo l'alone resta sotto il 3% del gradino; sul lato chiaro una fascia
    larga come il raggio viene compressa meno, come nella 2.0 di prova (meno con Soglia bordi più bassa);
  - Local Shadows e zone locali a ±100: su un gradino netto di 1 stop l'alone arriva a circa il 12% del gradino (4–6% su
    gradini di 2–3 stop);
  - vicino ai bordi forti la grana cresce di 1,25–1,7 volte.

Guida in `docs/DETAIL.md`.

### Bilanciamento del bianco: niente più inversioni, e la tinta della FX6

- **La tinta della FX6 si leggeva cento volte troppo grande.** La camera la scrive in centesimi: un file che nel menu, in
  Catalyst Browse e nel pannello Camera Raw di Resolve dice 4,55 contiene 455. Il nodo prendeva 455 (limitato a 100) come
  tinta di ripresa: bilanciamento sbagliato già a riposo. Ora si legge il valore della camera.
- **Color Temp e Tint potevano invertirsi.** Due cause, entrambe tolte:
  - la curva di Planck (approssimazione di Kim et al.) aveva delle giunture a 2222 K e 4000 K. Ora è quella di Krystek,
    liscia, entro 1,4·10⁻⁴ dall'integrale di Planck esatto fra 1500 e 15000 K;
  - una tinta verde a bassi Kelvin portava a zero il cono S (blu) del bianco nell'adattamento Bradford, e da lì la risposta
    si ribaltava: era il caso di una FX6 a 3200 K con la tinta letta +100. Il lato verde ora si ferma dolcemente prima di
    quel punto (da circa +33 a 3200 K, +9 a 2000 K); da 5600 K in su non cambia niente.
- Verificato su tutta la corsa dei cursori: alzare Color Temp scalda sempre, alzare Tint aggiunge sempre magenta, qualunque
  sia il bianco di ripresa.
- I record dei metadata scritti dalle versioni precedenti si rileggono da soli: si sistemano anche le clip FX6 lunghe che
  mostravano "5600K stimato".

### False color di temperatura e tinta: come CineMatch

Le due viste del bilanciamento ora si comportano come quelle di CineMatch (FilmConvert):

- l'immagine diventa **grigia**;
- le dominanti si colorano con le sue tinte: **arancio / blu** per la temperatura, **verde / magenta** per la tinta;
- le dominanti quasi neutre sono **esaltate fino a 8×**, perché si vedano prima di diventare una dominante visibile.

Si regola come là: muovi il cursore finché quello che deve essere neutro resta grigio.

Una differenza voluta. CineMatch decide l'asse dalla tinta HSL del pixel. S-Log MetaRaw lo decide dalla risposta reale
dei due cursori, misurata in CIE 1960 uv al valore corrente. Così una dominante verde non accende la vista della
temperatura, e ogni vista risponde solo al suo cursore.

Sotto −6 stop e sopra +5,5 stop il colore sfuma nel grigio: lì la tinta è rumore o clipping.

Le vecchie bande in Kelvin (bianco = neutro, 75/200/500 K) non ci sono più. La vista dell'esposizione non cambia.
Dettagli in `docs/FALSE_COLOR.md`.

### Versione e aggiornamenti nel nodo

- In cima a entrambi i nodi c'è la versione.
- Il controllo su GitHub gira da solo, al massimo una volta al giorno, in background, senza fermare Resolve. La richiesta
  porta solo la versione del programma.
- Se c'è una versione nuova il pulsante mostra **🟢 v2.0.0 → 2.x.y**, e il clic apre il download del DMG nel browser.
  - Il programma non installa nulla.
  - Apre solo gli installer delle release di questo progetto.
- Senza novità, il clic controlla subito.
- Per disattivare il controllo automatico crea il file `~/Library/Application Support/SLogMetaRaw/no_update_check`.
- Lo script controlla solo quando si clicca la sua versione, e il controllo non blocca più i pulsanti.

### Metadata: più veloci, con limiti di tempo umani

**Nel nodo**

- Aprire un progetto non lancia più letture: il nodo usa solo la cache.
- Aprendo il pannello il nodo aspetta al massimo **mezzo secondo**. Se il disco è lento la lettura continua da sola, con un
  limite di 15 s, e i valori arrivano alla riapertura. Dopo un timeout si ritenta dopo un minuto, non a ogni clic.
- **Rileggi metadata** risponde in circa 2 s al massimo: la scrittura nel Media Pool continua in background.
- La lettura per il nodo campiona 8 punti della clip invece di 120, con accessi mirati. Su HDD e NAS si passa da secondi
  a decine di millisecondi, con gli stessi valori.
- ProRes, MOV, BRAW e gli altri formati non Sony non avviano più il lettore.
- I messaggi dicono cosa è successo e cosa fare: disco lento, formato non Sony, metadata non trovati.
- Gli errori del lettore finiscono in `~/Library/Logs/SLogMetaRaw/plugin-child.log`.

**Nello script**

- La lettura non avanza più al ritmo del timer della finestra: 21 clip passano da circa 30 s a meno di un secondo.
- Ogni clip si legge con al massimo 24 campioni in un secondo, con letture mirate. La LUT di camera incorporata non si
  legge se non serve.
- Un volume che non risponde viene saltato **una volta sola**, con un avviso: "Il volume «X» non risponde: saltate N clip".
  Il limite è di 10 s per la prima clip del volume e 6 s per le successive.
- "Scrivi in Resolve" scrive più clip per ogni aggiornamento della finestra.
- *Rileggi metadata* trova la clip nel Media Pool confrontando prima i percorsi normalizzati; risolve i collegamenti
  simbolici solo se non trova niente.
- L'avvio dal menu non aspetta più inutilmente quando Resolve fornisce già la connessione.

**MXF**

- Gli **MXF FX6 lunghi** (oltre circa 20 minuti) ora si leggono correttamente: l'inizio dell'essenza viene dal partition
  pack invece che da una ricerca nei primi 4 MB.
- Riconosciuti `s-gamut3-cine` e `s-log3-cine` scritti nell'XML NonRealTimeMeta.

**Cache**

- Nuova versione di cache (5), con record parziali segnati come tali.
- Il record completo dello script sostituisce quello parziale del nodo, mai il contrario.

### Sblocca controlli senza metadata

- Nuova spunta in **Avanzate**. Per ProRes da registratori esterni o clip che non si leggono, attiva i controlli con i
  **riferimenti di ripresa** che scrivi tu: EI, Kelvin e Tint.
- Appena spuntata, il nodo parte neutro. Cambiare un riferimento cambia i numeri, non l'immagine.
- Se l'ingresso non è noto il nodo lo dice e resta neutro finché non scegli *Ingresso nodo*.
- Se poi i metadata arrivano, il nodo lo segnala; *Rileggi* li adotta.
- La riga Camera dice sempre in che stato si trova il nodo: metadata letti, non trovati, sbloccato, profilo non log.

### Correzioni

- La cache riconosce la stessa clip anche attraverso un collegamento simbolico o con un percorso in forma Unicode diversa.
  Scarta invece il record di un file diverso che occupa lo stesso percorso.
- Una clip letta dopo un timeout non riceveva i valori di camera.
- Copiando un nodo su una clip senza metadata restavano la correzione di data level e lo spazio colore della clip
  precedente.
- Un errore del kernel Metal lasciava l'uscita indefinita: ora è un errore esplicito.
- **Parità CPU/GPU**: le funzioni Metal ora sono precise e senza FMA, come la CPU su arm64 e Intel. Un test lo verifica su
  tutti e tre i percorsi.
- Un processo figlio bloccato su un volume morto non può più tenere fermo il pannello: viene terminato con tutto il suo
  gruppo, senza attese bloccanti.
- Una temperatura di ripresa sotto 1667 K faceva dividere per zero il calcolo del bianco.

### Sotto il cofano

- **Il plugin è diviso in moduli**:
  - la matematica è condivisa fra CPU e Metal (`math/`), e da lì il generatore scrive il C++ e il sorgente Metal;
  - il codice comune (file, JSON, processi, versioni, parametri) sta in `src/common`;
  - ogni nodo ha il suo modulo;
  - il Metal ha un contesto con cache delle pipeline per dispositivo.
- Un solo meccanismo per lanciare processi, con limiti di tempo e terminazione dell'intero gruppo.
- Commenti sfoltiti: restano quelli utili alla manutenzione (vincoli esterni, invarianti, trappole numeriche). Teoria e
  misure stanno in `docs/`.
- La versione vive in un solo posto (`slogmetaraw/__init__.py`), da cui la prendono plugin, pacchetto, DMG e guide.

### Test

Da 193 a **322 test**. Nuove verifiche:

- modelli Python di riferimento per toni, colore e Detail;
- parità Python / C++ / Metal entro 2·10⁻⁴, anche nella slice Intel sotto Rosetta;
- invarianti dei toni: niente solarizzazione, monotonia, identità a riposo;
- la spalla di Highlights: pendenza che cala senza mai risalire, grigio fermo, atterraggio sul Bianco, colori che vanno
  verso il bianco senza canali negativi;
- Local Highlights: texture tenuta dove il nodo principale la ammorbidisce, nessuna inversione del dettaglio, aloni entro
  quelli della 2.0 di prova;
- il bilanciamento: bianchi sempre reali, Color Temp e Tint monotoni su tutta la corsa, la tinta FX6 in centesimi;
- invarianti del Detail: aloni, rumore, stesso risultato con 1 o N thread;
- un host OpenFX in miniatura che carica i due nodi come Resolve;
- i file golden dei due pannelli;
- i tempi dei processi figli;
- il controllo aggiornamenti.

### Documentazione

- README riscritto da zero in cinque lingue.
- Guida di tre pagine, in italiano e in inglese, nel DMG.
- Nuovi `docs/TONE_MAPPING.md` e `docs/DETAIL.md`, `docs/FALSE_COLOR.md` aggiornato.

---

## Log MetaRaw 1.1.0

Questa versione tocca tutte e due le metà del programma. Lo script ha una finestra
nuova, parla cinque lingue e sa scrivere in Resolve una clip alla volta. Il nodo
impara tre cose che prima non sapeva fare: correggere il **data level** quando
Resolve lo sbaglia, **misurare** esposizione e bilanciamento con tre false color, e
sviluppare le alte luci con una **vera spalla filmica** invece del gradino che aveva.

**Aggiornamento:** installa sopra la versione precedente. Prima di riavviare Resolve
conviene cancellare
`~/Library/Application Support/Blackmagic Design/DaVinci Resolve/OFXPluginCacheV2.xml`,
perché il set di parametri del nodo è cambiato e con la cache vecchia Resolve mostra
il pannello di prima. I nodi già presenti nei progetti mantengono i valori impostati;
vedi *Cosa cambia nei progetti esistenti* in fondo.

---

### Data level: quando Resolve interpreta male la scala

Le curve log Sony sono pubblicate su code value **non scalati** — il nero di S-Log3
è il codice 95 su 1023, il grigio 18% è 420 — mentre Rec.709, le Cine e HLG sono
ancorate al range legale. Resolve decide quale scala usare dall'attributo *Data
Level* della clip, e il suo *Auto* è documentato come una deduzione dal codec. Quando
sbaglia, ogni valore che entra nella decodifica log è sbagliato, soprattutto nelle
ombre.

- **Lo script legge e corregge l'attributo.** Nuova casella *Correggi il Data Level*,
  attiva di default: imposta *Data Level* su Full o Video secondo la gamma di ripresa.
  È la correzione vera — sistema la decodifica per tutto il progetto, CST, scope ed
  export compresi, non solo per il nodo — ed è reversibile.
- **Il nodo compensa quello che resta.** Nuovo controllo *Avanzate › Data level in
  ingresso*: Automatico, Full, Video o nessuna correzione. La rimappatura avviene sui
  code value, nella codifica di camera, **prima** della decodifica log, così
  esposizione e bilanciamento continuano a lavorare su luce lineare corretta.
  Funziona uguale in DaVinci YRGB, in timeline color managed e in ACES.
- **Sugli MXF il range prima non veniva letto affatto.** Ora si legge il descrittore
  immagine CDCI (livelli di riferimento del nero e del bianco).
- Nuove colonne nel CSV e nuove righe nel pannello dettagli: scala richiesta dalla
  gamma, range dichiarato dal file e da dove, interpretazione di Resolve.

La ricerca completa, camera per camera, è in `docs/DATA_LEVELS.md`.

### False color: tre viste di misura

Un pulsante per ciascuno dei tre controlli che servono a regolare, ciascuno sopra il
proprio cursore.

- **Esposizione** — bande in fermate attorno al grigio 18%, nella convenzione ARRI:
  verde sul grigio medio, rosa una fermata sopra (incarnato), giallo vicino al clip,
  rosso al clip, blu e viola in basso.
- **Temperatura** e **Tint** — leggono quanto ogni pixel è lontano dal neutro
  **in Kelvin e in unità di tint**: la banda dice di quanto muovere lo slider, non
  solo che c'è una dominante. Bianco = neutro.

Sono prese subito dopo esposizione e bilanciamento e prima dei trim, così rispondono
solo ai controlli a cui appartengono. Dettagli e confronto con CineMatch in
`docs/FALSE_COLOR.md`.

### Highlights e Shadows rifatti

Il vecchio operatore era un **gradino, non una spalla**: sopra +5 stop la pendenza
tornava esattamente a 1 — nessuna compressione, solo un offset — con un salto di
pendenza da 0,20 a 1,00 in un punto, che in un cielo si legge come una riga. E
recuperava 0,9 stop su una S-Log3 che ne porta circa 6.

- **Highlights in negativo è una spalla filmica**: ripiega le alte luci verso un
  asintoto che non raggiunge mai, quindi **non clippa più niente**, spostando il
  grigio 18% di 0,003 stop. Al massimo porta i ~6 stop sopra il grigio di una S-Log3
  dentro i 2,47 che prende un Rec.709.
- **Shadows apre il dettaglio in ombra** attorno a −4 stop senza toccare il grigio né
  il piede: essendo un moltiplicatore, **il nero assoluto resta nero** a qualsiasi
  valore, e sotto −8 stop il piede non si muove.
- **Nuovo controllo *Color Recovery***: verso destra restituisce colore alle alte luci
  recuperate — una fronte chiara tiene il suo calore invece di diventare un piattone
  rosa — e toglie croma alle ombre aperte, dove sta il rumore. Verso sinistra va verso
  la pellicola. Non può mai aggiungere colore che il pixel non aveva.
- Tutto **puntuale**: l'uscita di un pixel dipende solo da quel pixel, quindi non può
  creare aloni. E **C⁴ alla giunzione**, quindi non può nemmeno stampare l'anello
  concentrico che una curva con la curvatura che salta produce in un cielo.

Le curve sono tarate contro la stampa Kodak 2383 e la Blackmagic Gen 5, misurate dai
LUT che Resolve installa. Metodo, formule e un compromesso dichiarato in
`docs/TONE_MAPPING.md`.

### La scala dei controlli di tono

I cinque trim del gruppo *Toni* passano da −1…+1 a **−100…+100 con due decimali**, la
stessa scala che Resolve usa per Col Boost, Shad e High. I valori salvati vengono
convertiti: una color fatta prima apre identica.

### Lo script

- **Finestra rifatta**: una riga di pulsanti, una di opzioni, avanzamento in tempo
  reale con percentuale, le due tabelle e una riga di stato. Si apre centrata sulla
  finestra di Resolve (anche a tutto schermo), è ridimensionabile e resta in primo
  piano.
- **Cinque lingue** — italiano, inglese, spagnolo, portoghese e cinese semplificato —
  seguendo la lingua di Resolve. Una stringa senza traduzione resta nella lingua di
  partenza, mai vuota.
- **La scansione arriva sempre in fondo**: la lettura gira in un processo separato con
  un limite di 15 secondi per clip, così un file su un volume morto viene segnato e
  saltato invece di bloccare tutto.
- **Suono di notifica** a fine lettura e scrittura, diverso se ci sono stati errori.
- **Controllo aggiornamenti** cliccando la versione in basso a destra: se ce n'è una
  più recente il testo diventa verde e il click avvia **solo il download** del disco.
  Offline o errori finiscono nella barra di stato, mai in un'eccezione.
- **Tag per camera** su richiesta (spento di default), per le smart bin.

### Il bottone "Rileggi metadata" del nodo

Ora fa due cose in un colpo: rilegge la clip dal file **e** scrive i metadata nella
clip corrispondente del Media Pool, come farebbe lo script ma per una sola clip. Il
campo Stato riporta quanti campi sono stati scritti, quali rifiutati e il Data Level
risultante.

### Correzioni

- **La finestra dello script non si chiudeva** in certe condizioni, e poteva lasciare
  processi appesi alla chiusura di Resolve.
- **Avvio dal menu di Resolve** non affidabile: il launcher ora usa la connessione
  fornita da Resolve e, se `localhost` non risponde, prova gli indirizzi assegnati allo
  stesso Mac. Gli errori di avvio finiscono in un messaggio e in
  `~/Library/Logs/SLogMetaRaw/launcher.log`.
- **Timecode con frame rate non interi**: 23,976 e 29,97 venivano troncati a 23 e 29,
  e su clip lunghe l'End TC e la durata derivavano. Ora si arrotonda al base timecode
  corretto.
- **Divisione per zero** leggendo una clip con un solo campione richiesto.
- **Un file malformato non ferma più l'intera scansione** da riga di comando: l'errore
  esce su stderr e si prosegue con la clip successiva.
- **Percorsi con accenti o emoji**: la chiave della cache viene normalizzata NFC in
  Python e nel plugin, e il parser JSON del plugin gestisce i caratteri fuori dal
  piano base. Prima un'emoji nel percorso mandava in confusione i campi a sola lettura
  e faceva mancare la cache.
- **Il range dichiarato dal codec** veniva letto male quando l'MP4 non aveva la VUI ma
  aveva il box `colr`: il fallback non scattava mai.
- **Un pixel assurdamente luminoso** (o un infinito arrivato da un nodo a monte) poteva
  uscire nero dalla spalla per straripamento in virgola mobile a 32 bit. Riscritta nella
  forma algebrica equivalente che non straripa.
- **L'installer si fermava con "Installazione non riuscita".** Gli script `preinstall` e
  `postinstall` del pacchetto non avevano il bit di esecuzione: macOS li avvia con
  `execve`, che fallisce, e PackageKit lo riporta come *"il file preinstall non esiste"*
  interrompendo tutto. Il bit non era registrato nel repository in nessun commit, quindi
  chiunque avesse clonato il progetto avrebbe costruito un pacchetto che non si installa.
  Corretto sul filesystem, nell'indice di git, e forzato di nuovo in fase di build perché
  non possa sparire un'altra volta.
- **La versione del pacchetto era scritta a mano** in `distribution.xml` e nella pagina di
  benvenuto dell'installer, mentre il DMG la leggeva dal sorgente: l'installer poteva
  dichiarare una versione diversa da quella del disco. Ora c'è una sola sorgente e un test
  che la verifica su tutti i file del pacchetto.
- Il nodo non può più far cadere Resolve se manca un parametro: si disattiva e lascia
  passare l'immagine.

### Cosa cambia nei progetti esistenti

- I nodi che avevano **Highlights e Shadows a zero** aprono **identici**.
- I nodi che li **usavano** tengono i loro numeri ma rendono diversamente: il vecchio
  operatore non aveva una spalla da convertire, quindi non esiste una conversione
  fedele. Non viene azzerato niente di nascosto, così l'intenzione resta visibile.
- Gli altri trim di tono vengono riscalati automaticamente e non cambiano aspetto.
- La correzione del data level parte **spenta** sui nodi salvati prima di questa
  versione, così nessuna color già fatta cambia.

### Test

Da 22 a **193 test**. Nuove suite per data level, false color, tone mapping,
interfaccia, launcher, aggiornamenti, connessione a Resolve e installazione. La
matematica del nodo è verificata su tre implementazioni che devono concordare: CPU,
kernel Metal e un modello Python di riferimento.

---

## Log MetaRaw 1.0.1

Versione di stabilità: dopo i blocchi e le chiusure improvvise di DaVinci Resolve segnalati sulla 1.0.

- **Corretto il difetto che rendeva instabile il nodo.** Resolve descrive un plugin una volta per ogni contesto
  che supporta: i nomi dei parametri venivano marcati come "già usati" alla prima descrizione, così nel secondo
  contesto il nodo nasceva senza controlli e Resolve lo segnalava come non disponibile o si chiudeva.
- **Il nodo non può più far cadere Resolve:** se un parametro manca, si disattiva e lascia passare l'immagine.
- **Niente più attese lunghe nell'interfaccia:** la lettura dei metadata ha un limite di 8 secondi, non viene
  ritentata a ogni clic, e le clip che sul disco sono solo un segnaposto vengono saltate invece di essere scaricate.
- **Script più robusto:** un errore in una clip non ferma più le altre, gli errori compaiono nella finestra
  invece di chiudere lo script, e se il disco è pieno lo dice invece di fallire in silenzio.
- **Lo script non lascia più processi appesi** quando Resolve viene chiuso con la finestra aperta.
- Pannello riordinato come il Camera Raw Sony, guide in italiano e inglese, licenza GNU GPL v3.
- Nuovi test: un host OpenFX in miniatura carica il plugin e ripete le azioni di Resolve (caricamento,
  descrizione dei due contesti, creazione del nodo su una clip vera), così questi difetti non possono tornare.

**Aggiornamento:** installa sopra la versione precedente e riavvia Resolve. I nodi già presenti nei progetti
mantengono i valori impostati.

---

## Log MetaRaw 1.0

Prima versione pubblica. Ivan Mazzone + Claude — github.com/ivan-94m · @ivan_94m.

**Script S-Log MetaRaw** (Workspace › Scripts › S-Log MetaRaw)
- Legge i metadata di ripresa Sony da MP4 (XAVC S / S-I / HS) e MXF (XAVC Intra/Long): obiettivo, focale, diaframma, fuoco, shutter, ISO/EI, gain, bilanciamento del bianco, tint, S-Log/S-Gamut, data level, S&Q, LUT di camera, IBIS/giroscopio e altro. Le etichette sono le stesse di Catalyst Browse.
- Registra i dati nei campi del Media Pool di Resolve (Metadata, colonne, keyword, data burn) e corregge i valori che Resolve legge male sugli MXF.
- Esporta un CSV per creare campi personalizzati; i file originali non vengono mai modificati.

**Plugin S-Log MetaRaw** (OpenFX › S-Log MetaRaw)
- Controlli in stile Camera Raw "Sony Video" per gli MP4 che Resolve non abilita: Decode Using, White Balance (As shot / preset / Custom), Color Space e Gamma come un CST, Color Temp, Tint, Exposure (EI), Shadows, Highlights, Color Boost, Saturation, Contrast.
- Si imposta da solo con i valori di ripresa della clip, anche quando il nodo viene copiato su altre clip.
- Luce lineare, adattamento cromatico Bradford, GPU Metal con fallback CPU; plugin universale Apple Silicon + Intel.

**Requisiti:** macOS 12+, DaVinci Resolve 21. Testato solo su Resolve Studio 21.1 su macOS; versioni precedenti non provate. Installer non firmato: al primo avvio usa tasto destro › Apri.

**Licenza:** GNU GPL v3 o successiva. Progetto hobbistico e indipendente, distribuito così com'è, senza garanzie e senza responsabilità per l'uso professionale. Codice aperto a verifiche, test e modifiche.
