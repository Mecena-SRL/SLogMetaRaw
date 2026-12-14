# Forum Blackmagic: thread pertinenti e bozze di risposta (3 novembre)

Stato: **non pubblicato**. Rispondere sul forum richiede un account Blackmagic e l'invio di testo a un servizio esterno:
le bozze qui sotto vanno riviste e postate a mano. La ricerca web è parziale (nessun accesso diretto al forum).

## Thread trovati (la gente chiede esattamente ciò che il plugin fa)
| Tema | Thread |
|---|---|
| FX30 in MP4 senza controlli RAW; workaround: transcodifica in XAVC-I MXF con Catalyst Browse | <https://forum.blackmagicdesign.com/viewtopic.php?p=1148411> e <https://forum.blackmagicdesign.com/viewtopic.php?p=1148309> |
| Problemi con la funzione RAW per XAVC-I dell'FX30 | <https://forum.blackmagicdesign.com/viewtopic.php?p=1010692> |
| Importazione XAVC HS 4K | <https://forum.blackmagicdesign.com/viewtopic.php?p=1148472> |
| FX30 in Resolve Studio 20: file come raw? (trovato il 2 dicembre, da ricerca web) | <https://forum.blackmagicdesign.com/viewtopic.php?f=21&t=221702> |
| Best practices per XAVC HS 4K (2 dicembre) | <https://forum.blackmagicdesign.com/viewtopic.php?f=21&t=221764> |
| EI Cine di Sony negli XAVC in 18.6 (2 dicembre) | <https://forum.blackmagicdesign.com/viewtopic.php?t=191095&p=995704> |
| Metadata Sony FX9 / a7S III | <https://forum.blackmagicdesign.com/viewtopic.php?p=651616> e <https://forum.blackmagicdesign.com/viewtopic.php?p=760663> |
| Importazione metadata (strumento esterno) | <https://forum.blackmagicdesign.com/viewtopic.php?p=709845> |

Sintesi, **riportata dai post degli utenti, non verificata da Blackmagic**: i controlli RAW Sony (18.5+) compaiono solo per
XAVC-I in MXF; gli MP4 di FX30/FX3/a7S III non li ricevono. Le soluzioni citate sono ricodifica o inserimento manuale dei tag.

