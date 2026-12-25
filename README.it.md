# Universal Converter

<p align="center"><img src="docs/cover.svg" width="400" alt=""></p>

🇬🇧 [English](README.md) · 🇮🇹 **Italiano**

**Un convertitore di file self-hosted, in stile iLovePDF.** Documenti, fogli di calcolo, presentazioni, immagini, audio, video, sottotitoli, ebook, dati, font e archivi: circa **200 formati** e oltre **3.000 combinazioni**, più gli **strumenti PDF** (unire, dividere, comprimere, ruotare, OCR), tutto sul tuo server. I file non escono dalla tua rete e vengono cancellati da soli dopo qualche ora.

[![Test](https://github.com/EmaLau/universal-converter/actions/workflows/tests.yml/badge.svg)](https://github.com/EmaLau/universal-converter/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/EmaLau/universal-converter)](https://github.com/EmaLau/universal-converter/releases)
[![Immagine Docker](https://img.shields.io/badge/ghcr.io-universal--converter-2496ED?logo=docker&logoColor=white)](https://github.com/EmaLau/universal-converter/pkgs/container/universal-converter)
![Python](https://img.shields.io/badge/python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Nextcloud](https://img.shields.io/badge/Nextcloud-30--36-0082C9?logo=nextcloud&logoColor=white)
![Licenza](https://img.shields.io/badge/licenza-AGPL--3.0-blue)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshot-home-dark.png">
    <img src="docs/screenshot-home.png" width="900" alt="Pagina iniziale di Universal Converter: strumenti pronti e strumenti PDF">
  </picture>
</p>

| Più file insieme | Strumenti PDF | Nextcloud: tasto destro → Converti in… |
|---|---|---|
| ![Quattro file convertiti in PDF, WEBP e XLSX](docs/screenshot-convert.png) | ![Unisci PDF con le frecce per l'ordine](docs/screenshot-pdf-merge.png) | ![Il sottomenu Converti in di Nextcloud File](docs/screenshot-nextcloud.png) |

| Più operazioni in fila | Nextcloud: tasto destro → Strumenti PDF |
|---|---|
| ![OCR, compressione e conversione in un colpo solo](docs/screenshot-chain.png) | ![Il sottomenu Strumenti PDF di Nextcloud File](docs/screenshot-nextcloud-pdf.png) |

Le schermate mostrano l'interfaccia in inglese; con il selettore IT / EN (o un browser in italiano) è tutta in italiano.

## Funzionalità

- **Pagina web** con strumenti pronti ("Word in PDF", "HEIC in JPG", "JSON in Excel"…), trascinamento e conversione di più file insieme.
- **Opzioni e preset**: qualità e dimensione delle immagini, rimozione dei metadati, risoluzione e qualità dei video, bitrate dell'audio, taglio, pagine e DPI dei PDF; preset pronti ("Foto per il web", "Video per WhatsApp"…) e salvati da te.
- **Anteprima prima di scaricare** (immagini, prima pagina dei documenti, audio e video, testo), **conversioni recenti**, **incolla** dagli appunti, conversione **da un indirizzo web** e **app installabile** con il menu Condividi del sistema.
- **Oltre ai formati**: slide in PDF in **PowerPoint** modificabile, PDF in Word *identico all'originale*, **tabelle dei PDF** in Excel/CSV, **pagine web** come articoli puliti con le immagini (PDF, Word, Markdown), **trascrizione di audio e video** in testo o sottotitoli con un servizio Whisper locale facoltativo, e **conversioni in blocco** di interi archivi e cartelle.
- **Risultati migliori da soli**: OCR automatico delle scansioni, sostituti liberi dei caratteri commerciali (Gill Sans, Century Gothic, Garamond…) e una cartella per i propri, controllo delle pagine dopo PDF → Word, sottotitoli estratti dai video o aggiunti, un CSV per foglio, email (EML, MSG) in PDF, diagrammi Graphviz.
- **Strumenti PDF**: unisci più PDF nell'ordine scelto, dividi per pagina o per intervallo, estrai o togli pagine, ruota, comprimi e fai l'**OCR** delle scansioni per renderle ricercabili (Tesseract, con italiano e inglese); **oscura** davvero parole, dati personali e zone, metti la tua **firma**, **confronta** due versioni; e poi riordina le pagine, password, numeri e filigrana, annotazioni, moduli, scanner, PDF/A, riparazione: **25 strumenti** in tutto.
- **Catene di operazioni**: OCR, numeri di pagina e compressione in un colpo solo; si salvano con un nome e si usano dalla pagina web, dall'API e da Nextcloud. Con la **cartella magica** i file messi in una cartella di Nextcloud vengono elaborati da soli.
- **Conversioni a catena**: se non esiste un programma che converte direttamente, il server trova il percorso più breve. Markdown → PDF diventa Pandoc + LibreOffice, JSON → Excel diventa JSON → CSV → XLSX.
- **Veloce dove si può**: i video già compatibili vengono copiati senza ricodifica, in pochi secondi.
- **API JSON** per script e altre applicazioni, con **chiavi API** (permessi per funzione, revocabili, gestite nella pagina `/admin`) e documentazione interattiva su `/apidocs`.
- **App Nextcloud** (facoltativa): tasto destro su un file → **Converti in ▸ formato**, o su un PDF → **Strumenti PDF ▸ …** (unisci, comprimi, OCR, password, le tue catene), e il risultato appare accanto all'originale.
- **PDF automatici** (facoltativi) accanto agli appunti Xournal++ e ai documenti Office in Nextcloud.
- **Integrazioni**: webhook a fine lavoro (firmati con HMAC), limiti per chiave API (lavori contemporanei, MB al giorno), metriche Prometheus su `/metrics` e i vecchi indirizzi API di [Plico](https://github.com/EmaLau/plico), il progetto per i PDF che ora fa parte di questo ([come passare](server/docs/documentazione.md#passare-da-plico)).
- **Robusto**: coda con limite di conversioni contemporanee, tempi massimi, limite di dimensione sui file creati, pulizia automatica e una prova con file malformati su ogni immagine.

| Categoria | Alcuni formati |
|---|---|
| Documenti | PDF, DOCX, ODT, RTF, Markdown, HTML, LaTeX, AsciiDoc, Typst, Pages, Xournal++ |
| Fogli di calcolo e presentazioni | XLSX, ODS, CSV, Numbers, PPTX, ODP, Keynote |
| Immagini e disegni | JPG, PNG, WEBP, HEIC, AVIF, SVG, EPS, PSD, RAW delle fotocamere, CorelDRAW, Visio |
| Audio e video | MP3, FLAC, WAV, OPUS, MP4, MKV, MOV, WEBM, GIF |
| Altro | sottotitoli (SRT, VTT, ASS), ebook (EPUB, MOBI, AZW3, CBR), dati (JSON, YAML, TOML), font (TTF, OTF, WOFF2), archivi (ZIP, 7Z, RAR, TAR.ZST, ISO) |

## Avvio rapido

Serve Docker con Docker Compose.

```bash
git clone https://github.com/EmaLau/universal-converter.git
cd universal-converter
docker compose pull      # immagine pronta da ghcr.io (linux/amd64 e linux/arm64)
docker compose up -d
```

Apri <http://localhost:8080>. La documentazione completa, in italiano e in inglese, è su <http://localhost:8080/docs>. L’interfaccia segue la lingua del browser e ha un selettore IT / EN nell’intestazione.

Per costruire l'immagine da te (altre architetture, oppure un altro ID utente con `CONVERTER_UID`/`CONVERTER_GID`) usa `docker compose up -d --build`. La prima build scarica LibreOffice, FFmpeg, Calibre e gli altri programmi: richiede qualche minuto.

**Ti servono solo gli strumenti PDF?** Il tag `pdf` occupa meno della metà (senza LibreOffice, Calibre e FFmpeg): `CONVERTER_TAG=pdf docker compose up -d`.

Senza clonare il repository basta un comando: `docker run -d -p 127.0.0.1:8080:8080 -v converter-work:/work ghcr.io/emalau/universal-converter:latest`.

Per verificare che tutte le conversioni funzionino:

```bash
docker compose exec converter python3 /app/selftest.py
```

> **Nota sulla sicurezza.** La pagina web non ha login (le chiavi API riguardano solo gli script) e di base risponde solo su `127.0.0.1`. Aprilo alla rete solo se è fidata (casa, VPN), oppure mettilo dietro un reverse proxy con autenticazione. Non esporlo direttamente su Internet.

## Configurazione

Copia `.env.example` in `.env` e modifica quello che ti serve. Le opzioni principali:

| Variabile | Predefinito | Descrizione |
|---|---|---|
| `CONVERTER_BIND` / `CONVERTER_PORT` | `127.0.0.1` / `8080` | Dove pubblicare il servizio (`0.0.0.0` per tutta la rete) |
| `MAX_PARALLEL` | `2` | Conversioni contemporanee |
| `RETAIN_HOURS` | `6` | Dopo quante ore si cancellano i risultati |
| `MAX_UPLOAD_GB` | `20` | Dimensione massima di un file caricato |
| `MAX_OUTPUT_GB` | `50` | Dimensione massima di ogni file creato durante una conversione |
| `DISABLED_CONVERSIONS` | vuoto | Conversioni da nascondere, es. `heic>avif,pdf>epub` |

L'elenco completo è in [`.env.example`](.env.example) e nella [documentazione](server/docs/documentazione.md#configurazione).

## API in breve

```bash
# carica un file e scegli il formato
id=$(curl -s -F file=@relazione.docx -F target=pdf http://localhost:8080/api/jobs | jq -r .id)

# controlla lo stato: queued, running, done o error
curl -s http://localhost:8080/api/jobs/$id

# scarica il risultato
curl -OJ http://localhost:8080/api/jobs/$id/download
```

Gli strumenti PDF funzionano allo stesso modo, con uno o più file e le opzioni dello strumento:

```bash
# unisci in quest'ordine, OCR di una scansione, compressione forte
curl -s -F files=@a.pdf -F files=@b.pdf http://localhost:8080/api/pdf/merge
curl -s -F files=@scansione.pdf -F lang=ita+eng http://localhost:8080/api/pdf/ocr
curl -s -F files=@pesante.pdf -F level=high http://localhost:8080/api/pdf/compress
```

Strumenti: `merge`, `split`, `extract`, `remove`, `rotate`, `compress`, `ocr`, `redact`, `sign`, `organize`, `stamp` e altri (elenco e opzioni su `GET /api/pdf`).

Altri endpoint: `GET /api/formats` (formati supportati), `GET /api/plan/{da}/{a}` (passaggi previsti), `DELETE /api/jobs/{id}` (cancella subito), `GET /healthz`. I dettagli sono nella [documentazione dell'API](server/docs/documentazione.md#api) e, su ogni server, in `/apidocs`.

**Chiavi API.** Imposta `CONVERTER_ADMIN_PASSWORD` e apri `/admin` per creare chiavi con un nome e dei permessi (`formats`, `convert`, `jobs`). Gli script le mandano nell'intestazione `apikey` (`curl -H "apikey: uconv_..." ...`); la pagina web non ne ha bisogno. Un interruttore in `/admin` rende la chiave obbligatoria per le API. Vedi [Chiavi API](server/docs/documentazione.md#chiavi-api).

## Nextcloud

```bash
cp -r nextcloud-app /percorso/nextcloud/custom_apps/universal_converter
occ app:enable universal_converter
occ config:app:set universal_converter converter_url --value=http://indirizzo-del-convertitore:8080
```

L'indirizzo deve essere raggiungibile dal server Nextcloud. Installazione e funzionamento sono spiegati nella [documentazione](server/docs/documentazione.md#integrazione-con-nextcloud), insieme ai [PDF automatici](server/docs/documentazione.md#pdf-automatici-per-nextcloud).

## Struttura

```
server/            servizio web (FastAPI) e Dockerfile
  converter/       codice: API, coda dei lavori, grafo delle conversioni, convertitori
  docs/            documentazione completa (diventa la pagina /docs)
  tests/           test con pytest (a ogni push con GitHub Actions)
  selftest.py      prova vera di tutte le conversioni
nextcloud-app/     app Nextcloud "Converti in"
pdf-watcher/       PDF automatici per Nextcloud
```

## Sviluppo

```bash
cd server
python3 -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/python -m pytest
```

Per aggiungere un formato basta una funzione in `tools.py` e una riga in `graph.py`: menu, percorsi a catena e app Nextcloud si aggiornano da soli. La guida passo passo è nella sezione [Sviluppo](server/docs/documentazione.md#sviluppo).

## Contribuire

Segnalazioni, idee e pull request sono benvenute: vedi [CONTRIBUTING.md](CONTRIBUTING.md). Le novità di ogni versione sono in [CHANGELOG.md](CHANGELOG.md), le funzioni in programma in [ROADMAP.md](ROADMAP.md) (in inglese).

## Documentazione

La [documentazione completa](server/docs/documentazione.md) copre installazione, configurazione, uso, API, funzionamento interno, Nextcloud, sicurezza, manutenzione, problemi noti e domande frequenti. Ogni server la mostra anche su `/docs`.

## Licenza

[GNU Affero General Public License v3.0](LICENSE). Puoi usare, modificare e ridistribuire il progetto liberamente. Se lo modifichi e lo offri come servizio in rete, devi rendere disponibile anche il codice sorgente delle tue modifiche.
