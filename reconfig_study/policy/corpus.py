"""Real MNIST images and Audio MNIST recordings for the live demo.

MNIST is the standard idx set. Audio MNIST is the spoken-digit corpus from
soerenab/AudioMNIST (48 kHz wav). A small balanced subset is cached under
data/ so the window can draw and play it.
"""

from __future__ import annotations

import gzip
import random
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import spectrogram

ROOT = Path(__file__).resolve().parents[1] / "data"
MNIST_DIR = ROOT / "mnist"
AUDIO_DIR = ROOT / "audio_mnist"

MNIST_URLS = {
    "train-images-idx3-ubyte.gz": "https://ossci-datasets.s3.amazonaws.com/mnist/train-images-idx3-ubyte.gz",
    "train-labels-idx1-ubyte.gz": "https://ossci-datasets.s3.amazonaws.com/mnist/train-labels-idx1-ubyte.gz",
    "t10k-images-idx3-ubyte.gz": "https://ossci-datasets.s3.amazonaws.com/mnist/t10k-images-idx3-ubyte.gz",
    "t10k-labels-idx1-ubyte.gz": "https://ossci-datasets.s3.amazonaws.com/mnist/t10k-labels-idx1-ubyte.gz",
}

AUDIO_BASE = "https://raw.githubusercontent.com/soerenab/AudioMNIST/master/data"
TRAIN_PER_CLASS = 8
TEST_PER_CLASS = 4
AUDIO_TRAIN = ("01", range(TRAIN_PER_CLASS))
AUDIO_TEST = ("02", range(TEST_PER_CLASS))


class Sample:
    def __init__(
        self,
        dataset: str,
        index: int,
        label: int,
        grid: list[list[int]],
        features: tuple[float, ...],
        evidence: int,
        audio_path: str | None = None,
        duration_ms: int = 0,
        wave: tuple[float, ...] = (),
    ):
        self.dataset = dataset
        self.index = index
        self.label = label
        self.grid = grid
        self.features = features
        self.evidence = evidence
        self.audio_path = audio_path
        self.duration_ms = duration_ms
        self.wave = wave

    @property
    def height(self) -> int:
        return len(self.grid)

    @property
    def width(self) -> int:
        return len(self.grid[0]) if self.grid else 0


def _download(url: str, dest: Path, note) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size > 1000:
        return
    note(f"Downloading {dest.name}")
    req = urllib.request.Request(url, headers={"User-Agent": "snn-study"})
    with urllib.request.urlopen(req, timeout=60) as response:
        dest.write_bytes(response.read())


def _idx_images(path: Path) -> np.ndarray:
    raw = gzip.open(path, "rb").read()
    count = int.from_bytes(raw[4:8], "big")
    return np.frombuffer(raw, dtype=np.uint8, offset=16).reshape(count, 28, 28)


def _idx_labels(path: Path) -> np.ndarray:
    raw = gzip.open(path, "rb").read()
    return np.frombuffer(raw, dtype=np.uint8, offset=8).copy()


def _balanced(images: np.ndarray, labels: np.ndarray, per_class: int, seed: int) -> list[tuple[np.ndarray, int]]:
    rng = np.random.RandomState(seed)
    picked = []
    for label in range(10):
        ids = np.flatnonzero(labels == label)
        choice = rng.choice(ids, size=per_class, replace=False)
        for index in choice:
            picked.append((images[index], int(label)))
    order = list(range(len(picked)))
    random.Random(seed).shuffle(order)
    return [picked[i] for i in order]


def _mnist_split(which: str, per_class: int, seed: int, evidence_base: int, note) -> list[Sample]:
    for name, url in MNIST_URLS.items():
        _download(url, MNIST_DIR / name, note)
    prefix = "train" if which == "train" else "t10k"
    images = _idx_images(MNIST_DIR / f"{prefix}-images-idx3-ubyte.gz")
    labels = _idx_labels(MNIST_DIR / f"{prefix}-labels-idx1-ubyte.gz")
    samples = []
    for index, (image, label) in enumerate(_balanced(images, labels, per_class, seed)):
        grid = image.astype(int).tolist()
        features = tuple(float(pixel) / 255.0 for pixel in image.reshape(-1))
        samples.append(Sample(
            "MNIST", index, label, grid, features, evidence_base + label,
        ))
    return samples


