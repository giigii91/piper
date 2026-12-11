"""Command line entry points for the spectral research laboratory."""

import argparse
import json
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

from . import __version__
from .ast import OPERATORS
from .config import INITIAL_WINDOWS, ResearchConfig, number_grid, window_order
from .dataset import DatasetError, load_dataset, make_synthetic_dataset, read_audio, resample_audio
from .export import export_model, load_model
from .fourier import SpectralEngine, WindowSpec, forward_fft, reconstruction_report, window_values
from .hardware import benchmark, inventory
from .recognize import RecognizerModel, StreamingRecognizer
from .research import calibrate, discover, independent_test
from .state import Journal, digest, json_text, write_json


def _non_negative(text):
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError("Este necesar un întreg nenegativ.")
    return value


def _positive(text):
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("Este necesar un întreg pozitiv.")
    return value


def _fraction(text):
    """DSR-31 (L12): o fracție finită din [0, 1] (NaN, infinit sau o valoare din afara intervalului sunt refuzate)."""
    value = float(text)
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise argparse.ArgumentTypeError("Este necesară o fracție finită din [0, 1].")
    return value


def _csv(text, convert=str):
    return tuple(dict.fromkeys(convert(item.strip()) for item in text.split(",") if item.strip()))


def _operators(text):
    output = []
    for value in _csv(text):
        name, sep, index = value.partition(":")
        if name not in OPERATORS:
            raise ValueError(f"Operator necunoscut: {name}")
        output.append((name, int(index)) if sep else name)
    return tuple(output)


def _mapping(text):
    from .textmap import parse_mapping

    try:
        return parse_mapping(text)
    except (ValueError, OSError) as error:
        raise argparse.ArgumentTypeError(f"Valoarea trebuie să fie un obiect JSON (sau @fișier.json): {error}")


def _augmentation(text):
    return _mapping(text) if text.lstrip().startswith("{") else text


def _hardware(args):
    return {"device": args.device, "max_memory": None if args.memory_mb is None else args.memory_mb * 1024**2,
            "gpu_count": args.gpu_count, "workers": args.workers}


def _add_hardware(parser, device="auto"):
    parser.add_argument("--device", default=device, help="auto, cpu, gpu, cuda sau cuda:INDEX")
    parser.add_argument("--memory-mb", type=_positive, help="bugetul laboratorului, în MiB")
    parser.add_argument("--gpu-count", type=_positive)
    parser.add_argument("--workers", type=_positive, default=1, help="firele SciPy FFT pentru CPU")
    parser.add_argument("--overlap", choices=("auto", "off"), default=None,
                        help="pipeline: suprapune citirea fișierelor, transferurile și FFT (implicit auto; rezultate identice)")


def _add_run(parser, *, hardware=True):
    parser.add_argument("--results", type=Path, default=Path("runs/default"))
    if hardware:
        _add_hardware(parser)


def _add_discovery(parser):
    _add_run(parser)
    parser.add_argument("--experiments", type=_non_negative, default=64,
                        help="formule noi în această invocare (0 cu --retry-software-errors: doar reevaluarea)")
    parser.add_argument("--batch-size", type=_positive, default=8, help="formule per checkpoint atomic")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--autotune", action="store_true", help="măsoară loturile FFT și folosește dimensiunea aleasă")
    parser.add_argument("--fft-algorithm", choices=("batched", "sliding", "auto"), default="batched",
                        help="batched: FFT directă (implicit); sliding: DFT incrementală verificată pe rulaje uniforme; "
                             "auto: incrementală doar unde o măsurătoare pe această mașină arată câștig")
    parser.add_argument("--software-error-limit", type=_positive, default=3,
                        help="oprește cercetarea când același defect software apare la atâtea formule (implicit 3)")
    parser.add_argument("--retry-software-errors", action="store_true",
                        help="reevaluează formulele marcate software_error în acest jurnal (după remedierea defectului)")
    parser.add_argument("--retry-inconclusive", action="store_true",
                        help="reevaluează formulele marcate optimization_inconclusive în acest jurnal")


def _add_source(parser, *, required=False):
    parser.add_argument("--dataset", type=Path, action="append", required=required,
                        help="directorul foneme; opțiunea se poate repeta")


