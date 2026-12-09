"""Training pipeline for PashuMitra's 4 Veterinary AI Models.

Trains and persists:
1. TriageNet (PyTorch MLP) - 8-class veterinary clinical pathology classifier
2. AcousticRespirationNet (PyTorch 1D-CNN) - PashuSuno respiratory & cough classifier
3. VisionLesionCNN (PyTorch 2D-CNN) - Dual-head optical lesion + thermal pyrexia estimator
4. SahayakNLP (TF-IDF + LogisticRegression) - Trilingual EN/HI/MR clinical assistant intent model
"""

from __future__ import annotations

import json
import pickle
import random
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline
from torch.utils.data import DataLoader, TensorDataset

from .models_def import (
    ACOUSTIC_CLASSES,
    DISEASE_CLASSES,
    SYMPTOM_IDS,
    VISION_CLASSES,
    AcousticRespirationNet,
    TriageNet,
    VisionLesionCNN,
    extract_acoustic_features,
    extract_triage_features,
)

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"


def set_seed(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


# ─────────────────────────────────────────────────────────────────────────────
# 1. Clinical Triage Dataset & Training
# ─────────────────────────────────────────────────────────────────────────────
def generate_triage_dataset(n_per_class: int = 320) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(42)
    X_list: list[np.ndarray] = []
    y_list: list[int] = []

    # Profiles per disease index in DISEASE_CLASSES
    profiles = {
        0: dict(temp=(104.0, 1.0), milk=(65, 18), syms={"fever": 0.96, "mouth_ulcers": 0.94, "milk_drop": 0.92, "frothy_salivation": 0.95, "lameness": 0.72}, vis="vesicular_lesion"),
        1: dict(temp=(103.5, 0.9), milk=(42, 15), syms={"fever": 0.90, "nodular_lesions": 0.96, "swollen_lymph": 0.85, "milk_drop": 0.65}, vis="nodular_lesion"),
        2: dict(temp=(105.2, 0.8), milk=(55, 18), syms={"fever": 0.95, "respiratory_grunt": 0.90, "frothy_salivation": 0.60, "swollen_lymph": 0.75}, ac="stridor"),
        3: dict(temp=(103.6, 0.9), milk=(35, 14), syms={"fever": 0.85, "respiratory_grunt": 0.95, "milk_drop": 0.50}, ac="brd"),
        4: dict(temp=(102.8, 0.8), milk=(70, 15), syms={"milk_drop": 0.96, "fever": 0.60}, vis="udder_inflammation"),
        5: dict(temp=(101.8, 0.6), milk=(40, 15), syms={"respiratory_grunt": 0.75, "lameness": 0.25}),
        6: dict(temp=(102.6, 0.7), milk=(30, 12), syms={"fever": 0.65, "lameness": 0.55, "swollen_lymph": 0.50}),
        7: dict(temp=(101.2, 0.5), milk=(5, 6), syms={}),
    }

    species_choices = ["Bovine / Cattle", "Murrah Buffalo", "Sheep / Goat", "Swine"]

    for cls_idx, prof in profiles.items():
        for _ in range(n_per_class):
            species = species_choices[int(rng.integers(0, len(species_choices)))]
            temp = float(np.clip(rng.normal(*prof["temp"]), 99.5, 107.2))
            milk = float(np.clip(rng.normal(*prof["milk"]), 0.0, 98.0))
            syms = []
            for sid in SYMPTOM_IDS:
                p = prof["syms"].get(sid, 0.04)
                if rng.random() < p:
                    syms.append(sid)
            # Ensure key pathognomonic marker isn't accidentally empty for symptomatic classes
            if cls_idx == 0 and "mouth_ulcers" not in syms and rng.random() < 0.7:
                syms.append("mouth_ulcers")
            if cls_idx == 1 and "nodular_lesions" not in syms:
                syms.append("nodular_lesions")
            if cls_idx == 7:
                syms = [s for s in syms if rng.random() < 0.15]

            ac = prof.get("ac") if rng.random() < 0.75 else None
            vis = prof.get("vis") if rng.random() < 0.75 else None
            vec = extract_triage_features(species, temp, milk, syms, ac, vis)
            X_list.append(vec)
            y_list.append(cls_idx)

    return np.stack(X_list), np.array(y_list, dtype=np.int64)


def train_triage_model() -> dict:
    X, y = generate_triage_dataset(320)
    X_tr, X_val, y_tr, y_val = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

    train_ds = TensorDataset(torch.from_numpy(X_tr), torch.from_numpy(y_tr))
    train_dl = DataLoader(train_ds, batch_size=64, shuffle=True)

    model = TriageNet(in_features=X.shape[1], num_classes=len(DISEASE_CLASSES))
    opt = torch.optim.AdamW(model.parameters(), lr=3e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=35)
    crit = nn.CrossEntropyLoss()

    best_acc = 0.0
    best_state = None
    final_loss = 0.0

    for _epoch in range(35):
        model.train()
        epoch_loss = 0.0
        for xb, yb in train_dl:
            opt.zero_grad()
            logits = model(xb)
            loss = crit(logits, yb)
            loss.backward()
            opt.step()
            epoch_loss += float(loss.item()) * len(xb)
        sched.step()
        final_loss = epoch_loss / len(X_tr)

        model.eval()
        with torch.no_grad():
            preds = model(torch.from_numpy(X_val)).argmax(dim=1).numpy()
            acc = float(accuracy_score(y_val, preds))
            if acc >= best_acc:
                best_acc = acc
                best_state = {k: v.clone() for k, v in model.state_dict().items()}

    torch.save(best_state or model.state_dict(), MODELS_DIR / "triage_net.pt")
    return {
        "model": "TriageNet (PyTorch MLP)",
        "samples": int(len(X)),
        "classes": len(DISEASE_CLASSES),
        "epochs": 35,
        "val_accuracy": round(best_acc * 100, 2),
        "final_loss": round(final_loss, 4),
    }


# ─────────────────────────────────────────────────────────────────────────────
# 2. PashuSuno Bio-Acoustic Dataset & Training
# ─────────────────────────────────────────────────────────────────────────────
def synthesize_bio_acoustic_wave(pattern: str, rng: np.random.Generator, sr: int = 8000, duration: float = 0.5) -> np.ndarray:
    t = np.linspace(0, duration, int(sr * duration), endpoint=False, dtype=np.float32)
    noise = rng.normal(0, 0.08, size=t.shape).astype(np.float32)

    if pattern == "brd":
        # Bronchial wheeze (~840 Hz + harmonic 1680 Hz + crackle bursts)
        f0 = rng.uniform(790, 900)
        sig = 0.65 * np.sin(2 * np.pi * f0 * t) + 0.35 * np.sin(2 * np.pi * (f0 * 2.0) * t)
        # Intermittent crackles
        crackles = (rng.random(len(t)) > 0.985).astype(np.float32) * rng.uniform(0.6, 1.3, size=len(t))
        env = 0.6 + 0.4 * np.sin(2 * np.pi * 4.0 * t)
        return (sig * env + crackles + noise).astype(np.float32)
    if pattern == "stridor":
        # Tracheal stridor (~620 Hz + AM modulation)
        f0 = rng.uniform(570, 670)
        mod = 0.5 + 0.5 * np.sin(2 * np.pi * 12.0 * t)
        sig = 0.75 * np.sin(2 * np.pi * f0 * t) * mod + 0.25 * np.sin(2 * np.pi * (f0 * 1.5) * t)
        return (sig + noise * 0.9).astype(np.float32)
    if pattern == "cough_fmd":
        # Pharyngeal respiratory grunt (~470 Hz + low-freq pulses)
        f0 = rng.uniform(430, 520)
        burst = np.exp(-((t - 0.25) ** 2) / 0.008)
        sig = 0.8 * np.sin(2 * np.pi * f0 * t) * burst + 0.3 * np.sin(2 * np.pi * 220 * t)
        return (sig + noise).astype(np.float32)
    # Normal vesicular respiration (~280-330 Hz soft airflow)
    f0 = rng.uniform(260, 340)
    breath_env = 0.5 + 0.5 * np.sin(2 * np.pi * 1.8 * t)
    sig = 0.55 * np.sin(2 * np.pi * f0 * t) * breath_env
    return (sig + noise * 0.6).astype(np.float32)


def train_acoustic_model() -> dict:
    rng = np.random.default_rng(101)
    bands_list, meta_list, y_list = [], [], []

    for cls_idx, pat in enumerate(ACOUSTIC_CLASSES):
        for _ in range(300):
            wave = synthesize_bio_acoustic_wave(pat, rng)
            bands, meta, _ = extract_acoustic_features(wave)
            bands_list.append(bands)
            meta_list.append(meta)
            y_list.append(cls_idx)

    Xb = np.stack(bands_list)
    Xm = np.stack(meta_list)
    y = np.array(y_list, dtype=np.int64)

    idx = np.arange(len(y))
    tr_idx, val_idx = train_test_split(idx, test_size=0.2, random_state=42, stratify=y)

    train_ds = TensorDataset(torch.from_numpy(Xb[tr_idx]), torch.from_numpy(Xm[tr_idx]), torch.from_numpy(y[tr_idx]))
    train_dl = DataLoader(train_ds, batch_size=48, shuffle=True)

    model = AcousticRespirationNet()
    opt = torch.optim.AdamW(model.parameters(), lr=3e-3, weight_decay=1e-4)
    crit = nn.CrossEntropyLoss()

    best_acc = 0.0
    best_state = None
    final_loss = 0.0

    for _epoch in range(30):
        model.train()
        total_loss = 0.0
        for b, m, yb in train_dl:
            opt.zero_grad()
            logits = model(b, m)
            loss = crit(logits, yb)
            loss.backward()
            opt.step()
            total_loss += float(loss.item()) * len(yb)
        final_loss = total_loss / len(tr_idx)

        model.eval()
        with torch.no_grad():
            preds = model(torch.from_numpy(Xb[val_idx]), torch.from_numpy(Xm[val_idx])).argmax(dim=1).numpy()
            acc = float(accuracy_score(y[val_idx], preds))
            if acc >= best_acc:
                best_acc = acc
                best_state = {k: v.clone() for k, v in model.state_dict().items()}

    torch.save(best_state or model.state_dict(), MODELS_DIR / "acoustic_net.pt")
    return {
        "model": "PashuSuno AcousticRespirationNet (PyTorch 1D-CNN)",
        "samples": int(len(y)),
        "classes": len(ACOUSTIC_CLASSES),
        "epochs": 30,
        "val_accuracy": round(best_acc * 100, 2),
        "final_loss": round(final_loss, 4),
    }


# ─────────────────────────────────────────────────────────────────────────────
# 3. Optical & FLIR Thermal Vision CNN Training
# ─────────────────────────────────────────────────────────────────────────────
def synthesize_lesion_patch(cls_name: str, rng: np.random.Generator, size: int = 64) -> tuple[np.ndarray, float]:
    """Generate synthetic 3-channel 64x64 livestock tissue image + pyrexia temp (°F)."""
    # Base coat / mucosa tone
    img = np.zeros((3, size, size), dtype=np.float32)
    yy, xx = np.mgrid[0:size, 0:size]

    if cls_name == "vesicular_lesion":
        # Dark coat/muzzle with bright inflamed erythematous/vesicular mucosal patches
        img[0] = rng.uniform(0.35, 0.50)
        img[1] = rng.uniform(0.22, 0.34)
        img[2] = rng.uniform(0.20, 0.30)
        cx, cy = int(rng.integers(20, 44)), int(rng.integers(20, 44))
        for _ in range(int(rng.integers(2, 5))):
            vx = cx + int(rng.integers(-8, 9))
            vy = cy + int(rng.integers(-8, 9))
            rad = rng.uniform(4.5, 9.0)
            blob = np.exp(-(((xx - vx) ** 2 + (yy - vy) ** 2) / (2 * rad * rad)))
            img[0] += 0.48 * blob
            img[1] += 0.18 * blob
            img[2] += 0.10 * blob
        temp_f = float(rng.uniform(104.2, 106.0))
    elif cls_name == "nodular_lesion":
        # Hide with discrete firm raised nodules across grid
        img[0] = rng.uniform(0.25, 0.38)
        img[1] = rng.uniform(0.22, 0.35)
        img[2] = rng.uniform(0.18, 0.28)
        for _ in range(int(rng.integers(4, 9))):
            nx, ny = int(rng.integers(10, 54)), int(rng.integers(10, 54))
            rad = rng.uniform(2.5, 4.5)
            nod = np.exp(-(((xx - nx) ** 2 + (yy - ny) ** 2) / (2 * rad * rad)))
            img[0] += 0.30 * nod
            img[1] += 0.24 * nod
            img[2] += 0.20 * nod
        temp_f = float(rng.uniform(103.2, 104.8))
    elif cls_name == "udder_inflammation":
        # Generalized hot red/pink swelling gradient
        img[0] = rng.uniform(0.55, 0.72)
        img[1] = rng.uniform(0.25, 0.38)
        img[2] = rng.uniform(0.25, 0.38)
        cx, cy = int(rng.integers(22, 42)), int(rng.integers(22, 42))
        glow = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * 16.0 * 16.0)))
        img[0] += 0.30 * glow
        temp_f = float(rng.uniform(103.0, 104.5))
    else:
        # Healthy smooth muzzle / coat
        img[0] = rng.uniform(0.22, 0.36)
        img[1] = rng.uniform(0.20, 0.34)
        img[2] = rng.uniform(0.18, 0.30)
        temp_f = float(rng.uniform(100.8, 102.0))

    img += rng.normal(0, 0.04, size=img.shape).astype(np.float32)
    img = np.clip(img, 0.0, 1.0)
    return img, temp_f


