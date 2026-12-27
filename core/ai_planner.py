"""
AI Meal Planner & Recipe Engine for NutriFit AI.
Ultra-simple, budget-friendly supermarket recipes for 3 meals a day:
- Desayuno (rápido, barato y proteico)
- Almuerzo (menú en el trabajo con recomendador inteligente de platos y cantidades)
- Cena (ligera, fácil y económica)
"""
import json
import logging
import random
import re
from typing import Dict, Any, List, Optional
from core.database import (
    get_profile,
    get_config, get_effective_gemini_key, get_meal_plan, save_meal_plan,
    get_pantry, save_pantry,
    get_shopping_checked_state, save_shopping_checked_state
)

logger = logging.getLogger(__name__)


# --- RECETAS SIMPLES, BARATAS Y ACCESIBLES DE SUPERMERCADO ---
SIMPLE_RECIPES = {
    "desayuno": [
        {
            "name": "Tortilla Francesa con Tostada Integral y Pechuga de Pavo",
            "time_min": 8,
            "calories": 410,
            "protein_g": 36,
            "carbs_g": 28,
            "fat_g": 16,
            "fiber_g": 4,
            "ingredients": [
                "2-3 huevos camperos",
                "2 rebanadas de pan integral 100%",
                "4 lonchas de pechuga de pavo (+90% carne)",
                "1 cucharadita de aceite de oliva virgen extra",
                "Café solo o con leche desnatada / vegetal"
            ],
            "steps": [
                "Bate los huevos con una pizca de sal.",
                "Haz la tortilla en una sartén antiadherente con unas gotas de aceite de oliva.",
                "Tuesta las dos rebanadas de pan integral y coloca el pavo dentro o al lado."
            ],
            "tip": "La pechuga de pavo (+90% carne) y los huevos camperos tamaño L son la base proteica más limpia y económica."
        },
        {
            "name": "Tazón de Queso Fresco Batido 0% con Avena y Plátano",
            "time_min": 4,
            "calories": 390,
            "protein_g": 35,
            "carbs_g": 48,
            "fat_g": 6,
            "fiber_g": 6,
            "ingredients": [
                "250g queso fresco batido 0% (medio bote)",
                "40g copos de avena integrales",
                "1 plátano maduro en rodajas",
                "Canela en polvo al gusto",
                "Un puñado pequeño de nueces o almendras (15g)"
            ],
            "steps": [
                "Sirve el queso fresco batido en un bol.",
                "Añade los copos de avena y mezcla bien.",
                "Corta el plátano por encima, añade las nueces y espolvorea canela."
            ],
            "tip": "El queso fresco batido 0% aporta casi 40g de proteína pura sin grasa por muy poco coste."
        },
        {
            "name": "Huevos Revueltos con Atún al Natural y Tostada con Tomate",
            "time_min": 7,
            "calories": 420,
            "protein_g": 40,
            "carbs_g": 26,
            "fat_g": 16,
            "fiber_g": 4,
            "ingredients": [
                "2 huevos enteros + 1 clara (o 3 huevos)",
                "1 lata de atún claro al natural bien escurrida",
                "1-2 rebanadas de pan integral",
                "Tomate natural rallado",
                "Chorrito de AOVE y orégano"
            ],
            "steps": [
                "En una sartén caliente con unas gotas de aceite, echa los huevos y el atún escurrido.",
                "Remueve a fuego medio-bajo durante 2 minutos hasta que cuaje jugoso.",
                "Unta el tomate rallado en las tostadas con un hilo de aceite y sirve junto a los huevos."
            ],
            "tip": "El atún al natural en conserva sale muy económico y es proteína limpia instantánea."
        },
        {
            "name": "Tostadas Integrales con Jamón Serrano y Tomate Natural",
            "time_min": 5,
            "calories": 380,
            "protein_g": 32,
            "carbs_g": 30,
            "fat_g": 14,
            "fiber_g": 5,
            "ingredients": [
                "2 rebanadas de pan integral tostado",
                "60g de jamón serrano reserva (retirar grasa visible)",
                "Tomate natural triturado o rallado",
                "1 cucharadita de aceite de oliva virgen extra",
                "1 café con leche o té"
            ],
            "steps": [
                "Tuesta el pan.",
                "Unta el tomate con una pizca de sal y un hilo de aceite de oliva.",
                "Coloca encima las lonchas de jamón serrano y acompaña de tu café."
            ],
            "tip": "El jamón serrano en lonchas finas es muy saciante y típico de cualquier desayuno mediterráneo."
        },
        {
            "name": "Yogur Griego Natural con Avena, Manzana y Canela",
            "time_min": 4,
            "calories": 400,
            "protein_g": 28,
            "carbs_g": 46,
            "fat_g": 12,
            "fiber_g": 6,
            "ingredients": [
                "2 yogures griegos naturales sin azúcar (o 1 yogur proteico)",
                "40g copos de avena integrales",
                "1 manzana picada en dados",
                "Canela molida",
                "15g de cacahuetes tostados sin sal"
            ],
            "steps": [
                "Vierte los yogures en un tazón.",
                "Agrega la avena, la manzana picada y los cacahuetes.",
                "Remueve y añade canela abundante al gusto."
            ],
            "tip": "Los cacahuetes tostados sin sal son el fruto seco más barato con alto aporte de grasa saludable."
        },
        {
            "name": "Tortilla de 3 Huevos con Jamón Cocido y Fruta Fresca",
            "time_min": 8,
            "calories": 420,
            "protein_g": 38,
            "carbs_g": 24,
            "fat_g": 18,
            "fiber_g": 4,
            "ingredients": [
                "3 huevos medianos",
                "60g jamón cocido extra (o taquitos de pavo)",
                "1 rebanada de pan integral o 1 pieza de fruta (kiwi o naranja)",
                "1 cucharadita de aceite de oliva virgen extra"
            ],
            "steps": [
                "Pica el jamón cocido y bátelo junto a los 3 huevos.",
                "Cuaja la tortilla en la sartén por ambos lados.",
                "Sirve con la tostada o toma la fruta de postre."
            ],
            "tip": "Súper rápido y saciante para aguantar toda la mañana sin picar entre horas."
        }
    ],
    "comida": [
        {
            "name": "Pechuga de Pollo a la Plancha con Arroz y Ensalada Mixta",
            "time_min": 15,
            "calories": 580,
            "protein_g": 52,
            "carbs_g": 50,
            "fat_g": 16,
            "fiber_g": 6,
            "ingredients": [
                "200g pechuga de pollo fileteada",
                "Vasito de arroz integral o blanco microondas (1 minuto)",
                "Bolsa de ensalada mezcla gourmet",
                "1 tomate de ensalada en rodajas",
                "1 cucharada de aceite de oliva y vinagre"
            ],
            "steps": [
                "Calienta el vasito de arroz 1 minuto en el microondas.",
                "Haz los filetes de pollo a la plancha con sal, pimienta y ajo en polvo.",
                "Sirve el pollo junto al arroz y la ensalada aliñada."
            ],
            "tip": "Los vasitos de arroz microondas ahorran tiempo y permiten controlar la ración exacta."
        },
        {
            "name": "Macarrones Integrales con Carne Picada Magra y Salsa de Tomate",
            "time_min": 18,
            "calories": 620,
            "protein_g": 48,
            "carbs_g": 65,
            "fat_g": 18,
            "fiber_g": 8,
            "ingredients": [
                "90g macarrones integrales",
                "180g carne picada magra de pollo o pavo",
                "150g salsa de tomate natural o triturado",
                "1 cucharadita de aceite de oliva virgen extra",
                "Sal y orégano abundante"
            ],
            "steps": [
                "Cuece los macarrones en agua hirviendo con sal 9 minutos.",
                "Dora la carne picada sazonada en la sartén con unas gotas de aceite y añade el tomate natural.",
                "Mezcla la pasta escurrida con la boloñesa rápida y añade orégano al gusto."
            ],
            "tip": "Comida completa de fin de semana, saciante y perfecta para recargar glucógeno muscular."
        },
        {
            "name": "Lomo de Salmón a la Plancha con Patata al Microondas y Ensalada",
            "time_min": 15,
            "calories": 590,
            "protein_g": 44,
            "carbs_g": 42,
            "fat_g": 24,
            "fiber_g": 6,
            "ingredients": [
                "180g lomo de salmón fresco o descongelado",
                "1 patata mediana (lavada para asar)",
                "1 bolsa de ensalada verde o canónigos",
                "1 tomate en dados",
                "1 cucharada de aceite de oliva virgen extra y limón"
            ],
            "steps": [
                "Lava la patata, pínchala varias veces con un tenedor y cocínala tapada al microondas 6 minutos.",
                "Haz el lomo de salmón a la plancha a fuego medio-alto (3 min por la piel, 2 min vuelta).",
                "Abre la patata por la mitad con una pizca de sal y acompáñala del salmón y la ensalada con limón."
            ],
            "tip": "Alto en Omega-3 antiinflamatorio y con la patata como fuente limpia y saciante de hidratos."
        },
        {
            "name": "Lentejas Rápidas con Verduras y Taquitos de Jamón Serrano",
            "time_min": 10,
            "calories": 540,
            "protein_g": 42,
            "carbs_g": 60,
            "fat_g": 12,
            "fiber_g": 14,
            "ingredients": [
                "1 bote de lentejas cocidas (250g escurridas)",
                "1 zanahoria picada y medio calabacín en dados",
                "50g taquitos de jamón serrano",
                "1 cucharadita de pimentón dulce",
                "1 cucharada de aceite de oliva virgen extra"
            ],
            "steps": [
                "Saltea en una sartén honda la zanahoria y el calabacín con el aceite durante 4 minutos.",
                "Añade los taquitos de jamón y el pimentón dulce, removiendo medio minuto sin quemar.",
                "Vierte las lentejas escurridas con un par de cucharadas de agua, cocina 3 minutos y sirve caliente."
            ],
            "tip": "El bote de legumbre cocida ahorra horas de cocción aportando proteína y mucha fibra."
        },
        {
            "name": "Filetes de Ternera Magra con Arroz Blanco y Champiñones Salteados",
            "time_min": 12,
            "calories": 570,
            "protein_g": 50,
            "carbs_g": 48,
            "fat_g": 16,
            "fiber_g": 5,
            "ingredients": [
                "180g filetes finos de ternera magra",
                "Vasito de arroz microondas o 70g arroz cocido",
                "1 bandeja de champiñones laminados",
                "1 diente de ajo picado y perejil",
                "1 cucharada de aceite de oliva virgen extra"
            ],
            "steps": [
                "Saltea los champiñones con el ajo picado y el aceite en la sartén hasta dorar.",
                "Calienta el arroz 1 minuto al microondas.",
                "Haz los filetes de ternera vuelta y vuelta en la sartén muy caliente (1 minuto por lado)."
            ],
            "tip": "Excelente aporte de hierro de alta absorción y creatina natural para recargar fuerza muscular."
        },
        {
            "name": "Arroz Salteado con Huevos Revueltos, Atún y Verduras",
            "time_min": 10,
            "calories": 530,
            "protein_g": 44,
            "carbs_g": 52,
            "fat_g": 15,
            "fiber_g": 5,
            "ingredients": [
                "Vasito de arroz blanco o integral microondas",
                "2 huevos camperos",
                "1 lata de atún al natural bien escurrida",
                "Medio calabacín o zanahoria rallada",
                "1 cucharada de aceite de oliva virgen extra"
            ],
            "steps": [
                "Saltea la verdura en la sartén con unas gotas de aceite durante 3 minutos.",
                "Añade el arroz y saltea a fuego vivo 2 minutos.",
                "Casca los 2 huevos y echa el atún, removiendo todo junto hasta que cuaje jugoso."
            ],
            "tip": "Plato único súper rápido que aprovecha ingredientes básicos de despensa en 10 minutos."
        }
    ],
    "comida_referencia": [
        {
            "name": "Pechuga de Pollo a la Plancha con Arroz y Ensalada Mixta",
            "time_min": 15,
            "calories": 580,
            "protein_g": 52,
            "carbs_g": 50,
            "fat_g": 16,
            "fiber_g": 6,
            "ingredients": [
                "200g pechuga de pollo fileteada",
                "Vasito de arroz integral o blanco microondas (1 minuto)",
                "Bolsa de ensalada mezcla gourmet",
                "1 tomate de ensalada en rodajas",
                "1 cucharada de aceite de oliva y vinagre"
            ],
            "steps": [
                "Calienta el vasito de arroz 1 minuto en el microondas.",
                "Haz los filetes de pollo a la plancha con sal, pimienta y ajo en polvo.",
                "Sirve el pollo junto al arroz y la ensalada aliñada."
            ],
            "tip": "Los vasitos de arroz microondas ahorran tiempo y permiten controlar la ración exacta."
        }
    ],
    "cena": [
        {
            "name": "Pechuga de Pollo a la Plancha con Ensalada Mixta Grande",
            "time_min": 12,
            "calories": 420,
            "protein_g": 48,
            "carbs_g": 14,
            "fat_g": 17,
            "fiber_g": 5,
            "ingredients": [
                "200g pechuga de pollo en filetes",
                "1 bolsa de ensalada iceberg o 4 estaciones",
                "1 tomate de ensalada grande",
                "Medio pepino en rodajas",
                "1 cucharada sopera de aceite de oliva virgen extra",
                "Vinagre de manzana o limón y sal"
            ],
            "steps": [
                "Haz los filetes de pechuga a la plancha a fuego medio-alto con sal y orégano.",
                "En un plato hondo o bol, pon la ensalada, el tomate y el pepino cortado.",
                "Aliña la ensalada con el aceite y vinagre, y coloca los filetes calientes al lado."
            ],
            "tip": "Cena ultra ligera y limpia: digestión perfecta para dormir y máxima proteína sin grasa."
        },
        {
            "name": "Merluza a la Plancha con Verduras al Vapor Microondas",
            "time_min": 10,
            "calories": 380,
            "protein_g": 42,
            "carbs_g": 18,
            "fat_g": 14,
            "fiber_g": 7,
            "ingredients": [
                "2-3 lomos o filetes de merluza congelada",
                "1 bolsa de verduras para microondas (brócoli, zanahoria y coliflor)",
                "1 diente de ajo picado",
                "1 cucharada de aceite de oliva virgen extra",
                "Sal y limón"
            ],
            "steps": [
                "Mete la bolsa de verduras directamente al microondas 5 minutos a máxima potencia.",
                "Dora los filetes de merluza en la sartén con el ajo picado y un hilo de aceite (3 min por lado).",
                "Acompaña la merluza con las verduras al vapor y un chorrito de limón por encima."
            ],
            "tip": "Las bolsas de verdura fresca para microondas son baratísimas y se hacen solas sin ensuciar sartenes."
        },
        {
            "name": "Tortilla Francesa con Salteado de Judías Verdes al Ajillo",
            "time_min": 10,
            "calories": 390,
            "protein_g": 32,
            "carbs_g": 16,
            "fat_g": 20,
            "fiber_g": 8,
            "ingredients": [
                "3 huevos camperos",
                "200g judías verdes redondas (bolsa congelada o bote de cristal)",
                "2 dientes de ajo laminados",
                "30g taquitos de jamón serrano",
                "1 cucharada de AOVE"
            ],
            "steps": [
                "Saltea los ajos y el jamón en la sartén con el aceite; añade las judías verdes y saltea 4 minutos.",
                "Bate los 3 huevos y cuaja la tortilla francesa en otra sartén o en la misma sartén.",
                "Sirve la tortilla jugosa acompañada del salteado caliente de judías verdes."
            ],
            "tip": "Las judías verdes congeladas son ricas en fibra, muy saciantes y baratísimas."
        },
        {
            "name": "Filetes de Cinta de Lomo de Cerdo con Ensalada de Tomate y Orégano",
            "time_min": 8,
            "calories": 430,
            "protein_g": 46,
            "carbs_g": 12,
            "fat_g": 19,
            "fiber_g": 4,
            "ingredients": [
                "200g filetes de cinta de lomo de cerdo extratierno",
                "2 tomates de ensalada maduros",
                "1 lata pequeña de atún al natural o queso fresco 0%",
                "1 cucharada de aceite de oliva virgen extra",
                "Sal, ajo en polvo y orégano"
            ],
            "steps": [
                "Haz los filetes de lomo a la plancha bien caliente (2 minutos por lado con sal y ajo).",
                "Corta los tomates en rodajas y aliña con aceite, sal y orégano abundante.",
                "Añade el atún o queso al tomate para sumar frescura y proteína."
            ],
            "tip": "El lomo de cerdo es carne magra (menos del 4% de grasa), muy tierna, proteica y económica."
        },
        {
            "name": "Hamburguesas de Pavo-Pollo a la Plancha con Calabacín Salteado",
            "time_min": 12,
            "calories": 410,
            "protein_g": 44,
            "carbs_g": 15,
            "fat_g": 18,
            "fiber_g": 5,
            "ingredients": [
                "2 hamburguesas de pavo y pollo (o carne picada magra)",
                "1 calabacín mediano cortado en rodajas",
                "1 cucharadita de aceite de oliva virgen extra",
                "Sal, pimienta y orégano"
            ],
            "steps": [
                "Pon las rodajas de calabacín en la sartén con unas gotas de aceite hasta que se doren por ambos lados.",
                "Haz las dos hamburguesas a la plancha a fuego medio hasta que queden bien cocinadas.",
                "Sirve juntas en el plato con una pizca de sal y pimienta."
            ],
            "tip": "Una cena que se hace en 10 minutos sin pensar y muy económica."
        },
        {
            "name": "Revuelto de Champiñones con Taquitos de Jamón y Huevos",
            "time_min": 10,
            "calories": 400,
            "protein_g": 36,
            "carbs_g": 10,
            "fat_g": 22,
            "fiber_g": 5,
            "ingredients": [
                "3 huevos camperos",
                "1 bandeja de champiñones laminados frescos (o lata de setas)",
                "40g taquitos de jamón serrano",
                "1 diente de ajo picado",
                "1 cucharada de aceite de oliva virgen extra"
            ],
            "steps": [
                "Saltea el ajo y los champiñones en la sartén con aceite hasta que suelten el agua y doren.",
                "Añade los taquitos de jamón 1 minuto para que suelten sabor.",
                "Casca los 3 huevos directamente en la sartén y remueve a fuego suave hasta que quede cremoso."
            ],
            "tip": "Cero hidratos simples, saciedad total y sabor clásico sin ingredientes complicados."
        },
        {
            "name": "Lomos de Salmón al Microondas o Plancha con Brócoli",
            "time_min": 12,
            "calories": 460,
            "protein_g": 40,
            "carbs_g": 12,
            "fat_g": 26,
            "fiber_g": 6,
            "ingredients": [
                "1 lomo de salmón fresco o congelado (unos 180g)",
                "Medio brócoli en ramilletes (o bolsa brócoli microondas)",
                "1 cucharada de aceite de oliva",
                "Sal, pimienta y limón"
            ],
            "steps": [
                "Cocina el brócoli al microondas con 2 cucharadas de agua tapado durante 4 minutos.",
                "Haz el lomo de salmón a la plancha 3-4 minutos por la piel y 2 minutos por el otro lado.",
                "Sirve con unas gotas de limón sobre el salmón y el brócoli aliñado."
            ],
            "tip": "El salmón aporta Omega-3 esencial y saciedad prolongada durante toda la noche."
        }
    ]
}


