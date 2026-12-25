---
title: Universal Converter
pagetitle: Universal Converter — Documentation
lang: en
---

> 🇮🇹 An Italian version of this document is in [`documentazione.md`](documentazione.md). Every instance serves both at `/docs` (`?lang=it` or `?lang=en`, otherwise from the browser language). The web interface is in English and Italian, with an IT / EN switch in the header.

# Overview

Universal Converter is a **self-hosted** file converter: you install it on your computer or server, and it converts documents, spreadsheets, presentations, drawings, images, audio, video, subtitles, ebooks, data, fonts and archives. It also has PDF tools (merge, split, extract and remove pages, rotate, compress, OCR). It is meant as a private alternative to services such as iLovePDF or CloudConvert: files never leave your network and are deleted automatically after a few hours.

The project has three independent parts:

| Part | Folder | Purpose |
|---|---|---|
| **Server** | `server/` | Web page and JSON API. It is the core of the project and works on its own. |
| **Nextcloud app** | `nextcloud-app/` | Optional: adds **Converti in…** ("Convert to…") to the Nextcloud file menu and uses the server to convert. |
| **Automatic PDFs** | `pdf-watcher/` | Optional: creates a PDF next to Xournal++ notes and Office documents of Nextcloud users. |

## By the numbers

- about **200 input extensions**;
- more than **3,000 source → target combinations**;
- **17 programs** (LibreOffice, FFmpeg, ImageMagick, Pandoc, Calibre, Poppler, Ghostscript, qpdf, OCRmyPDF with Tesseract, librsvg, LibRaw, img2pdf, pdf2docx, libarchive, 7-Zip, Xournal++, fontTools), plus data conversions written in Python;
- **25 PDF tools**: pages (merge, split, reorder, size, several pages per sheet…), editing (signature, annotations, forms, watermark), security (redact, passwords, metadata, compare, repair), scanner, OCR and PDF/A;
- a self-test that actually runs every combination for its sample files (more than 300 conversions).

# Supported formats

Formats are grouped into categories. For each file, the web page and the Nextcloud app show only the targets that make sense.

| Category | Extensions |
|---|---|
| Document | PDF, DOCX, ODT, DOC, RTF, TXT, HTML, MD, TEX, RST, AsciiDoc (ADOC), Typst (TYP), Org, Pages, WordPerfect (WPD), Works (WPS), FODT, AbiWord (ABW), StarOffice (SXW), Lotus Word Pro (LWP), Hangul (HWP), Jupyter (IPYNB), Textile, DocBook (DBK), MediaWiki (WIKI), Texinfo (TEXI), OPML, txt2tags (T2T), Xournal++ (XOPP) |
| Spreadsheet | XLSX, ODS, XLS, CSV, TSV, Numbers, FODS, XLSB, StarOffice (SXC), DIF, SYLK (SLK), dBase (DBF), Lotus (WK1) |
| Presentation | PPTX, ODP, PPT, Keynote (KEY), FODP, StarOffice (SXI) |
| Drawing | SVG, EPS, PS, Visio (VSD, VSDX), ODG, Publisher (PUB), CorelDRAW (CDR), WMF, EMF |
| Image | JPG, PNG, WEBP, HEIC, AVIF, GIF, TIFF, BMP, ICO, JPEG 2000 (JP2), QOI, TGA, PSD, PPM, PBM, PGM, PNM, PCX, DDS, HDR, GIMP (XCF), XPM, APNG and camera RAW files (DNG, CR2, CR3, NEF, ARW, RAF, ORF, RW2) |
| Audio | MP3, M4A, WAV, FLAC, OGG, OPUS, AAC, AIFF, WMA, AC3, MKA, AMR, DTS, APE, WavPack (WV), CAF, AU, MP2, TTA |
| Video | MP4, MKV, MOV, WEBM, AVI, WMV, FLV, M4V, 3GP, MTS, MPG, TS, OGV, VOB, MXF, ASF, RM, RMVB, F4V, DIVX, DV |
| Subtitles | SRT, VTT, ASS, SSA |
| Ebook | EPUB, MOBI, AZW3, AZW, FB2, LIT, PDB, HTMLZ, TXTZ, LRF, comics (CBZ, CBR, CB7), CHM, SNB, TCR, PML |
| Data | JSON, YAML, TOML |
| Font | TTF, OTF, WOFF, WOFF2 |
| Archive | ZIP, 7Z, TAR.GZ, TAR.XZ, TAR.BZ2, TAR.ZST, TAR, RAR, ISO, CAB, CPIO, LHA |

The most common synonyms are recognised too: `.jpeg` and `.jfif` as JPG, `.tif` as TIFF, `.yml` as YAML, `.tgz` as TAR.GZ, `.docm` as DOCX, and so on.

The complete, always up-to-date list of combinations is on the web page, under **Tutti i formati supportati** ("All supported formats"), or from the API at `GET /api/formats`.

## Some examples

| From | To | How |
|---|---|---|
| Word, ODT, RTF, Pages | PDF | LibreOffice |
| PDF | Word | pdf2docx (only from an original PDF, not from one just generated); with *Layout: identical* every page becomes an image |
| PDF | Excel, CSV or JSON | PyMuPDF: the **tables** in the PDF (one sheet per table in Excel); scans go through the automatic OCR first |
| EML and MSG (Outlook) email | PDF, Word, HTML, Markdown… or ZIP | Python: a readable message with headers and embedded images, or the **attachments** in a ZIP |
| Graphviz (`.gv`, `.dot`) | SVG, PNG, PDF | Graphviz (`dot`) |
| Video with subtitles | SRT, VTT, TXT | FFmpeg: the subtitle track inside the video (no Whisper needed) |
| Workbook with several sheets | CSV | LibreOffice: one CSV per sheet, in a ZIP |
| Audio and video | SRT, VTT or text | **Transcription** with a separate, optional Whisper service (`WHISPER_URL`) |
| ZIP, 7Z, RAR, TAR… | any of the most used formats | **Batch conversion**: every file in the archive to the chosen format, in a ZIP with the same folders |
| PDF (slides) | PowerPoint | LibreOffice: one slide per page, with editable text boxes in place; with *Layout: identical* every page becomes an image |
| PDF | JPG or PNG | Poppler, one image per page; with several pages you get a ZIP |
| PDF | SVG | Poppler, one vector SVG per page |
| HEIC (iPhone photos) | JPG | ImageMagick |
| Video | MP4 | FFmpeg: if the codecs are already compatible, the streams are copied without re-encoding, so it takes seconds |
| Video | GIF | FFmpeg, first 60 seconds, 12 frames per second, at most 640 px wide |
| Markdown | PowerPoint | Pandoc: one slide per heading |
| Markdown | PDF | Pandoc (MD → DOCX) + LibreOffice (DOCX → PDF) |
| JSON | Excel | Python (JSON → CSV) + LibreOffice (CSV → XLSX) |
| Excel | JSON | LibreOffice (XLSX → CSV) + Python (CSV → JSON) |
| SRT | VTT | FFmpeg |
| TTF, OTF | WOFF2 | fontTools |
| RAR, 7Z, ISO | ZIP | libarchive |

# Installation

## With Docker Compose (recommended)

You need Docker with the Compose plugin.

```bash
git clone https://github.com/EmaLau/universal-converter.git
cd universal-converter
cp .env.example .env        # optional
docker compose pull         # ready-made image from ghcr.io/emalau/universal-converter
docker compose up -d
```

Then open <http://localhost:8080>.

The ready-made image is published by GitHub Actions for every release (tags `latest`, `2.2`, `2.2.0`…), after the self-test has passed inside it. It is built for linux/amd64 and linux/arm64 (Raspberry Pi, Apple Silicon), each natively on its own runner, and runs as user 1000. To build it yourself (another user ID with `CONVERTER_UID`/`CONVERTER_GID`, local changes) use `docker compose up -d --build` instead.

The first build downloads LibreOffice, FFmpeg, Calibre and the other programs: about 500 MB to download and a final image of about 3.5 GB. Depending on your connection it takes 5-20 minutes. Later builds are much faster: the programs live in a separate image layer that stays cached, and if you only change the code the build takes a few seconds.

To check that everything works:

```bash
docker compose exec converter python3 /app/selftest.py
```

## With Docker, without Compose

```bash
docker run -d --name universal-converter -p 127.0.0.1:8080:8080 \
  -v converter-work:/work ghcr.io/emalau/universal-converter:latest

# or, building the image yourself
docker build -t universal-converter server/
```

## Without Docker (development)

The server is a regular Python package (FastAPI). To work on the code:

```bash
cd server
python3 -m venv .venv
.venv/bin/pip install -e ".[test]"
WORK_DIR=/tmp/converter .venv/bin/uvicorn --factory converter.app:create_app --reload
```

Without the conversion programs installed on your computer, the page and the API work, but conversions fail. Use Docker for real conversions.

## Architectures

The image is based on Debian 13 (trixie) and runs on both x86-64 (PCs, NAS, servers) and ARM64 (Apple Silicon Macs, Raspberry Pi 4/5). The ready-made image on ghcr.io contains both versions.

## The "PDF only" image

If you only need the PDF tools, use the `pdf` tag (or `3.0-pdf`, `3.0.0-pdf`): about 400 MB to download instead of 1 GB, and 1.5 GB on disk instead of 3.8. It does not contain LibreOffice, Calibre, FFmpeg, Pandoc and ImageMagick; you keep all the PDF tools, chains, OCR, the conversions from PDF to Word, Excel, text, HTML and images, and images to PDF.

```bash
CONVERTER_TAG=pdf docker compose up -d                                   # with Compose (or CONVERTER_TAG=pdf in .env)
docker build --build-arg EDITION=pdf -t universal-converter:pdf server/   # built by you
```

The two images use the same data: switch from one to the other by changing the tag.

