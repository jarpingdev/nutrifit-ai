"""
Data persistence and JSON management for NutriFit AI.
Handles profile, meal plans, workouts, daily tracking, and configuration.
"""
from contextvars import ContextVar
import json
import logging
import os
from pathlib import Path
from threading import Lock
from typing import Dict, Any, List
from core.timezone_utils import get_spain_now

logger = logging.getLogger(__name__)

# Clave Gemini por petición (BYOK vía cabecera X-Gemini-Api-Key), aislada por contexto async/thread
_request_gemini_key: ContextVar[str] = ContextVar("request_gemini_key", default="")


def set_request_gemini_key(api_key: str):
    """Establece la clave Gemini del usuario para la petición actual."""
    return _request_gemini_key.set((api_key or "").strip())


def reset_request_gemini_key(token) -> None:
    """Restaura el contexto de clave Gemini al terminar la petición."""
    _request_gemini_key.reset(token)


def is_byok_only_mode() -> bool:
    """Si BYOK_ONLY=true, el servidor nunca usa ni guarda una API key global en disco/entorno."""
    return os.environ.get("BYOK_ONLY", "false").strip().lower() in ("1", "true", "yes")

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"

DATA_DIR.mkdir(parents=True, exist_ok=True)
CONFIG_DIR.mkdir(parents=True, exist_ok=True)

_lock = Lock()

PROFILE_FILE = DATA_DIR / "profile.json"
MEAL_PLAN_FILE = DATA_DIR / "meal_plan.json"
RECIPE_HISTORY_FILE = DATA_DIR / "recipe_history.json"
WORKOUTS_FILE = DATA_DIR / "workouts.json"
DAILY_LOGS_FILE = DATA_DIR / "daily_logs.json"
CONFIG_FILE = CONFIG_DIR / "config.json"
PANTRY_FILE = DATA_DIR / "pantry.json"
SHOPPING_CHECKED_FILE = DATA_DIR / "shopping_checked.json"
COACH_CHAT_FILE = DATA_DIR / "coach_chat.json"


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.warning("Error al leer %s: %s", path, e)
        return default


def _write_json(path: Path, data: Any) -> None:
    temp_path = path.with_suffix(".tmp")
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(temp_path, path)


# --- PROFILE ---
def get_profile() -> Dict[str, Any]:
    with _lock:
        return _read_json(PROFILE_FILE, {})


def save_profile(profile_data: Dict[str, Any]) -> None:
    with _lock:
        _write_json(PROFILE_FILE, profile_data)


# --- MEAL PLAN ---
def get_meal_plan() -> Dict[str, Any]:
    with _lock:
        return _read_json(MEAL_PLAN_FILE, {})


def save_meal_plan(plan_data: Dict[str, Any]) -> None:
    with _lock:
        _write_json(MEAL_PLAN_FILE, plan_data)


# --- RECIPE HISTORY (Anti-repetición) ---
def get_recipe_history() -> List[str]:
    with _lock:
        return _read_json(RECIPE_HISTORY_FILE, [])


def append_to_recipe_history(recipe_names: List[str]) -> None:
    with _lock:
        history = _read_json(RECIPE_HISTORY_FILE, [])
        for name in recipe_names:
            clean = name.strip()
            if clean and clean not in history:
                history.append(clean)
        # Mantener las últimas 150 recetas para no saturar memoria
        if len(history) > 150:
            history = history[-150:]
        _write_json(RECIPE_HISTORY_FILE, history)


# --- WORKOUTS ---
def get_workouts() -> Dict[str, Any]:
    with _lock:
        return _read_json(WORKOUTS_FILE, {})


def save_workouts(workouts_data: Dict[str, Any]) -> None:
    with _lock:
        _write_json(WORKOUTS_FILE, workouts_data)


# --- DAILY LOGS (Agua, Peso, Comidas hechas) ---
def get_daily_logs() -> Dict[str, Any]:
    with _lock:
        return _read_json(DAILY_LOGS_FILE, {})


def save_daily_logs(logs_data: Dict[str, Any]) -> None:
    with _lock:
        _write_json(DAILY_LOGS_FILE, logs_data)


# --- CONFIG (API Key, Theme) ---
def get_config() -> Dict[str, Any]:
    with _lock:
        return _read_json(CONFIG_FILE, {
            "gemini_api_key": "",
            "ai_model": "gemini-2.5-flash",
            "theme": "dark"
        })


def save_config(config_data: Dict[str, Any]) -> None:
    with _lock:
        _write_json(CONFIG_FILE, config_data)