def parser():
    main = argparse.ArgumentParser(prog="phonolab", description="Laborator spectral de cercetare a fonemelor")
    main.add_argument("--version", action="version", version=__version__)
    commands = main.add_subparsers(dest="command", required=True)

    search = commands.add_parser("discover", aliases=["train"], help="antrenează și evaluează formule pe TRAIN și VALIDATION")
    _add_discovery(search)
    _add_source(search, required=True)
    search.add_argument("--inherit-results", type=Path, help="reutilizează rezultatele comune dintr-un domeniu anterior")
    search.add_argument("--sample-rate", type=_positive, help="implicit rata nativă; resamplingul poate pierde informație")
    search.add_argument("--hop", type=_positive, default=1, help="hop rapid în eșantioane")
    search.add_argument("--slow-ms", type=float, default=30)
    search.add_argument("--decision-ms", type=float, default=30)
    analysis = search.add_mutually_exclusive_group()
    analysis.add_argument("--analysis-hop", type=_positive, help="pas matematic în eșantioane; 1 acoperă fiecare poziție")
    analysis.add_argument("--analysis-ms", type=float)
    search.add_argument("--training-mode", choices=("none", "classifier", "formula", "alignment", "joint", "joint-symbolic"))
    search.add_argument("--joint", type=_mapping, default={}, help="configurația optimizării reverse-mode")
    search.add_argument("--target", help="evaluează o singură etichetă împotriva tuturor negativelor")
    search.add_argument("--no-background-controls", action="store_true")
    search.add_argument("--windows", default="128,480", help="dimensiuni separate prin virgulă sau initial")
    search.add_argument("--window-min", type=_positive)
    search.add_argument("--window-max", type=_positive)
    search.add_argument("--window-order", choices=("all", "progressive"), default="progressive")
    search.add_argument("--window-types", default="rectangular")
    search.add_argument("--flows", default="fast,slow")
    search.add_argument("--properties", default="amplitude,phase,real,imag,observed_frequency,complex")
    search.add_argument("--channels", default="0")
    search.add_argument("--lags", default="0")
    search.add_argument("--histories", default="1")
    search.add_argument("--frequencies", default="", help="selectori fizici suplimentari, în Hz")
    search.add_argument("--bin-stride", type=_positive, default=1)
    search.add_argument("--scalars-only", action="store_true")
    search.add_argument("--full-spectra-only", action="store_true")
    search.add_argument("--alignment", action="store_true", help="adaugă traiectorii complexe aliniate, cu istoric peste o fereastră")
    search.add_argument("--operators", default="add,sub,mul,div,abs", help="operatori separați prin virgulă, indexați opțional ca take:0")
    search.add_argument("--constant-grid", help="grilă zecimală exactă MIN:MAX:PAS")
    search.add_argument("--parameters", type=int, default=0, help="numărul coeficienților AST ajustabili")
    search.add_argument("--max-components", type=_positive, default=4)
    search.add_argument("--max-nodes", type=_positive, default=7)
    search.add_argument("--depth", type=int, default=1)
    search.add_argument("--max-cost", type=_positive, default=1_000_000)
    search.add_argument("--max-ast-mb", type=_positive, default=16)
    search.add_argument("--mode", choices=("exhaustive", "adaptive", "free"), default="exhaustive")
    search.add_argument("--strategy", choices=("hybrid", "gradient", "projected-gradient", "powell"), default="hybrid")
    search.add_argument("--precision", choices=("float32", "float64"), default="float64")
    search.add_argument("--seed", type=int, default=0)
    search.add_argument("--label-aliases", type=_mapping, default={})
    search.add_argument("--augment", type=_augmentation, action="append", default=[])
    search.add_argument("--objective", type=_mapping, default={})
    search.add_argument("--acceptance", type=_mapping, default={})
    search.add_argument("--decision", choices=("auto", "quadratic", "linear"), default="auto",
                        help="regula de decizie: quadratic detectează intervale ale unei formule scalare; linear permite exportul fixed-point")
    search.add_argument("--invariance-gate", action="store_true",
                        help="respinge, înaintea clasificatorului, formulele fără relație invariantă verificată "
                             "(centroizi cu un vorbitor exclus peste șansă și test de permutare pe înregistrări)")
    search.add_argument("--label-separator", default="+",
                        help="separatorul etichetelor simultane din transcript (ex. a+i); 'none' dezactivează")
    search.add_argument("--input-scale", choices=("full_scale", "native"), default="full_scale",
                        help="full_scale aduce PCM8/16/24/32 și float la aceeași scală [-1, 1)")

    resume = commands.add_parser("resume", help="reia de la cursorul comis")
    _add_discovery(resume)
    _add_source(resume)
    resume.add_argument("--from-results", type=Path, help="reevaluează structurile arhivate în noul corpus și jurnal")
    resume.add_argument("--joint", type=_mapping, default=None,
                        help="cu --from-results: înlocuiește configurația optimizării din jurnalul vechi; "
                             "'{}' = buget, rată de învățare și patience automate (recomandat pentru jurnale 2.6.1)")
    resume.add_argument("--replay-filter", default=None,
                        help="cu --from-results: all (implicit), software_errors, inconclusive (erori software, "
                             "optimizări neconcludente și respingerile vechi cu starea inițială selectată) sau "
                             "error:TEXT (doar formulele al căror mesaj de eroare conține TEXT)")

    test = commands.add_parser("test", help="evaluează o formulă fixată pe TEST, în Float64")
    _add_run(test)
    _add_source(test)
    test.add_argument("--external", action="store_true", help="folosește întreg corpusul independent furnizat")
    test.add_argument("--signature")

    permutation = commands.add_parser("calibrate", help="controlează statistic descoperirile din VALIDATION")
    _add_run(permutation)
    _add_source(permutation)
    permutation.add_argument("--permutations", type=_positive, default=999)
    permutation.add_argument("--unit", choices=("within-speaker", "record", "source-block"), default="within-speaker")
    permutation.add_argument("--all-formulas", action="store_true", help="calculează statistica maximă a tuturor formulelor evaluate")
    permutation.add_argument("--folds", action="store_true", help="reface coeficienții leave-one-speaker/source-out")
    permutation.add_argument("--signature")

    compare = commands.add_parser("ablate", help="compară configurațiile A–F cu același corpus și buget")
    _add_discovery(compare)
    _add_source(compare)
    compare.add_argument("--source-results", type=Path, required=True)

    cross = commands.add_parser("nested", help="reia căutarea structurală în fiecare pli de dezvoltare")
    _add_run(cross)
    _add_source(cross)
    cross.add_argument("--group", choices=("speaker", "source"), default="speaker")
    cross.add_argument("--experiments", type=_positive, default=8)
    cross.add_argument("--max-folds", type=_positive)

    distill = commands.add_parser("distill", help="extrage un AST compact din scorurile unui profesor")
    _add_run(distill)
    _add_source(distill)
    distill.add_argument("--signature")
    distill.add_argument("--max-candidates", type=_positive, default=512)
    distill.add_argument("--max-terms", type=_positive, default=4)
    distill.add_argument("--output-model", type=Path)
    distill.add_argument("--experimental", action="store_true")

    bench = commands.add_parser("benchmark", help="detectează hardware și măsoară FFT batched")
    _add_hardware(bench)
    bench.add_argument("--size", type=_positive, default=512)
    bench.add_argument("--precision", choices=("float32", "float64"), default="float64")
    bench.add_argument("--repeats", type=_positive, default=3)
    bench.add_argument("--inventory-only", action="store_true")
    bench.add_argument("--pipeline", action="store_true", help="măsoară și observabilele Fourier cu AST grupat")
    bench.add_argument("--output", type=Path)
    bench.add_argument("--joint", action="store_true",
                       help="compară optimizarea comună pe corpusul sintetic dificil (TRAIN/VAL/TEST disjuncte pe vorbitori)")
    bench.add_argument("--joint-steps", type=_positive, default=20)
    bench.add_argument("--joint-formulas", default="all")
    bench.add_argument("--joint-options", default="{}", help="JSON cu suprascrieri JointConfig")

    doctor = commands.add_parser("doctor", help="verifică pe hardware-ul local traseele CUDA (PyTorch, CuPy) față de CPU Float64")
    doctor.add_argument("--device", default="auto", help="auto, cuda sau cuda:<id>")
    doctor.add_argument("--output", type=Path, default=Path("runs/doctor.json"))
    doctor.add_argument("--quick", action="store_true", help="fără antrenarea comună CPU vs CUDA")

    verify = commands.add_parser("verify", help="verifică numeric FFT și STFT reconstructibile")
    _add_hardware(verify)
    verify.add_argument("--wav", type=Path)
    verify.add_argument("--sample-rate", type=_positive)
    verify.add_argument("--size", type=_positive, default=480)
    verify.add_argument("--hop", type=_positive)
    verify.add_argument("--window", default="hann")
    verify.add_argument("--output", type=Path)

    inspect = commands.add_parser("spectrum", help="salvează o reprezentare Fourier complexă reconstructibilă")
    _add_hardware(inspect)
    inspect.add_argument("--wav", type=Path, required=True)
    inspect.add_argument("--output", type=Path, required=True)
    inspect.add_argument("--size", type=_positive, default=480)
    inspect.add_argument("--hop", type=_positive, default=120)
    inspect.add_argument("--window", default="rectangular")
    inspect.add_argument("--precision", choices=("float32", "float64"), default="float64")
    inspect.add_argument("--fft-algorithm", choices=("batched", "sliding", "auto"), default="batched",
                         help="batched: FFT directă; sliding/auto: DFT incrementală verificată (doar CPU)")

    export = commands.add_parser("export", help="exportă motorul matematic selectat")
    _add_run(export, hardware=False)
    export.add_argument("--signature")
    export.add_argument("--experimental", action="store_true", help="export diagnostic cu statutul candidatului")
    _add_source(export)
    export.add_argument("--format", choices=("json", "python", "c", "cpp", "bin", "fixed"), default="json")
    export.add_argument("--output", type=Path, required=True)
    export.add_argument("--fixed-bits", choices=(16, 24, 32), type=int, default=16)
    export.add_argument("--fixed-logit-error", type=float, default=1e-3)

    report = commands.add_parser("report", help="regenerează CSV, JSON și Markdown din jurnal")
    _add_run(report, hardware=False)

    stream = commands.add_parser("stream", help="inferență cauzală din WAV, microfon sau PCM16 pe stdin")
    stream.add_argument("--model", type=Path, required=True)
    inputs = stream.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--wav", type=Path)
    inputs.add_argument("--stdin-pcm16", action="store_true")
    inputs.add_argument("--microphone", action="store_true")
    stream.add_argument("--sample-rate", type=_positive)
    stream.add_argument("--channels", type=_positive, default=1)
    stream.add_argument("--chunk", type=_positive, default=512)
    stream.add_argument("--multilabel", action="store_true")

    speakers = commands.add_parser("speakers", help="leagă segmentele de conturile client_id din tabelele Common Voice")
    speakers.add_argument("--dataset", type=Path, required=True, help="un director foneme (transcript.txt, wav/)")
    speakers.add_argument("--common-voice", type=Path, action="append", required=True,
                          help="tabel TSV Common Voice (validated.tsv, invalidated.tsv, other.tsv ...); se poate repeta")
    speakers.add_argument("--clips", type=Path, help="clipurile originale (MP3/WAV) pentru potrivirea audio, opțional")
    speakers.add_argument("--decoder", choices=("auto", "wav", "soundfile", "ffmpeg"), default="auto")
    speakers.add_argument("--min-correlation", type=float, default=0.99)
    speakers.add_argument("--margin", type=float, default=0.05)
    speakers.add_argument("--max-candidates", type=_positive, default=200)
    speakers.add_argument("--unlinked-unit", choices=("unverified", "source_recording"), default="unverified",
                          help="unitatea declarată pentru segmentele fără client_id")
    speakers.add_argument("--report", type=Path, required=True)
    speakers.add_argument("--apply", action="store_true", help="scrie transcript.csv (cu copie de siguranță)")
    speakers.add_argument("--resplit", action="store_true",
                          help="cu --apply: golește partițiile declarate, ca persoanele să fie repartizate fără scurgeri")
    speakers.add_argument("--verify-audio", choices=("unlinked", "all"), default="unlinked",
                          help="all: verifică audio și legăturile textuale (conflict dacă audio indică alt clip)")
    speakers.add_argument("--min-match-seconds", type=float, default=0.025,
                          help="segmentele mai scurte nu se leagă doar prin audio")
    speakers.add_argument("--corpus", type=Path,
                          help="directorul corpusului construit (state.json, segments_info.csv, _work/corpus, *.TextGrid)")
    speakers.add_argument("--state-json", type=Path)
    speakers.add_argument("--segments-info", type=Path)
    speakers.add_argument("--recordings", type=Path, help="înregistrările originale (implicit <corpus>/_work/corpus)")
    speakers.add_argument("--textgrids", type=Path)
    speakers.add_argument("--segments-columns", help='JSON, de ex. {"file":"seg","recording":"src","start":"t0","end":"t1"}')
    speakers.add_argument("--time-unit", choices=("auto", "s", "ms", "samples"), default="auto")

    negatives = commands.add_parser("negatives", help="importă sunete non-vocale reale ca exemple negative")
    negatives.add_argument("--format", choices=("esc50", "fsd50k", "musan", "folder"), required=True)
    negatives.add_argument("--source", type=Path, required=True)
    negatives.add_argument("--output", type=Path, required=True)
    negatives.add_argument("--accept-license", help="licența acceptată explicit (ESC-50: 'CC BY-NC 3.0'; FSD50K: "
                           "listă de licențe exacte, de ex. 'CC0,CC-BY' (orice versiune a exact acelei licențe) sau "
                           "'CC-BY-NC-3.0' (numai acea versiune); MUSAN: musan-per-directory)")
    negatives.add_argument("--license", help="licența înregistrărilor proprii (format folder)")
    negatives.add_argument("--include-human-vocal", action="store_true",
                           help="include râs, tuse, respirație etc. ca grup separat (exclus implicit)")
    negatives.add_argument("--include-unannotated-music", action="store_true")
    negatives.add_argument("--exclude-labels", help="FSD50K: etichete excluse, separate prin virgulă (înlocuiește lista implicită)")
    negatives.add_argument("--fractions", default="0.6,0.2,0.2", help="descoperire,validare,final pentru grupurile fără partiție oficială")
    negatives.add_argument("--folds", help="ESC-50: JSON fold -> rol, implicit 1-3 descoperire, 4 validare, 5 final")
    negatives.add_argument("--sample-rate", type=_positive)
    negatives.add_argument("--chunk-seconds", type=float, default=0.0)
    negatives.add_argument("--seed", type=int, default=0)
    negatives.add_argument("--update", action="store_true", help="adaugă fișierele noi la un import existent")

    audit = commands.add_parser("dataset-audit", help="verifică identitatea, partițiile, acoperirea și negativele corpusului")
    _add_source(audit, required=True)
    audit.add_argument("--output", type=Path, required=True)
    audit.add_argument("--seed", type=int, default=0)
    audit.add_argument("--previous-audit", type=Path, action="append", default=[],
                       help="dataset-fingerprints.json (sau directorul lui) al unui corpus deja folosit; se poate repeta")
    audit.add_argument("--expect-negatives", help="categorii negative cerute, separate prin virgulă")
    audit.add_argument("--min-units", type=_positive, default=3)
    audit.add_argument("--independence-scope", choices=("all", "test"), default="all",
                       help="înregistrările comparate cu corpusurile anterioare")
    audit.add_argument("--min-overlap-seconds", type=float, default=0.08,
                       help="întinderea audio a ferestrei de comparare prin amprentă (nu durata fragmentului comun)")
    audit.add_argument("--max-ber", type=float, default=0.2, help="rata maximă de biți diferiți a unei ferestre candidat (un candidat acustic nu este dovadă)")
    audit.add_argument("--max-alignments", type=_positive, default=50,
                       help="alinieri candidate verificate pe înregistrare; peste buget, căutarea este raportată incompletă")

    measure = commands.add_parser("measure", help="etapa C: măsurători spectrale și temporale multirezoluție (RESUME)")
    _add_source(measure, required=True)
    measure.add_argument("--results", type=Path, required=True, help="directorul rezultatelor (measurements.sqlite)")
    measure.add_argument("--device", default="cpu", help="cpu, auto, cuda sau cuda:<id> (FFT prin motorul existent)")
    measure.add_argument("--config", type=_mapping, default={},
                         help='JSON cu câmpuri MeasureConfig, de ex. {"resolutions_s":[0.008,0.032],"snr_db":15}')
    measure.add_argument("--split", action="append", help="numai aceste partiții (se poate repeta)")
    measure.add_argument("--limit", type=_positive, help="numai primele N înregistrări (în ordinea deterministă)")
    measure.add_argument("--seed", type=int, default=0)
    measure.add_argument("--workers", type=_positive, default=1)
    measure.add_argument("--invalidate-changed", action="store_true",
                         help="AC-36: rândurile stocate al căror PCM s-a schimbat (selectate sau nu) sunt arhivate și "
                              "eliminate înainte de orice actualizare, apoi remăsurate când sunt selectate; fără opțiune, "
                              "RESUME este refuzat")

    measure_audit = commands.add_parser("measure-audit", help="etapa C: eroarea numerică a fiecărui descriptor pe semnale cunoscute")
    measure_audit.add_argument("--output", type=Path, required=True)
    measure_audit.add_argument("--config", type=_mapping, default={})
    measure_audit.add_argument("--case", action="append", help="numai aceste cazuri (implicit toate)")
    surface_audit = commands.add_parser("surface-audit", help="etapa C: auditul numeric al descriptorilor de suprafață, pe familii")
    surface_audit.add_argument("--output", type=Path, required=True)
    surface_audit.add_argument("--family", action="append", help="numai aceste familii (implicit toate)")

    context = commands.add_parser("context", help="etapa C: măsurători în contextul înregistrării originale (segments_info + _work/corpus)")
    context.add_argument("--dataset", type=Path, required=True, help="directorul corpusului (wav/, segments_info.csv, _work/corpus)")
    context.add_argument("--cache", type=Path, required=True, help="cache RESUME: un fișier pe înregistrare sursă")
    context.add_argument("--output", type=Path, required=True, help="tabelul descriptorilor (.npz)")
    context.add_argument("--config", type=_mapping, default={}, help="câmpuri MeasureConfig (JSON)")
    context.add_argument("--split", action="append", help="partiții măsurate (implicit train și val; TEST numai cu --allow-test)")
    context.add_argument("--mode", action="append", choices=("internal", "context", "isolated"),
                         help="moduri (implicit toate trei)")
    context.add_argument("--workers", type=_positive, default=1)
    context.add_argument("--max-sources", type=_positive)
    context.add_argument("--allow-test", action="store_true", help="numai pentru evaluarea finală, niciodată pentru descoperire")

    context_report = commands.add_parser("context-report", help="etapa C: izolat vs context și dependența de vecini (TRAIN)")
    context_report.add_argument("--table", type=Path, required=True)
    context_report.add_argument("--output", type=Path, required=True)
    context_report.add_argument("--split", action="append", help="implicit train; TEST este refuzat")
    context_report.add_argument("--match", action="append", help="numai descriptorii care conțin acest text (se poate repeta)")
    context_report.add_argument("--bootstrap", "--permutations", dest="bootstrap", type=_positive, default=999,
                                help="replici wild cluster bootstrap (ponderi Webb, ipoteza nulă impusă) pentru valoarea p")
    context_report.add_argument("--effect-bootstrap", type=int, default=400,
                                help="replici bootstrap pe unități independente pentru IC 95%% al efectului (0 = fără IC)")
    context_report.add_argument("--min-clusters", type=_positive, default=12,
                                help="unități independente informative (cu >= 2 grupuri de vecini) necesare pentru un test")
    context_report.add_argument("--min-group-clusters", type=_positive, default=5,
                                help="unități informative în care trebuie văzut un grup de vecini")
    context_report.add_argument("--cluster-by", choices=("auto", "source_client_id", "speaker_unit", "source_record_id"),
                                default="auto", help="unitatea independentă (auto = cea mai grosieră care include înregistrările)")
    context_report.add_argument("--covariate", action="append", choices=("duration", "position"),
                                help="covariabile de ajustare (implicit duration și position)")
    context_report.add_argument("--min-group", type=_positive, default=5)
    context_report.add_argument("--seed", type=int, default=0)

    context_explore = commands.add_parser("context-explore", help="etapa C: explorarea parametrilor de cercetare pe TRAIN")
    context_explore.add_argument("--dataset", type=Path, required=True)
    context_explore.add_argument("--cache", type=Path, required=True)
    context_explore.add_argument("--output", type=Path, required=True)
    context_explore.add_argument("--configs", type=_mapping, required=True,
                                 help='{"nume": {câmpuri MeasureConfig}, ...}; pragurile de fiabilitate nu pot fi relaxate')
    context_explore.add_argument("--max-sources", type=_positive, default=8)
    context_explore.add_argument("--workers", type=_positive, default=1)

    stage_d = commands.add_parser("stage-d", help="etapa D: proprietăți comune unității vs schimbări sistematice între foneme (TRAIN)")
    stage_d.add_argument("--dataset", type=Path, help="corpusul (segments_info.csv + _work/corpus); necesar dacă --events lipsește")
    stage_d.add_argument("--event-cache", type=Path, help="cache RESUME al evenimentelor (events.sqlite)")
    stage_d.add_argument("--events", type=Path, required=True,
                         help="tabelul evenimentelor (.npz): citit dacă există, altfel calculat din --dataset și salvat")
    stage_d.add_argument("--context-table", type=Path, help="tabelul C (.npz) pentru descriptorii agregați (aceleași segmente TRAIN)")
    stage_d.add_argument("--output", type=Path, required=True, help="directorul rezultatelor")
    stage_d.add_argument("--unit-mode", choices=("source_recording", "confirmed_speaker"), default="source_recording")
    stage_d.add_argument("--config", type=_mapping, default={}, help="câmpuri MeasureConfig (JSON)")
    stage_d.add_argument("--mode", action="append", choices=("internal", "context", "isolated"), help="moduri (implicit toate trei)")
    stage_d.add_argument("--workers", type=_positive, default=1)
    stage_d.add_argument("--max-sources", type=_positive)
    stage_d.add_argument("--bootstrap", type=int, default=100, help="replici bootstrap pe unități pentru IC ale ponderilor")
    stage_d.add_argument("--test-bootstrap", type=_positive, default=199, help="replici wild cluster bootstrap ale testului intra-unitate")
    stage_d.add_argument("--top", type=_positive, default=40, help="relații selectate pe unitățile de descoperire")
    stage_d.add_argument("--min-units", type=_positive, default=12)
    stage_d.add_argument("--no-cancellation", action="store_true")
    stage_d.add_argument("--no-profiles", action="store_true")
    stage_d.add_argument("--seed", type=int, default=0)
    # D10: None -> stage_d.ANALYSIS_DEFAULTS (one source of the defaults for the CLI and the library)
    stage_d.add_argument("--bootstrap-budget", type=_non_negative, default=None,
                         help="trăsături cu bootstrap + test intra-unitate pe discovery (prioritate: ponderea punctuală; implicit 1500)")
    stage_d.add_argument("--relation-budget", type=_non_negative, default=None,
                         help="relații evaluate pe discovery (registru pentru rest; implicit 6000)")
    stage_d.add_argument("--chain-budget", type=_non_negative, default=None,
                         help="noduri ale frontierei persistente a lanțurilor de evenimente (implicit 2000)")
    stage_d.add_argument("--lazy-budget", type=_non_negative, default=None,
                         help="relații ale familiilor leneșe (generator cu cursor persistent; implicit 4000)")
    stage_d.add_argument("--continue-search", type=_non_negative, default=0, metavar="N",
                         help="continuă cu încă N poziții după cursorul persistent: relații, lanțuri, familii leneșe și căile rare")
    stage_d.add_argument("--exploration", type=_fraction, default=None,
                         help="fracția din buget extrasă aleator din prioritățile mici (implicit 0.1)")
    stage_d.add_argument("--held-out-features", type=_non_negative, default=None,
                         help="trăsături alese pe discovery și reestimate pe held-out (raportate separat; implicit 200)")
    stage_d.add_argument("--group-budget", type=_non_negative, default=None,
                         help="grupuri multicomponentă examinate per segment, rezoluție și selector (registru persistent "
                              "lângă --event-cache); altă valoare decât cea a tabelului --events impune recolectarea")
    stage_d.add_argument("--recollect", action="store_true",
                         help="recalculează tabelul --events din --event-cache (evenimentele compatibile nu se remăsoară)")
    stage_d.add_argument("--held-out-independence", default=None, metavar="TEXT",
                         help="declarația independenței held-out: 'COMPROMISED: ...' sau 'INDEPENDENT: <justificare>' "
                              "(raportată ca DECLARED_INDEPENDENT, nu ca verificată); implicit COMPROMISED (D1, e0d6401)")
    stage_d.add_argument("--no-synthetic-audits", action="store_true",
                         help="numai diagnostic: fără studiile sintetice (faza devine NOT_AUDITED, nicio proprietate invariantă)")
    stage_d.add_argument("--checkpoint", type=Path, help="director checkpoint / RESUME al fazelor analizei")
    stage_d.add_argument("--coverage-min-rate", type=float, default=0.5, help="rata PRESENT minimă a unei etichete acoperite")
    stage_d.add_argument("--coverage-min-rows", type=_positive, default=5)
    stage_d.add_argument("--coverage-min-units", type=_positive, default=3)
    stage_d.add_argument("--harmonic-rounds", type=_positive, default=20, help="runde ale nulului permutat al structurii armonice")
    stage_d.add_argument("--rare-budget", type=_non_negative, default=None,
                         help="relații (familii leneșe + gramatica fără coeficienți) evaluate pe eticheta rară (cale exploratorie)")
    stage_d.add_argument("--rare-chain-budget", type=_non_negative, default=None,
                         help="lanțuri de evenimente evaluate pe eticheta rară (frontieră persistentă)")
    stage_d.add_argument("--rare-property-budget", type=_non_negative, default=None,
                         help="proprietăți evaluate pe etichetă pe calea rară (cursor persistent; implicit 20000)")
    stage_d.add_argument("--search-request", default="", metavar="ID",
                         help="identitatea cererii de căutare: aceeași cerere (bugete, --continue-search, ID) reia o "
                              "căutare întreruptă la aceeași țintă și nu reface una terminată; alt ID = cerere nouă")
    stage_d.add_argument("--accept-assumed-cache", action="store_true",
                         help="acceptă evenimente din cache-uri anterioare înregistrării producătorului "
                              "(COMPATIBLE_ASSUMED, raportat ca atare; implicit numai VERIFIED)")

    stage_d_audit = commands.add_parser("stage-d-audit", help="etapa D: auditul matematic pe efecte sintetice cunoscute")
    stage_d_audit.add_argument("--output", type=Path, required=True)
    stage_d_audit.add_argument("--seeds", type=_positive, default=5)
    stage_d_audit.add_argument("--bootstrap", type=_positive, default=60)
    stage_d_audit.add_argument("--test-bootstrap", type=_positive, default=199)
    stage_d_audit.add_argument("--calibration-sims", type=_positive, default=200,
                               help="simulări pe scenariu pentru calibrarea testului pereche (nul, AR, asimetric, ...)")

    synthetic = commands.add_parser("synth", help="generează corpusul sintetic cu raport de amplitudine cunoscut")
    synthetic.add_argument("--output", type=Path, required=True)
    synthetic.add_argument("--speakers", type=_positive, default=9)
    synthetic.add_argument("--repeats", type=_positive, default=2)
    synthetic.add_argument("--sample-rate", type=_positive, default=16000)
    synthetic.add_argument("--seed", type=int, default=0)
    synthetic.add_argument("--labels", help="etichete Unicode separate prin virgulă sau listă JSON")
    return main