def train_vision_model() -> dict:
    rng = np.random.default_rng(202)
    imgs, y_cls, y_temp = [], [], []

    for cls_idx, cls_name in enumerate(VISION_CLASSES):
        for _ in range(280):
            patch, temp_f = synthesize_lesion_patch(cls_name, rng)
            imgs.append(patch)
            y_cls.append(cls_idx)
            y_temp.append(temp_f)

    X = np.stack(imgs)
    yc = np.array(y_cls, dtype=np.int64)
    yt = np.array(y_temp, dtype=np.float32)

    idx = np.arange(len(yc))
    tr_idx, val_idx = train_test_split(idx, test_size=0.2, random_state=42, stratify=yc)

    train_ds = TensorDataset(torch.from_numpy(X[tr_idx]), torch.from_numpy(yc[tr_idx]), torch.from_numpy(yt[tr_idx]))
    train_dl = DataLoader(train_ds, batch_size=32, shuffle=True)

    model = VisionLesionCNN()
    opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=1e-4)
    ce_loss = nn.CrossEntropyLoss()
    mse_loss = nn.MSELoss()

    best_acc = 0.0
    best_state = None
    final_loss = 0.0

    for _epoch in range(22):
        model.train()
        tot = 0.0
        for xb, ycb, ytb in train_dl:
            opt.zero_grad()
            logits, pred_t, _ = model(xb)
            loss = ce_loss(logits, ycb) + 0.1 * mse_loss(pred_t, ytb)
            loss.backward()
            opt.step()
            tot += float(loss.item()) * len(ycb)
        final_loss = tot / len(tr_idx)

        model.eval()
        with torch.no_grad():
            logits_v, _, _ = model(torch.from_numpy(X[val_idx]))
            preds = logits_v.argmax(dim=1).numpy()
            acc = float(accuracy_score(yc[val_idx], preds))
            if acc >= best_acc:
                best_acc = acc
                best_state = {k: v.clone() for k, v in model.state_dict().items()}

    torch.save(best_state or model.state_dict(), MODELS_DIR / "vision_cnn.pt")
    return {
        "model": "VisionLesionCNN (PyTorch 2D-CNN + Thermal)",
        "samples": int(len(yc)),
        "classes": len(VISION_CLASSES),
        "epochs": 22,
        "val_accuracy": round(best_acc * 100, 2),
        "final_loss": round(final_loss, 4),
    }


