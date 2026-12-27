"""
Suite de tests automatizados para NutriFit AI.
Usa un directorio temporal aislado para no tocar los datos reales de `data/` ni `config/`.
"""
import pytest
from fastapi.testclient import TestClient

from core import database
from core.calculator import calculate_metabolism
from core.ai_planner import (
    _local_work_menu_advisor,
    _local_label_evaluator,
    _parse_json_response,
)
from core.workout_planner import DEFAULT_ROUTINE, initialize_workouts_if_empty, toggle_workout_day_status
import server


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path, monkeypatch):
    """Redirige todos los archivos JSON a tmp_path y limpia GEMINI_API_KEY."""
    data_dir = tmp_path / "data"
    config_dir = tmp_path / "config"
    data_dir.mkdir()
    config_dir.mkdir()

    monkeypatch.setattr(database, "DATA_DIR", data_dir)
    monkeypatch.setattr(database, "CONFIG_DIR", config_dir)
    monkeypatch.setattr(database, "PROFILE_FILE", data_dir / "profile.json")
    monkeypatch.setattr(database, "MEAL_PLAN_FILE", data_dir / "meal_plan.json")
    monkeypatch.setattr(database, "RECIPE_HISTORY_FILE", data_dir / "recipe_history.json")
    monkeypatch.setattr(database, "WORKOUTS_FILE", data_dir / "workouts.json")
    monkeypatch.setattr(database, "DAILY_LOGS_FILE", data_dir / "daily_logs.json")
    monkeypatch.setattr(database, "CONFIG_FILE", config_dir / "config.json")
    monkeypatch.setattr(database, "PANTRY_FILE", data_dir / "pantry.json")
    monkeypatch.setattr(database, "SHOPPING_CHECKED_FILE", data_dir / "shopping_checked.json")
    monkeypatch.setattr(database, "COACH_CHAT_FILE", data_dir / "coach_chat.json")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


@pytest.fixture
def client():
    return TestClient(server.app)


