"""PyTorch neural architectures and feature extractors for PashuMitra AI Bio-Defense."""

from __future__ import annotations

import numpy as np
import torch
import torch.nn as nn

DISEASE_CLASSES = [
    "Foot-and-Mouth Disease (FMD) Serotype O / A",
    "Lumpy Skin Disease (LSD) Capripoxvirus",
    "Hemorrhagic Septicemia (HS)",
    "Bovine Respiratory Disease (BRD) Complex",
    "Clinical Bovine Mastitis",
    "Acute Bovine Tympanites (Bloat)",
    "Bovine Brucellosis",
    "Healthy / Non-Infectious Observation",
]

SPECIES_LIST = [
    "Bovine / Cattle",
    "Murrah Buffalo",
    "Sheep / Goat",
    "Swine",
]

SYMPTOM_IDS = [
    "fever",
    "mouth_ulcers",
    "milk_drop",
    "frothy_salivation",
    "nodular_lesions",
    "lameness",
    "respiratory_grunt",
    "swollen_lymph",
]

ACOUSTIC_CLASSES = ["brd", "stridor", "cough_fmd", "normal"]

VISION_CLASSES = [
    "vesicular_lesion",
    "nodular_lesion",
    "udder_inflammation",
    "healthy_tissue",
]


class TriageNet(nn.Module):
    """Multi-layer perceptron for veterinary clinical symptom & vitals triage."""

    def __init__(self, in_features: int = 16, num_classes: int = len(DISEASE_CLASSES)) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_features, 64),
            nn.BatchNorm1d(64),
            nn.SiLU(),
            nn.Dropout(0.15),
            nn.Linear(64, 64),
            nn.BatchNorm1d(64),
            nn.SiLU(),
            nn.Dropout(0.1),
            nn.Linear(64, 32),
            nn.SiLU(),
            nn.Linear(32, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class AcousticRespirationNet(nn.Module):
    """Spectral feature neural classifier for PashuSuno bio-acoustic respiratory analysis."""

    def __init__(self, in_features: int = 36, num_classes: int = len(ACOUSTIC_CLASSES)) -> None:
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv1d(1, 16, kernel_size=3, padding=1),
            nn.BatchNorm1d(16),
            nn.GELU(),
            nn.Conv1d(16, 32, kernel_size=3, padding=1),
            nn.BatchNorm1d(32),
            nn.GELU(),
            nn.AdaptiveAvgPool1d(8),
            nn.Flatten(),
        )
        self.head = nn.Sequential(
            nn.Linear(32 * 8 + 4, 64),
            nn.ReLU(),
            nn.Dropout(0.15),
            nn.Linear(64, num_classes),
        )

    def forward(self, spectrum_32: torch.Tensor, meta_4: torch.Tensor) -> torch.Tensor:
        x = self.conv(spectrum_32.unsqueeze(1))
        combined = torch.cat([x, meta_4], dim=1)
        return self.head(combined)


