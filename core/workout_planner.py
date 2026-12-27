"""
Workout program manager for NutriFit AI.
5-Day split intercalating 3 days of strength/musculation + 2 days of moderate cardio.
Balanced and sustainable: non-exhausting, preserves muscle, burns fat.
"""
import copy
from typing import Dict, Any, Optional
from core.database import get_workouts, save_workouts
from core.timezone_utils import get_spain_now, get_spain_week_key


DEFAULT_ROUTINE = {
    "program_name": "Rutina 5 Días (3 Musculación + 2 Cardio Intercalados)",
    "description": "Diseñada para no ser pesada ni agotadora: intercala fuerza y cardio moderado para quemar grasa y tonificar sin sobreentrenar.",
    "days": [
        {
            "id": "day_1",
            "day_name": "Lunes",
            "category": "musculacion",
            "type": "🏋️ Musculación: Torso (Pecho, Espalda y Brazos)",
            "duration_min": 45,
            "is_rest": False,
            "overview": "4 ejercicios básicos para tonificar tronco superior sin fatigarse en exceso.",
            "exercises": [
                {
                    "id": "ex_1",
                    "name": "Press de Banca o Mancuernas (Pecho)",
                    "sets": 3,
                    "reps": "8 - 10",
                    "rest_sec": 90,
                    "tips": "Movimiento controlado al bajar, empuje firme sin bloquear codos.",
                    "completed": False
                },
                {
                    "id": "ex_2",
                    "name": "Jalón al Pecho en Polea o Remo en Máquina (Espalda)",
                    "sets": 3,
                    "reps": "10 - 12",
                    "rest_sec": 75,
                    "tips": "Lleva la barra o agarre hacia el pecho apretando las escápulas atrás.",
                    "completed": False
                },
                {
                    "id": "ex_3",
                    "name": "Elevaciones Laterales con Mancuernas (Hombros)",
                    "sets": 3,
                    "reps": "12 - 15",
                    "rest_sec": 60,
                    "tips": "Peso ligero y controlado, sube hasta la altura de los hombros sin dar tirones.",
                    "completed": False
                },
                {
                    "id": "ex_4",
                    "name": "Extensiones de Tríceps en Polea + Curl de Bíceps",
                    "sets": 3,
                    "reps": "12",
                    "rest_sec": 60,
                    "tips": "Superserie rápida para brazos, manteniendo los codos fijos al costado.",
                    "completed": False
                }
            ]
        },
        {
            "id": "day_2",
            "day_name": "Martes",
            "category": "cardio",
            "type": "🏃 Cardio Moderado (Quema de Grasa sin Impacto)",
            "duration_min": 35,
            "is_rest": False,
            "overview": "Cardio continuo a ritmo agradable: no desgasta los músculos y activa el metabolismo.",
            "exercises": [
                {
                    "id": "ex_c1",
                    "name": "Cinta con Inclinación (Caminata Rápida)",
                    "sets": 1,
                    "reps": "25 - 30 min",
                    "rest_sec": 0,
                    "tips": "Inclinación al 4-6% a velocidad 5.0 - 5.5 km/h. Ritmo continuo donde puedas hablar.",
                    "completed": False
                },
                {
                    "id": "ex_c2",
                    "name": "Bicicleta Estática o Elíptica Suave",
                    "sets": 1,
                    "reps": "10 min",
                    "rest_sec": 0,
                    "tips": "Pedaleo suave a cadencia constante para enfriar y soltar piernas.",
                    "completed": False
                },
                {
                    "id": "ex_c3",
                    "name": "Estiramientos generales y movilidad",
                    "sets": 1,
                    "reps": "5 min",
                    "rest_sec": 0,
                    "tips": "Estira espalda, cuello, cuádriceps e isquiotibiales con respiraciones profundas.",
                    "completed": False
                }
            ]
        },
        {
            "id": "day_3",
            "day_name": "Miércoles",
            "category": "musculacion",
            "type": "🏋️ Musculación: Pierna y Abdomen",
            "duration_min": 45,
            "is_rest": False,
            "overview": "Tren inferior y core con máquinas guiadas, seguro y eficaz sin forzar la espalda.",
            "exercises": [
                {
                    "id": "ex_5",
                    "name": "Prensa de Piernas o Sentadilla Asistida",
                    "sets": 3,
                    "reps": "10 - 12",
                    "rest_sec": 90,
                    "tips": "Pies a la anchura de hombros, baja a 90 grados sin despegar lumbares.",
                    "completed": False
                },
                {
                    "id": "ex_6",
                    "name": "Extensión de Cuádriceps en Máquina",
                    "sets": 3,
                    "reps": "12 - 15",
                    "rest_sec": 60,
                    "tips": "Aguanta 1 segundo arriba apretando los cuádriceps y baja despacio.",
                    "completed": False
                },
                {
                    "id": "ex_7",
                    "name": "Curl Femoral Tumbado o Sentado",
                    "sets": 3,
                    "reps": "12",
                    "rest_sec": 60,
                    "tips": "Trabajo específico de parte trasera del muslo, sin levantar la cadera.",
                    "completed": False
                },
                {
                    "id": "ex_8",
                    "name": "Plancha Abdominal en Suelo",
                    "sets": 3,
                    "reps": "30 - 45 seg",
                    "rest_sec": 45,
                    "tips": "Apoya antebrazos, cuerpo recto en tabla y ombligo hacia adentro.",
                    "completed": False
                }
            ]
        },
        {
            "id": "day_4",
            "day_name": "Jueves",
            "category": "cardio",
            "type": "🏃 Cardio Suave & Recuperación Activa",
            "duration_min": 35,
            "is_rest": False,
            "overview": "Sesión ligera para oxidar grasa y recuperar la musculatura de cara al viernes.",
            "exercises": [
                {
                    "id": "ex_c4",
                    "name": "Elíptica o Cinta Andadora Continua",
                    "sets": 1,
                    "reps": "30 min",
                    "rest_sec": 0,
                    "tips": "Ritmo moderado y relajado, manteniendo pulsaciones en zona 2 (115-130 ppm).",
                    "completed": False
                },
                {
                    "id": "ex_c5",
                    "name": "Elevación de Gemelos en Máquina o Escalón",
                    "sets": 3,
                    "reps": "15 reps",
                    "rest_sec": 45,
                    "tips": "Sube en puntillas aguantando 1 segundo arriba y estira bien abajo.",
                    "completed": False
                }
            ]
        },
        {
            "id": "day_5",
            "day_name": "Viernes",
            "category": "musculacion",
            "type": "🏋️ Musculación: Full Body (Fuerza General)",
            "duration_min": 45,
            "is_rest": False,
            "overview": "Activación completa de todo el cuerpo para cerrar la semana con gran estímulo.",
            "exercises": [
                {
                    "id": "ex_9",
                    "name": "Sentadilla Goblet con Mancuerna o Prensa",
                    "sets": 3,
                    "reps": "10",
                    "rest_sec": 90,
                    "tips": "Sostén una mancuerna frente al pecho y desciende manteniendo el torso erguido.",
                    "completed": False
                },
                {
                    "id": "ex_10",
                    "name": "Remo en Polea Baja o con Mancuernas",
                    "sets": 3,
                    "reps": "10 - 12",
                    "rest_sec": 75,
                    "tips": "Tira hacia la cintura con los codos pegados al cuerpo.",
                    "completed": False
                },
                {
                    "id": "ex_11",
                    "name": "Press Militar con Mancuernas (Hombros)",
                    "sets": 3,
                    "reps": "10 - 12",
                    "rest_sec": 75,
                    "tips": "Empuja hacia arriba con control sin arquear la espalda.",
                    "completed": False
                },
                {
                    "id": "ex_12",
                    "name": "Crunch Abdominal o Elevación de Rodillas",
                    "sets": 3,
                    "reps": "15",
                    "rest_sec": 45,
                    "tips": "Enrolla el tronco contrayendo el abdomen, expulsando el aire.",
                    "completed": False
                }
            ]
        },
        {
            "id": "day_6",
            "day_name": "Sábado",
            "category": "descanso",
            "type": "🚶 Descanso Activo (Paseo Libre)",
            "duration_min": 0,
            "is_rest": True,
            "overview": "Día libre del gimnasio. Sal a caminar o dar un paseo relajante.",
            "exercises": [
                {
                    "id": "ex_rest_1",
                    "name": "Paseo al aire libre (7.000 - 10.000 pasos)",
                    "sets": 1,
                    "reps": "Paseo libre",
                    "rest_sec": 0,
                    "tips": "Caminar activa la circulación, ayuda a la digestión y desconecta la mente.",
                    "completed": False
                }
            ]
        },
        {
            "id": "day_7",
            "day_name": "Domingo",
            "category": "descanso",
            "type": "🛌 Descanso Total & Recarga",
            "duration_min": 0,
            "is_rest": True,
            "overview": "Descanso total para empezar el lunes con la máxima energía.",
            "exercises": [
                {
                    "id": "ex_rest_2",
                    "name": "Descanso y sueño reparador",
                    "sets": 1,
                    "reps": "Día libre",
                    "rest_sec": 0,
                    "tips": "Duerme bien y deja preparado el pesaje en ayunas del lunes por la mañana.",
                    "completed": False
                }
            ]
        }
    ]
}