## Bozza di risposta (EN) per i thread FX30/FX3 in MP4
> There is another route that doesn't transcode anything: S-Log MetaRaw (free, GPL-3, macOS; Linux/Windows experimental)
> reads the acquisition metadata Sony writes into XAVC MP4/MXF (white balance in Kelvin, tint, EI/ISO, lens, S-Log
> profile) into the Media Pool, and a Color-page OpenFX node develops the clip from those values in linear light.
> Original files are never modified. Resolve 20 and 21. https://github.com/Mecena-SRL/SLogMetaRaw
> (Disclosure: I'm one of the authors. It is not raw: it is a careful colour-science treatment of log footage.)

## Bozza di richiesta a Blackmagic (feature request)
> Please consider reading Sony XAVC MP4 acquisition metadata (colour profile, EI/ISO, white balance Kelvin/tint, lens,
> aperture) natively and exposing the existing Sony RAW-style controls for FX30/FX3/a7 series MP4 files, as already done
> for XAVC-I MXF. The data is present in the files' non-real-time metadata; an open-source reference implementation of the
> parsing and of the as-shot development is at https://github.com/Mecena-SRL/SLogMetaRaw (GPL-3), usable as a specification.
> Also useful in the scripting API: an editable per-clip "As Shot" white balance/ISO and a way to attach OpenFX defaults.

Nota: la bozza non promette che Blackmagic integri il codice (GPL-3: la licenza va rispettata in caso di riuso).

## Ricerca del 3 dicembre (ancora nessun post inviato)
Altri thread pertinenti, da citare con la stessa bozza (sintesi dai post degli utenti, non verificata da Blackmagic; gli
indirizzi con `t=` vengono da una ricerca precedente e non sono stati riaperti il 7 dicembre):
- FX30 in Resolve Studio 20, controlli RAW: <https://forum.blackmagicdesign.com/viewtopic.php?f=21&t=221702>
- Controlli RAW per XAVC-I dell'FX30: <https://forum.blackmagicdesign.com/viewtopic.php?f=21&t=194515>
- A7S III XAVC S-I: <https://forum.blackmagicdesign.com/viewtopic.php?f=21&t=188894>
- Sony FX9/a7S III metadata: <https://forum.blackmagicdesign.com/viewtopic.php?f=21&t=118396>
- FX6 Cine EI S-Log3 a ISO base: <https://forum.blackmagicdesign.com/viewtopic.php?f=21&t=236204>
- Metadata in Resolve vs Catalyst Browse: gli utenti riportano che negli MP4 manca ad esempio il Kelvin impostato in camera
  (presente nell'MXF). È esattamente ciò che il plugin legge dai metadata non-real-time.

## Ricerca del 7 dicembre (ancora nessun post inviato)
Ricerca web (nessun accesso diretto al forum). Nessun thread datato 2026 trovato; i risultati sono quelli già elencati
sopra (p=1148411, 1148309, 1010692, 651616, 760663, 709845) più:
- Importing Metadata (continuazione): <https://forum.blackmagicdesign.com/viewtopic.php?p=710579>
- Gyro dei Venice: <https://forum.blackmagicdesign.com/viewtopic.php?p=829836> e <https://forum.blackmagicdesign.com/viewtopic.php?p=760304>
  (un utente elenca Venice, FX9, FX6, FX3, a7S III, a7C e ZV-1 come camere che registrano il gyro; riguarda Catalyst
  Browse, non i controlli RAW. Interessa il nodo Stabilize.)

Cosa dicono i post (riportato, **non verificato**):
- Il requisito per i controlli RAW è contestato: un utente li lega a Cine EI + XAVC-I + MXF (FX6/FX9, non FX30/FX3/a7S III);
  un altro risponde che sull'FX30 funzionano sia in Cine EI sia in Flex ISO dopo la ricodifica in XAVC-I MXF con Catalyst
  Browse. Sull'a7S III la ricodifica ha dato metadata mancanti.
- Lo spiegano col contenitore: l'MXF porta più metadata dell'MP4. Il plugin legge invece i metadata non-real-time dell'MP4
  senza ricodificare: è la differenza da dire, senza promettere i controlli RAW di Resolve.

Cosa fare, a mano (serve un account Blackmagic; inviare testo a un servizio esterno non è stato fatto):
1. Postare la «Bozza di risposta» nei thread FX30/FX3 in MP4 più recenti (p=1148411, 1148309), con la dichiarazione di
   interesse già nella bozza. Una risposta per thread, non in massa.
2. Inviare la «Bozza di richiesta a Blackmagic» dal modulo di feedback di Resolve o nella sezione feature request del forum.
   Sul riuso del codice: la GPL-3 va rispettata; l'invito è a usarlo come specifica.
Tracciamento: issue dedicata (vedi #35 per la wiki, stessa logica di «lavoro che richiede una persona»).

## Ricerca dell'8 dicembre 2026
Nessun thread nuovo del 2026 con metadata Sony negli MP4; nessun testo inviato. Thread recenti toccati dalla ricerca,
da leggere prima di rispondere (fonti: post di utenti, non verificati da Blackmagic):
- <https://forum.blackmagicdesign.com/viewtopic.php?f=21&t=229317> (grading di footage log)
- <https://forum.blackmagicdesign.com/viewtopic.php?f=21&t=229790> (S-Log3 registrato su Video Assist 12G: controlli ISO/WB grigi perché non è raw)
- <https://forum.blackmagicdesign.com/viewtopic.php?f=2&t=229527> (Video Assist FX3, ProRes RAW)
Conferma di quanto sopra: i controlli RAW Sony si attivano solo per XAVC-I MXF; per gli MP4 la soluzione citata resta Catalyst Browse.
Il thread dei ProRes da registratore esterno (t=229790) è pertinente alla #7 (copia metadata per timecode).