class VisionLesionCNN(nn.Module):
    """Dual-head 2D CNN for optical lesion classification & thermal pyrexia estimation."""

    def __init__(self, num_classes: int = len(VISION_CLASSES)) -> None:
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 16, kernel_size=3, padding=1),
            nn.BatchNorm2d(16),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(16, 32, kernel_size=3, padding=1),
            nn.BatchNorm2d(32),
            nn.ReLU(),
            nn.MaxPool2d(2),
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.BatchNorm2d(64),
            nn.ReLU(),
            nn.AdaptiveAvgPool2d((4, 4)),
        )
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(64 * 4 * 4, 96),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(96, num_classes),
        )
        self.temp_regressor = nn.Sequential(
            nn.Flatten(),
            nn.Linear(64 * 4 * 4, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
        )

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        fmap = self.features(x)
        logits = self.classifier(fmap)
        temp_f = self.temp_regressor(fmap).squeeze(-1)
        return logits, temp_f, fmap


def extract_triage_features(
    species: str,
    temperature_f: float,
    milk_drop_pct: float,
    symptoms: list[str],
    acoustic_pattern: str | None = None,
    vision_class: str | None = None,
) -> np.ndarray:
    """Encode clinical input into a fixed 16-dim normalized float32 feature vector."""
    species_idx = 0
    s_low = (species or "").lower()
    if "buffalo" in s_low or "murrah" in s_low:
        species_idx = 1
    elif "sheep" in s_low or "goat" in s_low or "caprine" in s_low:
        species_idx = 2
    elif "swine" in s_low or "pig" in s_low:
        species_idx = 3

    species_norm = species_idx / 3.0
    temp_norm = np.clip((float(temperature_f) - 99.0) / 8.0, 0.0, 1.5)
    milk_norm = np.clip(float(milk_drop_pct) / 100.0, 0.0, 1.0)

    sym_set = set(symptoms or [])
    sym_vec = [1.0 if sid in sym_set else 0.0 for sid in SYMPTOM_IDS]

    # Auxiliary multimodal signals (5 dims -> total 16 dims)
    ac_brd = 1.0 if acoustic_pattern == "brd" else 0.0
    ac_stridor = 1.0 if acoustic_pattern == "stridor" else 0.0
    vis_vesic = 1.0 if vision_class == "vesicular_lesion" else 0.0
    vis_nodule = 1.0 if vision_class == "nodular_lesion" else 0.0
    vis_udder = 1.0 if vision_class == "udder_inflammation" else 0.0

    vec = [species_norm, temp_norm, milk_norm] + sym_vec + [
        ac_brd, ac_stridor, vis_vesic, vis_nodule, vis_udder
    ]
    return np.array(vec, dtype=np.float32)


def extract_acoustic_features(signal: np.ndarray, sample_rate: int = 8000) -> tuple[np.ndarray, np.ndarray, float]:
    """Compute 32 log-spaced FFT spectral bands + 4 summary stats + dominant frequency (Hz)."""
    sig = np.asarray(signal, dtype=np.float32)
    if sig.size < 64:
        sig = np.pad(sig, (0, 64 - sig.size))
    sig = sig - np.mean(sig)
    peak = np.max(np.abs(sig))
    if peak > 1e-6:
        sig = sig / peak

    window = np.hanning(len(sig))
    fft_mag = np.abs(np.fft.rfft(sig * window))
    freqs = np.fft.rfftfreq(len(sig), d=1.0 / sample_rate)

    # Focus on 60 Hz .. 3500 Hz bio-acoustic band
    mask = (freqs >= 60.0) & (freqs <= 3500.0)
    band_freqs = freqs[mask]
    band_mag = fft_mag[mask]
    if band_mag.size == 0:
        band_freqs = freqs
        band_mag = fft_mag

    dom_freq = float(band_freqs[int(np.argmax(band_mag))]) if band_mag.size > 0 else 300.0

    edges = np.linspace(60.0, 3500.0, 33)
    bands = np.zeros(32, dtype=np.float32)
    for idx in range(32):
        m = (band_freqs >= edges[idx]) & (band_freqs < edges[idx + 1])
        if np.any(m):
            bands[idx] = float(np.mean(band_mag[m]))
    bands = np.log1p(bands)
    max_b = float(np.max(bands))
    if max_b > 1e-6:
        bands = bands / max_b

    # Summary stats: dominant freq norm, spectral centroid norm, zero-crossing rate, high/low ratio
    centroid = float(np.sum(band_freqs * band_mag) / (np.sum(band_mag) + 1e-6))
    zcr = float(np.mean(np.abs(np.diff(np.signbit(sig)))))
    low_e = float(np.sum(bands[:8]) + 1e-6)
    high_e = float(np.sum(bands[8:20]))
    meta = np.array(
        [
            np.clip(dom_freq / 2000.0, 0.0, 1.5),
            np.clip(centroid / 2000.0, 0.0, 1.5),
            np.clip(zcr * 5.0, 0.0, 1.5),
            np.clip(high_e / low_e, 0.0, 3.0) / 3.0,
        ],
        dtype=np.float32,
    )
    return bands, meta, dom_freq
