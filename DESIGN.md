# Design notes

How the web page (`server/converter/static/index.html`) looks, and why. Decided on 2026-12-20, when the "Banco"
layout was picked among three prototypes. Read this before changing the page; ask before changing a rule.

1. **Warm paper base, one teal accent.** Background `#fffdf7` (`#121212` in dark), ink `#161616`. The accent
   `#0a7c79` is only for the main action, the app icon, the selected language and links. Everything else is paper
   and ink.
   *Why:* each of the author's projects has its own accent colour; teal is the converter's.
2. **File types keep the same colours everywhere.** PDF coral, documents blue, spreadsheets green, slides yellow,
   images lilac, audio and video sand. The tool blocks use the same colours, so the colour tells what kind of file
   a tool works on.
3. **The page is a workbench.** Upload box first (text on the left, buttons on the right), then the recent jobs, then
   every tool at once in coloured blocks. No category filters to click through, and no card grid with icons.
   *Why:* the previous design looked like a generic product page.
4. **Colour never carries a state alone.** Ready, error and unsupported have an icon and words as well.
5. **Light, dark and increased contrast** all work: colours go through `light-dark()`, and with
   `prefers-contrast: more` links switch to a darker shade. Controls are at least 44 px high on phones.
6. **Short, plain text** in both languages. New strings go in `i18n.js` too.

The colour values come from a shared generator that checks contrast (at least 4.5:1 for text) for all the author's
projects; if a colour changes, it changes there first.
