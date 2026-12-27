"""
Nutritional & Metabolic Calculator for NutriFit AI.
Calculates BMR, TDEE, Caloric Targets based on goal,
and distributions across 3 main meals (Desayuno, Almuerzo, Cena).
"""
from typing import Dict, Any


def calculate_metabolism(
    weight: float,
    height: float,
    age: int,
    sex: str = "male",
    activity_level: str = "gym_5_days",
    goal: str = "fat_loss",
    target_loss_kg: float = 8.0,
    target_days: int = 60
) -> Dict[str, Any]:
    """
    Calcula el gasto energético y los objetivos nutricionales.
    Fórmula Mifflin-St Jeor + factor de actividad física de 5 días.
    Distribución en 3 comidas sencillas al día (Desayuno, Almuerzo, Cena).
    """
    # 1. Tasa Metabólica Basal (BMR)
    if str(sex).lower() == "female":
        bmr = 10 * weight + 6.25 * height - 5 * age - 161
    else:
        bmr = 10 * weight + 6.25 * height - 5 * age + 5

    # 2. Factor de actividad física (Gimnasio 5 días: 3 musculación + 2 cardio)
    activity_factors = {
        "sedentary": 1.2,
        "light": 1.375,
        "gym_5_days": 1.5,
        "gym_5_days_intense": 1.6,
        "athlete": 1.7
    }
    factor = activity_factors.get(activity_level, 1.5)
    tdee = bmr * factor  # Gasto Energético Total Diario

    # 3. Objetivo calórico según la meta seleccionada
    goal_clean = str(goal).lower()
    if "manten" in goal_clean:
        target_calories = round(tdee, 0)
        daily_deficit = 0
        goal_label = "Mantenimiento y Rendimiento"
    elif "ganar" in goal_clean or "muscul" in goal_clean or "gain" in goal_clean:
        target_calories = round(tdee + 250, 0)
        daily_deficit = -250
        goal_label = "Ganar Masa Muscular"
    else:  # fat_loss / perder grasa (por defecto)
        # Déficit moderado y sostenible (~500 kcal/día)
        deficit = 500
        target_calories = max(1500.0, round(tdee - deficit, 0))
        daily_deficit = round(tdee - target_calories, 0)
        goal_label = "Pérdida de Grasa & Definición"

    # 4. Distribución de Macronutrientes
    # Proteína: 2.0g por kg (fundamental para preservar o crear músculo)
    protein_g = round(weight * 2.0, 0)
    protein_kcal = protein_g * 4

    # Grasas saludables (AOVE, frutos secos, pescados): 0.8g por kg
    fat_g = round(weight * 0.8, 0)
    fat_kcal = fat_g * 9

    # Carbohidratos: El resto de calorías
    remaining_kcal = max(300.0, target_calories - protein_kcal - fat_kcal)
    carbs_g = round(remaining_kcal / 4, 0)
    carbs_kcal = carbs_g * 4

    final_calories = round(protein_kcal + fat_kcal + carbs_kcal, 0)

    # 5. Fibra recomendada
    fiber_target_g = 30

    # 6. Objetivo de agua diario (mínimo 2.5 L)
    water_target_liters = round(max(2.5, (weight * 0.035)), 1)

    # 7. Distribución en 3 comidas al día (Desayuno 30%, Almuerzo 40%, Cena 30%)
    meals_distribution = {
        "desayuno": {
            "name": "Desayuno",
            "pct": 30,
            "calories": round(final_calories * 0.30),
            "protein_g": round(protein_g * 0.30),
            "carbs_g": round(carbs_g * 0.30),
            "fat_g": round(fat_g * 0.30),
            "fiber_g": 8,
            "description": "Desayuno sencillo, rápido y saciante con ingredientes básicos y accesibles."
        },
        "comida": {
            "name": "Almuerzo (Trabajo)",
            "pct": 40,
            "calories": round(final_calories * 0.40),
            "protein_g": round(protein_g * 0.40),
            "carbs_g": round(carbs_g * 0.45),
            "fat_g": round(fat_g * 0.35),
            "fiber_g": 12,
            "description": "Comida del menú diario en el trabajo seleccionando los mejores platos."
        },
        "cena": {
            "name": "Cena",
            "pct": 30,
            "calories": round(final_calories * 0.30),
            "protein_g": round(protein_g * 0.30),
            "carbs_g": round(carbs_g * 0.25),
            "fat_g": round(fat_g * 0.35),
            "fiber_g": 10,
            "description": "Cena ligera a la plancha o microondas, fácil y barata de preparar."
        }
    }

    return {
        "bmr": round(bmr, 0),
        "tdee": round(tdee, 0),
        "target_calories": final_calories,
        "daily_deficit": daily_deficit,
        "goal": goal,
        "goal_label": goal_label,
        "target_loss_kg": target_loss_kg,
        "target_days": target_days,
        "weekly_target_loss_kg": round(target_loss_kg / (max(target_days, 1) / 7), 2) if target_days else 0.5,
        "macros": {
            "protein_g": protein_g,
            "protein_pct": round((protein_kcal / final_calories) * 100, 1),
            "carbs_g": carbs_g,
            "carbs_pct": round((carbs_kcal / final_calories) * 100, 1),
            "fat_g": fat_g,
            "fat_pct": round((fat_kcal / final_calories) * 100, 1),
            "fiber_g": fiber_target_g
        },
        "water_target_liters": water_target_liters,
        "meals_distribution": meals_distribution,
        "gym_days_weekly": 5
    }