# Configuration

Settings go in `.env`, in the project's root folder (start from `.env.example`). Docker Compose passes them to the container as environment variables.

| Variable | Default | Description |
|---|---|---|
| `CONVERTER_BIND` | `127.0.0.1` | Address the service is published on. `127.0.0.1` makes it reachable only from the machine itself, `0.0.0.0` from the whole network. |
| `CONVERTER_PORT` | `8080` | Published port. |
| `MAX_PARALLEL` | `2` | Conversions run at the same time; the others wait in the queue. Each LibreOffice or FFmpeg process uses a lot of CPU and memory: raise it only if the server has the resources. |
| `MAX_QUEUE` | `200` | Jobs kept in memory (queued + running + finished and not yet deleted). Beyond this number the server answers `503` ("too many jobs"). |
| `RETAIN_HOURS` | `6` | Hours after which the result of a finished job is deleted. |
| `MAX_UPLOAD_GB` | `20` | Maximum size of an uploaded file. |
| `MAX_OUTPUT_GB` | `50` | Maximum size of **each file** written by a program during a conversion. If a program hangs and keeps writing, it is stopped when it reaches the limit and the job ends with a clear error, before the disk fills up. |
| `DISABLED_CONVERSIONS` | empty | Conversions to hide, comma-separated. Example: `heic>avif,pdf>epub`. |
| `CONVERTER_ADMIN_PASSWORD` | empty | Password for the `/admin` page that manages [API keys](#api-keys). It can also be written in `/work/data/admin-password`. Without a password the admin area stays disabled. |
| `API_REQUIRE_KEY` | `false` | Initial value of the *Key required for the API* switch; afterwards the value saved on the `/admin` page wins. |
| `PLICO_API` | `true` | Plico's old API addresses (see [Moving from Plico](#moving-from-plico)). `false` turns them off. |
| `NEXTCLOUD_URL` | *(empty)* | Address of Nextcloud for the [magic folder](#magic-folder-in-nextcloud), as the server reaches it. Empty = feature off. |
| `NEXTCLOUD_USER` | *(empty)* | Nextcloud user who owns the folder. |
| `NEXTCLOUD_PASSWORD_FILE` | `/work/data/nextcloud-password` | File with an **app password** (Nextcloud: Settings → Security), not the login one. `NEXTCLOUD_PASSWORD` works too. |
| `NEXTCLOUD_MAGIC_DIR` | `Convertitore` | Folder that holds the folders of the chains. |
| `NEXTCLOUD_POLL_SECONDS` | `60` | Seconds between checks (at least 15). |
| `NEXTCLOUD_MAGIC_LANG` | `it` | Language of the subfolders: `it` (Fatti, Originali, Errori) or `en` (Done, Originals, Errors). |
| `WEBHOOK_SECRET` | *(empty)* | Signs the webhooks: `X-Converter-Signature: sha256=<HMAC-SHA256 of the body>`. |
| `WEBHOOK_HOSTS` | *(empty)* | Hosts allowed in `callback_url`, comma-separated (`n8n.lan, paperless`). Empty = any host. |
| `METRICS` | `true` | `false` turns off `GET /metrics`. |
| `PREVIEWS` | `true` | `false` turns off result previews (`GET /api/jobs/{id}/preview`). |
| `URL_IMPORT` | `true` | `false` turns off converting a file from a web address (`POST /api/fetch`). |
| `URL_ALLOW_PRIVATE` | `false` | `true` also allows local network addresses in `POST /api/fetch`: turn it on only if people you do not trust cannot reach the service. |
| `WHISPER_URL` | *(empty)* | Address of an OpenAI-compatible transcription service (`POST /v1/audio/transcriptions`), e.g. `http://whisper:8000`. When set, audio/video → SRT, VTT and TXT appear (see [Transcription](#transcription-with-whisper)). |
| `WHISPER_MODEL` | `Systran/faster-whisper-small` | Model requested from the service (`model` field); empty = the service default. |
| `WHISPER_API_KEY` | *(empty)* | Key for the transcription service, if it needs one (`Authorization: Bearer`). |
| `AUTO_OCR` | `true` | Automatic OCR of scans before PDF → Word, Excel/CSV/JSON and text (see [Result quality](#result-quality)). |
| `OCR_LANG` | `ita+eng` | Tesseract languages for the automatic OCR (installed in the image: `ita`, `eng`). |
| `FONTS_DIR` | `/work/fonts` | Folder with your own fonts (TTF, OTF): read at start-up, they take precedence over the substitutes. |
| `TOOL_MEMORY_GB` | `3` | Maximum memory of the converters written in Python (pdf2docx, PyMuPDF, email, Graphviz). |
| `KEEP_JOBS` | `true` | Jobs survive a restart: finished ones stay downloadable, queued or interrupted ones start again. `false` = a restart deletes everything, as before 2.6. |
| `CONVERTER_ADMIN_LOGIN` | `true` | Initial value of the *Password to enter this page* switch. |
| `DATA_DIR` | `/work/data` | Folder holding the API keys and admin settings. |
| `CONVERTER_CPUS` | `4` | Maximum CPUs for the container. |
| `CONVERTER_MEMORY` | `4G` | Maximum memory for the container. |
| `CONVERTER_UID`, `CONVERTER_GID` | `1000` | User and group that run the service inside the container. They also own the working files: set them if you mount a host folder instead of the volume. |
| `TZ` | `Europe/Rome` | Time zone. |

After changing `.env`: `docker compose up -d`.

## Working directory

All temporary files live in `/work` inside the container (with Docker Compose it is the `converter-work` volume):

| Path | Contents |
|---|---|
| `/work/jobs/<id>/` | One job: uploaded file, intermediate steps, result. |
| `/work/tmp/` | Programs' temporary files. |
| `/work/home/` | Programs' profiles and caches (Calibre, Xournal++…). |
| `/work/disabled.json` | Disabled conversions (optional, see [Maintenance](#maintenance)). |
| `/work/data/` | API keys (SHA-256 fingerprint only), admin settings, the cookie signing secret and, if present, the `admin-password` file. It is **not** emptied at startup. |

The `jobs` folder is emptied at startup: jobs live only in memory, so those from a previous run are no longer reachable.

# Using the web page

The main page opens on the upload box: add a file of any format and choose what to convert it to. Below there are the ready-made **tools** ("Word to PDF", "HEIC to JPG", "JSON to Excel"…): a few featured ones, then all the others by category or with the search field.

1. Choose one or more files, or drag them anywhere on the page. To start from a tool, pick it first.
2. The list of files opens, with the options (closed until you need them) below it.
3. Choose the target format for each file. With several files, the **Converti tutti in** ("Convert all to") menu above the list sets the same format for all of them.
4. Press **Converti** ("Convert"). Each file shows the upload, its position in the queue, the current step and, for audio, video and ebooks, the percentage. **Annulla** ("Cancel") stops it, on the server too, and leaves the file ready to convert again.
5. When a file is ready, **Scarica** ("Download") appears; with several files ready, also **Scarica tutti** ("Download all").

Below the tools, **Tutti i formati supportati** ("All supported formats") lists every possible target for each source format.

Notes:

- Files larger than the limit (`MAX_UPLOAD_GB`) are flagged immediately, without uploading them.
- If a conversion fails, the message explains why, and the **Riprova** ("Retry") button puts it back in the queue.
- Results can be downloaded for `RETAIN_HOURS` hours, then they are deleted.
- The page follows the operating system's light or dark theme.

## Options and presets

Below the file list the **Options** box shows the options that apply to the chosen formats:

| Result | Options |
|---|---|
| Images (ImageMagick) | Quality (JPG, WEBP, HEIC, AVIF, JP2), longest side in pixels (shrink only), remove metadata (date, GPS, camera) |
| Video | Start and end (`90`, `1:30`, `0:01:30.5`), maximum resolution, quality (MP4, MOV, MKV, WEBM…), audio bitrate, metadata |
| Audio | Start and end, bitrate (lossy formats), mono audio, metadata |
| PDF to JPG or PNG | Resolution (72, 150, 300 DPI) and pages (`2` or `3-5`, `4-` to the end) |
| PDF to Word or PowerPoint | Layout: *editable* (default) or *identical to the original*, with every page as a 150 DPI image (the text can no longer be edited, but it looks exactly like the PDF) |

With options, the **same format** as output makes sense too: at the end of the menu there is for example *JPG (same format)* to shrink a photo, or *MP4 (same format)* to trim a video or make it lighter.

**Presets** fill in format and options in one click. There are built-in ones (*Photos for the web*, *Photos for email*, *Video for WhatsApp*, *Light video*, *Audio for podcasts*, *First 30 seconds as MP3*, *PDF pages for printing*, *Word identical to the PDF*) and your own: **Save as preset** remembers the current format and options in the browser.

## Preview, history, addresses and paste

- **Preview**: on finished results the button shows the image, the first page of PDFs and documents, a player for audio and video (formats the browser cannot play become a 30-second clip), the text, or the file list of an archive. `PREVIEWS=false` turns it off.
- **Recent conversions**: on the start page, the latest conversions made in this browser, as long as the files are kept on the server (`RETAIN_HOURS`). The history lives only in the browser (localStorage).
- **From an address**: paste an `https://…` address in the field below the button; the server downloads the file, then it is converted like the others. A **web page** becomes its main article (title, text and images, without menus, ads and scripts), ready for PDF (offered first), Word, EPUB or Markdown; in Markdown the images keep linking to their original address. Local network addresses are refused, for the page images too, unless `URL_ALLOW_PRIVATE=true`; `URL_IMPORT=false` turns the feature off.
- **Paste** (⌘V / Ctrl+V) a copied file, an image (a screenshot, for example), some text (it becomes a `.txt` file) or an address.

## Folders and batch conversions

- **Folders**: drag a whole folder onto the page, or pick one with **A folder**. Every file appears in the list with its path, you choose the format (for all of them at once too, with *Convert all to*) and **Download all** returns a ZIP with the same subfolders.
- **Archives**: for a ZIP (or 7Z, RAR, TAR, TAR.GZ…) the menu also offers *Every file to PDF*, *Every file to JPG* and so on. The server extracts the archive, converts every file that can reach that format, copies those already in it and skips the others; the result is `<name>-<format>.zip` with the same folders. If something was skipped or failed, the ZIP contains `conversion-report.txt`. Hidden files and `__MACOSX` are ignored; at most 2,000 files per archive.

## Result quality

Since 2.6 the converter checks and fixes by itself the cases that used to give poor results:

- **Automatic OCR.** When a PDF has no selectable text on its first pages (a scan), PDF → Word, PDF → Excel/CSV/JSON and PDF → text go through OCRmyPDF first (`OCR_LANG`, Italian and English by default). The result note says so. `AUTO_OCR=false` turns it off.
- **Substitute fonts.** The most used commercial fonts have a free substitute with the same metrics or as close as possible: Calibri → Carlito, Cambria → Caladea, Gill Sans → Gillius ADF, Century Gothic → URW Gothic, Garamond → EB Garamond, Palatino/Book Antiqua → P052, Segoe UI → Open Sans and more (`server/fonts.conf`). Text no longer spills out of its boxes and pages do not multiply. If you own a licence for the original fonts, put them in the `FONTS_DIR` folder (`/work/fonts` by default, in the volume): they are read at start-up and take precedence.
- **Result check.** After PDF → Word the converter lays out the Word file and compares the pages with the PDF: when they change a lot (for example 9 → 17) the note says so and suggests *Layout: identical*.
- **Subtitles.** Video → SRT/VTT/TXT takes the subtitle track inside the video (MKV, MP4…), without Whisper; when there is none and Whisper is configured, it transcribes the speech. To **add** subtitles to a video, the Options box has *Subtitles to add*: they become a track the player can switch on and off (MP4, MOV, MKV, WEBM), or, with *Subtitles burned into the video*, they are drawn into the picture and always visible (other formats always burn them).
- **One CSV per sheet.** Excel, ODS or Numbers with several sheets → CSV returns a ZIP with one CSV per sheet (only the first sheet used to come out).
- **Email.** EML and Outlook MSG files become a readable document (subject, sender, recipients, date, list of attachments, text with embedded images) that can go on to PDF, Word, Markdown; or → ZIP with the attachments. External images, often used to tell whether an email was read, are not loaded.
- **Diagrams.** Graphviz files (`.gv`, and `.dot` files that contain a graph) become SVG, PNG or PDF. A binary `.dot` stays a Word template.

## PDF tables

**PDF → Excel** (or CSV, JSON) looks for tables on every page with PyMuPDF: in Excel every table becomes a sheet (`p3 t1` = page 3, first table), in CSV the tables follow one another separated by an empty row, in JSON there is a list with page and rows. It works well with tables that have rules or borders; scans need the **OCR PDF** tool first. The result note says how many tables were found.

## Transcription with Whisper

Transcribing audio and video to text (`txt`) or subtitles (`srt`, `vtt`) uses a Whisper model, which is heavy (from hundreds of MB to a few GB) and much faster with a GPU: that is why it is not in the converter image but in a **separate, optional service**, reached through the OpenAI-compatible API `POST /v1/audio/transcriptions`. For example [speaches](https://github.com/speaches-ai/speaches) (faster-whisper), the [whisper.cpp](https://github.com/ggml-org/whisper.cpp) server started with `--inference-path /v1/audio/transcriptions`, or LocalAI.

With `WHISPER_URL` set, audio/video → SRT, VTT, TXT conversions appear, along with the *Video to subtitles* and *Audio to text* tools and the **Spoken language** option (empty = detect automatically). FFmpeg extracts the audio (mono, 16 kHz, 48 kbit/s MP3: about 20 MB per hour) and sends it **only** to that address. Example with Docker Compose, next to the converter:

```yaml
services:
  converter:
    environment:
      WHISPER_URL: http://whisper:8000
      WHISPER_MODEL: Systran/faster-whisper-small
  whisper:
    image: ghcr.io/speaches-ai/speaches:latest-cpu   # or :latest-cuda with an NVIDIA GPU
    restart: unless-stopped
    volumes:
      - whisper-models:/home/ubuntu/.cache/huggingface/hub
volumes:
  whisper-models:
```

The model must be downloaded once in the transcription service; with speaches: `docker compose exec whisper curl -X POST http://localhost:8000/v1/models/Systran/faster-whisper-small` (about 480 MB, kept in the `whisper-models` volume). With the `small` model on a CPU, one minute of speech is transcribed in a few seconds. If the service does not answer, the conversion ends with *Whisper service unreachable*.

## Installable app

The page can be installed as an app (PWA): Chrome and Edge show **Install** in the header, on iPhone use *Share → Add to Home Screen*. On Android, and in Chrome on the desktop, the installed app also appears in the system **Share** menu: shared files open in the converter.

Installing and sharing need **HTTPS** (or `localhost`): browsers do not enable the service worker on `http://`. A reverse proxy with a certificate is enough, or `tailscale serve`. On iPhone, Safari cannot receive files from the Share menu: use Shortcuts with the API there.

## PDF tools

The **PDF tools** part of the home page groups them in four blocks: Pages, Edit, Security, To and from PDF. They work like the conversions (drag the files, press the button, download), but take options instead of a target format:

| Tool | What it does | Options |
|---|---|---|
| **Unisci PDF** (merge) | Several PDFs and images in one PDF, in the order shown: the arrows change it. The documents' bookmarks are kept | One bookmark per file (on by default) |
| **Dividi PDF** (split) | One PDF per page, or one per range; the result is a ZIP | Ranges, e.g. `1-3, 4-6, 7-` (empty = the whole document); pages per file, when there are no ranges |
| **Estrai pagine** (extract) | A new PDF with only the chosen pages | Pages, e.g. `1-3, 5, 8-` |
| **Togli pagine** (remove) | The same PDF without the chosen pages | Pages |
| **Ruota PDF** (rotate) | Rotates all pages, or only some | 90° clockwise, 180°, 90° counter-clockwise; pages (empty = all) |
| **Comprimi PDF** (compress) | Recompresses images with Ghostscript. If the result is not smaller, you get the original back | Low (print quality), medium, high (smallest file); greyscale |
| **OCR PDF** | Adds the recognised text under the page images (OCRmyPDF + Tesseract): scans become searchable and copyable | Languages (default `ita+eng`); redo OCR on pages that already have text; straighten crooked pages |
| **Oscura PDF** (redact) | Really removes words, personal data and areas: the text and the pixels under the black boxes are gone, not just covered | Words or phrases, one per line; email addresses, phone numbers, IBANs, Italian tax codes, card numbers; areas drawn on the page; regular expression; also remove the metadata (on by default) |
| **Firma PDF** (sign) | Puts the image of your signature on the page. It is a picture, not a digital signature with a certificate | Signature drawn by hand, or an image (PNG, JPG or WebP); position drawn on the page (empty = bottom right of the last page) |
| **Confronta PDF** (compare) | The differences between two versions, page by page: words removed and added, changed areas | Precision, from 36 to 200 DPI (default 72) |
| **Riordina pagine** (organize) | Move, turn, repeat or remove pages on their thumbnails | Order, which can also be typed: `3, 1-2, 4r90` (`r90` = turned by 90°) |
| **Formato e margini** (resize) | Brings all pages to the same size, or removes the margins | A4, A3, A5, Letter or Legal and a margin; white margins found automatically; exact margins in millimetres |
| **Più pagine per foglio** (nup) | 2, 4, 6, 8, 9 or 16 pages per sheet, or a booklet to print double-sided and fold | Pages per sheet, paper, space between pages |
| **Numeri e filigrana** (stamp) | Page numbers, text or image watermark, header and footer | Position, format, colour, opacity, angle. In the texts: `{n}` page, `{tot}` total, `{date}` date, `{file}` name |
| **Annota PDF** (annotate) | Highlighter, text, notes, boxes, arrows and freehand drawing on the page | Annotations that stay editable, or part of the page |
| **Compila moduli** (fill) | Shows the fields of a PDF form and fills them in | Lock the fields afterwards |
| **Proteggi PDF** (protect) | A password to open it, with AES-256 encryption. If you forget it, the file cannot be opened any more | Printing, copying and editing permissions; owner password |
| **Sblocca PDF** (unlock) | Removes the password from a PDF you can open | Password |
| **Metadati PDF** (metadata) | Changes title, author, subject and keywords | Remove metadata, attachments, scripts and hidden text |
| **Ripara PDF** (repair) | Recovers a damaged PDF that does not open | — |
| **Immagini in PDF** (images) | Several images (HEIC too) in one PDF, one per page. Rotated photos are straightened | Page as large as the image, or a fixed size; margin |
| **Scanner** (scan) | Photos of documents: finds the edges of the sheet, straightens it and cleans the background | Colour, greyscale, black and white; paper |
| **Estrai le immagini** (extract_images) | The original images of the PDF, in a ZIP | — |
| **PDF in Xournal++** (xournal) | A `.xopp` file to annotate by hand | The PDF as background (in a ZIP), or images in a single file |
| **PDF/A** (pdfa) | The format for keeping documents for a long time | OCR of scans |

Page ranges: `5` is one page, `1-3` a range, `8-` from page 8 to the end, separated by commas. With several files, every tool except merge, compare, images and scan runs once per file with the same options.

**Private files.** Redact, sign, protect, unlock and fill treat files and options as private: the options (words to remove, signature) are never written to the job's state and are forgotten when the job ends, the job does not survive a restart, and the result is deleted **after the first download**, or after one hour. Save it when you download it: a second download is not possible.

A scan has no text to search: run OCR PDF first, or draw the areas. If nothing is found, the job says so and the PDF still contains everything. A redacted scan can be much larger than the original, because the images of the changed pages are saved again without loss: compress it afterwards.

## Chains of tools

**Several steps in a row** applies several tools to the same file, one after the other, and returns only the final result: for example OCR, page numbers and compression. Steps can be added, moved and removed, up to 12. It takes up to 50 files: with one you get `name-processed.pdf`, with several a ZIP.

- Files that are not PDFs (Word, images…) are converted to PDF first.
- The last step can be **Convert the result**, for example to Word.
- Tools allowed: compress, OCR, numbers and watermark, metadata, rotate, extract, remove and organize pages, size and margins, several pages per sheet, redact, unlock, protect, PDF/A and repair.

Chains you use often are saved with a name on the `/admin` page (**Chains of steps**), then picked from the web page, the API, the Nextcloud menu and the magic folder. Three are ready: *Compress and number*, one for archiving (OCR + PDF/A) and one that cleans a file before sharing it. A password in a chain stays on the server in `chains.json`, readable only by the service, and never goes back to the browser.

## Magic folder in Nextcloud

Put a file in a Nextcloud folder and shortly after the result is next to it, from a phone or a computer, without opening this page.

1. In Nextcloud create an **app password** (Settings → Security) and write it in the file `/work/data/nextcloud-password`.
2. Set `NEXTCLOUD_URL` and `NEXTCLOUD_USER` and restart.
3. On the `/admin` page turn on **Magic folder** for the chains you want. A chain with the single step *Convert the result* is a plain format conversion, for example Word to PDF.

For each chain the service creates a folder with its name inside `Convertitore` (`NEXTCLOUD_MAGIC_DIR`). With `NEXTCLOUD_MAGIC_LANG=en`:

```
Convertitore/
  Compress and number/      ← put the files here
    Done/                   results
    Originals/              the source files, after processing
    Errors/                 the files that failed, with the reason in a .txt
```

Nothing is deleted or overwritten: if a name is taken, the new file becomes `name (2).pdf`. Hidden files are ignored, and a file still being uploaded waits for the next round. The `/admin` page shows how many files were processed and the last problem.

# API

The API uses JSON and is the same one used by the web page and the Nextcloud app. Interactive documentation, where calls can be tried out, is at `/apidocs`.

## API keys

Keys are created on the `/admin` page, modelled on Gokapi. To enable it set `CONVERTER_ADMIN_PASSWORD` (or the `/work/data/admin-password` file) and restart.

- Each key has a name and permissions:

  | Permission | Calls |
  |---|---|
  | `formats` | `GET /api/formats`, `GET /api/plan/{src}/{dst}`, `GET /api/pdf`, `GET /api/pdf/chains` |
  | `convert` | `POST /api/jobs`, `POST /api/pdf/{tool}` |
  | `jobs` | `GET /api/jobs/{id}`, `GET /api/jobs/{id}/download`, `POST /api/jobs/zip`, `DELETE /api/jobs/{id}` |

  A full client, such as the Nextcloud app, needs all three.
- The full key is shown **only once**, when it is created: the server keeps only its SHA-256 fingerprint. The page shows the start of the key, when it was created and when it was last used; permissions can be changed and keys revoked.
- Scripts send the key in the `apikey` header. It is checked **before** the file is received: `401` for a wrong or revoked key, `403` for a missing permission.
- The web page needs no key: opening it gives a signed session cookie.
- The **Key required for the API** switch (off by default) rejects with `401` calls without a key made outside the web page. When off, calls without a key are accepted as before, while calls with a key are limited to its permissions.
- The **Password to enter this page** switch can be turned off, but then anyone who reaches the service can manage the keys.
- **Limits per key** (optional, on the `/admin` page): *concurrent jobs* (queued or running) and *MB per day* uploaded. Over the limit the call gets `429`; the page shows today's usage and the jobs in progress of each key. Usage is counted in memory, by local day, and starts again from zero after a restart. The web page (session, no key) is never limited.
- Admin area protections: signed cookie valid for 12 hours (`SameSite=Strict`), 5 wrong attempts per IP address in 10 minutes then `429`; changes require the `X-Requested-With` header.

```bash
curl -H "apikey: uconv_..." -F file=@report.docx -F target=pdf http://localhost:8080/api/jobs
```

## Summary

| Method | Path | Description |
|---|---|---|
| `GET` | `/healthz` | Service status |
| `GET` | `/metrics` | Prometheus metrics |
| `GET` | `/api/formats` | Supported formats and combinations |
| `GET` | `/api/plan/{src}/{dst}` | Planned steps for a conversion |
| `GET` | `/api/options/{src}/{dst}` | Options available for a conversion |
| `POST` | `/api/fetch` | Download a file from a web address, to convert it |
| `POST` | `/api/jobs` | Create a job by uploading a file |
| `GET` | `/api/pdf` | Available PDF tools and their options |
| `GET` | `/api/pdf/chains` | Saved chains of tools |
| `POST` | `/api/pdf/chain` | Starts a chain of tools |
| `POST` | `/api/pdf/info` | Pages, size and metadata of a PDF, at once |
| `POST` | `/api/pdf/thumbs` | Thumbnails of the pages, at once |
| `POST` | `/api/pdf/fields` | Fields of a PDF form, at once |
| `POST` | `/api/pdf/{tool}` | Start a PDF tool on one or more PDFs |
| `GET` | `/api/jobs/{id}` | Job status |
| `GET` | `/api/jobs/{id}/download` | Download the result |
| `GET` | `/api/jobs/{id}/preview` | Preview of the result |
| `POST` | `/api/jobs/zip` | Download several results as one ZIP |
| `DELETE` | `/api/jobs/{id}` | Delete a job and its files immediately |
| `GET` | `/docs` | This documentation (`?lang=en` or `?lang=it`) |
| `GET` | `/apidocs` | Interactive API documentation |
| `GET` | `/admin` | API keys |

## `GET /healthz`

```json
{"ok": true, "version": "2.2.2", "jobs": 3, "running": 1, "queued": 0,
 "programs": {"LibreOffice": true, "FFmpeg": true, "Pandoc": true, "...": true}}
```

Also used by the Docker healthcheck. It never requires a key. `programs` tells which conversion programs are installed: useful when you build a smaller image yourself.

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

`batch` tells which archives and target formats batch conversion supports (`POST /api/jobs` with an archive and one of those `target`s).

`inputs` also contains the synonyms (`jpeg`, `yml`…), with the same targets as the main format. Category names are returned in Italian (`Documento` = Document, `Foglio di calcolo` = Spreadsheet, and so on): they are identifiers, translated by the web page.

## `GET /api/options/{src}/{dst}`

Options available for a conversion, with type (`int`, `select`, `bool`, `time`, `text`), label and allowed values. Permission: `formats`.

```bash
curl http://localhost:8080/api/options/png/jpg
```

```json
{"options": [{"name": "quality", "type": "int", "label": "Qualità (1-100)", "min": 1, "max": 100},
             {"name": "max_size", "type": "int", "label": "Lato lungo massimo (pixel)", "min": 16, "max": 20000},
             {"name": "strip", "type": "bool", "label": "Togli i metadati (data, posizione GPS, fotocamera)"}]}
```

| Option | Applies to | Values |
|---|---|---|
| `quality` | JPG, WEBP, HEIC, AVIF, JP2 images | 1–100 (default 90) |
| `max_size` | images | longest side in pixels, 16–20000 (shrink only) |
| `strip` | images, audio, video | `true`: removes metadata |
| `start`, `end` | audio, video, GIF | seconds or `m:ss` / `h:mm:ss`; `end` after `start` |
| `height` | video, GIF | `2160`, `1440`, `1080`, `720`, `480`, `360` (shrink only) |
| `video_quality` | MP4, MOV, M4V, MKV, TS, FLV, WEBM | `high`, `medium`, `low` |
| `audio_bitrate` | video and lossy audio | `320`, `256`, `192`, `128`, `96`, `64` (kbps) |
| `mono` | audio | `true`: one channel |
| `dpi` | PDF → JPG/PNG | `72`, `150`, `300` |
| `pages` | PDF → JPG/PNG | `2`, `3-5`, `4-` |
| `burn_subtitles` | video | `true`: the subtitles sent in the `subtitles` field are burned into the picture (re-encoding) |
| `language` | audio/video → SRT, VTT, TXT (Whisper) | `it`, `en`, `fr`, `de`, `es`, `pt`, `nl`, `pl`, `ro`, `ru`, `uk`, `ar`, `zh`, `ja` (empty = automatic) |
| `layout` | PDF → DOCX, PDF → PPTX | `exact`: every page as an image, identical to the original (empty = editable) |

Options depend on the program that does the last step; same-format conversions (`jpg` → `jpg`, `mp4` → `mp4`, listed in `same` in `/api/formats`) exist precisely to apply them. Labels are in Italian, like the category names: the web page translates them.

## `POST /api/fetch`

Field `url`: the server downloads the file (`http`/`https` only, at most 5 redirects, maximum size `MAX_UPLOAD_GB`) and keeps it for one hour. With `article=true` an HTML page becomes its main article: title, source address, text and embedded images (at most 40, 10 MB each, 60 MB in total, downloaded with the same checks), without menus, scripts and styles; the file is named after the page title. Returns `201`:

```json
{"staged": "9b1f…", "filename": "report.docx", "size": 48213, "ext": "docx", "targets": ["pdf", "odt", "…"]}
```

Then start the conversion with `POST /api/jobs`, sending `staged` instead of `file`. The name comes from `Content-Disposition` or from the address; if it has no known extension, from `Content-Type`. Private, local and reserved addresses are refused (`400`) unless `URL_ALLOW_PRIVATE=true`; the connection goes to the IP address that was checked, so a name that changes address between the check and the download cannot get around the block. The downloaded volume counts towards the key's daily limit. Permission: `convert`.

## `GET /api/plan/{src}/{dst}`

```bash
curl http://localhost:8080/api/plan/json/xlsx
```

```json
[{"tool": "Python", "from": "json", "to": "csv"},
 {"tool": "LibreOffice", "from": "csv", "to": "xlsx"}]
```

Returns `404` if the conversion is not supported.

## `POST /api/jobs`

A `multipart/form-data` request with these fields:

| Field | Required | Description |
|---|---|---|
| `file` | yes (or `staged`) | The file to convert. The source format is taken from the file name's extension. |
| `target` | yes | Target extension, for example `pdf`. |
| `meta` | no | Free text (at most 2,000 characters) returned in the job status: useful for integrations. |
| `callback_url` | no | Webhook: an `http`/`https` address called with `POST` when the job ends (see *Webhooks*). |
| `options` | no | Conversion options as JSON, e.g. `{"quality": 80, "max_size": 1920}` (see `GET /api/options/{src}/{dst}`). Unknown options, or options that do not apply to the conversion: `400`. |
| `subtitles` | no | SRT, VTT or ASS file (10 MB at most) to add to a video: as a track, or burned in with the `burn_subtitles` option. Only for conversions to a video (same format too, e.g. `mp4` → `mp4`); otherwise `400`. |

With an archive (`zip`, `7z`, `rar`, `tar`, `tar.gz`…) and a `target` that is not an archive (one of `batch` in `/api/formats`) the job is a **batch conversion**: the result is a ZIP with every file converted, in the same folders, and the note says how many files were converted, copied, skipped or failed. Options do not apply to batch conversions.
| `staged` | instead of `file` | Id returned by `POST /api/fetch`: converts the file downloaded from an address. It can be used once. |

Returns `201` with the job status (see below). Errors:

| Code | When |
|---|---|
| `400` | Conversion not supported, or empty file |
| `413` | File larger than `MAX_UPLOAD_GB` |
| `429` | Limit of the API key reached (concurrent jobs or MB per day) |
| `503` | Too many jobs in memory (`MAX_QUEUE`): try again shortly |

Errors always have the form `{"detail": "message"}`, meant to be shown to the user. Messages are in Italian by default; with `Accept-Language: en` (or any language other than Italian) errors, job steps and notes come in English, and the response has `Content-Language`. Without the header nothing changes, so existing clients keep working.

## `GET /api/jobs/{id}`

```json
{
  "id": "4f6c0e1d2b9a4c8e9f0a1b2c3d4e5f60",
  "filename": "report.docx",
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

| Field | Meaning |
|---|---|
| `state` | `queued`, `running`, `done`, `error` |
| `position` | Only when `queued`: position in the queue, starting from 1 |
| `progress` | From 0 to 1 when the program reports progress (FFmpeg, Calibre, PDF → SVG), otherwise `null` |
| `step` | Current step, with the step number when there is more than one |
| `error` | When `error`: the reason, suitable for showing to the user |
| `out_name`, `size` | When `done`: name of the resulting file and size in bytes |
| `preview` | When `done`: kind of preview (`image`, `audio`, `video`, `text`), if the result has one |
| `options` | The conversion options received, already checked |

Returns `404` if the job does not exist: never created, already deleted, expired, or the server was restarted.

## `GET /api/jobs/{id}/download`

Returns the file with the right name (`Content-Disposition`), accented characters included. Returns `409` if the job has not finished yet.

The result's name is the original file's name with the new extension: `Final report.docx` → `Final report.pdf`. If the result contains several files, for example the pages of a PDF converted to images, you get a ZIP.

## `GET /api/jobs/{id}/preview`

Preview of the result, of the kind given by the job's `preview` field: `image` (the image if browsers can show it, otherwise a PNG; for PDFs and documents the first page; for a ZIP of pages the first one), `audio` and `video` (the file itself, or a 30-second clip as MP3 or 480p MP4 for formats browsers cannot play), `text` (the first 64 KB, or the file list of an archive; HTML and SVG are never served as a page). Generated previews stay in the job folder. `404` if the format has no preview, `409` if the job has not finished. Permission: `jobs`.

## `POST /api/jobs/zip`

Form fields: `ids`, the job ids separated by commas (at most 200), optionally `lang` (`en` or `it`, for the ZIP name) and optionally `paths`, a JSON object `{"<id>": "folder/sub"}` that puts the results in their folders (absolute paths, `..` and hidden folders are removed). Returns one ZIP (`converted.zip`, or `convertiti.zip` in Italian) with the results of the finished jobs; jobs that are not ready or no longer exist are skipped, and two results with the same name become `photo.jpg` and `photo (2).jpg`. `404` if none is ready. Permission: `jobs`. The web page uses it for *Download all*.

## `DELETE /api/jobs/{id}`

Deletes the job and its files immediately. If it is still running, it is stopped. Returns `{"ok": true}`.

## Webhooks

With `callback_url` in `POST /api/jobs` or `POST /api/pdf/{tool}`, the server calls that address when the job ends, so the client does not need to poll:

- `POST` with `Content-Type: application/json`; the body is the job status, the same as `GET /api/jobs/{id}`, in the language of the request that created the job.
- `X-Converter-Event: job.done` or `job.error`; with `WEBHOOK_SECRET`, `X-Converter-Signature: sha256=<HMAC-SHA256 of the body>`.
- Three attempts (at once, after 5 and after 30 seconds), 10 seconds of timeout each, redirects not followed; a `4xx` answer stops the attempts.
- The job status shows the outcome in `webhook`: `pending`, `ok` or the last error.
- `WEBHOOK_HOSTS` limits the hosts that can be called; without it any address the server can reach is allowed, so keep API keys for trusted clients.

Checking the signature in Python:

```python
import hashlib, hmac
expected = "sha256=" + hmac.new(SECRET.encode(), request_body, hashlib.sha256).hexdigest()
assert hmac.compare_digest(expected, headers["X-Converter-Signature"])
```

## `GET /metrics`

Prometheus metrics since the service started; no key needed (`METRICS=false` turns it off). `uconv_jobs_finished_total{kind,state}` (kind = `convert` or a PDF tool), `uconv_job_duration_seconds_total{kind}`, `uconv_jobs{state}` (queued, running, kept), `uconv_upload_bytes_total`, `uconv_webhooks_total{result}`, `uconv_rejected_total{reason}` (API key limits), `uconv_info{version}`. File names and job ids are never exposed.

```yaml
scrape_configs:
  - job_name: universal-converter
    static_configs:
      - targets: ["converter:8080"]
```

## `GET /api/pdf`

The available PDF tools with their options (name, type, default, choices), in the format used by the web page. A tool whose program is missing (for example `ocrmypdf` outside the container) is not listed.

## `POST /api/pdf/{tool}`

Starts a PDF tool: `merge`, `split`, `extract`, `remove`, `rotate`, `compress`, `ocr`, `redact`, `sign`, `compare`, `organize`, `resize`, `nup`, `stamp`, `annotate`, `fill`, `protect`, `unlock`, `metadata`, `repair`, `images`, `scan`, `extract_images`, `xournal` or `pdfa`. A `multipart/form-data` request with:

| Field | Tools | Description |
|---|---|---|
| `files` | all | One PDF; for `merge` from 2 to 50, repeating the field in the desired order; for `compare` two, the old version first; for `images` and `scan` from 1 to 200. `merge` and `images` accept PDFs and images, `scan` only images |
| `pages` | `split`, `extract`, `remove`, `rotate` | Page ranges, e.g. `1-3, 5, 8-`; required for `extract` and `remove` |
| `angle` | `rotate` | `90` (default), `180` or `270`, clockwise |
| `level` | `compress` | `low`, `medium` (default) or `high` |
| `lang` | `ocr` | Tesseract languages joined by `+` (default `ita+eng`); the image includes `ita`, `eng` and `osd` |
| `force` | `ocr` | `true` to redo OCR on pages that already have text (by default they are left untouched) |
| `terms` | `redact` | Words or phrases to remove, one per line |
| `email`, `phone`, `iban`, `cf`, `card` | `redact` | `true` to remove that kind of data (`cf` = Italian tax code) |
| `regex` | `redact` | Regular expression, up to 500 characters |
| `areas` | `redact` | Areas to remove, as JSON: `[{"page": 1, "box": [x0, y0, x1, y1]}]`. Pages start at 1 (`0` = last); coordinates are fractions of the page from 0 to 1, from the top left |
| `clean_metadata` | `redact` | `true` (default) also removes author, title and other metadata |
| `image` | `sign` | Image of the signature, up to 20 MB; required |
| `area` | `sign` | Position, one area in the same format as `areas` |
| `dpi` | `compare` | Precision, from 36 to 200 (default 72) |
| `bookmarks` | `merge` | `true` (default) adds one bookmark per file |
| `every` | `split` | Pages per file, when `pages` is empty (default 1) |
| `gray` | `compress` | `true` for greyscale |
| `deskew` | `ocr` | `true` to straighten crooked pages |
| `order` | `organize` | Pages in the final order, e.g. `3, 1-2, 4r90`; required |
| `password` | `protect`, `unlock` | Password; required for `protect` |
| `values` | `fill` | Field values, as JSON: `{"name": "Mario", "agree": true}`; the names come from `POST /api/pdf/fields` |
| `marks` | `annotate` | Annotations, as JSON: `page` and `type` (`highlight`, `rect`, `text` with `box`; `note`, `arrow`, `ink` with `points`), plus `color` and `text`. Coordinates as in `areas` |
| `flatten` | `annotate`, `fill` | `true` to make annotations or fields part of the page |
| others | all | The options of `resize`, `nup`, `stamp`, `metadata`, `images`, `scan`, `xournal` and `pdfa` are listed, with values and choices, by `GET /api/pdf` |
| `meta` | all | Free text returned in the status |
| `callback_url` | all | Webhook called when the job ends (see *Webhooks*) |

It returns `201` with the job status, which also has `tool`, `files` and, when useful, `note` (for example "size reduced by 63%"). From then on use `/api/jobs/{id}` and `/api/jobs/{id}/download` as for conversions. Errors: `400` for wrong options, non-PDF files or the wrong number of files, `404` for an unknown tool, `413` and `503` as above. Pages that do not exist (`9-12` in a 10-page PDF) make the job end with `error`.

```bash
curl -s -F files=@a.pdf -F files=@b.pdf http://localhost:8080/api/pdf/merge
curl -s -F files=@report.pdf -F pages="2-4" http://localhost:8080/api/pdf/extract
curl -s -F files=@scan.pdf -F lang=ita+eng http://localhost:8080/api/pdf/ocr
curl -s -F files=@contract.pdf -F terms="Mario Rossi" -F iban=true http://localhost:8080/api/pdf/redact
curl -s -F files=@contract.pdf -F image=@signature.png http://localhost:8080/api/pdf/sign
curl -s -F files=@old.pdf -F files=@new.pdf http://localhost:8080/api/pdf/compare
curl -s -F files=@report.pdf -F order="3, 1-2" http://localhost:8080/api/pdf/organize
curl -s -F files=@draft.pdf -F numbers=true -F watermark=DRAFT http://localhost:8080/api/pdf/stamp
```

Tools with `"sensitive": true` in `GET /api/pdf` (`redact`, `sign`, `protect`, `unlock` and `fill`) have `"once": true` in the job status: the first download deletes the job, and later calls return `404`.

## `POST /api/pdf/chain` and `GET /api/pdf/chains`

Several tools one after the other in a single job (see [Chains of tools](#chains-of-tools)). Besides `files` (1 to 50) it takes **one** of these fields:

- `chain`: id or name of a saved chain, from `GET /api/pdf/chains`;
- `steps`: the steps in JSON, 1 to 12. Each step has `tool` and `options`, with the same names and values as `POST /api/pdf/{tool}`. The last one can be a conversion: `{"tool": "convert", "target": "docx"}`.

```bash
curl -s -F files=@scan.pdf -F chain="Compress and number" http://localhost:8080/api/pdf/chain
curl -s -F files=@report.docx -F 'steps=[{"tool": "stamp", "options": {"watermark": "DRAFT"}}, {"tool": "compress", "options": {"level": "high"}}]' \
  http://localhost:8080/api/pdf/chain
```

A wrong step is rejected at once with `400`, before the job is created. If one of the steps is private (`redact`, `protect`, `unlock`), the whole job is private (`"once": true`). The passwords of saved chains are never returned: `•••` takes their place.

## `POST /api/pdf/info`, `POST /api/pdf/thumbs` and `POST /api/pdf/fields`

They answer at once, without a job and without waiting in the queue; the file is deleted as soon as the answer is ready. Both take the PDF in the `file` field.

- `info`: pages, protection, page size, metadata and number of form fields.
- `thumbs`: JPEG thumbnails. Fields: `first` (first page, default 1), `count` (default 50, up to 1000), `width` in pixels (default 160, from 40 to 2000).
- `fields`: the fields of a form, with name, type, page, value and choices.

## Complete example with curl

```bash
id=$(curl -s -F file=@report.docx -F target=pdf http://localhost:8080/api/jobs | jq -r .id)

while [ "$(curl -s http://localhost:8080/api/jobs/$id | jq -r .state)" != "done" ]; do sleep 1; done

curl -OJ http://localhost:8080/api/jobs/$id/download
curl -X DELETE http://localhost:8080/api/jobs/$id
```

## Example in Python

```python
import time
import requests

API = "http://localhost:8080"

with open("photo.heic", "rb") as fh:
    job = requests.post(f"{API}/api/jobs", files={"file": fh}, data={"target": "jpg"}).json()

while (st := requests.get(f"{API}/api/jobs/{job['id']}").json())["state"] in ("queued", "running"):
    time.sleep(1)

if st["state"] == "error":
    raise SystemExit(st["error"])

with open(st["out_name"], "wb") as out:
    out.write(requests.get(f"{API}/api/jobs/{job['id']}/download").content)
requests.delete(f"{API}/api/jobs/{job['id']}")
```

# How it works

## The conversion graph

Each conversion program is described by **edges** "extension → extension". For example, LibreOffice has a DOCX → PDF edge, Pandoc an MD → DOCX edge, Python a JSON → CSV edge.

At startup, for each source format the server uses **Dijkstra's algorithm** to compute the cheapest path to every other format, with at most **3 steps**. So, without writing every combination by hand:

- Markdown → PDF becomes Pandoc (MD → DOCX) + LibreOffice (DOCX → PDF);
- CorelDRAW → PNG becomes LibreOffice (CDR → PDF) + Poppler (PDF → PNG);
- YAML → Excel becomes Python (YAML → CSV) + LibreOffice (CSV → XLSX).

Each edge has a **cost**, 1 by default. Some cost more, so that better alternatives are preferred when they exist: Calibre (1.2) and Pandoc from DOCX/ODT/EPUB (1.5).

Two special properties:

- **source only** (`source_only`): the edge can only be the first step. PDF → Word with pdf2docx works well on a real PDF, but would make no sense after a DOCX → PDF. The same applies to PDF → PowerPoint, Markdown → PowerPoint and WOFF → TTF/OTF.
- **final** (`final_only`): the edge produces several files (the pages of a PDF as images or SVGs), so nothing can come after it.

## Sensible combinations

Technically you could turn an Excel sheet into an MP3 (Excel → PDF → image → video…), but nobody needs that. A set of rules removes such combinations from the menus:

- audio only to audio; video only to video, audio and GIF;
- subtitles and fonts only to the same category;
- data (JSON, YAML, TOML) only to data and spreadsheets, and vice versa;
- archives only to archives;
- images to images or PDF (plus GIF/APNG → video);
- spreadsheets to documents only as PDF, HTML, TXT or Markdown;
- presentations to documents only as PDF;
- drawings to images, drawings or PDF;
- presentations can be created from a document only if it is written in a markup language (Markdown, reStructuredText, Org, HTML, Textile).

## Jobs

1. **Upload.** The file is written to `/work/jobs/<id>/` in 4 MB chunks, checking the maximum size. The name is stripped of paths and non-printable characters.
2. **Queue.** The job waits until one of the `MAX_PARALLEL` slots is free.
3. **Steps.** Each step works in its own folder (`step1`, `step2`…). The output of one step becomes the input of the next, with the correct extension. An empty file counts as an error.
4. **End.** The uploaded file is deleted immediately; the result stays available for `RETAIN_HOURS` hours.
5. **Cleanup.** Every 10 minutes the server deletes jobs that finished more than `RETAIN_HOURS` hours ago.
6. **Restart.** Every job keeps its state in `job.json`. With `KEEP_JOBS=true` (the default), at start-up finished jobs come back until they expire and queued or interrupted ones start again from the uploaded files; expired jobs or jobs without a state are deleted. A job interrupted by a shutdown is not marked as failed.

## Running the programs

- Programs are started **without a shell**, with separate arguments: a file name can never become a command.
- Each program has a **timeout**: 10 minutes for LibreOffice, 30 for pdf2docx and Calibre, 4 hours for FFmpeg. When it expires, the program is terminated together with all its child processes.
- Each file written by a program is limited to `MAX_OUTPUT_GB`.
- On error, the user sees the last lines of the program's output.
- LibreOffice uses a separate profile for each job, so several conversions can run in parallel. If it hangs at startup, which rarely happens, it is retried once with a clean profile.

## Quality and speed choices

- **Video**: to MP4, MOV, M4V, TS and FLV, if the codecs are already H.264 (or HEVC where the container allows it) with AAC or MP3 audio, the streams are **copied without re-encoding**. To MKV, copying is always tried first. Only when that is not possible is the video re-encoded: H.264 CRF 21 with AAC, VP9 for WEBM, Theora for OGV, WMV2, MPEG-2.
- **Images**: quality 90 for JPG, WEBP, HEIC and AVIF. Automatic rotation from EXIF data. White background instead of transparency for JPG and BMP. ICO icons contain every size from 16 to 256 px.
- **CSV**: the separator (comma, semicolon or tab) is detected automatically.
- **Text from DOCX/ODT**: Pandoc is used instead of LibreOffice, because of a known issue (see [Known issues](#known-issues)).
- **Data → CSV**: an object with a single list (`{"people": [...]}`) becomes a table with one row per item. Columns are the union of the keys; nested values become JSON text in the cell.
- **Fonts**: from WOFF/WOFF2 you go back to the right format based on the font's outlines, TrueType → TTF and PostScript/CFF → OTF. If you pick the wrong one, the error explains why.

# Nextcloud integration

The `nextcloud-app/` app (id `universal_converter`, Nextcloud 30-36) adds a **Converti in…** ("Convert to…") submenu to every file's menu, listing the formats possible for that file, and a **PDF tools** submenu to the menu of PDFs: merge, compress, make searchable (OCR), number the pages, rotate, protect with a password, remove the password, remove hidden data, PDF/A, repair, and the [chains](#chains-of-tools) saved on the server. It also works on several selected files: in that case it shows only the formats common to all of them.

## Installation

1. Copy the `nextcloud-app` folder to `custom_apps/universal_converter` in your Nextcloud installation, owned by the web server user (usually `www-data`, UID 33):

   ```bash
   cp -r nextcloud-app /var/www/html/custom_apps/universal_converter
   chown -R www-data:www-data /var/www/html/custom_apps/universal_converter
   ```

2. Enable it and set the converter's address. It must be reachable **from the Nextcloud server**, not from the browser:

   ```bash
   occ app:enable universal_converter
   occ config:app:set universal_converter converter_url --value=http://192.0.2.10:8080
   ```

   With Docker, run `occ` like this: `docker exec -u 33 <nextcloud-container> php occ ...`.

3. If the converter requires a key, create one on the `/admin` page with the `formats`, `convert` and `jobs` permissions and give it to the app:

   ```bash
   occ config:app:set universal_converter converter_api_key --value=uconv_...
   ```

Until `converter_url` is set, the app shows no menu entry. Private addresses (192.168.x.x, 10.x.x.x…) are allowed: the app explicitly authorises them in Nextcloud's HTTP client.

## How it works

1. The user chooses **Converti in ▸ PDF**. The browser calls the app, which sends the file to the converter.
2. The browser polls the status every 1.5-5 seconds and shows a notification with queue, step and percentage.
3. When the converter is done, the result is saved **next to the original**, with a free name: `report.pdf`, then `report (2).pdf`… If the folder is read-only (for example a share), the file goes to the user's root folder and the notification says so.
4. The new file appears immediately in the open folder.

Whoever gets there first does the saving: the browser or a **Nextcloud background job**. So the file arrives even if the user closes the page. Nextcloud's cron must be active (Settings → Administration → Basic settings → Background jobs → Cron).

The PDF tools work the same way, one job per selected file; **Merge** sends them all together, in the order of the selection. Passwords are typed in a dialog of the page and are not stored.

The list of formats is requested from the converter and cached for one hour (5 minutes for the PDF tools and the chains); if the converter does not answer, the app retries after one minute. After adding formats to the server, clear the cache or wait an hour to see them.

## Upgrading from the old `convertitore` app

Up to version 1.0.1 the app id was `convertitore`; from 1.1.0 it is `universal_converter`, the id used on the App Store. Nextcloud treats it as a different app, so replace it and copy its settings:

```bash
url=$(occ config:app:get convertitore converter_url); key=$(occ config:app:get convertitore converter_api_key)
occ app:disable convertitore && occ app:remove convertitore   # or delete custom_apps/convertitore
cp -r nextcloud-app /var/www/html/custom_apps/universal_converter   # owned by www-data
occ app:enable universal_converter
occ config:app:set universal_converter converter_url --value="$url"
occ config:app:set universal_converter converter_api_key --value="$key"
```

## Common problems

| Symptom | Likely cause |
|---|---|
| No "Converti in" entry | `converter_url` is not set, or the converter is not reachable from Nextcloud. Check the Nextcloud log for `Convertitore non raggiungibile` ("converter unreachable"). |
| The entry is missing only for some files | The format is not supported, or the file is not readable by the user. |
| "Conversione sconosciuta o scaduta" ("unknown or expired conversion") | More than 48 hours have passed, or the Nextcloud cache was cleared. |
| "Il convertitore ha perso il lavoro" ("the converter lost the job") | The converter was restarted during the conversion: try again. |

# Automatic PDFs for Nextcloud

`pdf-watcher/pdf_watcher.py` automatically creates a PDF next to every `.xopp` (Xournal++), `.doc`, `.docx`, `.odt`, `.rtf`, `.ppt`, `.pptx` and `.odp` file of Nextcloud users, named `file.extension.pdf` (for example `Notes.xopp` → `Notes.xopp.pdf`). It is handy for reading notes on a phone or sharing them with people who do not have the right programs.

It is independent of the server: it runs from cron, as root, on the machine that holds the Nextcloud data, and it uses Docker.

## How it works

On every run the script:

1. checks that the conversion Docker image exists and, if not, builds it from the `Dockerfile` in its folder;
2. walks through the users' files in `<data>/<user>/files`, skipping hidden files and folders;
3. converts every new or modified file that has been **unchanged for at least 5 minutes** (so it does not create a PDF at every save);
4. checks the result: it must have at least one page, and for Xournal++ the same number of pages as the original;
5. copies the PDF next to the original with the right owner, going through a temporary `.part` file that Nextcloud ignores;
6. asks Nextcloud to register the new file (`occ files:scan`);
7. after 3 failed attempts on the same file, sends an alert if Telegram is configured.

Guarantees:

- **it never deletes anything**;
- **it never overwrites a PDF it did not create**: if it finds a PDF with that name made by someone else, or modified afterwards, it leaves it alone;
- if the original file changes during the conversion, it gives up and tries again next time;
- every conversion runs in a container **without network**, read-only, unprivileged, with limits on memory (4 GB), CPU (4), processes (512) and time (10 minutes); it sees only the user's folder, and that one read-only too;
- only one run at a time (`.lock` file); a `PAUSE` file in the state folder suspends everything.

## Options

| Option | Key in `config.json` | Default | Description |
|---|---|---|---|
| `--data` | `data` | — (required) | Nextcloud `data` folder |
| `--base` | — | script folder | Where to keep state, logs, lock and `config.json` |
| `--image` | `image` | `pdf-watcher:1` | Docker image name |
| `--nextcloud-container` | `nextcloud_container` | — | Name of the Nextcloud container, wildcards allowed (e.g. `nextcloud-app-*`). Without it, PDFs are created but not registered in Nextcloud. |
| `--telegram-config` | `telegram_config` | — | JSON file with `bot_token` and `allowed_chat_ids` for alerts |
| `--uid` | `uid` | `33` | User that owns the Nextcloud files |
| `--settle` | `settle` | `300` | Seconds without changes before converting |
| `--no-scan` | `no_scan` | `false` | Do not ask Nextcloud to register the PDFs |
| `--no-notify` | `no_notify` | `false` | No alerts |

Settings are read in this order, and the last one wins: defaults, `config.json` in the state folder, command line.

## Installation

```bash
mkdir -p /opt/pdf-watcher
cp pdf-watcher/pdf_watcher.py pdf-watcher/Dockerfile /opt/pdf-watcher/
cat > /opt/pdf-watcher/config.json <<'EOF'
{
  "data": "/srv/nextcloud/data",
  "nextcloud_container": "nextcloud"
}
EOF
python3 /opt/pdf-watcher/pdf_watcher.py      # first run: builds the image
```

Then in root's crontab:

```
*/5 * * * * python3 /opt/pdf-watcher/pdf_watcher.py
```

## State files

| File | Contents |
|---|---|
| `state.json` | For each file: signature (date and size), outcome, attempts, signature of the PDF created |
| `logs/convert.log` | Conversion log; beyond 5 MB it is rotated to `convert.log.1` |
| `tmp/` | Temporary conversion folders |
| `.lock` | Prevents two runs at the same time |
| `PAUSE` | If present, the script does nothing |

To have a file converted again, delete its entry from `state.json`, or modify the file.

# Moving from Plico

Since 3.0 the converter includes everything [Plico](https://github.com/EmaLau/plico) did: PDF tools, chains, magic folder and Nextcloud menu. One service instead of two.

1. **Copy the data.** Put Plico's `apikeys.json` and `chains.json` (in its `/work/data` folder) in the converter's `/work/data/plico` folder, then restart. Keys and chains are imported once and the files become `*.imported`; the keys and chains you already had do not change. Make a copy of both folders first.
2. **Update the addresses.** Scripts keep working after changing only the server address: the old paths (`/api/merge`, `/api/compress`, `/api/chain`…) still answer at once with the file, with the `plico_…` keys and the permissions they had. Every answer has the header `Deprecation: true`: these addresses **will be removed in 4.0**. The new ones need a new key (see [`POST /api/pdf/{tool}`](#post-apipdftool)).
3. **Magic folder.** Set the `NEXTCLOUD_*` variables as in Plico, and `NEXTCLOUD_MAGIC_DIR` to the folder you already used. Turn it off in Plico before turning it on here, otherwise both work on the same files.
4. **Nextcloud.** Update the `universal_converter` app to 1.2 and disable `strumentipdf`: the *PDF tools* menu is the same.

What changes:

- A PDF with huge pages becomes an image of at most 100 megapixels per page (50 in Plico, with `MAX_PAGE_MPX`); the job note says so.
- Plico's `MAX_UPLOAD_MB` and `MAX_OUTPUT_MB` limits are `MAX_UPLOAD_GB` and `MAX_OUTPUT_GB` here.
- Gone: `hf_size` (size of header and footer), `creator` and `producer` in the metadata, the `X-Repair-Method` header, and the `/api/converter-result` address, which only linked the two services.

# Security and privacy

- **Everything stays local.** Files are processed on the server and never sent to external services. The container does not need the Internet to work.
- **Automatic deletion.** The uploaded file is deleted as soon as the conversion ends; the result after `RETAIN_HOURS` hours, or immediately with `DELETE`. With `KEEP_JOBS=true` a restart does not delete the jobs (they stay only until they expire); with `KEEP_JOBS=false` it deletes them all.
- **API keys.** With the *Key required for the API* switch on, scripts need a [key](#api-keys). The web page, however, stays open to anyone who reaches the port: anyone who opens it gets a session, so keys are for keeping track of scripts and revoking them, not for protecting the service.
- **No login for the web page.** Anyone who can reach the port can convert files and, if they know a job's identifier (128 random bits), download its result. That is why:
  - by default the service listens only on `127.0.0.1`;
  - to use it from other devices, open it only on a trusted network (home, a VPN such as Tailscale or WireGuard), or put it behind a reverse proxy with authentication (Authelia, Authentik, basic auth…);
  - **do not expose it directly to the Internet.**
- **Security headers.** Pages have a strict Content-Security-Policy, cannot be embedded in other sites (`X-Frame-Options: DENY`), and state-changing requests sent from other sites' pages are rejected (`403`).
- **Unprivileged user.** The service runs as a regular user inside the container, not as root.
- **Untrusted files.** Uploaded files are opened by complex programs (LibreOffice, FFmpeg, ImageMagick…), which may have vulnerabilities. Container isolation, the unprivileged user, and the time, size and resource limits reduce the risk. Update the image regularly (`docker compose build --pull`).
- **Archives.** Extraction uses libarchive, which rejects absolute paths and paths containing `../`; batch conversions ignore symbolic links and handle at most 2,000 files.
- **Web pages.** The images of an article are downloaded with the same checks as `POST /api/fetch` (no local network, connection pinned to the checked IP, count and size limits); the page's scripts, styles and event handlers are removed.
- **Transcription.** Audio goes only to the service set in `WHISPER_URL`, chosen by the administrator; without that variable nothing leaves the server.
- **Pandoc.** External resources (images embedded in documents) are looked up only in the job's folder, and Pandoc cannot reach the network: remote images in an uploaded Markdown or HTML file are not downloaded (the alt text stays), so a file cannot make the server call local network addresses.
- **Email and diagrams.** External images in emails are not loaded; scripts, forms and styles with external resources are removed. Graphviz runs with `GV_FILE_PATH` limited to the job folder, so a graph cannot include files from the server.
- **Memory.** Converters written in Python have a memory limit (`TOOL_MEMORY_GB`), besides the time limit and the maximum file size.

# Maintenance

## Self-test

`selftest.py` generates sample files (Markdown, DOCX, EPUB, CSV, PNG, JPG, PDF, EPS, SVG, MP4, AVI, WAV, SRT, JSON, YAML, TOML, TTF, ZIP, TAR.GZ…), converts them through the API, then checks the results:

```bash
docker compose exec converter python3 /app/selftest.py                 # representative sample (~85 conversions)
docker compose exec converter python3 /app/selftest.py --all           # every target for the sample files (~330)
docker compose exec converter python3 /app/selftest.py --url http://other-server:8080
```

It exits with code 1 if at least one conversion fails, so it can be used in a monitoring script. Jobs are sent in batches of 50, so as not to exceed `MAX_QUEUE`.

## Disabling conversions

If a conversion does not work (for example a codec is missing on a certain architecture), you can remove it from the menus:

- with `DISABLED_CONVERSIONS=heic>avif,pdf>epub` in `.env`;
- or with `selftest.py --write-disabled`, which saves the failed conversions to `/work/disabled.json`.

After a restart the server recomputes the paths without those edges: if there is another route, the conversion stays available through it.

## Updating

```bash
docker compose pull && docker compose up -d          # ready-made image: the latest release

git pull                                             # or, building it yourself:
docker compose up -d --build                         # code only: a few seconds
docker compose build --pull && docker compose up -d  # programs and Debian security updates too
```

## Logs

```bash
docker compose logs -f converter
```

The server does not log individual requests (`--no-access-log`), so that file names do not end up in the logs.

# Development

## Code structure

```
server/
  converter/
    __init__.py     version
    app.py          API and web page (FastAPI); create_app() builds the application
    config.py       Settings: configuration read from environment variables
    formats.py      extensions, synonyms, categories, file name sanitising
    graph.py        Edge, Graph, is_sensible rules, default_graph() with every edge
    jobs.py         Job and JobManager: upload, queue, running the steps, cleanup
    runner.py       run(): runs programs with timeout and size limit
    tools.py        the converters, one per program
    pageimages.py   PDF -> Word/PowerPoint with pages as images ("identical" layout)
    pdftables.py    tables in a PDF to CSV, XLSX or JSON (PyMuPDF)
    emailconv.py    EML and MSG email to readable HTML, or their attachments in a ZIP
    webpage.py      web page -> clean article with embedded images
    transcribe.py   transcription with an OpenAI-compatible Whisper service
    pdftools.py     PDF tools (merge, split, rotate, compress, OCR...) and their options
    chains.py       chains of tools, saved or written on the spot
    magic.py        magic folder in Nextcloud (WebDAV)
    plico.py        Plico's old API addresses and the import of its data
    pdfops.py       the PDF operations written in Python, information and thumbnails, run in a separate process with a memory limit
    entrypoint.sh   prepares the working folders and starts the server
    static/         web page (a single HTML file, no external dependencies)
  docs/             this documentation (the Italian file becomes /docs at build time)
  tests/            pytest tests
  selftest.py       self-test with real conversions
  Dockerfile
  pyproject.toml
nextcloud-app/      Nextcloud app (PHP + JavaScript, no build step)
pdf-watcher/        automatic PDFs for Nextcloud
docker-compose.yml
.env.example
```

## Adding a converter

1. In `server/converter/tools.py`, write a function with this signature:

   ```python
   async def my_program(job, inp: Path, out_ext: str, wd: Path) -> Path:
       out = wd / f"out.{out_ext}"
       await run(["my-program", str(inp), "-o", str(out)], timeout=600)
       return out
   ```

   `inp` is the input file, with the right extension; `wd` is an empty folder for the result; `job.progress` (from 0 to 1) and `job.step` update the progress shown to the user. To report a readable error: `raise ConvError("message")`.

2. In `default_graph()` (`server/converter/graph.py`), add the edges:

   ```python
   g.add("ext1 ext2", "dest1 dest2", tools.my_program, "My program")
   ```

   with the `cost=`, `source_only=True` or `final_only=True` options if needed.

3. If there are new extensions, add them to a category in `formats.py` (and any synonyms to `ALIASES`). If the combination might show up where it makes no sense, update `is_sensible()`.

4. If a new program is needed, add it to the `Dockerfile`.

5. Add a sample file and its targets to `selftest.py`, then run the tests and the self-test.

Multi-step paths, the web page menus and the Nextcloud menus update themselves.

## Tests

```bash
cd server
python3 -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/python -m pytest
```

The tests do not need the conversion programs. They cover:

- extension recognition and name sanitising;
- reading the settings;
- path selection and combination rules;
- data conversions;
- the complete API (upload, two-step conversion, download, errors, limits, deletion, cleanup), with fake converters;
- page ranges, PDF tool options, the PDF API and API key permissions; when `qpdf`, Poppler, Ghostscript and OCRmyPDF are installed, also the real PDF tools (otherwise those tests are skipped).

- the **web page in a real browser** (`tests/test_ui.py`, with Playwright: `pip install -e ".[test,ui]"` and `python -m playwright install chromium`; locally you can use Chrome with `UI_BROWSER_CHANNEL=chrome`): cards, files and folders, menus, options, conversion, *Download all*, English, no console errors;
- **transcription with a real Whisper** (`tests/test_whisper_live.py`), only when `WHISPER_TEST_URL` is set.

GitHub Actions runs the tests on every push and pull request (`.github/workflows/tests.yml`), with the PDF programs, libarchive, FFmpeg and Graphviz installed; two separate jobs test the page in Chromium and a real transcription with speaches and the `tiny` model. For real conversions there is `selftest.py` inside the container; the release workflow (`.github/workflows/docker.yml`) runs it on the new image before publishing it.

# Known issues

| Issue | Adopted solution |
|---|---|
| LibreOffice 25.2 enters an infinite loop when exporting a document with a **table** to **TXT**, and keeps writing a temporary file (more than 2.7 GB in two minutes). | DOCX/ODT → TXT goes through Pandoc; other text formats go through DOCX. On top of that, `MAX_OUTPUT_GB` stops any program that writes huge files. |
| Rarely, LibreOffice hangs at startup. | After 10 minutes the process is terminated and the conversion retried with a clean profile. |
| pdf2docx works well on "real" PDFs (with selectable text), poorly on scans. | Since 2.6 scans go through **OCR** by themselves before the conversion (`AUTO_OCR`). |
| Chrome sends `Origin: null` when a page with `Referrer-Policy: no-referrer` submits a form, and up to 2.5 *Download all* was refused as a cross-site request (`403`). | The server accepts requests the browser marks `Sec-Fetch-Site: same-origin` (2.6). |
| **Slides** saved as PDF (PowerPoint, Keynote, Beamer…) become Word files with text spilling out of its boxes, cut titles and extra pages: pdf2docx rebuilds each slide with fixed-size boxes, and a slightly wider font is enough to move everything. | The converter recognises slides (the program that created the PDF, 4:3, 16:9 or 16:10 pages) and says so in the result note. To edit them, **PDF → PowerPoint** works better; for a Word file identical to the original there is *Layout: identical*. |
| JPEG XL is not supported by Debian 13's ImageMagick. | The format does not appear among the available ones. |
| Video → GIF: only the first 60 seconds. | Deliberate choice, to avoid GIFs of hundreds of MB. |
| Debian's `pandoc` package does not allow `--sandbox` for DOCX, ODT and EPUB. | Pandoc runs without sandbox, but with `--resource-path` limited to the job's folder. |

# FAQ

**Can I convert several files at once?**
Yes: on the web page you select several files and choose the format for each one, or for all of them together. Conversions are queued and `MAX_PARALLEL` run at a time.

**How long do files stay on the server?**
The uploaded file is deleted as soon as the conversion ends; the result after `RETAIN_HOURS` hours (6 by default), or immediately with `DELETE` or by restarting the service.

**Why is the image so big?**
Almost all of its size comes from the conversion programs: LibreOffice (~500 MB), Calibre with Qt WebEngine (~600 MB), Pandoc (~200 MB), the scientific Python libraries, the fonts. The base distribution is about 75 MB, so switching it, for example to Alpine, would make almost no difference.

**Why doesn't a format appear among the targets?**
Either no program can do that conversion in at most 3 steps, or the combination was excluded because it makes no sense (see [Sensible combinations](#sensible-combinations)), or it is disabled with `DISABLED_CONVERSIONS`.

**Does it work without the Internet?**
Yes. The Internet is only needed to build the image.
