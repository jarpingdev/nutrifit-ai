# 🥑 NutriFit AI

Aplicación web progresiva (PWA) ligera en **Python + FastAPI** con soporte opcional de **Google Gemini Flash** para gestionar alimentación sencilla de supermercado, menús de trabajo, despensa, lista de la compra, rutina de gimnasio de 5 días, hidratación y seguimiento de peso.

Funciona **100% offline/local** con catálogo propio de recetas y heurísticas inteligentes, y desbloquea análisis por foto (menús, despensa y etiquetas nutricionales) y Coach IA al añadir una API key de Google Gemini.

---

## ✨ Funcionalidades

- **Plan semanal de 3 comidas al día**:
  - **Desayuno y Cena**: recetas sencillas, rápidas y económicas de supermercado.
  - **Almuerzo de lunes a viernes**: asesor de menú del restaurante/trabajo con análisis por texto o foto y adaptación automática de la cena si repite proteína.
  - **Almuerzo de fin de semana**: recetas caseras generadas con IA o del catálogo interno.
- **Despensa inteligente y lista de la compra**:
  - Escanea tu nevera/despensa con foto o texto y prioriza recetas que aprovechan lo que ya tienes.
  - Lista de la compra agrupada por pasillos (excluye automáticamente los almuerzos laborales) y transferencia en 1 clic a la despensa.
- **Escáner de etiquetas nutricionales**: analiza fotos o textos de etiquetas de supermercado para indicar si un producto es **APTO** o **NO APTO** según tu objetivo.
- **Rutina de gimnasio de 5 días (3 Musculación + 2 Cardio)**: registro de series, repeticiones, pesos y reset semanal automático los lunes (zona horaria `Europe/Madrid`).
- **Hidratación, Báscula y Racha Semanal (L–D)**: seguimiento diario de agua, historial de pesajes y cálculo metabólico Mifflin-St Jeor (BMR, TDEE, macros).
- **Coach IA**: chat persistente adaptado a tu perfil, objetivo y despensa.
- **PWA instalable**: Service Worker + manifest listos para instalar en iPhone, iPad o Android desde tu red local o servidor.

---

## 🚀 Puesta en marcha

### Opción 1: Ejecución local (Python 3.11+)

```bash
git clone https://github.com/jarpingdev/nutrifit-ai.git
cd nutrifit-ai
./nutrifit
```

El script crea automáticamente `.venv`, instala `requirements.txt` y arranca el servidor en:
- `http://localhost:8501`

También puedes arrancarlo manualmente:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn server:app --host 0.0.0.0 --port 8501
```

### Opción 2: Docker Compose

```bash
cp .env.example .env
# (Opcional) Añade GEMINI_API_KEY en .env
docker compose up -d --build
```

La app quedará disponible en `http://localhost:8501` con persistencia en `./data` y `./config` y healthcheck en `/api/health`.

---

## 🔑 Configuración de Google Gemini (BYOK — Bring Your Own Key)

Sin API key, NutriFit AI funciona inmediatamente usando su catálogo de recetas y evaluadores locales.

Para activar **Gemini Flash** (escáner de fotos de menús, despensa, etiquetas y Coach IA) sin exponer nunca la clave del propietario:
1. Cada usuario obtiene su propia clave gratuita en [Google AI Studio](https://aistudio.google.com/apikey).
2. En la interfaz web, abre **Perfil → API Key de Google Gemini (BYOK)** y pégala.
   - La clave se guarda **únicamente en el navegador del usuario** (`localStorage`) y se envía por cabecera HTTP `X-Gemini-Api-Key` en cada petición.
   - Nunca se escribe en el servidor ni se comparte con otros usuarios.
3. **Despliegue compartido / público**: define `BYOK_ONLY=true` en `.env` o Docker Compose para garantizar que el servidor **nunca** use ni almacene ninguna clave global en disco o variables de entorno.
4. *(Opcional en self-hosted personal)*: también puedes definir `GEMINI_API_KEY=tu_clave` en `.env` si `BYOK_ONLY=false`.

---

## 🔄 Sincronización opcional con servidor remoto

Si despliegas NutriFit AI en un VPS (por ejemplo con Docker + Tailscale), puedes sincronizar código y datos con `sync.py`:

```bash
cp config/oracle_config.example.json config/oracle_config.json
# Edita config/oracle_config.json con tu host, usuario y clave SSH
./nutrifit status
./nutrifit sync
```

`config/oracle_config.json`, `config/config.json` y `data/*.json` están ignorados por Git para proteger tus datos personales y credenciales.

---

## 🧪 Tests

```bash
pip install -r requirements-dev.txt
pytest -v
```

---

## 📁 Estructura del proyecto

```text
nutrifit_ai/
├── server.py                  # API FastAPI y servidor de archivos PWA
├── core/
│   ├── ai_planner.py          # Planificador de comidas, despensa, etiquetas y Coach IA
│   ├── calculator.py          # Cálculo metabólico (Mifflin-St Jeor) y macros
│   ├── database.py            # Persistencia atómica en JSON con bloqueo de hilos
│   ├── timezone_utils.py      # Utilidades horarias Europe/Madrid
│   └── workout_planner.py     # Rutina semanal de 5 días y registro de series
├── templates/index.html       # Interfaz SPA / PWA
├── static/                    # Manifest, Service Worker e iconos PWA
├── tests/                     # Suite de tests con pytest
├── Dockerfile
├── docker-compose.yml
├── nutrifit                   # Script CLI de arranque y sincronización
└── sync.py                    # Utilidad opcional de sincronización SSH/rsync
```

> **Nota de seguridad**: NutriFit AI está diseñada para uso personal en entorno local, red doméstica o VPN privada (como Tailscale). No expongas el puerto `8501` directamente a Internet sin añadir autenticación delante (reverse proxy con auth o túnel privado).

## 📄 Licencia

Distribuido bajo licencia [MIT](LICENSE).