def _get_gemini_client():
    api_key = get_effective_gemini_key()
    if not api_key:
        return None, None
    try:
        from google import genai
        cfg = get_config()
        client = genai.Client(api_key=api_key)
        model_name = cfg.get("ai_model", "gemini-2.5-flash")
        return client, model_name
    except Exception as e:
        logger.warning("Error al inicializar Gemini Client: %s", e)
        return None, None


def _get_gemini_models() -> List[str]:
    """Devuelve una lista deduplicada de modelos Flash a intentar en orden."""
    cfg = get_config()
    configured_model = (cfg.get("ai_model") or "gemini-2.5-flash").strip()
    candidates = [configured_model, "gemini-2.5-flash", "gemini-2.0-flash"]
    seen = set()
    return [m for m in candidates if m and not (m in seen or seen.add(m))]


def _parse_json_response(raw_text: str) -> Optional[Dict[str, Any]]:
    """Limpia posibles bloques markdown ```json y parsea la respuesta JSON."""
    cleaned = re.sub(r"^```(?:json)?\s*", "", (raw_text or "").strip())
    cleaned = re.sub(r"\s*```$", "", cleaned)
    if not cleaned:
        return None
    data = json.loads(cleaned)
    return data if isinstance(data, dict) else None


def _call_gemini_json(
    contents: Any,
    temperature: float = 0.2,
    context_label: str = "Gemini"
) -> Optional[Dict[str, Any]]:
    """Ejecuta una petición JSON contra los modelos Flash configurados con fallback."""
    client, _ = _get_gemini_client()
    if not client:
        return None
    for fm in _get_gemini_models():
        try:
            resp = client.models.generate_content(
                model=fm,
                contents=contents,
                config={"response_mime_type": "application/json", "temperature": temperature}
            )
            if resp and resp.text:
                parsed = _parse_json_response(resp.text)
                if parsed is not None:
                    return parsed
        except Exception as e:
            logger.warning("Error en %s con %s: %s", context_label, fm, e)
            continue
    return None