# ─────────────────────────────────────────────────────────────────────────────
# 4. Multilingual AI Pashu Sahayak NLP Classifier
# ─────────────────────────────────────────────────────────────────────────────
SAHAYAK_CORPUS: dict[str, list[str]] = {
    "fmd": [
        "cow has mouth blisters and ropy salivation",
        "hoof ulcers lameness fever drooling saliva",
        "vesicles on tongue and interdigital cleft milk drop",
        "buffalo stopped eating mouth sores fever 105",
        "foot and mouth disease symptoms check",
        "गाय के मुंह में छाले और लार टपक रही है",
        "खुरपका मुंहपका के लक्षण तेज बुखार और लार",
        "भैंस के पैरों और जीभ पर छाले दूध कम हो गया",
        "गाय को बुखार है मुंह से झाग आ रहा है",
        "गायच्या तोंडात फोड आणि लाळ गळत आहे",
        "खुरपका मुखपका लक्षणे ताप खुरांमध्ये जखमा",
        "म्हशीच्या तोंडावर फोड दूध अचानक कमी झाले",
        "muh me chhale aur laar aa rahi hai bukhar",
        "khurpaka muhpaka fmd symptoms",
    ],
    "lsd": [
        "skin has nodular lumps 2 to 5 cm all over body",
        "lumpy skin disease suspect swelling lymph nodes",
        "circular nodules on neck and back fever cow",
        "skin bumps bursts wounds flies on cattle",
        "गाय की त्वचा पर गांठें निकल आई हैं लंपी",
        "शरीर पर 2-5 सेमी की गांठ और बुखार लंपी रोग",
        "मवेशी की खाल पर सूजन और गांठें",
        "गायीच्या अंगावर गाठी आल्या आहेत लंपी त्वचा रोग",
        "त्वचेवर गोलाकार गाठी आणि ताप",
        "twacha par gathe lumpy skin disease",
    ],
    "bloat": [
        "severe stomach bloat left flank distended gas",
        "cow belly swollen hard drum sound difficulty breathing",
        "acute rumen tympanites cattle gas distress",
        "पेट में गंभीर अफारा और गैस फूलना",
        "गाय का बायां पेट बहुत फूल गया है सांस लेने में दिक्कत",
        "पोटात तीव्र गॅस आणि पोटफुगी जनावराचे पोट फुगले",
        "डाव्या बाजूचे पोट फुगले आहे अफारा",
        "pet ful gaya hai afara gas bloat",
    ],
    "mastitis": [
        "swollen udder with blood and clots in milk",
        "hot painful teat mastitis udder infection",
        "milk watery flakes yellow color udder hard",
        "थन में सूजन और दूध में खून के थक्के थनैला",
        "गाय के थन में दर्द सूजन और फटा दूध मैस्टाइटिस",
        "कासेला सूज आणि दुधात रक्ताच्या गुठळ्या कासदाह",
        "सडातून गाठीचे दूध येत आहे कास गरम आहे",
        "than me sujan aur doodh me khoon thanaila",
    ],
    "hs": [
        "throat swelling high fever respiratory grunt hemorrhagic septicemia",
        "gurgling breathing neck edema sudden monsoon fever buffalo",
        "गलघोंटू गले में सूजन तेज बुखार सांस में घरघराहट",
        "भैंस के गले में सूजन मानसून बुखार",
        "घटसर्प गळ्याला सूज तीव्र ताप श्वास घेण्यास त्रास",
        "galghontu gale me sujan hs disease",
    ],
    "brd": [
        "coughing nasal discharge pneumonia wheezing breathing",
        "calf coughing fast breathing lung infection",
        "गाय को खांसी और नाक से पानी सांस की बीमारी निमोनिया",
        "बछड़े को खांसी और तेज सांस",
        "जनावरांना खोकला आणि श्वासोच्छवासाचा त्रास न्यूमोनिया",
        "khansi aur saans lene me dikkat cough brd",
    ],
    "vaccination": [
        "when should i give fmd vaccine booster schedule",
        "vaccination calendar cattle buffalo hs bq brucellosis",
        "टीकाकरण कब करवाना है एफएमडी वैक्सीन की तारीख",
        "लसीकरण वेळापत्रक आणि बूस्टर डोस माहिती",
        "vaccine kab lagwaye tikakaran",
    ],
    "withdrawal": [
        "milk withdrawal period after antibiotic injection mrl safety",
        "can we sell milk after oxytetracycline or ceftiofur",
        "एंटीबायोटिक इंजेक्शन के बाद दूध कब तक नहीं बेचना है",
        "औषध दिल्यानंतर दूध किती दिवस डेअरीला घालू नये",
        "dawai ke baad doodh kab nikalna chahiye",
    ],
    "general": [
        "hello namaste help me check animal health",
        "helpline number 1962 veterinary doctor contact",
        "नमस्ते पशु की देखभाल और डॉक्टर से संपर्क",
        "नमस्कार पशुवैद्यकीय मदत आणि हेल्पलाइन क्रमांक",
        "normal temperature of cow cattle vitals",
    ],
}


