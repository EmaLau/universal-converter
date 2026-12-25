"""Messaggi per l'utente in italiano o in inglese.

Il codice scrive i messaggi in italiano. Se la richiesta preferisce un'altra lingua (Accept-Language), errori,
passaggi e note dei lavori vengono tradotti in inglese con questa tabella. Senza Accept-Language la risposta
resta in italiano, come nelle versioni precedenti (compatibilita' con i client esistenti, es. l'app Nextcloud).
"""
from __future__ import annotations

import re

# nomi che compaiono dentro altri messaggi (titoli degli strumenti PDF, etichette delle opzioni)
TERMS = {
    "Unisci PDF": "Merge PDF", "Dividi PDF": "Split PDF", "Estrai pagine": "Extract pages",
    "Togli pagine": "Remove pages", "Ruota PDF": "Rotate PDF", "Comprimi PDF": "Compress PDF", "OCR PDF": "OCR PDF",
    "Oscura PDF": "Redact PDF", "Firma PDF": "Sign PDF", "Confronta PDF": "Compare PDFs",
    "Riordina pagine": "Reorder pages",
    "Proteggi PDF": "Protect PDF",
    "Sblocca PDF": "Unlock PDF",
    "Metadati PDF": "PDF metadata",
    "Numeri e filigrana": "Numbers and watermark",
    "Annota PDF": "Annotate PDF",
    "Compila moduli": "Fill in forms",
    "Formato e margini": "Size and margins",
    "Più pagine per foglio": "Several pages per sheet",
    "Immagini in PDF": "Images to PDF",
    "Scanner": "Scanner",
    "Estrai le immagini": "Extract images",
    "PDF in Xournal++": "PDF to Xournal++",
    "PDF/A": "PDF/A",
    "Ripara PDF": "Repair PDF",
    "Più operazioni in fila": "Several steps in a row",
    "Comprimi e numera": "Compress and number", "Archivio (OCR + PDF/A)": "Archive (OCR + PDF/A)",
    "Pulisci prima di condividere": "Clean before sharing",
    "Password per aprirlo": "Password to open it",
    "Password": "Password",
    "Annotazioni": "Annotations",
    "Campi del modulo": "Form fields",
    "Parole o frasi, una per riga": "Words or phrases, one per line", "Espressione regolare": "Regular expression",
    "Immagine della firma (PNG o JPG)": "Signature image (PNG or JPG)", "Precisione (DPI)": "Precision (DPI)",
    "Pagine": "Pages", "Intervalli (vuoto = una pagina per file)": "Ranges (empty = one page per file)",
    "Pagine (vuoto = tutte)": "Pages (empty = all)", "Rotazione": "Rotation", "Compressione": "Compression",
    "Lingue": "Languages",
    "Qualità (1-100)": "Quality (1-100)", "Lato lungo massimo (pixel)": "Longest side (pixels)",
    "Inizio (es. 0:30)": "Start (e.g. 0:30)", "Fine (es. 1:45)": "End (e.g. 1:45)",
    "Pagine (es. 2 oppure 3-5)": "Pages (e.g. 2 or 3-5)", "Impaginazione": "Layout", "Sottotitoli da aggiungere (SRT, VTT, ASS)": "Subtitles to add (SRT, VTT, ASS)",
    "Sottotitoli impressi nel video (sempre visibili)": "Subtitles burned into the video (always visible)", "Lingua del parlato": "Spoken language",
}