def _is_covered_by_pantry(ingredient: str, pantry_items: List[str]) -> bool:
    """Comprueba si un ingrediente está cubierto por alimentos de la despensa."""
    if not pantry_items:
        return False
    ing_lower = ingredient.lower()
    for p in pantry_items:
        p_clean = p.lower().strip()
        words = [w for w in re.findall(r'[a-záéíóúñ]{3,}', p_clean) if w not in ['con', 'del', 'las', 'los', 'una', 'para', 'bote', 'lata', 'pack', 'gramos']]
        if words and all(w in ing_lower for w in words):
            return True
        elif any(w in ing_lower for w in words if len(w) >= 4):
            return True
    return False


def _match_pantry_score(recipe: Dict[str, Any], pantry_items: List[str]) -> int:
    """Puntúa una receta según cuántos ingredientes aprovecha de la despensa."""
    if not pantry_items:
        return 0
    score = 0
    for ing in recipe.get("ingredients", []):
        if _is_covered_by_pantry(ing, pantry_items):
            score += 1
    return score


def _get_pantry_matched_words(recipe: Dict[str, Any], pantry_items: List[str]) -> List[str]:
    """Devuelve los nombres de los alimentos de la despensa que aprovecha una receta."""
    matches = []
    for ing in recipe.get("ingredients", []):
        for p in pantry_items:
            p_clean = p.lower().strip()
            words = [w for w in re.findall(r'[a-záéíóúñ]{3,}', p_clean) if w not in ['con', 'del', 'las', 'los', 'una', 'para', 'bote', 'lata', 'pack', 'gramos']]
            if words and any(w in ing.lower() for w in words if len(w) >= 4):
                if p not in matches:
                    matches.append(p)
    return matches


def _pick_weekend_home_lunch(
    day_name: str,
    pantry_items: Optional[List[str]] = None,
    target_cals: int = 650,
    target_prot: int = 50,
    exclude_name: str = ""
) -> Dict[str, Any]:
    """Selecciona una receta casera de almuerzo para el fin de semana del catálogo."""
    pool = list(SIMPLE_RECIPES.get("comida", []))
    if not pool:
        pool = list(SIMPLE_RECIPES.get("comida_referencia", []))

    if exclude_name:
        filtered = [r for r in pool if r.get("name") != exclude_name]
        if filtered:
            pool = filtered

    if pantry_items:
        pool.sort(key=lambda r: _match_pantry_score(r, pantry_items), reverse=True)
        rec = pool[0].copy()
    else:
        rec = random.choice(pool).copy()

    rec["meal_type"] = "comida"
    rec["is_work_restaurant"] = False
    rec["generated_by_ai"] = True

    if pantry_items:
        m_words = _get_pantry_matched_words(rec, pantry_items)
        if m_words:
            rec["uses_pantry"] = True
            rec["pantry_matches"] = m_words

    return rec


def generate_weekend_lunch_ai(
    day_name: str = "Sábado",
    target_cals: int = 650,
    target_prot: int = 50,
    pantry_items: Optional[List[str]] = None,
    exclude_name: str = ""
) -> Dict[str, Any]:
    """
    Genera un almuerzo de fin de semana (sábado o domingo) con IA (Gemini Flash).
    Si Gemini Flash no está disponible o falla, recurre a la base de recetas caseras.
    """
    pantry_summary = ", ".join(pantry_items) if pantry_items else "Sin alimentos específicos registrados"

    prompt = f"""
Eres un nutricionista y chef deportivo para la aplicación NutriFit AI.
El usuario no trabaja hoy ({day_name}) y almuerza en su casa.
Genera 1 almuerzo de fin de semana ultra-sencillo, casero, barato y muy nutritivo.
Objetivos nutricionales del almuerzo:
- Calorías: ~{target_cals} kcal
- Proteína: ~{target_prot}g de proteína
- Tiempo de preparación: máximo 15-20 minutos.
- Ingredientes disponibles en la despensa del usuario: {pantry_summary}.
Si tiene ingredientes adecuados en la despensa, prioriza utilizarlos para que ahorre en la compra.
Los ingredientes deben ser comunes, baratos y accesibles en cualquier supermercado (pollo, ternera magra, pescados, huevos, arroz, pasta integral, patata, legumbres cocidas, verduras).
{f'Por favor, no repitas este plato: {exclude_name}' if exclude_name else ''}

Devuelve ÚNICAMENTE un JSON con este formato exacto:
{{
  "name": "Nombre claro y apetitoso del plato",
  "time_min": 15,
  "calories": {target_cals},
  "protein_g": {target_prot},
  "carbs_g": 60,
  "fat_g": 18,
  "fiber_g": 6,
  "ingredients": [
    "Cantidad e ingrediente 1",
    "Cantidad e ingrediente 2",
    "Cantidad e ingrediente 3"
  ],
  "steps": [
    "Paso 1 conciso de preparación",
    "Paso 2 conciso",
    "Paso 3 conciso"
  ],
  "tip": "Consejo breve de preparación, ahorro o nutrición"
}}
"""
    data = _call_gemini_json(prompt, temperature=0.4, context_label="almuerzo fin de semana")
    if data and "name" in data and "ingredients" in data:
        data["meal_type"] = "comida"
        data["is_work_restaurant"] = False
        data["generated_by_ai"] = True
        if pantry_items:
            m_words = _get_pantry_matched_words(data, pantry_items)
            if m_words:
                data["uses_pantry"] = True
                data["pantry_matches"] = m_words
        return data

    # Fallback al catálogo de recetas caseras
    return _pick_weekend_home_lunch(day_name, pantry_items, target_cals, target_prot, exclude_name=exclude_name)


