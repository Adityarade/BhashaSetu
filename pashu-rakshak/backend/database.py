"""SQLite persistence layer & initial seed data for PashuMitra Bio-Defense Platform."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent / "pashumitra.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def hash_password(pw: str) -> str:
    return hashlib.sha256(f"pashumitra-salt::{pw}".encode("utf-8")).hexdigest()


def format_time_ago(iso_ts: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        mins = max(0, int((datetime.now(timezone.utc) - dt).total_seconds() // 60))
        if mins < 1:
            return "Just now"
        if mins < 60:
            return f"{mins} mins ago"
        hrs = mins // 60
        if hrs < 24:
            return f"{hrs} hr ago" if hrs == 1 else f"{hrs} hrs ago"
        return f"{hrs // 24}d ago"
    except Exception:
        return "Recently"


def init_db() -> None:
    conn = get_conn()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            phone TEXT,
            farmer_id TEXT,
            role TEXT NOT NULL,
            district TEXT NOT NULL,
            village TEXT,
            taluk TEXT,
            state TEXT,
            badge_id TEXT,
            avatar_url TEXT,
            animal_count INTEGER DEFAULT 0,
            animal_types_json TEXT DEFAULT '[]',
            password_hash TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS animals (
            id TEXT PRIMARY KEY,
            tag_id TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            breed TEXT NOT NULL,
            species TEXT NOT NULL,
            age TEXT NOT NULL,
            owner TEXT NOT NULL,
            location TEXT NOT NULL,
            herd_size INTEGER DEFAULT 1,
            phone TEXT NOT NULL,
            image_url TEXT,
            vitals_json TEXT NOT NULL,
            vaccinations_json TEXT NOT NULL,
            treatments_json TEXT NOT NULL,
            lockdown_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS incidents (
            id TEXT PRIMARY KEY,
            type TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            location TEXT NOT NULL,
            village TEXT NOT NULL,
            district TEXT NOT NULL,
            farmer TEXT NOT NULL,
            farmer_phone TEXT NOT NULL,
            rfid TEXT NOT NULL,
            animal_count INTEGER DEFAULT 1,
            species TEXT NOT NULL,
            status TEXT NOT NULL,
            severity TEXT NOT NULL,
            confidence REAL NOT NULL,
            disease TEXT NOT NULL,
            description TEXT NOT NULL,
            action_status TEXT NOT NULL,
            assigned_vet TEXT,
            vitals_json TEXT DEFAULT '{}',
            quarantine_radius_meters INTEGER DEFAULT 300,
            gps_coords TEXT DEFAULT '15.3647° N, 75.1240° E'
        );

        CREATE TABLE IF NOT EXISTS advisories (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            title_hi TEXT NOT NULL,
            title_mr TEXT NOT NULL,
            severity TEXT NOT NULL,
            district TEXT NOT NULL,
            published_at TEXT NOT NULL,
            target_species_json TEXT NOT NULL,
            summary TEXT NOT NULL,
            transcript_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS ivr_broadcasts (
            id TEXT PRIMARY KEY,
            target_village TEXT NOT NULL,
            district TEXT NOT NULL,
            calls_attempted INTEGER NOT NULL,
            calls_delivered INTEGER NOT NULL,
            sms_delivered INTEGER NOT NULL,
            language TEXT NOT NULL,
            message TEXT DEFAULT '',
            status TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            reach_percent REAL NOT NULL
        );
        """
    )

    # Seed users if empty
    if cur.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        now = datetime.now(timezone.utc).isoformat()
        seed_users = [
            (
                "VET-01",
                "Dr. Patil",
                "+91 98452 87192",
                "",
                "Field Vet",
                "Dharwad District",
                "Kundgol",
                "Kundgol",
                "Karnataka",
                "VET-KA-2026-4401",
                "https://images.unsplash.com/photo-1622253692010-333f2da6031d?auto=format&fit=crop&q=80&w=200",
                0,
                "[]",
                hash_password("vet12345"),
                now,
            ),
            (
                "FARMER-01",
                "Rameshwar Gowda",
                "+91 98452 87192",
                "INAPH-KA-2026-9041",
                "Farmer",
                "Dharwad District",
                "Sherewad",
                "Navalgund",
                "Karnataka",
                "INAPH-KA-2026-9041",
                "https://images.unsplash.com/photo-1544717305-2782549b5136?auto=format&fit=crop&q=80&w=200",
                8,
                '["Cattle / Cow","Buffalo"]',
                hash_password("farmer123"),
                now,
            ),
            (
                "ADMIN-01",
                "Dr. Sharma (District Officer)",
                "+91 99999 00001",
                "",
                "District Admin",
                "Dharwad District",
                "Hubballi",
                "Hubballi",
                "Karnataka",
                "DAHD-KA-2026-009",
                "https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&q=80&w=200",
                0,
                "[]",
                hash_password("admin123"),
                now,
            ),
        ]
        cur.executemany(
            """
            INSERT INTO users (id, name, phone, farmer_id, role, district, village, taluk, state, badge_id, avatar_url, animal_count, animal_types_json, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            seed_users,
        )

    # Seed animals if empty
    if cur.execute("SELECT COUNT(*) FROM animals").fetchone()[0] == 0:
        now = datetime.now(timezone.utc).isoformat()
        seed_animals = [
            {
                "id": "IN-KA-29-881294",
                "tag_id": "IN-KA-29-881294",
                "name": "Gauri",
                "breed": "Gir Crossbred",
                "species": "Bovine / Cattle",
                "age": "4.5 yrs",
                "owner": "Rameshwar Gowda",
                "location": "Sherewad Village, Navalgund",
                "herd_size": 8,
                "phone": "+91 98452 87192",
                "image_url": "https://images.unsplash.com/photo-1546445317-29f4545e9d53?auto=format&fit=crop&q=80&w=300",
                "vitals": {
                    "temperature": {"value": 104.2, "unit": "°F", "status": "ELEVATED", "normal": "101.5°F"},
                    "milkYield": {"value": 4.2, "unit": "L", "status": "-65%", "normal": "12 L"},
                    "weight": {"value": 410, "unit": "kg", "status": "Stable", "normal": "3.25 / 5 BCS"},
                    "rumen": {"value": 1, "unit": "/min", "status": "SUB-NORM", "normal": "2-3 / min"},
                },
                "vaccinations": [
                    {"id": "V-101", "name": "FMD Vaccine (Raksha-Ovac Bi-valent)", "status": "Booster in 22d", "date": "18 Mar 2026", "batch": "#RV-9011", "clinician": "Dr. Anjali Sharma"},
                    {"id": "V-102", "name": "Brucellosis (Cotton Strain 19)", "status": "Lifelong Immune", "date": "08 Nov 2024", "batch": "#BR-104", "clinician": "System Verified"},
                ],
                "treatments": [
                    {"id": "T-201", "name": "HS + BQ Combined Vaccine", "status": "Overdue 5 Days", "scheduled": "Pre-Monsoon Target"}
                ],
                "lockdown": {
                    "active": True,
                    "drugs": "Meldon-Vet & Ceftiofur Sodium",
                    "prescribed": "18 Oct",
                    "until": "25 Oct 2026, 18:00 hrs",
                    "remainingHours": 72,
                    "totalHours": 96,
                    "clearedPercent": 25,
                },
            },
            {
                "id": "IN-KA-9921",
                "tag_id": "IND-KA-9921",
                "name": "Kaali",
                "breed": "Murrah Buffalo",
                "species": "Murrah Buffalo",
                "age": "5 yrs",
                "owner": "Ramesh Patil",
                "location": "Kundgol Village, Plot 14",
                "herd_size": 5,
                "phone": "+91 98452 11029",
                "image_url": "https://images.unsplash.com/photo-1570042225831-d98fa7577f1e?auto=format&fit=crop&q=80&w=300",
                "vitals": {
                    "temperature": {"value": 105.4, "unit": "°F", "status": "CRITICAL", "normal": "101.0°F"},
                    "milkYield": {"value": 1.5, "unit": "L", "status": "-80%", "normal": "9 L"},
                    "weight": {"value": 520, "unit": "kg", "status": "Recumbent", "normal": "3.5 / 5 BCS"},
                    "rumen": {"value": 0.5, "unit": "/min", "status": "STASIS", "normal": "2-3 / min"},
                },
                "vaccinations": [
                    {"id": "V-201", "name": "FMD Vaccine (Raksha-Ovac)", "status": "Expired", "date": "10 Jan 2025", "batch": "#RV-7712", "clinician": "Dr. Patil"}
                ],
                "treatments": [
                    {"id": "T-301", "name": "Intravenous Antiseptic & Fluid Therapy", "status": "Active Course", "scheduled": "Daily"}
                ],
                "lockdown": {
                    "active": True,
                    "drugs": "Flunixin Meglumine & Oxytetracycline",
                    "prescribed": "20 Oct",
                    "until": "27 Oct 2026",
                    "remainingHours": 120,
                    "totalHours": 144,
                    "clearedPercent": 16,
                },
            },
            {
                "id": "IN-KA-4418",
                "tag_id": "IND-KA-4418",
                "name": "Sundari",
                "breed": "HF Crossbred Cow",
                "species": "Bovine / Cattle",
                "age": "3 yrs",
                "owner": "Basappa Hubballi",
                "location": "Byahatti Hamlet, Sector C",
                "herd_size": 4,
                "phone": "+91 94481 33201",
                "image_url": "https://images.unsplash.com/photo-1500595046743-cd271d694d30?auto=format&fit=crop&q=80&w=300",
                "vitals": {
                    "temperature": {"value": 103.8, "unit": "°F", "status": "ELEVATED", "normal": "101.5°F"},
                    "milkYield": {"value": 6.0, "unit": "L", "status": "-40%", "normal": "10 L"},
                    "weight": {"value": 390, "unit": "kg", "status": "Nodular Lesions", "normal": "3.0 / 5 BCS"},
                    "rumen": {"value": 1.5, "unit": "/min", "status": "MILD-SUB", "normal": "2-3 / min"},
                },
                "vaccinations": [
                    {"id": "V-301", "name": "Goat Pox Vaccine (Heterologous for LSD)", "status": "Completed", "date": "02 Feb 2026", "batch": "#GP-440", "clinician": "Dr. Kulkarni"}
                ],
                "treatments": [
                    {"id": "T-401", "name": "Methylene Blue topical dressing", "status": "Twice daily", "scheduled": "10 Days"}
                ],
                "lockdown": {
                    "active": True,
                    "drugs": "Ivermectin & Enrofloxacin",
                    "prescribed": "19 Oct",
                    "until": "29 Oct 2026",
                    "remainingHours": 180,
                    "totalHours": 240,
                    "clearedPercent": 25,
                },
            },
        ]
        for a in seed_animals:
            cur.execute(
                """
                INSERT INTO animals (id, tag_id, name, breed, species, age, owner, location, herd_size, phone, image_url, vitals_json, vaccinations_json, treatments_json, lockdown_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    a["id"], a["tag_id"], a["name"], a["breed"], a["species"], a["age"], a["owner"],
                    a["location"], a["herd_size"], a["phone"], a["image_url"],
                    json.dumps(a["vitals"]), json.dumps(a["vaccinations"]),
                    json.dumps(a["treatments"]), json.dumps(a["lockdown"]), now,
                ),
            )

    # Seed incidents if empty
    if cur.execute("SELECT COUNT(*) FROM incidents").fetchone()[0] == 0:
        now_dt = datetime.now(timezone.utc)
        seed_incidents = [
            (
                "INC-9921", "CRITICAL OUTBREAK", (now_dt - timedelta(minutes=14)).isoformat(),
                "Kundgol Village • Plot 14", "Kundgol", "Dharwad", "Ramesh Patil", "+91 98452 11029",
                "IND-KA-9921", 3, "Murrah Buffaloes", "Symptomatic", "critical", 94.0, "FMD Suspect",
                "High fever (105.4°F), profuse salivation with ropy drooling, vesicle eruptions across oral mucosa and interdigital clefts. Animal recumbent.",
                "Quarantine Active • Vet En Route", "Dr. Patil",
                json.dumps({"temp": "105.4°F", "milkDrop": "-75%", "salivation": "Profuse"}), 500, "15.2542° N, 75.2439° E"
            ),
            (
                "INC-4418", "OBSERVATION SUSPECT", (now_dt - timedelta(minutes=42)).isoformat(),
                "Byahatti Hamlet • Sector C", "Byahatti", "Dharwad", "Basappa Hubballi", "+91 94481 33201",
                "IND-KA-4418", 2, "HF Crossbred Cows", "Isolated", "high", 78.0, "LSD Suspect",
                "Circumscribed nodular skin lesions (2–5cm) over neck and perineum. Enlarged prescapular lymph nodes with moderate pyrexia (103.8°F).",
                "Sample Kit Sent • Hubballi Lab", None,
                json.dumps({"temp": "103.8°F", "milkDrop": "-40%", "salivation": "Mild"}), 300, "15.3910° N, 75.2090° E"
            ),
            (
                "INC-881294", "OBSERVATION SUSPECT", (now_dt - timedelta(minutes=60)).isoformat(),
                "Sherewad Pasture • Cluster 8", "Sherewad", "Dharwad", "Rameshwar Gowda", "+91 98452 87192",
                "IN-KA-29-881294", 1, "Gir Crossbred Cow", "Isolated", "high", 88.0, "FMD Early Phase",
                "Sudden milk yield drop from 12L to 4.2L, rectal temperature 104.2°F, sub-normal rumen movements, hyper-salivation onset.",
                "Quarantine Day 2 of 14 • Isolation Unit 3", "Dr. Anjali Sharma",
                json.dumps({"temp": "104.2°F", "milkDrop": "-65%", "salivation": "Moderate"}), 400, "15.4421° N, 75.1582° E"
            ),
        ]
        cur.executemany(
            """
            INSERT INTO incidents (id, type, timestamp, location, village, district, farmer, farmer_phone, rfid, animal_count, species, status, severity, confidence, disease, description, action_status, assigned_vet, vitals_json, quarantine_radius_meters, gps_coords)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            seed_incidents,
        )

    # Seed advisories if empty
    if cur.execute("SELECT COUNT(*) FROM advisories").fetchone()[0] == 0:
        now_dt = datetime.now(timezone.utc)
        seed_advisories = [
            (
                "ADV-04",
                "Urgent FMD Containment Advisory #04",
                "खुरपका-मुंहपका (FMD) रोकथाम के लिए आवश्यक सलाह #04",
                "खुरपका-मुखपका (FMD) नियंत्रण तातडीचा सल्ला #04",
                "critical",
                "Dharwad Block",
                (now_dt - timedelta(hours=2)).isoformat(),
                json.dumps(["Cattle", "Buffalo"]),
                "Isolate all suspected livestock showing salivation or vesicles. Enforce 4% Sodium Carbonate foot-bath.",
                json.dumps({
                    "en": "Notice: Isolate all livestock immediately in Kundagol Block to prevent spread of Foot and Mouth Disease. Contact your nearest paravet officer for emergency assistance.",
                    "hi": "सूचना: कुंदगोल ब्लॉक में खुरपका-मुंहपका रोग के प्रसार को रोकने के लिए सभी पशुधन को तुरंत अलग करें। आपातकालीन सहायता के लिए अपने निकटतम पशुचिकित्सा अधिकारी से संपर्क करें।",
                    "mr": "सूचना: कुंदगोल ब्लॉकमध्ये खुरपका-मुखपका रोगाचा प्रसार रोखण्यासाठी सर्व पशुधन त्वरित वेगळे करा. आपत्कालीन मदतीसाठी तुमच्या जवळच्या पशुवैद्यकीय अधिकाऱ्याशी संपर्क साधा.",
                }),
            ),
            (
                "ADV-03",
                "Pre-Monsoon Vector Control & HS Alert",
                "मानसून पूर्व कीट नियंत्रण और गलघोंटू (HS) चेतावनी",
                "पावसाळापूर्व कीटक नियंत्रण व घटसर्प (HS) सतर्कता",
                "high",
                "Hubballi South Grid",
                (now_dt - timedelta(hours=24)).isoformat(),
                json.dumps(["Cattle", "Buffalo", "Sheep"]),
                "Standing rain water promotes blood-sucking flies. Vaccinate with HS+BQ combined alum vaccine before rains.",
                json.dumps({
                    "en": "Pre-monsoon warning: Standing water detected near Bennihalla stream. High risk of Hemorrhagic Septicemia. Complete mandatory vaccination at your primary health centre.",
                    "hi": "मानसून पूर्व चेतावनी: बेन्निहल्ला नाले के पास पानी जमा होने से गलघोंटू (HS) का भारी खतरा है। निकटतम प्राथमिक पशु केंद्र पर टीकाकरण तुरंत करवाएं।",
                    "mr": "पावसाळापूर्व सूचना: साचलेल्या पाण्यामुळे घटसर्प (HS) रोगाचा प्रादुर्भाव वाढू शकतो. प्राथमिक पशुवैद्यकीय केंद्रावर लसीकरण करून घ्या.",
                }),
            ),
        ]
        cur.executemany(
            """
            INSERT INTO advisories (id, title, title_hi, title_mr, severity, district, published_at, target_species_json, summary, transcript_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            seed_advisories,
        )

    # Seed IVR broadcasts if empty
    if cur.execute("SELECT COUNT(*) FROM ivr_broadcasts").fetchone()[0] == 0:
        now_dt = datetime.now(timezone.utc)
        cur.execute(
            """
            INSERT INTO ivr_broadcasts (id, target_village, district, calls_attempted, calls_delivered, sms_delivered, language, message, status, timestamp, reach_percent)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "IVR-881", "Kundgol Sector 4", "Dharwad", 2410, 2314, 5120,
                "EN, HI, MR", "Urgent FMD Containment Advisory #04", "COMPLETED",
                (now_dt - timedelta(minutes=35)).isoformat(), 96.0,
            ),
        )

    conn.commit()
    conn.close()


def row_to_animal(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "tagId": row["tag_id"],
        "name": row["name"],
        "breed": row["breed"],
        "species": row["species"],
        "age": row["age"],
        "owner": row["owner"],
        "location": row["location"],
        "herdSize": row["herd_size"],
        "phone": row["phone"],
        "imageUrl": row["image_url"],
        "vitals": json.loads(row["vitals_json"]),
        "vaccinations": json.loads(row["vaccinations_json"]),
        "treatments": json.loads(row["treatments_json"]),
        "lockdown": json.loads(row["lockdown_json"]),
    }


def row_to_incident(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "type": row["type"],
        "timeAgo": format_time_ago(row["timestamp"]),
        "timestamp": row["timestamp"],
        "location": row["location"],
        "village": row["village"],
        "district": row["district"],
        "farmer": row["farmer"],
        "farmerPhone": row["farmer_phone"],
        "rfid": row["rfid"],
        "animalCount": row["animal_count"],
        "species": row["species"],
        "status": row["status"],
        "severity": row["severity"],
        "confidence": row["confidence"],
        "disease": row["disease"],
        "description": row["description"],
        "actionStatus": row["action_status"],
        "assignedVet": row["assigned_vet"],
        "vitals": json.loads(row["vitals_json"] or "{}"),
        "quarantineRadiusMeters": row["quarantine_radius_meters"],
        "gpsCoords": row["gps_coords"],
    }


def row_to_advisory(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "title": row["title"],
        "titleHi": row["title_hi"],
        "titleMr": row["title_mr"],
        "severity": row["severity"],
        "district": row["district"],
        "publishedAt": row["published_at"],
        "targetSpecies": json.loads(row["target_species_json"]),
        "summary": row["summary"],
        "transcript": json.loads(row["transcript_json"]),
    }


def row_to_ivr(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "targetVillage": row["target_village"],
        "district": row["district"],
        "callsAttempted": row["calls_attempted"],
        "callsDelivered": row["calls_delivered"],
        "smsDelivered": row["sms_delivered"],
        "language": row["language"],
        "message": row["message"],
        "status": row["status"],
        "timestamp": row["timestamp"],
        "reachPercent": row["reach_percent"],
    }


def row_to_user(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "phone": row["phone"] or "",
        "farmerId": row["farmer_id"] or "",
        "role": row["role"],
        "district": row["district"],
        "village": row["village"] or "",
        "taluk": row["taluk"] or "",
        "state": row["state"] or "",
        "badgeId": row["badge_id"] or row["farmer_id"] or row["id"],
        "avatarUrl": row["avatar_url"] or "",
        "herdCount": row["animal_count"] or 0,
        "animalTypes": json.loads(row["animal_types_json"] or "[]"),
    }