_EN: list[tuple[str, str]] = [
    # richieste
    (r"Richiesta inviata da un altro sito", "Request sent from another site"),
    (r"Serve una chiave API nell'intestazione 'apikey'", "An API key is required in the 'apikey' header"),
    (r"Chiave API non valida", "Invalid API key"),
    (r"La chiave non ha il permesso '(.*)'", r"The key does not have the '\1' permission"),
    (r"Documentazione non generata: vedi docs/documentazione\.md", "Documentation not built: see docs/documentation.md"),
    (r"Conversione non supportata", "Conversion not supported"),
    (r"Strumento PDF sconosciuto: (.*)", r"Unknown PDF tool: \1"),
    (r"Non ancora pronto", "Not ready yet"),
    (r"Nessun risultato pronto da scaricare", "No finished result to download"),
    (r"La chiave ha gia' (\d+) lavori in corso: riprova quando finiscono", r"The key already has \1 jobs in progress: try again when they finish"),
    (r"Limite giornaliero della chiave superato", "Daily limit of the key exceeded"),
    (r"Limite non valido: (.*)", r"Invalid limit: \1"),
    (r"Metriche disattivate \(METRICS=false\)", "Metrics disabled (METRICS=false)"),
    (r"callback_url troppo lungo", "callback_url is too long"),
    (r"callback_url deve essere un indirizzo http o https", "callback_url must be an http or https address"),
    (r"callback_url: host non ammesso \((.*)\)", r"callback_url: host not allowed (\1)"),
    (r"Non so convertire \.(.*) in \.(.*)", r"Cannot convert .\1 to .\2"),
    (r"Troppi lavori in corso: riprova tra poco", "Too many jobs in progress: try again shortly"),
    (r"File vuoto: (.*)", r"Empty file: \1"),
    (r"File vuoto", "Empty file"),
    (r"File troppo grande", "File too large"),
    (r"Lavoro non trovato \(scaduto o server riavviato\)", "Job not found (expired or server restarted)"),
    (r"(.+): carica un file alla volta", r"\1: upload one file at a time"),
    (r"(.+): servono da (\d+) a (\d+) file", r"\1: \2 to \3 files are needed"),
    (r"(.+) accetta solo PDF: (.*)", r"\1 accepts only PDFs: \2"),
    (r"(.+) accetta solo immagini: (.*)", r"\1 accepts only images: \2"),
    (r"(.+) accetta PDF e immagini: (.*)", r"\1 accepts PDFs and images: \2"),
    (r"ordine delle pagine non valido: '(.*)' \(esempio: 3, 1-2, 4r90\)", r"invalid page order: '\1' (example: 3, 1-2, 4r90)"),
    (r"troppe pagine: al massimo (\d+)", r"too many pages: at most \1"),
    (r"annotazioni non valide: vedi la documentazione dell'API", "invalid annotations: see the API documentation"),
    (r"troppe annotazioni: (\d+) \(al massimo (\d+)\)", r"too many annotations: \1 (at most \2)"),
    (r'valori dei campi non validi: serve \{"nome": "valore"\}', 'invalid field values: {"name": "value"} is needed'),
    (r"scrivi almeno un dato da cambiare o scegli di toglierli", "enter at least one value to change, or choose to remove them"),
    (r"scegli che cosa aggiungere: numeri di pagina, filigrana, intestazione o piè di pagina",
     "choose what to add: page numbers, watermark, header or footer"),
    (r"immagine non leggibile: (.*)", r"unreadable image: \1"),
    (r"immagine della filigrana non leggibile", "unreadable watermark image"),
    (r"password sbagliata", "wrong password"),
    (r"immagine troppo grande", "image too large"),
    (r"i margini sono troppo grandi per la pagina (\d+)", r"the margins are too large for page \1"),
    (r"nel PDF non ci sono campi con questi nomi", "the PDF has no fields with these names"),
    (r"nel PDF non ci sono immagini da estrarre", "the PDF has no images to extract"),
    (r"non sono riuscito a riparare il PDF: e' troppo danneggiato", "the PDF could not be repaired: it is too damaged"),
    (r"il PDF ha solo (\d+) pagine: non c'e' niente da dividere", r"the PDF has only \1 pages: there is nothing to split"),
    (r"convertito in scala di grigi", "converted to greyscale"),
    (r"1 campo compilato", "1 field filled in"), (r"(\d+) campi compilati", r"\1 fields filled in"),
    (r"1 foglio", "1 sheet"), (r"(\d+) fogli", r"\1 sheets"),
    (r"(\d+) di (\d+) raddrizzate", r"\1 of \2 straightened"),
    (r"1 immagine", "1 image"), (r"(\d+) immagini", r"\1 images"),
    (r"1 pagina molto grande: risoluzione ridotta", "1 very large page: lower resolution"),
    (r"(\d+) pagine molto grandi: risoluzione ridotta", r"\1 very large pages: lower resolution"),
    # opzioni degli strumenti PDF
    (r"intervallo di pagine non valido: '(.*)' \(esempio: 1-3, 5, 8-\)", r"invalid page range: '\1' (example: 1-3, 5, 8-)"),
    (r"intervallo di pagine non valido: '(.*)'", r"invalid page range: '\1'"),
    (r"il PDF ha (\d+) pagine: '(.*)' va oltre", r"the PDF has \1 pages: '\2' goes beyond"),
    (r"indica almeno una pagina \(esempio: 1-3, 5\)", "give at least one page (example: 1-3, 5)"),
    (r"indica le pagine \((.*)\)", r"give the pages (\1)"),
    (r"valore non valido per '(.*)': (.*)", r"invalid value for '\1': \2"),
    (r"lingue non valide: usa i codici di Tesseract, per esempio ita\+eng",
     "invalid languages: use Tesseract codes, for example ita+eng"),
    (r"scrivi che cosa oscurare o disegna le zone", "write what to redact or draw the areas"),
    (r"espressione regolare non valida", "invalid regular expression"),
    (r"zone non valide: serve (.*) con valori tra 0 e 1", r"invalid areas: \1 is needed, with values between 0 and 1"),
    (r"troppe zone: (\d+) \(al massimo (\d+)\)", r"too many areas: \1 (at most \2)"),
    (r"testo troppo lungo per '(.*)'", r"text too long for '\1'"),
    (r"manca '(.*)'", r"'\1' is missing"),
    (r"File vuoto o troppo grande: (\S+) \(al massimo (\d+) MB\)", r"Empty or too large file: \1 (\2 MB at most)"),
    (r"immagine della firma non leggibile", "the signature image cannot be read"),
    (r"il PDF e' protetto da password: togli prima la password", "the PDF is password-protected: remove the password first"),
    (r"Funzione non disponibile su questo server", "Function not available on this server"),
    # conversioni
    (r"tempo scaduto dopo (\d+) minuti \((.*)\)", r"timed out after \1 minutes (\2)"),
    (r"(.+) ha superato la dimensione massima di un file \((.*) GB\)", r"\1 exceeded the maximum file size (\2 GB)"),
    (r"(.+) ha restituito (-?\d+): (.*)", r"\1 returned \2: \3"),
    (r"il convertitore non ha prodotto nessun file", "the converter produced no file"),
    (r"conversione (.*) -> (.*) non supportata", r"conversion \1 -> \2 not supported"),
    (r"(.+) ha prodotto un file vuoto", r"\1 produced an empty file"),
    (r"(.+): risultato vuoto", r"\1: empty result"),
    (r"il PDF ha una sola pagina: non c'e' niente da dividere", "the PDF has only one page: there is nothing to split"),
    (r"non puoi togliere tutte le pagine", "you cannot remove every page"),
    (r"LibreOffice non ha prodotto il file \(formato non riconosciuto o file danneggiato\)",
     "LibreOffice did not produce the file (unrecognised format or damaged file)"),
    (r"nessuna pagina nel PDF", "no pages in the PDF"),
    (r"ffmpeg non riuscito", "ffmpeg failed"),
    (r"formato di dati sconosciuto: (.*)", r"unknown data format: \1"),
    (r"non so scrivere (.*)", r"cannot write \1"),
    (r"file (.+) non valido: (.*)", r"invalid \1 file: \2"),
    (r"errore interno: (.*)", r"internal error: \1"),
    (r"annullato", "cancelled"),
    (r"il PDF ha (\d+) pagine: non c'è la pagina (\d+)", r"the PDF has \1 pages: there is no page \2"),
    # opzioni di conversione (options.py)
    (r"options troppo lungo", "options is too long"),
    (r"options deve essere un oggetto JSON", "options must be a JSON object"),
    (r"opzione sconosciuta: (.*)", r"unknown option: \1"),
    (r"opzione non disponibile per questa conversione: (.*)", r"option not available for this conversion: \1"),
    (r"la fine deve venire dopo l'inizio", "the end must come after the start"),
    # anteprime e indirizzi (preview.py, fetch.py)
    (r"Anteprima non disponibile per questo formato", "No preview for this format"),
    (r"Anteprima non disponibile per questo file", "No preview for this file"),
    (r"Anteprime disattivate \(PREVIEWS=false\)", "Previews disabled (PREVIEWS=false)"),
    (r"Manca il file", "The file is missing"),
    (r"File non trovato", "File not found"),
    (r"File scaricato non trovato \(scaduto o server riavviato\)", "Downloaded file not found (expired or server restarted)"),
    (r"Importazione da indirizzo disattivata \(URL_IMPORT=false\)", "Import from an address disabled (URL_IMPORT=false)"),
    (r"Indirizzo mancante", "The address is missing"),
    (r"Indirizzo troppo lungo", "The address is too long"),
    (r"Serve un indirizzo http o https", "An http or https address is needed"),
    (r"Indirizzi con nome utente e password non ammessi", "Addresses with a user name and password are not allowed"),
    (r"Indirizzo non ammesso", "Address not allowed"),
    (r"Indirizzo della rete locale non ammesso \(URL_ALLOW_PRIVATE\)", "Local network addresses are not allowed (URL_ALLOW_PRIVATE)"),
    (r"Host sconosciuto: (.*)", r"Unknown host: \1"),
    (r"Il sito ha risposto (\d+) senza indirizzo", r"The site answered \1 without an address"),
    (r"Il sito ha risposto (\d+)", r"The site answered \1"),
    (r"Certificato del sito non valido", "Invalid site certificate"),
    (r"Download non riuscito: (.*)", r"Download failed: \1"),
    (r"Troppi redirect", "Too many redirects"),
    # note sul risultato
    (r"ATTENZIONE: niente da oscurare trovato, il PDF contiene ancora tutto \(se è una scansione, prima usa OCR PDF "
     r"o disegna le zone\)",
     "WARNING: nothing to redact was found, the PDF still contains everything (if it is a scan, run OCR PDF first or "
     "draw the areas)"),
    (r"1 punto oscurato", "1 place redacted"), (r"(\d+) punti oscurati", r"\1 places redacted"),
    (r"firma a pagina (\d+)", r"signature on page \1"), (r"i due PDF sono uguali", "the two PDFs are the same"),
    (r"1 pagina diversa", "1 different page"), (r"(\d+) pagine diverse", r"\1 different pages"),
    (r"il PDF era gia' compresso: hai ricevuto l'originale", "the PDF was already compressed: you got the original"),
    (r"dimensione ridotta del (\d+)%", r"size reduced by \1%"),
    (r"nessuna tabella trovata nel PDF \(se è una scansione, prima usa OCR PDF\)",
     "no tables found in the PDF (if it is a scan, run OCR PDF first)"),
    (r"1 tabella trovata", "1 table found"),
    (r"alcune colonne avevano lo stesso nome o nessuno: sono state rinominate",
     "some columns had the same name or none: they were renamed"),
    (r"PDF danneggiato o non leggibile", "damaged or unreadable PDF"),
    (r"era una scansione: testo riconosciuto con l'OCR", "it was a scan: text recognised with OCR"),
    (r"OCR della scansione \((.*)\)", r"OCR of the scan (\1)"),
    (r"il PDF ha (\d+) pagine, il Word se ne impagina (\d+): prova Impaginazione «Identica»",
     r"the PDF has \1 pages, the Word file lays out on \2: try Layout “Identical”"),
    (r"(\d+) fogli, un CSV per foglio", r"\1 sheets, one CSV per sheet"),
    (r"il video non ha sottotitoli testuali; per trascrivere il parlato serve il servizio Whisper \(WHISPER_URL\)",
     "the video has no text subtitles; transcribing the speech needs the Whisper service (WHISPER_URL)"),
    (r"sottotitoli presi dal video(.*)", r"subtitles taken from the video\1"),
    (r"sottotitoli impressi nel video: il formato (\S+) non ha tracce di sottotitoli",
     r"subtitles burned into the video: the \1 format has no subtitle tracks"),
    (r"email danneggiata o non leggibile", "damaged or unreadable email"),
    (r"nessun allegato nell'email", "no attachments in the email"),
    (r"I sottotitoli si possono aggiungere solo a un video", "Subtitles can only be added to a video"),
    (r"Sottotitoli non riconosciuti: \.(\S+) \(servono SRT, VTT o ASS\)",
     r"Unrecognised subtitles: .\1 (SRT, VTT or ASS needed)"),
    (r"Manca il file dei sottotitoli", "The subtitle file is missing"),
    (r"File dei sottotitoli vuoto o troppo grande \(al massimo 10 MB\)", "Subtitle file empty or too large (10 MB at most)"),
    (r"'(\w+)' va mandato come file, non dentro options", r"'\1' must be sent as a file, not inside options"),
    (r"(\S+) ha superato la memoria massima \(([\d.]+) GB\)", r"\1 exceeded the maximum memory (\2 GB)"),
    (r"nessuna traccia audio da trascrivere", "no audio track to transcribe"),
    (r"Estrazione dell'archivio", "Extracting the archive"),
    (r"Creazione dello ZIP", "Creating the ZIP"),
    (r"troppi file nell'archivio: (\d+) \(al massimo (\d+)\)", r"too many files in the archive: \1 (at most \2)"),
    (r"nessun file dell'archivio si puo' convertire in \.(\S+)(.*)", r"no file in the archive can be converted to .\1\2"),
    (r"Conversione in blocco", "Batch conversion"), (r"Convertiti", "Converted"),
    (r"Copiati \(gia' nel formato\)", "Copied (already in the format)"),
    (r"Saltati \(formato non convertibile\)", "Skipped (format cannot be converted)"), (r"Non riusciti", "Failed"),
    (r"convertiti", "converted"), (r"copiati", "copied"), (r"saltati", "skipped"), (r"non riusciti", "failed"),
    (r"Whisper: trascrizione \(parte (\d+)/(\d+)\)", r"Whisper: transcription (part \1/\2)"),
    (r"Whisper: trascrizione", "Whisper: transcription"),
    (r"il servizio Whisper si e' interrotto durante la trascrizione \(forse memoria insufficiente\)",
     "the Whisper service stopped during the transcription (possibly out of memory)"),
    (r"impossibile dividere l'audio in pezzi", "could not split the audio into parts"),
    (r"Whisper non ha riconosciuto parole", "Whisper did not recognise any words"),
    (r"servizio Whisper non raggiungibile \((.*)\)", r"Whisper service unreachable (\1)"),
    (r"il servizio Whisper ha risposto (\d+): (.*)", r"the Whisper service answered \1: \2"),
    (r"(\d+) tabelle trovate", r"\1 tables found"),
    (r"sembra una presentazione: per modificarla conviene PowerPoint \(PPTX\); per un Word identico all'originale "
     r"scegli Impaginazione «Identica»",
     "this looks like a presentation: to edit it, PowerPoint (PPTX) works better; for a Word file identical to the "
     "original choose Layout “Identical”"),
    # passaggi
    (r"(.+) \(nuovo tentativo\)", r"\1 (retry)"),
    # catene, cartella magica, vecchi indirizzi di Plico
    (r"(\d+/\d+) · (.+)", r"\1 · \2"),
    (r'catena non valida: serve \[\{"tool": "compress", "options": \{\}\}, \.\.\.\]', 'invalid chain: [{"tool": "compress", "options": {}}, ...] is needed'),
    (r"troppi passaggi: al massimo (\d+)", r"too many steps: at most \1"),
    (r"la conversione puo' essere solo l'ultimo passaggio", "a conversion can only be the last step"),
    (r"operazione non disponibile nelle catene: (.*)", r"this step is not available in chains: \1"),
    (r"Dai un nome alla catena", "Give the chain a name"),
    (r"Esiste gia' una catena con questo nome", "There is already a chain with this name"),
    (r"Catena inesistente", "Chain does not exist"),
    (r"operazione sconosciuta: (.*)", r"unknown operation: \1"),
    (r"opzioni non valide per '(.*)'", r"invalid options for '\1'"),
    (r"numero non valido: (.*)", r"invalid number: \1"),
    (r"elenco delle zone non valido", "invalid list of areas"),
    (r"elenco delle annotazioni non valido", "invalid list of annotations"),
    (r"elenco delle pagine non valido", "invalid list of pages"),
    (r"elenco dei valori non valido", "invalid list of values"),
    (r"elenco dei passaggi non valido", "invalid list of steps"),
    (r"riquadro della firma non valido", "invalid signature box"),
    (r"la rotazione deve essere di 90, 180 o 270 gradi", "the rotation must be 90, 180 or 270 degrees"),
    (r"Formato immagine sconosciuto", "Unknown image format"),
    # area admin
    (r"Area admin disattivata: imposta CONVERTER_ADMIN_PASSWORD", "Admin area disabled: set CONVERTER_ADMIN_PASSWORD"),
    (r"Accedi con la password admin", "Log in with the admin password"),
    (r"Nessuna password admin impostata", "No admin password is set"),
    (r"Richiesta non valida", "Invalid request"),
    (r"Password sbagliata", "Wrong password"),
    (r"Troppi tentativi: riprova tra qualche minuto", "Too many attempts: try again in a few minutes"),
    (r"Dai un nome alla chiave", "Give the key a name"),
    (r"Permessi sconosciuti: (.*)", r"Unknown permissions: \1"),
    (r"Chiave inesistente", "Key does not exist"),
    (r"Imposta prima una password \(CONVERTER_ADMIN_PASSWORD o file admin-password\)",
     "Set a password first (CONVERTER_ADMIN_PASSWORD or the admin-password file)"),
]
_TABLE = [(re.compile(f"^{it}$", re.S), en) for it, en in _EN]


