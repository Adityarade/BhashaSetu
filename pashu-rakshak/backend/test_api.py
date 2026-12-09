"""End-to-end API, SQLite persistence, and PyTorch/ML inference test suite."""

from __future__ import annotations

from fastapi.testclient import TestClient

from main import app


def run_tests() -> None:
    with TestClient(app) as client:
        # 1. Health & AI status
        r = client.get("/api/health")
        assert r.status_code == 200, r.text
        health = r.json()
        assert health["status"] == "online"
        assert health["aiModelsLoaded"] is True
        print("OK /api/health:", health["aiModels"].keys())

        r = client.get("/api/ai/status")
        assert r.status_code == 200
        assert "triage" in r.json()["models"]

        # 2. Auth: register + login + profile update
        reg = client.post(
            "/api/auth/register",
            json={
                "name": "Test Farmer",
                "phone": "9988776655",
                "role": "farmer",
                "state": "Karnataka",
                "district": "Dharwad",
                "village": "Kundgol",
                "taluk": "Kundgol",
                "animalCount": 5,
                "animalTypes": ["Cattle / Cow"],
                "password": "secret123",
            },
        )
        assert reg.status_code == 201, reg.text
        user_id = reg.json()["user"]["id"]

        login = client.post(
            "/api/auth/login",
            json={"authType": "password", "phone": "9988776655", "password": "secret123"},
        )
        assert login.status_code == 200, login.text
        assert login.json()["user"]["name"] == "Test Farmer"

        bad_login = client.post(
            "/api/auth/login",
            json={"authType": "password", "phone": "9988776655", "password": "wrongpassword"},
        )
        assert bad_login.status_code == 401

        prof = client.put(
            "/api/profile",
            json={
                "id": user_id,
                "name": "Test Farmer Updated",
                "role": "Farmer",
                "phone": "9988776655",
                "district": "Dharwad District",
                "badgeId": "INAPH-TEST-01",
                "avatarUrl": "",
            },
        )
        assert prof.status_code == 200
        assert prof.json()["profile"]["name"] == "Test Farmer Updated"

        # 3. Surveillance & Incidents + Status Update + SOS
        stats = client.get("/api/surveillance/stats")
        assert stats.status_code == 200

        inc_create = client.post(
            "/api/incidents",
            json={
                "farmer": "Test Keeper",
                "village": "Kundgol",
                "species": "Bovine / Cattle",
                "symptoms": ["fever", "mouth_ulcers"],
                "severity": "critical",
                "confidence": 95.0,
                "disease": "FMD Suspect",
            },
        )
        assert inc_create.status_code == 201, inc_create.text
        inc_id = inc_create.json()["incident"]["id"]

        inc_patch = client.patch(
            f"/api/incidents/{inc_id}/status",
            json={"status": "Vet Dispatched", "assignedVet": "Dr. Kulkarni", "actionStatus": "Para-Vet En Route"},
        )
        assert inc_patch.status_code == 200
        assert inc_patch.json()["incident"]["assignedVet"] == "Dr. Kulkarni"

        sos = client.post("/api/sos", json={"village": "Kundgol", "farmer": "Test Keeper"})
        assert sos.status_code == 200
        assert sos.json()["success"] is True

        # 4. Animals + Vitals + Vaccinations + Treatments + MRL Lockdown
        an_create = client.post(
            "/api/animals",
            json={
                "tagId": "TEST-TAG-9001",
                "name": "Nandini",
                "breed": "Gir",
                "species": "Bovine / Cattle",
                "owner": "Test Keeper",
                "location": "Kundgol",
                "phone": "9988776655",
            },
        )
        assert an_create.status_code == 201, an_create.text

        v_upd = client.patch("/api/animals/TEST-TAG-9001/vitals", json={"temperature": 103.5, "milkYield": 8.0})
        assert v_upd.status_code == 200
        assert v_upd.json()["animal"]["vitals"]["temperature"]["status"] == "ELEVATED"

        vac = client.post(
            "/api/animals/TEST-TAG-9001/vaccinations",
            json={"name": "HS+BQ Vaccine", "status": "Completed", "batch": "#HS-2026", "clinician": "Dr. Patil"},
        )
        assert vac.status_code == 200
        assert len(vac.json()["animal"]["vaccinations"]) >= 2

        tr = client.post(
            "/api/animals/TEST-TAG-9001/treatments",
            json={"name": "Meloxicam", "status": "Active Course", "scheduled": "Daily"},
        )
        assert tr.status_code == 200
        assert len(tr.json()["animal"]["treatments"]) >= 1

        lock = client.post(
            "/api/animals/TEST-TAG-9001/lockdown",
            json={"drugs": "Oxytetracycline LA", "withdrawalHours": 168},
        )
        assert lock.status_code == 200
        assert lock.json()["animal"]["lockdown"]["active"] is True

        unlock = client.delete("/api/animals/TEST-TAG-9001/lockdown")
        assert unlock.status_code == 200
        assert unlock.json()["animal"]["lockdown"]["active"] is False

        # 5. Advisories & IVR
        adv = client.post(
            "/api/advisories",
            json={"title": "Test Ring Camp", "severity": "high", "district": "Dharwad", "summary": "Test summary"},
        )
        assert adv.status_code == 201

        ivr = client.post("/api/ivr/broadcast", json={"village": "Kundgol", "language": "HI"})
        assert ivr.status_code == 200

        # 6. All 6 AI & Simulation Endpoints
        triage = client.post(
            "/api/ai/triage",
            json={
                "species": "Bovine / Cattle",
                "temperature": 105.0,
                "milkDropPercent": 75,
                "symptoms": ["fever", "mouth_ulcers", "frothy_salivation", "milk_drop"],
                "visionClass": "vesicular_lesion",
            },
        )
        assert triage.status_code == 200
        assert "Foot-and-Mouth" in triage.json()["disease"]
        print("OK /api/ai/triage:", triage.json()["disease"], triage.json()["confidence"])

        ac = client.post("/api/ai/acoustic", json={"preset": "brd"})
        assert ac.status_code == 200
        assert ac.json()["pattern"] == "brd"
        print("OK /api/ai/acoustic:", ac.json()["label"], ac.json()["confidence"])

        vis = client.post("/api/ai/vision", json={"preset": "nodular_lesion", "visionMode": "thermal"})
        assert vis.status_code == 200
        assert vis.json()["lesionClass"] == "nodular_lesion"
        print("OK /api/ai/vision:", vis.json()["badge"], vis.json()["confidence"])

        sah = client.post("/api/ai/sahayak", json={"message": "गाय के मुंह में छाले और लार", "lang": "hi"})
        assert sah.status_code == 200
        assert sah.json()["intent"] == "fmd"
        print("OK /api/ai/sahayak:", sah.json()["intent"], sah.json()["confidence"])

        sir = client.post("/api/ai/sir-simulate", json={"quarantineActive": True, "windActive": True})
        assert sir.status_code == 200
        assert sir.json()["r0Contained"] < sir.json()["r0Uncontained"]
        print("OK /api/ai/sir-simulate: R0 contained =", sir.json()["r0Contained"], "vs uncontained =", sir.json()["r0Uncontained"])

        mrl = client.post("/api/ai/mrl-calculate", json={"drug": "Oxytetracycline LA", "weightKg": 410, "doseMl": 12})
        assert mrl.status_code == 200
        assert mrl.json()["withdrawalHours"] > 0
        print("OK /api/ai/mrl-calculate:", mrl.json()["withdrawalHours"], "hours")

        print("ALL BACKEND & AI TESTS PASSED!")


if __name__ == "__main__":
    run_tests()
