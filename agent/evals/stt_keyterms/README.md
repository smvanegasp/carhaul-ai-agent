# Speech-to-text key terms (2026-12-01)

Real calls showed Deepgram nova-3 mishearing car names ("2019 Honda Civic" → "twenty nineteen
on the savings", "Nissan Sentra" → "Nissan Sony") and short phrases ("Oh, goodbye" → "Oh, good
butt"). Deepgram's keyterm prompting biases nova-3 toward a list of words, so
`evals/stt_keyterms.py` measured whether a list helps before Mia used one.

**How:** 26 caller lines (from the calls, plus common and less common models, plus 4 control
lines with no car) spoken by 6 Deepgram Aura-2 voices (4 American, 2 Spanish voices reading
English as a stand-in for an accented caller), quiet and over classroom chatter at 5 dB, then
transcribed by nova-3 with no key terms, with `mia/stt.py`'s list, and with that list plus
every catalog model of the line's make. Deepgram only (a few cents); no Cartesia, CarHauler or
Google calls.

| Lines | none | static | make |
| --- | --- | --- | --- |
| All car lines | 162/240 | 173/240 | 175/240 |
|   quiet | 92/120 | 97/120 | 100/120 |
|   classroom 5 dB | 70/120 | 76/120 | 75/120 |
|   American voices | 136/160 | 139/160 | 142/160 |
|   Spanish-accented voices | 26/80 | 34/80 | 33/80 |
| Controls (nothing invented) | 72/72 | 72/72 | 72/72 |

**Decision:** Mia uses the static list. It helps most where words were missed (Sorento 6 → 9 of
12, RAV4 5 → 7, Jetta 5 → 7, Elantra 8 → 10, Civic 10 → 11) and invented no car in the control
lines. The per-make list adds 2 of 240 and would mean reconnecting Deepgram mid-call; its long
list also made nova-3 hear wrong terms ("Mazdaspeed", "Sorento's").

**Caveat:** synthetic voices speak more clearly than real callers ("goodbye" and "Sentra" came
through in every setup here), so this measures the harder accented and noisy cases; real calls
are the final check. `results.json` has every transcript.

    uv run python -m evals.stt_keyterms   # in agent/; DEEPGRAM_API_KEY from the repo .env