def generate_weekly_meal_plan(use_ai: bool = True, use_pantry: bool = True) -> Dict[str, Any]:
    """
    Genera un plan semanal de 3 comidas al día (Desayuno, Almuerzo, Cena):
    - Lunes a Viernes: Almuerzo en el trabajo (menú restaurante listo para escanear carta con cámara/IA).
    - Sábado y Domingo: Almuerzo casero generado con IA (Gemini Flash).
    - Desayunos y cenas sencillos, baratos y con ingredientes básicos de supermercado.
    - Si use_pantry=True, prioriza las recetas que aprovechan lo que ya tienes en casa.
    """
    profile = get_profile()
    target_cals = profile.get("target_calories", 1900)
    target_prot = profile.get("macros", {}).get("protein_g", 160)
    pantry_items = get_pantry() if use_pantry else []

    days_data = [
        {"id": "day_1", "name": "Lunes", "workout": "🏋️ Musculación: Torso (Pecho, Espalda, Brazos)"},
        {"id": "day_2", "name": "Martes", "workout": "🏃 Cardio Moderado (30-40 min)"},
        {"id": "day_3", "name": "Miércoles", "workout": "🏋️ Musculación: Pierna y Core"},
        {"id": "day_4", "name": "Jueves", "workout": "🏃 Cardio Moderado (30-40 min)"},
        {"id": "day_5", "name": "Viernes", "workout": "🏋️ Musculación: Full Body (Fuerza General)"},
        {"id": "day_6", "name": "Sábado", "workout": "🚶 Descanso Activo (Paseo)"},
        {"id": "day_7", "name": "Domingo", "workout": "🛌 Descanso Total"}
    ]

    days_result = []

    desayunos_pool = list(SIMPLE_RECIPES["desayuno"])
    cenas_pool = list(SIMPLE_RECIPES["cena"])

    if pantry_items:
        # Ordenar pools para que salgan primero las que aprovechan ingredientes de la despensa
        desayunos_pool.sort(key=lambda r: _match_pantry_score(r, pantry_items), reverse=True)
        cenas_pool.sort(key=lambda r: _match_pantry_score(r, pantry_items), reverse=True)
    else:
        random.shuffle(desayunos_pool)
        random.shuffle(cenas_pool)

    total_pantry_used = 0
    for idx, day in enumerate(days_data):
        is_weekend = (day["name"] in ["Sábado", "Domingo"] or day["id"] in ["day_6", "day_7"])

        # Desayuno
        desayuno_rec = desayunos_pool[idx % len(desayunos_pool)].copy()
        desayuno_rec["meal_type"] = "desayuno"
        if pantry_items:
            m_words = _get_pantry_matched_words(desayuno_rec, pantry_items)
            if m_words:
                desayuno_rec["uses_pantry"] = True
                desayuno_rec["pantry_matches"] = m_words
                total_pantry_used += 1

        # Almuerzo
        if is_weekend:
            # Fin de semana: almuerzo casero generado con IA
            almuerzo_cals = round(target_cals * 0.40)
            almuerzo_prot = round(target_prot * 0.40)
            if use_ai:
                almuerzo_rec = generate_weekend_lunch_ai(
                    day_name=day["name"],
                    target_cals=almuerzo_cals,
                    target_prot=almuerzo_prot,
                    pantry_items=pantry_items
                )
            else:
                almuerzo_rec = _pick_weekend_home_lunch(
                    day_name=day["name"],
                    pantry_items=pantry_items,
                    target_cals=almuerzo_cals,
                    target_prot=almuerzo_prot
                )
            if almuerzo_rec.get("uses_pantry"):
                total_pantry_used += 1
        else:
            # Lunes a viernes: Comida en el trabajo (menú restaurante)
            almuerzo_rec = {
                "meal_type": "comida",
                "name": f"🍽️ Menú del Día ({day['name']})",
                "time_min": 0,
                "calories": round(target_cals * 0.40),
                "protein_g": round(target_prot * 0.40),
                "carbs_g": 45,
                "fat_g": 18,
                "fiber_g": 10,
                "ingredients": [
                    "1º Plato recomendado: Verdura al vapor/plancha o ensalada mixta abundante.",
                    "2º Plato recomendado: Carne magra (pollo/ternera) o pescado a la plancha.",
                    "Guarnición: Verdura o patata cocida/asada (evitar patatas fritas).",
                    "Bebida/Postre: Agua fría + Café solo/con leche o fruta fresca."
                ],
                "steps": [
                    "Haz una foto a la carta o escribe los platos del menú del día.",
                    "Gemini Flash leerá la foto y te indicará qué pedir y qué cantidad comer.",
                    "Pide siempre el aliño aparte y evita fritos, rebozados y salsas pesadas."
                ],
                "tip": "Comes de menú en el trabajo: no necesitas comprar nada para el mediodía ni cocinar tupper.",
                "is_work_restaurant": True,
                "user_choice": None
            }

        # Cena
        cena_rec = cenas_pool[idx % len(cenas_pool)].copy()
        cena_rec["meal_type"] = "cena"
        if pantry_items:
            m_words = _get_pantry_matched_words(cena_rec, pantry_items)
            if m_words:
                cena_rec["uses_pantry"] = True
                cena_rec["pantry_matches"] = m_words
                total_pantry_used += 1

        days_result.append({
            "day_id": day["id"],
            "day_name": day["name"],
            "workout_type": day["workout"],
            "meals": [desayuno_rec, almuerzo_rec, cena_rec]
        })

    summary = (
        f"Plan adaptado a tu despensa: aprovecha tus alimentos en {total_pantry_used} comidas de la semana para ahorrar."
        if total_pantry_used > 0 else
        "Plan semanal de 3 comidas: Lunes a Viernes almuerzos en el trabajo + Fines de semana almuerzos caseros con IA."
    )

    plan = {
        "week_summary": summary,
        "daily_target_calories": target_cals,
        "daily_target_protein_g": target_prot,
        "days": days_result,
        "pantry_used_count": total_pantry_used
    }
    save_meal_plan(plan)
    return plan


def substitute_single_meal(day_id: str, meal_type: str, user_request: str = "") -> Dict[str, Any]:
    """Cambia un desayuno, almuerzo de fin de semana o cena por otra opción sencilla."""
    plan = get_meal_plan()
    if not plan or "days" not in plan:
        plan = generate_weekly_meal_plan(use_ai=False)

    if meal_type not in ["desayuno", "comida", "cena"]:
        return {"ok": False, "error": "Tipo de comida no válido (desayuno, comida, cena)."}

    # Buscar el día
    target_day = None
    for d in plan.get("days", []):
        if str(d.get("day_id", "")).lower() == str(day_id).lower():
            target_day = d
            break

    if not target_day:
        return {"ok": False, "error": f"No se encontró el día {day_id}."}

    is_weekend = target_day.get("day_name") in ["Sábado", "Domingo"] or str(day_id).lower() in ["day_6", "day_7"]

    # Si es comida de lunes a viernes, es del menú de empresa (se escanea la carta)
    if meal_type == "comida" and not is_weekend:
        return {"ok": False, "error": "Los almuerzos de lunes a viernes son del menú de trabajo. Usa 'Escanear Carta'."}

    # Seleccionar una distinta a la actual
    current_name = ""
    for m in target_day.get("meals", []):
        if m.get("meal_type") == meal_type:
            current_name = m.get("name", "")
            break

    pantry_items = get_pantry()
    profile = get_profile()
    target_cals = round(profile.get("target_calories", 1900) * (0.40 if meal_type == "comida" else 0.30))
    target_prot = round(profile.get("macros", {}).get("protein_g", 160) * (0.40 if meal_type == "comida" else 0.30))

    if meal_type == "comida":
        # Generar almuerzo de fin de semana con IA
        new_meal = generate_weekend_lunch_ai(
            day_name=target_day.get("day_name", "Fin de semana"),
            target_cals=target_cals,
            target_prot=target_prot,
            pantry_items=pantry_items,
            exclude_name=current_name
        )
    else:
        candidates = SIMPLE_RECIPES.get(meal_type, [])
        alternatives = [c for c in candidates if c["name"] != current_name]
        new_meal = random.choice(alternatives if alternatives else candidates).copy()
        new_meal["meal_type"] = meal_type
        if pantry_items:
            m_words = _get_pantry_matched_words(new_meal, pantry_items)
            if m_words:
                new_meal["uses_pantry"] = True
                new_meal["pantry_matches"] = m_words

    # Actualizar en el plan
    for idx, m in enumerate(target_day.get("meals", [])):
        if m.get("meal_type") == meal_type:
            target_day["meals"][idx] = new_meal
            break

    save_meal_plan(plan)
    return {"ok": True, "new_meal": new_meal}


def analyze_work_restaurant_menu(
    menu_text: str = "",
    image_bytes: Optional[bytes] = None,
    mime_type: Optional[str] = None
) -> Dict[str, Any]:
    """
    Analiza el menú diario del trabajo y devuelve una recomendación directa y sin rodeos:
    - 1º plato y cantidad
    - 2º plato y cantidad
    - Guarnición
    - Postre y bebida
    - Qué trampas evitar
    """
    profile = get_profile()
    goal_label = profile.get("goal_label", "Pérdida de Grasa")
    client, model_name = _get_gemini_client()

    if client:
        try:
            prompt = f"""
Eres un asesor nutricional práctico y directo.
El usuario va a comer el MENÚ DEL DÍA en un restaurante o cafetería.
Su objetivo actual es: {goal_label}.
Quiere comer de forma sencilla, saludable y efectiva sin complicarse la vida.

INSTRUCCIONES CLAVE DE VISIÓN Y ANÁLISIS:
1. Si se adjunta una FOTO (carta física, pizarra del restaurante o captura de pantalla de otro móvil), LEE con máxima atención todos los primeros platos, segundos platos, guarniciones y postres que aparezcan visibles en la imagen.
2. Si además se incluye texto, combínalo con lo que veas en la imagen.
3. Elige la MEJOR opción para su objetivo:
   - PRIMER PLATO: Cuál elegir y en qué cantidad (ej: 'Plato hondo de ensalada mixta o verduras al vapor').
   - SEGUNDO PLATO: Cuál elegir y en qué cantidad (ej: 'Pechuga de pollo o merluza a la plancha, ración normal').
   - GUARNICIÓN: Qué pedir en lugar de patatas fritas (ej: 'Pide ensalada o verdura').
   - BEBIDA Y POSTRE: Qué pedir (ej: 'Agua fría y café solo o con leche, o 1 pieza de fruta').
   - TRAMPAS A EVITAR: Los 2 platos con más calorías vacías que NO debe tocar de este menú (frituras, rebozados, salsas pesadas, postres azucarados).

Devuelve ÚNICAMENTE un JSON con este formato:
{{
  "first_course": "Nombre del 1º plato recomendado",
  "first_course_portion": "Cantidad aconsejada (ej: Plato normal / media ración)",
  "second_course": "Nombre del 2º plato recomendado",
  "second_course_portion": "Cantidad aconsejada (ej: Ración completa sin salsas)",
  "side": "Guarnición aconsejada",
  "drink_and_dessert": "Agua + Café o fruta del tiempo",
  "dish_title": "Título corto resumen (ej: Pollo a la plancha con Ensalada mixta)",
  "traps_to_avoid": "Platos que debes descartar de este menú",
  "tip": "Consejo rápido y útil para la comida de hoy",
  "estimated_cals": 580,
  "estimated_protein": 48
}}
"""
            contents = []
            if image_bytes and mime_type:
                from google.genai import types
                part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
                contents.append(part)
            if menu_text:
                contents.append(f"Menú del día facilitado por el usuario:\n{menu_text}")
            contents.append(prompt)

            data = _call_gemini_json(contents, temperature=0.2, context_label="menú de trabajo")
            if data:
                return {"ok": True, "analysis": data, "source": "gemini"}
        except Exception as e:
            logger.warning("Error analizando menú con Gemini: %s", e)

    # Fallback local heurístico si no hay IA configurada
    local_analysis = _local_work_menu_advisor(menu_text, goal_label)
    return {"ok": True, "analysis": local_analysis, "source": "local"}


