/**
 * NutriFit AI - Client-Side Engine for GitHub Pages (100% Browser Mode)
 *
 * When running on GitHub Pages (or static hosting without FastAPI backend),
 * this module intercepts `/api/*` requests and serves them completely in-browser:
 * - Private per-user persistence in `localStorage`
 * - Exact Mifflin-St Jeor metabolism & macro calculator
 * - Full recipe catalog, 5-day gym routine, pantry & shopping list logic
 * - Direct BYOK calls to Google Gemini REST API (supports CORS natively)
 */
(function () {
  "use strict";

  const IS_STATIC_MODE =
    window.NUTRIFIT_STATIC_MODE === true ||
    window.location.hostname.endsWith(".github.io") ||
    window.location.protocol === "file:";

  if (!IS_STATIC_MODE) return;

  const DB_PREFIX = "nutrifit_db_";
  const BYOK_KEY = "nutrifit_byok_gemini_key";

  function readDB(name, fallback) {
    try {
      const raw = localStorage.getItem(DB_PREFIX + name);
      return raw ? JSON.parse(raw) : fallback;
    } catch (_) {
      return fallback;
    }
  }

  function writeDB(name, value) {
    try {
      localStorage.setItem(DB_PREFIX + name, JSON.stringify(value));
    } catch (e) {
      console.warn("[NutriFit Static] Error escribiendo localStorage:", e);
    }
  }

  // --- TIMEZONE HELPERS (Europe/Madrid) ---
  function getSpainParts(dateObj) {
    const d = dateObj || new Date();
    const parts = new Intl.DateTimeFormat("en-GB", {
      timeZone: "Europe/Madrid",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      weekday: "short",
      hour12: false,
    }).formatToParts(d);
    const map = {};
    parts.forEach((p) => (map[p.type] = p.value));
    const wdMap = { Mon: 0, Tue: 1, Wed: 2, Thu: 3, Fri: 4, Sat: 5, Sun: 6 };
    return {
      year: Number(map.year),
      month: Number(map.month),
      day: Number(map.day),
      hour: Number(map.hour === "24" ? 0 : map.hour),
      minute: Number(map.minute),
      second: Number(map.second),
      weekdayIndex: wdMap[map.weekday] ?? 0,
      dateStr: `${map.year}-${map.month}-${map.day}`,
      timeStr: `${map.hour === "24" ? "00" : map.hour}:${map.minute}:${map.second}`,
    };
  }

  function getSpainTodayStr() {
    return getSpainParts().dateStr;
  }

  function getSpainDayId() {
    return `day_${getSpainParts().weekdayIndex + 1}`;
  }

  function getSpainDayName() {
    const names = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"];
    return names[getSpainParts().weekdayIndex];
  }

  function getSpainFormattedDate() {
    const p = getSpainParts();
    const dayNames = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"];
    const monthNames = [
      "enero", "febrero", "marzo", "abril", "mayo", "junio",
      "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
    ];
    return `${dayNames[p.weekdayIndex]}, ${p.day} de ${monthNames[p.month - 1]}`;
  }

  function getSecondsUntilSpainMidnight() {
    const p = getSpainParts();
    const elapsed = p.hour * 3600 + p.minute * 60 + p.second;
    return Math.max(1, 86400 - elapsed);
  }

  function getSpainWeekKey() {
    const p = getSpainParts();
    const dt = new Date(Date.UTC(p.year, p.month - 1, p.day));
    const dayNum = dt.getUTCDay() || 7;
    dt.setUTCDate(dt.getUTCDate() + 4 - dayNum);
    const yearStart = new Date(Date.UTC(dt.getUTCFullYear(), 0, 1));
    const weekNo = Math.ceil(((dt - yearStart) / 86400000 + 1) / 7);
    return `${dt.getUTCFullYear()}-W${String(weekNo).padStart(2, "0")}`;
  }

  function getSpainWeekDays() {
    const p = getSpainParts();
    const todayUtc = new Date(Date.UTC(p.year, p.month - 1, p.day));
    const monday = new Date(todayUtc.getTime() - p.weekdayIndex * 86400000);
    const letters = ["L", "M", "X", "J", "V", "S", "D"];
    const names = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"];
    const res = [];
    for (let i = 0; i < 7; i++) {
      const d = new Date(monday.getTime() + i * 86400000);
      const dStr = d.toISOString().slice(0, 10);
      res.push({
        day_id: `day_${i + 1}`,
        day_name: names[i],
        day_letter: letters[i],
        date: dStr,
        is_today: dStr === p.dateStr,
        is_past: dStr < p.dateStr,
        is_future: dStr > p.dateStr,
        weekday_index: i,
      });
    }
    return res;
  }

  // --- METABOLISM CALCULATOR (Mifflin-St Jeor) ---
  function calculateMetabolism({
    weight,
    height,
    age,
    sex = "male",
    activity_level = "gym_5_days",
    goal = "fat_loss",
    target_loss_kg = 8.0,
    target_days = 60,
  }) {
    const bmr =
      String(sex).toLowerCase() === "female"
        ? 10 * weight + 6.25 * height - 5 * age - 161
        : 10 * weight + 6.25 * height - 5 * age + 5;

    const factors = {
      sedentary: 1.2,
      light: 1.375,
      gym_5_days: 1.5,
      gym_5_days_intense: 1.6,
      athlete: 1.7,
    };
    const tdee = bmr * (factors[activity_level] || 1.5);
    const g = String(goal).toLowerCase();

    let targetCalories, dailyDeficit, goalLabel;
    if (g.includes("manten")) {
      targetCalories = Math.round(tdee);
      dailyDeficit = 0;
      goalLabel = "Mantenimiento y Rendimiento";
    } else if (g.includes("ganar") || g.includes("muscul") || g.includes("gain")) {
      targetCalories = Math.round(tdee + 250);
      dailyDeficit = -250;
      goalLabel = "Ganar Masa Muscular";
    } else {
      targetCalories = Math.max(1500, Math.round(tdee - 500));
      dailyDeficit = Math.round(tdee - targetCalories);
      goalLabel = "Pérdida de Grasa & Definición";
    }

    const protein_g = Math.round(weight * 2.0);
    const protein_kcal = protein_g * 4;
    const fat_g = Math.round(weight * 0.8);
    const fat_kcal = fat_g * 9;
    const remaining_kcal = Math.max(300, targetCalories - protein_kcal - fat_kcal);
    const carbs_g = Math.round(remaining_kcal / 4);
    const carbs_kcal = carbs_g * 4;
    const finalCalories = Math.round(protein_kcal + fat_kcal + carbs_kcal);
    const water_target_liters = Number(Math.max(2.5, weight * 0.035).toFixed(1));

    return {
      bmr: Math.round(bmr),
      tdee: Math.round(tdee),
      target_calories: finalCalories,
      daily_deficit: dailyDeficit,
      goal,
      goal_label: goalLabel,
      target_loss_kg,
      target_days,
      weekly_target_loss_kg: Number((target_loss_kg / (Math.max(target_days, 1) / 7)).toFixed(2)),
      macros: {
        protein_g,
        protein_pct: Number(((protein_kcal / finalCalories) * 100).toFixed(1)),
        carbs_g,
        carbs_pct: Number(((carbs_kcal / finalCalories) * 100).toFixed(1)),
        fat_g,
        fat_pct: Number(((fat_kcal / finalCalories) * 100).toFixed(1)),
        fiber_g: 30,
      },
      water_target_liters,
      gym_days_weekly: 5,
    };
  }

  // --- RECIPES CATALOG ---
  const SIMPLE_RECIPES = {
    desayuno: [
      {
        name: "Tortilla Francesa con Tostada Integral y Pechuga de Pavo",
        time_min: 8, calories: 410, protein_g: 36, carbs_g: 28, fat_g: 16, fiber_g: 4,
        ingredients: ["2-3 huevos camperos", "2 rebanadas de pan integral 100%", "4 lonchas de pechuga de pavo (+90% carne)", "1 cucharadita de aceite de oliva virgen extra", "Café solo o con leche desnatada"],
        steps: ["Bate los huevos con una pizca de sal.", "Haz la tortilla en sartén antiadherente con unas gotas de AOVE.", "Tuesta el pan integral y acompaña con el pavo."],
        tip: "La pechuga de pavo (+90% carne) y los huevos camperos son la base proteica más limpia y económica.",
      },
      {
        name: "Tazón de Queso Fresco Batido 0% con Avena y Plátano",
        time_min: 4, calories: 390, protein_g: 35, carbs_g: 48, fat_g: 6, fiber_g: 6,
        ingredients: ["250g queso fresco batido 0%", "40g copos de avena integrales", "1 plátano maduro en rodajas", "Canela en polvo", "15g de nueces o almendras"],
        steps: ["Sirve el queso fresco batido en un bol.", "Añade los copos de avena y mezcla bien.", "Corta el plátano encima, añade las nueces y canela."],
        tip: "El queso fresco batido 0% aporta casi 40g de proteína pura sin grasa por muy poco coste.",
      },
      {
        name: "Huevos Revueltos con Atún al Natural y Tostada con Tomate",
        time_min: 7, calories: 420, protein_g: 40, carbs_g: 26, fat_g: 16, fiber_g: 4,
        ingredients: ["2 huevos enteros + 1 clara", "1 lata de atún claro al natural bien escurrida", "2 rebanadas de pan integral", "Tomate natural rallado", "Chorrito de AOVE y orégano"],
        steps: ["En sartén caliente con unas gotas de aceite, echa los huevos y el atún.", "Remueve a fuego medio-bajo 2 minutos hasta que cuaje jugoso.", "Unta el tomate rallado en las tostadas con un hilo de AOVE."],
        tip: "El atún al natural en conserva sale muy económico y es proteína limpia instantánea.",
      },
      {
        name: "Tostadas Integrales con Jamón Serrano y Tomate Natural",
        time_min: 5, calories: 380, protein_g: 32, carbs_g: 30, fat_g: 14, fiber_g: 5,
        ingredients: ["2 rebanadas de pan integral tostado", "60g de jamón serrano reserva", "Tomate natural rallado", "1 cucharadita de aceite de oliva virgen extra", "Café o té"],
        steps: ["Tuesta el pan.", "Unta el tomate con una pizca de sal y AOVE.", "Coloca encima el jamón serrano y acompaña de tu café."],
        tip: "Desayuno mediterráneo clásico, rápido y muy saciante.",
      },
      {
        name: "Yogur Griego Natural con Avena, Manzana y Canela",
        time_min: 4, calories: 400, protein_g: 28, carbs_g: 46, fat_g: 12, fiber_g: 6,
        ingredients: ["2 yogures griegos naturales sin azúcar", "40g copos de avena integrales", "1 manzana picada en dados", "Canela molida", "15g de cacahuetes tostados sin sal"],
        steps: ["Vierte los yogures en un tazón.", "Agrega la avena, la manzana y los cacahuetes.", "Remueve y añade canela al gusto."],
        tip: "Los cacahuetes tostados sin sal son el fruto seco más económico con grasa saludable.",
      },
      {
        name: "Tortilla de 3 Huevos con Jamón Cocido y Fruta Fresca",
        time_min: 8, calories: 420, protein_g: 38, carbs_g: 24, fat_g: 18, fiber_g: 4,
        ingredients: ["3 huevos medianos", "60g jamón cocido extra", "1 pieza de fruta (kiwi o naranja)", "1 cucharadita de aceite de oliva virgen extra"],
        steps: ["Pica el jamón cocido y bátelo con los huevos.", "Cuaja la tortilla por ambos lados.", "Sirve con la fruta fresca."],
        tip: "Súper rápido y saciante para aguantar toda la mañana sin picar.",
      },
    ],
    comida: [
      {
        name: "Pechuga de Pollo a la Plancha con Arroz y Ensalada Mixta",
        time_min: 15, calories: 580, protein_g: 52, carbs_g: 50, fat_g: 16, fiber_g: 6,
        ingredients: ["200g pechuga de pollo fileteada", "Vasito de arroz integral o blanco microondas", "Bolsa de ensalada mezcla", "1 tomate de ensalada", "1 cucharada de aceite de oliva y vinagre"],
        steps: ["Calienta el vasito de arroz 1 minuto en el microondas.", "Haz el pollo a la plancha con sal, pimienta y ajo en polvo.", "Sirve junto al arroz y la ensalada aliñada."],
        tip: "Los vasitos de arroz microondas ahorran tiempo y controlan la ración exacta.",
      },
      {
        name: "Macarrones Integrales con Carne Picada Magra y Salsa de Tomate",
        time_min: 18, calories: 620, protein_g: 48, carbs_g: 65, fat_g: 18, fiber_g: 8,
        ingredients: ["90g macarrones integrales", "180g carne picada magra de pollo o pavo", "150g salsa de tomate natural triturado", "1 cucharadita de AOVE", "Orégano"],
        steps: ["Cuece los macarrones 9 minutos.", "Dora la carne picada y añade el tomate natural.", "Mezcla la pasta con la boloñesa rápida y orégano."],
        tip: "Comida completa de fin de semana para recargar glucógeno muscular.",
      },
      {
        name: "Lomo de Salmón a la Plancha con Patata al Microondas y Ensalada",
        time_min: 15, calories: 590, protein_g: 44, carbs_g: 42, fat_g: 24, fiber_g: 6,
        ingredients: ["180g lomo de salmón", "1 patata mediana", "1 bolsa de ensalada verde", "1 tomate en dados", "1 cucharada de AOVE y limón"],
        steps: ["Pincha la patata y cocínala tapada al microondas 6 minutos.", "Haz el salmón a la plancha 3 min por la piel y 2 min vuelta.", "Sirve con la patata abierta y ensalada con limón."],
        tip: "Alto en Omega-3 antiinflamatorio con hidratos muy saciantes.",
      },
      {
        name: "Lentejas Rápidas con Verduras y Taquitos de Jamón Serrano",
        time_min: 10, calories: 540, protein_g: 42, carbs_g: 60, fat_g: 12, fiber_g: 14,
        ingredients: ["1 bote de lentejas cocidas (250g)", "1 zanahoria y medio calabacín", "50g taquitos de jamón serrano", "1 cucharadita de pimentón dulce", "1 cucharada de AOVE"],
        steps: ["Saltea la zanahoria y el calabacín 4 minutos.", "Añade el jamón y el pimentón 30 segundos.", "Vierte las lentejas escurridas con un poco de agua y cocina 3 minutos."],
        tip: "La legumbre cocida en bote ahorra horas y aporta fibra y proteína.",
      },
    ],
    cena: [
      {
        name: "Pechuga de Pollo a la Plancha con Ensalada Mixta Grande",
        time_min: 12, calories: 420, protein_g: 48, carbs_g: 14, fat_g: 17, fiber_g: 5,
        ingredients: ["200g pechuga de pollo en filetes", "1 bolsa de ensalada", "1 tomate de ensalada grande", "Medio pepino", "1 cucharada de AOVE y vinagre"],
        steps: ["Haz el pollo a la plancha a fuego medio-alto.", "Prepara el bol con ensalada, tomate y pepino.", "Aliña y sirve junto al pollo caliente."],
        tip: "Cena ultra ligera y limpia: digestión perfecta y máxima proteína.",
      },
      {
        name: "Merluza a la Plancha con Verduras al Vapor Microondas",
        time_min: 10, calories: 380, protein_g: 42, carbs_g: 18, fat_g: 14, fiber_g: 7,
        ingredients: ["2-3 filetes de merluza congelada", "1 bolsa de verduras para microondas", "1 diente de ajo", "1 cucharada de AOVE y limón"],
        steps: ["Cocina la bolsa de verduras 5 minutos en el microondas.", "Dora la merluza a la plancha 3 min por lado con ajo.", "Sirve con limón por encima."],
        tip: "Las verduras para microondas son baratas y no ensucian sartenes.",
      },
      {
        name: "Tortilla Francesa con Salteado de Judías Verdes al Ajillo",
        time_min: 10, calories: 390, protein_g: 32, carbs_g: 16, fat_g: 20, fiber_g: 8,
        ingredients: ["3 huevos camperos", "200g judías verdes", "2 dientes de ajo", "30g taquitos de jamón serrano", "1 cucharada de AOVE"],
        steps: ["Saltea ajos, jamón y judías verdes 4 minutos.", "Cuaja la tortilla francesa.", "Sirve caliente."],
        tip: "Judías verdes congeladas: fibra alta, muy saciantes y económicas.",
      },
      {
        name: "Filetes de Cinta de Lomo de Cerdo con Ensalada de Tomate y Orégano",
        time_min: 8, calories: 430, protein_g: 46, carbs_g: 12, fat_g: 19, fiber_g: 4,
        ingredients: ["200g cinta de lomo de cerdo", "2 tomates de ensalada", "1 lata pequeña de atún al natural", "1 cucharada de AOVE y orégano"],
        steps: ["Haz el lomo vuelta y vuelta 2 min por lado.", "Corta los tomates, aliña con AOVE y orégano y añade el atún."],
        tip: "La cinta de lomo es carne magra (<4% grasa), tierna y barata.",
      },
      {
        name: "Hamburguesas de Pavo-Pollo a la Plancha con Calabacín Salteado",
        time_min: 12, calories: 410, protein_g: 44, carbs_g: 15, fat_g: 18, fiber_g: 5,
        ingredients: ["2 hamburguesas de pavo y pollo", "1 calabacín mediano", "1 cucharadita de AOVE", "Sal, pimienta y orégano"],
        steps: ["Dora las rodajas de calabacín en sartén.", "Haz las hamburguesas a fuego medio.", "Sirve juntas."],
        tip: "Cena de 10 minutos sin pensar y muy económica.",
      },
      {
        name: "Revuelto de Champiñones con Taquitos de Jamón y Huevos",
        time_min: 10, calories: 400, protein_g: 36, carbs_g: 10, fat_g: 22, fiber_g: 5,
        ingredients: ["3 huevos camperos", "1 bandeja de champiñones laminados", "40g taquitos de jamón serrano", "1 diente de ajo", "1 cucharada de AOVE"],
        steps: ["Saltea ajo y champiñones hasta dorar.", "Añade el jamón 1 minuto.", "Casca los huevos y remueve a fuego suave."],
        tip: "Cero hidratos simples y saciedad total.",
      },
      {
        name: "Lomos de Salmón a la Plancha con Brócoli",
        time_min: 12, calories: 460, protein_g: 40, carbs_g: 12, fat_g: 26, fiber_g: 6,
        ingredients: ["180g lomo de salmón", "Medio brócoli en ramilletes", "1 cucharada de AOVE", "Limón"],
        steps: ["Cocina el brócoli al microondas 4 minutos tapado.", "Haz el salmón 3 min por la piel y 2 min vuelta.", "Sirve con limón."],
        tip: "Omega-3 esencial y saciedad prolongada.",
      },
    ],
  };

  // --- DEFAULT 5-DAY WORKOUT ROUTINE ---
  const DEFAULT_ROUTINE = {
    program_name: "Rutina 5 Días (3 Musculación + 2 Cardio Intercalados)",
    description: "Intercala fuerza y cardio moderado para quemar grasa y tonificar sin sobreentrenar.",
    days: [
      {
        id: "day_1", day_name: "Lunes", category: "musculacion",
        type: "Musculación: Torso (Pecho, Espalda y Brazos)", duration_min: 45, is_rest: false, completed: false,
        overview: "4 ejercicios básicos para tonificar tronco superior sin fatigarse en exceso.",
        exercises: [
          { id: "ex_1", name: "Press de Banca o Mancuernas (Pecho)", sets: 3, reps: "8 - 10", rest_sec: 90, tips: "Bajada controlada y empuje firme sin bloquear codos.", completed: false },
          { id: "ex_2", name: "Jalón al Pecho o Remo en Máquina (Espalda)", sets: 3, reps: "10 - 12", rest_sec: 75, tips: "Aprieta escápulas atrás en cada repetición.", completed: false },
          { id: "ex_3", name: "Elevaciones Laterales con Mancuernas", sets: 3, reps: "12 - 15", rest_sec: 60, tips: "Peso ligero y controlado hasta altura de hombros.", completed: false },
          { id: "ex_4", name: "Tríceps en Polea + Curl de Bíceps", sets: 3, reps: "12", rest_sec: 60, tips: "Superserie rápida manteniendo codos fijos.", completed: false },
        ],
      },
      {
        id: "day_2", day_name: "Martes", category: "cardio",
        type: "Cardio Moderado (Quema de Grasa sin Impacto)", duration_min: 35, is_rest: false, completed: false,
        overview: "Cardio continuo a ritmo agradable para activar el metabolismo sin desgastar músculo.",
        exercises: [
          { id: "ex_c1", name: "Cinta con Inclinación (Caminata Rápida)", sets: 1, reps: "25 - 30 min", rest_sec: 0, tips: "Inclinación 4-6% a 5.0-5.5 km/h en zona 2.", completed: false },
          { id: "ex_c2", name: "Bicicleta Estática o Elíptica Suave", sets: 1, reps: "10 min", rest_sec: 0, tips: "Cadencia suave para enfriar y soltar piernas.", completed: false },
        ],
      },
      {
        id: "day_3", day_name: "Miércoles", category: "musculacion",
        type: "Musculación: Pierna y Abdomen", duration_min: 45, is_rest: false, completed: false,
        overview: "Tren inferior y core con máquinas guiadas, seguro y eficaz.",
        exercises: [
          { id: "ex_5", name: "Prensa de Piernas o Sentadilla Asistida", sets: 3, reps: "10 - 12", rest_sec: 90, tips: "Baja a 90° sin despegar lumbares.", completed: false },
          { id: "ex_6", name: "Extensión de Cuádriceps en Máquina", sets: 3, reps: "12 - 15", rest_sec: 60, tips: "Aguanta 1 segundo arriba y baja despacio.", completed: false },
          { id: "ex_7", name: "Curl Femoral Tumbado o Sentado", sets: 3, reps: "12", rest_sec: 60, tips: "Sin levantar la cadera del banco.", completed: false },
          { id: "ex_8", name: "Plancha Abdominal en Suelo", sets: 3, reps: "30 - 45 seg", rest_sec: 45, tips: "Cuerpo recto en tabla y abdomen activado.", completed: false },
        ],
      },
      {
        id: "day_4", day_name: "Jueves", category: "cardio",
        type: "Cardio Suave & Recuperación Activa", duration_min: 35, is_rest: false, completed: false,
        overview: "Sesión ligera para oxidar grasa y recuperar musculatura de cara al viernes.",
        exercises: [
          { id: "ex_c4", name: "Elíptica o Cinta Andadora Continua", sets: 1, reps: "30 min", rest_sec: 0, tips: "Ritmo moderado (115-130 ppm).", completed: false },
          { id: "ex_c5", name: "Elevación de Gemelos en Máquina", sets: 3, reps: "15 reps", rest_sec: 45, tips: "Aguanta 1 segundo arriba y estira bien abajo.", completed: false },
        ],
      },
      {
        id: "day_5", day_name: "Viernes", category: "musculacion",
        type: "Musculación: Full Body (Fuerza General)", duration_min: 45, is_rest: false, completed: false,
        overview: "Activación completa para cerrar la semana con buen estímulo.",
        exercises: [
          { id: "ex_9", name: "Sentadilla Goblet con Mancuerna o Prensa", sets: 3, reps: "10", rest_sec: 90, tips: "Torso erguido y bajada controlada.", completed: false },
          { id: "ex_10", name: "Remo en Polea Baja o Mancuernas", sets: 3, reps: "10 - 12", rest_sec: 75, tips: "Tira hacia la cintura con codos pegados.", completed: false },
          { id: "ex_11", name: "Press Militar con Mancuernas", sets: 3, reps: "10 - 12", rest_sec: 75, tips: "Empuje vertical sin arquear lumbares.", completed: false },
          { id: "ex_12", name: "Crunch Abdominal o Elevación de Rodillas", sets: 3, reps: "15", rest_sec: 45, tips: "Expulsa el aire al contraer.", completed: false },
        ],
      },
      {
        id: "day_6", day_name: "Sábado", category: "descanso",
        type: "Descanso Activo (Paseo Libre)", duration_min: 0, is_rest: true, completed: false,
        overview: "Día libre del gimnasio. Sal a caminar o dar un paseo relajante.",
        exercises: [
          { id: "ex_rest_1", name: "Paseo al aire libre (7.000 - 10.000 pasos)", sets: 1, reps: "Paseo libre", rest_sec: 0, tips: "Caminar activa la circulación y ayuda a desconectar.", completed: false },
        ],
      },
      {
        id: "day_7", day_name: "Domingo", category: "descanso",
        type: "Descanso Total & Recarga", duration_min: 0, is_rest: true, completed: false,
        overview: "Descanso total para empezar el lunes con la máxima energía.",
        exercises: [
          { id: "ex_rest_2", name: "Descanso y sueño reparador", sets: 1, reps: "Día libre", rest_sec: 0, tips: "Duerme bien y deja preparado el pesaje en ayunas del lunes por la mañana.", completed: false },
        ],
      },
    ],
  };

  function clone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  // --- DIRECT GEMINI REST API (BYOK) ---
  function getByokKey(headers) {
    if (headers) {
      const h = new Headers(headers);
      const fromHeader = (h.get("X-Gemini-Api-Key") || "").trim();
      if (fromHeader) return fromHeader;
    }
    return (localStorage.getItem(BYOK_KEY) || "").trim();
  }

  function parseBase64DataUrl(dataUrl) {
    if (!dataUrl || !dataUrl.includes(",")) return null;
    const [header, data] = dataUrl.split(",", 2);
    const match = header.match(/data:(image\/[a-zA-Z0-9.+-]+);base64/i);
    return { mimeType: match ? match[1] : "image/jpeg", data };
  }

  async function callGeminiDirect({ apiKey, prompt, imageDataUrl, jsonMode = false, temperature = 0.25 }) {
    if (!apiKey) return null;
    const models = ["gemini-2.5-flash", "gemini-2.0-flash"];
    const parts = [];
    const img = parseBase64DataUrl(imageDataUrl);
    if (img) {
      parts.push({ inline_data: { mime_type: img.mimeType, data: img.data } });
    }
    parts.push({ text: prompt });

    for (const model of models) {
      try {
        const url = `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${encodeURIComponent(apiKey)}`;
        const body = {
          contents: [{ parts }],
          generationConfig: {
            temperature,
            ...(jsonMode ? { responseMimeType: "application/json" } : {}),
          },
        };
        const res = await nativeFetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        if (!res.ok) continue;
        const json = await res.json();
        const text = json?.candidates?.[0]?.content?.parts?.map((p) => p.text || "").join("").trim();
        if (!text) continue;
        if (!jsonMode) return { text, model };
        const cleaned = text.replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/, "");
        return { data: JSON.parse(cleaned), model };
      } catch (e) {
        console.warn(`[NutriFit Static] Error llamando a ${model}:`, e);
      }
    }
    return null;
  }

  // --- PLAN & PANTRY HELPERS ---
  function isCoveredByPantry(ingredient, pantryItems) {
    if (!pantryItems || !pantryItems.length) return false;
    const ingLow = ingredient.toLowerCase();
    return pantryItems.some((p) => {
      const words = p.toLowerCase().match(/[a-záéíóúñ]{4,}/g) || [];
      return words.some((w) => ingLow.includes(w));
    });
  }

  function generateWeeklyPlan(usePantry = true) {
    const profile = readDB("profile", {});
    const targetCals = profile.target_calories || 1900;
    const targetProt = profile.macros?.protein_g || 160;
    const pantry = usePantry ? readDB("pantry", []) : [];

    const dayMeta = [
      { id: "day_1", name: "Lunes", workout: "Musculación: Torso" },
      { id: "day_2", name: "Martes", workout: "Cardio Moderado" },
      { id: "day_3", name: "Miércoles", workout: "Musculación: Pierna y Core" },
      { id: "day_4", name: "Jueves", workout: "Cardio Moderado" },
      { id: "day_5", name: "Viernes", workout: "Musculación: Full Body" },
      { id: "day_6", name: "Sábado", workout: "Descanso Activo" },
      { id: "day_7", name: "Domingo", workout: "Descanso Total" },
    ];

    const scoreRecipe = (r) => (r.ingredients || []).filter((i) => isCoveredByPantry(i, pantry)).length;
    const desayunos = clone(SIMPLE_RECIPES.desayuno).sort((a, b) => scoreRecipe(b) - scoreRecipe(a));
    const cenas = clone(SIMPLE_RECIPES.cena).sort((a, b) => scoreRecipe(b) - scoreRecipe(a));
    const comidas = clone(SIMPLE_RECIPES.comida).sort((a, b) => scoreRecipe(b) - scoreRecipe(a));

    let pantryUsed = 0;
    const days = dayMeta.map((day, idx) => {
      const isWeekend = idx >= 5;
      const d = clone(desayunos[idx % desayunos.length]);
      d.meal_type = "desayuno";
      if (scoreRecipe(d) > 0) { d.uses_pantry = true; pantryUsed++; }

      let l;
      if (isWeekend) {
        l = clone(comidas[(idx - 5) % comidas.length]);
        l.meal_type = "comida";
        l.is_work_restaurant = false;
        l.generated_by_ai = false;
        if (scoreRecipe(l) > 0) { l.uses_pantry = true; pantryUsed++; }
      } else {
        l = {
          meal_type: "comida",
          name: `Menú del Día (${day.name})`,
          time_min: 0,
          calories: Math.round(targetCals * 0.4),
          protein_g: Math.round(targetProt * 0.4),
          carbs_g: 45,
          fat_g: 18,
          fiber_g: 10,
          ingredients: [
            "1º Plato recomendado: Ensalada mixta o verduras al vapor/plancha.",
            "2º Plato recomendado: Carne magra o pescado a la plancha.",
            "Guarnición: Ensalada o patata cocida (evitar fritos).",
            "Bebida/Postre: Agua + café o fruta fresca.",
          ],
          steps: [
            "Haz una foto o escribe el menú del restaurante.",
            "Gemini Flash te indicará qué pedir y qué trampas evitar.",
          ],
          tip: "Comes de menú en el trabajo: ahorras compra y preparación.",
          is_work_restaurant: true,
        };
      }

      const c = clone(cenas[idx % cenas.length]);
      c.meal_type = "cena";
      if (scoreRecipe(c) > 0) { c.uses_pantry = true; pantryUsed++; }

      return { day_id: day.id, day_name: day.name, workout_type: day.workout, meals: [d, l, c] };
    });

    const plan = {
      week_summary: "Plan semanal de 3 comidas (modo navegador).",
      daily_target_calories: targetCals,
      daily_target_protein_g: targetProt,
      days,
      pantry_used_count: pantryUsed,
    };
    writeDB("meal_plan", plan);
    return plan;
  }

  function getOrInitWorkouts() {
    let w = readDB("workouts", null);
    const currWeek = getSpainWeekKey();
    if (!w || !Array.isArray(w.days) || w.days.length < 7) {
      w = clone(DEFAULT_ROUTINE);
      w.current_week = currWeek;
      writeDB("workouts", w);
      return w;
    }
    if (w.current_week !== currWeek) {
      w.current_week = currWeek;
      w.days.forEach((d) => {
        d.completed = false;
        (d.exercises || []).forEach((ex) => (ex.completed = false));
      });
      writeDB("workouts", w);
    }
    return w;
  }

  function simplifyIngredient(raw) {
    const t = String(raw || "").trim();
    if (!t) return null;
    const tl = t.toLowerCase();
    if (/^(sal|pimienta|orégano|canela|pimentón)\b/.test(tl)) return null;
    const cleaned = t
      .replace(/^\d+[\-\d]*\s*(?:g|kg|ml|l|latas?|lonchas?|rebanadas?|bandejas?|bolsas?|piezas?|cucharaditas?|cucharadas?|botes?|vasitos?|dientes?)?\s*(?:de\s+)?/i, "")
      .replace(/\(.*?\)/g, "")
      .trim();
    return cleaned.length > 2 ? cleaned.charAt(0).toUpperCase() + cleaned.slice(1) : null;
  }

  function buildShoppingList() {
    let plan = readDB("meal_plan", null);
    if (!plan || !plan.days) plan = generateWeeklyPlan(true);
    const pantry = readDB("pantry", []);
    const checked = readDB("shopping_checked", []);
    const categories = {
      "🥚 Huevos y Lácteos": [],
      "🥩 Carnicería y Pescadería": [],
      "🥦 Frutas y Verduras": [],
      "🍞 Panadería y Despensa": [],
    };
    const already = [];
    const seen = new Set();

    plan.days.forEach((d) => {
      (d.meals || []).forEach((m) => {
        if (m.is_work_restaurant) return;
        (m.ingredients || []).forEach((ing) => {
          const prod = simplifyIngredient(ing);
          if (!prod || seen.has(prod)) return;
          seen.add(prod);
          if (isCoveredByPantry(prod, pantry)) {
            already.push(prod);
          } else {
            const p = prod.toLowerCase();
            if (/huevo|leche|queso|yogur/.test(p)) categories["🥚 Huevos y Lácteos"].push(prod);
            else if (/pollo|pavo|lomo|jamón|jamon|merluza|salmón|salmon|hamburguesa|ternera|carne|atún|atun/.test(p)) categories["🥩 Carnicería y Pescadería"].push(prod);
            else if (/ensalada|verdura|tomate|pepino|calabac|brócoli|brocoli|judía|judia|champi|plátano|platano|manzana|fruta|zanahoria|patata|ajo|kiwi|naranja/.test(p)) categories["🥦 Frutas y Verduras"].push(prod);
            else categories["🍞 Panadería y Despensa"].push(prod);
          }
        });
      });
    });

    const toBuy = {};
    let toBuyCount = 0;
    Object.entries(categories).forEach(([k, v]) => {
      if (v.length) {
        toBuy[k] = v.sort();
        toBuyCount += v.length;
      }
    });

    return {
      ok: true,
      to_buy: toBuy,
      already_in_pantry: already.sort(),
      checked,
      total_needed: seen.size,
      to_buy_count: toBuyCount,
      covered_by_pantry_count: already.length,
      pantry,
    };
  }

  function jsonResponse(data, status = 200) {
    return new Response(JSON.stringify(data), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  }

  // --- ROUTER FOR /api/* ---
  async function handleStaticApi(pathname, method, body, headers) {
    const apiKey = getByokKey(headers);

    if (pathname === "/api/health") {
      return jsonResponse({ ok: true, status: "healthy", mode: "static-browser" });
    }

    if (pathname === "/api/today") {
      return jsonResponse({
        ok: true,
        timezone: "Europe/Madrid",
        date: getSpainTodayStr(),
        time: getSpainParts().timeStr,
        day_id: getSpainDayId(),
        day_name: getSpainDayName(),
        formatted_date: getSpainFormattedDate(),
        is_monday: getSpainParts().weekdayIndex === 0,
        seconds_until_midnight: getSecondsUntilSpainMidnight(),
      });
    }

    if (pathname === "/api/config") {
      const masked = apiKey.length > 8 ? `${apiKey.slice(0, 4)}...${apiKey.slice(-4)}` : apiKey ? "Configurada" : "";
      return jsonResponse({
        has_gemini_key: Boolean(apiKey),
        masked_key: masked,
        byok_only: true,
        ai_model: "gemini-2.5-flash",
        theme: localStorage.getItem("nutrifit_theme") || "auto",
      });
    }

    if (pathname === "/api/profile" && method === "GET") {
      const profile = readDB("profile", null);
      if (!profile || !profile.weight) {
        return jsonResponse({ configured: false, profile: null, has_gemini_key: Boolean(apiKey), byok_only: true });
      }
      return jsonResponse({ configured: true, profile, has_gemini_key: Boolean(apiKey), byok_only: true });
    }

    if (pathname === "/api/profile" && method === "POST") {
      const meta = calculateMetabolism(body);
      const curr = readDB("profile", {});
      const logs = readDB("daily_logs", { weight_history: [], water_daily: {} });
      const initW = body.initial_weight || curr.initial_weight || body.weight;
      const profile = {
        weight: body.weight,
        initial_weight: initW,
        height: body.height,
        age: body.age,
        sex: body.sex || "male",
        goal: body.goal || "fat_loss",
        activity_level: body.activity_level || "gym_5_days",
        target_loss_kg: body.target_loss_kg || 8.0,
        target_days: body.target_days || 60,
        target_weight: body.goal === "fat_loss" ? Number((body.weight - (body.target_loss_kg || 8.0)).toFixed(1)) : body.weight,
        start_date: curr.start_date || getSpainTodayStr(),
        ...meta,
      };
      writeDB("profile", profile);

      const today = getSpainTodayStr();
      const wh = logs.weight_history || [];
      const existing = wh.find((e) => e.date === today);
      if (existing) existing.weight = body.weight;
      else wh.push({ date: today, weight: body.weight, notes: wh.length === 0 ? "Peso inicial registrado" : "Registro de perfil" });
      logs.weight_history = wh;
      writeDB("daily_logs", logs);

      let plan = readDB("meal_plan", null);
      if (!plan || !plan.days) plan = generateWeeklyPlan(true);
      getOrInitWorkouts();

      return jsonResponse({ ok: true, profile, meal_plan: plan });
    }

    if (pathname === "/api/water" && method === "GET") {
      const today = getSpainTodayStr();
      const logs = readDB("daily_logs", { weight_history: [], water_daily: {} });
      const current = (logs.water_daily || {})[today] || 0;
      const profile = readDB("profile", {});
      const targetMl = Math.round((profile.water_target_liters || 2.8) * 1000);
      return jsonResponse({
        ok: true, date: today, timezone: "Europe/Madrid", day_id: getSpainDayId(),
        current_ml: current, target_ml: targetMl,
        pct: targetMl ? Math.min(100, Number(((current / targetMl) * 100).toFixed(1))) : 0,
      });
    }

    if (pathname === "/api/water/log" && method === "POST") {
      const today = getSpainTodayStr();
      const logs = readDB("daily_logs", { weight_history: [], water_daily: {} });
      logs.water_daily = logs.water_daily || {};
      let current = logs.water_daily[today] || 0;
      if (body.action === "reset") current = 0;
      else if (body.action === "set") current = Math.max(0, body.amount_ml || 0);
      else current = Math.max(0, current + (body.amount_ml || 0));
      logs.water_daily[today] = current;
      writeDB("daily_logs", logs);

      const profile = readDB("profile", {});
      const targetMl = Math.round((profile.water_target_liters || 2.8) * 1000);
      return jsonResponse({
        ok: true, date: today, current_ml: current, target_ml: targetMl,
        pct: targetMl ? Math.min(100, Number(((current / targetMl) * 100).toFixed(1))) : 0,
      });
    }

    if (pathname === "/api/plan" && method === "GET") {
      let plan = readDB("meal_plan", null);
      if (!plan || !Array.isArray(plan.days) || !plan.days.length) plan = generateWeeklyPlan(true);
      return jsonResponse({ ok: true, plan, today_day_id: getSpainDayId(), today_date: getSpainTodayStr() });
    }

    if (pathname === "/api/plan/generate" && method === "POST") {
      const plan = generateWeeklyPlan(true);
      return jsonResponse({ ok: true, plan });
    }

    if (pathname === "/api/plan/substitute" && method === "POST") {
      let plan = readDB("meal_plan", null) || generateWeeklyPlan(true);
      const day = plan.days.find((d) => d.day_id === body.day_id);
      if (!day) return jsonResponse({ ok: false, error: "Día no encontrado" });
      const pool = SIMPLE_RECIPES[body.meal_type] || [];
      if (!pool.length) return jsonResponse({ ok: false, error: "No hay alternativas" });
      const idx = day.meals.findIndex((m) => m.meal_type === body.meal_type);
      const currentName = idx >= 0 ? day.meals[idx].name : "";
      const alts = pool.filter((r) => r.name !== currentName);
      const nextMeal = clone((alts.length ? alts : pool)[Math.floor(Math.random() * (alts.length || pool.length))]);
      nextMeal.meal_type = body.meal_type;
      if (idx >= 0) day.meals[idx] = nextMeal;
      writeDB("meal_plan", plan);
      return jsonResponse({ ok: true, new_meal: nextMeal });
    }

    if (pathname === "/api/work-menu/analyze" && method === "POST") {
      const profile = readDB("profile", {});
      const goal = profile.goal_label || "Pérdida de Grasa";
      if (apiKey) {
        const prompt = `Eres un asesor nutricional práctico. Analiza este menú del día para objetivo: ${goal}.
${body.menu_text ? `Menú:\n${body.menu_text}` : ""}
Devuelve ÚNICAMENTE un JSON con las claves:
first_course, first_course_portion, second_course, second_course_portion, side, drink_and_dessert, dish_title, traps_to_avoid, tip, estimated_cals (número), estimated_protein (número).`;
        const ai = await callGeminiDirect({ apiKey, prompt, imageDataUrl: body.image_data, jsonMode: true, temperature: 0.2 });
        if (ai?.data) return jsonResponse({ ok: true, analysis: ai.data, source: "gemini" });
      }
      const txt = (body.menu_text || "").toLowerCase();
      const first = txt.includes("ensalada") ? "Ensalada mixta (aliño aparte)" : txt.includes("lenteja") || txt.includes("garbanzo") ? "Legumbres en ración moderada" : "Verduras a la plancha o ensalada";
      const second = txt.includes("pollo") ? "Pechuga de pollo a la plancha" : txt.includes("merluza") || txt.includes("pescado") ? "Pescado a la plancha" : "Carne magra o pescado a la plancha";
      return jsonResponse({
        ok: true,
        source: "local",
        analysis: {
          first_course: first,
          first_course_portion: "Plato normal",
          second_course: second,
          second_course_portion: "Ración completa sin salsas",
          side: "Ensalada o verdura (evita patatas fritas)",
          drink_and_dessert: "Agua + café o fruta fresca",
          dish_title: `${second} con ${first}`,
          traps_to_avoid: "Frituras, rebozados, salsas con nata y postres azucarados.",
          tip: "Empieza siempre por la verdura/ensalada y deja la proteína para después.",
          estimated_cals: 580,
          estimated_protein: 48,
        },
      });
    }

    if (pathname === "/api/work-menu/apply" && method === "POST") {
      let plan = readDB("meal_plan", null) || generateWeeklyPlan(true);
      const day = plan.days.find((d) => d.day_id === body.day_id) || plan.days[0];
      const idx = day.meals.findIndex((m) => m.meal_type === "comida");
      const ch = body.choice || {};
      const meal = {
        meal_type: "comida",
        name: ch.dish_title || `${ch.second_course || "Segundo"} con ${ch.first_course || "Primero"}`,
        time_min: 0,
        calories: ch.estimated_cals || 580,
        protein_g: ch.estimated_protein || 48,
        carbs_g: 35, fat_g: 18, fiber_g: 9,
        ingredients: [
          `1º Plato: ${ch.first_course || ""} (${ch.first_course_portion || ""})`,
          `2º Plato: ${ch.second_course || ""} (${ch.second_course_portion || ""})`,
          `Guarnición: ${ch.side || "Ensalada"}`,
          `Bebida/Postre: ${ch.drink_and_dessert || "Agua y café"}`,
        ],
        steps: [ch.tip || "Come primero la fibra y luego la proteína."],
        tip: "Almuerzo de menú registrado.",
        is_work_restaurant: true,
        user_choice: ch,
      };
      if (idx >= 0) day.meals[idx] = meal;
      writeDB("meal_plan", plan);
      return jsonResponse({ ok: true, meal, dinner_changed: false, dinner_message: "" });
    }

    if (pathname === "/api/pantry" && method === "GET") {
      return jsonResponse({ ok: true, pantry: readDB("pantry", []) });
    }

    if (pathname === "/api/pantry/add" && method === "POST") {
      const item = String(body.item || "").trim();
      const pantry = readDB("pantry", []);
      if (item) {
        const clean = item.charAt(0).toUpperCase() + item.slice(1);
        if (!pantry.includes(clean)) pantry.push(clean);
        writeDB("pantry", pantry);
      }
      return jsonResponse({ ok: true, pantry });
    }

    if (pathname === "/api/pantry/remove" && method === "POST") {
      const target = String(body.item || "").trim().toLowerCase();
      const pantry = readDB("pantry", []).filter((p) => p.toLowerCase() !== target);
      writeDB("pantry", pantry);
      return jsonResponse({ ok: true, pantry });
    }

    if (pathname === "/api/pantry/scan" && method === "POST") {
      let detected = [];
      let summary = "";
      if (apiKey) {
        const prompt = `Identifica alimentos comestibles básicos de supermercado en la imagen o texto.\n${body.text || ""}\nDevuelve SOLO JSON: {"items": ["Alimento 1", "Alimento 2"], "summary": "Resumen breve"}.`;
        const ai = await callGeminiDirect({ apiKey, prompt, imageDataUrl: body.image_data, jsonMode: true, temperature: 0.2 });
        if (ai?.data?.items) {
          detected = ai.data.items;
          summary = ai.data.summary || `Detectados ${detected.length} alimentos.`;
        }
      }
      if (!detected.length && body.text) {
        detected = body.text.split(/[,;\n]+/).map((s) => s.trim()).filter((s) => s.length > 2);
        summary = `Añadidos ${detected.length} alimentos a tu despensa.`;
      }
      const pantry = readDB("pantry", []);
      let added = 0;
      detected.forEach((it) => {
        const clean = it.charAt(0).toUpperCase() + it.slice(1);
        if (clean && !pantry.includes(clean)) { pantry.push(clean); added++; }
      });
      writeDB("pantry", pantry);
      return jsonResponse({ ok: true, detected_items: detected, added_count: added, pantry, summary: summary || "Despensa actualizada." });
    }

    if (pathname === "/api/pantry/adapt-plan" && method === "POST") {
      const plan = generateWeeklyPlan(true);
      return jsonResponse({ ok: true, plan, pantry_used_count: plan.pantry_used_count || 0 });
    }

    if (pathname === "/api/shopping-list" && method === "GET") {
      return jsonResponse(buildShoppingList());
    }

    if (pathname === "/api/shopping-list/toggle" && method === "POST") {
      const item = String(body.item || "").trim();
      const checked = readDB("shopping_checked", []);
      const idx = checked.indexOf(item);
      if (idx >= 0) checked.splice(idx, 1);
      else if (item) checked.push(item);
      writeDB("shopping_checked", checked);
      return jsonResponse({ ok: true, checked });
    }

    if (pathname === "/api/shopping-list/check-all" && method === "POST") {
      if (!body.check) {
        writeDB("shopping_checked", []);
        return jsonResponse({ ok: true, checked: [] });
      }
      const sl = buildShoppingList();
      const all = Object.values(sl.to_buy).flat();
      writeDB("shopping_checked", all);
      return jsonResponse({ ok: true, checked: all });
    }

    if (pathname === "/api/shopping-list/transfer-to-pantry" && method === "POST") {
      const checked = readDB("shopping_checked", []);
      const pantry = readDB("pantry", []);
      let added = 0;
      checked.forEach((it) => {
        if (it && !pantry.includes(it)) { pantry.push(it); added++; }
      });
      writeDB("pantry", pantry);
      writeDB("shopping_checked", []);
      const plan = body?.adapt_menu !== false ? generateWeeklyPlan(true) : null;
      return jsonResponse({ ok: true, added_count: added, pantry, menu_adapted: Boolean(plan), pantry_used_count: plan?.pantry_used_count || 0 });
    }

    if (pathname === "/api/shopping-list/scan-label" && method === "POST") {
      const profile = readDB("profile", {});
      const goal = profile.goal_label || "Pérdida de Grasa";
      if (apiKey) {
        const prompt = `Analiza esta etiqueta nutricional para objetivo ${goal}.\n${body.text || ""}\nDevuelve SOLO JSON con: is_suitable (bool), verdict_badge ("APTO" o "NO APTO"), product_name, rating_score (1-10), verdict_title, verdict_summary, macros_per_100g ({calories, protein, carbs, sugars, fat, saturated_fat}), critical_warnings ([]), positive_points ([]), recommendation, healthy_alternative.`;
        const ai = await callGeminiDirect({ apiKey, prompt, imageDataUrl: body.image_data, jsonMode: true, temperature: 0.2 });
        if (ai?.data) return jsonResponse({ ok: true, analysis: ai.data, source: "gemini" });
      }
      const t = (body.text || "").toLowerCase();
      const bad = /palma|hidrogenad|galleta|boller|donut|refresco/.test(t) || ((Number((t.match(/(\d+(?:[.,]\d+)?)\s*g?\s*(?:de\s+)?az[uú]car/) || [])[1]?.replace(",", ".")) || 0) > 10);
      return jsonResponse({
        ok: true,
        source: "local",
        analysis: bad
          ? { is_suitable: false, verdict_badge: "NO APTO", product_name: "Producto analizado", rating_score: 3, verdict_title: "NO APTO - Mejor evitarlo", verdict_summary: "Contiene azúcares elevados o grasas/ingredientes ultraprocesados.", macros_per_100g: {}, critical_warnings: ["Ultraprocesado o azúcar elevado."], positive_points: [], recommendation: "Déjalo en el estante.", healthy_alternative: "Elige fruta fresca, yogur natural sin azúcar, avena o frutos secos al natural." }
          : { is_suitable: true, verdict_badge: "APTO", product_name: "Producto analizado", rating_score: 8, verdict_title: "PRODUCTO APTO", verdict_summary: "Encaja bien en tu alimentación diaria.", macros_per_100g: {}, critical_warnings: [], positive_points: ["Perfil limpio y sin alertas críticas."], recommendation: "Buena elección para tu lista de la compra.", healthy_alternative: "" },
      });
    }

    if (pathname === "/api/workouts" && method === "GET") {
      return jsonResponse({ ok: true, workouts: getOrInitWorkouts() });
    }

    if (pathname === "/api/workouts/toggle-day" && method === "POST") {
      const w = getOrInitWorkouts();
      const d = w.days.find((x) => x.id === body.day_id);
      if (d) {
        const nextVal = body.completed === undefined || body.completed === null ? !d.completed : Boolean(body.completed);
        d.completed = nextVal;
        (d.exercises || []).forEach((ex) => (ex.completed = nextVal));
        writeDB("workouts", w);
      }
      return jsonResponse({ ok: true, workouts: w });
    }

    if (pathname === "/api/weight/history" && method === "GET") {
      const logs = readDB("daily_logs", { weight_history: [], water_daily: {} });
      const profile = readDB("profile", {});
      const initW = profile.initial_weight || profile.weight || 80.0;
      const currW = profile.weight || initW;
      const hist = (logs.weight_history || []).slice().sort((a, b) => (a.date || "").localeCompare(b.date || ""));
      let prev = null;
      const enriched = hist.map((item, idx) => {
        const diffPrev = prev !== null ? Number((item.weight - prev).toFixed(2)) : 0;
        const diffTotal = Number((item.weight - initW).toFixed(2));
        prev = item.weight;
        return { ...item, is_monday: new Date(item.date + "T12:00:00Z").getUTCDay() === 1, is_initial: idx === 0, diff_prev: diffPrev, diff_total: diffTotal };
      });
      return jsonResponse({
        ok: true,
        initial_weight: initW,
        current_weight: currW,
        target_weight: profile.target_weight || 75.0,
        lost_kg: Number((initW - currW).toFixed(2)),
        is_today_monday: getSpainParts().weekdayIndex === 0,
        history: enriched.reverse(),
      });
    }

    if (pathname === "/api/weight/log" && method === "POST") {
      const dateStr = body.date_str || getSpainTodayStr();
      const logs = readDB("daily_logs", { weight_history: [], water_daily: {} });
      logs.weight_history = logs.weight_history || [];
      const existing = logs.weight_history.find((e) => e.date === dateStr);
      if (existing) { existing.weight = body.weight; existing.notes = body.notes || "Pesaje registrado"; }
      else logs.weight_history.push({ date: dateStr, weight: body.weight, notes: body.notes || "Pesaje registrado" });
      writeDB("daily_logs", logs);

      const profile = readDB("profile", {});
      if (profile.weight) {
        profile.weight = body.weight;
        Object.assign(profile, calculateMetabolism(profile));
        writeDB("profile", profile);
      }
      return jsonResponse({ ok: true, weight: body.weight, profile });
    }

    if (pathname === "/api/progress/streak" && method === "GET") {
      const weekDays = getSpainWeekDays();
      const logs = readDB("daily_logs", { weight_history: [], water_daily: {} });
      const waterLogs = logs.water_daily || {};
      const workouts = getOrInitWorkouts();
      const wMap = Object.fromEntries((workouts.days || []).map((d) => [d.id, d]));
      const profile = readDB("profile", {});
      const targetMl = Math.round((profile.water_target_liters || 2.8) * 1000);

      let completedCount = 0;
      let evaluatedCount = 0;
      const days = weekDays.map((item) => {
        const wCur = waterLogs[item.date] || 0;
        const wPct = targetMl ? Math.min(100, Number(((wCur / targetMl) * 100).toFixed(1))) : 0;
        const wDone = wPct >= 80;
        const wd = wMap[item.day_id] || {};
        const isRest = Boolean(wd.is_rest);
        const gymDone = Boolean(wd.completed);
        const dayDone = isRest ? wDone || item.is_past || item.is_today : gymDone || wDone;

        if (item.is_past || item.is_today) {
          evaluatedCount++;
          if (dayDone) completedCount++;
        }
        let status = "upcoming";
        if (item.is_today) status = gymDone && (wDone || isRest) ? "completed" : "in_progress";
        else if (item.is_past) status = dayDone ? "completed" : "missed";

        return {
          ...item,
          water_ml: wCur, water_target_ml: targetMl, water_pct: wPct, water_done: wDone,
          workout_type: wd.type || "Entrenamiento", is_rest: isRest, workout_done: gymDone,
          day_completed: dayDone, day_status: status,
        };
      });

      return jsonResponse({
        ok: true,
        current_week: getSpainWeekKey(),
        completed_days_count: completedCount,
        total_days_evaluated: Math.max(1, evaluatedCount),
        streak_badge: `${completedCount}/${Math.max(1, evaluatedCount)} días`,
        days,
      });
    }

    if (pathname === "/api/coach/history" && method === "GET") {
      return jsonResponse({ ok: true, messages: readDB("coach_chat", []) });
    }

    if (pathname === "/api/coach/history" && method === "DELETE") {
      writeDB("coach_chat", []);
      return jsonResponse({ ok: true, messages: [] });
    }

    if (pathname === "/api/coach/chat" && method === "POST") {
      const chat = readDB("coach_chat", []);
      const ts = `${getSpainTodayStr()} ${getSpainParts().timeStr}`;
      chat.push({ sender: "user", text: body.message || "", timestamp: ts });

      const profile = readDB("profile", {});
      const pantry = readDB("pantry", []);
      let reply = "";
      let source = "local";

      if (apiKey) {
        const prompt = `Eres "Coach IA NutriFit", nutricionista y entrenador práctico.
Perfil: ${profile.weight || 80}kg, objetivo ${profile.goal_label || "Pérdida de Grasa"}, ~${profile.target_calories || 1900} kcal, ~${profile.macros?.protein_g || 160}g proteína.
Despensa: ${pantry.join(", ") || "sin registrar"}.
Responde de forma clara, concisa y práctica (máx. 2-3 párrafos cortos).\n\nPregunta:\n${body.message || ""}`;
        const ai = await callGeminiDirect({ apiKey, prompt, jsonMode: false, temperature: 0.4 });
        if (ai?.text) {
          reply = ai.text;
          source = "gemini";
        }
      }

      if (!reply) {
        reply = "Para avanzar sin complicarte, mantén tus 3 comidas sencillas ricas en proteína (huevos, pollo, atún, queso batido 0%) y los 5 días de entrenamiento (3 fuerza + 2 cardio).\n\nAñade tu API Key gratuita de Google AI Studio en Perfil para activar respuestas personalizadas con Gemini Flash.";
      }

      chat.push({ sender: "coach", text: reply, timestamp: ts });
      writeDB("coach_chat", chat.slice(-100));
      return jsonResponse({ ok: true, reply, source });
    }

    if (pathname === "/api/reset-all" && method === "POST") {
      ["profile", "meal_plan", "workouts", "daily_logs", "pantry", "shopping_checked", "coach_chat"].forEach((k) =>
        localStorage.removeItem(DB_PREFIX + k)
      );
      if (body && body.keep_gemini_key === false) {
        localStorage.removeItem(BYOK_KEY);
      }
      return jsonResponse({ ok: true, message: "Todos tus datos locales han sido reseteados." });
    }

    return jsonResponse({ ok: false, error: `Endpoint no soportado en modo estático: ${pathname}` }, 404);
  }

  // --- INTERCEPTOR DE FETCH ---
  const nativeFetch = window.fetch.bind(window);
  window.fetch = async function (input, init) {
    const urlStr = typeof input === "string" ? input : input && input.url ? input.url : "";
    let parsedUrl;
    try {
      parsedUrl = new URL(urlStr, window.location.href);
    } catch (_) {
      return nativeFetch(input, init);
    }

    if (parsedUrl.origin === window.location.origin && parsedUrl.pathname.startsWith("/api/")) {
      const method = ((init && init.method) || (typeof input !== "string" && input?.method) || "GET").toUpperCase();
      let body = {};
      if (init && typeof init.body === "string") {
        try {
          body = JSON.parse(init.body);
        } catch (_) {}
      }
      const headers = (init && init.headers) || (typeof input !== "string" && input?.headers) || {};
      return handleStaticApi(parsedUrl.pathname, method, body, headers);
    }

    return nativeFetch(input, init);
  };

  console.info("[NutriFit AI] Modo 100% navegador activo (GitHub Pages / BYOK).");
})();
