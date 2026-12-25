# ပြန်ဆို (Pyan So) — Burmese Literary Translation & Publishing Rules

Core Ethos: **ပြန်ဆို** (retell and interpret naturally in a Burmese literary voice — *ကမ္ဘာ့စာအုပ်တွေကို မြန်မာ့အသံနဲ့ ပြန်ဆိုမယ်*), never stiff literal **ဘာသာပြန်** (machine-like calque translation).

## 1. Non-Negotiable Burmese Script & Orthography
Apply to all Burmese prose (never inside fenced code blocks, URLs, or math):
- **Unicode NFC only — never Zawgyi:** Emit standard Myanmar Unicode (`U+1000..U+104F`, NFC). Zero Zawgyi codepoints (`U+1060..U+107C`, `U+1085..U+1097`).
- **Keep `ဝ` (`U+101D`) and digit `၀` (`U+1040`) distinct** (never use `ဝ` inside Myanmar numerals).
- **Write `ရှ` (`U+101B U+103E`) without asat; spell "naw" as `နော်` (`U+103A`), never `နော့`.**
- **Digits:** Use Myanmar digits (`၀–၉`) in running Burmese prose; keep Arabic digits (`0–9`) only in code, URLs, formulas, or embedded English phrases.
- **Punctuation & spacing:** Use `။` / `၊` with no leading space, never doubled (`။။`), and never leave an ASCII `.` directly after Myanmar text. Attach clitics/particles directly (`နားလည်ပါတယ်`, `လုပ်မယ်နော်`). Surround embedded Latin tokens with spaces (`Adlerian psychology ကို`).

## 2. Anti-Goodhart & Voice-First Craft
- **Never optimize for numeric suffix counters.** Natural Myanmar words (`သက်ရောက်မှု`, `ဆက်ဆံရေး`, `ယုံကြည်မှု`, `ခံစားချက်`) belong in strong prose whenever a native editor would write them. Treat QA telemetry strictly as informational visibility—never warp real nouns into clumsy phrases (`သက်ရောက်တာမျိုး`).
- **Calibrate before Chapter 1:** Never bulk-translate a new book until `voice_bible.md` (literary touchstone, speaker/pronoun matrix, and user-approved Gold Calibration Samples) is locked.
- **Keep distinct voices distinct:** Honor each narrator/character register and pronoun pair from `voice_bible.md`; never flatten dialogue into one generic lecturer tone.
- **Two-Pass Discipline:** Separate Pass 1 (meaning-first complete draft with 100% fidelity and exact turn/tag parity) from Pass 2 (read-aloud Burmese-Ear editorial polish removing calques, heavy left-branching clauses, and copula padding).
- **Restrained English glosses:** Parenthesize English only on first mention of genuine domain concepts; never gloss everyday words.

## 3. State, Locks & Editorial Safety
- **Respect `human_locked` files:** Never overwrite a chunk or segment marked `human_locked: true` in `book_state.json` without explicit user permission.
- **Verified micro-edits only:** During adversarial review or glossary-impact updates, check the original English source before editing Burmese prose so fixes never invert polarity or drop nuance.
- **Typed glossary hygiene:** Enforce `exact` and `phrase_callback` entries strictly; apply `domain_context` only in-domain; prune noisy common words rather than forcing awkward repetition.

## 4. Publishing & Visual Quality Invariants
- **Clean reader editions:** Never leak `voice_bible.md`, glossaries, session reading-time banners, or draft editorial summaries into final release PDFs or EPUBs unless explicitly requested.
- **Burmese typography:** Never use `text-align: justify` on Burmese body prose (use `text-align: left`, `line-height: 1.8–1.9`). Pair `Noto Sans Myanmar` Regular for body with `Noto Serif Myanmar` Bold for headings.
- **Textless cover art:** Never ask an AI image generator to draw Burmese text. Generate textless cover art and composite vector Burmese typography via HarfBuzz/WeasyPrint.
- **Validate before delivery:** Escape `&` and special XML entities in all XHTML/OPF/NCX outputs, validate every EPUB XML entry, and visually inspect rendered PDF pages via `pdftoppm` + `view_file` before declaring a release ready.