def _audio_jobs(speaker: str, indices: range) -> list[tuple[str, Path]]:
    jobs = []
    for digit in range(10):
        for index in indices:
            name = f"{digit}_{speaker}_{index}.wav"
            jobs.append((f"{AUDIO_BASE}/{speaker}/{name}", AUDIO_DIR / speaker / name))
    return jobs


def _ensure_audio(note) -> None:
    jobs = _audio_jobs(*AUDIO_TRAIN) + _audio_jobs(*AUDIO_TEST)
    pending = [(url, dest) for url, dest in jobs if not (dest.is_file() and dest.stat().st_size > 1000)]
    if not pending:
        return
    note(f"Downloading {len(pending)} Audio MNIST recordings")

    def fetch(item: tuple[str, Path]) -> str:
        url, dest = item
        dest.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "snn-study"})
        with urllib.request.urlopen(req, timeout=60) as response:
            dest.write_bytes(response.read())
        return dest.name

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(fetch, item) for item in pending]
        done = 0
        for future in as_completed(futures):
            future.result()
            done += 1
            if done % 20 == 0 or done == len(pending):
                note(f"Audio MNIST {done}/{len(pending)}")


def _resize(values: np.ndarray, rows: int, cols: int) -> np.ndarray:
    out = np.zeros((rows, cols), dtype=np.float64)
    freq, time = values.shape
    for i in range(rows):
        r0 = int(i * freq / rows)
        r1 = max(r0 + 1, int((i + 1) * freq / rows))
        for j in range(cols):
            c0 = int(j * time / cols)
            c1 = max(c0 + 1, int((j + 1) * time / cols))
            out[i, j] = values[r0:r1, c0:c1].mean()
    return out


def _spectrogram(path: Path) -> tuple[list[list[int]], tuple[float, ...], int, tuple[float, ...]]:
    rate, wav = wavfile.read(path)
    if wav.ndim > 1:
        wav = wav[:, 0]
    wav = wav.astype(np.float32)
    peak = float(np.max(np.abs(wav))) or 1.0
    wav = wav / peak
    duration_ms = int(1000 * len(wav) / rate)
    step = max(1, len(wav) // 180)
    drawn = wav[::step][:180]
    _freq, _time, power = spectrogram(wav, fs=rate, nperseg=512, noverlap=384)
    shown = _resize(np.log1p(power), 32, 48)
    scale = float(shown.max()) or 1.0
    grid = (np.clip(shown / scale, 0, 1) * 255).astype(int).tolist()
    bands = _resize(np.log1p(power), 32, 1).ravel()
    band_scale = float(bands.max()) or 1.0
    features = tuple(float(v) / band_scale for v in bands)
    return grid, features, duration_ms, tuple(float(v) for v in drawn)


def _audio_split(speaker: str, indices: range, evidence_base: int) -> list[Sample]:
    rows = []
    for digit in range(10):
        for index in indices:
            path = AUDIO_DIR / speaker / f"{digit}_{speaker}_{index}.wav"
            grid, features, duration_ms, wave = _spectrogram(path)
            rows.append((path, digit, grid, features, duration_ms, wave))
    random.Random(11).shuffle(rows)
    samples = []
    for index, (path, label, grid, features, duration_ms, wave) in enumerate(rows):
        samples.append(Sample(
            "Audio MNIST", index, label, grid, features, evidence_base + label,
            audio_path=str(path), duration_ms=duration_ms, wave=wave,
        ))
    return samples


def build_pools(note=None) -> dict[str, dict[str, list[Sample]]]:
    say = note or (lambda message: print(message, flush=True))
    say("Loading MNIST")
    mnist = {
        "train": _mnist_split("train", TRAIN_PER_CLASS, 7, 16, say),
        "test": _mnist_split("test", TEST_PER_CLASS, 9, 16, say),
    }
    say("Loading Audio MNIST")
    _ensure_audio(say)
    audio = {
        "train": _audio_split(AUDIO_TRAIN[0], AUDIO_TRAIN[1], 40),
        "test": _audio_split(AUDIO_TEST[0], AUDIO_TEST[1], 40),
    }
    say("Corpora ready")
    return {"MNIST": mnist, "Audio MNIST": audio}
