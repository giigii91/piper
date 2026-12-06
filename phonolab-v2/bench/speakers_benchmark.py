"""Timing of speaker linking and dataset audit on a synthetic Common Voice-like corpus (CPU).

Usage: python speakers_benchmark.py OUT [clips] [segments_per_clip] [audio_only_fraction]

Clips are 48 kHz WAV (4 s of noise-like signal, one contributor per 4 clips); segments are cut and
resampled to 16 kHz. A fraction of the segments carries no textual evidence (their speaker column is
an opaque id and the CSV has no clip path), so only audio matching can link them.
"""

import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from phonolab.dataset_audit import audit_dataset  # noqa: E402
from phonolab.speakers import link_speakers  # noqa: E402


def build(out: Path, clips: int, per_clip: int, audio_only: float, seed: int = 0):
    rng = np.random.default_rng(seed)
    (out / "clips").mkdir(parents=True)
    (out / "foneme" / "wav").mkdir(parents=True)
    table, rows, details = [], [], []
    for index in range(clips):
        stem = f"common_voice_xx_{index:05d}"
        clip = np.rint(np.clip(0.25 * rng.standard_normal(4 * 48000), -1, 1) * 32767).astype(np.int16)
        wavfile.write(out / "clips" / f"{stem}.wav", 48000, clip)
        table.append([f"client{index // 4:04d}", f"{stem}.mp3", f"text {index}", "", "", "ro"])
        resampled = resample_poly(clip / 32767.0, 1, 3)
        for take in range(per_clip):
            name = f"{index * per_clip + take}.wav"
            start = int(rng.integers(0, len(resampled) - 2400))
            segment = np.rint(resampled[start:start + int(rng.integers(800, 2400))] * 32767).astype(np.int16)
            wavfile.write(out / "foneme" / "wav" / name, 16000, segment)
            opaque = rng.random() < audio_only
            rows.append([name, f"rec{index:05d}" if opaque else stem, f"p{take % 27}", "", "", ""])
            details.append([name, "" if opaque else f"{stem}.mp3"])
    with (out / "validated.tsv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t", lineterminator="\n")
        writer.writerow(["client_id", "path", "sentence", "age", "gender", "locale"])
        writer.writerows(table)
    with (out / "foneme" / "transcript.txt").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="|", lineterminator="\n")
        writer.writerow(["file", "speaker", "phoneme", "emotion", "condition", "split"])
        writer.writerows(rows)
    with (out / "foneme" / "transcript.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["file", "path"])
        writer.writerows(details)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    clips = int(sys.argv[2]) if len(sys.argv) > 2 else 160
    per_clip = int(sys.argv[3]) if len(sys.argv) > 3 else 30
    audio_only = float(sys.argv[4]) if len(sys.argv) > 4 else 0.1
    started = time.perf_counter()
    build(out, clips, per_clip, audio_only)
    built = time.perf_counter()
    report = link_speakers(out / "foneme", [out / "validated.tsv"], clips=out / "clips", report=out / "speakers",
                           apply=True, resplit=True)
    linked = time.perf_counter()
    audit = audit_dataset(out / "foneme", out / "audit")
    audited = time.perf_counter()
    print(json.dumps({"clips": clips, "segments": clips * per_clip, "audio_only_fraction": audio_only,
                      "build_seconds": round(built - started, 2), "link_seconds": round(linked - built, 2),
                      "audit_seconds": round(audited - linked, 2), "segments_linked": report["segments"],
                      "by_evidence": report["linked_by_evidence"], "persons": report["persons"]["client_ids"],
                      "analysis_level": audit["identity"]["analysis_level"],
                      "persons_per_split": {split: row["persons"] for split, row in audit["identity"]["per_split"].items()},
                      "leakage": {key: audit["leakage"][key] for key in ("persons_in_several_splits", "sources_in_several_splits")}},
                     indent=1))
