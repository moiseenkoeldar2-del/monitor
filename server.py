
import os
import re
import asyncio
import aiohttp
from datetime import datetime, timedelta
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from telethon import TelegramClient, events
import uvicorn

# ================= НАСТРОЙКИ =================
API_ID = 12345678                        # Впишите ваш API_ID с my.telegram.org
API_HASH = "ваш_api_hash_здесь"          # Впишите ваш API_HASH с my.telegram.org

# Каналы для мониторинга (до 4 штук)
CHANNEL_1 = "povitryanatrivogaaa"
CHANNEL_2 = "ny_i_dnipro"
CHANNEL_3 = ""
CHANNEL_4 = ""
# =============================================

CHANNELS = [ch.lstrip("@").strip() for ch in (CHANNEL_1, CHANNEL_2, CHANNEL_3, CHANNEL_4) if str(ch).strip()][:4]

CITIES = {
    # Днепропетровская область
    "дніпро": (48.4647, 35.0462), "днепр": (48.4647, 35.0462),
    "кам'янське": (48.5113, 34.6021), "каменское": (48.5113, 34.6021),
    "павлоград": (48.5343, 35.8710),
    "кривий ріг": (47.9105, 33.3918), "кривой рог": (47.9105, 33.3918),
    "нікополь": (47.5718, 34.3964), "никополь": (47.5718, 34.3964),
    "самар": (48.6366, 35.2286), "новомосковськ": (48.6366, 35.2286), "новомосковск": (48.6366, 35.2286),
    "синельникове": (48.3204, 35.5121), "синельниково": (48.3204, 35.5121),
    "марганець": (47.6448, 34.6042), "марганец": (47.6448, 34.6042),
    "покров": (47.6533, 34.0842),
    "жовті води": (48.3475, 33.5025), "желтые воды": (48.3475, 33.5025),
    "тернівка": (48.5236, 36.0772), "терновка": (48.5236, 36.0772),
    "першотравенськ": (48.3489, 36.4019), "шахтарське": (48.3489, 36.4019),
    "апостолове": (47.6586, 33.7192), "апостолово": (47.6586, 33.7192),
    "п'ятихатки": (48.4144, 33.7028), "пятихатки": (48.4144, 33.7028),
    "верхньодніпровськ": (48.6433, 34.3408), "верхнеднепровск": (48.6433, 34.3408),
    "царичанка": (48.9403, 34.4828),
    "петриківка": (48.7272, 34.6317), "петриковка": (48.7272, 34.6317),
    "магдалинівка": (48.9189, 34.9186), "магдалиновка": (48.9189, 34.9186),
    "солоне": (48.2044, 34.8722), "соленое": (48.2044, 34.8722),
    "васильківка": (48.2047, 36.0383), "васильковка": (48.2047, 36.0383),
    "межова": (48.2547, 36.7347), "межевая": (48.2547, 36.7347),
    "покровське": (47.9831, 36.2356), "покровское": (47.9831, 36.2356),

    # Другие регионы
    "харків": (49.9935, 36.2304), "харьков": (49.9935, 36.2304),
    "полтав": (49.5883, 34.5514),
    "кременчук": (49.0658, 33.4100), "кременчуг": (49.0658, 33.4100),
    "черкас": (49.4444, 32.0598),
    "запоріжжя": (47.8388, 35.1396), "запорожье": (47.8388, 35.1396),
    "мелітополь": (46.8489, 35.3653), "мелитополь": (46.8489, 35.3653),
    "херсон": (46.6354, 32.6169),
    "миколаїв": (46.9750, 31.9946), "николаев": (46.9750, 31.9946),
    "одес": (46.4825, 30.7233),
    "вінниц": (49.2331, 28.4682), "винниц": (49.2331, 28.4682),
    "житомир": (50.2547, 28.6587),
    "київ": (50.4501, 30.5234), "киев": (50.4501, 30.5234),
    "суми": (50.9077, 34.7981), "сум": (50.9077, 34.7981),
    "чернігів": (51.4982, 31.2893), "чернигов": (51.4982, 31.2893),
    "кропивницьк": (48.5079, 32.2623), "кировоград": (48.5079, 32.2623),
}

