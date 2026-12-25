# Universal Converter

<p align="center"><img src="docs/cover.svg" width="400" alt=""></p>

🇬🇧 **English** · 🇮🇹 [Italiano](README.it.md)

**A self-hosted file converter, in the spirit of iLovePDF.** Documents, spreadsheets, presentations, images, audio, video, subtitles, ebooks, data, fonts and archives: about **200 formats** and more than **3,000 combinations**, plus **PDF tools** (merge, split, compress, rotate, OCR), all on your own server. Files never leave your network and are deleted automatically after a few hours.

[![Tests](https://github.com/EmaLau/universal-converter/actions/workflows/tests.yml/badge.svg)](https://github.com/EmaLau/universal-converter/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/EmaLau/universal-converter)](https://github.com/EmaLau/universal-converter/releases)
[![Docker image](https://img.shields.io/badge/ghcr.io-universal--converter-2496ED?logo=docker&logoColor=white)](https://github.com/EmaLau/universal-converter/pkgs/container/universal-converter)
![Python](https://img.shields.io/badge/python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Nextcloud](https://img.shields.io/badge/Nextcloud-30--36-0082C9?logo=nextcloud&logoColor=white)
![License](https://img.shields.io/badge/license-AGPL--3.0-blue)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshot-home-dark.png">
    <img src="docs/screenshot-home.png" width="900" alt="Universal Converter home page: ready-made tools and PDF tools">
  </picture>
</p>

| Several files at once | PDF tools | Nextcloud: right click → Convert to… |
|---|---|---|
| ![Four files converted to PDF, WEBP and XLSX](docs/screenshot-convert.png) | ![Merge PDF with the order arrows](docs/screenshot-pdf-merge.png) | ![The Convert to submenu in Nextcloud Files](docs/screenshot-nextcloud.png) |

| Chains of tools | Nextcloud: right click → PDF tools |
|---|---|
| ![OCR, compress and convert in one go](docs/screenshot-chain.png) | ![The PDF tools submenu in Nextcloud Files](docs/screenshot-nextcloud-pdf.png) |

## Features

- **Web page** with ready-made tools ("Word to PDF", "HEIC to JPG", "JSON to Excel"…), drag and drop, and batch conversion of several files at once.
- **Options and presets**: image quality and size, metadata removal, video resolution and quality, audio bitrate, trimming, PDF pages and DPI; built-in presets ("Photos for the web", "Video for WhatsApp"…) and your own.
- **Preview before downloading** (images, first page of documents, audio and video, text), **recent conversions**, **paste** from the clipboard, conversion **from a web address**, and an **installable app** with the system Share menu.
- **Beyond plain formats**: PDF slides to editable **PowerPoint**, PDF to Word *identical to the original*, **PDF tables** to Excel/CSV, **web pages** as clean articles with their images (PDF, Word, Markdown), **audio and video transcription** to text or subtitles with an optional local Whisper service, and **batch conversion** of whole archives and folders.
- **Better results by themselves**: automatic OCR of scans, free substitutes for commercial fonts (Gill Sans, Century Gothic, Garamond…) plus a folder for your own, a page-count check after PDF → Word, subtitles extracted from or added to videos, one CSV per sheet, email (EML, MSG) to PDF, Graphviz diagrams.
- **PDF tools**: merge several PDFs in the chosen order, split by page or range, extract or remove pages, rotate, compress, and **OCR** scans to make them searchable (Tesseract, Italian and English included); **redact** words, personal data and areas for real, add your **signature**, **compare** two versions; plus page order, passwords, numbers and watermark, annotations, forms, scanner, PDF/A and repair: **25 tools** in all.
- **Chains of tools**: OCR, page numbers and compression in one go; save them with a name and use them from the web page, the API and Nextcloud. With the **magic folder**, files put in a Nextcloud folder are processed by themselves.
- **Chained conversions**: when no single program can do a conversion, the server finds the shortest path. Markdown → PDF becomes Pandoc + LibreOffice, JSON → Excel becomes JSON → CSV → XLSX.
- **Fast where possible**: videos with compatible codecs are copied without re-encoding, in a few seconds.
- **JSON API** for scripts and other applications, with **API keys** (per-function permissions, revocable, managed on the `/admin` page) and interactive docs at `/apidocs`.
- **Nextcloud app** (optional): right-click a file → **Convert to… ▸ format**, or a PDF → **PDF tools ▸ …** (merge, compress, OCR, password, your chains), and the result appears next to the original.
- **Automatic PDFs** (optional) next to Xournal++ notes and Office documents in Nextcloud.
- **Integrations**: webhooks when a job ends (signed with HMAC), limits per API key (concurrent jobs, MB per day), Prometheus metrics at `/metrics`, and the old API addresses of [Plico](https://github.com/EmaLau/plico), the PDF project that is now part of this one ([how to move](server/docs/documentation.md#moving-from-plico)).
- **Robust**: a queue with a limit on concurrent conversions, timeouts, a size limit on generated files, automatic cleanup, and a malformed-file test that runs on every image.

| Category | Some formats |
|---|---|
| Documents | PDF, DOCX, ODT, RTF, Markdown, HTML, LaTeX, AsciiDoc, Typst, Pages, Xournal++ |
| Spreadsheets and presentations | XLSX, ODS, CSV, Numbers, PPTX, ODP, Keynote |
| Images and drawings | JPG, PNG, WEBP, HEIC, AVIF, SVG, EPS, PSD, camera RAW, CorelDRAW, Visio |
| Audio and video | MP3, FLAC, WAV, OPUS, MP4, MKV, MOV, WEBM, GIF |
| Other | subtitles (SRT, VTT, ASS), ebooks (EPUB, MOBI, AZW3, CBR), data (JSON, YAML, TOML), fonts (TTF, OTF, WOFF2), archives (ZIP, 7Z, RAR, TAR.ZST, ISO) |

> The web interface is in **English and Italian**: it follows the browser language and has an IT / EN switch in the header. API errors are in English when the request sends `Accept-Language: en`.

## Quick start

You need Docker with Docker Compose.

```bash
git clone https://github.com/EmaLau/universal-converter.git
cd universal-converter
docker compose pull      # ready-made image from ghcr.io (linux/amd64 and linux/arm64)
docker compose up -d
```

Open <http://localhost:8080>. The built-in documentation, in English and Italian, is at <http://localhost:8080/docs> (also [here](server/docs/documentation.md)).

To build the image yourself instead (other architectures, or a different user ID with `CONVERTER_UID`/`CONVERTER_GID`), run `docker compose up -d --build`. The first build downloads LibreOffice, FFmpeg, Calibre and the other programs, so it takes a few minutes.

**Only need the PDF tools?** The `pdf` tag is less than half the size (no LibreOffice, Calibre and FFmpeg): `CONVERTER_TAG=pdf docker compose up -d`.

Without cloning, a single command is enough: `docker run -d -p 127.0.0.1:8080:8080 -v converter-work:/work ghcr.io/emalau/universal-converter:latest`.

To check that every conversion works:

```bash
docker compose exec converter python3 /app/selftest.py
```

> **Security note.** The web page has no login (API keys only cover scripts) and by default listens only on `127.0.0.1`. Open it to the network only if the network is trusted (home, VPN), or put it behind a reverse proxy with authentication. Do not expose it directly to the Internet.

## Configuration

Copy `.env.example` to `.env` and change what you need. The main options:

| Variable | Default | Description |
|---|---|---|
| `CONVERTER_BIND` / `CONVERTER_PORT` | `127.0.0.1` / `8080` | Where to publish the service (`0.0.0.0` for the whole network) |
| `MAX_PARALLEL` | `2` | Concurrent conversions |
| `RETAIN_HOURS` | `6` | Hours after which results are deleted |
| `MAX_UPLOAD_GB` | `20` | Maximum size of an uploaded file |
| `MAX_OUTPUT_GB` | `50` | Maximum size of each file created during a conversion |
| `DISABLED_CONVERSIONS` | empty | Conversions to hide, e.g. `heic>avif,pdf>epub` |

The full list is in [`.env.example`](.env.example) and in the [documentation](server/docs/documentation.md#configuration).

## API at a glance

```bash
# upload a file and choose the target format
id=$(curl -s -F file=@report.docx -F target=pdf http://localhost:8080/api/jobs | jq -r .id)

# check the status: queued, running, done or error
curl -s http://localhost:8080/api/jobs/$id

# download the result
curl -OJ http://localhost:8080/api/jobs/$id/download
```

PDF tools work the same way, with one or more files and the tool's options:

```bash
# merge in this order, then compress
curl -s -F files=@a.pdf -F files=@b.pdf http://localhost:8080/api/pdf/merge
curl -s -F files=@scan.pdf -F lang=ita+eng http://localhost:8080/api/pdf/ocr
curl -s -F files=@big.pdf -F level=high http://localhost:8080/api/pdf/compress
```

Tools: `merge`, `split`, `extract`, `remove`, `rotate`, `compress`, `ocr`, `redact`, `sign`, `organize`, `stamp` and more (list and options at `GET /api/pdf`).

Other endpoints: `GET /api/formats` (supported formats), `GET /api/plan/{from}/{to}` (planned steps), `DELETE /api/jobs/{id}` (delete now), `GET /healthz`. Details are in the [API documentation](server/docs/documentation.md#api) and, on every instance, at `/apidocs`.

**API keys.** Set `CONVERTER_ADMIN_PASSWORD` and open `/admin` to create keys with a name and permissions (`formats`, `convert`, `jobs`). Scripts send them in the `apikey` header (`curl -H "apikey: uconv_..." ...`); the web page needs none. A switch on `/admin` makes the key required for the API. See [API keys](server/docs/documentation.md#api-keys).

## Nextcloud

```bash
cp -r nextcloud-app /path/to/nextcloud/custom_apps/universal_converter
occ app:enable universal_converter
occ config:app:set universal_converter converter_url --value=http://converter-address:8080
```

The address must be reachable from the Nextcloud server. Installation and behaviour are explained in the [documentation](server/docs/documentation.md#nextcloud-integration), together with the [automatic PDFs](server/docs/documentation.md#automatic-pdfs-for-nextcloud).

## Project layout

```
server/            web service (FastAPI) and Dockerfile
  converter/       code: API, job queue, conversion graph, converters
  docs/            full documentation (the Italian file becomes the /docs page)
  tests/           pytest tests (run on every push by GitHub Actions)
  selftest.py      real test of every conversion
nextcloud-app/     Nextcloud app "Converti in" (Convert to)
pdf-watcher/       automatic PDFs for Nextcloud
```

## Development

```bash
cd server
python3 -m venv .venv && .venv/bin/pip install -e ".[test]"
.venv/bin/python -m pytest
```

Adding a format takes one function in `tools.py` and one line in `graph.py`: menus, chained paths and the Nextcloud app update themselves. The step-by-step guide is in the [Development](server/docs/documentation.md#development) section.

## Contributing

Bug reports, ideas and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). Changes between versions are in [CHANGELOG.md](CHANGELOG.md), planned features in [ROADMAP.md](ROADMAP.md).

## Documentation

The [full documentation](server/docs/documentation.md) covers installation, configuration, usage, the API, internals, Nextcloud, security, maintenance, known issues and FAQ. An Italian version ([`documentazione.md`](server/docs/documentazione.md)) is also served by every instance at `/docs`.

## License

[GNU Affero General Public License v3.0](LICENSE). You are free to use, modify and redistribute the project. If you modify it and offer it as a network service, you must also make the source code of your changes available.
