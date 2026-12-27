"""
FastAPI Server for NutriFit AI.
Simple, High-Protein, Budget Supermarket Diet, Work Lunch Advisor,
5-Day Gym Split (3 Musculación + 2 Cardio) & Gemini Flash Coach IA.
"""
import base64
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, Tuple

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

from core.database import (
    get_profile, save_profile,
    get_meal_plan, save_meal_plan,
    get_daily_logs, save_daily_logs,
    get_config, save_config, get_effective_gemini_key,
    set_request_gemini_key, reset_request_gemini_key, is_byok_only_mode,
    get_pantry,
    get_coach_chat, append_coach_chat_message, clear_coach_chat,
    reset_all_data
)

logger = logging.getLogger(__name__)
from core.calculator import calculate_metabolism
from core.workout_planner import (
    initialize_workouts_if_empty,
    toggle_workout_day_status,
    log_exercise_set
)
from core.timezone_utils import (
    get_spain_now,
    get_spain_today_str,
    get_spain_time_str,
    get_spain_day_id,
    get_spain_day_name,
    get_spain_formatted_date,
    get_seconds_until_spain_midnight,
    get_spain_week_key,
    get_spain_week_days
)
from core.ai_planner import (
    generate_weekly_meal_plan,
    substitute_single_meal,
    get_shopping_list,
    analyze_work_restaurant_menu,
    apply_work_restaurant_meal,
    chat_with_coach,
    analyze_pantry,
    add_pantry_item,
    remove_pantry_item,
    adapt_plan_to_pantry,
    toggle_shopping_item_checked,
    transfer_checked_to_pantry,
    check_all_shopping_items,
    analyze_nutrition_label
)

APP_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = APP_DIR / "templates"
STATIC_DIR = APP_DIR / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="NutriFit AI",
    description="Plan Nutricional Sencillo y Económico, Menú del Trabajo, Gimnasio 5 Días y Coach IA con Gemini Flash",
    version="2.1.0"
)

_cors_origins_env = os.environ.get("CORS_ORIGINS", "*").strip()
_cors_origins = [o.strip() for o in _cors_origins_env.split(",") if o.strip()] or ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=(_cors_origins != ["*"]),
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

MAX_IMAGE_BYTES = int(os.environ.get("MAX_IMAGE_BYTES", str(5 * 1024 * 1024)))


@app.middleware("http")
async def byok_gemini_key_middleware(request: Request, call_next):
    """Lee la clave BYOK enviada por el usuario en `X-Gemini-Api-Key` solo para esta petición."""
    header_key = request.headers.get("x-gemini-api-key", "").strip()
    token = set_request_gemini_key(header_key)
    try:
        return await call_next(request)
    finally:
        reset_request_gemini_key(token)


def _decode_base64_image(image_data: Optional[str], context: str = "imagen") -> Tuple[Optional[bytes], Optional[str]]:
    """Decodifica una imagen en formato Data URL Base64 validando tamaño máximo."""
    if not image_data or "," not in image_data:
        return None, None
    header, encoded = image_data.split(",", 1)
    # Comprobación rápida antes de decodificar (~4/3 overhead Base64)
    if len(encoded) > int(MAX_IMAGE_BYTES * 1.4):
        raise HTTPException(
            status_code=413,
            detail=f"La imagen supera el límite máximo permitido ({MAX_IMAGE_BYTES // (1024 * 1024)} MB)."
        )
    try:
        mime_type = None
        if "image/" in header:
            subtype = header.split("image/", 1)[1].split(";", 1)[0].strip()
            if subtype:
                mime_type = f"image/{subtype}"
        raw = base64.b64decode(encoded)
    except Exception as e:
        logger.warning("Error decodificando %s: %s", context, e)
        return None, None

    if len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"La imagen supera el límite máximo permitido ({MAX_IMAGE_BYTES // (1024 * 1024)} MB)."
        )
    return raw, mime_type


