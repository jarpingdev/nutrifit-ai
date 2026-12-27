#!/usr/bin/env python3
"""
Módulo de Sincronización Inteligente para NutriFit AI.
Permite sincronizar código y datos de seguimiento entre tu equipo local y un servidor remoto vía SSH/rsync.
Configura las credenciales en `config/oracle_config.json` (ver `config/oracle_config.example.json`)
o mediante variables de entorno `NUTRIFIT_REMOTE_*`.
"""

import argparse
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).parent.resolve()
DATA_DIR = BASE_DIR / "data"
CONFIG_FILE = BASE_DIR / "config" / "oracle_config.json"

DEFAULT_CONFIG = {
    "host": os.environ.get("NUTRIFIT_REMOTE_HOST", ""),
    "user": os.environ.get("NUTRIFIT_REMOTE_USER", "ubuntu"),
    "port": int(os.environ.get("NUTRIFIT_REMOTE_PORT", "22")),
    "key_path": os.environ.get("NUTRIFIT_SSH_KEY", "~/.ssh/id_ed25519"),
    "remote_path": os.environ.get("NUTRIFIT_REMOTE_PATH", "/home/ubuntu/nutrifit_ai/")
}


def load_remote_config():
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                file_cfg = json.load(f)
                cfg.update({k: v for k, v in file_cfg.items() if v not in (None, "")})
        except Exception as e:
            print(f"⚠️ No se pudo leer {CONFIG_FILE}: {e}")
    return cfg


def validate_config(cfg):
    if not cfg.get("host"):
        print(
            "❌ No hay servidor remoto configurado.\n"
            "   Copia `config/oracle_config.example.json` a `config/oracle_config.json` "
            "o define `NUTRIFIT_REMOTE_HOST`."
        )
        return False
    return True


def _ssh_base_args(cfg, timeout=5):
    key_path = os.path.expanduser(cfg.get("key_path", "~/.ssh/id_ed25519"))
    return [
        "ssh",
        "-i", key_path,
        "-p", str(cfg.get("port", 22)),
        "-o", "StrictHostKeyChecking=accept-new",
        "-o", f"ConnectTimeout={timeout}",
    ]


def get_ssh_cmd(cfg):
    return " ".join(shlex.quote(arg) for arg in _ssh_base_args(cfg, timeout=5))


def check_connection(quiet=False):
    """Comprueba si el servidor es accesible vía SSH."""
    cfg = load_remote_config()
    if not validate_config(cfg):
        return False
    cmd = _ssh_base_args(cfg, timeout=4) + [f"{cfg['user']}@{cfg['host']}", "echo OK"]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=6)
        if res.returncode == 0 and "OK" in res.stdout:
            if not quiet:
                print(f"✅ Conexión establecida con el servidor remoto ({cfg['host']}).")
            return True
    except Exception as e:
        if not quiet:
            print(f"❌ Error conectando con el servidor: {e}")
    return False


def push_code(quiet=False):
    """Sube el código, plantillas y estáticos al servidor sin sobreescribir data/ ni config/."""
    cfg = load_remote_config()
    if not validate_config(cfg):
        return False
    ssh_cmd = get_ssh_cmd(cfg)
    remote_target = f"{cfg['user']}@{cfg['host']}:{cfg['remote_path']}"

    if not quiet:
        print(f"📤 Sincronizando código hacia {cfg['host']}...")

    rsync_cmd = [
        "rsync", "-avz", "--delete",
        "--exclude", ".git/",
        "--exclude", ".venv/",
        "--exclude", "__pycache__/",
        "--exclude", "*.pyc",
        "--exclude", ".DS_Store",
        "--exclude", ".stfolder/",
        "--exclude", ".stignore",
        "--exclude", "data/",
        "--exclude", "config/config.json",
        "--exclude", "config/oracle_config.json",
        "-e", ssh_cmd,
        f"{BASE_DIR}/",
        remote_target
    ]

    try:
        res = subprocess.run(rsync_cmd, capture_output=True, text=True, timeout=30)
        if res.returncode == 0:
            if not quiet:
                print("✨ ¡Código sincronizado con éxito!")
            return True
        if not quiet:
            print(f"⚠️ Error en rsync: {res.stderr}")
    except Exception as e:
        if not quiet:
            print(f"⚠️ Error de sincronización: {e}")
    return False


