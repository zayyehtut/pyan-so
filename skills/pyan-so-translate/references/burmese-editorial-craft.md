# Burmese Editorial Craft Guide (`ပြန်ဆို` Standard)

Write Burmese prose that reads as if crafted by a thoughtful Myanmar author or editor — never translated clause-by-clause from English. Keep objective script checks separate from creative judgment.

---

## 1. Technical Script & Orthography (Non-Negotiable)

- **Unicode NFC only — never Zawgyi:** Standard Myanmar Unicode (`U+1000..U+104F`).
- **Keep `ဝ` (`U+101D`) distinct from digit `၀` (`U+1040`).** (Doubled letter `ဝဝ` is valid; mixing `ဝ` into numerals like `၂ဝ၂၆` is an error.)
- **`ရှ` without asat:** Always `U+101B U+103E`, never `U+101B U+103A U+103E`.
- **Particle `နော်` (`U+103A`),** never `နော့` (`U+1037`).
- **Myanmar digits (`၀–၉`)** in running Burmese prose; Arabic digits only in code, URLs, formulas, or embedded English.
- **Punctuation:** `။` and `၊` with no leading space, never doubled (`။။`), no ASCII `.` after Myanmar letters/digits.
- **Spacing:** Attach final particles directly (`နားလည်ပါတယ်`, `လုပ်မယ်နော်`). Surround embedded Latin tokens with spaces (`Adlerian psychology ကို`).

---

## 2. Voice First & Anti-Goodhart Rule

- Anchor every paragraph to `voice_bible.md` and its approved **Gold Calibration Samples**.
- Keep distinct speakers and narrative layers unmistakably distinct.
- **Protect real Burmese vocabulary:** Words like `သက်ရောက်မှု`, `ဆက်ဆံရေး`, `ယုံကြည်မှု`, `ခံစားချက်`, and natural heading phrasing (`...ခြင်း`) are authentic Myanmar words. Never twist them into awkward circumlocutions (`သက်ရောက်တာမျိုး`) to appease a counter.

---

## 3. Pass 2 Read-Aloud Burmese-Ear Checklist

1. **Kill English calques & padding:**
   - Replace literal `ရိုးရိုးရှင်းရှင်းပဲ` (*"simply"*) with `လုံးဝ`, `ဘယ်လိုမှ`, `တကယ်တော့`, or drop it.
   - Replace stiff textbook `သင် / သင့်ရဲ့` in modern prose with the book's chosen pronoun (`မင်း`, `ကိုယ်`, kinship/role, or pro-drop `Ø`).
   - Trim padded `...တာ ဖြစ်ပါတယ်` / `...မှာ ဖြစ်ပါတယ်` to crisp endings (`...တာပါ`, `...ပါပဲ`, `...တယ်`, `...ပေါ့`).
   - Turn literal passives (`X သည် Y အားဖြင့် ပြုလုပ်ခြင်း ခံရ`) and inanimate causatives (`X က Y ကို Z စေတယ်`) into active or cause-effect Burmese (`...တဲ့အတွက်`, `...ကြောင့်`, `...လို့`).
2. **Unroll heavy left-branching clauses:**
   - When English `that/which/who` creates a 15–20 word modifier before a noun (`...တဲ့ [Noun]`), state the main judgment first and unfold the supporting detail forward.
3. **Natural pro-drop & pronoun restraint:**
   - Drop subjects (`Ø`) once clear from context.
   - Reserve `သူတို့` for people — use `အဲဒါတွေ`, `ဒီအချက်တွေ`, or `Ø` for concepts/objects.
   - Avoid calqued `သူမ` unless explicitly chosen in `voice_bible.md`.
4. **Restrained English glosses:**
   - Gloss genuine domain terms once on first mention (`အကြောင်းရင်းဝါဒ (Aetiology)`). Never gloss ordinary words.
5. **Mode A inline placeholder fidelity:**
   - Keep every `[[t:N]]...[[/t:N]]` pair properly nested around the matching Burmese phrase (you may reorder nested pairs naturally for Burmese word order as long as nesting stays balanced) and preserve every `[[void:N]]` marker verbatim.
6. **Line-by-line parity check:**
   - Verify zero dropped sentences, zero polarity flips, and exact speaker-turn count parity against source.