# suffissi dei file prodotti dagli strumenti PDF (pdftools.py)
SUFFIXES = {"-unito": "-merged", "-diviso": "-split", "-estratto": "-extracted", "-senza-pagine": "-without-pages",
            "-ruotato": "-rotated", "-compresso": "-compressed", "-oscurato": "-redacted", "-firmato": "-signed",
            "-confronto": "-comparison", "-riordinato": "-reordered", "-protetto": "-protected", "-sbloccato": "-unlocked",
            "-metadati": "-metadata", "-numerato": "-numbered", "-filigrana": "-watermark", "-annotato": "-annotated",
            "-compilato": "-filled", "-pagine": "-pages", "-fogli": "-sheets", "-immagini": "-images",
            "-scansione": "-scan", "-riparato": "-repaired", "-elaborato": "-processed"}


def filename(name: str, lang: str) -> str:
    """'relazione-compresso.pdf' -> 'relazione-compressed.pdf' in inglese."""
    if lang == "it":
        return name
    if name == "risultati.zip":
        return "results.zip"
    stem, dot, ext = name.rpartition(".")
    for it, en in SUFFIXES.items():
        if dot and stem.endswith(it):
            return f"{stem[:-len(it)]}{en}.{ext}"
    return name


def pick(accept_language: str | None) -> str:
    """'it' senza intestazione o se la lingua preferita e' l'italiano, altrimenti 'en'."""
    first = (accept_language or "").split(",")[0].strip().lower()
    return "it" if not first or first == "*" or first.startswith("it") else "en"


def t(msg, lang: str):
    """Traduce un messaggio (anche i nomi che contiene); se non e' nella tabella lo restituisce com'e'."""
    if lang == "it" or not isinstance(msg, str) or not msg:
        return msg
    if msg in TERMS:
        return TERMS[msg]
    if "; " in msg and not any(rx.match(msg) for rx, _ in _TABLE):  # piu' note insieme: una alla volta
        return "; ".join(t(part, lang) for part in msg.split("; "))
    for rx, en in _TABLE:
        m = rx.match(msg)
        if m:
            out = en
            for i, g in enumerate(m.groups(), 1):
                out = out.replace(f"\\{i}", TERMS.get(g, g))
            return out
    return msg
