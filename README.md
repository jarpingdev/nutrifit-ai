# 🥑 NutriFit AI

[![CI](https://github.com/jarpingdev/nutrifit-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/jarpingdev/nutrifit-ai/actions/workflows/ci.yml)
[![GitHub Pages](https://img.shields.io/badge/demo-abrir%20app%20en%20vivo-10b981)](https://jarpingdev.github.io/nutrifit-ai/)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-PWA-10b981)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

👉 **Ábrela directamente sin instalar nada:** **https://jarpingdev.github.io/nutrifit-ai/**

**NutriFit AI** es una aplicación web progresiva (**PWA**) ligera y minimalista que funciona **100% en tu navegador (GitHub Pages)** o en **self-hosted (Python + FastAPI / Docker)** con soporte opcional de **Google Gemini Flash (BYOK)** para organizar tu alimentación semanal de supermercado, menús de trabajo, despensa, lista de la compra, rutina de gimnasio de 5 días, hidratación y control de peso.

Funciona **al instante sin API key** (con datos privados guardados en tu propio dispositivo) y desbloquea análisis por foto y Coach IA cuando cada usuario introduce su propia clave gratuita de Google Gemini.

<p align="center">
  <img src="docs/preview.png" alt="Vista previa de NutriFit AI" width="520" />
</p>

---

## ✨ Qué puedes hacer con NutriFit AI

| Módulo | Qué ofrece |
| :--- | :--- |
| **☀️ Hoy** | Resumen diario compacto (`kcal` y proteína), estación de hidratación rápida (`+250 ml`, `+500 ml`, `+1 L`), menú del día con **checks interactivos** (`0/3` → `3/3`) y estado del entrenamiento. |
| **🥑 Menú Semanal** | Plan de **3 comidas al día**: desayunos y cenas sencillos de supermercado, almuerzos laborales con **escáner de carta del restaurante** (texto o foto) y almuerzos caseros de fin de semana. Si el menú del trabajo repite proteína con la cena, la cena se adapta automáticamente. |
| **🥫 Despensa y Compra** | Escanea tu nevera/despensa con foto o texto, adapta el menú a lo que ya tienes en casa y genera la lista de la compra por pasillos (excluyendo los almuerzos laborales). |
| **🏷️ Escáner de Etiquetas** | Haz una foto o pega los datos nutricionales de un producto del supermercado para saber si es **APTO** o **NO APTO** para tu objetivo. |
| **🏋️ Gimnasio (5 Días)** | Rutina equilibrada (**3 días de musculación + 2 de cardio moderado**) con descansos, consejos técnicos y reset semanal automático cada lunes (`Europe/Madrid`). |
| **⚖️ Báscula y Racha** | Cálculo metabólico Mifflin-St Jeor (BMR, TDEE, macros), historial de pesajes y mini-racha semanal (`L–D`) de hidratación y entrenamiento. |
| **🤖 Coach IA** | Chat con contexto de tu perfil, objetivos y despensa para resolver dudas sobre comidas, sustituciones y ejercicios. |

---

## 🚀 Cómo usarla (Guía rápida)

### Opción 1: Ejecución local (macOS / Linux)

Requisitos: **Python 3.11 o superior**.

```bash
git clone https://github.com/jarpingdev/nutrifit-ai.git
cd nutrifit-ai
./nutrifit
```

El script crea `.venv`, instala las dependencias y arranca la aplicación en:
- 👉 **http://localhost:8501**

En **Windows (PowerShell)**:

```powershell
git clone https://github.com/jarpingdev/nutrifit-ai.git
cd nutrifit-ai
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn server:app --host 0.0.0.0 --port 8501
```

### Opción 2: Con Docker Compose (Recomendado para VPS / servidor)

```bash
git clone https://github.com/jarpingdev/nutrifit-ai.git
cd nutrifit-ai
cp .env.example .env
docker compose up -d --build
```

La app queda operativa en `http://localhost:8501` con persistencia en `./data` y `./config`, usuario no-root y healthcheck en `/api/health`.

---

## 🔑 Cómo activar la IA con tu propia clave (BYOK — Gratis)

NutriFit AI usa el modelo **BYOK (*Bring Your Own Key*)**: **cada usuario usa su propia API key gratuita** de Google Gemini. Nunca se expone la clave del propietario del proyecto ni se comparte entre usuarios.

### Pasos para cualquier usuario:
1. Entra en [Google AI Studio — API Keys](https://aistudio.google.com/apikey) y pulsa **Create API key** (gratis).
2. Abre NutriFit AI y pulsa el icono de **Perfil** (arriba a la derecha).
3. Pega tu clave en **API Key de Google Gemini (BYOK)** y guarda.
   - La clave se guarda **únicamente en tu navegador** (`localStorage`) y se envía por cabecera HTTP `X-Gemini-Api-Key` en cada petición.
   - Puedes borrarla de tu navegador en cualquier momento con el botón **Borrar**.

### Para despliegues compartidos o públicos (amigos / demo)
Si despliegas NutriFit AI en un servidor para varias personas, activa el modo estricto en `.env`:

```env
BYOK_ONLY=true
GEMINI_API_KEY=
MAX_IMAGE_BYTES=5242880
```

Con `BYOK_ONLY=true`, el servidor **nunca** lee ni escribe ninguna API key global en disco ni en variables de entorno: solo acepta la clave temporal enviada por cada usuario en su cabecera `X-Gemini-Api-Key`.

---

## 📱 Instalarla como App en iPhone y Android (PWA)

1. Abre la URL de tu instancia en el navegador del móvil (en tu red WiFi local `http://<IP-DE-TU-EQUIPO>:8501` o mediante VPN privada como Tailscale).
2. **En iPhone (Safari):** pulsa el botón **Compartir** → **Añadir a pantalla de inicio**.
3. **En Android (Chrome):** pulsa el menú `⋮` → **Instalar aplicación**.

---

## 🔄 Sincronización opcional con servidor remoto

Si utilizas la app en tu ordenador y también en un servidor remoto con Docker, puedes sincronizar código y datos con `sync.py`:

```bash
cp config/oracle_config.example.json config/oracle_config.json
# Edita config/oracle_config.json con tu host, usuario y clave SSH
./nutrifit status
./nutrifit sync
```

> `config/oracle_config.json`, `config/config.json` y `data/*.json` están en `.gitignore` para no subir nunca datos personales ni credenciales.

---

## 🧪 Tests y desarrollo

```bash
pip install -r requirements-dev.txt
pytest -v
```

### Estructura del proyecto

```text
nutrifit-ai/
├── server.py                      # API FastAPI, middleware BYOK y servidor PWA
├── core/
│   ├── ai_planner.py              # Plan semanal, despensa, etiquetas y Coach IA
│   ├── calculator.py              # Cálculo metabólico (Mifflin-St Jeor) y macros
│   ├── database.py                # Persistencia atómica en JSON + ContextVar BYOK
│   ├── timezone_utils.py          # Utilidades horarias Europe/Madrid
│   └── workout_planner.py         # Rutina semanal de 5 días y registro de series
├── templates/index.html           # Interfaz SPA / PWA minimalista
├── static/                        # Manifest, Service Worker e iconos PWA
├── docs/preview.png               # Captura de pantalla de la interfaz
├── tests/test_app.py              # Suite de tests automatizados con pytest
├── Dockerfile                     # Imagen Python 3.12 slim no-root con healthcheck
├── docker-compose.yml             # Despliegue listo con persistencia y variables BYOK
├── .env.example                   # Plantilla de variables de entorno
├── nutrifit                       # Script CLI local
└── sync.py                        # Sincronización opcional SSH/rsync
```

---

## 🔒 Nota de privacidad y seguridad

- NutriFit AI está pensada para uso **personal** (local / LAN / Tailscale) o para **compartir con conocidos** en modo `BYOK_ONLY=true`.
- Si la expones a Internet, colócala detrás de un reverse proxy con HTTPS y autenticación si no deseas que cualquiera acceda a tus datos locales.

## 📄 Licencia

Distribuido bajo licencia [MIT](LICENSE).