DIRECTIONS = {
    "північно-схід": 45, "северо-восток": 45, "↗": 45,
    "південно-схід": 135, "юго-восток": 135, "↘": 135,
    "південно-захід": 225, "юго-запад": 225, "↙": 225,
    "північно-захід": 315, "северо-запад": 315, "↖": 315,
    "північ": 0, "север": 0, "⬆": 0, "↑": 0,
    "схід": 90, "восток": 90, "➡": 90, "→": 90,
    "південь": 180, "юг": 180, "⬇": 180, "↓": 180,
    "захід": 270, "запад": 270, "⬅": 270, "←": 270,
}

IGNORE_WORDS = ["звіт", "отчет", "збито", "сбито", "підсумки", "итоги", "реклама", "відбій", "отбой"]

app = FastAPI()
tg_user_client = TelegramClient("monitor_session", API_ID, API_HASH)

active_targets = []
alerts_cache = []


def parse_message(text: str):
    text_lower = text.lower()

    if any(w in text_lower for w in IGNORE_WORDS):
        return None

    target_type = None
    if "герань-4" in text_lower or "реактивн" in text_lower:
        target_type = "geran4"
    elif "герань-3" in text_lower:
        target_type = "geran3"
    elif "су-34" in text_lower or "су34" in text_lower or "каб" in text_lower:
        target_type = "su34"
    elif any(w in text_lower for w in ["шахед", "герань", "бпла", "мопед", "дрон"]):
        target_type = "geran2"

    if not target_type:
        return None

    found_coords = None
    for city, coords in CITIES.items():
        if city in text_lower:
            found_coords = coords
            break

    if not found_coords:
        return None

    angle = 315
    for dir_key, deg in DIRECTIONS.items():
        if dir_key in text_lower:
            angle = deg
            break

    count_match = re.search(r"(\d+)\s*(?:х|x|шт|бпла|шахед|дрон)", text_lower)
    count = int(count_match.group(1)) if count_match else 1

    return {
        "id": f"{datetime.now().timestamp()}",
        "type": target_type,
        "lat": found_coords[0],
        "lon": found_coords[1],
        "angle": angle,
        "count": count,
        "timestamp": datetime.now()
    }


@tg_user_client.on(events.NewMessage(chats=CHANNELS))
async def channel_handler(event):
    if event.raw_text:
        parsed = parse_message(event.raw_text)
        if parsed:
            active_targets.append(parsed)


async def fetch_alerts_loop():
    global alerts_cache
    url = "https://ubilling.net.ua/aerialalerts/"
    while True:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=10) as resp:
                    if resp.status == 200:
                        data = await resp.json(content_type=None)
                        states = data.get("states", {})
                        active = []
                        for region_name, info in states.items():
                            if info.get("alertnow"):
                                clean = region_name.lower().replace("область", "").replace("м.", "").strip()
                                active.append(clean)
                        alerts_cache = active
        except Exception as e:
            print(f"Ошибка загрузки тревог: {e}")
        await asyncio.sleep(15)


@app.on_event("startup")
async def on_startup():
    await tg_user_client.start()
    print(f"Сервер запущен. Отслеживаются каналы: {CHANNELS}")
    asyncio.create_task(tg_user_client.run_until_disconnected())
    asyncio.create_task(fetch_alerts_loop())


@app.get("/", response_class=HTMLResponse)
async def get_map():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()


@app.get("/api/targets")
async def get_targets():
    cutoff = datetime.now() - timedelta(minutes=25)
    global active_targets
    active_targets = [t for t in active_targets if t["timestamp"] > cutoff]
    return [{k: v for k, v in t.items() if k != "timestamp"} for t in active_targets]


@app.get("/api/alerts")
async def get_alerts():
    return alerts_cache


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
