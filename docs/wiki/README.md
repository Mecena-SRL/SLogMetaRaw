# Wiki corretta e multilingua (da pubblicare)

Questi file sono la versione pronta da copiare nella wiki GitHub del progetto (`<repo>.wiki.git`), che continua ad avere
il problema descritto nella #35 (`Wiki-Software.md` con tre copie sovrapposte e HTML incollato in chiaro, `Home.md` con
link doppi malformati `[[testo](url)](url)`, nessuna traduzione) — confermato di nuovo il 12 ottobre clonando
`https://github.com/Mecena-SRL/SLogMetaRaw.wiki.git`: il problema è ancora lì, non è mai stato pubblicato il fix.

**Contenuto, aggiornato al 7 dicembre:**
- `Home.md` / `Home-it.md` / `Home-es.md` / `Home-pt.md` / `Home-zh.md` — pagina iniziale, con selettore di lingua, una
  sola copia pulita per lingua, URL aggiornati a `Mecena-SRL/SLogMetaRaw`.
- `Wiki-Software.md` — guida utente in inglese, aggiornata alla **4.4.0** (novità del Creative nella 4.3.0 e 4.3.1; pannelli Develop e Detail nuovi; sezione 8 riscritta per il nodo Creative, 2026-11-24), con una sezione nuova
  (§15, "Linux and Windows (experimental)") che non c'era nella versione precedente di questo file.
- `Wiki-Software-it.md` / `-es.md` / `-pt.md` / `-zh.md` — la stessa guida nelle altre 4 lingue del progetto, adattata
  dalle rispettive traduzioni di `README.*.md` più il materiale solo-wiki (ricette, casi speciali, FAQ) tradotto a parte.

**Perché non è ancora pubblicata.** Le wiki GitHub non hanno un'API "contents" come il repository principale: si
modificano solo clonando e pushando `<repo>.wiki.git` con credenziali git dirette. Questa sessione può clonare quel
repository (è pubblico in lettura) ma **non può pusharlo**: il proxy di rete nega l'accesso in scrittura perché
`Mecena-SRL/SLogMetaRaw.wiki` non è nell'elenco dei repository autorizzati della sessione (verificato di nuovo il 12
ottobre, con `Mecena-SRL/SLogMetaRaw` nell'elenco: la wiki è un repository git a parte e l'API di GitHub non la espone,
quindi non si può aggiungere). Serve un intervento manuale con un account che ha scrittura sul repository.

**Per pubblicarle:**

| Pagina wiki | File |
|---|---|
| Home | `Home.md` / `Home-it.md` / `Home-es.md` / `Home-pt.md` / `Home-zh.md` |
| User Guide | `Wiki-Software.md` / `Wiki-Software-it.md` / `Wiki-Software-es.md` / `Wiki-Software-pt.md` / `Wiki-Software-zh.md` |

Solo la guida utente è tradotta in tutte le lingue; il testo tecnico dei deep dive (`docs/TONE_MAPPING.md` ecc.) resta
in italiano in ogni versione, come per il resto del progetto.

## Aggiornamento del 7 dicembre
Controllato di nuovo: `git clone` della wiki funziona (due file, `Home.md` e `Wiki-Software.md`, ancora quelli corrotti),
il push è negato dal proxy della sessione (403, repository non autorizzato). Una GitHub Action nel repository che
copia `docs/wiki/` sulla wiki con il token del workflow risolverebbe in modo stabile: va deciso e aggiunto da una persona
(la sessione automatica non l'ha creata). Fino ad allora il comando qui sotto, 2 minuti.

## Come ripubblicare dopo una modifica qui

```bash
git clone https://github.com/Mecena-SRL/SLogMetaRaw.wiki.git
cp docs/wiki/*.md SLogMetaRaw.wiki/
cd SLogMetaRaw.wiki && git add -A && git commit -m "Wiki: guida ripulita, multilingua, versione 4.4.0" && git push
```

Dopo il push, chiudere/aggiornare la #35 (il problema che descrive sarà risolto) e segnalare qui se qualcosa non torna
nelle traduzioni: non hanno avuto una revisione madrelingua.
