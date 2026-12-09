"""Lotul L02 al remedierii (AUDIT_COMPLET.md: INT-05, DSR-33).

INT-05: ``hashlib.file_digest`` există numai de la Python 3.11, iar pachetul declară Python >= 3.10. Amprenta
SHA-256 a fișierelor se calculează acum incremental, pe blocuri (``dataset.file_sha256``). Testele elimină
``hashlib.file_digest`` (pe Python 3.10 real lipsește oricum) și compară digestul cu SHA-256 calculat
independent pe octeți.

DSR-33: etapa D folosește numai TRAIN. Partiția fiecărui segment se verifică înainte de orice citire PCM sau
scriere în cache, indiferent de ordinea segmentelor. O înregistrare din altă partiție nu se deschide nici prin
API (``collect_events``, ``dataset_identity``), nici prin încărcătorul folosit de CLI (``load_context(...,
splits=("train",))``). Controlul fizic între toate partițiile rămâne în fluxul general B (``load_dataset`` fără
filtru), care continuă să citească toate înregistrările.

Toate datele sunt sintetice (tonuri generate aici).
"""

import builtins
import hashlib
import io
from pathlib import Path

import numpy as np
import pytest
from scipy.io import wavfile

from phonolab import context as context_module
from phonolab import dataset as dataset_module
from phonolab import stage_d as stage_d_module
from phonolab.context import ContextCorpus, Segment
from phonolab.measurement import MeasureConfig
from phonolab.stage_d import StageDError, collect_events, dataset_identity

RATE = 16000
LABELS = {"a": 500.0, "e": 900.0, "s": 2500.0, "m": 250.0}


# ------------------------------------------------------------------------------------------------ utilitare

@pytest.fixture
def no_file_digest(monkeypatch):
    """Condiția Python 3.10: ``hashlib.file_digest`` nu există (pe 3.10 real atributul lipsește deja)."""
    monkeypatch.delattr(hashlib, "file_digest", raising=False)
    assert not hasattr(hashlib, "file_digest")


class Probe:
    """Sondă de acces: înregistrează orice deschidere a unei căi interzise (``open``, ``io.open`` -> ``Path.open``,
    ``read_audio`` din dataset / context / stage_d) și o refuză cu o eroare care nu este prinsă de încărcător."""

    def __init__(self, monkeypatch, forbidden=(), record_all=False):
        self.forbidden = {Path(p).resolve() for p in forbidden}
        self.record_all = record_all
        self.hits: list[Path] = []
        self.reads: list[Path] = []
        real_open, real_io_open = builtins.open, io.open

        def check(path):
            try:
                resolved = Path(path).resolve()
            except TypeError:
                return
            if self.record_all:
                self.reads.append(resolved)
            if resolved in self.forbidden:
                self.hits.append(resolved)
                raise AssertionError(f"acces interzis la {resolved}")

        def guarded_open(file, *args, **kwargs):
            if isinstance(file, (str, Path)):
                check(file)
            return real_open(file, *args, **kwargs)

        def guarded_io_open(file, *args, **kwargs):
            if isinstance(file, (str, Path)):
                check(file)
            return real_io_open(file, *args, **kwargs)

        monkeypatch.setattr(builtins, "open", guarded_open)
        monkeypatch.setattr(io, "open", guarded_io_open)
        for module in (dataset_module, context_module, stage_d_module):
            real = module.read_audio

            def guarded_read(path, *args, _real=real, **kwargs):
                check(path)
                return _real(path, *args, **kwargs)

            monkeypatch.setattr(module, "read_audio", guarded_read)


def _tone(seconds=0.12, freq=500.0, gain=0.2, seed=0):
    t = np.arange(int(seconds * RATE)) / RATE
    noise = 0.002 * np.random.default_rng(seed).standard_normal(len(t))
    return np.round((gain * np.cos(2 * np.pi * freq * t) + noise) * 32767).astype(np.int16)


def _write_wav(path: Path, pcm) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(path, RATE, pcm)
    return path


# ------------------------------------------------------------------------------------------------ INT-05

def test_file_sha256_matches_an_independent_reference_on_empty_and_multiblock_files(tmp_path, no_file_digest):
    from phonolab.dataset import file_sha256

    empty = tmp_path / "gol.bin"
    empty.write_bytes(b"")
    assert file_sha256(empty) == hashlib.sha256(b"").hexdigest()
    payload = np.random.default_rng(5).integers(0, 256, size=14_003, dtype=np.uint8).tobytes()
    multi = tmp_path / "multibloc.bin"
    multi.write_bytes(payload)
    reference = hashlib.sha256(payload).hexdigest()
    # 4096 octeți pe bloc: 3 blocuri complete și un rest de 1715 octeți; un bloc mai mare decât fișierul
    assert file_sha256(multi, block_size=4096) == reference
    assert file_sha256(multi, block_size=1 << 20) == reference
    assert file_sha256(multi, block_size=1) == reference
    big = tmp_path / "mare.bin"
    big_payload = payload * 200                                     # 2,8 MB: mai multe blocuri implicite
    big.write_bytes(big_payload)
    assert file_sha256(big) == hashlib.sha256(big_payload).hexdigest()
    with pytest.raises(ValueError):
        file_sha256(multi, block_size=0)