# --- MODELOS PYDANTIC ---
class ProfileRequest(BaseModel):
    weight: float
    height: float
    age: int
    sex: str = "male"
    goal: str = "fat_loss"  # "fat_loss" | "maintenance" | "muscle_gain"
    activity_level: str = "gym_5_days"
    target_loss_kg: float = 8.0
    target_days: int = 60
    initial_weight: Optional[float] = None
    gemini_api_key: Optional[str] = None
    ai_model: Optional[str] = "gemini-2.5-flash"


class CoachChatRequest(BaseModel):
    message: str


class ResetRequest(BaseModel):
    keep_gemini_key: bool = True


class WorkMenuAnalyzeRequest(BaseModel):
    menu_text: Optional[str] = ""
    image_data: Optional[str] = None  # Base64 data URL
    day_id: Optional[str] = "day_1"


class WorkMenuApplyRequest(BaseModel):
    day_id: str
    choice: Dict[str, Any]


class SubstituteMealRequest(BaseModel):
    day_id: str
    meal_type: str
    user_request: Optional[str] = ""


class WaterLogRequest(BaseModel):
    amount_ml: int
    action: Optional[str] = "add"  # 'add' | 'set' | 'reset'


class PantryItemRequest(BaseModel):
    item: str


class PantryScanRequest(BaseModel):
    text: Optional[str] = ""
    image_data: Optional[str] = None


class ShoppingToggleRequest(BaseModel):
    item: str


class ShoppingCheckAllRequest(BaseModel):
    check: bool = True


class ShoppingTransferRequest(BaseModel):
    adapt_menu: bool = True


class NutritionLabelRequest(BaseModel):
    text: Optional[str] = ""
    image_data: Optional[str] = None


class WeightLogRequest(BaseModel):
    weight: float
    date_str: Optional[str] = None
    notes: Optional[str] = ""


class WorkoutToggleRequest(BaseModel):
    day_id: str
    completed: Optional[bool] = None


class WorkoutLogRequest(BaseModel):
    day_id: str
    exercise_id: str
    set_num: int
    weight_kg: float
    reps_done: int


class ConfigRequest(BaseModel):
    gemini_api_key: Optional[str] = None
    ai_model: Optional[str] = None
    theme: Optional[str] = None


# --- RUTAS PRINCIPALES ---

@app.get("/", response_class=HTMLResponse)
def index():
    html_file = TEMPLATES_DIR / "index.html"
    if not html_file.exists():
        raise HTTPException(status_code=404, detail="Plantilla no encontrada")
    return HTMLResponse(content=html_file.read_text(encoding="utf-8"))


@app.get("/manifest.json")
@app.get("/manifest.webmanifest")
def get_manifest():
    manifest_file = STATIC_DIR / "manifest.json"
    if not manifest_file.exists():
        raise HTTPException(status_code=404, detail="Manifest no encontrado")
    return FileResponse(manifest_file, media_type="application/manifest+json")


@app.api_route("/sw.js", methods=["GET", "HEAD"])
def get_service_worker():
    sw_file = STATIC_DIR / "sw.js"
    if not sw_file.exists():
        raise HTTPException(status_code=404, detail="Service worker no encontrado")
    return FileResponse(
        sw_file,
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/"}
    )


@app.api_route("/favicon.ico", methods=["GET", "HEAD"])
def get_favicon():
    icon_file = STATIC_DIR / "apple-touch-icon.png"
    if not icon_file.exists():
        icon_file = STATIC_DIR / "icon-192.png"
    return FileResponse(icon_file, media_type="image/png")


@app.api_route("/apple-touch-icon.png", methods=["GET", "HEAD"])
@app.api_route("/apple-touch-icon-precomposed.png", methods=["GET", "HEAD"])
@app.api_route("/apple-touch-icon-120x120.png", methods=["GET", "HEAD"])
@app.api_route("/apple-touch-icon-180x180.png", methods=["GET", "HEAD"])
def get_apple_touch_icon():
    icon_file = STATIC_DIR / "apple-touch-icon.png"
    if not icon_file.exists():
        icon_file = STATIC_DIR / "icon-192.png"
    return FileResponse(
        icon_file,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=604800, immutable"}
    )