def _local_work_menu_advisor(menu_text: str, goal_label: str) -> Dict[str, Any]:
    """Asesor local inteligente para menús de trabajo."""
    text_lower = (menu_text or "").lower()

    # Buscar opciones comunes en primeros platos
    first_choice = "Ensalada mixta o verduras al vapor / salteadas"
    first_portion = "Plato completo (abundante fibra para saciarte)"
    if "ensalada" in text_lower:
        first_choice = "Ensalada mixta (pide el aliño aparte para controlar el aceite)"
    elif "verdura" in text_lower or "judias" in text_lower or "esparrago" in text_lower:
        first_choice = "Verduras al vapor o a la plancha"
    elif "gazpacho" in text_lower or "crema" in text_lower:
        first_choice = "Gazpacho o crema de verduras ligera (sin picatostes)"
    elif "lentejas" in text_lower or "garbanzos" in text_lower:
        first_choice = "Legumbres (lentejas o garbanzos)"
        first_portion = "Ración moderada (plato llano, evitando embutidos si lleva chorizo)"

    # Buscar opciones comunes en segundos platos
    second_choice = "Pechuga de pollo, lomo a la plancha o pescado a la plancha"
    second_portion = "Ración normal (toda la proteína que puedas)"
    if "pollo" in text_lower or "pavo" in text_lower:
        second_choice = "Pechuga de pollo a la plancha"
    elif "merluza" in text_lower or "pescado" in text_lower or "dorada" in text_lower or "lubina" in text_lower:
        second_choice = "Pescado blanco a la plancha o al horno"
    elif "ternera" in text_lower or "filete" in text_lower:
        second_choice = "Filete de ternera a la plancha"
    elif "salmon" in text_lower or "salmón" in text_lower:
        second_choice = "Salmón a la plancha"

    return {
        "first_course": first_choice,
        "first_course_portion": first_portion,
        "second_course": second_choice,
        "second_course_portion": second_portion,
        "side": "Pide ensalada o verdura; evita rotundamente las patatas fritas",
        "drink_and_dessert": "Agua fría grande + Café solo/con leche o 1 pieza de fruta",
        "dish_title": f"Elección recomendada: {second_choice} con {first_choice}",
        "traps_to_avoid": "Evita frituras, rebozados (san jacobos, croquetas), salsas con nata y postres dulces (flan, natillas).",
        "tip": "Come primero la verdura o ensalada, luego la proteína y bebe agua durante la comida para favorecer la digestión.",
        "estimated_cals": 580,
        "estimated_protein": 48
    }


def _detect_protein_families(text: str) -> set:
    """Detecta las familias de ingredientes y proteínas presentes en un plato."""
    t = text.lower()
    families = set()
    
    # Pescado y marisco
    is_fish = any(w in t for w in [
        "merluza", "salmón", "salmon", "atún", "atun", "pescado", "bacalao",
        "dorada", "lubina", "sepia", "calamar", "gamba", "langostino", "trucha", "sardina"
    ])
    if is_fish:
        families.add("pescado")

    # Pollo y pavo
    if any(w in t for w in ["pollo", "pavo", "ave"]):
        families.add("pollo / pavo")

    # Huevos
    if any(w in t for w in ["huevo", "huevos", "tortilla", "revuelto"]):
        families.add("huevos")

    # Carne y cerdo (evitar confusión de 'lomo' con 'lomos de salmón / atún / merluza')
    has_meat = any(w in t for w in ["cerdo", "ternera", "buey", "vaca", "carne", "cinta de lomo", "solomillo", "magro"])
    if not has_meat and "lomo" in t and not is_fish:
        has_meat = True
    if has_meat:
        families.add("carne / lomo")

    if any(w in t for w in ["arroz"]):
        families.add("arroz")
    if any(w in t for w in ["pasta", "macarron", "espagueti"]):
        families.add("pasta")
    if any(w in t for w in ["lenteja", "garbanzo", "alubia"]):
        families.add("legumbres")

    return families


def apply_work_restaurant_meal(day_id: str, choice: Dict[str, Any]) -> Dict[str, Any]:
    """
    Guarda la elección del menú de empresa en el día seleccionado.
    Si los ingredientes o proteína principal coinciden con la cena de hoy,
    adapta automáticamente la cena a otra opción para no repetir.
    """
    plan = get_meal_plan()
    if not plan or "days" not in plan:
        plan = generate_weekly_meal_plan(use_ai=False)

    target_day = None
    for d in plan.get("days", []):
        d_id = str(d.get("day_id", "")).lower()
        d_name = str(d.get("day_name", "")).lower()
        query = str(day_id).strip().lower()
        if d_id == query or d_id == f"day_{query}" or d_name == query:
            target_day = d
            break

    if not target_day:
        return {"ok": False, "error": f"Día '{day_id}' no encontrado"}

    d = target_day
    lunch_idx = next((idx for idx, m in enumerate(d.get("meals", [])) if m.get("meal_type") == "comida"), None)
    if lunch_idx is None:
        return {"ok": False, "error": "Almuerzo no encontrado en este día"}

    first = choice.get("first_course", "1º Plato saludable")
    first_p = choice.get("first_course_portion", "")
    sec = choice.get("second_course", "2º Plato proteico")
    sec_p = choice.get("second_course_portion", "")
    side = choice.get("side", "Ensalada / Verdura")
    dessert = choice.get("drink_and_dessert", "Agua y café")

    title = choice.get("dish_title") or f"{sec} con {first}"
    d["meals"][lunch_idx] = {
        "meal_type": "comida",
        "name": f"🍽️ {title}",
        "time_min": 0,
        "calories": choice.get("estimated_cals", 580),
        "protein_g": choice.get("estimated_protein", 48),
        "carbs_g": 35,
        "fat_g": 18,
        "fiber_g": 9,
        "ingredients": [
            f"1º Plato: {first} ({first_p})",
            f"2º Plato: {sec} ({sec_p})",
            f"Guarnición: {side}",
            f"Bebida/Postre: {dessert}"
        ],
        "steps": [
            choice.get("tip", "Come primero la fibra y luego la proteína."),
            f"Descartar: {choice.get('traps_to_avoid', 'Frituras y postres azucarados.')}"
        ],
        "tip": "Almuerzo de menú registrado.",
        "is_work_restaurant": True,
        "user_choice": choice
    }

    # --- COMPROBACIÓN Y ADAPTACIÓN AUTOMÁTICA DE LA CENA ---
    dinner_changed = False
    dinner_message = ""
    new_dinner = None

    lunch_text = f"{sec} {first} {title} {side}"
    lunch_families = _detect_protein_families(lunch_text)

    cena_idx = next((idx for idx, m in enumerate(d.get("meals", [])) if m.get("meal_type") == "cena"), None)
    if cena_idx is not None and lunch_families:
        curr_cena = d["meals"][cena_idx]
        cena_text = f"{curr_cena.get('name', '')} " + " ".join(curr_cena.get("ingredients", []))
        cena_families = _detect_protein_families(cena_text)

        overlap = lunch_families.intersection(cena_families)
        # Si coinciden los ingredientes o proteínas clave
        if overlap:
            coinciding_name = ", ".join(overlap)
            # Buscar alternativas en las recetas sencillas que NO coincidan
            candidates = [
                r for r in SIMPLE_RECIPES["cena"]
                if not lunch_families.intersection(_detect_protein_families(r["name"] + " " + " ".join(r.get("ingredients", []))))
            ]
            if candidates:
                new_dinner = random.choice(candidates).copy()
                new_dinner["meal_type"] = "cena"
                d["meals"][cena_idx] = new_dinner
                dinner_changed = True
                dinner_message = f"Como en el almuerzo vas a tomar {coinciding_name}, hemos cambiado automáticamente tu cena a '{new_dinner['name']}' para que no repitas proteína."

    save_meal_plan(plan)
    return {
        "ok": True,
        "meal": d["meals"][lunch_idx],
        "dinner_changed": dinner_changed,
        "dinner_message": dinner_message,
        "new_dinner": new_dinner
    }


# --- DESPENSA INTELIGENTE (PANTRY SCANNER & INVENTARIO) ---

