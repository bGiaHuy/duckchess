from __future__ import annotations

import io
import math
import struct
import sys
import wave

import chess

if sys.platform == "win32":
    import winsound
else:
    winsound = None  # type: ignore[assignment]


def _synth_wav(tones: list[tuple[float, float, float]]) -> bytes:
    """Synthesize a crisp 16-bit PCM WAV buffer from (freq_hz, duration_s, gain) segments."""

    sample_rate = 22050
    frames = bytearray()
    for freq, duration_s, gain in tones:
        count = max(1, int(sample_rate * duration_s))
        for i in range(count):
            t = i / sample_rate
            env = math.exp(-t * (18.0 / max(0.03, duration_s)))
            # Blend fundamental with soft second harmonic for a wooden/board feel.
            sample = (
                0.78 * math.sin(2.0 * math.pi * freq * t)
                + 0.22 * math.sin(4.0 * math.pi * freq * t)
            )
            value = max(-32767, min(32767, int(32767 * gain * env * sample)))
            frames.extend(struct.pack("<h", value))

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(bytes(frames))
    return buf.getvalue()


_SOUNDS: dict[str, bytes] = {
    "move": _synth_wav([(210.0, 0.055, 0.35)]),
    "capture": _synth_wav([(320.0, 0.045, 0.48), (150.0, 0.055, 0.32)]),
    "castle": _synth_wav([(220.0, 0.045, 0.34), (260.0, 0.055, 0.34)]),
    "check": _synth_wav([(520.0, 0.075, 0.42), (660.0, 0.09, 0.38)]),
    "game_end": _synth_wav([(440.0, 0.09, 0.35), (554.37, 0.09, 0.35), (659.25, 0.16, 0.38)]),
}


def classify_move_sound(board_before: chess.Board, move: chess.Move, board_after: chess.Board) -> str:
    if board_after.is_game_over(claim_draw=True):
        return "game_end"
    if board_after.is_check():
        return "check"
    if board_before.is_capture(move):
        return "capture"
    if board_before.is_castling(move):
        return "castle"
    return "move"


def play_sound(kind: str) -> None:
    if winsound is None:
        return
    data = _SOUNDS.get(kind)
    if data is None:
        return
    try:
        winsound.PlaySound(data, winsound.SND_MEMORY | winsound.SND_ASYNC)
    except RuntimeError:
        pass