def _config(args):
    sizes = INITIAL_WINDOWS if args.windows == "initial" else _csv(args.windows, int)
    sizes = window_order(sizes, args.window_min, args.window_max, args.window_order)
    constants = number_grid(args.constant_grid) if args.constant_grid else (0.0, 1.0, -1.0)
    return ResearchConfig(
        sizes=sizes, windows=_csv(args.window_types), flows=_csv(args.flows), properties=_csv(args.properties),
        channels=_csv(args.channels, int), lags=_csv(args.lags, int), histories=_csv(args.histories, int),
        frequencies=_csv(args.frequencies, float), include_vectors=not args.scalars_only,
        bin_stride=args.bin_stride, full_spectra_only=args.full_spectra_only, operators=_operators(args.operators), constants=constants, parameters=args.parameters,
        max_components=args.max_components, depth=args.depth, max_nodes=args.max_nodes, max_cost=args.max_cost,
        max_ast_bytes=args.max_ast_mb * 1024**2, mode=args.mode, strategy=args.strategy, sample_rate=args.sample_rate,
        fast_hop=args.hop, slow_ms=args.slow_ms, decision_ms=args.decision_ms, precision=args.precision,
        seed=args.seed, label_aliases=args.label_aliases, augmentations=tuple(args.augment),
        training_mode=args.training_mode or ("joint" if args.command == "train" else "formula"),
        joint=args.joint, analysis_hop=args.analysis_hop, analysis_ms=args.analysis_ms,
        target=args.target, background_controls=not args.no_background_controls,
        objective=args.objective, acceptance=args.acceptance, alignment=args.alignment,
        decision=args.decision, input_scale=args.input_scale, invariance_gate=args.invariance_gate,
        label_separator=None if args.label_separator.lower() == "none" else args.label_separator,
    )