def get_effective_gemini_key() -> str:
    """
    Devuelve la API key de Gemini efectiva para la petición actual:
    1. Cabecera BYOK del usuario (`X-Gemini-Api-Key`) si viene en la petición.
    2. Si `BYOK_ONLY=true`, nunca usa claves globales del servidor.
    3. En modo self-hosted, recurre a `config.json` o a la variable `GEMINI_API_KEY`.
    """
    req_key = _request_gemini_key.get("")
    if req_key:
        return req_key
    if is_byok_only_mode():
        return ""
    cfg = get_config()
    return (cfg.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY", "")).strip()


# --- PANTRY & DESPENSA ---
def get_pantry() -> List[str]:
    with _lock:
        return _read_json(PANTRY_FILE, [])


def save_pantry(items: List[str]) -> None:
    with _lock:
        cleaned = []
        for it in items:
            s = str(it).strip()
            if s and s not in cleaned:
                cleaned.append(s)
        _write_json(PANTRY_FILE, cleaned)


def get_shopping_checked_state() -> List[str]:
    with _lock:
        return _read_json(SHOPPING_CHECKED_FILE, [])


def save_shopping_checked_state(checked: List[str]) -> None:
    with _lock:
        _write_json(SHOPPING_CHECKED_FILE, checked)


# --- COACH IA CHAT (PERSISTENCIA) ---
def get_coach_chat() -> List[Dict[str, Any]]:
    with _lock:
        return _read_json(COACH_CHAT_FILE, [])


def save_coach_chat(messages: List[Dict[str, Any]]) -> None:
    with _lock:
        _write_json(COACH_CHAT_FILE, messages)


def append_coach_chat_message(sender: str, text: str) -> List[Dict[str, Any]]:
    with _lock:
        chat = _read_json(COACH_CHAT_FILE, [])
        chat.append({
            "sender": sender,
            "text": text,
            "timestamp": get_spain_now().strftime("%Y-%m-%d %H:%M:%S")
        })
        if len(chat) > 100:
            chat = chat[-100:]
        _write_json(COACH_CHAT_FILE, chat)
        return chat


def clear_coach_chat() -> None:
    with _lock:
        _write_json(COACH_CHAT_FILE, [])


# --- RESETEAR TODOS LOS DATOS (EMPEZAR DE CERO) ---
def reset_all_data(keep_gemini_key: bool = True) -> Dict[str, Any]:
    """
    Resetea todos los datos almacenados para que el usuario pueda empezar desde cero.
    Mantiene la API key de Gemini si keep_gemini_key es True.
    """
    with _lock:
        # 1. Perfil limpio (vacío para que el usuario pueda introducir sus datos de nuevo)
        _write_json(PROFILE_FILE, {})

        # 2. Despensa y nevera vacías
        _write_json(PANTRY_FILE, [])

        # 3. Lista de la compra: checks limpios
        _write_json(SHOPPING_CHECKED_FILE, [])

        # 4. Logs diarios: historial de pesajes y registros de agua vacíos
        _write_json(DAILY_LOGS_FILE, {
            "weight_history": [],
            "water_daily": {}
        })

        # 5. Rutina de entrenamiento limpia (sin días completados ni registros de peso)
        try:
            from core.workout_planner import DEFAULT_ROUTINE
            import copy
            clean_routine = copy.deepcopy(DEFAULT_ROUTINE)
            for day in clean_routine.get("days", []):
                day["completed"] = False
                for ex in day.get("exercises", []):
                    ex["completed"] = False
                    if "logs" in ex:
                        del ex["logs"]
            _write_json(WORKOUTS_FILE, clean_routine)
        except Exception as e:
            logger.warning("Error reseteando rutina: %s", e)
            _write_json(WORKOUTS_FILE, {})

        # 6. Historial de recetas anti-repetición limpio
        _write_json(RECIPE_HISTORY_FILE, [])

        # 7. Historial de chat del Coach limpio
        _write_json(COACH_CHAT_FILE, [])

        # 8. Menú semanal limpio (vacío para que se regenere con el nuevo perfil)
        _write_json(MEAL_PLAN_FILE, {})

        # 9. Configuración
        current_cfg = _read_json(CONFIG_FILE, {})
        new_cfg = {
            "gemini_api_key": current_cfg.get("gemini_api_key", "") if keep_gemini_key else "",
            "ai_model": current_cfg.get("ai_model", "gemini-2.5-flash"),
            "theme": current_cfg.get("theme", "dark")
        }
        _write_json(CONFIG_FILE, new_cfg)

        return {
            "ok": True,
            "message": "Todos los datos han sido reseteados correctamente. Puedes empezar desde cero.",
            "kept_gemini_key": bool(new_cfg.get("gemini_api_key"))
        }
