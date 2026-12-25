# Universal Converter: pagina web e API sulla porta 8080.
#   docker build -t universal-converter server/
#   docker run -p 8080:8080 universal-converter
#   docker build --build-arg EDITION=pdf -t universal-converter:pdf server/     (solo strumenti PDF, senza LibreOffice, Calibre e video)
# UID/GID dell'utente che esegue il servizio (proprietario di /work): --build-arg UID=... GID=...
# Documentazione: dal Markdown alle pagine /docs, in italiano e in inglese (Pandoc serve solo qui all'immagine "solo PDF")
FROM debian:trixie-slim AS docs
RUN apt-get update && apt-get install -y --no-install-recommends pandoc && rm -rf /var/lib/apt/lists/*
COPY docs /docs
RUN pandoc /docs/documentazione.md --standalone --section-divs --toc --toc-depth=2 \
      --template /docs/template.html -H /docs/style.html -V lang=it -V it=1 \
      -V crumb=Documentazione -V "cta=Apri il convertitore →" -V toctitle=Indice -V "top=torna su ↑" \
      -V "subtitle=Installazione, configurazione, API, funzionamento interno, Nextcloud e sviluppo." \
      -o /docs-it.html \
    && pandoc /docs/documentation.md --standalone --section-divs --toc --toc-depth=2 \
      --template /docs/template.html -H /docs/style.html -V lang=en -V en=1 \
      -V crumb=Documentation -V "cta=Open the converter →" -V toctitle=Contents -V "top=back to top ↑" \
      -V "subtitle=Installation, configuration, API, internals, Nextcloud and development." \
      -o /docs-en.html

FROM debian:trixie-slim

# Due versioni di PyMuPDF: pdf2docx vuole la 2.x; gli strumenti PDF (pdfops.py) la 1.26.5 in /opt/pdfops, perche' con la
# 2.2 le parole che restano dopo un oscuramento si spostano. Prima di cambiarle: selftest.py e confronto delle pagine.
LABEL org.opencontainers.image.title="Universal Converter" \
      org.opencontainers.image.description="Self-hosted file converter and PDF tools: ~200 formats, JSON API, Nextcloud app" \
      org.opencontainers.image.source="https://github.com/EmaLau/universal-converter" \
      org.opencontainers.image.licenses="AGPL-3.0-only"

# Pillow da pip: Debian trixie (11.1.0) non ha ancora le correzioni della 13.0.0, alcune critiche (JPEG, TIFF).
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
# full = tutto; pdf = solo gli strumenti PDF e le conversioni da e verso PDF che non chiedono altri programmi
ARG EDITION=full
RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 python3-pip python3-fastapi python3-uvicorn python3-img2pdf \
      poppler-utils ghostscript qpdf ocrmypdf tesseract-ocr tesseract-ocr-ita tesseract-ocr-eng tesseract-ocr-osd pngquant unpaper \
      libarchive-tools fonts-liberation fonts-dejavu-core fontconfig ca-certificates tini \
    && if [ "$EDITION" = full ]; then apt-get install -y --no-install-recommends \
      libreoffice-nogui libreoffice-writer-nogui libreoffice-calc-nogui libreoffice-impress-nogui libreoffice-draw-nogui \
      ffmpeg imagemagick libheif-examples libheif-plugin-libde265 libheif-plugin-x265 libheif-plugin-aomenc libheif-plugin-dav1d \
      libraw-bin librsvg2-bin pandoc calibre 7zip xournalpp xvfb xauth graphviz \
      fonts-crosextra-carlito fonts-crosextra-caladea fonts-noto-core \
      fonts-urw-base35 fonts-adf-gillius fonts-ebgaramond fonts-open-sans; fi \
    && pip3 install --no-cache-dir --break-system-packages pymupdf==2.2 opencv-python-headless==5.1.0.95 pdf2docx==0.5.8 python-pptx==1.0.2 readability-lxml==0.9 extract-msg==0.58.2 python-multipart==0.0.37 pillow==13.0.0 pi-heif==1.4.0 \
    && pip3 install --no-cache-dir --no-deps --target /opt/pdfops pymupdf==1.26.5 \
    && rm -rf /var/lib/apt/lists/* /root/.cache

ARG UID=1000
ARG GID=1000
RUN groupadd -g "$GID" converter 2>/dev/null || true \
    && useradd -u "$UID" -g "$GID" -M -d /work/home -s /usr/sbin/nologin converter 2>/dev/null || true \
    && mkdir -p /work && chown "$UID:$GID" /work

# caratteri liberi al posto di Gill Sans, Century Gothic, Garamond, Segoe UI... (vedi fonts.conf)
COPY fonts.conf /etc/fonts/conf.d/60-universal-converter.conf
# Profilo iniziale di LibreOffice: ogni lavoro ne usa una copia, invece di crearne uno da zero
RUN if [ "$EDITION" = full ]; then cd /tmp && echo x > x.txt \
    && HOME=/tmp/h soffice -env:UserInstallation=file:///app/lo-profile --headless --norestore --convert-to pdf x.txt \
    && test -s x.pdf && rm -rf /tmp/x.* /tmp/h && chmod -R a+rX /app/lo-profile; fi
COPY converter /app/converter
COPY selftest.py fuzz.py /app/
COPY --from=docs /docs-it.html /docs-en.html /app/converter/static/

ENV EDITION=${EDITION} PDFOPS_PATH=/opt/pdfops WORK_DIR=/work HOME=/work/home TMPDIR=/work/tmp FONTS_DIR=/work/fonts QT_QPA_PLATFORM=offscreen QTWEBENGINE_CHROMIUM_FLAGS=--no-sandbox
USER ${UID}:${GID}
WORKDIR /app
VOLUME /work
EXPOSE 8080
HEALTHCHECK --interval=60s --timeout=10s --start-period=30s --retries=3 \
  CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=5)"
ENTRYPOINT ["/usr/bin/tini", "--", "/app/converter/entrypoint.sh"]
CMD ["python3", "-m", "uvicorn", "--factory", "converter.app:create_app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]