def analyze_pantry(
    text: str = "",
    image_bytes: Optional[bytes] = None,
    mime_type: Optional[str] = None
) -> Dict[str, Any]:
    """
    Lee la nevera o despensa del usuario mediante foto o texto usando Gemini Flash.
    Extrae los ingredientes y los guarda en pantry.json.
    """
    client, model_name = _get_gemini_client()
    detected_items = []
    summary_msg = ""

    if client:
        try:
            prompt = """
Eres un asistente de nutrición para la aplicación NutriFit AI.
El usuario te muestra una foto de su nevera, congelador o despensa (o te escribe lo que tiene en casa).
Tu objetivo es identificar TODOS los alimentos básicos, ingredientes y productos comestibles presentes (especialmente productos habituales de supermercado: huevos, leche, carnes, pescados, verduras, frutas, conservas de atún, avena, pan integral, etc.).

NORMAS:
1. Extrae únicamente alimentos e ingredientes útiles para cocinar o preparar desayunos y cenas.
2. Nombres limpios en español y en singular o plural natural (ej: 'Huevos camperos', 'Copos de avena', 'Atún al natural', 'Pechuga de pavo', 'Lomos de salmón', 'Tomates', 'Brócoli').
3. Si hay varios ingredientes, inclúyelos todos en una lista.

Devuelve ÚNICAMENTE un JSON con este formato:
{
  "items": ["Huevos camperos", "Atún al natural", "Copos de avena", "Pechuga de pavo"],
  "summary": "Detectados 4 alimentos en tu despensa."
}
"""
            contents = []
            if image_bytes and mime_type:
                from google.genai import types
                part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
                contents.append(part)
            if text:
                contents.append(f"Alimentos facilitados por el usuario:\n{text}")
            contents.append(prompt)

            parsed = _call_gemini_json(contents, temperature=0.2, context_label="despensa")
            if parsed:
                detected_items = parsed.get("items", [])
                summary_msg = parsed.get("summary", f"Detectados {len(detected_items)} alimentos.")
        except Exception as e:
            logger.warning("Error analizando despensa con Gemini: %s", e)

    # Fallback local heurístico si Gemini no devolvió items
    if not detected_items and text:
        common_foods = [
            "huevos camperos", "huevos", "atún al natural", "atun", "copos de avena", "avena",
            "pechuga de pavo", "pavo", "pechuga de pollo", "pollo", "lomo de cerdo", "lomo",
            "lomos de salmón", "salmon", "salmón", "merluza", "queso fresco batido", "queso batido",
            "pan integral", "tomates", "tomate", "plátano", "platano", "plátanos", "brócoli",
            "judías verdes", "champiñones", "aceite de oliva", "jamón serrano", "jamón cocido"
        ]
        t_low = text.lower()
        for f in common_foods:
            if f in t_low:
                capitalized = f.capitalize()
                if capitalized not in detected_items:
                    detected_items.append(capitalized)
        if detected_items:
            summary_msg = f"Identificados {len(detected_items)} alimentos en tu despensa."

    # Guardar en la despensa
    current_pantry = get_pantry()
    added_count = 0
    for item in detected_items:
        clean_item = item.strip().capitalize()
        if clean_item and clean_item not in current_pantry:
            current_pantry.append(clean_item)
            added_count += 1
    save_pantry(current_pantry)

    return {
        "ok": True,
        "detected_items": detected_items,
        "added_count": added_count,
        "pantry": current_pantry,
        "summary": summary_msg or f"Despensa actualizada con {len(current_pantry)} productos."
    }


def add_pantry_item(item_name: str) -> Dict[str, Any]:
    """Añade un alimento manualmente a la despensa."""
    clean = (item_name or "").strip().capitalize()
    if not clean:
        return {"ok": False, "error": "Nombre de alimento no válido"}
    pantry = get_pantry()
    if clean not in pantry:
        pantry.append(clean)
        save_pantry(pantry)
    return {"ok": True, "pantry": pantry}


def remove_pantry_item(item_name: str) -> Dict[str, Any]:
    """Elimina un alimento de la despensa."""
    clean = (item_name or "").strip()
    pantry = get_pantry()
    pantry = [p for p in pantry if p.lower() != clean.lower()]
    save_pantry(pantry)
    return {"ok": True, "pantry": pantry}


def adapt_plan_to_pantry() -> Dict[str, Any]:
    """Regenera y adapta el plan semanal de 3 comidas dando máxima prioridad a los alimentos de la despensa."""
    plan = generate_weekly_meal_plan(use_ai=False, use_pantry=True)
    return {"ok": True, "plan": plan, "pantry_used_count": plan.get("pantry_used_count", 0)}


# --- LISTA DE LA COMPRA INTELIGENTE ---

def simplify_ingredient_for_shopping(raw: str) -> Optional[str]:
    """
    Simplifica y normaliza un ingrediente a un producto limpio de supermercado.
    Ejemplo: '200g pechuga de pollo en filetes' -> 'Pechuga de pollo'
    Descarta aderezos y sazones triviales (sal y pimienta al gusto, etc.).
    """
    t = (raw or "").strip()
    if not t:
        return None
    tl = t.lower()

    # Descartar condimentos y sazones triviales que no se compran individualmente
    if re.search(r'^(?:pizca de |un poco de |chorrito de )?sal\b', tl):
        return None
    if 'sal y ' in tl or 'sal, ' in tl or tl.endswith('al gusto'):
        if not any(k in tl for k in ['tomate', 'atún', 'atun', 'pollo', 'jamón', 'jamon', 'huevo', 'garbanzo', 'lenteja', 'arroz', 'avena']):
            return None
    if tl in [
        'sal y limón', 'sal y limon', 'sal y orégano abundante', 'sal, ajo en polvo y orégano',
        'sal, pimienta y limón', 'sal, pimienta y orégano', 'vinagre de manzana o limón y sal',
        'vinagre de manzana o limón al gusto', 'sal y pimienta negra al gusto',
        'sal y pimienta al gusto', 'chorrito de aove y orégano', 'sal y limón', 'sal y pimienta',
        'vinagre de manzana o limón', 'pimienta negra molida'
    ]:
        return None

    # Mapeo canónico a productos de supermercado
    if 'pechuga de pollo' in tl or ('pollo' in tl and ('filet' in tl or 'tiras' in tl or 'plancha' in tl)):
        return 'Pechuga de pollo'
    if 'hamburguesa' in tl and ('pavo' in tl or 'pollo' in tl):
        return 'Hamburguesas de pavo y pollo'
    if 'carne picada' in tl:
        return 'Carne picada magra'
    if 'pechuga de pavo' in tl or 'lonchas de pavo' in tl or 'taquitos de pavo' in tl:
        return 'Pechuga de pavo (+90% carne)'
    if 'lomo' in tl and 'cerdo' in tl:
        return 'Cinta de lomo de cerdo'
    if 'ternera' in tl:
        return 'Filetes de ternera magra'
    if 'merluza' in tl:
        return 'Merluza congelada'
    if 'salmón' in tl or 'salmon' in tl:
        return 'Lomos de salmón'
    if 'atún' in tl or 'atun' in tl:
        return 'Atún al natural'
    if 'huevo' in tl or 'huevos' in tl or 'clara' in tl:
        return 'Huevos camperos'
    if 'queso' in tl and ('batido' in tl or '0%' in tl):
        return 'Queso fresco batido 0%'
    if 'yogur' in tl:
        return 'Yogur griego natural'
    if 'leche' in tl and not ('café' in tl or 'cafe' in tl):
        return 'Leche'
    if 'taquitos de jamón' in tl or 'taquitos de jamon' in tl:
        return 'Taquitos de jamón serrano'
    if 'jamón serrano' in tl or 'jamon serrano' in tl:
        return 'Jamón serrano en lonchas'
    if 'jamón cocido' in tl or 'jamon cocido' in tl:
        return 'Jamón cocido extra'
    if 'ensalada' in tl or 'canónigos' in tl or 'canonigos' in tl:
        return 'Bolsa de ensalada'
    if 'judías verdes' in tl or 'judias verdes' in tl:
        return 'Judías verdes'
    if 'verdura' in tl and ('microondas' in tl or 'vapor' in tl or 'bolsa' in tl):
        return 'Verduras para microondas'
    if 'champiñ' in tl or 'setas' in tl:
        return 'Champiñones laminados'
    if 'calabacín' in tl or 'calabacin' in tl:
        return 'Calabacín'
    if 'brócoli' in tl or 'brocoli' in tl:
        return 'Brócoli'
    if 'tomate' in tl and ('rallado' in tl or 'triturado' in tl or 'salsa' in tl):
        return 'Tomate natural rallado / triturado'
    if 'tomate' in tl:
        return 'Tomates de ensalada'
    if 'pepino' in tl:
        return 'Pepino'
    if 'zanahoria' in tl:
        return 'Zanahorias'
    if 'patata' in tl:
        return 'Patatas'
    if 'cebolla' in tl:
        return 'Cebolla'
    if 'pimiento' in tl:
        return 'Pimientos'
    if 'ajo' in tl:
        return 'Ajos'
    if 'plátano' in tl or 'platano' in tl:
        return 'Plátanos'
    if 'manzana' in tl:
        return 'Manzanas'
    if 'kiwi' in tl:
        return 'Kiwis'
    if 'naranja' in tl:
        return 'Naranjas'
    if 'arroz' in tl and ('microondas' in tl or 'vasito' in tl):
        return 'Vasitos de arroz microondas'
    if 'arroz' in tl:
        return 'Arroz'
    if 'avena' in tl:
        return 'Copos de avena integrales'
    if 'pan' in tl and 'integral' in tl:
        return 'Pan integral'
    if 'macarr' in tl or 'pasta' in tl:
        return 'Macarrones integrales'
    if 'lenteja' in tl:
        return 'Lentejas cocidas (bote)'
    if 'garbanzo' in tl:
        return 'Garbanzos cocidos (bote)'
    if 'cacahuete' in tl or 'nuez' in tl or 'nueces' in tl or 'almendra' in tl:
        return 'Frutos secos (nueces / cacahuetes)'
    if 'aceite' in tl or 'aove' in tl:
        return 'Aceite de oliva virgen extra'
    if 'café' in tl or 'cafe' in tl or 'té' in tl:
        return 'Café o té'
    if 'canela' in tl:
        return 'Canela en polvo'
    if 'pimentón' in tl or 'pimenton' in tl:
        return 'Pimentón dulce'
    if 'orégano' in tl or 'oregano' in tl:
        return 'Orégano'

    # Limpieza general si no entra en reglas específicas:
    cleaned = re.sub(r'^(?:\d+[\-\d]*\s*(?:g|kg|ml|l|latas?|lonchas?|rebanadas?|bandejas?|bolsas?|piezas?|cucharaditas?|cucharadas?|botes?|vasitos?|dientes?|puñados?)?\s*(?:de)?\s*)', '', t, flags=re.I)
    cleaned = re.sub(r'\(.*?\)', '', cleaned)
    cleaned = re.sub(r'\b(?:en rodajas|en dados|en tiras|en filetes|fileteada|laminados|frescos|bien escurrida|maduros?|picada?|al gusto)\b', '', cleaned, flags=re.I)
    cleaned = cleaned.strip()
    return cleaned.capitalize() if len(cleaned) > 2 else None


