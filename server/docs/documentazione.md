---
title: Universal Converter
pagetitle: Universal Converter — Documentazione
lang: it
---

# Panoramica

Universal Converter è un convertitore di file **self-hosted**: lo installi sul tuo computer o sul tuo server e converte documenti, fogli di calcolo, presentazioni, disegni, immagini, audio, video, sottotitoli, ebook, dati, font e archivi. Ha anche gli strumenti PDF (unire, dividere, estrarre e togliere pagine, ruotare, comprimere, OCR). È pensato come un'alternativa privata a servizi come iLovePDF o CloudConvert: i file non escono mai dalla tua rete e vengono cancellati da soli dopo qualche ora.

Il progetto ha tre parti indipendenti:

| Parte | Cartella | A cosa serve |
|---|---|---|
| **Server** | `server/` | Pagina web e API JSON. È il cuore del progetto e funziona da solo. |
| **App Nextcloud** | `nextcloud-app/` | Facoltativa: aggiunge **Converti in…** al menu dei file di Nextcloud e usa il server per convertire. |
| **PDF automatici** | `pdf-watcher/` | Facoltativo: crea un PDF accanto agli appunti Xournal++ e ai documenti Office degli utenti Nextcloud. |

## In numeri

- circa **200 estensioni** in ingresso;
- oltre **3.000 combinazioni** sorgente → destinazione;
- **17 programmi** (LibreOffice, FFmpeg, ImageMagick, Pandoc, Calibre, Poppler, Ghostscript, qpdf, OCRmyPDF con Tesseract, librsvg, LibRaw, img2pdf, pdf2docx, libarchive, 7-Zip, Xournal++, fontTools) più conversioni scritte in Python per i dati;
- **25 strumenti PDF**: pagine (unire, dividere, riordinare, formato, più pagine per foglio…), modifica (firma, annotazioni, moduli, filigrana), sicurezza (oscurare, password, metadati, confronto, riparazione), scanner, OCR e PDF/A;
- un autotest che prova davvero ogni combinazione dei file di esempio (oltre 300 conversioni).

# Formati supportati

I formati sono divisi in categorie. La pagina web e l'app Nextcloud mostrano, per ogni file, solo le destinazioni che hanno senso.

| Categoria | Estensioni |
|---|---|
| Documento | PDF, DOCX, ODT, DOC, RTF, TXT, HTML, MD, TEX, RST, AsciiDoc (ADOC), Typst (TYP), Org, Pages, WordPerfect (WPD), Works (WPS), FODT, AbiWord (ABW), StarOffice (SXW), Lotus Word Pro (LWP), Hangul (HWP), Jupyter (IPYNB), Textile, DocBook (DBK), MediaWiki (WIKI), Texinfo (TEXI), OPML, txt2tags (T2T), Xournal++ (XOPP) |
| Foglio di calcolo | XLSX, ODS, XLS, CSV, TSV, Numbers, FODS, XLSB, StarOffice (SXC), DIF, SYLK (SLK), dBase (DBF), Lotus (WK1) |
| Presentazione | PPTX, ODP, PPT, Keynote (KEY), FODP, StarOffice (SXI) |
| Disegno | SVG, EPS, PS, Visio (VSD, VSDX), ODG, Publisher (PUB), CorelDRAW (CDR), WMF, EMF |
| Immagine | JPG, PNG, WEBP, HEIC, AVIF, GIF, TIFF, BMP, ICO, JPEG 2000 (JP2), QOI, TGA, PSD, PPM, PBM, PGM, PNM, PCX, DDS, HDR, GIMP (XCF), XPM, APNG e i RAW delle fotocamere (DNG, CR2, CR3, NEF, ARW, RAF, ORF, RW2) |
| Audio | MP3, M4A, WAV, FLAC, OGG, OPUS, AAC, AIFF, WMA, AC3, MKA, AMR, DTS, APE, WavPack (WV), CAF, AU, MP2, TTA |
| Video | MP4, MKV, MOV, WEBM, AVI, WMV, FLV, M4V, 3GP, MTS, MPG, TS, OGV, VOB, MXF, ASF, RM, RMVB, F4V, DIVX, DV |
| Sottotitoli | SRT, VTT, ASS, SSA |
| Ebook | EPUB, MOBI, AZW3, AZW, FB2, LIT, PDB, HTMLZ, TXTZ, LRF, fumetti (CBZ, CBR, CB7), CHM, SNB, TCR, PML |
| Dati | JSON, YAML, TOML |
| Font | TTF, OTF, WOFF, WOFF2 |
| Archivio | ZIP, 7Z, TAR.GZ, TAR.XZ, TAR.BZ2, TAR.ZST, TAR, RAR, ISO, CAB, CPIO, LHA |

Sono riconosciuti anche i sinonimi più comuni: `.jpeg` e `.jfif` come JPG, `.tif` come TIFF, `.yml` come YAML, `.tgz` come TAR.GZ, `.docm` come DOCX e così via.

L'elenco completo e sempre aggiornato delle combinazioni si trova nella pagina web, alla voce **Tutti i formati supportati**, oppure nell'API `GET /api/formats`.

## Alcuni esempi

| Da | A | Come |
|---|---|---|
| Word, ODT, RTF, Pages | PDF | LibreOffice |
| PDF | Word | pdf2docx (solo da un PDF originale, non da uno appena generato); con *Impaginazione: identica* ogni pagina diventa un'immagine |
| PDF | Excel, CSV o JSON | PyMuPDF: le **tabelle** del PDF (in Excel un foglio per tabella); le scansioni passano prima dall'OCR automatico |
| Email EML e MSG (Outlook) | PDF, Word, HTML, Markdown… o ZIP | Python: messaggio leggibile con intestazioni e immagini incorporate, oppure gli **allegati** in uno ZIP |
| Graphviz (`.gv`, `.dot`) | SVG, PNG, PDF | Graphviz (`dot`) |
| Video con sottotitoli | SRT, VTT, TXT | FFmpeg: la traccia di sottotitoli contenuta nel video (senza Whisper) |
| Excel con più fogli | CSV | LibreOffice: un CSV per foglio, in uno ZIP |
| Audio e video | SRT, VTT o testo | **Trascrizione** con un servizio Whisper separato e facoltativo (`WHISPER_URL`) |
| ZIP, 7Z, RAR, TAR… | qualsiasi formato tra i più usati | **Conversione in blocco**: ogni file dell'archivio nel formato scelto, in uno ZIP con le stesse cartelle |
| PDF (slide) | PowerPoint | LibreOffice: una slide per pagina, con le caselle di testo modificabili al loro posto; con *Impaginazione: identica* ogni pagina diventa un'immagine |
| PDF | JPG o PNG | Poppler, un'immagine per pagina; con più pagine si riceve uno ZIP |
| PDF | SVG | Poppler, un SVG vettoriale per pagina |
| HEIC (foto iPhone) | JPG | ImageMagick |
| Video | MP4 | FFmpeg: se i codec sono già compatibili copia i flussi senza ricodificare, quindi in pochi secondi |
| Video | GIF | FFmpeg, i primi 60 secondi, 12 fotogrammi al secondo, al massimo 640 px di larghezza |
| Markdown | PowerPoint | Pandoc: una slide per ogni titolo |
| Markdown | PDF | Pandoc (MD → DOCX) + LibreOffice (DOCX → PDF) |
| JSON | Excel | Python (JSON → CSV) + LibreOffice (CSV → XLSX) |
| Excel | JSON | LibreOffice (XLSX → CSV) + Python (CSV → JSON) |
| SRT | VTT | FFmpeg |
| TTF, OTF | WOFF2 | fontTools |
| RAR, 7Z, ISO | ZIP | libarchive |

# Installazione

## Con Docker Compose (consigliato)

Serve Docker con il plugin Compose.

```bash
git clone https://github.com/EmaLau/universal-converter.git
cd universal-converter
cp .env.example .env        # facoltativo
docker compose pull         # immagine pronta da ghcr.io/emalau/universal-converter
docker compose up -d
```

Poi apri <http://localhost:8080>.

L'immagine pronta viene pubblicata da GitHub Actions a ogni release (tag `latest`, `2.2`, `2.2.0`…), dopo che l'autotest è passato al suo interno. È costruita per linux/amd64 e linux/arm64 (Raspberry Pi, Mac con Apple Silicon), ognuna in modo nativo sul suo runner, e gira con l'utente 1000. Per costruirla da te (un altro ID utente con `CONVERTER_UID`/`CONVERTER_GID`, modifiche locali) usa invece `docker compose up -d --build`.

La prima build scarica LibreOffice, FFmpeg, Calibre e gli altri programmi: circa 500 MB da scaricare e un'immagine finale di circa 3,5 GB. A seconda della connessione richiede 5-20 minuti. Le build successive sono molto più veloci: i programmi stanno in un livello separato dell'immagine e restano in cache, e se cambi solo il codice la build richiede pochi secondi.

Per controllare che tutto funzioni:

```bash
docker compose exec converter python3 /app/selftest.py
```

## Con Docker, senza Compose

```bash
docker build -t universal-converter server/
docker run -d --name universal-converter -p 127.0.0.1:8080:8080 \
  -v converter-work:/work universal-converter
```

## Senza Docker (sviluppo)

Il server è un normale pacchetto Python (FastAPI). Per lavorare sul codice:

```bash
cd server
python3 -m venv .venv
.venv/bin/pip install -e ".[test]"
WORK_DIR=/tmp/converter .venv/bin/uvicorn --factory converter.app:create_app --reload
```

Senza i programmi di conversione installati sul computer, la pagina e l'API funzionano, ma le conversioni falliscono. Per le conversioni vere usa Docker.

## Architetture

L'immagine si basa su Debian 13 (trixie) e funziona sia su x86-64 (PC, NAS, server) sia su ARM64 (Mac con Apple Silicon, Raspberry Pi 4/5). L'immagine pronta su ghcr.io contiene entrambe le versioni.

## Immagine «solo PDF»

Se ti servono solo gli strumenti PDF, usa il tag `pdf` (oppure `3.0-pdf`, `3.0.0-pdf`): circa 400 MB da scaricare invece di 1 GB, e 1,5 GB sul disco invece di 3,8. Non contiene LibreOffice, Calibre, FFmpeg, Pandoc e ImageMagick, quindi restano tutti gli strumenti PDF, le catene, l'OCR, le conversioni da PDF a Word, Excel, testo, HTML e immagini, e le immagini in PDF.

```bash
CONVERTER_TAG=pdf docker compose up -d                                   # con Compose (o CONVERTER_TAG=pdf in .env)
docker build --build-arg EDITION=pdf -t universal-converter:pdf server/   # costruita da te
```

Le due immagini usano gli stessi dati: si può passare dall'una all'altra cambiando il tag.

# Configurazione

Le impostazioni si scrivono in `.env`, nella cartella principale del progetto (parti da `.env.example`). Docker Compose le passa al container come variabili d'ambiente.