def test_a_corpus_with_one_wav_loads_without_hashlib_file_digest(tmp_path, no_file_digest):
    from phonolab.dataset import load_dataset

    root = tmp_path / "corpus"
    wav = _write_wav(root / "wav" / "1.wav", _tone())
    (root / "transcript.txt").write_text("file|speaker|phoneme|emotion|condition|split\n1.wav|vorbitor1|a|||train\n",
                                         encoding="utf-8")
    dataset = load_dataset(root)
    assert len(dataset.records) == 1
    record = dataset.records[0]
    assert record.file_hash == hashlib.sha256(wav.read_bytes()).hexdigest()
    assert record.split == "train" and record.frames == len(_tone())


def test_ambient_noise_plan_hashes_without_hashlib_file_digest(tmp_path, no_file_digest):
    from phonolab.augment import plan_augmentations
    from phonolab.dataset import load_dataset

    root = tmp_path / "corpus"
    _write_wav(root / "wav" / "1.wav", _tone())
    (root / "transcript.txt").write_text("file|speaker|phoneme|emotion|condition|split\n1.wav|vorbitor1|a|||train\n",
                                         encoding="utf-8")
    dataset = load_dataset(root)
    noise = _write_wav(tmp_path / "ambient.wav", _tone(freq=3100.0, gain=0.05, seed=9))
    plans = plan_augmentations(dataset, {"kind": "ambient_noise", "path": str(noise)}, splits=("train",))
    assert plans and all(plan.kind == "ambient_noise" for plan in plans)
    # identitatea zgomotului este SHA-256 al octeților lui: aceeași rețetă la o a doua planificare
    again = plan_augmentations(dataset, {"kind": "ambient_noise", "path": str(noise)}, splits=("train",))
    assert [p.recipe_hash for p in plans] == [p.recipe_hash for p in again]
    # controlul de duplicat compară digestul fișierului cu cel al exemplelor: o copie a exemplului este refuzată
    copy = tmp_path / "copie.wav"
    copy.write_bytes((root / "wav" / "1.wav").read_bytes())
    with pytest.raises(ValueError, match="duplicates a dataset example"):
        plan_augmentations(dataset, {"kind": "ambient_noise", "path": str(copy)}, splits=("train",))


# ------------------------------------------------------------------------------------------------ DSR-33: API

def _segment(file, source, split, unit, start, stop):
    return Segment(file, source, "a", "", "", start, stop, RATE, split, unit, "exact")


def _mixed_corpus(tmp_path, order):
    """O sursă cu un segment TRAIN și unul TEST, în ordinea dată."""
    source = _write_wav(tmp_path / "surse" / "mixta.wav", np.concatenate([_tone(), _tone(freq=900.0)]))
    n = len(_tone())
    train = _segment("t1.wav", "mixta.wav", "train", "vorbitor1", 0, n)
    test = _segment("x1.wav", "mixta.wav", "test", "vorbitor1", n, 2 * n)
    segments = [train, test] if order == "train_first" else [test, train]
    return ContextCorpus(tmp_path, segments, {"mixta.wav": source}), source


@pytest.mark.parametrize("order", ["train_first", "test_first"])
def test_collect_events_refuses_a_mixed_source_before_reading_or_writing(tmp_path, monkeypatch, order):
    corpus, source = _mixed_corpus(tmp_path, order)
    probe = Probe(monkeypatch, forbidden=[source])
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    with pytest.raises(StageDError, match="partition"):
        collect_events(corpus, cache_dir / "events.sqlite", config=MeasureConfig(resolutions_s=(0.016,)),
                       modes=("isolated",))
    assert probe.hits == []
    assert list(cache_dir.iterdir()) == []                           # nimic scris înainte de refuz


@pytest.mark.parametrize("order", ["train_first", "test_first"])
def test_dataset_identity_refuses_a_mixed_source_before_reading(tmp_path, monkeypatch, order):
    corpus, source = _mixed_corpus(tmp_path, order)
    probe = Probe(monkeypatch, forbidden=[source])
    with pytest.raises(StageDError, match="partition"):
        dataset_identity(corpus)
    assert probe.hits == []


