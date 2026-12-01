"""Does keyterm prompting fix the car names Deepgram mishears? (mia/stt.py)

Caller lines from real calls (and lines like them) are spoken by Deepgram Aura-2 voices,
American and Spanish-accented (a Spanish voice reading English is a stand-in for an accented
caller), quiet and over classroom chatter at 5 dB, then transcribed by nova-3 three ways:

- ``none``: as Mia ran until now
- ``static``: ``stt.KEYTERMS`` (common makes and models + flow words)
- ``make``: ``static`` plus every catalog model of the make in the line (what Mia could switch
  to once the caller names a make)

A car line passes when every expected word is in the transcript; a control line (no car)
fails only if a car make or model shows up that wasn't said (keyterms making it hear things).

Costs: Deepgram only (TTS once per line and voice, cached; ~3 x 2 x lines x voices STT
requests, a few cents). No Cartesia, CarHauler or Google calls. The catalog comes from the
disk snapshot (``catalog.cache_file()``).

    uv run python -m evals.stt_keyterms [--voices ...] [--out evals/stt_keyterms]
"""

from __future__ import annotations

import argparse
import asyncio
import functools
import io
import json
import os
import re
import wave
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import numpy as np

from mia import catalog, stt

RATE = 16000
CACHE = Path.home() / ".cache" / "mia"
TTS_CACHE = CACHE / "stt_keyterms"
NOISE = CACHE / "noise" / "classroom.npy"
SNR_DB = 5.0

VOICES = [
    "aura-2-thalia-en",
    "aura-2-apollo-en",
    "aura-2-athena-en",
    "aura-2-orion-en",
    "aura-2-celeste-es",
    "aura-2-nestor-es",
]


@dataclass(frozen=True)
class Line:
    text: str
    # Each expected word as alternatives, compared with spaces and punctuation removed.
    expect: list[tuple[str, ...]] = field(default_factory=list)
    make: str | None = None  # for the ``make`` config


def _car(text: str, make: str, *model: tuple[str, ...]) -> Line:
    return Line(text, [(make.lower(),), *model], make)


LINES = [
    # From the calls.
    _car("It's a twenty nineteen Honda Civic.", "Honda", ("civic",)),
    _car(
        "I'm planning to ship my Nissan Sentra twenty twenty from Cambridge, Massachusetts.",
        "Nissan",
        ("sentra",),
    ),
    _car(
        "I have a twenty twenty Tesla Model 3, going from San Francisco to Salt Lake City.",
        "Tesla",
        ("model3", "modelthree"),
    ),
    _car("It's a very expensive BMW from twenty twenty four.", "BMW"),
    _car("It's Toyota Camry of two thousand nineteen.", "Toyota", ("camry",)),
    Line("Oh, goodbye.", [("goodbye", "bye")]),
    Line("No. Goodbye.", [("goodbye", "bye")]),
    # In the key-term list.
    _car(
        "A twenty eighteen Ford F-150.",
        "Ford",
        ("f150", "fonefifty", "fonehundredfifty", "fonehundredandfifty"),
    ),
    _car("It's a Chevrolet Silverado, twenty twenty one.", "Chevrolet", ("silverado",)),
    _car("My car is a Toyota RAV4.", "Toyota", ("rav4", "ravfour")),
    _car("A Hyundai Elantra, twenty seventeen.", "Hyundai", ("elantra",)),
    _car("It's a Subaru Outback.", "Subaru", ("outback",)),
    _car("A twenty twenty two Jeep Wrangler.", "Jeep", ("wrangler",)),
    _car("It's a Honda CR-V.", "Honda", ("crv",)),
    _car("A Mazda CX-5 from twenty twenty.", "Mazda", ("cx5", "cxfive")),
    _car("Kia Sorento, twenty nineteen.", "Kia", ("sorento",)),
    _car("A Volkswagen Jetta.", "Volkswagen", ("jetta",)),
    # Not in the list: only ``make`` knows these models.
    _car("It's a Subaru Crosstrek, twenty twenty one.", "Subaru", ("crosstrek",)),
    _car("A Kia Telluride.", "Kia", ("telluride",)),
    _car("A Hyundai Santa Fe, twenty eighteen.", "Hyundai", ("santafe",)),
    _car("It's a Toyota 4Runner.", "Toyota", ("4runner", "fourrunner")),
    _car("A Honda Odyssey, twenty sixteen.", "Honda", ("odyssey",)),
    # Controls: no car, nothing should be added.
    Line("I'm shipping it from Miami to Dallas.", [("miami",), ("dallas",)]),
    Line("Yeah, that would be right.", [("right",)]),
    Line("No, I'm good. Thank you.", [("good",), ("thank",)]),
    Line("Do you take credit cards?", [("credit",), ("card",)]),
]


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def passed(line: Line, transcript: str) -> bool:
    got = _norm(transcript)
    if line.make is None:  # a control: no key term that wasn't said (noise may garble it)
        said = _norm(line.text)
        return not any(_norm(t) in got and _norm(t) not in said for t in stt.MAKES + stt.MODELS)
    return all(any(_norm(a) in got for a in alts) for alts in line.expect)