@app.get("/api/health")
def health_check():
    """Healthcheck ligero para Docker y monitorización."""
    return {
        "ok": True,
        "status": "healthy",
        "version": app.version,
        "timezone": "Europe/Madrid"
    }


# --- PERFIL Y METABOLISMO ---

@app.get("/api/profile")
def get_user_profile():
    profile = get_profile()
    cfg = get_config()
    has_key = bool(get_effective_gemini_key())
    byok_only = is_byok_only_mode()

    if not profile or "weight" not in profile:
        return {
            "configured": False,
            "profile": None,
            "has_gemini_key": has_key,
            "byok_only": byok_only,
            "ai_model": cfg.get("ai_model", "gemini-2.5-flash")
        }
    return {
        "configured": True,
        "profile": profile,
        "has_gemini_key": has_key,
        "byok_only": byok_only,
        "ai_model": cfg.get("ai_model", "gemini-2.5-flash")
    }


@app.post("/api/profile")
def update_user_profile(payload: ProfileRequest):
    # Guardar API key en disco solo si NO estamos en modo BYOK_ONLY
    if not is_byok_only_mode() and payload.gemini_api_key is not None and payload.gemini_api_key.strip():
        cfg = get_config()
        cfg["gemini_api_key"] = payload.gemini_api_key.strip()
        if payload.ai_model:
            cfg["ai_model"] = payload.ai_model.strip()
        save_config(cfg)

    metabolic_data = calculate_metabolism(
        weight=payload.weight,
        height=payload.height,
        age=payload.age,
        sex=payload.sex,
        activity_level=payload.activity_level,
        goal=payload.goal,
        target_loss_kg=payload.target_loss_kg,
        target_days=payload.target_days
    )

    current_p = get_profile()
    logs = get_daily_logs()
    weight_history = logs.get("weight_history", [])

    # Si es el primer pesaje o el usuario define un peso inicial
    if payload.initial_weight:
        init_w = payload.initial_weight
    elif not current_p.get("initial_weight") or not weight_history:
        init_w = payload.weight
    else:
        init_w = current_p.get("initial_weight", payload.weight)

    profile = {
        "weight": payload.weight,
        "initial_weight": init_w,
        "height": payload.height,
        "age": payload.age,
        "sex": payload.sex,
        "goal": payload.goal,
        "activity_level": payload.activity_level,
        "target_loss_kg": payload.target_loss_kg,
        "target_days": payload.target_days,
        "target_weight": round(payload.weight - payload.target_loss_kg, 1) if payload.goal == "fat_loss" else payload.weight,
        "start_date": current_p.get("start_date", get_spain_today_str()),
        **metabolic_data
    }
    save_profile(profile)

    # Registrar automáticamente el peso en la báscula para que quede guardado
    today = get_spain_today_str()
    found = False
    for entry in weight_history:
        if entry.get("date") == today:
            entry["weight"] = payload.weight
            entry["notes"] = "Peso inicial / perfil"
            found = True
            break
    if not found:
        weight_history.append({
            "date": today,
            "weight": payload.weight,
            "notes": "Peso inicial registrado" if len(weight_history) == 0 else "Registro de perfil"
        })

    logs["weight_history"] = weight_history
    save_daily_logs(logs)

    # Preservar plan de 3 comidas existente o generar si no existe
    existing_plan = get_meal_plan()
    if not existing_plan or not existing_plan.get("days"):
        plan = generate_weekly_meal_plan(use_ai=False)
    else:
        existing_plan["target_calories"] = profile.get("target_calories")
        existing_plan["macros"] = profile.get("macros")
        save_meal_plan(existing_plan)
        plan = existing_plan

    # Inicializar rutina 5 días (3 musculación + 2 cardio) preservando datos del usuario
    initialize_workouts_if_empty(force_reload=False)

    return {"ok": True, "profile": profile, "meal_plan": plan}


# --- COACH IA (GEMINI FLASH) ---

@app.get("/api/coach/history")
def get_coach_chat_history():
    messages = get_coach_chat()
    return {"ok": True, "messages": messages}