| Variabile | Predefinito | Descrizione |
|---|---|---|
| `CONVERTER_BIND` | `127.0.0.1` | Indirizzo su cui pubblicare il servizio. `127.0.0.1` lo rende raggiungibile solo dal computer stesso, `0.0.0.0` da tutta la rete. |
| `CONVERTER_PORT` | `8080` | Porta pubblicata. |
| `MAX_PARALLEL` | `2` | Conversioni eseguite contemporaneamente; le altre aspettano in coda. Ogni LibreOffice o FFmpeg usa molta CPU e memoria: alzalo solo se il server ha risorse. |
| `MAX_QUEUE` | `200` | Lavori tenuti in memoria (in coda + in corso + finiti e non ancora cancellati). Oltre questo numero il server risponde `503 Troppi lavori in corso`. |
| `RETAIN_HOURS` | `6` | Ore dopo le quali il risultato di un lavoro finito viene cancellato. |
| `MAX_UPLOAD_GB` | `20` | Dimensione massima di un file caricato. |
| `MAX_OUTPUT_GB` | `50` | Dimensione massima di **ogni file** scritto da un programma durante una conversione. Se un programma si blocca e continua a scrivere, il sistema lo ferma al raggiungimento del limite e il lavoro finisce con un errore chiaro, prima che il disco si riempia. |
| `DISABLED_CONVERSIONS` | vuoto | Conversioni da nascondere, separate da virgole. Esempio: `heic>avif,pdf>epub`. |
| `CONVERTER_ADMIN_PASSWORD` | vuoto | Password della pagina `/admin` per le [chiavi API](#chiavi-api). In alternativa si scrive nel file `/work/data/admin-password`. Senza password l'area admin resta disattivata. |
| `API_REQUIRE_KEY` | `false` | Valore iniziale dell'interruttore *Chiave obbligatoria per le API*; poi conta quello salvato nella pagina `/admin`. |
| `CONVERTER_ADMIN_LOGIN` | `true` | Valore iniziale dell'interruttore *Password per entrare in questa pagina*. |
| `PLICO_API` | `true` | I vecchi indirizzi API di Plico (vedi [Passare da Plico](#passare-da-plico)). `false` li spegne. |
| `NEXTCLOUD_URL` | *(vuoto)* | Indirizzo di Nextcloud per la [cartella magica](#cartella-magica-in-nextcloud), come lo raggiunge il server. Vuoto = funzione spenta. |
| `NEXTCLOUD_USER` | *(vuoto)* | Utente di Nextcloud che possiede la cartella. |
| `NEXTCLOUD_PASSWORD_FILE` | `/work/data/nextcloud-password` | File con una **password per le app** (Nextcloud: Impostazioni → Sicurezza), non quella di accesso. In alternativa `NEXTCLOUD_PASSWORD`. |
| `NEXTCLOUD_MAGIC_DIR` | `Convertitore` | Cartella che contiene le cartelle delle catene. |
| `NEXTCLOUD_POLL_SECONDS` | `60` | Secondi tra un controllo e l'altro (almeno 15). |
| `NEXTCLOUD_MAGIC_LANG` | `it` | Lingua delle sottocartelle: `it` (Fatti, Originali, Errori) o `en` (Done, Originals, Errors). |
| `WEBHOOK_SECRET` | *(vuota)* | Firma i webhook: `X-Converter-Signature: sha256=<HMAC-SHA256 del corpo>`. |
| `WEBHOOK_HOSTS` | *(vuota)* | Host ammessi in `callback_url`, separati da virgole (`n8n.lan, paperless`). Vuota = qualsiasi host. |
| `METRICS` | `true` | `false` spegne `GET /metrics`. |
| `PREVIEWS` | `true` | `false` spegne le anteprime dei risultati (`GET /api/jobs/{id}/preview`). |
| `URL_IMPORT` | `true` | `false` spegne la conversione di un file da un indirizzo web (`POST /api/fetch`). |
| `URL_ALLOW_PRIVATE` | `false` | `true` permette anche gli indirizzi della rete locale in `POST /api/fetch`: attivalo solo se il servizio non è raggiungibile da persone di cui non ti fidi. |
| `WHISPER_URL` | *(vuoto)* | Indirizzo di un servizio di trascrizione compatibile con OpenAI (`POST /v1/audio/transcriptions`), es. `http://whisper:8000`. Se è impostato compaiono audio/video → SRT, VTT e TXT (vedi [Trascrizione](#trascrizione-con-whisper)). |
| `WHISPER_MODEL` | `Systran/faster-whisper-small` | Modello chiesto al servizio (campo `model`); vuoto = quello predefinito del servizio. |
| `WHISPER_API_KEY` | *(vuoto)* | Chiave per il servizio di trascrizione, se la chiede (`Authorization: Bearer`). |
| `AUTO_OCR` | `true` | OCR automatico delle scansioni prima di PDF → Word, Excel/CSV/JSON e testo (vedi [Qualità dei risultati](#qualità-dei-risultati)). |
| `OCR_LANG` | `ita+eng` | Lingue di Tesseract per l'OCR automatico (installate nell'immagine: `ita`, `eng`). |
| `FONTS_DIR` | `/work/fonts` | Cartella con i propri caratteri (TTF, OTF): letti all'avvio, hanno la precedenza sui sostituti. |
| `TOOL_MEMORY_GB` | `3` | Memoria massima dei convertitori scritti in Python (pdf2docx, PyMuPDF, email, Graphviz). |
| `KEEP_JOBS` | `true` | I lavori sopravvivono al riavvio: quelli finiti restano scaricabili, quelli in coda o interrotti ripartono. `false` = un riavvio cancella tutto, come prima della 2.6. |
| `DATA_DIR` | `/work/data` | Cartella delle chiavi API e delle impostazioni dell'area admin. |
| `CONVERTER_CPUS` | `4` | CPU massime del container. |
| `CONVERTER_MEMORY` | `4G` | Memoria massima del container. |
| `CONVERTER_UID`, `CONVERTER_GID` | `1000` | Utente e gruppo che eseguono il servizio dentro il container. Sono anche i proprietari dei file di lavoro: impostali se monti una cartella del server al posto del volume. |
| `TZ` | `Europe/Rome` | Fuso orario. |

Dopo aver cambiato `.env`: `docker compose up -d`.

## Cartella di lavoro

Tutti i file temporanei stanno in `/work` dentro il container (in Docker Compose è il volume `converter-work`):

| Percorso | Contenuto |
|---|---|
| `/work/jobs/<id>/` | Un lavoro: file caricato, passaggi intermedi, risultato. |
| `/work/tmp/` | File temporanei dei programmi. |
| `/work/home/` | Profili e cache dei programmi (Calibre, Xournal++…). |
| `/work/disabled.json` | Conversioni disattivate (facoltativo, vedi [Manutenzione](#manutenzione)). |
| `/work/data/` | Chiavi API (solo l'impronta SHA-256), impostazioni dell'area admin, chiave segreta dei cookie e, se presente, il file `admin-password`. **Non** viene svuotata all'avvio. |

All'avvio la cartella `jobs` viene svuotata: i lavori vivono solo in memoria, quindi quelli di un avvio precedente non sono più raggiungibili.

# Uso della pagina web

La pagina principale si apre sul riquadro di caricamento: aggiungi un file di qualsiasi formato e scegli in cosa convertirlo. Sotto ci sono gli **strumenti** pronti ("Word in PDF", "HEIC in JPG", "JSON in Excel"…): alcuni in evidenza, gli altri per categoria o con la ricerca.

1. Scegli uno o più file, oppure trascinali in qualsiasi punto della pagina. Per partire da uno strumento, sceglilo prima.
2. Si apre la lista dei file, con sotto le opzioni (chiuse finché non servono).
3. Per ogni file scegli il formato di arrivo. Con più file, il menu sopra la lista **Converti tutti in** imposta lo stesso formato per tutti.
4. Premi **Converti**. Ogni file mostra caricamento, posizione in coda, passaggio in corso e, per audio, video ed ebook, la percentuale. **Annulla** lo ferma, anche sul server, e lascia il file pronto da riconvertire.
5. Quando un file è pronto compare **Scarica**; con più file pronti anche **Scarica tutti**.

Sotto gli strumenti, **Tutti i formati supportati** elenca per ogni formato di partenza tutte le destinazioni possibili.

Note:

- I file più grandi del limite (`MAX_UPLOAD_GB`) vengono segnalati subito, senza caricarli.
- Se una conversione fallisce, il messaggio spiega il motivo e il tasto **Riprova** la rimette in coda.
- I risultati restano scaricabili per `RETAIN_HOURS` ore, poi vengono cancellati.
- La pagina segue il tema chiaro o scuro del sistema operativo.

## Opzioni e preset

Sotto la lista dei file compare il riquadro **Opzioni**, con le opzioni che valgono per i formati scelti:

| Risultato | Opzioni |
|---|---|
| Immagini (ImageMagick) | Qualità (JPG, WEBP, HEIC, AVIF, JP2), lato lungo massimo in pixel (solo per rimpicciolire), togliere i metadati (data, GPS, fotocamera) |
| Video | Inizio e fine (`90`, `1:30`, `0:01:30.5`), risoluzione massima, qualità (MP4, MOV, MKV, WEBM…), bitrate dell'audio, metadati |
| Audio | Inizio e fine, bitrate (formati con perdita), audio mono, metadati |
| PDF in JPG o PNG | Risoluzione (72, 150, 300 DPI) e pagine (`2` oppure `3-5`, `4-` fino alla fine) |
| PDF in Word o PowerPoint | Impaginazione: *modificabile* (predefinita) oppure *identica all'originale*, con ogni pagina come immagine a 150 DPI (il testo non si modifica più, ma l'aspetto è esattamente quello del PDF) |

Con le opzioni ha senso anche **lo stesso formato** in uscita: in fondo al menu c'è per esempio *JPG (stesso formato)* per rimpicciolire una foto, o *MP4 (stesso formato)* per tagliare o alleggerire un video.

I **preset** riempiono formato e opzioni in un clic. Ci sono quelli predefiniti (*Foto per il web*, *Foto per email*, *Video per WhatsApp*, *Video leggero*, *Audio per podcast*, *Primi 30 secondi in MP3*, *Pagine PDF per la stampa*, *Word identico al PDF*) e quelli tuoi: **Salva come preset** ricorda formato e opzioni attuali nel browser.

## Anteprima, cronologia, indirizzi e incolla

- **Anteprima**: sui risultati pronti, il pulsante mostra l'immagine, la prima pagina di PDF e documenti, un lettore per audio e video (i formati che il browser non legge diventano un estratto di 30 secondi), il testo o l'elenco dei file di un archivio. `PREVIEWS=false` la spegne.
- **Conversioni recenti**: nella pagina iniziale, le ultime conversioni di questo browser, finché i file restano sul server (`RETAIN_HOURS`). La cronologia sta solo nel browser (localStorage).
- **Da un indirizzo**: nel campo sotto il pulsante si incolla un indirizzo `https://…`; il server scarica il file e poi lo converte come gli altri. Una **pagina web** diventa il suo articolo principale (titolo, testo e immagini, senza menu, pubblicità e script), pronto per PDF (proposto per primo), Word, EPUB o Markdown; nel Markdown le immagini restano collegate all'indirizzo originale. Gli indirizzi della rete locale sono rifiutati, anche per le immagini della pagina, salvo `URL_ALLOW_PRIVATE=true`; `URL_IMPORT=false` spegne la funzione.
- **Incolla** (⌘V / Ctrl+V) un file copiato, un'immagine (per esempio uno screenshot), un testo (diventa un file `.txt`) o un indirizzo.

## Cartelle e conversioni in blocco

- **Cartelle**: si può trascinare una cartella intera nella pagina, o sceglierla con **Una cartella**. Ogni file compare nella lista con il suo percorso, si sceglie il formato (anche per tutti insieme con *Converti tutti in*) e **Scarica tutti** restituisce uno ZIP con le stesse sottocartelle.
- **Archivi**: per uno ZIP (o 7Z, RAR, TAR, TAR.GZ…) il menu offre anche *Ogni file in PDF*, *Ogni file in JPG* e così via. Il server estrae l'archivio, converte ogni file che può arrivare a quel formato, copia quelli che ci sono già e salta gli altri; il risultato è `<nome>-<formato>.zip` con le stesse cartelle. Se qualcosa è stato saltato o non è riuscito, nello ZIP c'è `resoconto-conversione.txt`. File nascosti e `__MACOSX` vengono ignorati; al massimo 2.000 file per archivio.

## Qualità dei risultati

Dalla 2.6 il Convertitore controlla e corregge da solo i casi che davano risultati brutti:

- **OCR automatico.** Se un PDF non ha testo selezionabile nelle prime pagine (una scansione), PDF → Word, PDF → Excel/CSV/JSON e PDF → testo passano prima da OCRmyPDF (`OCR_LANG`, di base italiano e inglese). La nota del risultato lo dice. `AUTO_OCR=false` lo spegne.
- **Caratteri sostitutivi.** I caratteri commerciali più usati hanno un sostituto libero con le stesse misure o il più simile possibile: Calibri → Carlito, Cambria → Caladea, Gill Sans → Gillius ADF, Century Gothic → URW Gothic, Garamond → EB Garamond, Palatino/Book Antiqua → P052, Segoe UI → Open Sans e altri (`server/fonts.conf`). Così il testo non esce dalle caselle e le pagine non aumentano. Chi ha la licenza dei caratteri originali può metterli nella cartella `FONTS_DIR` (di base `/work/fonts`, nel volume): vengono letti all'avvio e hanno la precedenza.
- **Controllo del risultato.** Dopo PDF → Word il Convertitore impagina il Word e confronta le pagine con il PDF: se cambiano molto (per esempio 9 → 17) lo scrive nella nota e suggerisce *Impaginazione: identica*.
- **Sottotitoli.** Video → SRT/VTT/TXT prende la traccia di sottotitoli contenuta nel video (MKV, MP4…), senza bisogno di Whisper; se non c'è e Whisper è configurato, trascrive il parlato. Per **aggiungere** sottotitoli a un video, nel riquadro Opzioni c'è *Sottotitoli da aggiungere*: diventano una traccia che si accende e spegne nel lettore (MP4, MOV, MKV, WEBM), oppure, con *Sottotitoli impressi nel video*, sono disegnati nell'immagine e sempre visibili (gli altri formati li imprimono sempre).
- **Un CSV per foglio.** Excel, ODS o Numbers con più fogli → CSV restituisce uno ZIP con un CSV per foglio (prima usciva solo il primo).
- **Email.** EML e MSG di Outlook diventano un documento leggibile (oggetto, mittente, destinatari, data, elenco degli allegati, testo con le immagini incorporate) da cui si arriva a PDF, Word, Markdown; oppure → ZIP con gli allegati. Le immagini esterne, spesso usate per sapere se una mail è stata letta, non vengono caricate.
- **Diagrammi.** I file Graphviz (`.gv`, e i `.dot` che contengono un grafo) diventano SVG, PNG o PDF. Un `.dot` binario resta un modello di Word.

## Tabelle dei PDF

**PDF → Excel** (o CSV, JSON) cerca le tabelle in ogni pagina con PyMuPDF: in Excel ogni tabella diventa un foglio (`p3 t1` = pagina 3, prima tabella), nel CSV le tabelle sono una dopo l'altra separate da una riga vuota, nel JSON c'è un elenco con pagina e righe. Funziona bene con le tabelle che hanno righe o bordi; sulle scansioni prima serve lo strumento **OCR PDF**. La nota del risultato dice quante tabelle ha trovato.

## Trascrizione con Whisper

La trascrizione di audio e video in testo (`txt`) o sottotitoli (`srt`, `vtt`) usa un modello Whisper, che è pesante (da centinaia di MB a qualche GB) e va molto più veloce con una GPU: per questo non è nell'immagine del convertitore ma in un **servizio separato e facoltativo**, raggiunto con l'API compatibile con OpenAI `POST /v1/audio/transcriptions`. Vanno bene per esempio [speaches](https://github.com/speaches-ai/speaches) (faster-whisper), il server di [whisper.cpp](https://github.com/ggml-org/whisper.cpp) avviato con `--inference-path /v1/audio/transcriptions`, o LocalAI.

Con `WHISPER_URL` impostato compaiono le conversioni audio/video → SRT, VTT, TXT, gli strumenti *Video in sottotitoli* e *Audio in testo* e l'opzione **Lingua del parlato** (vuota = riconoscimento automatico). FFmpeg estrae l'audio (mono, 16 kHz, MP3 a 48 kbit/s: circa 20 MB per ora) e lo manda **solo** a quell'indirizzo. Esempio con Docker Compose, accanto al convertitore:

```yaml
services:
  converter:
    environment:
      WHISPER_URL: http://whisper:8000
      WHISPER_MODEL: Systran/faster-whisper-small
  whisper:
    image: ghcr.io/speaches-ai/speaches:latest-cpu   # oppure :latest-cuda con una GPU NVIDIA
    restart: unless-stopped
    volumes:
      - whisper-models:/home/ubuntu/.cache/huggingface/hub
volumes:
  whisper-models:
```

Il modello va scaricato una volta nel servizio di trascrizione; con speaches: `docker compose exec whisper curl -X POST http://localhost:8000/v1/models/Systran/faster-whisper-small` (circa 480 MB, restano nel volume `whisper-models`). Con il modello `small` su CPU un minuto di parlato si trascrive in pochi secondi. Se il servizio non risponde, la conversione finisce con *servizio Whisper non raggiungibile*.

## App installabile

La pagina si può installare come app (PWA): in Chrome ed Edge compare **Installa** nell'intestazione, su iPhone si usa *Condividi → Aggiungi alla schermata Home*. Su Android, e in Chrome sul computer, l'app installata compare anche nel menu **Condividi** del sistema: i file condivisi si aprono nel convertitore.

L'installazione e la condivisione richiedono **HTTPS** (o `localhost`): i browser non attivano il service worker su `http://`. Basta un reverse proxy con certificato, oppure `tailscale serve`. Su iPhone Safari non riceve file dal menu Condividi: lì servono i Comandi rapidi con l'API.

## Strumenti PDF

La parte **Strumenti PDF** della pagina iniziale li raccoglie in quattro gruppi: Pagine, Modifica, Sicurezza, Da e verso PDF. Funzionano come le conversioni (trascini i file, premi il pulsante, scarichi), ma al posto del formato di arrivo hanno delle opzioni:

| Strumento | Cosa fa | Opzioni |
|---|---|---|
| **Unisci PDF** | Più PDF e immagini in un solo PDF, nell'ordine mostrato: le frecce lo cambiano. I segnalibri dei documenti restano | Un segnalibro per ogni file (attivo di base) |
| **Dividi PDF** | Un PDF per pagina, oppure uno per intervallo; il risultato è uno ZIP | Intervalli, es. `1-3, 4-6, 7-` (vuoto = tutto il documento); pagine per file, se non ci sono intervalli |
| **Estrai pagine** | Un nuovo PDF con solo le pagine scelte | Pagine, es. `1-3, 5, 8-` |
| **Togli pagine** | Lo stesso PDF senza le pagine scelte | Pagine |
| **Ruota PDF** | Ruota tutte le pagine o solo alcune | 90° in senso orario, 180°, 90° in senso antiorario; pagine (vuoto = tutte) |
| **Comprimi PDF** | Ricomprime le immagini con Ghostscript. Se il risultato non è più piccolo, ricevi l'originale | Bassa (qualità di stampa), media, alta (file più piccolo); scala di grigi |
| **OCR PDF** | Aggiunge il testo riconosciuto sotto le immagini delle pagine (OCRmyPDF + Tesseract): le scansioni diventano ricercabili e copiabili | Lingue (di base `ita+eng`); rifare l'OCR sulle pagine che hanno già testo; raddrizzare le pagine storte |
| **Oscura PDF** | Toglie davvero parole, dati personali e zone: il testo e i pixel sotto i riquadri neri non ci sono più, non sono solo coperti | Parole o frasi, una per riga; indirizzi email, numeri di telefono, IBAN, codici fiscali, numeri di carte; zone disegnate sulla pagina; espressione regolare; togliere anche i metadati (attivo di base) |
| **Firma PDF** | Mette l'immagine della tua firma sulla pagina. È un'immagine, non una firma digitale con certificato | Firma disegnata a mano, oppure un'immagine (PNG, JPG o WebP); posizione disegnata sulla pagina (vuoto = in basso a destra nell'ultima pagina) |
| **Confronta PDF** | Le differenze tra due versioni, pagina per pagina: parole tolte e aggiunte, zone cambiate | Precisione, da 36 a 200 DPI (di base 72) |
| **Riordina pagine** | Sposta, gira, ripeti o togli le pagine sulle miniature | Ordine, scritto anche a mano: `3, 1-2, 4r90` (`r90` = girata di 90°) |
| **Formato e margini** | Porta tutte le pagine allo stesso formato, oppure toglie i margini | A4, A3, A5, Letter o Legal e margine; margini bianchi tolti da soli; margini precisi in millimetri |
| **Più pagine per foglio** | 2, 4, 6, 8, 9 o 16 pagine per foglio, o un opuscolo da stampare fronte-retro e piegare | Pagine per foglio, carta, spazio tra le pagine |
| **Numeri e filigrana** | Numeri di pagina, filigrana di testo o immagine, intestazione e piè di pagina | Posizione, formato, colore, opacità, inclinazione. Nei testi: `{n}` pagina, `{tot}` totale, `{date}` data, `{file}` nome |
| **Annota PDF** | Evidenziatore, testo, note, riquadri, frecce e disegno a mano sulla pagina | Annotazioni che restano modificabili, oppure parte della pagina |
| **Compila moduli** | Mostra i campi di un modulo PDF e li riempie | Campi bloccati dopo la compilazione |
| **Proteggi PDF** | Password per aprirlo, con cifratura AES-256. Se la dimentichi il file non si apre più | Permessi di stampa, copia e modifica; password di proprietario |
| **Sblocca PDF** | Toglie la password a un PDF che sai aprire | Password |
| **Metadati PDF** | Cambia titolo, autore, argomento e parole chiave | Togliere metadati, allegati, script e testo nascosto |
| **Ripara PDF** | Recupera un PDF danneggiato che non si apre | — |
| **Immagini in PDF** | Più immagini (anche HEIC) in un solo PDF, una per pagina. Le foto girate vengono raddrizzate | Pagina grande come l'immagine o di un formato fisso; margine |
| **Scanner** | Foto di documenti: trova i bordi del foglio, lo raddrizza e pulisce lo sfondo | A colori, scala di grigi, bianco e nero; carta |
| **Estrai le immagini** | Le immagini originali del PDF, in uno ZIP | — |
| **PDF in Xournal++** | Un file `.xopp` da annotare a mano | PDF come sfondo (in uno ZIP), oppure immagini in un solo file |
| **PDF/A** | Il formato per conservare i documenti a lungo | OCR delle scansioni |

Intervalli di pagine: `5` è una pagina, `1-3` un intervallo, `8-` dalla pagina 8 alla fine, separati da virgole. Con più file, tutti gli strumenti tranne Unisci, Confronta, Immagini in PDF e Scanner lavorano su ogni file con le stesse opzioni.

**File riservati.** Oscura, Firma, Proteggi, Sblocca e Compila moduli trattano file e opzioni come riservati: le opzioni (parole da togliere, firma, password, valori dei campi) non vengono mai scritte nello stato del lavoro e vengono dimenticate quando finisce, il lavoro non sopravvive a un riavvio e il risultato viene cancellato **dopo il primo download**, oppure dopo un'ora. Conservalo quando lo scarichi: non si può scaricare una seconda volta.

Una scansione non ha testo da cercare: passala prima da OCR PDF, oppure disegna le zone. Se non viene trovato niente, il lavoro lo dice e il PDF contiene ancora tutto. Una scansione oscurata può diventare molto più grande dell'originale, perché le immagini delle pagine modificate vengono salvate di nuovo senza perdita: comprimila dopo.

## Catene di operazioni

**Più operazioni in fila** applica più strumenti allo stesso file, uno dopo l'altro, e restituisce solo il risultato finale: per esempio OCR, numeri di pagina e compressione. I passaggi si aggiungono, si spostano e si tolgono; al massimo sono 12. Lavora su un massimo di 50 file: con uno solo ricevi `nome-elaborato.pdf`, con più file uno ZIP.

- I file che non sono PDF (Word, immagini…) vengono prima convertiti in PDF.
- L'ultimo passaggio può essere **Converti il risultato**, per esempio in Word.
- Strumenti ammessi: comprimi, OCR, numeri e filigrana, metadati, ruota, estrai, togli e riordina pagine, formato e margini, più pagine per foglio, oscura, sblocca, proteggi, PDF/A e ripara.

Le catene che usi spesso si salvano con un nome nella pagina `/admin` (**Catene di operazioni**), poi si scelgono dalla pagina web, dall'API, dal menu di Nextcloud e dalla cartella magica. Ce ne sono tre già pronte: *Comprimi e numera*, *Archivio (OCR + PDF/A)* e *Pulisci prima di condividere*. Se una catena contiene una password, questa resta sul server nel file `chains.json`, leggibile solo dal servizio, e non torna mai al browser.

## Cartella magica in Nextcloud

Metti un file in una cartella di Nextcloud e dopo poco trovi il risultato lì accanto, da telefono o da computer, senza aprire questa pagina.

1. In Nextcloud crea una **password per le app** (Impostazioni → Sicurezza) e scrivila nel file `/work/data/nextcloud-password`.
2. Imposta `NEXTCLOUD_URL` e `NEXTCLOUD_USER` e riavvia.
3. Nella pagina `/admin` accendi **Cartella magica** sulle catene che vuoi. Una catena con il solo passaggio *Converti il risultato* fa una semplice conversione di formato, per esempio da Word a PDF.

Per ogni catena il servizio crea una cartella con il suo nome dentro `Convertitore`:

```
Convertitore/
  Comprimi e numera/        ← qui metti i file
    Fatti/                  risultati
    Originali/              i file di partenza, dopo l'elaborazione
    Errori/                 i file non riusciti, con il motivo in un .txt
```

Niente viene cancellato o sovrascritto: se un nome esiste già, il nuovo diventa `nome (2).pdf`. I file nascosti si ignorano, un file ancora in caricamento aspetta il giro successivo. La pagina `/admin` mostra quanti file sono stati elaborati e l'ultimo problema.

# API

L'API usa JSON ed è la stessa usata dalla pagina web e dall'app Nextcloud. La documentazione interattiva, dove si possono provare le chiamate, è in `/apidocs`.

## Chiavi API

Le chiavi si creano nella pagina `/admin`, sul modello di Gokapi. Per attivarla imposta `CONVERTER_ADMIN_PASSWORD` (o il file `/work/data/admin-password`) e riavvia.

- Ogni chiave ha un nome e dei permessi:

  | Permesso | Chiamate |
  |---|---|
  | `formats` | `GET /api/formats`, `GET /api/plan/{src}/{dst}`, `GET /api/pdf`, `GET /api/pdf/chains` |
  | `convert` | `POST /api/jobs`, `POST /api/pdf/{tool}` |
  | `jobs` | `GET /api/jobs/{id}`, `GET /api/jobs/{id}/download`, `POST /api/jobs/zip`, `DELETE /api/jobs/{id}` |

  Un client completo, come l'app Nextcloud, ha bisogno di tutti e tre.
- La chiave intera si vede **una sola volta**, quando la crei: sul server resta solo la sua impronta SHA-256. Nella pagina vedi l'inizio della chiave, quando è stata creata e l'ultimo uso; puoi cambiare i permessi o revocarla.
- Gli script mandano la chiave nell'intestazione `apikey`. Il controllo avviene **prima** di ricevere il file: `401` se la chiave è sbagliata o revocata, `403` se manca il permesso.
- La pagina web non ha bisogno della chiave: quando la apri riceve un cookie di sessione firmato.
- L'interruttore **Chiave obbligatoria per le API** (spento di base) rifiuta con `401` le chiamate senza chiave fatte fuori dalla pagina web. Da spento, le chiamate senza chiave sono accettate come prima, mentre quelle con una chiave rispettano i suoi permessi.
- L'interruttore **Password per entrare in questa pagina** si può spegnere, ma allora chiunque raggiunga il servizio può gestire le chiavi.
- **Limiti per chiave** (facoltativi, nella pagina `/admin`): *lavori contemporanei* (in coda o in corso) e *MB al giorno* caricati. Oltre il limite la chiamata riceve `429`; la pagina mostra l'uso di oggi e i lavori in corso di ogni chiave. L'uso si conta in memoria, per giorno locale, e riparte da zero dopo un riavvio. La pagina web (sessione, senza chiave) non è mai limitata.
- Protezioni dell'area admin: cookie firmato valido 12 ore (`SameSite=Strict`), 5 tentativi sbagliati per indirizzo IP in 10 minuti, poi `429`; le modifiche richiedono l'intestazione `X-Requested-With`.

```bash
curl -H "apikey: uconv_..." -F file=@relazione.docx -F target=pdf http://localhost:8080/api/jobs
```

## Riepilogo

| Metodo | Percorso | Descrizione |
|---|---|---|
| `GET` | `/healthz` | Stato del servizio |
| `GET` | `/metrics` | Metriche per Prometheus |
| `GET` | `/api/formats` | Formati e combinazioni supportate |
| `GET` | `/api/plan/{src}/{dst}` | Passaggi previsti per una conversione |
| `GET` | `/api/options/{src}/{dst}` | Opzioni disponibili per una conversione |
| `POST` | `/api/fetch` | Scarica un file da un indirizzo web, da convertire |
| `POST` | `/api/jobs` | Crea un lavoro caricando un file |
| `GET` | `/api/pdf` | Strumenti PDF disponibili e loro opzioni |
| `GET` | `/api/pdf/chains` | Catene di operazioni salvate |
| `POST` | `/api/pdf/chain` | Avvia una catena di operazioni |
| `POST` | `/api/pdf/info` | Pagine, dimensione e metadati di un PDF, subito |
| `POST` | `/api/pdf/thumbs` | Miniature delle pagine, subito |
| `POST` | `/api/pdf/fields` | Campi di un modulo PDF, subito |
| `POST` | `/api/pdf/{tool}` | Avvia uno strumento PDF su uno o più PDF |
| `GET` | `/api/jobs/{id}` | Stato di un lavoro |
| `GET` | `/api/jobs/{id}/download` | Scarica il risultato |
| `GET` | `/api/jobs/{id}/preview` | Anteprima del risultato |
| `POST` | `/api/jobs/zip` | Scarica più risultati in un unico ZIP |
| `DELETE` | `/api/jobs/{id}` | Cancella subito un lavoro e i suoi file |
| `GET` | `/docs` | Questa documentazione (`?lang=it` o `?lang=en`) |
| `GET` | `/apidocs` | Documentazione interattiva dell'API |
| `GET` | `/admin` | Chiavi API e catene |

## `GET /healthz`

```json
{"ok": true, "version": "2.2.2", "jobs": 3, "running": 1, "queued": 0,
 "programs": {"LibreOffice": true, "FFmpeg": true, "Pandoc": true, "...": true}}
```

Usato anche dall'healthcheck di Docker. Non richiede mai la chiave. `programs` dice quali programmi di conversione sono installati: utile se ti costruisci un'immagine più piccola.

## `GET /api/formats`

```json
{
  "inputs": {"docx": ["pdf", "odt", "doc", "rtf", "txt", "html", "md", "..."], "...": []},
  "categories": {"pdf": "Documento", "mp3": "Audio", "...": "..."},
  "tools": ["Calibre", "FFmpeg", "ImageMagick", "LibreOffice", "..."],
  "retain_hours": 6.0,
  "max_upload_bytes": 21474836480,
  "edition": "full",
  "previews": true,
  "url_import": true,
  "same": ["jpg", "png", "mp3", "mp4", "..."],
  "batch": {"archives": ["zip", "7z", "rar", "tar", "tar.gz", "..."], "targets": ["pdf", "docx", "jpg", "mp3", "..."]}
}
```

`inputs` contiene anche i sinonimi (`jpeg`, `yml`…), con le stesse destinazioni del formato principale. `batch` dice per quali archivi e verso quali formati si può fare la conversione in blocco (`POST /api/jobs` con un archivio e uno di quei `target`).

## `GET /api/options/{src}/{dst}`

Opzioni disponibili per una conversione, con tipo (`int`, `select`, `bool`, `time`, `text`), etichetta e valori ammessi. Permesso: `formats`.

```bash
curl http://localhost:8080/api/options/png/jpg
```

```json
{"options": [{"name": "quality", "type": "int", "label": "Qualità (1-100)", "min": 1, "max": 100},
             {"name": "max_size", "type": "int", "label": "Lato lungo massimo (pixel)", "min": 16, "max": 20000},
             {"name": "strip", "type": "bool", "label": "Togli i metadati (data, posizione GPS, fotocamera)"}]}
```

| Opzione | Vale per | Valori |
|---|---|---|
| `quality` | immagini JPG, WEBP, HEIC, AVIF, JP2 | 1–100 (predefinita 90) |
| `max_size` | immagini | lato lungo massimo in pixel, 16–20000 (solo per rimpicciolire) |
| `strip` | immagini, audio, video | `true`: toglie i metadati |
| `start`, `end` | audio, video, GIF | secondi o `m:ss` / `h:mm:ss`; `end` dopo `start` |
| `height` | video, GIF | `2160`, `1440`, `1080`, `720`, `480`, `360` (solo per rimpicciolire) |
| `video_quality` | MP4, MOV, M4V, MKV, TS, FLV, WEBM | `high`, `medium`, `low` |
| `audio_bitrate` | video e audio con perdita | `320`, `256`, `192`, `128`, `96`, `64` (kbps) |
| `mono` | audio | `true`: un solo canale |
| `dpi` | PDF → JPG/PNG | `72`, `150`, `300` |
| `pages` | PDF → JPG/PNG | `2`, `3-5`, `4-` |
| `burn_subtitles` | video | `true`: i sottotitoli mandati nel campo `subtitles` sono impressi nell'immagine (si ricodifica) |
| `language` | audio/video → SRT, VTT, TXT (Whisper) | `it`, `en`, `fr`, `de`, `es`, `pt`, `nl`, `pl`, `ro`, `ru`, `uk`, `ar`, `zh`, `ja` (vuoto = automatica) |
| `layout` | PDF → DOCX, PDF → PPTX | `exact`: ogni pagina come immagine, identica all'originale (vuoto = modificabile) |

Le opzioni dipendono dal programma che fa l'ultimo passaggio; le conversioni nello stesso formato (`jpg` → `jpg`, `mp4` → `mp4`, elencate in `same` di `/api/formats`) servono proprio ad applicarle.

## `POST /api/fetch`

Campo `url`: il server scarica il file (solo `http`/`https`, al massimo 5 redirect, dimensione massima `MAX_UPLOAD_GB`) e lo tiene da parte per un'ora. Con `article=true` una pagina HTML diventa il suo articolo principale: titolo, indirizzo d'origine, testo e immagini incorporate (al massimo 40, 10 MB ciascuna, 60 MB in tutto, scaricate con gli stessi controlli), senza menu, script e stili; il nome del file diventa il titolo della pagina. Risponde `201`:

```json
{"staged": "9b1f…", "filename": "relazione.docx", "size": 48213, "ext": "docx", "targets": ["pdf", "odt", "…"]}
```

Poi la conversione si avvia con `POST /api/jobs` mandando `staged` al posto di `file`. Il nome viene da `Content-Disposition` o dall'indirizzo; se non ha un'estensione conosciuta, dal `Content-Type`. Gli indirizzi privati, locali e riservati sono rifiutati (`400`), salvo `URL_ALLOW_PRIVATE=true`; la connessione va all'indirizzo IP controllato, quindi un nome che cambia indirizzo tra il controllo e il download non aggira il blocco. Il volume scaricato conta nel limite giornaliero della chiave. Permesso: `convert`.

## `GET /api/plan/{src}/{dst}`

```bash
curl http://localhost:8080/api/plan/json/xlsx
```

```json
[{"tool": "Python", "from": "json", "to": "csv"},
 {"tool": "LibreOffice", "from": "csv", "to": "xlsx"}]
```

Risponde `404` se la conversione non è supportata.

## `POST /api/jobs`

Richiesta `multipart/form-data` con i campi:

| Campo | Obbligatorio | Descrizione |
|---|---|---|
| `file` | sì (o `staged`) | Il file da convertire. Il formato di partenza si ricava dall'estensione del nome. |
| `target` | sì | Estensione di arrivo, per esempio `pdf`. |
| `meta` | no | Testo libero (al massimo 2.000 caratteri) restituito nello stato del lavoro: utile per chi integra il servizio. |
| `callback_url` | no | Webhook: un indirizzo `http`/`https` chiamato con `POST` quando il lavoro finisce (vedi *Webhook*). |
| `options` | no | Opzioni di conversione in JSON, es. `{"quality": 80, "max_size": 1920}` (vedi `GET /api/options/{src}/{dst}`). Opzioni sconosciute o che non valgono per la conversione: `400`. |
| `subtitles` | no | File SRT, VTT o ASS (al massimo 10 MB) da aggiungere a un video: come traccia, oppure impresso con l'opzione `burn_subtitles`. Solo per le conversioni verso un video (anche nello stesso formato, es. `mp4` → `mp4`); altrimenti `400`. |

Con un archivio (`zip`, `7z`, `rar`, `tar`, `tar.gz`…) e un `target` che non è un archivio (tra quelli di `batch` in `/api/formats`) il lavoro è una **conversione in blocco**: il risultato è uno ZIP con ogni file convertito nelle stesse cartelle, e la nota dice quanti file sono stati convertiti, copiati, saltati o non riusciti. Le opzioni non valgono per le conversioni in blocco.
| `staged` | al posto di `file` | Id restituito da `POST /api/fetch`: converte il file scaricato da un indirizzo. Si usa una volta sola. |

Risposta `201` con lo stato del lavoro (vedi sotto). Errori:

| Codice | Quando |
|---|---|
| `400` | Conversione non supportata, oppure file vuoto |
| `413` | File più grande di `MAX_UPLOAD_GB` |
| `429` | Raggiunto un limite della chiave API (lavori contemporanei o MB al giorno) |
| `503` | Troppi lavori in memoria (`MAX_QUEUE`): riprova tra poco |

Gli errori hanno sempre la forma `{"detail": "messaggio"}`. I messaggi sono in italiano; con `Accept-Language: en` (o un'altra lingua diversa dall'italiano) errori, passaggi e note dei lavori arrivano in inglese, con l'intestazione `Content-Language`. Senza intestazione non cambia niente.

## `GET /api/jobs/{id}`

```json
{
  "id": "4f6c0e1d2b9a4c8e9f0a1b2c3d4e5f60",
  "filename": "relazione.docx",
  "target": "pdf",
  "state": "running",
  "progress": null,
  "step": "LibreOffice: DOCX → PDF",
  "error": "",
  "meta": "",
  "created": 1762870000.12,
  "finished": null
}
```

| Campo | Significato |
|---|---|
| `state` | `queued` (in coda), `running` (in corso), `done` (finito), `error` (fallito) |
| `position` | Solo con `queued`: posizione nella coda, a partire da 1 |
| `progress` | Da 0 a 1 quando il programma comunica l'avanzamento (FFmpeg, Calibre, PDF → SVG), altrimenti `null` |
| `step` | Passaggio in corso, con il numero del passaggio se sono più di uno |
| `error` | Con `error`: il motivo, mostrabile all'utente |
| `out_name`, `size` | Con `done`: nome del file risultante e dimensione in byte |
| `preview` | Con `done`: tipo di anteprima (`image`, `audio`, `video`, `text`), se il risultato ne ha una |
| `options` | Le opzioni di conversione ricevute, già controllate |

Risponde `404` se il lavoro non esiste: mai creato, già cancellato, scaduto o server riavviato.

## `GET /api/jobs/{id}/download`

Restituisce il file con il nome giusto (`Content-Disposition`), anche con caratteri accentati. Risponde `409` se il lavoro non è ancora finito.

Il nome del risultato è quello del file originale con la nuova estensione: `Relazione finale.docx` → `Relazione finale.pdf`. Se il risultato contiene più file, per esempio le pagine di un PDF convertite in immagini, si riceve uno ZIP.

## `GET /api/jobs/{id}/preview`

Anteprima del risultato, del tipo indicato dal campo `preview` dello stato: `image` (l'immagine se il browser la sa mostrare, altrimenti un PNG; per PDF e documenti la prima pagina; per uno ZIP di pagine la prima), `audio` e `video` (il file, oppure un estratto di 30 secondi in MP3 o MP4 a 480p per i formati che i browser non leggono), `text` (i primi 64 KB, oppure l'elenco dei file di un archivio; HTML e SVG non vengono mai serviti come pagina). Le anteprime generate restano nella cartella del lavoro. `404` se il formato non ha anteprima, `409` se il lavoro non è finito. Permesso: `jobs`.

## `POST /api/jobs/zip`

Campi del form: `ids`, gli id dei lavori separati da virgole (al massimo 200), facoltativo `lang` (`it` o `en`, per il nome dello ZIP) e facoltativo `paths`, un oggetto JSON `{"<id>": "cartella/sotto"}` che mette i risultati nelle loro cartelle (percorsi assoluti, `..` e cartelle nascoste vengono tolti). Restituisce un unico ZIP (`convertiti.zip`, o `converted.zip` in inglese) con i risultati dei lavori finiti; quelli non pronti o non più esistenti vengono saltati, e due risultati con lo stesso nome diventano `foto.jpg` e `foto (2).jpg`. `404` se nessuno è pronto. Permesso: `jobs`. La pagina web lo usa per *Scarica tutti*.

## `DELETE /api/jobs/{id}`

Cancella subito il lavoro e i suoi file. Se è ancora in corso, lo interrompe. Risponde `{"ok": true}`.

## Webhook

Con `callback_url` in `POST /api/jobs` o `POST /api/pdf/{tool}`, il server chiama quell'indirizzo quando il lavoro finisce, così il client non deve controllare lo stato di continuo:

- `POST` con `Content-Type: application/json`; il corpo è lo stato del lavoro, lo stesso di `GET /api/jobs/{id}`, nella lingua della richiesta che l'ha creato.
- `X-Converter-Event: job.done` o `job.error`; con `WEBHOOK_SECRET`, `X-Converter-Signature: sha256=<HMAC-SHA256 del corpo>`.
- Tre tentativi (subito, dopo 5 e dopo 30 secondi), 10 secondi di timeout ciascuno, redirect non seguiti; una risposta `4xx` ferma i tentativi.
- Lo stato del lavoro mostra l'esito in `webhook`: `pending`, `ok` o l'ultimo errore.
- `WEBHOOK_HOSTS` limita gli host chiamabili; senza, è ammesso qualsiasi indirizzo raggiungibile dal server: dai le chiavi API solo a client fidati.

Controllo della firma in Python:

```python
import hashlib, hmac
atteso = "sha256=" + hmac.new(SEGRETO.encode(), corpo_richiesta, hashlib.sha256).hexdigest()
assert hmac.compare_digest(atteso, intestazioni["X-Converter-Signature"])
```

## `GET /metrics`

Metriche per Prometheus dall'avvio del servizio; non serve la chiave (`METRICS=false` la spegne). `uconv_jobs_finished_total{kind,state}` (kind = `convert` o uno strumento PDF), `uconv_job_duration_seconds_total{kind}`, `uconv_jobs{state}` (in coda, in corso, conservati), `uconv_upload_bytes_total`, `uconv_webhooks_total{result}`, `uconv_rejected_total{reason}` (limiti delle chiavi), `uconv_info{version}`. Nomi dei file e id dei lavori non vengono mai esposti.

```yaml
scrape_configs:
  - job_name: universal-converter
    static_configs:
      - targets: ["converter:8080"]
```

## `GET /api/pdf`

Gli strumenti PDF disponibili con le loro opzioni (nome, tipo, valore predefinito, scelte), nel formato usato dalla pagina web. Uno strumento il cui programma manca (per esempio `ocrmypdf` fuori dal container) non compare.

## `POST /api/pdf/{tool}`

Avvia uno strumento PDF: `merge`, `split`, `extract`, `remove`, `rotate`, `compress`, `ocr`, `redact`, `sign`, `compare`, `organize`, `resize`, `nup`, `stamp`, `annotate`, `fill`, `protect`, `unlock`, `metadata`, `repair`, `images`, `scan`, `extract_images`, `xournal` o `pdfa`. Richiesta `multipart/form-data` con:

| Campo | Strumenti | Descrizione |
|---|---|---|
| `files` | tutti | Un PDF; per `merge` da 2 a 50, ripetendo il campo nell'ordine voluto; per `compare` due, prima la versione vecchia; per `images` e `scan` da 1 a 200. `merge` e `images` accettano PDF e immagini, `scan` solo immagini |
| `pages` | `split`, `extract`, `remove`, `rotate` | Intervalli di pagine, es. `1-3, 5, 8-`; obbligatorio per `extract` e `remove` |
| `angle` | `rotate` | `90` (predefinito), `180` o `270`, in senso orario |
| `level` | `compress` | `low`, `medium` (predefinito) o `high` |
| `lang` | `ocr` | Lingue di Tesseract unite da `+` (predefinito `ita+eng`); l'immagine contiene `ita`, `eng` e `osd` |
| `force` | `ocr` | `true` per rifare l'OCR anche sulle pagine che hanno già testo (di base restano intatte) |
| `terms` | `redact` | Parole o frasi da togliere, una per riga |
| `email`, `phone`, `iban`, `cf`, `card` | `redact` | `true` per togliere quel tipo di dati (`cf` = codice fiscale) |
| `regex` | `redact` | Espressione regolare, fino a 500 caratteri |
| `areas` | `redact` | Zone da togliere, in JSON: `[{"page": 1, "box": [x0, y0, x1, y1]}]`. Le pagine partono da 1 (`0` = l'ultima); le coordinate sono frazioni della pagina da 0 a 1, dall'angolo in alto a sinistra |
| `clean_metadata` | `redact` | `true` (predefinito) toglie anche autore, titolo e altri metadati |
| `image` | `sign` | Immagine della firma, fino a 20 MB; obbligatoria |
| `area` | `sign` | Posizione, una sola zona nello stesso formato di `areas` |
| `dpi` | `compare` | Precisione, da 36 a 200 (predefinito 72) |
| `bookmarks` | `merge` | `true` (predefinito) aggiunge un segnalibro per ogni file |
| `every` | `split` | Pagine per file, quando `pages` è vuoto (predefinito 1) |
| `gray` | `compress` | `true` per la scala di grigi |
| `deskew` | `ocr` | `true` per raddrizzare le pagine storte |
| `order` | `organize` | Pagine nell'ordine finale, es. `3, 1-2, 4r90`; obbligatorio |
| `password` | `protect`, `unlock` | Password; obbligatoria per `protect` |
| `values` | `fill` | Valori dei campi, in JSON: `{"nome": "Mario", "accetto": true}`; i nomi vengono da `POST /api/pdf/fields` |
| `marks` | `annotate` | Annotazioni, in JSON: `page` e `type` (`highlight`, `rect`, `text` con `box`; `note`, `arrow`, `ink` con `points`), più `color` e `text`. Coordinate come in `areas` |
| `flatten` | `annotate`, `fill` | `true` per rendere annotazioni o campi parte della pagina |
| altri | tutti | Le opzioni di `resize`, `nup`, `stamp`, `metadata`, `images`, `scan`, `xournal` e `pdfa` sono elencate, con valori e scelte, da `GET /api/pdf` |
| `meta` | tutti | Testo libero restituito nello stato |
| `callback_url` | tutti | Webhook chiamato alla fine del lavoro (vedi *Webhook*) |

Risponde `201` con lo stato del lavoro, che contiene anche `tool`, `files` e, quando serve, `note` (per esempio "dimensione ridotta del 63%"). Da lì in poi si usano `/api/jobs/{id}` e `/api/jobs/{id}/download` come per le conversioni. Errori: `400` per opzioni sbagliate, file non PDF o numero di file sbagliato, `404` per uno strumento sconosciuto, `413` e `503` come sopra. Le pagine che non esistono (`9-12` in un PDF di 10 pagine) fanno finire il lavoro in `error`.

```bash
curl -s -F files=@a.pdf -F files=@b.pdf http://localhost:8080/api/pdf/merge
curl -s -F files=@relazione.pdf -F pages="2-4" http://localhost:8080/api/pdf/extract
curl -s -F files=@scansione.pdf -F lang=ita+eng http://localhost:8080/api/pdf/ocr
curl -s -F files=@contratto.pdf -F terms="Mario Rossi" -F iban=true http://localhost:8080/api/pdf/redact
curl -s -F files=@contratto.pdf -F image=@firma.png http://localhost:8080/api/pdf/sign
curl -s -F files=@vecchio.pdf -F files=@nuovo.pdf http://localhost:8080/api/pdf/compare
curl -s -F files=@relazione.pdf -F order="3, 1-2" http://localhost:8080/api/pdf/organize
curl -s -F files=@bozza.pdf -F numbers=true -F watermark=BOZZA http://localhost:8080/api/pdf/stamp
```

Gli strumenti con `"sensitive": true` in `GET /api/pdf` (`redact`, `sign`, `protect`, `unlock` e `fill`) hanno `"once": true` nello stato del lavoro: il primo download cancella il lavoro e le chiamate successive rispondono `404`.

## `POST /api/pdf/chain` e `GET /api/pdf/chains`

Più operazioni in fila con un lavoro solo (vedi [Catene di operazioni](#catene-di-operazioni)). Oltre a `files` (da 1 a 50) vuole **uno** di questi campi:

- `chain`: id o nome di una catena salvata, presa da `GET /api/pdf/chains`;
- `steps`: i passaggi in JSON, da 1 a 12. Ogni passaggio ha `tool` e `options`, con gli stessi nomi e valori di `POST /api/pdf/{tool}`. L'ultimo può essere una conversione: `{"tool": "convert", "target": "docx"}`.

```bash
curl -s -F files=@scansione.pdf -F chain="Comprimi e numera" http://localhost:8080/api/pdf/chain
curl -s -F files=@relazione.docx -F 'steps=[{"tool": "stamp", "options": {"watermark": "BOZZA"}}, {"tool": "compress", "options": {"level": "high"}}]' \
  http://localhost:8080/api/pdf/chain
```

Un passaggio sbagliato viene rifiutato subito con `400`, prima di creare il lavoro. Se tra i passaggi ce n'è uno riservato (`redact`, `protect`, `unlock`), è riservato tutto il lavoro (`"once": true`). Le password delle catene salvate non vengono mai restituite: al loro posto c'è `•••`.

## `POST /api/pdf/info`, `POST /api/pdf/thumbs` e `POST /api/pdf/fields`

Rispondono subito, senza creare un lavoro e senza aspettare la coda; il file viene cancellato appena la risposta è pronta. Tutti ricevono il PDF nel campo `file`.

- `info`: pagine, protezione, dimensione della pagina, metadati e numero di campi del modulo.
- `thumbs`: miniature JPEG. Campi: `first` (prima pagina, predefinito 1), `count` (predefinito 50, fino a 1000), `width` in pixel (predefinito 160, da 40 a 2000).
- `fields`: campi di un modulo, con nome, tipo, pagina, valore e scelte.

## Esempio completo con curl

```bash
id=$(curl -s -F file=@relazione.docx -F target=pdf http://localhost:8080/api/jobs | jq -r .id)

while [ "$(curl -s http://localhost:8080/api/jobs/$id | jq -r .state)" != "done" ]; do sleep 1; done

curl -OJ http://localhost:8080/api/jobs/$id/download
curl -X DELETE http://localhost:8080/api/jobs/$id
```

## Esempio in Python

```python
import time
import requests

API = "http://localhost:8080"

with open("foto.heic", "rb") as fh:
    job = requests.post(f"{API}/api/jobs", files={"file": fh}, data={"target": "jpg"}).json()

while (st := requests.get(f"{API}/api/jobs/{job['id']}").json())["state"] in ("queued", "running"):
    time.sleep(1)

if st["state"] == "error":
    raise SystemExit(st["error"])

with open(st["out_name"], "wb") as out:
    out.write(requests.get(f"{API}/api/jobs/{job['id']}/download").content)
requests.delete(f"{API}/api/jobs/{job['id']}")
```

# Come funziona

## Il grafo delle conversioni

Ogni programma di conversione è descritto da **archi** "estensione → estensione". Per esempio LibreOffice ha un arco DOCX → PDF, Pandoc un arco MD → DOCX, Python un arco JSON → CSV.

All'avvio, per ogni formato di partenza il server calcola con l'algoritmo di **Dijkstra** il percorso più economico verso tutti gli altri formati, con al massimo **3 passaggi**. Così, senza scrivere a mano ogni combinazione:

- Markdown → PDF diventa Pandoc (MD → DOCX) + LibreOffice (DOCX → PDF);
- CorelDRAW → PNG diventa LibreOffice (CDR → PDF) + Poppler (PDF → PNG);
- YAML → Excel diventa Python (YAML → CSV) + LibreOffice (CSV → XLSX).

Ogni arco ha un **costo**, 1 di base. Alcuni costano di più per far preferire alternative migliori quando esistono: Calibre (1,2) e Pandoc da DOCX/ODT/EPUB (1,5).

Due proprietà speciali:

- **solo dal file originale** (`source_only`): l'arco si usa solo come primo passaggio. PDF → Word con pdf2docx funziona bene su un PDF vero, ma non avrebbe senso dopo un DOCX → PDF. Lo stesso vale per PDF → PowerPoint, Markdown → PowerPoint e WOFF → TTF/OTF.
- **finale** (`final_only`): l'arco produce più file (le pagine di un PDF come immagini o SVG), quindi dopo non si può aggiungere altro.

## Le combinazioni sensate

Tecnicamente si potrebbe trasformare un foglio Excel in MP3 (Excel → PDF → immagine → video…), ma non serve a nessuno. Una serie di regole toglie queste combinazioni dai menu:

- audio solo verso audio; video solo verso video, audio e GIF;
- sottotitoli e font solo verso la stessa categoria;
- dati (JSON, YAML, TOML) solo verso dati e fogli di calcolo, e viceversa;
- archivi solo verso archivi;
- immagini verso immagini o PDF (più GIF/APNG → video);
- fogli di calcolo verso documenti solo in PDF, HTML, TXT o Markdown;
- presentazioni verso documenti solo in PDF;
- disegni verso immagini, disegni o PDF;
- le presentazioni si possono creare da un documento solo se è in un linguaggio di markup (Markdown, reStructuredText, Org, HTML, Textile).

## I lavori

1. **Caricamento.** Il file viene scritto in `/work/jobs/<id>/` a blocchi di 4 MB, controllando la dimensione massima. Il nome viene ripulito da percorsi e caratteri non stampabili.
2. **Coda.** Il lavoro aspetta finché non c'è un posto libero tra i `MAX_PARALLEL`.
3. **Passaggi.** Ogni passaggio lavora in una propria cartella (`step1`, `step2`…). Il risultato di un passaggio diventa l'ingresso del successivo, con l'estensione corretta. Un file vuoto viene considerato un errore.
4. **Fine.** Il file caricato viene cancellato subito; il risultato resta disponibile per `RETAIN_HOURS` ore.
5. **Pulizia.** Ogni 10 minuti il server cancella i lavori finiti da più di `RETAIN_HOURS` ore.
6. **Riavvio.** Ogni lavoro tiene il suo stato in `job.json`. Con `KEEP_JOBS=true` (predefinito), all'avvio quelli finiti tornano disponibili fino alla scadenza e quelli in coda o interrotti ripartono da capo con i file caricati; quelli scaduti o senza stato vengono cancellati. Un lavoro interrotto dallo spegnimento non viene segnato come errore.

## Esecuzione dei programmi

- I programmi vengono avviati **senza shell**, con gli argomenti separati: un nome di file non può diventare un comando.
- Ogni programma ha un **tempo massimo**: 10 minuti per LibreOffice, 30 per pdf2docx e Calibre, 4 ore per FFmpeg. Allo scadere viene terminato insieme a tutti i suoi processi figli.
- Ogni file scritto da un programma è limitato a `MAX_OUTPUT_GB`.
- In caso di errore, l'utente vede le ultime righe di output del programma.
- LibreOffice usa un profilo separato per ogni lavoro, così più conversioni possono girare in parallelo. Se all'avvio resta bloccato, cosa che capita di rado, viene ritentato una volta con un profilo pulito.

## Scelte per qualità e velocità

- **Video**: verso MP4, MOV, M4V, TS e FLV, se i codec sono già H.264 (o HEVC dove il contenitore lo permette) con audio AAC o MP3, i flussi vengono **copiati senza ricodifica**. Verso MKV si prova sempre prima la copia. Solo se non è possibile si ricodifica: H.264 CRF 21 con AAC, VP9 per WEBM, Theora per OGV, WMV2, MPEG-2.
- **Immagini**: qualità 90 per JPG, WEBP, HEIC e AVIF. Rotazione automatica secondo i dati EXIF. Sfondo bianco al posto della trasparenza verso JPG e BMP. Le icone ICO contengono tutte le dimensioni da 16 a 256 px.
- **CSV**: il separatore (virgola, punto e virgola o tabulazione) viene riconosciuto da solo.
- **Testo da DOCX/ODT**: si usa Pandoc invece di LibreOffice, per un problema noto (vedi [Problemi noti](#problemi-noti)).
- **Dati → CSV**: un oggetto con una sola lista (`{"persone": [...]}`) diventa una tabella con una riga per elemento. Le colonne sono l'unione delle chiavi; i valori annidati diventano testo JSON nella cella.
- **Font**: da WOFF/WOFF2 si torna al formato giusto in base ai contorni del font, TrueType → TTF e PostScript/CFF → OTF. Se si sceglie quello sbagliato, l'errore lo spiega.

# Integrazione con Nextcloud

L'app `nextcloud-app/` (id `universal_converter`, Nextcloud 30-36) aggiunge al menu di ogni file il sottomenu **Converti in…**, con i formati possibili per quel file, e al menu dei PDF il sottomenu **Strumenti PDF**: unisci, comprimi, rendi ricercabile (OCR), numera le pagine, ruota, proteggi con password, togli la password, togli i dati nascosti, PDF/A, ripara e le [catene](#catene-di-operazioni) salvate sul server. Funziona anche su più file selezionati insieme: in quel caso mostra solo i formati comuni a tutti.

## Installazione

1. Copia la cartella `nextcloud-app` in `custom_apps/universal_converter` dell'installazione di Nextcloud, con proprietario l'utente del web server (di solito `www-data`, UID 33):

   ```bash
   cp -r nextcloud-app /var/www/html/custom_apps/universal_converter
   chown -R www-data:www-data /var/www/html/custom_apps/universal_converter
   ```

2. Attivala e indica l'indirizzo del convertitore. Deve essere raggiungibile **dal server Nextcloud**, non dal browser:

   ```bash
   occ app:enable universal_converter
   occ config:app:set universal_converter converter_url --value=http://192.0.2.10:8080
   ```

   Con Docker, `occ` si lancia così: `docker exec -u 33 <container-nextcloud> php occ ...`.

3. Se nel convertitore la chiave è obbligatoria, crea nella pagina `/admin` una chiave con i permessi `formats`, `convert` e `jobs` e indicala all'app:

   ```bash
   occ config:app:set universal_converter converter_api_key --value=uconv_...
   ```

Finché `converter_url` non è impostato, l'app non mostra nessuna voce. Gli indirizzi privati (192.168.x.x, 10.x.x.x…) sono ammessi: l'app li autorizza esplicitamente nel client HTTP di Nextcloud.

## Come funziona

1. L'utente sceglie **Converti in ▸ PDF**. Il browser chiama l'app, che invia il file al convertitore.
2. Il browser chiede lo stato ogni 1,5-5 secondi e mostra un avviso con coda, passaggio e percentuale.
3. Quando il convertitore ha finito, il risultato viene salvato **accanto all'originale**, con un nome libero: `relazione.pdf`, poi `relazione (2).pdf`… Se la cartella è in sola lettura (per esempio una condivisione), il file va nella cartella principale dell'utente e l'avviso lo dice.
4. Il nuovo file compare subito nella cartella aperta.

Il salvataggio lo fa chi arriva prima: il browser oppure un **lavoro in background di Nextcloud**. Così il file arriva anche se l'utente chiude la pagina. Serve il cron di Nextcloud attivo (Impostazioni → Amministrazione → Impostazioni di base → Cron).

Gli strumenti PDF funzionano allo stesso modo, un lavoro per ogni file scelto; **Unisci** li manda tutti insieme, nell'ordine della selezione. Le password si scrivono in una finestra della pagina e non vengono conservate.

L'elenco dei formati viene chiesto al convertitore e tenuto in cache per un'ora (quello degli strumenti PDF e delle catene per 5 minuti); se il convertitore non risponde, l'app riprova dopo un minuto. Dopo aver aggiunto formati al server, per vederli subito svuota la cache o aspetta un'ora.

## Aggiornare dalla vecchia app `convertitore`

Fino alla versione 1.0.1 l'id dell'app era `convertitore`; dalla 1.1.0 è `universal_converter`, l'id usato sull'App Store. Per Nextcloud è un'app diversa: va sostituita copiando le impostazioni.

```bash
url=$(occ config:app:get convertitore converter_url); key=$(occ config:app:get convertitore converter_api_key)
occ app:disable convertitore && occ app:remove convertitore   # oppure cancella custom_apps/convertitore
cp -r nextcloud-app /var/www/html/custom_apps/universal_converter   # proprietario www-data
occ app:enable universal_converter
occ config:app:set universal_converter converter_url --value="$url"
occ config:app:set universal_converter converter_api_key --value="$key"
```

## Problemi frequenti

| Sintomo | Causa probabile |
|---|---|
| Nessuna voce "Converti in" | `converter_url` non impostato, oppure il convertitore non è raggiungibile da Nextcloud. Controlla il log di Nextcloud: compare `Convertitore non raggiungibile`. |
| La voce manca solo per alcuni file | Il formato non è supportato, oppure il file non è leggibile dall'utente. |
| "Conversione sconosciuta o scaduta" | Sono passate più di 48 ore, oppure la cache di Nextcloud è stata svuotata. |
| "Il convertitore ha perso il lavoro" | Il convertitore è stato riavviato durante la conversione: riprova. |

# PDF automatici per Nextcloud

`pdf-watcher/pdf_watcher.py` crea automaticamente un PDF accanto a ogni file `.xopp` (Xournal++), `.doc`, `.docx`, `.odt`, `.rtf`, `.ppt`, `.pptx` e `.odp` degli utenti Nextcloud, con il nome `file.estensione.pdf` (per esempio `Appunti.xopp` → `Appunti.xopp.pdf`). È utile per leggere gli appunti dal telefono o condividerli con chi non ha i programmi giusti.

È indipendente dal server: gira da cron, come root, sulla macchina che ospita i dati di Nextcloud, e usa Docker.

## Funzionamento

A ogni esecuzione lo script:

1. controlla che esista l'immagine Docker di conversione e, se manca, la costruisce dal `Dockerfile` della sua cartella;
2. scorre i file degli utenti in `<data>/<utente>/files`, saltando file e cartelle nascosti;
3. per ogni file nuovo o modificato, **fermo da almeno 5 minuti** (così non crea un PDF a ogni salvataggio), lo converte;
4. controlla il risultato: deve avere almeno una pagina, e per Xournal++ lo stesso numero di pagine dell'originale;
5. copia il PDF accanto all'originale con il proprietario giusto, passando da un file temporaneo `.part` che Nextcloud ignora;
6. chiede a Nextcloud di registrare il nuovo file (`occ files:scan`);
7. dopo 3 tentativi falliti sullo stesso file manda un avviso, se Telegram è configurato.

Garanzie:

- **non cancella mai nulla**;
- **non sovrascrive un PDF che non ha creato lui**: se trova un PDF con quel nome fatto da altri, o modificato dopo, lo lascia stare;
- se il file originale cambia durante la conversione, rinuncia e riprova la volta dopo;
- ogni conversione avviene in un container **senza rete**, in sola lettura, senza privilegi, con limiti di memoria (4 GB), CPU (4), processi (512) e tempo (10 minuti); vede solo la cartella dell'utente, e anche quella in sola lettura;
- una sola esecuzione alla volta (file `.lock`); un file `PAUSE` nella cartella di stato sospende tutto.

## Opzioni

| Opzione | Chiave in `config.json` | Predefinito | Descrizione |
|---|---|---|---|
| `--data` | `data` | — (obbligatoria) | Cartella `data` di Nextcloud |
| `--base` | — | cartella dello script | Dove tenere stato, log, lock e `config.json` |
| `--image` | `image` | `pdf-watcher:1` | Nome dell'immagine Docker |
| `--nextcloud-container` | `nextcloud_container` | — | Nome del container di Nextcloud, anche con `*` (es. `nextcloud-app-*`). Senza, i PDF vengono creati ma non registrati in Nextcloud. |
| `--telegram-config` | `telegram_config` | — | File JSON con `bot_token` e `allowed_chat_ids` per gli avvisi |
| `--uid` | `uid` | `33` | Utente proprietario dei file di Nextcloud |
| `--settle` | `settle` | `300` | Secondi senza modifiche prima di convertire |
| `--no-scan` | `no_scan` | `false` | Non chiedere a Nextcloud di registrare i PDF |
| `--no-notify` | `no_notify` | `false` | Niente avvisi |

Le impostazioni si leggono in quest'ordine, e l'ultima vince: valori predefiniti, `config.json` nella cartella di stato, riga di comando.

## Installazione

```bash
mkdir -p /opt/pdf-watcher
cp pdf-watcher/pdf_watcher.py pdf-watcher/Dockerfile /opt/pdf-watcher/
cat > /opt/pdf-watcher/config.json <<'EOF'
{
  "data": "/srv/nextcloud/data",
  "nextcloud_container": "nextcloud"
}
EOF
python3 /opt/pdf-watcher/pdf_watcher.py      # prima esecuzione: costruisce l'immagine
```

Poi in cron di root:

```
*/5 * * * * python3 /opt/pdf-watcher/pdf_watcher.py
```

## File di stato

| File | Contenuto |
|---|---|
| `state.json` | Per ogni file: firma (data e dimensione), esito, tentativi, firma del PDF creato |
| `logs/convert.log` | Registro delle conversioni; superati i 5 MB viene ruotato in `convert.log.1` |
| `tmp/` | Cartelle temporanee delle conversioni |
| `.lock` | Impedisce due esecuzioni contemporanee |
| `PAUSE` | Se esiste, lo script non fa nulla |

Per far riconvertire un file basta cancellare la sua voce da `state.json`, oppure modificare il file.

# Passare da Plico

Dalla 3.0 il convertitore contiene tutto quello che faceva [Plico](https://github.com/EmaLau/plico): strumenti PDF, catene, cartella magica e menu di Nextcloud. Un servizio solo al posto di due.

1. **Copia i dati.** Metti `apikeys.json` e `chains.json` di Plico (nella sua cartella `/work/data`) nella cartella `/work/data/plico` del convertitore, poi riavvia. Chiavi e catene vengono importate una volta sola e i file diventano `*.imported`; le chiavi e le catene che avevi già non cambiano. Fai prima una copia di entrambe le cartelle.
2. **Aggiorna gli indirizzi.** Gli script continuano a funzionare cambiando solo l'indirizzo del server: i vecchi percorsi (`/api/merge`, `/api/compress`, `/api/chain`…) rispondono ancora subito con il file, con le chiavi `plico_…` e i permessi che avevano. Ogni risposta ha l'intestazione `Deprecation: true`: questi indirizzi **verranno tolti nella 4.0**. Per i nuovi serve una chiave nuova (vedi [`POST /api/pdf/{tool}`](#post-apipdftool)).
3. **Cartella magica.** Imposta le variabili `NEXTCLOUD_*` come in Plico e `NEXTCLOUD_MAGIC_DIR` con la cartella che usavi già. Spegnila in Plico prima di accenderla qui, altrimenti lavorano tutti e due gli stessi file.
4. **Nextcloud.** Aggiorna l'app `universal_converter` alla 1.2 e disattiva `strumentipdf`: il menu «Strumenti PDF» è lo stesso.

Che cosa cambia:

- Un PDF con pagine enormi diventa un'immagine di al massimo 100 megapixel per pagina (in Plico 50, con `MAX_PAGE_MPX`); la nota del lavoro lo dice.
- I limiti `MAX_UPLOAD_MB` e `MAX_OUTPUT_MB` di Plico sono qui `MAX_UPLOAD_GB` e `MAX_OUTPUT_GB`.
- Non ci sono più `hf_size` (dimensione di intestazione e piè di pagina), `creator` e `producer` nei metadati, l'intestazione `X-Repair-Method` e l'indirizzo `/api/converter-result`, che serviva solo a collegare i due servizi.

# Sicurezza e privacy

- **Tutto in locale.** I file vengono elaborati sul server e non vengono mai inviati a servizi esterni. Il container non ha bisogno di Internet per funzionare.
- **Cancellazione automatica.** Il file caricato viene cancellato appena finisce la conversione; il risultato dopo `RETAIN_HOURS` ore, oppure subito con `DELETE`. Con `KEEP_JOBS=true` un riavvio non cancella i lavori (restano solo fino alla scadenza); con `KEEP_JOBS=false` li cancella tutti.
- **Chiavi API.** Con l'interruttore *Chiave obbligatoria per le API* attivo, gli script devono avere una [chiave](#chiavi-api). La pagina web invece resta aperta a chi raggiunge la porta: la sessione la ottiene chiunque la apra, quindi la chiave serve a mettere ordine tra gli script e a revocarli, non a proteggere il servizio.
- **Nessun login per la pagina web.** Chiunque raggiunga la porta può convertire file e, se conosce l'identificativo di un lavoro (128 bit casuali), scaricarne il risultato. Per questo:
  - di base il servizio risponde solo su `127.0.0.1`;
  - per usarlo da altri dispositivi, aprilo solo in una rete fidata (casa, VPN come Tailscale o WireGuard), oppure mettilo dietro un reverse proxy con autenticazione (Authelia, Authentik, basic auth…);
  - **non esporlo direttamente su Internet.**
- **Intestazioni di sicurezza.** Le pagine hanno una Content-Security-Policy restrittiva, non si possono incorporare in altri siti (`X-Frame-Options: DENY`) e le richieste che modificano qualcosa inviate da pagine di altri siti vengono rifiutate (`403`).
- **Utente non privilegiato.** Il servizio gira come utente normale dentro il container, non come root.
- **File non fidati.** I file caricati vengono aperti da programmi complessi (LibreOffice, FFmpeg, ImageMagick…), che possono avere vulnerabilità. L'isolamento del container, l'utente non privilegiato, i limiti di tempo, di dimensione e di risorse riducono i rischi. Aggiorna regolarmente l'immagine (`docker compose build --pull`).
- **Archivi.** L'estrazione usa libarchive, che rifiuta i percorsi assoluti e quelli con `../`; nelle conversioni in blocco i collegamenti simbolici vengono ignorati e i file sono al massimo 2.000.
- **Pagine web.** Le immagini di un articolo vengono scaricate con gli stessi controlli di `POST /api/fetch` (niente rete locale, connessione all'IP controllato, limiti di numero e dimensione); script, stili e gestori di eventi della pagina vengono tolti.
- **Trascrizione.** L'audio va solo al servizio indicato in `WHISPER_URL`, scelto dall'amministratore; senza quella variabile non esce nulla.
- **Pandoc.** Le risorse esterne (immagini incluse nei documenti) vengono cercate solo nella cartella del lavoro, e Pandoc non può andare in rete: le immagini remote di un Markdown o di un HTML caricato non vengono scaricate (resta il testo alternativo), così un file non può far chiamare al server indirizzi della rete locale.
- **Email e diagrammi.** Le immagini esterne delle email non vengono caricate; script, moduli e stili con risorse esterne vengono tolti. Graphviz gira con `GV_FILE_PATH` limitato alla cartella del lavoro, quindi un grafo non può includere file del server.
- **Memoria.** I convertitori scritti in Python hanno un limite di memoria (`TOOL_MEMORY_GB`), oltre al tempo massimo e alla dimensione massima dei file.

# Manutenzione

## Autotest

`selftest.py` genera file di prova (Markdown, DOCX, EPUB, CSV, PNG, JPG, PDF, EPS, SVG, MP4, AVI, WAV, SRT, JSON, YAML, TOML, TTF, ZIP, TAR.GZ…) e li converte tramite l'API, poi controlla il risultato:

```bash
docker compose exec converter python3 /app/selftest.py                 # campione rappresentativo (~85 conversioni)
docker compose exec converter python3 /app/selftest.py --all           # tutte le destinazioni dei file di prova (~330)
docker compose exec converter python3 /app/selftest.py --url http://altro-server:8080
```

Esce con codice 1 se almeno una conversione fallisce, quindi si può usare in uno script di controllo. I lavori vengono inviati a gruppi di 50, per non superare `MAX_QUEUE`.

## Disattivare conversioni

Se una conversione non funziona (per esempio manca un codec in una certa architettura), puoi toglierla dai menu:

- con `DISABLED_CONVERSIONS=heic>avif,pdf>epub` in `.env`;
- oppure con `selftest.py --write-disabled`, che salva le conversioni fallite in `/work/disabled.json`.

Dopo il riavvio il server ricalcola i percorsi senza quegli archi: se esiste un'altra strada, la conversione resta disponibile passando da lì.

## Aggiornare

```bash
docker compose pull && docker compose up -d          # immagine pronta: l'ultima release

git pull                                             # oppure, costruendola da te:
docker compose up -d --build                         # solo il codice: pochi secondi
docker compose build --pull && docker compose up -d  # anche i programmi e gli aggiornamenti di sicurezza di Debian
```

## Log

```bash
docker compose logs -f converter
```

Il server non registra le singole richieste (`--no-access-log`), per non lasciare nei log i nomi dei file.

# Sviluppo

## Struttura del codice

```
server/
  converter/
    __init__.py     versione
    app.py          API e pagina web (FastAPI); create_app() crea l'applicazione
    config.py       Settings: impostazioni lette dalle variabili d'ambiente
    formats.py      estensioni, sinonimi, categorie, pulizia dei nomi dei file
    graph.py        Edge, Graph, regole is_sensible, default_graph() con tutti gli archi
    jobs.py         Job e JobManager: caricamento, coda, esecuzione dei passaggi, pulizia
    runner.py       run(): esecuzione dei programmi con tempo e dimensione massimi
    tools.py        i convertitori, uno per programma
    pageimages.py   PDF -> Word/PowerPoint con le pagine come immagini (impaginazione «identica»)
    pdftables.py    tabelle di un PDF in CSV, XLSX o JSON (PyMuPDF)
    emailconv.py    email EML e MSG in HTML leggibile, o i loro allegati in uno ZIP
    webpage.py      pagina web -> articolo pulito con le immagini incorporate
    transcribe.py   trascrizione con un servizio Whisper compatibile con OpenAI
    pdftools.py     strumenti PDF (unire, dividere, ruotare, comprimere, OCR...) e loro opzioni
    chains.py       catene di operazioni, salvate o scritte al momento
    magic.py        cartella magica in Nextcloud (WebDAV)
    plico.py        vecchi indirizzi API di Plico e importazione dei suoi dati
    pdfops.py       le operazioni sui PDF fatte in Python, informazioni e miniature, in un processo separato con limite di memoria
    entrypoint.sh   prepara le cartelle di lavoro e avvia il server
    static/         pagina web (un solo file HTML, senza dipendenze esterne)
  docs/             questa documentazione (diventa /docs durante la build)
  tests/            test con pytest
  selftest.py       autotest delle conversioni vere
  Dockerfile
  pyproject.toml
nextcloud-app/      app Nextcloud (PHP + JavaScript, senza build)
pdf-watcher/        PDF automatici per Nextcloud
docker-compose.yml
.env.example
```

## Aggiungere un convertitore

1. In `server/converter/tools.py` scrivi una funzione con questa firma:

   ```python
   async def mio_programma(job, inp: Path, out_ext: str, wd: Path) -> Path:
       out = wd / f"out.{out_ext}"
       await run(["mio-programma", str(inp), "-o", str(out)], timeout=600)
       return out
   ```

   `inp` è il file di ingresso, con l'estensione giusta; `wd` è una cartella vuota per il risultato; `job.progress` (da 0 a 1) e `job.step` aggiornano l'avanzamento mostrato all'utente. Per segnalare un errore leggibile: `raise ConvError("messaggio")`.

2. In `default_graph()` (`server/converter/graph.py`) aggiungi gli archi:

   ```python
   g.add("ext1 ext2", "dest1 dest2", tools.mio_programma, "Mio programma")
   ```

   con le opzioni `cost=`, `source_only=True` o `final_only=True` se servono.

3. Se ci sono nuove estensioni, aggiungile a una categoria in `formats.py` (ed eventualmente i sinonimi in `ALIASES`). Se la combinazione rischia di comparire dove non ha senso, aggiorna `is_sensible()`.

4. Se serve un programma nuovo, aggiungilo al `Dockerfile`.

5. Aggiungi un file di prova e le destinazioni in `selftest.py`, poi lancia test e autotest.

I percorsi in più passaggi, i menu della pagina web e quelli di Nextcloud si aggiornano da soli.

## Test

```bash
cd server
python3 -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/python -m pytest
```

I test non richiedono i programmi di conversione. Coprono:

- riconoscimento delle estensioni e pulizia dei nomi;
- lettura delle impostazioni;
- scelta dei percorsi e regole sulle combinazioni;
- conversioni di dati;
- l'API completa (caricamento, conversione in due passaggi, download, errori, limiti, cancellazione, pulizia), con convertitori finti;
- intervalli di pagine, opzioni degli strumenti PDF, API dei PDF e permessi delle chiavi; se sono installati `qpdf`, Poppler, Ghostscript e OCRmyPDF, anche gli strumenti PDF veri (altrimenti quei test vengono saltati).

- la **pagina web in un browser vero** (`tests/test_ui.py`, con Playwright: `pip install -e ".[test,ui]"` e `python -m playwright install chromium`; in locale si può usare Chrome con `UI_BROWSER_CHANNEL=chrome`): schede, file e cartelle, menu, opzioni, conversione, *Scarica tutti*, inglese, nessun errore nella console;
- la **trascrizione con un Whisper vero** (`tests/test_whisper_live.py`), solo con `WHISPER_TEST_URL` impostato.

GitHub Actions lancia i test a ogni push e pull request (`.github/workflows/tests.yml`), con i programmi PDF, libarchive, FFmpeg e Graphviz installati; due job a parte provano la pagina in Chromium e una trascrizione vera con speaches e il modello `tiny`. Per le conversioni vere c'è `selftest.py` dentro il container; il workflow delle release (`.github/workflows/docker.yml`) lo esegue sulla nuova immagine prima di pubblicarla.

# Problemi noti

| Problema | Soluzione adottata |
|---|---|
| LibreOffice 25.2 entra in un ciclo infinito quando esporta in **TXT** un documento con una **tabella**, e continua a scrivere un file temporaneo (oltre 2,7 GB in due minuti). | DOCX/ODT → TXT passa da Pandoc; gli altri formati di testo passano da DOCX. In più, `MAX_OUTPUT_GB` ferma qualsiasi programma che scriva file enormi. |
| Raramente LibreOffice resta bloccato all'avvio. | Dopo 10 minuti il processo viene terminato e la conversione ritentata con un profilo pulito. |
| pdf2docx funziona bene sui PDF "veri" (con testo selezionabile), male sulle scansioni. | Dalla 2.6 le scansioni passano da sole dall'**OCR** prima della conversione (`AUTO_OCR`). |
| Chrome manda `Origin: null` quando una pagina con `Referrer-Policy: no-referrer` invia un modulo, e fino alla 2.5 *Scarica tutti* veniva rifiutato come richiesta da un altro sito (`403`). | Il server accetta le richieste che il browser dichiara `Sec-Fetch-Site: same-origin` (2.6). |
| Le **slide** in PDF (PowerPoint, Keynote, Beamer…) diventano Word con testo che esce dalle caselle, titoli tagliati e pagine in più: pdf2docx ricostruisce ogni slide con caselle di misura fissa, e basta un carattere un po' più largo per spostare tutto. | Il Convertitore riconosce le slide (programma che ha creato il PDF, pagine in 4:3, 16:9 o 16:10) e lo dice nella nota del risultato. Per modificarle conviene **PDF → PowerPoint**; per un Word identico all'originale c'è *Impaginazione: identica*. |
| JPEG XL non è supportato dall'ImageMagick di Debian 13. | Il formato non compare tra quelli disponibili. |
| Video → GIF: solo i primi 60 secondi. | Scelta voluta, per evitare GIF di centinaia di MB. |
| Il pacchetto `pandoc` di Debian non permette `--sandbox` per DOCX, ODT ed EPUB. | Pandoc gira senza sandbox, ma con `--resource-path` limitato alla cartella del lavoro. |

# Domande frequenti

**Posso convertire più file insieme?**
Sì: nella pagina web selezioni più file e scegli il formato per ciascuno, o per tutti insieme. Le conversioni vanno in coda e ne girano `MAX_PARALLEL` alla volta.

**Quanto tempo restano i file sul server?**
Il file caricato viene cancellato appena finisce la conversione; il risultato dopo `RETAIN_HOURS` ore (6 di base), oppure subito con `DELETE` o riavviando il servizio.

**Perché l'immagine è così grande?**
Il peso viene quasi tutto dai programmi di conversione: LibreOffice (~500 MB), Calibre con Qt WebEngine (~600 MB), Pandoc (~200 MB), le librerie Python scientifiche, i font. La distribuzione di base pesa circa 75 MB, quindi cambiarla, per esempio con Alpine, non farebbe quasi nessuna differenza.

**Perché un formato non compare tra le destinazioni?**
O nessun programma sa fare quella conversione in al massimo 3 passaggi, o la combinazione è stata esclusa perché non ha senso (vedi [Le combinazioni sensate](#le-combinazioni-sensate)), oppure è disattivata con `DISABLED_CONVERSIONS`.

**Funziona senza Internet?**
Sì. Internet serve solo per costruire l'immagine.