def initialize_workouts_if_empty(force_reload: bool = False) -> Dict[str, Any]:
    current = get_workouts()
    curr_week = get_spain_week_key()
    if force_reload or not current or "days" not in current or len(current.get("days", [])) < 7:
        routine = copy.deepcopy(DEFAULT_ROUTINE)
        routine["current_week"] = curr_week
        save_workouts(routine)
        return routine
    # Comprobar si la rutina tiene la estructura antigua y actualizarla
    first_type = current["days"][0].get("type", "")
    if "Empuje" in first_type or "PPL" in str(current.get("program_name", "")):
        routine = copy.deepcopy(DEFAULT_ROUTINE)
        routine["current_week"] = curr_week
        save_workouts(routine)
        return routine
    # Reset semanal automático los lunes a las 00:00 hora española
    if current.get("current_week") != curr_week:
        current["current_week"] = curr_week
        for d in current.get("days", []):
            d["completed"] = False
            for ex in d.get("exercises", []):
                ex["completed"] = False
        save_workouts(current)
    return current


def toggle_workout_day_status(day_id: str, completed: Optional[bool] = None) -> Dict[str, Any]:
    """Marca o desmarca un día completo de entrenamiento."""
    workouts = initialize_workouts_if_empty()
    for day in workouts.get("days", []):
        if day["id"] == day_id:
            curr = day.get("completed", False)
            new_val = (not curr) if completed is None else completed
            day["completed"] = new_val
            for ex in day.get("exercises", []):
                ex["completed"] = new_val
            save_workouts(workouts)
            return workouts
    return workouts


def log_exercise_set(day_id: str, exercise_id: str, set_num: int, weight_kg: float, reps_done: int) -> Dict[str, Any]:
    workouts = initialize_workouts_if_empty()
    for day in workouts.get("days", []):
        if day["id"] == day_id:
            for ex in day.get("exercises", []):
                if ex["id"] == exercise_id:
                    logs = ex.get("logs", [])
                    logs.append({
                        "set": set_num,
                        "weight_kg": weight_kg,
                        "reps_done": reps_done,
                        "timestamp": get_spain_now().strftime("%H:%M")
                    })
                    ex["logs"] = logs
                    ex["completed"] = True
                    save_workouts(workouts)
                    return workouts
    return workouts