@app.delete("/api/coach/history")
def clear_coach_chat_history():
    clear_coach_chat()
    return {"ok": True, "messages": []}


@app.post("/api/coach/chat")
def coach_chat(payload: CoachChatRequest):
    """Responde dudas de nutrición, alimentos y ejercicios del gimnasio."""
    append_coach_chat_message("user", payload.message)
    result = chat_with_coach(payload.message)
    reply_text = result.get("reply", "No he podido responder a esa consulta. Inténtalo de nuevo.")
    append_coach_chat_message("coach", reply_text)
    return result


# --- PLAN DE COMIDAS & RECETAS SENCILLAS ---

@app.get("/api/plan")
def get_current_plan():
    plan = get_meal_plan()
    days = plan.get("days") if isinstance(plan, dict) else None
    if not days or not isinstance(days, list) or len(days[0].get("meals", [])) != 3:
        plan = generate_weekly_meal_plan(use_ai=False)
    return {
        "ok": True,
        "plan": plan,
        "today_day_id": get_spain_day_id(),
        "today_date": get_spain_today_str()
    }


@app.get("/api/today")
def get_today_info():
    """Devuelve la fecha oficial en España (Europe/Madrid), el ID del día para el menú y los segundos restantes para medianoche."""
    return {
        "ok": True,
        "timezone": "Europe/Madrid",
        "date": get_spain_today_str(),
        "time": get_spain_time_str(),
        "day_id": get_spain_day_id(),
        "day_name": get_spain_day_name(),
        "formatted_date": get_spain_formatted_date(),
        "is_monday": (get_spain_now().weekday() == 0),
        "seconds_until_midnight": get_seconds_until_spain_midnight()
    }


@app.post("/api/plan/generate")
def generate_new_plan(use_ai: bool = False):
    """Regenera el plan semanal con 3 comidas."""
    plan = generate_weekly_meal_plan(use_ai=use_ai)
    return {"ok": True, "plan": plan}


@app.post("/api/plan/substitute")
def substitute_meal(payload: SubstituteMealRequest):
    """Sustituye un desayuno o cena por otra opción sencilla."""
    result = substitute_single_meal(
        day_id=payload.day_id,
        meal_type=payload.meal_type,
        user_request=payload.user_request or ""
    )
    return result


# --- DESPENSA (PANTRY) & LISTA DE LA COMPRA ---

@app.get("/api/pantry")
def get_pantry_route():
    """Devuelve la lista actual de alimentos en la despensa."""
    return {"ok": True, "pantry": get_pantry()}


@app.post("/api/pantry/add")
def add_pantry_route(payload: PantryItemRequest):
    """Añade un alimento a la despensa."""
    res = add_pantry_item(payload.item)
    return res


@app.post("/api/pantry/remove")
def remove_pantry_route(payload: PantryItemRequest):
    """Elimina un alimento de la despensa."""
    res = remove_pantry_item(payload.item)
    return res


@app.post("/api/pantry/scan")
def scan_pantry_route(payload: PantryScanRequest):
    """Lee la despensa o nevera mediante foto o texto usando Gemini Flash."""
    image_bytes, mime_type = _decode_base64_image(payload.image_data, context="imagen de despensa")
    result = analyze_pantry(
        text=payload.text or "",
        image_bytes=image_bytes,
        mime_type=mime_type
    )
    return result


@app.post("/api/pantry/adapt-plan")
def adapt_plan_route():
    """Adapta el plan semanal a los ingredientes disponibles en la despensa."""
    res = adapt_plan_to_pantry()
    return res


@app.get("/api/shopping-list")
def shopping_list():
    """Genera la lista de la compra inteligente para desayunos y cenas."""
    data = get_shopping_list()
    return data


@app.post("/api/shopping-list/toggle")
def toggle_shopping_item_route(payload: ShoppingToggleRequest):
    """Marca o desmarca un producto en la lista de la compra."""
    res = toggle_shopping_item_checked(payload.item)
    return res