def get_shopping_list() -> Dict[str, Any]:
    """
    Genera la lista de la compra inteligente simplificada para desayunos, cenas y comidas en casa.
    Simplifica '200g pechuga de pollo en filetes' -> 'Pechuga de pollo'.
    Calcula qué ingredientes faltan por comprar y cuáles ya están en la despensa.
    """
    plan = get_meal_plan()
    if not plan or "days" not in plan:
        plan = generate_weekly_meal_plan(use_ai=False, use_pantry=True)

    pantry_items = get_pantry()
    checked_items = set(get_shopping_checked_state())

    categories = {
        "🥚 Huevos y Lácteos": [],
        "🥩 Carnicería y Pescadería": [],
        "🥦 Frutas y Verduras": [],
        "🍞 Panadería y Despensa": []
    }

    already_in_pantry = []

    dairy_words = ["huevo", "leche", "queso", "yogur"]
    meat_words = ["pollo", "pavo", "lomo", "jamón", "jamon", "merluza", "salmón", "salmon", "hamburguesa", "ternera", "carne"]
    veg_words = ["ensalada", "verdura", "tomate", "pepino", "calabacín", "calabacin", "brócoli", "brocoli", "judías", "judias", "champiñ", "plátano", "platano", "manzana", "fruta", "zanahoria", "patata", "cebolla", "pimiento", "ajo", "kiwi", "naranja"]

    seen_products = set()

    for d in plan.get("days", []):
        for m in d.get("meals", []):
            if m.get("is_work_restaurant"):
                continue  # Los almuerzos en el trabajo no van a la lista de la compra
            for ing in m.get("ingredients", []):
                product = simplify_ingredient_for_shopping(ing)
                if not product or product in seen_products:
                    continue
                seen_products.add(product)

                # Comprobar si ya está en la despensa
                if _is_covered_by_pantry(product, pantry_items):
                    already_in_pantry.append(product)
                else:
                    p_lower = product.lower()
                    if any(w in p_lower for w in dairy_words):
                        categories["🥚 Huevos y Lácteos"].append(product)
                    elif any(w in p_lower for w in meat_words):
                        categories["🥩 Carnicería y Pescadería"].append(product)
                    elif any(w in p_lower for w in veg_words):
                        categories["🥦 Frutas y Verduras"].append(product)
                    else:
                        categories["🍞 Panadería y Despensa"].append(product)

    # Filtrar categorías vacías y ordenar
    to_buy = {k: sorted(v) for k, v in categories.items() if v}
    to_buy_total = sum(len(v) for v in to_buy.values())

    return {
        "ok": True,
        "to_buy": to_buy,
        "already_in_pantry": sorted(already_in_pantry),
        "checked": list(checked_items),
        "total_needed": len(seen_products),
        "to_buy_count": to_buy_total,
        "covered_by_pantry_count": len(already_in_pantry),
        "pantry": pantry_items
    }


def toggle_shopping_item_checked(item_name: str) -> Dict[str, Any]:
    """Marca o desmarca un producto en la lista de la compra."""
    clean = (item_name or "").strip()
    checked = get_shopping_checked_state()
    if clean in checked:
        checked.remove(clean)
    else:
        checked.append(clean)
    save_shopping_checked_state(checked)
    return {"ok": True, "checked": checked}


def check_all_shopping_items(check: bool = True) -> Dict[str, Any]:
    """Marca o desmarca todos los productos de la lista de la compra."""
    if not check:
        save_shopping_checked_state([])
        return {"ok": True, "checked": []}

    sl = get_shopping_list()
    all_to_buy = []
    for items in sl.get("to_buy", {}).values():
        all_to_buy.extend(items)
    save_shopping_checked_state(all_to_buy)
    return {"ok": True, "checked": all_to_buy}


def transfer_checked_to_pantry(adapt_menu: bool = True) -> Dict[str, Any]:
    """
    Transfiere los productos comprados a la despensa y adapta el menú semanal
    para que se elabore exactamente con los alimentos comprados.
    """
    checked = get_shopping_checked_state()
    pantry = get_pantry()
    added = 0
    for item in checked:
        clean = (item or "").strip()
        if clean and clean not in pantry:
            pantry.append(clean)
            added += 1
    save_pantry(pantry)
    save_shopping_checked_state([])

    pantry_used_count = 0
    if adapt_menu:
        plan = generate_weekly_meal_plan(use_ai=False, use_pantry=True)
        pantry_used_count = plan.get("pantry_used_count", 0)

    return {
        "ok": True,
        "added_count": added,
        "pantry": pantry,
        "menu_adapted": adapt_menu,
        "pantry_used_count": pantry_used_count
    }


# --- COACH IA (GEMINI FLASH) ---

def chat_with_coach(user_message: str) -> Dict[str, Any]:
    """
    Coach IA interactivo con Gemini Flash para resolver dudas de alimentos, comidas y ejercicios del gimnasio.
    """
    profile = get_profile()
    client, model_name = _get_gemini_client()

    goal_label = profile.get("goal_label", "Pérdida de Grasa")
    weight = profile.get("weight", 80)
    target_cals = profile.get("target_calories", 1900)
    target_prot = profile.get("macros", {}).get("protein_g", 160)
    pantry_items = get_pantry()
    pantry_summary = ", ".join(pantry_items) if pantry_items else "Sin alimentos registrados"

    system_context = f"""
Eres "Coach IA NutriFit", un asesor cercano, directo y experto en nutrición práctica y entrenamiento.
El usuario tiene este perfil:
- Peso: {weight} kg
- Objetivo: {goal_label} (~{target_cals} kcal/día, ~{target_prot}g de proteína diaria)
- Dieta: 3 comidas al día muy sencillas y baratas con ingredientes básicos de supermercado (desayuno y cena en casa, y almuerzo del menú de trabajo).
- Despensa actual en casa: {pantry_summary}
- Entrenamiento: 5 días a la semana en gimnasio (intercalando 3 días de musculación y 2 días de cardio moderado para no agotarse).

Pautas de tus respuestas:
1. Responde de forma muy concisa, clara y directa al grano (máximo 2 o 3 párrafos cortos o viñetas útiles).
2. Si te pregunta por alimentos o qué comprar: recomienda opciones baratas, accesibles y comunes en cualquier supermercado (pollo, huevos, atún, verduras, legumbres, etc.).
3. Si te pregunta por ejercicios: dale consejos de técnica prácticos, alternativas seguras para evitar lesiones, o cómo adaptar las series/repeticiones.
4. Tono motivador, sensato, sin dogmas extremos ni tecnicismos aburridos.
"""

    if client:
        for m_name in _get_gemini_models():
            try:
                full_prompt = f"{system_context}\n\nPregunta del usuario:\n{user_message}"
                resp = client.models.generate_content(
                    model=m_name,
                    contents=full_prompt,
                    config={"temperature": 0.4}
                )
                if resp and resp.text:
                    return {"ok": True, "reply": resp.text.strip(), "source": "gemini", "model": m_name}
            except Exception as e:
                logger.warning("Error llamando a Gemini (%s): %s", m_name, e)
                continue

    # Fallback si no hay API key o no responde
    reply = _fallback_coach_reply(user_message, profile)
    return {"ok": True, "reply": reply, "source": "local"}


def _fallback_coach_reply(msg: str, profile: Dict[str, Any]) -> str:
    """Respuestas directas del coach basadas en conocimiento deportivo si no hay API Key."""
    msg_low = msg.lower()

    if "arroz" in msg_low or "hidrato" in msg_low or "pan" in msg_low:
        return "Los carbohidratos como el arroz o el pan integral son excelentes fuentes de energía. Para tu objetivo, es ideal tomarlos antes o después de entrenar en el almuerzo del trabajo. En la cena, prioriza verduras y proteína (pollo, merluza, huevos) para una digestión más ligera.\n\n💡 *Tip: Puedes introducir tu API Key en 'Perfil' para activar Gemini Flash con análisis más profundo.*"

    if "proteina" in msg_low or "proteína" in msg_low or "barat" in msg_low:
        return "Las mejores opciones proteicas y baratas de supermercado son:\n• Huevos camperos tamaño L (básico absoluto)\n• Queso fresco batido 0% (40g proteína por bote a ~1.20€)\n• Latas de atún al natural\n• Filetes de pechuga de pollo o cinta de lomo magra\n• Yogures griegos naturales o yogures altos en proteína.\n\n💡 *Tip: Puedes introducir tu API Key en 'Perfil' para activar respuestas en tiempo real con Gemini Flash.*"

    if "cardio" in msg_low or "correr" in msg_low or "cinta" in msg_low:
        return "Los 2 días de cardio están pensados para ser moderados (30-40 min al 60-70% de pulsaciones, como caminata inclinada o elíptica). La clave es mantener un ritmo donde puedas mantener una conversación: quema grasa sin desgastar tus reservas de glucógeno ni catabolizar músculo."

    if "dolor" in msg_low or "hombro" in msg_low or "rodilla" in msg_low or "molestia" in msg_low:
        return "Si notas molestia o pinchazo en una articulación, no fuerces. Si es en hombros al hacer press, usa mancuernas con agarre neutro (palmas enfrentadas) o flexiones controladas. Si es en rodillas, reduce la profundidad en la prensa o haz extensiones de cuádriceps muy suaves."

    return "Para lograr tu objetivo, la clave está en mantener la constancia en los 5 días de gimnasio (3 de fuerza + 2 de cardio suave) y controlar las 3 comidas sencillas sin complicarte. Elige platos limpios en el almuerzo del trabajo y cenas ligeras en casa.\n\n*(Introduce tu API Key de Gemini en el botón de Perfil para chatear en tiempo real con Gemini Flash).* "