def push_data(quiet=False):
    """Sube únicamente la carpeta data/ (registros, menús, perfil) al servidor."""
    cfg = load_remote_config()
    if not validate_config(cfg):
        return False
    ssh_cmd = get_ssh_cmd(cfg)
    remote_target = f"{cfg['user']}@{cfg['host']}:{cfg['remote_path']}data/"

    if not quiet:
        print(f"📤 Subiendo datos locales hacia {cfg['host']}...")

    rsync_cmd = [
        "rsync", "-avz",
        "-e", ssh_cmd,
        f"{DATA_DIR}/",
        remote_target
    ]

    try:
        res = subprocess.run(rsync_cmd, capture_output=True, text=True, timeout=15)
        if res.returncode == 0:
            if not quiet:
                print("✨ ¡Datos locales subidos al servidor!")
            return True
    except Exception as e:
        if not quiet:
            print(f"⚠️ Error al subir datos: {e}")
    return False


def pull_data(quiet=False):
    """Descarga los datos de seguimiento del servidor al equipo local."""
    cfg = load_remote_config()
    if not validate_config(cfg):
        return False
    ssh_cmd = get_ssh_cmd(cfg)
    remote_source = f"{cfg['user']}@{cfg['host']}:{cfg['remote_path']}data/"

    if not quiet:
        print(f"📥 Descargando datos desde el servidor ({cfg['host']})...")

    rsync_cmd = [
        "rsync", "-avz",
        "-e", ssh_cmd,
        remote_source,
        f"{DATA_DIR}/"
    ]

    try:
        res = subprocess.run(rsync_cmd, capture_output=True, text=True, timeout=15)
        if res.returncode == 0:
            if not quiet:
                print("✨ ¡Datos descargados e integrados en tu equipo!")
            return True
    except Exception as e:
        if not quiet:
            print(f"⚠️ Error al descargar datos: {e}")
    return False


def remote_status(quiet=False):
    """Comprueba el estado del contenedor Docker y del servicio en el servidor."""
    cfg = load_remote_config()
    if not validate_config(cfg):
        return False

    remote_script = (
        "docker ps --filter 'name=nutrifit-web' --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}' && "
        "curl -s -o /dev/null -w 'HTTP Status: %{http_code}\n' http://127.0.0.1:8501/api/health || echo 'No responde'"
    )
    cmd = _ssh_base_args(cfg, timeout=5) + [f"{cfg['user']}@{cfg['host']}", remote_script]

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        if not quiet:
            print("📊 Estado del servicio remoto:")
            print(res.stdout)
        return res.returncode == 0
    except Exception as e:
        if not quiet:
            print(f"⚠️ Error obteniendo estado: {e}")
        return False


def remote_restart(quiet=False):
    """Reinicia el contenedor de NutriFit AI en el servidor."""
    cfg = load_remote_config()
    if not validate_config(cfg):
        return False

    quoted_path = shlex.quote(cfg["remote_path"])
    remote_cmd = (
        f"cd {quoted_path} && "
        "(docker restart nutrifit-web || docker compose restart || echo 'Error reiniciando')"
    )
    cmd = _ssh_base_args(cfg, timeout=5) + [f"{cfg['user']}@{cfg['host']}", remote_cmd]

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        if not quiet:
            print(res.stdout)
        return res.returncode == 0
    except Exception as e:
        if not quiet:
            print(f"⚠️ Error reiniciando servicio remoto: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Sincronizador NutriFit AI (Local <-> Remoto)")
    parser.add_argument(
        "action",
        choices=["push", "pull", "push-code", "status", "restart", "all"],
        nargs="?",
        default="all",
        help="Acción: push (datos), pull (datos), push-code (código), status, restart, all (código + datos)"
    )
    args = parser.parse_args()

    if not check_connection():
        sys.exit(1)

    if args.action == "push":
        push_data()
    elif args.action == "pull":
        pull_data()
    elif args.action == "push-code":
        push_code()
    elif args.action == "status":
        remote_status()
    elif args.action == "restart":
        remote_restart()
    elif args.action == "all":
        push_code()
        push_data()
        remote_status()


if __name__ == "__main__":
    main()