def train_sahayak_nlp() -> dict:
    texts: list[str] = []
    labels: list[str] = []

    for intent, samples in SAHAYAK_CORPUS.items():
        for s in samples:
            texts.append(s)
            labels.append(intent)
            # Light augmentation: lowercase & partial phrasing
            words = s.split()
            if len(words) >= 4:
                texts.append(" ".join(words[: len(words) - 1]))
                labels.append(intent)
                texts.append(" ".join(words[1:]))
                labels.append(intent)

    X_tr, X_val, y_tr, y_val = train_test_split(texts, labels, test_size=0.2, random_state=42, stratify=labels)

    pipeline = Pipeline([
        (
            "features",
            FeatureUnion([
                ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
                ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True)),
            ]),
        ),
        ("clf", LogisticRegression(max_iter=1000, C=4.0)),
    ])
    pipeline.fit(X_tr, y_tr)
    val_preds = pipeline.predict(X_val)
    acc = float(accuracy_score(y_val, val_preds))

    # Refit on full corpus for production deployment
    pipeline.fit(texts, labels)
    with open(MODELS_DIR / "sahayak_nlp.pkl", "wb") as f:
        pickle.dump(pipeline, f)

    return {
        "model": "SahayakNLP (Multilingual TF-IDF + LogisticRegression)",
        "samples": len(texts),
        "classes": len(SAHAYAK_CORPUS),
        "epochs": 1,
        "val_accuracy": round(acc * 100, 2),
        "final_loss": 0.0,
    }


