"""Synthesise every narration line to voice/<id>.mp3 with edge-tts.

    python voice.py            # only the lines that are missing
    python voice.py --force    # all of them

The engine is Microsoft's online neural TTS; the voice is en-US-AndrewNeural.
Nothing here is a human recording. asr_check.py transcribes each file back and
fails if what it hears is not the script.
"""

import asyncio
import os
import sys

import edge_tts

from script import LINES, SAY

HERE = os.path.dirname(os.path.abspath(__file__))
VOICE = "en-US-AndrewNeural"
RATE = "+0%"


async def synth(text: str, out: str) -> None:
    last = None
    for _ in range(4):
        try:
            await edge_tts.Communicate(text, VOICE, rate=RATE).save(out)
            if os.path.getsize(out) > 2000:
                return
            last = "empty audio"
        except Exception as exc:  # the endpoint intermittently drops a request
            last = exc
    raise RuntimeError(f"tts failed for {text[:60]!r}: {last}")


async def main() -> None:
    force = "--force" in sys.argv
    os.makedirs(os.path.join(HERE, "voice"), exist_ok=True)
    for vid, text in LINES:
        out = os.path.join(HERE, "voice", f"{vid}.mp3")
        stamp = os.path.join(HERE, "voice", f"{vid}.txt")
        # A line that was reworded has to be re-synthesised: the mp3 alone
        # cannot say which sentence it holds, so the sentence is written beside
        # it and compared.
        spoken = SAY.get(vid, text)
        same = os.path.exists(stamp) and open(stamp).read() == spoken
        if os.path.exists(out) and same and not force:
            continue
        await synth(spoken, out)
        with open(stamp, "w") as f:
            f.write(spoken)
        print(f"  {vid}  {os.path.getsize(out):>6d} bytes")


if __name__ == "__main__":
    asyncio.run(main())