# --- ESCÁNER DE ETIQUETAS NUTRICIONALES (VALOR ENERGÉTICO & INGREDIENTES) ---

def analyze_nutrition_label(
    text: str = "",
    image_bytes: Optional[bytes] = None,
    mime_type: Optional[str] = None
) -> Dict[str, Any]:
    """
    Analiza la etiqueta nutricional, tabla de valor energético o lista de ingredientes
    de un producto de supermercado usando Gemini Flash (con fallback inteligente local).
    Determina si el producto es APTO o NO APTO para el objetivo del usuario.
    """
    profile = get_profile()
    goal_label = profile.get("goal_label", "Pérdida de Grasa & Definición")
    target_cals = profile.get("target_calories", 2000)
    target_prot = profile.get("macros", {}).get("protein_g", 160)
    client, model_name = _get_gemini_client()

    if client:
        try:
            prompt = f"""
Eres un nutricionista deportivo y analista de etiquetas de supermercado para la app NutriFit AI.
El usuario está en el supermercado y te muestra una foto de la ETIQUETA NUTRICIONAL / VALOR ENERGÉTICO o LISTA DE INGREDIENTES de un producto (o te escribe los datos).
El perfil del usuario es:
- Objetivo: {goal_label} (~{target_cals} kcal/día, ~{target_prot}g de proteína diaria).
- Tipo de dieta: Alimentación limpia, saciante, ingredientes económicos de supermercado, 3 comidas al día y entrenamiento 5 días.

TU MISIÓN:
Analizar la información nutricional con total honestidad y claridad para dictaminar si el producto es:
1. "APTO" (🟢 Alimento recomendable, nutritivo, buena relación calidad/nutrientes, apto para comprar).
2. "NO APTO" (🔴 NO COMPRAR: ultraprocesado, azúcares añadidos/ocultos elevados, harinas refinadas, grasas perjudiciales, o engaño publicitario de 'falso saludable').

CRITERIOS PARA CONSIDERARLO "NO APTO" (NO COMPRAR):
- Azúcares: Si supera ~10-12g de azúcar por 100g (salvo si es fruta 100% o lácteo natural sin azúcares añadidos), o si contiene azúcar, jarabe de glucosa/fructosa o dextrosa entre sus primeros ingredientes.
- Grasas perjudiciales: Aceite de palma, aceites refinados hidrogenados/parcialmente hidrogenados, o grasas saturadas desmedidas en bollería/galletas/salsas.
- Falsos productos fit: Barras, yogures o galletas que dicen "Proteína" o "Fibra" pero contienen 20g de azúcar y apenas 5g de proteína.
- Ultraprocesados con listas interminables de aditivos, potenciadores y harinas refinadas.

CRITERIOS PARA CONSIDERARLO "APTO" (COMPRAR):
- Ingredientes reales y reconocibles (carnes, pescados, huevos, legumbres, avena, verduras, yogures naturales/griegos, queso fresco batido 0%, pan 100% integral).
- Alta o moderada proteína sin azúcares añadidos.
- Grasas saludables (AOVE, frutos secos al natural, pescado azul).
- Aportará saciedad y favorecerá su objetivo de {goal_label}.

DEBES RESPONDER ÚNICAMENTE CON UN OBJETO JSON VÁLIDO CON ESTA ESTRUCTURA EXACTA:
{{
  "is_suitable": true o false,
  "verdict_badge": "APTO" o "NO APTO",
  "product_name": "Nombre o tipo del producto detectado (ej: Galletas Digestive / Yogur Proteínas)",
  "rating_score": número entero del 1 al 10,
  "verdict_title": "Titular impactante (ej: '🔴 NO APTO - NO LO COMPRES' o '🟢 PRODUCTO APTO - BUENA ELECCIÓN')",
  "verdict_summary": "Explicación directa de 2 o 3 frases claras de por qué comprarlo o por qué rechazarlo.",
  "macros_per_100g": {{
    "calories": "ej: 380 kcal",
    "protein": "ej: 5.2g",
    "carbs": "ej: 62g",
    "sugars": "ej: 26g",
    "fat": "ej: 12g",
    "saturated_fat": "ej: 6g"
  }},
  "critical_warnings": [
    "Motivo 1 por el que evitarlo o advertencia clave (ej: '26g de azúcares por 100g: un cuarto del producto es puro azúcar añadido')",
    "Motivo 2 si existe"
  ],
  "positive_points": [
    "Puntos a favor si existen (ej: 'Bajo en sal', 'Aporte de calcio')"
  ],
  "recommendation": "Consejo directo de qué hacer con este producto.",
  "healthy_alternative": "Qué producto similar y mucho más saludable comprar en el supermercado si este es NO APTO."
}}
"""
            contents = []
            if image_bytes and mime_type:
                from google.genai import types
                part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
                contents.append(part)
            if text:
                contents.append(f"Datos aportados por el usuario:\n{text}")
            contents.append(prompt)

            data = _call_gemini_json(contents, temperature=0.2, context_label="etiqueta nutricional")
            if data:
                return {"ok": True, "analysis": data, "source": "gemini"}
        except Exception as e:
            logger.warning("Error analizando etiqueta nutricional con Gemini: %s", e)

    # Fallback inteligente local si no hay conexión o no hay API key
    local_analysis = _local_label_evaluator(text, goal_label)
    return {"ok": True, "analysis": local_analysis, "source": "local"}


def _local_label_evaluator(text: str, goal_label: str) -> Dict[str, Any]:
    """Evaluador heurístico local si no hay conexión de IA."""
    t_low = (text or "").lower()

    # Detectar azúcares
    sugar_match = re.search(r"(\d+(?:[\.,]\d+)?)\s*g?\s*(?:de\s+)?az[uú]car", t_low)
    sugar_val = float(sugar_match.group(1).replace(",", ".")) if sugar_match else 0.0

    # Detectar proteínas
    prot_match = re.search(r"(\d+(?:[\.,]\d+)?)\s*g?\s*(?:de\s+)?prote[ií]na", t_low)
    prot_val = float(prot_match.group(1).replace(",", ".")) if prot_match else 0.0

    is_bad = False
    reasons = []

    if "palma" in t_low or "hidrogenad" in t_low:
        is_bad = True
        reasons.append("Contiene aceites vegetales de baja calidad (palma o grasas hidrogenadas).")

    if sugar_val > 10.0:
        is_bad = True
        reasons.append(f"Contenido de azúcar elevado ({sugar_val}g/100g). Aportará picos de glucosa y calorías vacías.")

    if any(k in t_low for k in ["galleta", "bolleria", "bollería", "donut", "refresco", "patatas fritas"]):
        is_bad = True
        reasons.append("Pertenece a la categoría de bollería o ultraprocesados hipercalóricos.")

    if is_bad:
        return {
            "is_suitable": False,
            "verdict_badge": "NO APTO",
            "product_name": "Producto analizado",
            "rating_score": 3,
            "verdict_title": "🔴 NO APTO - NO LO COMPRES",
            "verdict_summary": "Este producto contiene ingredientes o valores nutricionales desfavorables que frenarán tu pérdida de grasa y definición.",
            "macros_per_100g": {
                "sugars": f"{sugar_val}g" if sugar_val else "Elevado",
                "protein": f"{prot_val}g" if prot_val else "Bajo"
            },
            "critical_warnings": reasons if reasons else ["Demasiados azúcares añadidos o grasas refinadas."],
            "positive_points": [],
            "recommendation": "Déjalo en el estante. No encaja con una dieta limpia para quemar grasa.",
            "healthy_alternative": "Elige opciones de un solo ingrediente: fruta fresca, yogur natural sin azúcar, avena o frutos secos al natural."
        }
    else:
        return {
            "is_suitable": True,
            "verdict_badge": "APTO",
            "product_name": "Producto analizado",
            "rating_score": 8,
            "verdict_title": "🟢 PRODUCTO APTO - BUENA ELECCIÓN",
            "verdict_summary": "Perfil nutricional adecuado para tu objetivo. Contenido controlado de azúcares y aporte proteico o de nutrientes limpios.",
            "macros_per_100g": {
                "sugars": f"{sugar_val}g" if sugar_val else "Bajo / Moderado",
                "protein": f"{prot_val}g" if prot_val else "Adecuado"
            },
            "critical_warnings": [],
            "positive_points": ["Bajo en azúcares libres", "Encaja en tu plan semanal"],
            "recommendation": "¡Adelante! Puedes comprarlo y marcarlo en tu lista de la compra.",
            "healthy_alternative": ""
        }