def run_all_training() -> dict:
    set_seed(42)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    print("[AI-TRAIN] 1/4 Training TriageNet (PyTorch MLP)...")
    r_triage = train_triage_model()
    print(f"   -> {r_triage['val_accuracy']}% val acc")

    print("[AI-TRAIN] 2/4 Training PashuSuno AcousticRespirationNet (PyTorch 1D-CNN)...")
    r_acoustic = train_acoustic_model()
    print(f"   -> {r_acoustic['val_accuracy']}% val acc")

    print("[AI-TRAIN] 3/4 Training VisionLesionCNN (PyTorch 2D-CNN + Thermal)...")
    r_vision = train_vision_model()
    print(f"   -> {r_vision['val_accuracy']}% val acc")

    print("[AI-TRAIN] 4/4 Training SahayakNLP (EN/HI/MR Intent Model)...")
    r_nlp = train_sahayak_nlp()
    print(f"   -> {r_nlp['val_accuracy']}% val acc")

    report = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "status": "TRAINED_AND_READY",
        "framework": f"PyTorch {torch.__version__} + scikit-learn",
        "models": {
            "triage": r_triage,
            "acoustic": r_acoustic,
            "vision": r_vision,
            "sahayak_nlp": r_nlp,
        },
    }
    (MODELS_DIR / "training_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("[AI-TRAIN] All 4 models trained and saved to", MODELS_DIR)
    return report


if __name__ == "__main__":
    run_all_training()