@app.post("/api/shopping-list/check-all")
def check_all_shopping_route(payload: ShoppingCheckAllRequest):
    """Marca o desmarca todos los productos de la lista de la compra."""
    res = check_all_shopping_items(payload.check)
    return res


@app.post("/api/shopping-list/transfer-to-pantry")
def transfer_shopping_to_pantry_route(payload: Optional[ShoppingTransferRequest] = None):
    """Transfiere los productos comprados a la despensa y adapta el menú semanal."""
    adapt_menu = payload.adapt_menu if payload else True
    res = transfer_checked_to_pantry(adapt_menu=adapt_menu)
    return res


@app.post("/api/shopping-list/scan-label")
def scan_nutrition_label_route(payload: NutritionLabelRequest):
    """
    Analiza una etiqueta nutricional / tabla de valor energético para saber si el producto
    es APTO o NO APTO (y si es no apto, detectarlo para no comprarlo).
    """
    image_bytes, mime_type = _decode_base64_image(payload.image_data, context="imagen de etiqueta")
    result = analyze_nutrition_label(
        text=payload.text or "",
        image_bytes=image_bytes,
        mime_type=mime_type
    )
    return result


# --- MENÚ DEL TRABAJO ---

@app.post("/api/work-menu/analyze")
def analyze_work_menu(payload: WorkMenuAnalyzeRequest):
    """Analiza las opciones del menú de trabajo y aconseja qué pedir y qué cantidad comer."""
    image_bytes, mime_type = _decode_base64_image(payload.image_data, context="imagen del menú")
    result = analyze_work_restaurant_menu(
        menu_text=payload.menu_text or "",
        image_bytes=image_bytes,
        mime_type=mime_type
    )
    return result


@app.post("/api/work-menu/apply")
def apply_work_menu(payload: WorkMenuApplyRequest):
    """Aplica la comida elegida del menú del trabajo al día del plan."""
    result = apply_work_restaurant_meal(
        day_id=payload.day_id,
        choice=payload.choice
    )
    return result


# --- ENTRENAMIENTO GIMNASIO (5 DÍAS: 3 MUSCULACIÓN + 2 CARDIO) ---

@app.get("/api/workouts")
def get_workout_routine():
    workouts = initialize_workouts_if_empty()
    return {"ok": True, "workouts": workouts}


@app.post("/api/workouts/toggle-day")
def toggle_day(payload: WorkoutToggleRequest):
    """Marca o desmarca un día completo de entrenamiento."""
    workouts = toggle_workout_day_status(payload.day_id, payload.completed)
    return {"ok": True, "workouts": workouts}


@app.post("/api/workouts/log")
def log_workout_set(payload: WorkoutLogRequest):
    updated = log_exercise_set(
        day_id=payload.day_id,
        exercise_id=payload.exercise_id,
        set_num=payload.set_num,
        weight_kg=payload.weight_kg,
        reps_done=payload.reps_done
    )
    return {"ok": True, "workouts": updated}


# --- CONTROL DE AGUA ---

@app.get("/api/water")
def get_water_status():
    today = get_spain_today_str()
    logs = get_daily_logs()
    water_logs = logs.get("water_daily", {})
    current_ml = water_logs.get(today, 0)
    profile = get_profile()
    target_liters = profile.get("water_target_liters", 2.8)
    target_ml = int(target_liters * 1000)

    return {
        "ok": True,
        "date": today,
        "timezone": "Europe/Madrid",
        "day_id": get_spain_day_id(),
        "current_ml": current_ml,
        "target_ml": target_ml,
        "pct": min(100, round((current_ml / target_ml) * 100, 1)) if target_ml else 0
    }


@app.post("/api/water/log")
def log_water(payload: WaterLogRequest):
    today = get_spain_today_str()
    logs = get_daily_logs()
    water_logs = logs.get("water_daily", {})
    current = water_logs.get(today, 0)

    if payload.action == "reset":
        current = 0
    elif payload.action == "set":
        current = max(0, payload.amount_ml)
    else:
        current = max(0, current + payload.amount_ml)

    water_logs[today] = current
    logs["water_daily"] = water_logs
    save_daily_logs(logs)

    profile = get_profile()
    target_liters = profile.get("water_target_liters", 2.8)
    target_ml = int(target_liters * 1000)

    return {
        "ok": True,
        "date": today,
        "timezone": "Europe/Madrid",
        "current_ml": current,
        "target_ml": target_ml,
        "pct": min(100, round((current / target_ml) * 100, 1)) if target_ml else 0
    }