@functools.cache
def models_of(make: str) -> list[str]:
    data = json.loads(catalog.cache_file().read_text(encoding="utf-8"))
    return sorted({r["model"] for r in data["index"] if r["make"].lower() == make.lower()})


def keyterms(config: str, line: Line) -> list[str]:
    if config == "none":
        return []
    terms = list(stt.KEYTERMS)
    if config == "make" and line.make:
        terms += [m for m in models_of(line.make) if m not in terms]
    return terms


def _wav(pcm: np.ndarray) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(np.clip(pcm, -32768, 32767).astype(np.int16).tobytes())
    return buf.getvalue()


async def speech(client: httpx.AsyncClient, voice: str, text: str) -> np.ndarray:
    path = TTS_CACHE / voice / f"{_norm(text)[:60]}.npy"
    if path.exists():
        return np.load(path)
    r = await client.post(
        "https://api.deepgram.com/v1/speak",
        params={"model": voice, "encoding": "linear16", "sample_rate": RATE, "container": "none"},
        json={"text": text},
    )
    r.raise_for_status()
    pcm = np.frombuffer(r.content, dtype=np.int16).astype(np.float32)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, pcm)
    return pcm


def noisy(pcm: np.ndarray, noise: np.ndarray, offset: int) -> np.ndarray:
    track = np.resize(np.roll(noise, -offset), len(pcm)) * 32767
    rms = lambda a: float(np.sqrt(np.mean(a**2))) or 1.0  # noqa: E731
    return pcm + track * (rms(pcm) / rms(track) / 10 ** (SNR_DB / 20))


async def transcribe(client: httpx.AsyncClient, audio: bytes, terms: list[str]) -> str:
    params: list[tuple[str, str]] = [("model", "nova-3"), ("language", "en-US")]
    params += [("keyterm", t) for t in terms]
    for attempt in range(4):
        r = await client.post(
            "https://api.deepgram.com/v1/listen",
            params=params,
            content=audio,
            headers={"Content-Type": "audio/wav"},
        )
        if r.status_code != 429:
            break
        await asyncio.sleep(2 * (attempt + 1))
    r.raise_for_status()
    return r.json()["results"]["channels"][0]["alternatives"][0]["transcript"]


async def run(voices: list[str]) -> list[dict]:
    key = os.environ["DEEPGRAM_API_KEY"]
    noise = np.load(NOISE)
    sem = asyncio.Semaphore(8)
    rows: list[dict] = []
    async with httpx.AsyncClient(headers={"Authorization": f"Token {key}"}, timeout=60) as client:

        async def one(i: int, voice: str, line: Line) -> None:
            async with sem:
                pcm = await speech(client, voice, line.text)
                for where in ("quiet", "classroom"):
                    audio = pcm if where == "quiet" else noisy(pcm, noise, i * 7919)
                    wav = _wav(audio)
                    for config in ("none", "static", "make"):
                        heard = await transcribe(client, wav, keyterms(config, line))
                        rows.append(
                            dict(
                                voice=voice,
                                where=where,
                                config=config,
                                line=line.text,
                                control=line.make is None,
                                heard=heard,
                                ok=passed(line, heard),
                            )
                        )

        await asyncio.gather(*(one(i, v, line) for v in voices for i, line in enumerate(LINES)))
    return rows


def report(rows: list[dict]) -> str:
    def rate(sel: list[dict]) -> str:
        return f"{sum(r['ok'] for r in sel)}/{len(sel)}" if sel else "-"

    configs = ("none", "static", "make")
    out = ["| Lines | " + " | ".join(configs) + " |", "| --- |" + " --- |" * 3]
    groups = {
        "All car lines": lambda r: not r["control"],
        "  quiet": lambda r: not r["control"] and r["where"] == "quiet",
        "  classroom 5 dB": lambda r: not r["control"] and r["where"] == "classroom",
        "  American voices": lambda r: not r["control"] and r["voice"].endswith("-en"),
        "  Spanish-accented voices": lambda r: not r["control"] and r["voice"].endswith("-es"),
        "Controls (nothing invented)": lambda r: r["control"],
    }
    for name, pick in groups.items():
        cells = [rate([r for r in rows if pick(r) and r["config"] == c]) for c in configs]
        out.append(f"| {name} | " + " | ".join(cells) + " |")
    return "\n".join(out)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--voices", nargs="+", default=VOICES)
    parser.add_argument("--out", type=Path, default=Path("evals/stt_keyterms"))
    args = parser.parse_args()
    rows = asyncio.run(run(args.voices))
    rows.sort(key=lambda r: (r["line"], r["voice"], r["where"], r["config"]))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "results.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    table = report(rows)
    (args.out / "table.md").write_text(table + "\n", encoding="utf-8")
    print(table)


if __name__ == "__main__":
    main()