def test_health_endpoint(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["status"] == "healthy"


def test_calculate_metabolism_goals():
    loss = calculate_metabolism(weight=80, height=178, age=35, sex="male", goal="fat_loss")
    maint = calculate_metabolism(weight=80, height=178, age=35, sex="male", goal="mantenimiento")
    gain = calculate_metabolism(weight=80, height=178, age=35, sex="male", goal="muscle_gain")

    assert loss["target_calories"] < maint["target_calories"] < gain["target_calories"]
    assert loss["macros"]["protein_g"] == 160
    assert loss["water_target_liters"] >= 2.5


def test_profile_and_env_gemini_key(client, monkeypatch):
    resp = client.get("/api/profile")
    assert resp.status_code == 200
    assert resp.json()["configured"] is False
    assert resp.json()["has_gemini_key"] is False

    monkeypatch.setenv("GEMINI_API_KEY", "test-key-12345678")
    cfg_resp = client.get("/api/config")
    assert cfg_resp.status_code == 200
    assert cfg_resp.json()["has_gemini_key"] is True
    assert cfg_resp.json()["masked_key"] == "test...5678"

    post_resp = client.post(
        "/api/profile",
        json={"weight": 82.0, "height": 178.0, "age": 34, "sex": "male", "goal": "fat_loss"},
    )
    assert post_resp.status_code == 200
    assert post_resp.json()["ok"] is True
    assert post_resp.json()["profile"]["weight"] == 82.0


def test_plan_handles_empty_days_list(client):
    database.save_meal_plan({"days": []})
    resp = client.get("/api/plan")
    assert resp.status_code == 200
    plan = resp.json()["plan"]
    assert len(plan["days"]) == 7
    assert len(plan["days"][0]["meals"]) == 3


def test_local_work_menu_advisor_legumes_not_tuple():
    result = _local_work_menu_advisor("Primero: lentejas estofadas. Segundo: pollo a la plancha.", "Pérdida de Grasa")
    assert isinstance(result["first_course"], str)
    assert "(" not in result["dish_title"] or "Legumbres (lentejas o garbanzos)" in result["dish_title"]
    assert "('" not in result["dish_title"]


def test_workout_toggle_does_not_mutate_default_routine():
    initialize_workouts_if_empty(force_reload=True)
    toggle_workout_day_status("day_1", completed=True)
    assert DEFAULT_ROUTINE["days"][0].get("completed", False) is False
    assert DEFAULT_ROUTINE["days"][0]["exercises"][0]["completed"] is False


def test_water_and_weight_flow(client):
    r1 = client.post("/api/water/log", json={"amount_ml": 500, "action": "add"})
    assert r1.status_code == 200
    assert r1.json()["current_ml"] == 500

    r2 = client.post("/api/water/log", json={"amount_ml": 0, "action": "reset"})
    assert r2.status_code == 200
    assert r2.json()["current_ml"] == 0

    w1 = client.post("/api/weight/log", json={"weight": 81.2, "notes": "Lunes"})
    assert w1.status_code == 200
    hist = client.get("/api/weight/history").json()
    assert hist["ok"] is True
    assert len(hist["history"]) == 1
    assert hist["history"][0]["weight"] == 81.2


def test_pantry_shopping_and_label_evaluator(client):
    add_res = client.post("/api/pantry/add", json={"item": "Huevos camperos"})
    assert add_res.status_code == 200
    assert "Huevos camperos" in add_res.json()["pantry"]

    sl_res = client.get("/api/shopping-list")
    assert sl_res.status_code == 200
    assert sl_res.json()["ok"] is True

    bad = _local_label_evaluator("Galletas con 28g de azúcar y aceite de palma", "Pérdida de Grasa")
    assert bad["is_suitable"] is False
    assert bad["verdict_badge"] == "NO APTO"

    good = _local_label_evaluator("Yogur natural 2g de azúcar y 10g de proteína", "Pérdida de Grasa")
    assert good["is_suitable"] is True
    assert good["verdict_badge"] == "APTO"


def test_parse_json_response_strips_markdown_fences():
    parsed = _parse_json_response('```json\n{"ok": true, "value": 42}\n```')
    assert parsed == {"ok": True, "value": 42}


def test_byok_header_isolated_and_not_persisted(client, monkeypatch):
    monkeypatch.setenv("BYOK_ONLY", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "server-secret-key-9999")

    # Sin cabecera BYOK, el servidor NO expone ni usa la clave global
    r_no_key = client.get("/api/config")
    assert r_no_key.status_code == 200
    assert r_no_key.json()["has_gemini_key"] is False
    assert r_no_key.json()["byok_only"] is True

    # Con cabecera BYOK del usuario, se usa solo para esa petición
    r_user_key = client.get("/api/config", headers={"X-Gemini-Api-Key": "user-byok-abcd1234"})
    assert r_user_key.status_code == 200
    assert r_user_key.json()["has_gemini_key"] is True
    assert r_user_key.json()["masked_key"] == "user...1234"

    # La petición siguiente sin cabecera vuelve a estar limpia (sin fugas entre usuarios)
    r_after = client.get("/api/config")
    assert r_after.json()["has_gemini_key"] is False

    # POST /api/config en modo BYOK_ONLY no guarda la clave en disco
    client.post("/api/config", json={"gemini_api_key": "should-not-persist"})
    assert database.get_config().get("gemini_api_key", "") == ""


def test_image_upload_size_limit(client, monkeypatch):
    monkeypatch.setattr(server, "MAX_IMAGE_BYTES", 1024)
    big_b64 = "A" * 4000
    resp = client.post(
        "/api/pantry/scan",
        json={"text": "", "image_data": f"data:image/png;base64,{big_b64}"},
    )
    assert resp.status_code == 413