# --- SEGUIMIENTO DE BÁSCULA (PESAJE DE LOS LUNES) ---

@app.get("/api/weight/history")
def get_weight_history():
    logs = get_daily_logs()
    history = logs.get("weight_history", [])
    profile = get_profile()
    init_w = profile.get("initial_weight", profile.get("weight", 80.0))
    target_w = profile.get("target_weight", 75.0)
    current_w = profile.get("weight", init_w)

    # Si el historial está vacío pero ya se introdujo peso en perfil, registrar la entrada inicial
    if not history and profile and "weight" in profile:
        history = [{
            "date": profile.get("start_date", get_spain_today_str()),
            "weight": profile.get("weight", init_w),
            "notes": "Peso inicial registrado"
        }]
        logs["weight_history"] = history
        save_daily_logs(logs)

    sorted_hist = sorted(history, key=lambda x: x.get("date", ""))

    enriched_history = []
    prev_w = None
    for idx, item in enumerate(sorted_hist):
        w = item.get("weight", 0)
        d_str = item.get("date", "")
        is_monday = False
        try:
            dt = datetime.strptime(d_str, "%Y-%m-%d")
            is_monday = (dt.weekday() == 0)
        except Exception:
            pass

        diff_prev = round(w - prev_w, 2) if prev_w is not None else 0.0
        diff_total = round(w - init_w, 2)
        prev_w = w

        enriched_history.append({
            "date": d_str,
            "weight": w,
            "notes": item.get("notes", ""),
            "is_monday": is_monday,
            "is_initial": (idx == 0),
            "diff_prev": diff_prev,
            "diff_total": diff_total
        })

    is_today_monday = (get_spain_now().weekday() == 0)

    return {
        "ok": True,
        "initial_weight": init_w,
        "current_weight": current_w,
        "target_weight": target_w,
        "lost_kg": round(init_w - current_w, 2),
        "is_today_monday": is_today_monday,
        "history": list(reversed(enriched_history))  # Lo más reciente primero
    }


@app.post("/api/weight/log")
def log_weight_entry(payload: WeightLogRequest):
    today = payload.date_str or get_spain_today_str()
    logs = get_daily_logs()
    history = logs.get("weight_history", [])

    found = False
    for entry in history:
        if entry.get("date") == today:
            entry["weight"] = payload.weight
            entry["notes"] = payload.notes or "Pesaje registrado"
            found = True
            break
    if not found:
        history.append({
            "date": today,
            "weight": payload.weight,
            "notes": payload.notes or "Pesaje registrado"
        })

    logs["weight_history"] = history
    save_daily_logs(logs)

    # Actualizar peso en perfil
    profile = get_profile()
    if profile:
        profile["weight"] = payload.weight
        metabolism = calculate_metabolism(
            weight=payload.weight,
            height=profile.get("height", 175),
            age=profile.get("age", 30),
            sex=profile.get("sex", "male"),
            activity_level=profile.get("activity_level", "gym_5_days"),
            goal=profile.get("goal", "fat_loss"),
            target_loss_kg=profile.get("target_loss_kg", 8.0),
            target_days=profile.get("target_days", 60)
        )
        profile.update(metabolism)
        save_profile(profile)

    return {"ok": True, "weight": payload.weight, "profile": profile}


# --- RACHA SEMANAL (7 DÍAS L-D) ---

