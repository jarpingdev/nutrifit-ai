"""
Timezone utilities for NutriFit AI.
Authoritative timezone is Spanish mainland time (Europe/Madrid).
Handles midnight transitions, day IDs (day_1=Lunes .. day_7=Domingo),
and date formatting.
"""
from datetime import datetime, time, timedelta
from typing import List, Dict, Any
try:
    from zoneinfo import ZoneInfo
    SPAIN_TZ = ZoneInfo("Europe/Madrid")
except Exception:
    import pytz
    SPAIN_TZ = pytz.timezone("Europe/Madrid")


def get_spain_now() -> datetime:
    """Returns the current datetime in Spain mainland timezone (Europe/Madrid)."""
    return datetime.now(SPAIN_TZ)


def get_spain_today_str() -> str:
    """Returns today's date formatted as YYYY-MM-DD in Spain timezone."""
    return get_spain_now().strftime("%Y-%m-%d")


def get_spain_time_str() -> str:
    """Returns current time formatted as HH:MM:SS in Spain timezone."""
    return get_spain_now().strftime("%H:%M:%S")


def get_spain_day_id() -> str:
    """
    Returns day_1 for Monday (Lunes) through day_7 for Sunday (Domingo)
    according to current date in Spain.
    """
    weekday = get_spain_now().weekday()  # 0 is Monday, 6 is Sunday
    return f"day_{weekday + 1}"


def get_spain_day_name() -> str:
    """Returns the Spanish name of the current day."""
    names = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    return names[get_spain_now().weekday()]


def get_spain_formatted_date() -> str:
    """Returns a readable formatted date like 'Lunes, 28 de septiembre'."""
    now = get_spain_now()
    day_names = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    month_names = [
        "enero", "febrero", "marzo", "abril", "mayo", "junio",
        "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"
    ]
    return f"{day_names[now.weekday()]}, {now.day} de {month_names[now.month - 1]}"


def get_seconds_until_spain_midnight() -> int:
    """Calculates remaining seconds until the next 00:00:00 midnight in Spain."""
    now = get_spain_now()
    tomorrow = now.date() + timedelta(days=1)
    midnight = datetime.combine(tomorrow, time(0, 0, 0), tzinfo=SPAIN_TZ)
    diff = int((midnight - now).total_seconds())
    return max(1, diff)


def get_spain_week_key() -> str:
    """Returns current ISO year and week number in Spain, e.g. '2026-W39'."""
    now = get_spain_now()
    year, week, _ = now.isocalendar()
    return f"{year}-W{week:02d}"


def get_spain_week_days() -> List[Dict[str, Any]]:
    """
    Returns the 7 days of the current week (Monday to Sunday) in Spain:
    Day IDs day_1 through day_7, with dates and relative flags.
    """
    now = get_spain_now()
    today_date = now.date()
    monday = today_date - timedelta(days=now.weekday())
    day_letters = ["L", "M", "X", "J", "V", "S", "D"]
    day_names = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]

    days = []
    for i in range(7):
        d = monday + timedelta(days=i)
        d_str = d.strftime("%Y-%m-%d")
        days.append({
            "day_id": f"day_{i + 1}",
            "day_name": day_names[i],
            "day_letter": day_letters[i],
            "date": d_str,
            "is_today": (d == today_date),
            "is_past": (d < today_date),
            "is_future": (d > today_date),
            "weekday_index": i
        })
    return days
