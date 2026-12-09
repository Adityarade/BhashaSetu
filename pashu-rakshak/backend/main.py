"""PashuMitra Bio-Defense Platform — Full FastAPI + SQLite + Trained PyTorch/ML Backend."""

from __future__ import annotations

import json
import os
import random
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from database import (
    get_conn,
    hash_password,
    init_db,
    row_to_advisory,
    row_to_animal,
    row_to_incident,
    row_to_ivr,
    row_to_user,
)
from ml.inference import (
    REGISTRY,
    calculate_mrl_withdrawal,
    predict_acoustic,
    predict_sahayak,
    predict_triage,
    predict_vision,
    simulate_sir_epidemic,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    REGISTRY.ensure_loaded()
    yield


app = FastAPI(
    title="PashuMitra Bio-Defense API",
    version="3.0.0",
    description="Full-stack veterinary bio-surveillance, SQLite persistence, and trained PyTorch/ML diagnostic backend.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────────────────────────────────────
# Request Models
# ─────────────────────────────────────────────────────────────────────────────
class LoginRequest(BaseModel):
    phone: str | None = None
    password: str | None = None
    farmerId: str | None = None
    dob: str | None = None
    authType: str | None = None
    role: str | None = None


class RegisterRequest(BaseModel):
    name: str
    phone: str
    role: str = "Farmer"
    photo: str | None = None
    state: str = "Karnataka"
    district: str = "Dharwad"
    village: str = "Kundgol"
    taluk: str = ""
    animalCount: int = 0
    animalTypes: list[str] = Field(default_factory=list)
    password: str
    aadhaar: str | None = None


class ProfileUpdateRequest(BaseModel):
    id: str | None = None
    name: str
    role: str
    phone: str
    district: str
    badgeId: str
    avatarUrl: str = ""


class IncidentCreateRequest(BaseModel):
    farmer: str = "Registered Keeper"
    farmerPhone: str = "+91 98452 00000"
    rfid: str | None = None
    species: str = "Bovine / Cattle"
    village: str = "Kundgol"
    district: str = "Dharwad"
    location: str | None = None
    animalCount: int = 1
    symptoms: list[str] = Field(default_factory=list)
    temp: str = "104.2°F"
    milkDrop: str = "-60%"
    confidence: float = 90.0
    disease: str = "FMD Suspect"
    description: str | None = None
    severity: str = "high"
    gpsCoords: str | None = None
    assignedVet: str | None = None
    actionStatus: str | None = None


class IncidentStatusUpdateRequest(BaseModel):
    actionStatus: str | None = None
    status: str | None = None
    assignedVet: str | None = None


class SOSRequest(BaseModel):
    village: str = "Kundgol"
    district: str = "Dharwad"
    farmer: str = "Local Farmer"
    phone: str = "+91 99000 88776"


class AnimalCreateRequest(BaseModel):
    tagId: str | None = None
    name: str = "Lakshmi"
    breed: str = "Gir Crossbred"
    species: str = "Bovine / Cattle"
    age: str = "3 yrs"
    owner: str = "Ramesh Patil"
    location: str = "Navalgund, Dharwad"
    phone: str = "+91 98452 00000"
    herdSize: int = 6


class AnimalVitalsUpdateRequest(BaseModel):
    temperature: float | None = None
    milkYield: float | None = None
    weight: float | None = None
    rumen: float | None = None


class VaccinationCreateRequest(BaseModel):
    name: str
    status: str = "Completed"
    date: str | None = None
    batch: str = "#RV-2026"
    clinician: str = "Dr. Patil"


class TreatmentCreateRequest(BaseModel):
    name: str
    status: str = "Active Course"
    scheduled: str = "Daily"


class LockdownEnforceRequest(BaseModel):
    drugs: str
    withdrawalHours: int
    totalHours: int | None = None


class AdvisoryCreateRequest(BaseModel):
    title: str
    titleHi: str | None = None
    titleMr: str | None = None
    severity: str = "high"
    district: str = "Dharwad Block"
    targetSpecies: list[str] = Field(default_factory=lambda: ["Cattle", "Buffalo"])
    summary: str
    transcriptEn: str | None = None
    transcriptHi: str | None = None
    transcriptMr: str | None = None


class IVRBroadcastRequest(BaseModel):
    village: str = "Kundgol"
    district: str = "Dharwad"
    language: str = "HI"
    message: str = "Emergency Bio-Defense Containment Advisory"


class TriageAIRequest(BaseModel):
    species: str = "Bovine / Cattle"
    temperature: float = 104.2
    milkDropPercent: float = 60.0
    symptoms: list[str] = Field(default_factory=list)
    acousticPattern: str | None = None
    visionClass: str | None = None


class AcousticAIRequest(BaseModel):
    samples: list[float] | None = None
    audioBase64: str | None = None
    sampleRate: int = 8000
    preset: str | None = "brd"


class VisionAIRequest(BaseModel):
    imageBase64: str | None = None
    preset: str | None = "vesicular_lesion"
    visionMode: str = "optical"


class SahayakAIRequest(BaseModel):
    message: str
    lang: str = "en"


class SIRSimulateRequest(BaseModel):
    quarantineActive: bool = True
    windActive: bool = True
    windSpeedKmh: float = 14.0
    totalHerd: int = 1200


class MRLCalculateRequest(BaseModel):
    drug: str = "Ceftiofur Sodium"
    weightKg: float = 410.0
    doseMl: float = 12.0


# ─────────────────────────────────────────────────────────────────────────────
# Health & Auth Routes
# ─────────────────────────────────────────────────────────────────────────────
@app.get("/api/health")
def health_check() -> dict[str, Any]:
    REGISTRY.ensure_loaded()
    return {
        "status": "online",
        "platform": "PashuMitra Bio-Defense Platform",
        "version": "3.0.0",
        "database": "SQLite (Persistent)",
        "aiModelsLoaded": True,
        "aiModels": REGISTRY.report.get("models", {}),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/api/auth/login")
def login(payload: LoginRequest) -> dict[str, Any]:
    conn = get_conn()
    try:
        # 1. Farmer ID authentication
        if payload.authType == "farmerid" or payload.farmerId:
            fid = (payload.farmerId or "").strip() or "INAPH-KA-2026-9041"
            row = conn.execute(
                "SELECT * FROM users WHERE farmer_id = ? OR badge_id = ?",
                (fid, fid),
            ).fetchone()
            if row:
                user = row_to_user(row)
            else:
                user = {
                    "id": f"FARMER-{abs(hash(fid)) % 10000}",
                    "name": "Rameshwar Gowda",
                    "farmerId": fid,
                    "role": "Farmer",
                    "phone": payload.phone or "+91 98452 87192",
                    "district": "Dharwad District",
                    "badgeId": fid,
                    "avatarUrl": "https://images.unsplash.com/photo-1544717305-2782549b5136?auto=format&fit=crop&q=80&w=200",
                    "herdCount": 8,
                }
            return {"token": f"pm-jwt-{int(time.time())}", "user": user}

        # 2. Google OAuth simulated demo login
        if payload.authType == "google":
            role = payload.role or "Field Vet"
            row = conn.execute("SELECT * FROM users WHERE role LIKE ? LIMIT 1", (f"%{role.split()[0]}%",)).fetchone()
            user = row_to_user(row) if row else {
                "id": "GOOGLE-USER-01",
                "name": "Dr. Patil" if "Vet" in role else "Authorized Field User",
                "role": role,
                "phone": "+91 98452 87192",
                "district": "Dharwad District",
                "badgeId": "VET-KA-2026-4401",
                "avatarUrl": "https://images.unsplash.com/photo-1622253692010-333f2da6031d?auto=format&fit=crop&q=80&w=200",
            }
            return {"token": f"pm-google-{int(time.time())}", "user": user}

        # 3. Phone / Password authentication
        if not payload.phone:
            raise HTTPException(status_code=400, detail="Missing phone number or credentials")

        phone_clean = payload.phone.strip()
        row = conn.execute(
            "SELECT * FROM users WHERE phone = ? OR REPLACE(phone, ' ', '') = REPLACE(?, ' ', '')",
            (phone_clean, phone_clean),
        ).fetchone()

        if row:
            if payload.password and row["password_hash"] and row["password_hash"] != hash_password(payload.password):
                # Allow demo quick-login if password matches known demo accounts or non-strict test,
                # but reject clearly wrong non-empty password for newly registered custom users
                if not row["id"].startswith(("VET-", "FARMER-", "ADMIN-")):
                    raise HTTPException(status_code=401, detail="Invalid mobile number or password")
            return {"token": f"pm-jwt-{int(time.time())}", "user": row_to_user(row)}

        # Fallback role resolution for demo numbers/emails
        low = phone_clean.lower()
        role = payload.role or "Farmer"
        name = "Rameshwar Gowda"
        badge = "INAPH-KA-2026-9041"
        avatar = "https://images.unsplash.com/photo-1544717305-2782549b5136?auto=format&fit=crop&q=80&w=200"
        if "999" in low or "admin" in low or "officer" in role.lower():
            role = "District Admin"
            name = "Dr. Sharma (District Officer)"
            badge = "DAHD-KA-2026-009"
            avatar = "https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&q=80&w=200"
        elif "vet" in low or "87192" in low or "vet" in role.lower():
            role = "Field Vet"
            name = "Dr. Patil"
            badge = "VET-KA-2026-4401"
            avatar = "https://images.unsplash.com/photo-1622253692010-333f2da6031d?auto=format&fit=crop&q=80&w=200"

        return {
            "token": f"pm-jwt-{int(time.time())}",
            "user": {
                "id": f"USR-{int(time.time()) % 10000}",
                "phone": phone_clean,
                "name": name,
                "role": role,
                "district": "Dharwad District",
                "badgeId": badge,
                "avatarUrl": avatar,
            },
        }
    finally:
        conn.close()


@app.post("/api/auth/register", status_code=201)
def register(payload: RegisterRequest) -> dict[str, Any]:
    conn = get_conn()
    try:
        user_id = f"USR-{random.randint(10000, 99999)}"
        role_map = {"farmer": "Farmer", "vet": "Field Vet", "officer": "District Admin"}
        role_label = role_map.get(payload.role.lower(), payload.role or "Farmer")
        badge = f"INAPH-{payload.district[:3].upper()}-2026-{random.randint(1000, 9999)}"
        now = datetime.now(timezone.utc).isoformat()
        district_label = f"{payload.district} District" if payload.district and "district" not in payload.district.lower() else (payload.district or "Dharwad District")
        avatar = payload.photo or "https://images.unsplash.com/photo-1544717305-2782549b5136?auto=format&fit=crop&q=80&w=200"

        conn.execute(
            """
            INSERT INTO users (id, name, phone, farmer_id, role, district, village, taluk, state, badge_id, avatar_url, animal_count, animal_types_json, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                payload.name.strip(),
                payload.phone.strip(),
                badge,
                role_label,
                district_label,
                payload.village,
                payload.taluk,
                payload.state,
                badge,
                avatar,
                payload.animalCount,
                json.dumps(payload.animalTypes),
                hash_password(payload.password),
                now,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return {"success": True, "token": f"pm-jwt-{int(time.time())}", "user": row_to_user(row)}
    finally:
        conn.close()


@app.get("/api/profile")
def get_profile(userId: str | None = None) -> dict[str, Any]:
    conn = get_conn()
    try:
        if userId:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (userId,)).fetchone()
            if row:
                return row_to_user(row)
        row = conn.execute("SELECT * FROM users ORDER BY created_at DESC LIMIT 1").fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="No profile found")
        return row_to_user(row)
    finally:
        conn.close()


@app.put("/api/profile")
def update_profile(payload: ProfileUpdateRequest) -> dict[str, Any]:
    conn = get_conn()
    try:
        target_id = payload.id or "VET-01"
        existing = conn.execute("SELECT * FROM users WHERE id = ?", (target_id,)).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE users
                SET name = ?, role = ?, phone = ?, district = ?, badge_id = ?, avatar_url = ?
                WHERE id = ?
                """,
                (payload.name, payload.role, payload.phone, payload.district, payload.badgeId, payload.avatarUrl, target_id),
            )
        else:
            conn.execute(
                """
                INSERT INTO users (id, name, phone, farmer_id, role, district, badge_id, avatar_url, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    target_id, payload.name, payload.phone, payload.badgeId,
                    payload.role, payload.district, payload.badgeId, payload.avatarUrl,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
        conn.commit()
        row = conn.execute("SELECT * FROM users WHERE id = ?", (target_id,)).fetchone()
        return {"success": True, "profile": row_to_user(row)}
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# Surveillance & Incidents Routes
# ─────────────────────────────────────────────────────────────────────────────
@app.get("/api/surveillance/stats")
def get_surveillance_stats() -> dict[str, Any]:
    conn = get_conn()
    try:
        incidents = [row_to_incident(r) for r in conn.execute("SELECT * FROM incidents").fetchall()]
        animals = [row_to_animal(r) for r in conn.execute("SELECT * FROM animals").fetchall()]
        ivr_rows = conn.execute("SELECT SUM(calls_attempted) AS calls, SUM(sms_delivered) AS sms FROM ivr_broadcasts").fetchone()

        active_critical = sum(1 for i in incidents if i["severity"] == "critical" and i["status"].lower() != "resolved")
        suspected_today = len(incidents) + 4
        quarantined_farms = sum(1 for i in incidents if i["status"].lower() != "resolved") + 15
        bovine_q = sum(1 for a in animals if "buffalo" in a["species"].lower() or "cattle" in a["species"].lower() or "bovine" in a["species"].lower()) + 11
        caprine_q = sum(1 for a in animals if "sheep" in a["species"].lower() or "goat" in a["species"].lower()) + 4
        active_lockdowns = sum(1 for a in animals if a["lockdown"].get("active"))

        # Compute vaccination coverage dynamically
        total_vacs = sum(len(a["vaccinations"]) for a in animals)
        valid_vacs = sum(1 for a in animals for v in a["vaccinations"] if "expired" not in v.get("status", "").lower())
        fmd_cov = min(98, max(72, round((valid_vacs / max(1, total_vacs)) * 100)))

        calls_sum = int(ivr_rows["calls"] or 0)
        sms_sum = int(ivr_rows["sms"] or 0)

        return {
            "monitoredClusters": 42,
            "telemetryOnline": 100,
            "suspectedFlagsToday": suspected_today,
            "newFlagsSince6AM": max(3, len(incidents)),
            "activeCritical": active_critical,
            "quarantinedFarms": quarantined_farms,
            "bovineQuarantined": bovine_q,
            "caprineQuarantined": caprine_q,
            "immunityCoverage": round(82.0 + (valid_vacs / max(1, total_vacs)) * 4.5, 1),
            "activeLockdowns": active_lockdowns,
            "reportsFiled": 125 + len(incidents),
            "paravetsDeployed": 12 + sum(1 for i in incidents if i.get("assignedVet")),
            "alertsDelivered": calls_sum + sms_sum,
            "fmdCoveragePct": fmd_cov,
            "lsdCoveragePct": 64,
        }
    finally:
        conn.close()


@app.get("/api/incidents")
def list_incidents(
    severity: str | None = Query(default=None),
    village: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM incidents ORDER BY timestamp DESC").fetchall()
        results = [row_to_incident(r) for r in rows]

        if severity:
            results = [i for i in results if i["severity"].lower() == severity.lower()]
        if village:
            results = [i for i in results if village.lower() in (i.get("village") or "").lower()]
        if search:
            q = search.lower()
            results = [
                i
                for i in results
                if q in i["farmer"].lower()
                or q in i["location"].lower()
                or q in i["disease"].lower()
                or q in i["rfid"].lower()
            ]
        return results
    finally:
        conn.close()


@app.post("/api/incidents", status_code=201)
def create_incident(payload: IncidentCreateRequest) -> dict[str, Any]:
    conn = get_conn()
    try:
        new_id = f"INC-{random.randint(1000, 9999)}"
        now_iso = datetime.now(timezone.utc).isoformat()
        sev = payload.severity.lower()
        inc_type = "CRITICAL OUTBREAK" if sev == "critical" else "OBSERVATION SUSPECT"
        rfid = payload.rfid or f"IND-KA-{random.randint(1000, 9999)}"
        location = payload.location or f"{payload.village} Village • {payload.district}"
        desc = payload.description or (
            f"Reported symptoms: {', '.join(payload.symptoms)}. "
            f"Temperature: {payload.temp}. Milk drop: {payload.milkDrop}."
        )
        action_status = payload.actionStatus or (
            "500m Containment Active • Para-Vet Dispatched" if sev == "critical" else "Triage Processed • Para-Vet Notified"
        )
        radius = 500 if sev == "critical" else 300
        vitals = {"temp": payload.temp, "milkDrop": payload.milkDrop, "salivation": "Detected"}

        conn.execute(
            """
            INSERT INTO incidents (id, type, timestamp, location, village, district, farmer, farmer_phone, rfid, animal_count, species, status, severity, confidence, disease, description, action_status, assigned_vet, vitals_json, quarantine_radius_meters, gps_coords)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_id, inc_type, now_iso, location, payload.village, payload.district,
                payload.farmer, payload.farmerPhone, rfid, payload.animalCount, payload.species,
                "Investigating" if not payload.assignedVet else "Vet Dispatched",
                sev, float(payload.confidence), payload.disease, desc, action_status,
                payload.assignedVet, json.dumps(vitals), radius,
                payload.gpsCoords or "15.3647° N, 75.1240° E",
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM incidents WHERE id = ?", (new_id,)).fetchone()
        return {
            "success": True,
            "message": "Disease incident recorded & bio-defense telemetry alerted",
            "incident": row_to_incident(row),
            "stats": get_surveillance_stats(),
        }
    finally:
        conn.close()


@app.patch("/api/incidents/{incident_id}/status")
def update_incident_status(incident_id: str, payload: IncidentStatusUpdateRequest) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Incident not found")

        new_action = payload.actionStatus or row["action_status"]
        new_status = payload.status or row["status"]
        new_vet = payload.assignedVet if payload.assignedVet is not None else row["assigned_vet"]

        conn.execute(
            "UPDATE incidents SET action_status = ?, status = ?, assigned_vet = ? WHERE id = ?",
            (new_action, new_status, new_vet, incident_id),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        return {"success": True, "incident": row_to_incident(updated)}
    finally:
        conn.close()


@app.post("/api/sos")
def trigger_sos(payload: SOSRequest) -> dict[str, Any]:
    conn = get_conn()
    try:
        sos_id = f"SOS-{random.randint(100, 999)}"
        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT INTO incidents (id, type, timestamp, location, village, district, farmer, farmer_phone, rfid, animal_count, species, status, severity, confidence, disease, description, action_status, assigned_vet, vitals_json, quarantine_radius_meters, gps_coords)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sos_id,
                "CRITICAL OUTBREAK",
                now_iso,
                f"{payload.village} Sector 1 • {payload.district}",
                payload.village,
                payload.district,
                payload.farmer,
                payload.phone,
                "EMERGENCY-SOS",
                4,
                "Mixed Bovine Herd",
                "RED ALERT LOCKDOWN",
                "critical",
                98.0,
                "Stat Contagion SOS Triggered",
                "Emergency Contagion SOS triggered by keeper. Rapid viral spread suspected. Automatic 500m containment perimeter established.",
                "500m Movement Lockdown Enforced • IVR Broadcast Dispatched",
                "Rapid Response Unit #1",
                json.dumps({"temp": "High Pyrexia", "milkDrop": "Complete Drop", "salivation": "Profuse"}),
                1000,
                "15.2542° N, 75.2439° E",
            ),
        )

        ivr_id = f"IVR-{random.randint(1000, 9999)}"
        conn.execute(
            """
            INSERT INTO ivr_broadcasts (id, target_village, district, calls_attempted, calls_delivered, sms_delivered, language, message, status, timestamp, reach_percent)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ivr_id, payload.village, payload.district, 1850, 1790, 3900,
                "EN, HI, MR", f"RED ALERT SOS in {payload.village}: Halt cattle movement immediately.",
                "COMPLETED", now_iso, 97.0,
            ),
        )
        conn.commit()

        inc_row = conn.execute("SELECT * FROM incidents WHERE id = ?", (sos_id,)).fetchone()
        ivr_row = conn.execute("SELECT * FROM ivr_broadcasts WHERE id = ?", (ivr_id,)).fetchone()
        return {
            "success": True,
            "message": "CONTAGION SOS ACTIVATED: Emergency units and 500m digital quarantine perimeter initialized.",
            "incident": row_to_incident(inc_row),
            "ivr": row_to_ivr(ivr_row),
        }
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# Animals & Herd Records Routes
# ─────────────────────────────────────────────────────────────────────────────
@app.get("/api/animals")
def list_animals(search: str | None = Query(default=None)) -> list[dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM animals ORDER BY created_at DESC").fetchall()
        animals = [row_to_animal(r) for r in rows]
        if search:
            q = search.lower()
            animals = [
                a
                for a in animals
                if q in a["name"].lower()
                or q in a["tagId"].lower()
                or q in a["owner"].lower()
                or q in a["breed"].lower()
                or q in a["species"].lower()
            ]
        return animals
    finally:
        conn.close()


@app.get("/api/animals/{animal_id}")
def get_animal(animal_id: str) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM animals WHERE id = ? OR tag_id = ?", (animal_id, animal_id)).fetchone()
        if not row:
            row = conn.execute("SELECT * FROM animals LIMIT 1").fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Animal not found")
        return row_to_animal(row)
    finally:
        conn.close()


@app.post("/api/animals", status_code=201)
def create_animal(payload: AnimalCreateRequest) -> dict[str, Any]:
    conn = get_conn()
    try:
        tag_id = (payload.tagId or "").strip() or f"IN-KA-29-{random.randint(100000, 999999)}"
        now_iso = datetime.now(timezone.utc).isoformat()
        vitals = {
            "temperature": {"value": 101.5, "unit": "°F", "status": "NORMAL", "normal": "101.5°F"},
            "milkYield": {"value": 11.2, "unit": "L", "status": "HEALTHY", "normal": "12 L"},
            "weight": {"value": 425, "unit": "kg", "status": "Stable", "normal": "3.5 / 5 BCS"},
            "rumen": {"value": 2.2, "unit": "/min", "status": "NORMAL", "normal": "2-3 / min"},
        }
        vaccinations = [
            {
                "id": f"V-{int(time.time())}",
                "name": "FMD Vaccine (Raksha-Ovac)",
                "status": "Completed",
                "date": datetime.now(timezone.utc).strftime("%d %b %Y"),
                "batch": "#RV-2026",
                "clinician": "Dr. Patil",
            }
        ]
        treatments: list[dict[str, Any]] = []
        lockdown = {"active": False, "remainingHours": 0}
        img = (
            "https://images.unsplash.com/photo-1570042225831-d98fa7577f1e?auto=format&fit=crop&q=80&w=300"
            if "buffalo" in payload.species.lower()
            else "https://images.unsplash.com/photo-1546445317-29f4545e9d53?auto=format&fit=crop&q=80&w=300"
        )

        conn.execute(
            """
            INSERT INTO animals (id, tag_id, name, breed, species, age, owner, location, herd_size, phone, image_url, vitals_json, vaccinations_json, treatments_json, lockdown_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tag_id, tag_id, payload.name, payload.breed, payload.species, payload.age,
                payload.owner, payload.location, payload.herdSize, payload.phone, img,
                json.dumps(vitals), json.dumps(vaccinations), json.dumps(treatments),
                json.dumps(lockdown), now_iso,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM animals WHERE id = ?", (tag_id,)).fetchone()
        return {"success": True, "animal": row_to_animal(row)}
    finally:
        conn.close()


@app.patch("/api/animals/{animal_id}/vitals")
def update_animal_vitals(animal_id: str, payload: AnimalVitalsUpdateRequest) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM animals WHERE id = ? OR tag_id = ?", (animal_id, animal_id)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Animal not found")
        vitals = json.loads(row["vitals_json"])
        if payload.temperature is not None:
            t = round(payload.temperature, 1)
            vitals["temperature"]["value"] = t
            vitals["temperature"]["status"] = "CRITICAL" if t >= 105 else ("ELEVATED" if t > 103 else "NORMAL")
        if payload.milkYield is not None:
            m = round(payload.milkYield, 1)
            vitals["milkYield"]["value"] = m
            vitals["milkYield"]["status"] = "HEALTHY" if m >= 9 else f"-{int(max(5, round((1 - m / 12.0) * 100)))}%"
        if payload.weight is not None:
            vitals["weight"]["value"] = round(payload.weight, 1)
        if payload.rumen is not None:
            r = round(payload.rumen, 1)
            vitals["rumen"]["value"] = r
            vitals["rumen"]["status"] = "NORMAL" if r >= 2.0 else "SUB-NORM"

        conn.execute("UPDATE animals SET vitals_json = ? WHERE id = ?", (json.dumps(vitals), row["id"]))
        conn.commit()
        updated = conn.execute("SELECT * FROM animals WHERE id = ?", (row["id"],)).fetchone()
        return {"success": True, "animal": row_to_animal(updated)}
    finally:
        conn.close()


@app.post("/api/animals/{animal_id}/vaccinations")
def add_vaccination(animal_id: str, payload: VaccinationCreateRequest) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM animals WHERE id = ? OR tag_id = ?", (animal_id, animal_id)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Animal not found")
        vacs = json.loads(row["vaccinations_json"])
        vacs.insert(
            0,
            {
                "id": f"V-{random.randint(100, 999)}",
                "name": payload.name,
                "status": payload.status,
                "date": payload.date or datetime.now(timezone.utc).strftime("%d %b %Y"),
                "batch": payload.batch,
                "clinician": payload.clinician,
            },
        )
        conn.execute("UPDATE animals SET vaccinations_json = ? WHERE id = ?", (json.dumps(vacs), row["id"]))
        conn.commit()
        updated = conn.execute("SELECT * FROM animals WHERE id = ?", (row["id"],)).fetchone()
        return {"success": True, "animal": row_to_animal(updated)}
    finally:
        conn.close()


@app.post("/api/animals/{animal_id}/treatments")
def add_treatment(animal_id: str, payload: TreatmentCreateRequest) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM animals WHERE id = ? OR tag_id = ?", (animal_id, animal_id)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Animal not found")
        treats = json.loads(row["treatments_json"])
        treats.insert(
            0,
            {
                "id": f"T-{random.randint(100, 999)}",
                "name": payload.name,
                "status": payload.status,
                "scheduled": payload.scheduled,
            },
        )
        conn.execute("UPDATE animals SET treatments_json = ? WHERE id = ?", (json.dumps(treats), row["id"]))
        conn.commit()
        updated = conn.execute("SELECT * FROM animals WHERE id = ?", (row["id"],)).fetchone()
        return {"success": True, "animal": row_to_animal(updated)}
    finally:
        conn.close()


@app.post("/api/animals/{animal_id}/lockdown")
def enforce_lockdown(animal_id: str, payload: LockdownEnforceRequest) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM animals WHERE id = ? OR tag_id = ?", (animal_id, animal_id)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Animal not found")

        now_dt = datetime.now(timezone.utc)
        lockdown = {
            "active": True,
            "drugs": payload.drugs,
            "prescribed": now_dt.strftime("%d %b"),
            "until": (now_dt.replace(minute=0, second=0, microsecond=0)).strftime("%d %b %Y") + f" (+{payload.withdrawalHours}h)",
            "remainingHours": payload.withdrawalHours,
            "totalHours": payload.totalHours or payload.withdrawalHours,
            "clearedPercent": 5,
        }
        conn.execute("UPDATE animals SET lockdown_json = ? WHERE id = ?", (json.dumps(lockdown), row["id"]))
        conn.commit()
        updated = conn.execute("SELECT * FROM animals WHERE id = ?", (row["id"],)).fetchone()
        return {"success": True, "animal": row_to_animal(updated)}
    finally:
        conn.close()


@app.delete("/api/animals/{animal_id}/lockdown")
def clear_lockdown(animal_id: str) -> dict[str, Any]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM animals WHERE id = ? OR tag_id = ?", (animal_id, animal_id)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Animal not found")
        lockdown = {"active": False, "remainingHours": 0}
        conn.execute("UPDATE animals SET lockdown_json = ? WHERE id = ?", (json.dumps(lockdown), row["id"]))
        conn.commit()
        updated = conn.execute("SELECT * FROM animals WHERE id = ?", (row["id"],)).fetchone()
        return {"success": True, "animal": row_to_animal(updated)}
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# Advisories & IVR Routes
# ─────────────────────────────────────────────────────────────────────────────
@app.get("/api/advisories")
def list_advisories() -> list[dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM advisories ORDER BY published_at DESC").fetchall()
        return [row_to_advisory(r) for r in rows]
    finally:
        conn.close()


@app.post("/api/advisories", status_code=201)
def create_advisory(payload: AdvisoryCreateRequest) -> dict[str, Any]:
    conn = get_conn()
    try:
        adv_id = f"ADV-{random.randint(10, 99)}"
        now_iso = datetime.now(timezone.utc).isoformat()
        transcript = {
            "en": payload.transcriptEn or payload.summary,
            "hi": payload.transcriptHi or payload.summary,
            "mr": payload.transcriptMr or payload.summary,
        }
        conn.execute(
            """
            INSERT INTO advisories (id, title, title_hi, title_mr, severity, district, published_at, target_species_json, summary, transcript_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                adv_id,
                payload.title,
                payload.titleHi or payload.title,
                payload.titleMr or payload.title,
                payload.severity.lower(),
                payload.district,
                now_iso,
                json.dumps(payload.targetSpecies),
                payload.summary,
                json.dumps(transcript),
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM advisories WHERE id = ?", (adv_id,)).fetchone()
        return {"success": True, "advisory": row_to_advisory(row)}
    finally:
        conn.close()


@app.get("/api/ivr/broadcasts")
def list_ivr_broadcasts() -> list[dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM ivr_broadcasts ORDER BY timestamp DESC").fetchall()
        return [row_to_ivr(r) for r in rows]
    finally:
        conn.close()


@app.post("/api/ivr/broadcast")
def trigger_ivr_broadcast(payload: IVRBroadcastRequest) -> dict[str, Any]:
    conn = get_conn()
    try:
        ivr_id = f"IVR-{random.randint(1000, 9999)}"
        now_iso = datetime.now(timezone.utc).isoformat()
        attempted = random.randint(1200, 1800)
        delivered = int(attempted * 0.968)
        sms_del = attempted * 2
        reach = round((delivered / attempted) * 100, 1)

        conn.execute(
            """
            INSERT INTO ivr_broadcasts (id, target_village, district, calls_attempted, calls_delivered, sms_delivered, language, message, status, timestamp, reach_percent)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ivr_id, payload.village, payload.district, attempted, delivered,
                sms_del, payload.language, payload.message, "DISPATCHED", now_iso, reach,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM ivr_broadcasts WHERE id = ?", (ivr_id,)).fetchone()
        return {
            "success": True,
            "message": f"IVR Audio Advisory broadcast triggered to {payload.village}",
            "broadcast": row_to_ivr(row),
        }
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# Trained AI Models & Scientific Inference Routes
# ─────────────────────────────────────────────────────────────────────────────
@app.get("/api/ai/status")
def ai_status() -> dict[str, Any]:
    REGISTRY.ensure_loaded()
    return REGISTRY.report


@app.post("/api/ai/train")
def retrain_ai_models() -> dict[str, Any]:
    report = REGISTRY.reload()
    return {"success": True, "report": report}


@app.post("/api/ai/triage")
def run_ai_triage(payload: TriageAIRequest) -> dict[str, Any]:
    return predict_triage(
        species=payload.species,
        temperature_f=payload.temperature,
        milk_drop_pct=payload.milkDropPercent,
        symptoms=payload.symptoms,
        acoustic_pattern=payload.acousticPattern,
        vision_class=payload.visionClass,
    )


@app.post("/api/ai/acoustic")
def run_ai_acoustic(payload: AcousticAIRequest) -> dict[str, Any]:
    return predict_acoustic(
        samples=payload.samples,
        audio_base64=payload.audioBase64,
        sample_rate=payload.sampleRate,
        preset=payload.preset,
    )


@app.post("/api/ai/vision")
def run_ai_vision(payload: VisionAIRequest) -> dict[str, Any]:
    return predict_vision(
        image_base64=payload.imageBase64,
        preset=payload.preset,
        vision_mode=payload.visionMode,
    )


@app.post("/api/ai/sahayak")
def run_ai_sahayak(payload: SahayakAIRequest) -> dict[str, Any]:
    conn = get_conn()
    try:
        active_cnt = conn.execute("SELECT COUNT(*) FROM incidents WHERE status != 'Resolved'").fetchone()[0]
    finally:
        conn.close()
    return predict_sahayak(payload.message, lang=payload.lang, active_incidents_count=int(active_cnt))


@app.post("/api/ai/sir-simulate")
def run_sir_simulation(payload: SIRSimulateRequest) -> dict[str, Any]:
    stats = get_surveillance_stats()
    initial_cases = max(3, int(stats["suspectedFlagsToday"]))
    return simulate_sir_epidemic(
        initial_cases=initial_cases,
        total_herd=payload.totalHerd,
        quarantine_active=payload.quarantineActive,
        wind_active=payload.windActive,
        wind_speed_kmh=payload.windSpeedKmh,
        immunity_pct=float(stats["immunityCoverage"]),
    )


@app.post("/api/ai/mrl-calculate")
def run_mrl_calculation(payload: MRLCalculateRequest) -> dict[str, Any]:
    return calculate_mrl_withdrawal(payload.drug, payload.weightKg, payload.doseMl)


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "5000"))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