def _print(value, file=None):
    print(json_text(value), file=sys.stdout if file is None else file, flush=True)


def utf8_streams(streams=None):
    """Write the JSON lines and messages of the CLI as UTF-8 whatever the console code page.

    Labels (IPA, Romanian diacritics) are written with ``ensure_ascii=False``;
    on Windows a redirected or piped stdout uses the ANSI code page (cp1252
    has neither ``ə`` nor ``ș``), which raised ``UnicodeEncodeError``. Streams
    that cannot be reconfigured are left unchanged. Returns the streams changed.
    """
    changed = []
    for stream in (sys.stdout, sys.stderr) if streams is None else streams:
        encoding = (getattr(stream, "encoding", None) or "").replace("_", "-").lower()
        reconfigure = getattr(stream, "reconfigure", None)
        if encoding in ("utf-8", "utf8") or not callable(reconfigure):
            continue
        try:
            reconfigure(encoding="utf-8")
        except (ValueError, OSError):
            continue
        changed.append(stream)
    return changed


def _verify(args):
    rate = args.sample_rate or 16000
    if args.wav:
        audio = resample_audio(read_audio(args.wav), args.sample_rate)
        rate, samples, pcm = audio.sample_rate, audio.samples, audio.pcm
        loss = audio.nyquist_loss_hz
        bits = audio.bits if pcm is not None and audio.scale == "full_scale" else None
    else:
        from .dataset import pcm_full_scale

        pcm = np.random.default_rng(42).integers(-32768, 32768, (rate // 3, 2), dtype=np.int16)
        samples = pcm_full_scale(pcm, 16)
        bits = 16
        loss = None
    hw = _hardware(args)
    result = reconstruction_report(samples, rate, pcm=pcm, size=args.size, hop=args.hop, window=args.window,
                                   pcm_bits=bits)
    result["input_scale"] = "full_scale" if bits else "native"
    result["discarded_band_hz"] = loss
    fft_size = max(2, args.size)
    hop = args.hop or max(1, args.size // 4)
    spec = WindowSpec(fft_size, hop, args.window)
    engine = SpectralEngine(**hw)
    result["backend"] = engine.backend.name
    if engine.backend.devices:
        anchors = np.arange(0, min(len(samples), fft_size * 4), hop)
        actual = engine.at(samples, rate, spec, anchors).coefficients
        expected = SpectralEngine(device="cpu").at(samples, rate, spec, anchors).coefficients
        result["cpu_gpu_max_absolute_difference"] = float(np.max(np.abs(actual - expected)))
    if args.output:
        write_json(args.output, result)
    _print(result)


def _spectrum(args):
    audio = read_audio(args.wav)
    spec = WindowSpec(args.size, args.hop, args.window)
    engine = SpectralEngine(precision=args.precision, algorithm=args.fft_algorithm, **_hardware(args))
    tensor = engine.stft(audio.samples, audio.sample_rate, spec)
    tensor.istft()
    full = forward_fft(audio.samples, audio.sample_rate, args.precision)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("wb") as file:
        np.savez_compressed(file, fft=full.coefficients, stft=tensor.coefficients, anchors=tensor.anchors,
                            starts=tensor.anchors - spec.offset, frequencies=tensor.frequencies,
                            sample_rate=audio.sample_rate, window=tensor.spec.window,
                            window_values=window_values(spec, args.precision), size=spec.size, hop=spec.hop,
                            alignment=spec.alignment, frames=audio.frames, channels=audio.channels,
                            bits=audio.bits, encoding=audio.encoding, precision=args.precision)
    _print({"output": str(args.output), "frames": audio.frames, "sample_rate": audio.sample_rate})


def _stream(args):
    model = load_model(args.model)
    if args.wav:
        from dataclasses import replace
        audio = resample_audio(read_audio(args.wav, model.input_scale), model.sample_rate)
        if args.multilabel:
            model = replace(model, multilabel=True)
        session = StreamingRecognizer(model, audio.sample_rate, audio.channels)
        for start in range(0, audio.frames, args.chunk):
            for item in session.push(audio.samples[start:start + args.chunk]):
                _print(item)
    else:
        from dataclasses import replace
        if args.multilabel:
            model = replace(model, multilabel=True)
        rate = args.sample_rate or model.sample_rate or 16000
        session = StreamingRecognizer(model, rate, args.channels)
        if args.microphone:
            try:
                import sounddevice as sd
            except ImportError as exc:
                raise RuntimeError("Intrarea de microfon necesită pachetul opțional sounddevice.") from exc
            try:
                with sd.RawInputStream(samplerate=rate, channels=args.channels, dtype="int16",
                                       blocksize=args.chunk) as source:
                    while True:
                        block, overflowed = source.read(args.chunk)
                        if overflowed:
                            raise RuntimeError("Microfonul a pierdut eșantioane. Fluxul temporal a fost întrerupt.")
                        for item in session.push(model.pcm_input(np.frombuffer(block, "<i2").reshape(-1, args.channels))):
                            _print(item)
            except KeyboardInterrupt:
                pass
        else:
            width = 2 * args.channels
            while block := sys.stdin.buffer.read(args.chunk * width):
                if len(block) % width:
                    raise ValueError("Ultimul bloc PCM16 este incomplet.")
                for item in session.push(model.pcm_input(np.frombuffer(block, "<i2").reshape(-1, args.channels))):
                    _print(item)
    _print({"metrics": session.metrics()}, file=sys.stderr)


def main(argv=None):
    utf8_streams()
    command = parser()
    args = command.parse_args(argv)
    if getattr(args, "overlap", None):
        from .pipeline import set_mode
        set_mode(args.overlap)
    try:
        if args.command in {"discover", "train", "resume"}:
            replay = getattr(args, "from_results", None)
            config = None
            if getattr(args, "replay_filter", None) and not replay:
                raise ValueError("--replay-filter necesită --from-results.")
            if args.command != "resume":
                config = _config(args)
            elif replay:
                if not args.dataset:
                    raise ValueError("Reevaluarea necesită --dataset cu inventarul extins.")
                with Journal(replay / "research.sqlite3") as previous:
                    config = ResearchConfig.from_saved(previous.get("config"))
                if args.joint is not None:
                    # The old joint options (for example steps=80, learning_rate=0.035, patience=4) are
                    # replaced, so the re-evaluation uses the adaptive optimizer; the domain is unchanged.
                    config = replace(config, joint=dict(args.joint))
            elif getattr(args, "joint", None) is not None:
                raise ValueError("--joint la resume necesită --from-results (un jurnal se reia cu configurația sa).")
            result = discover(args.dataset, args.results, config, experiments=args.experiments, batch_size=args.batch_size,
                              resume=args.command == "resume" and replay is None, replay=replay,
                              progress=None if args.quiet else lambda status: _print(status, file=sys.stderr),
                              inherit=getattr(args, "inherit_results", None), autotune=args.autotune,
                              fft_algorithm=args.fft_algorithm, replay_filter=getattr(args, "replay_filter", None),
                              software_error_limit=args.software_error_limit,
                              retry_software_errors=args.retry_software_errors,
                              retry_inconclusive=args.retry_inconclusive, **_hardware(args))
            _print({key: value for key, value in result.items() if key != "best"})
        elif args.command == "test":
            if args.external and not args.dataset:
                raise ValueError("Testul extern necesită --dataset.")
            result = independent_test(args.results, roots=args.dataset, external=args.external,
                                      signature=args.signature, **_hardware(args))
            _print({"status": result["status"], "synthetic_only": result["synthetic_only"],
                    "record_f1": result["report"]["per_record"]["macro_f1"], "audit": str(args.results / "independent.json")})
        elif args.command == "calibrate":
            hw = _hardware(args)
            result = calibrate(args.results, roots=args.dataset, permutations=args.permutations, unit=args.unit,
                               all_formulas=args.all_formulas, folds=args.folds, signature=args.signature, **hw)
            _print({key: value for key, value in result.items() if key != "cross_validation"})
        elif args.command == "ablate":
            from .experiments import ablate
            result = ablate(args.source_results, args.results, roots=args.dataset, experiments=args.experiments,
                            batch_size=args.batch_size, fft_algorithm=args.fft_algorithm,
                            autotune=args.autotune, **_hardware(args))
            _print({"variants": [{"variant": row["variant"], "attempts": row["attempts"],
                                  "evaluated": row["evaluated"]} for row in result["variants"]],
                    "audit": str(args.results / "ablation.json")})
        elif args.command == "nested":
            from .experiments import nested
            result = nested(args.results, roots=args.dataset, group=args.group, experiments=args.experiments,
                            max_folds=args.max_folds, **_hardware(args))
            _print({"folds": len(result["folds"]), "group": args.group,
                    "audit": str(args.results / f"nested-{args.group}.json")})
        elif args.command == "distill":
            if args.output_model and not args.experimental:
                raise ValueError("Exportul studentului cere --experimental.")
            from .experiments import extract_student
            result = extract_student(args.results, roots=args.dataset, signature=args.signature,
                                     max_candidates=args.max_candidates, max_terms=args.max_terms,
                                     output_model=args.output_model, **_hardware(args))
            _print({"status": result["status"], "audit": str(args.results / "distillation.json")})
        elif args.command == "benchmark" and args.joint:
            if args.output is None:
                raise ValueError("benchmark --joint cere --output")
            from . import jointbench
            joint_args = jointbench.arguments(argparse.ArgumentParser()).parse_args(
                ["--output", str(args.output), "--steps", str(args.joint_steps), "--formulas", args.joint_formulas,
                 "--options", args.joint_options, "--device", "cpu" if args.device == "auto" else args.device,
                 "--gpu-count", str(args.gpu_count or 1), "--threads", str(args.workers)])
            result = jointbench.run(joint_args)
            _print({name: {split: entry[split]["accuracy"] for split in ("train", "val", "test")}
                    if "train" in entry else entry for name, entry in result["formulas"].items()})
        elif args.command == "benchmark":
            result = inventory() if args.inventory_only else benchmark(size=args.size, precision=args.precision,
                                                                        repeats=args.repeats, **_hardware(args))
            if args.pipeline and not args.inventory_only:
                from .tuning import tune_pipeline
                result["pipeline"] = tune_pipeline(size=args.size, precision=args.precision, **_hardware(args))
            if args.output:
                write_json(args.output, result)
            _print(result)
        elif args.command == "doctor":
            from .doctor import run as run_doctor
            result = run_doctor(args.device, output=args.output, quick=args.quick)
            summary = {name: check.get("passed") for name, check in result["checks"].items()}
            _print({"passed": result["passed"], "checks": summary, "note": result.get("note"),
                    "torch": {key: result["torch"].get(key) for key in ("version", "cuda", "cuda_available", "arch_list")},
                    "devices": [{key: item.get(key) for key in ("name", "compute_capability", "torch_build_supports_device")}
                                for item in result["torch"].get("devices", [])],
                    "report": str(args.output)})
        elif args.command == "verify":
            _verify(args)
        elif args.command == "spectrum":
            _spectrum(args)
        elif args.command == "export":
            with Journal(args.results / "research.sqlite3") as journal:
                held = journal.get("holdout_lock", {})
                signature = args.signature or held.get("signature")
                candidate = journal.best(signature, production=not args.experimental)
                independent = journal.get("independent", {})
                if not candidate or "model" not in candidate:
                    raise ValueError("Exportul de producție cere o formulă validată independent. Folosește --experimental pentru audit.")
                status = candidate["status"]
                artifact = {"status": status, "signature": candidate["signature"], "mode": "experimental",
                            "vocabulary_digest": digest(candidate.get("vocabulary", candidate["model"]["classifier"]["labels"]))}
                if not args.experimental:
                    if (not independent.get("production_eligible") or independent.get("signature") != candidate["signature"]
                            or independent.get("model_digest") != digest(candidate["model"])):
                        raise ValueError("Dovada independentă lipsește sau se referă la alți coeficienți.")
                    config = ResearchConfig.from_saved(journal.get("config"))
                    if not held.get("external") or args.dataset:
                        dataset = load_dataset(args.dataset or journal.get("input_roots"),
                                               **config.dataset_options())
                        declared = set(dataset.labels)
                        previous_vocabulary = (set(candidate["vocabulary"]) if held.get("external")
                                               else set(journal.get("provenance")["declared_vocabulary"]))
                        if declared != previous_vocabulary:
                            raise ValueError("Inventarul s-a modificat. Reevaluează formulele cu resume --from-results.")
                    artifact.update(mode="production", vocabulary_digest=independent["vocabulary_digest"],
                                    holdout_digest=independent["holdout_digest"])
                model = replace(RecognizerModel.from_dict(candidate["model"]), artifact=artifact,
                                precision="float64" if not args.experimental else candidate["model"]["precision"])
            destination = export_model(model, args.output, args.format, experimental=args.experimental,
                                       fixed_bits=args.fixed_bits, fixed_logit_error=args.fixed_logit_error)
            _print({"output": str(destination), "signature": artifact["signature"], "status": status, "mode": artifact["mode"]})
        elif args.command == "report":
            with Journal(args.results / "research.sqlite3") as journal:
                result = journal.write_reports(args.results)
            _print({key: value for key, value in result.items() if key != "best"})
        elif args.command == "stream":
            _stream(args)
        elif args.command == "speakers":
            from .speakers import link_speakers
            result = link_speakers(args.dataset, args.common_voice, clips=args.clips, decoder=args.decoder,
                                   min_correlation=args.min_correlation, margin=args.margin,
                                   max_candidates=args.max_candidates, unlinked_unit=args.unlinked_unit,
                                   report=args.report, apply=args.apply, resplit=args.resplit,
                                   verify_audio=args.verify_audio, min_match_seconds=args.min_match_seconds,
                                   corpus=args.corpus,
                                   corpus_options={"state": args.state_json, "segments_info": args.segments_info,
                                                   "recordings": args.recordings, "textgrids": args.textgrids,
                                                   "columns": json.loads(args.segments_columns) if args.segments_columns else None,
                                                   "time_unit": args.time_unit})
            summary = {key: result[key] for key in ("segments", "linked_by_evidence", "unlinked_reasons", "notes", "persons",
                                                    "declared_split_leakage", "apply")}
            if result.get("corpus_metadata"):
                summary["corpus_metadata"] = {key: result["corpus_metadata"].get(key)
                                              for key in ("recordings", "segments", "segments_info_schema", "textgrid")}
            _print(summary)
        elif args.command == "negatives":
            from .negatives import import_negatives
            result = import_negatives(args.format, args.source, args.output, accept_license=args.accept_license,
                                      include_human_vocal=args.include_human_vocal,
                                      include_unannotated_music=args.include_unannotated_music,
                                      exclude_labels=_csv(args.exclude_labels) if args.exclude_labels else None,
                                      fractions=tuple(float(item) for item in args.fractions.split(",")),
                                      folds=json.loads(args.folds) if args.folds else None,
                                      sample_rate=args.sample_rate, chunk_seconds=args.chunk_seconds,
                                      license_text=args.license, seed=args.seed, update=args.update)
            _print({key: result.get(key) for key in ("added", "total_files", "roles", "groups_spanning_roles", "excluded",
                                                     "recovery", "rewritten_from_source", "verification")})
        elif args.command == "dataset-audit":
            from .dataset_audit import DEFAULT_EXPECTED_NEGATIVES, audit_dataset
            expected = _csv(args.expect_negatives) if args.expect_negatives else DEFAULT_EXPECTED_NEGATIVES
            result = audit_dataset(args.dataset, args.output, seed=args.seed, previous=args.previous_audit,
                                   expected_negatives=expected, min_units=args.min_units,
                                   independence_scope=args.independence_scope,
                                   min_overlap_seconds=args.min_overlap_seconds, max_ber=args.max_ber,
                                   max_alignments=args.max_alignments)
            splits = result["leakage"]["audio_across_splits"]
            _print({"identity": result["identity"], "leakage": {key: value for key, value in result["leakage"].items()
                                                                if key not in {"examples", "note", "audio_across_splits"}},
                    # N-5 (L08b): the verdict on the audio between the splits, with its reason in words
                    "audio_across_splits": {"state": splits["state"],
                                            "levels": {key: level["state"] for key, level in splits["levels"].items()},
                                            "conclusion": splits["conclusion"]["statement"]},
                    "negatives": {key: result["negatives"][key] for key in ("groups_spanning_splits",
                                                                             "missing_for_discovery", "missing_for_validation")},
                    "quality_flags": result["quality"]["flags"],
                    "previous_use": {key: result["previous_use"].get(key) for key in ("checked", "state", "scope", "records_compared",
                                                                                      "conclusion")}
                    | {"levels": [{level: info["state"] for level, info in item["levels"].items()}
                                  for item in result["previous_use"].get("comparisons", [])]}})
        elif args.command == "measure":
            from .measure_run import measure_dataset
            from .measurement import MeasureConfig
            config = MeasureConfig.from_dict(args.config)
            report = measure_dataset(args.dataset, args.results, config=config, device=args.device, splits=args.split,
                                     limit=args.limit, seed=args.seed, workers=args.workers,
                                     progress=lambda done, total, record: print(f"{done}/{total} {record}", file=sys.stderr),
                                     invalidate_changed=args.invalidate_changed)
            _print({key: report[key] for key in ("records_selected", "measured_now", "resumed_skipped", "stored_records",
                                                 "invalidated_changed_audio", "stored_payload_bytes", "this_run",
                                                 "backend", "config_key")})
        elif args.command == "measure-audit":
            from .measure_audit import write_audit
            from .measurement import MeasureConfig
            result = write_audit(args.output, MeasureConfig.from_dict(args.config), cases=args.case)
            failed = [item["check"] for item in result["checks"] if not item["passed"]]
            _print({"output": str(args.output), "cases": list(result["results"]), "checks": len(result["checks"]),
                    "passed": len(result["checks"]) - len(failed), "failed": failed})
            if failed:
                command.exit(1, "phonolab: measure-audit: some numeric checks failed\n")
        elif args.command == "surface-audit":
            from .surface_audit import write_audit as write_surface_audit
            result = write_surface_audit(args.output, families=args.family)
            _print({"output": str(args.output), "checked": result["checked"], "failed": result["failed"],
                    "failures": [f"{row['family']}:{row['signal']}:{row['descriptor']}" for row in result["failures"]]})
            if result["failed"]:
                command.exit(1, "phonolab: surface-audit: some numeric checks failed\n")
        elif args.command == "context":
            from .context import admissibility, check_modes, load_context, measure_context
            from .measurement import MeasureConfig
            # DSR-28 (L12): a repeated --mode is refused before the corpus is read and before the cache is opened
            modes = check_modes(tuple(args.mode or ("internal", "context", "isolated")))
            config = MeasureConfig.from_dict(args.config)
            corpus = load_context(args.dataset)
            table = measure_context(corpus, args.cache, config=config, splits=tuple(args.split or ("train", "val")),
                                    modes=modes, workers=args.workers,
                                    max_sources=args.max_sources, allow_test=args.allow_test,
                                    progress=lambda done, total: print(f"{done}/{total}", file=sys.stderr))
            table.save(args.output)
            _print({"output": str(args.output), "segments": len(table.meta), "descriptors": len(table.names),
                    "load": {key: value for key, value in corpus.report.items() if key not in ("examples_excluded", "label_examples")},
                    "admissibility": admissibility(corpus.segments, config)})
        elif args.command == "context-report":
            from .context import ContextTable, compare_modes, context_dependence, jsonable
            table = ContextTable.load(args.table)
            splits = tuple(args.split or ("train",))
            columns = [name for name in table.names if not args.match or any(text in name for text in args.match)]
            report = jsonable({"modes": compare_modes(table, splits=splits),
                               "context": context_dependence(table, columns, splits=splits,
                                                             bootstrap=args.bootstrap, effect_bootstrap=args.effect_bootstrap,
                                                             min_group=args.min_group, min_clusters=args.min_clusters,
                                                             min_group_clusters=args.min_group_clusters,
                                                             cluster_by=args.cluster_by,
                                                             covariates=tuple(args.covariate or ("duration", "position")),
                                                             seed=args.seed)})
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json_text(report), encoding="utf-8")
            _print({"output": str(args.output), "rows": report["modes"]["rows"], "by_mode": report["context"]["by_mode"],
                    "inference_status": report["context"]["inference_status"], "cluster_by": report["context"]["cluster_by"]})
        elif args.command == "context-explore":
            from .context import explore_parameters, load_context
            from .measurement import MeasureConfig
            configs = {name: MeasureConfig.from_dict(values) for name, values in args.configs.items()}
            rows = explore_parameters(load_context(args.dataset), args.cache, configs, max_sources=args.max_sources,
                                      workers=args.workers)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json_text(rows), encoding="utf-8")
            _print({"output": str(args.output), "rows": len(rows)})
        elif args.command == "stage-d":
            from .context import ContextTable, load_context
            from .measurement import MeasureConfig
            from .coverage import CoverageRule
            from .stage_d import (HELD_OUT_INDEPENDENCE, EventSet, StageDError, analyze as analyze_stage_d, collect_events,
                                  dataset_identity, eventset_provenance, write_report as write_stage_d)
            from .context import check_modes
            # DSR-28 (L12): a repeated --mode is refused before anything is read, collected or written (explicit
            # refusal, not deduplication: the request is answered as given or not at all)
            modes = check_modes(tuple(args.mode or ("internal", "context", "isolated")), error=StageDError)
            config = MeasureConfig.from_dict(args.config)
            eventset, stale = None, "--recollect" if args.recollect else None
            accepted = ("VERIFIED", "COMPATIBLE_ASSUMED") if args.accept_assumed_cache else ("VERIFIED",)
            # DSR-33: stage D reads TRAIN only -- the partition comes from the manifest before any PCM is read; the
            # audio of VALIDATION / TEST is never opened (the general stage B loader keeps the check of all of them)
            corpus = load_context(args.dataset, splits=("train",)) if args.dataset else None
            dataset_check = {"status": "NOT_CHECKED", "reason": "no --dataset: the event table's own provenance only"}
            if args.events.exists() and not args.recollect:
                eventset = EventSet.load(args.events)
                # D10 (requirement 16): an event table is reused only when its provenance is verified and it was
                # derived with the requested configuration, modes, sources and group budget; D11: and from the
                # requested dataset (PCM of every source, segments, labels, metadata, partitions)
                prov, stats = eventset_provenance(eventset), eventset.stats or {}
                if prov["status"] not in accepted:
                    stale = f"provenance {prov['status']}"
                elif stats.get("config_key") != config.key():
                    stale = "configuration differs"
                elif list(stats.get("modes") or []) != list(modes):
                    stale = "modes differ"
                elif stats.get("max_sources") != args.max_sources:
                    stale = "max-sources differs"
                elif stats.get("group_budget") != args.group_budget:
                    stale = "group budget differs"
                elif corpus is not None:
                    identity = dataset_identity(corpus, max_sources=args.max_sources)
                    dataset_check = {"status": "VERIFIED" if identity["digest"] == stats.get("dataset_digest")
                                     else "DATASET_DIFFERS", **identity}
                    if dataset_check["status"] != "VERIFIED":
                        stale = "dataset differs (PCM, segments, labels, metadata or partitions)"
                if stale:
                    eventset = None
            if eventset is None:
                if not args.dataset or not args.event_cache:
                    raise ValueError("--dataset and --event-cache are needed to compute the events"
                                     + (f" ({args.events}: {stale})" if stale else ""))
                if stale:
                    print(f"{args.events}: {stale} -> collected again from the event cache", file=sys.stderr)
                eventset = collect_events(corpus, args.event_cache, config=config, modes=modes,
                                          workers=args.workers, max_sources=args.max_sources,
                                          group_budget=args.group_budget,
                                          progress=lambda done, total: print(f"{done}/{total}", file=sys.stderr))
                args.events.parent.mkdir(parents=True, exist_ok=True)
                eventset.save(args.events)
                # DSR-25 (L17): the analysis reads the archive just written, through the same content check as a
                # reused one -- a fresh and a reused event table give the same provenance (content VERIFIED)
                eventset = EventSet.load(args.events)
                dataset_check = {"status": "COLLECTED_FROM_DATASET", "digest": (eventset.stats or {}).get("dataset_digest")}
            independence = args.held_out_independence or HELD_OUT_INDEPENDENCE
            if not (independence.startswith("COMPROMISED:") or (independence.startswith("INDEPENDENT:")
                                                                 and independence.split(":", 1)[1].strip())):
                raise ValueError("--held-out-independence must be 'COMPROMISED: ...' or 'INDEPENDENT: <justification>'")
            table = ContextTable.load(args.context_table) if args.context_table else None
            report = analyze_stage_d(eventset, context_table=table, unit_mode=args.unit_mode, bootstrap=args.bootstrap,
                                     test_bootstrap=args.test_bootstrap, top=args.top, min_units=args.min_units,
                                     workers=args.workers, seed=args.seed, cancel=not args.no_cancellation,
                                     profiles=not args.no_profiles, bootstrap_budget=args.bootstrap_budget,
                                     relation_budget=args.relation_budget, exploration=args.exploration,
                                     relation_advance=args.continue_search, chain_budget=args.chain_budget,
                                     lazy_budget=args.lazy_budget, held_out_independence=independence,
                                     synthetic_audits=not args.no_synthetic_audits,
                                     provenance="require_or_assumed" if args.accept_assumed_cache else "require",
                                     rare_property_budget=args.rare_property_budget, search_request=args.search_request,
                                     held_out_features=args.held_out_features, checkpoint=args.checkpoint,
                                     coverage_rule=CoverageRule(args.coverage_min_rate, args.coverage_min_rows,
                                                                args.coverage_min_units),
                                     harmonic_rounds=args.harmonic_rounds, rare_budget=args.rare_budget,
                                     rare_chain_budget=args.rare_chain_budget,
                                     progress=lambda name, info: print(f"{name}: {info}", file=sys.stderr))
            report["dataset_check"] = dataset_check
            paths = write_stage_d(report, args.output)
            _print({"output": str(args.output), "status": report["status"], "evidence": report["evidence"],
                    "rows": report["rows"], "files": sorted(paths)})
        elif args.command == "stage-d-audit":
            from .stage_d_audit import write_audit as write_stage_d_audit
            result = write_stage_d_audit(args.output, seeds=args.seeds, bootstrap=args.bootstrap, test_bootstrap=args.test_bootstrap,
                                         calibration_sims=args.calibration_sims)
            _print({"output": str(args.output), "checked": result["checked"], "failed": result["failed"],
                    "estimation_errors": result["estimation_errors"]})
            if result["failed"]:
                command.exit(1, "phonolab: stage-d-audit: some checks failed\n")
        elif args.command == "synth":
            labels = None
            if args.labels:
                labels = json.loads(args.labels) if args.labels.lstrip().startswith("[") else _csv(args.labels)
            path = make_synthetic_dataset(args.output, speakers=args.speakers, repeats=args.repeats,
                                          sample_rate=args.sample_rate, seed=args.seed, labels=labels)
            _print({"output": str(path), "synthetic": True})
    except DatasetError as exc:
        for issue in exc.issues:
            _print(vars(issue), file=sys.stderr)
        command.exit(2, f"phonolab: {exc}\n")
    except (ValueError, RuntimeError, ArithmeticError, MemoryError, OSError) as exc:
        command.exit(2, f"phonolab: {exc}\n")
    return 0