def test_dataset_identity_refuses_partitions_other_than_train(tmp_path, monkeypatch):
    test_source = _write_wav(tmp_path / "surse" / "test.wav", _tone())
    corpus = ContextCorpus(tmp_path, [_segment("x1.wav", "test.wav", "test", "v", 0, len(_tone()))],
                           {"test.wav": test_source})
    probe = Probe(monkeypatch, forbidden=[test_source])
    for splits in (("test",), ("train", "test"), ("val",)):
        with pytest.raises(StageDError, match="TRAIN"):
            dataset_identity(corpus, splits=splits)
    assert probe.hits == []


def test_train_only_source_is_collected_and_a_test_only_source_is_never_opened(tmp_path, monkeypatch):
    n = len(_tone())
    train_source = _write_wav(tmp_path / "surse" / "antrenare.wav", np.concatenate([_tone(), _tone(freq=900.0)]))
    test_source = _write_wav(tmp_path / "surse" / "test.wav", np.concatenate([_tone(seed=3), _tone(seed=4)]))
    segments = [_segment("x1.wav", "test.wav", "test", "v2", 0, n),
                _segment("t1.wav", "antrenare.wav", "train", "v1", 0, n),
                _segment("x2.wav", "test.wav", "test", "v2", n, 2 * n),
                _segment("t2.wav", "antrenare.wav", "train", "v1", n, 2 * n)]
    corpus = ContextCorpus(tmp_path, segments, {"antrenare.wav": train_source, "test.wav": test_source})
    probe = Probe(monkeypatch, forbidden=[test_source], record_all=True)
    identity = dataset_identity(corpus)
    assert identity["sources"] == 1 and identity["segments"] == 2
    (tmp_path / "cache").mkdir()
    eventset = collect_events(corpus, tmp_path / "cache" / "events.sqlite",
                              config=MeasureConfig(resolutions_s=(0.016,)), modes=("isolated",))
    assert probe.hits == []
    assert train_source.resolve() in probe.reads                    # sursa TRAIN a fost citită
    assert sorted(m["segment_id"] for m in eventset.meta) == ["t1.wav", "t2.wav"]
    assert {m["split"] for m in eventset.meta} == {"train"}
    # același digest ca la colectare: identitatea declarată corespunde setului colectat
    assert eventset.stats["dataset_digest"] == identity["digest"]


# ------------------------------------------------------------------------------------------------ DSR-33: CLI

