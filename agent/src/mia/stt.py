"""Key terms for Deepgram nova-3: words callers say that a general model mishears.

Observed in real calls (2026-11-23 to 2026-12-01), with no key terms:

- "2019 Honda Civic" -> "twenty nineteen on the savings" (call 8a56ae716633)
- "Nissan Sentra" -> "Nissan Sony" (f963a2a894f8)
- "Tesla Model 3" -> "test one. If I sit down" (642bee194553)
- "Oh, goodbye" -> "Oh, good butt" (8a56ae716633)

Ordinary words came through fine; car names and short phrases didn't. Deepgram's keyterm
prompting biases nova-3 toward a list of terms (no extra cost or latency). Deepgram advises a
focused list (it caps the total at 500 tokens; long lists can make it hear terms that weren't
said), so this is the common US makes and models plus the few words Mia's flow depends on.
Measured with ``evals/stt_keyterms.py`` (2026-12-01; ``evals/stt_keyterms/README.md``): car lines
right 162/240 with no key terms, 173/240 with this list, 175/240 when every catalog model of the
make is added too. The per-make list isn't used: +2 isn't worth reconnecting Deepgram mid-call,
and its long list made nova-3 hear wrong terms ("Mazdaspeed"). No control line (no car) picked
up a make or model in any setup.
"""

from __future__ import annotations

# The makes and models most shipped in the US, spelled as the CarHauler catalog does (plus
# "Chevy", what callers say).
MAKES = [
    "Toyota",
    "Honda",
    "Ford",
    "Chevrolet",
    "Chevy",
    "Nissan",
    "Hyundai",
    "Kia",
    "Jeep",
    "Subaru",
    "GMC",
    "Ram",
    "Tesla",
    "BMW",
    "Mercedes-Benz",
    "Lexus",
    "Mazda",
    "Volkswagen",
    "Audi",
    "Dodge",
    "Acura",
]
MODELS = [
    "Civic",
    "Accord",
    "CR-V",
    "Camry",
    "Corolla",
    "RAV4",
    "Tacoma",
    "Highlander",
    "F-150",
    "Explorer",
    "Escape",
    "Mustang",
    "Silverado",
    "Equinox",
    "Malibu",
    "Altima",
    "Sentra",
    "Rogue",
    "Elantra",
    "Tucson",
    "Sorento",
    "Wrangler",
    "Grand Cherokee",
    "Outback",
    "Forester",
    "Model 3",
    "Model Y",
    "Sierra",
    "CX-5",
    "Jetta",
]
# Words the flow depends on: a missed goodbye keeps the call open, a missed type stalls the
# estimate.
FLOW = ["goodbye", "sedan", "SUV", "pickup", "representative"]

KEYTERMS = [*MAKES, *MODELS, *FLOW]