@app.get("/api/progress/streak")
def get_weekly_streak():
    """Calcula la mini-racha semanal de 7 puntos (Lunes a Domingo) de agua y entrenamiento."""
    week_days = get_spain_week_days()
    logs = get_daily_logs()
    water_logs = logs.get("water_daily", {})
    workouts = initialize_workouts_if_empty()
    workout_days = {d["id"]: d for d in workouts.get("days", [])}

    profile = get_profile()
    target_liters = profile.get("water_target_liters", 2.8)
    target_ml = int(target_liters * 1000)

    completed_days_count = 0
    total_days_evaluated = 0
    streak_days = []

    for item in week_days:
        d_id = item["day_id"]
        d_date = item["date"]
        is_today = item["is_today"]
        is_past = item["is_past"]
        is_future = item["is_future"]

        # 1. Agua
        water_current = water_logs.get(d_date, 0)
        water_pct = min(100, round((water_current / target_ml) * 100, 1)) if target_ml else 0
        water_done = (water_pct >= 80)

        # 2. Entrenamiento
        w_data = workout_days.get(d_id, {})
        workout_type = w_data.get("type", "Entrenamiento")
        is_rest = w_data.get("is_rest", False)
        workout_done = w_data.get("completed", False)

        # Cumplimiento del día
        if is_rest:
            day_completed = water_done or (is_past or is_today)
        else:
            day_completed = workout_done or water_done

        if is_past or is_today:
            total_days_evaluated += 1
            if day_completed:
                completed_days_count += 1

        day_status = "upcoming"
        if is_today:
            day_status = "completed" if (workout_done and (water_done or is_rest)) else "in_progress"
        elif is_past:
            day_status = "completed" if day_completed else "missed"

        streak_days.append({
            "day_id": d_id,
            "day_name": item["day_name"],
            "day_letter": item["day_letter"],
            "date": d_date,
            "is_today": is_today,
            "is_past": is_past,
            "is_future": is_future,
            "water_ml": water_current,
            "water_target_ml": target_ml,
            "water_pct": water_pct,
            "water_done": water_done,
            "workout_type": workout_type,
            "is_rest": is_rest,
            "workout_done": workout_done,
            "day_completed": day_completed,
            "day_status": day_status
        })

    return {
        "ok": True,
        "current_week": get_spain_week_key(),
        "completed_days_count": completed_days_count,
        "total_days_evaluated": max(1, total_days_evaluated),
        "streak_badge": f"{completed_days_count}/{total_days_evaluated} días",
        "days": streak_days
    }


# --- AJUSTES Y CONFIGURACIÓN ---

@app.get("/api/config")
def get_app_config():
    cfg = get_config()
    key = get_effective_gemini_key()
    masked_key = f"{key[:4]}...{key[-4:]}" if len(key) > 8 else ("Configurada" if key else "")
    return {
        "has_gemini_key": bool(key),
        "masked_key": masked_key,
        "byok_only": is_byok_only_mode(),
        "ai_model": cfg.get("ai_model", "gemini-2.5-flash"),
        "theme": cfg.get("theme", "auto")
    }


@app.post("/api/config")
def update_app_config(payload: ConfigRequest):
    cfg = get_config()
    if not is_byok_only_mode() and payload.gemini_api_key is not None:
        cfg["gemini_api_key"] = payload.gemini_api_key.strip()
    if payload.ai_model is not None:
        cfg["ai_model"] = payload.ai_model.strip()
    if payload.theme is not None:
        cfg["theme"] = payload.theme.strip()
    save_config(cfg)
    return {"ok": True, "message": "Configuración guardada"}


# --- RESET GENERAL (EMPEZAR DE CERO) ---

@app.post("/api/reset-all")
def reset_all_application_data(payload: Optional[ResetRequest] = None):
    """
    Borra todos los datos de usuario (perfil, plan, despensa, compra, entrenamientos, báscula y chat)
    para permitir empezar desde cero.
    """
    keep_key = True
    if payload is not None:
        keep_key = payload.keep_gemini_key
    result = reset_all_data(keep_gemini_key=keep_key)
    return result


def run():
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8501"))
    reload_enabled = os.environ.get("RELOAD", "false").lower() in ("1", "true", "yes")
    uvicorn.run("server:app", host=host, port=port, reload=reload_enabled)


if __name__ == "__main__":
    run()