def _context_root(tmp_path, splits_by_speaker, *, broken=()):
    """Corpus sintetic ca în test_stage_c_context: o sursă lungă per vorbitor, segmente tăiate exact din ea.
    ``broken``: vorbitori ale căror WAV-uri (segmente și sursă) sunt înlocuite cu octeți invalizi."""
    rng = np.random.default_rng(0)
    root = tmp_path / "corpus"
    (root / "wav").mkdir(parents=True)
    info = ["file|source|word|word_index|phone_index|xpf|prev|next|start_sec|end_sec|duration_ms|transcript"]
    text = ["file|speaker|phoneme|emotion|condition|split"]
    index, paths = 0, {}
    for speaker, split in splits_by_speaker.items():
        source = f"rec{speaker}.wav"
        folder = root / "_work" / "corpus" / f"s{speaker}"
        folder.mkdir(parents=True)
        sequence = [str(rng.choice(list(LABELS))) for _ in range(4)]
        pieces, position, rows = [np.zeros(int(0.1 * RATE))], int(0.1 * RATE), []
        for label in sequence:
            n = int(0.06 * RATE)
            t = np.arange(n) / RATE
            pieces.append((0.1 + 0.05 * speaker) * np.cos(2 * np.pi * LABELS[label] * t)
                          + 0.002 * rng.standard_normal(n))
            rows.append((label, position, position + n))
            position += n
        pieces.append(np.zeros(int(0.1 * RATE)))
        pcm = np.round(np.concatenate(pieces) * 32767).astype(np.int16)
        source_path = folder / source
        wavfile.write(source_path, RATE, pcm)
        paths.setdefault(speaker, []).append(source_path)
        for k, (label, start, stop) in enumerate(rows):
            index += 1
            name = f"{index}.wav"
            wavfile.write(root / "wav" / name, RATE, pcm[start:stop].copy())
            paths[speaker].append(root / "wav" / name)
            info.append(f"{name}|{source}|w|0|{k}|{label}|||{start / RATE:.6f}|{stop / RATE:.6f}|"
                        f"{(stop - start) / RATE * 1000:.1f}|t")
            text.append(f"{name}|speaker{speaker}|{label}|||{split}")
    (root / "segments_info.csv").write_text("\n".join(info) + "\n", encoding="utf-8")
    (root / "transcript.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
    for speaker in broken:
        for path in paths[speaker]:
            path.write_bytes(b"not a wav file")
    return root, paths


def test_stage_d_context_loader_does_not_open_test_or_validation_audio(tmp_path, monkeypatch):
    from phonolab.context import load_context

    root, paths = _context_root(tmp_path, {0: "train", 1: "train", 2: "test", 3: "val"}, broken=(2,))
    forbidden = paths[2] + paths[3]
    probe = Probe(monkeypatch, forbidden=forbidden)
    corpus = load_context(root, splits=("train",))
    assert probe.hits == []
    assert {segment.split for segment in corpus.segments} == {"train"}
    assert len(corpus.segments) == 8 and set(corpus.by_source()) == {"rec0.wav", "rec1.wav"}
    assert corpus.report["not_read_by_partition"] == {"test": 4, "val": 4}
    assert corpus.report["partitions_read"] == ["train"]


def test_general_loader_still_reads_every_partition(tmp_path):
    """Evaluarea generală B rămâne distinctă: fără filtru, încărcătorul citește toate partițiile (aici un WAV
    TEST invalid oprește încărcarea, cum trebuie pentru un control de integritate)."""
    from phonolab.context import load_context
    from phonolab.dataset import DatasetError

    root, _ = _context_root(tmp_path, {0: "train", 1: "train", 2: "test", 3: "val"}, broken=(2,))
    with pytest.raises(DatasetError, match="Failed to read audio"):
        load_context(root)
    clean, _ = _context_root(tmp_path / "curat", {0: "train", 1: "train", 2: "test", 3: "val"})
    corpus = load_context(clean)
    assert {segment.split for segment in corpus.segments} == {"train", "test", "val"}


@pytest.mark.parametrize("link", ["speaker_and_source", "source_only"])
@pytest.mark.parametrize("order", ["train_first", "test_first"])
def test_stage_d_context_loader_refuses_a_mixed_source_without_opening_the_other_partition(tmp_path, monkeypatch,
                                                                                           order, link):
    from phonolab.context import ContextLeakError, load_context
    from phonolab.dataset import DatasetError

    root, paths = _context_root(tmp_path, {0: "train", 1: "train"})
    # a doua sursă devine mixtă: un segment declarat TEST, cu WAV-ul lui interzis
    text = (root / "transcript.txt").read_text(encoding="utf-8").splitlines()
    rows = [i for i, line in enumerate(text) if "|speaker1|" in line]
    target = rows[0] if order == "test_first" else rows[-1]
    text[target] = text[target].rsplit("|", 1)[0] + "|test"
    if link == "source_only":
        # alt vorbitor declarat: manifestul nu leagă partițiile prin vorbitor, numai prin sursa din segments_info
        fields = text[target].split("|")
        fields[1] = "alt-vorbitor"
        text[target] = "|".join(fields)
    (root / "transcript.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
    forbidden_file = root / "wav" / text[target].split("|", 1)[0]
    probe = Probe(monkeypatch, forbidden=[forbidden_file, paths[1][0]])     # segmentul TEST și sursa mixtă
    expected = DatasetError if link == "speaker_and_source" else ContextLeakError
    with pytest.raises(expected, match="partition"):
        load_context(root, splits=("train",))
    assert probe.hits == []


def test_stage_d_context_loader_refuses_records_without_a_declared_partition(tmp_path, monkeypatch):
    """Fără partiție declarată, partiția s-ar afla numai citind audio din toate partițiile: refuz."""
    from phonolab.context import load_context
    from phonolab.dataset import DatasetError

    root, paths = _context_root(tmp_path, {0: "train", 1: ""})
    probe = Probe(monkeypatch, forbidden=paths[1])
    with pytest.raises(DatasetError, match="declared"):
        load_context(root, splits=("train",))
    assert probe.hits == []


def test_cli_stage_d_derives_the_partition_before_reading_pcm(tmp_path, monkeypatch):
    """``phonolab stage-d --dataset``: manifest mixt TRAIN / TEST / VAL, WAV-urile TEST invalide și interzise. Colectarea
    este înlocuită cu o sondă care oprește comanda după încărcare (analiza nu este scopul acestui test)."""
    from phonolab.cli import main

    root, paths = _context_root(tmp_path, {0: "train", 1: "train", 2: "test", 3: "val"}, broken=(2,))
    probe = Probe(monkeypatch, forbidden=paths[2] + paths[3])
    seen = {}

    class Stop(Exception):
        pass

    def fake_collect(corpus, cache, **kwargs):
        seen["splits"] = {segment.split for segment in corpus.segments}
        seen["sources"] = sorted(corpus.by_source())
        raise Stop

    monkeypatch.setattr(stage_d_module, "collect_events", fake_collect)
    with pytest.raises(Stop):
        main(["stage-d", "--dataset", str(root), "--events", str(tmp_path / "ev.npz"), "--event-cache",
              str(tmp_path / "cache.sqlite"), "--output", str(tmp_path / "out")])
    assert probe.hits == []
    assert seen == {"splits": {"train"}, "sources": ["rec0.wav", "rec1.wav"]}
