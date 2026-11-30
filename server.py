import os
import re
import json
import random
import math
import asyncio
import aiohttp
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from bs4 import BeautifulSoup
import uvicorn

# ================= НАСТРОЙКИ =================
# Источник живых координат целей (Vartova Map Radar / Фламинго)
RADAR_URL = "https://www.vartovamapradar.duckdns.org"

# Дополнительные Telegram-каналы (до 4 штук)
CHANNEL_1 = "povitryanatrivogaaa"
CHANNEL_2 = "ny_i_dnipro"
CHANNEL_3 = ""
CHANNEL_4 = ""

# Время жизни меток на карте (в минутах)
TTL_FAST_MINUTES = 5     # Искандер-М, КАБ
TTL_NORMAL_MINUTES = 10  # Герань-2/3/4, Су-34, ФПВ
# =============================================

CHANNELS = [ch.lstrip("@").strip() for ch in (CHANNEL_1, CHANNEL_2, CHANNEL_3, CHANNEL_4) if str(ch).strip()][:4]

# Словарь соответствия украинских, русских и английских названий областей для GeoJSON
REGION_MAP = {
    "вінницьк": "vinnytsia", "винницк": "vinnytsia", "vinnytsia": "vinnytsia",
    "волинськ": "volyn", "волынск": "volyn", "volyn": "volyn",
    "дніпропетровськ": "dnipropetrovsk", "днепропетровск": "dnipropetrovsk", "dnipropetrovsk": "dnipropetrovsk",
    "донецьк": "donetsk", "донецк": "donetsk", "donetsk": "donetsk",
    "житомирськ": "zhytomyr", "житомирск": "zhytomyr", "zhytomyr": "zhytomyr",
    "закарпатськ": "zakarpattia", "закарпатск": "zakarpattia", "zakarpattia": "zakarpattia",
    "запорізьк": "zaporizhzhia", "запорожск": "zaporizhzhia", "zaporizhzhia": "zaporizhzhia", "zaporizhia": "zaporizhzhia",
    "івано-франківськ": "ivano-frankivsk", "ивано-франковск": "ivano-frankivsk", "ivano-frankivsk": "ivano-frankivsk",
    "київськ": "kyiv", "киевск": "kyiv", "kyiv": "kyiv", "kiev": "kyiv",
    "кіровоградськ": "kirovohrad", "кировоградск": "kirovohrad", "kirovohrad": "kirovohrad",
    "луганськ": "luhansk", "луганск": "luhansk", "luhansk": "luhansk",
    "львівськ": "lviv", "львовск": "lviv", "lviv": "lviv",
    "миколаївськ": "mykolaiv", "николаевск": "mykolaiv", "mykolaiv": "mykolaiv",
    "одеськ": "odesa", "одесск": "odesa", "odesa": "odesa", "odessa": "odesa",
    "полтавськ": "poltava", "полтавск": "poltava", "poltava": "poltava",
    "рівненськ": "rivne", "ровенск": "rivne", "rivne": "rivne",
    "сумськ": "sumy", "сумск": "sumy", "sumy": "sumy",
    "тернопільськ": "ternopil", "тернопольск": "ternopil", "ternopil": "ternopil",
    "харківськ": "kharkiv", "харьковск": "kharkiv", "kharkiv": "kharkiv",
    "херсонськ": "kherson", "херсонск": "kherson", "kherson": "kherson",
    "хмельницьк": "khmelnytskyi", "хмельницк": "khmelnytskyi", "khmelnytskyi": "khmelnytskyi",
    "черкаськ": "cherkasy", "черкасск": "cherkasy", "cherkasy": "cherkasy",
    "чернівецьк": "chernivtsi", "черновицк": "chernivtsi", "chernivtsi": "chernivtsi",
    "чернігівськ": "chernihiv", "черниговск": "chernihiv", "chernihiv": "chernihiv",
    "крим": "crimea", "крым": "crimea", "crimea": "crimea",
}

CITIES = {
    "дніпро": (48.4647, 35.0462, "dnipropetrovsk"), "днепр": (48.4647, 35.0462, "dnipropetrovsk"),
    "кам'янське": (48.5113, 34.6021, "dnipropetrovsk"), "каменское": (48.5113, 34.6021, "dnipropetrovsk"),
    "павлоград": (48.5343, 35.8710, "dnipropetrovsk"),
    "кривий ріг": (47.9105, 33.3918, "dnipropetrovsk"), "кривой рог": (47.9105, 33.3918, "dnipropetrovsk"),
    "нікополь": (47.5718, 34.3964, "dnipropetrovsk"), "никополь": (47.5718, 34.3964, "dnipropetrovsk"),
    "марганець": (47.6449, 34.6042, "dnipropetrovsk"), "марганец": (47.6449, 34.6042, "dnipropetrovsk"),
    "покров": (47.6533, 34.0842, "dnipropetrovsk"),
    "самар": (48.6344, 35.2286, "dnipropetrovsk"), "новомосковськ": (48.6344, 35.2286, "dnipropetrovsk"),
    "синельникове": (48.3208, 35.5122, "dnipropetrovsk"), "синельниково": (48.3208, 35.5122, "dnipropetrovsk"),
    "підгородне": (48.5750, 35.1097, "dnipropetrovsk"), "подгородное": (48.5750, 35.1097, "dnipropetrovsk"),
    "слобожанське": (48.5333, 35.0750, "dnipropetrovsk"), "ювілейне": (48.5333, 35.0750, "dnipropetrovsk"),
    "харків": (49.9935, 36.2304, "kharkiv"), "харьков": (49.9935, 36.2304, "kharkiv"),
    "куп'янськ": (49.7064, 37.6167, "kharkiv"), "купянск": (49.7064, 37.6167, "kharkiv"),
    "ізюм": (49.2128, 37.2569, "kharkiv"), "изюм": (49.2128, 37.2569, "kharkiv"),
    "чугуїв": (49.8356, 36.6864, "kharkiv"), "чугуев": (49.8356, 36.6864, "kharkiv"),
    "полтава": (49.5883, 34.5514, "poltava"),
    "кременчук": (49.0658, 33.4100, "poltava"), "кременчуг": (49.0658, 33.4100, "poltava"),
    "миргород": (49.9658, 33.6114, "poltava"),
    "черкаси": (49.4444, 32.0598, "cherkasy"), "черкассы": (49.4444, 32.0598, "cherkasy"),
    "умань": (48.7487, 30.2218, "cherkasy"),
    "запоріжжя": (47.8388, 35.1396, "zaporizhzhia"), "запорожье": (47.8388, 35.1396, "zaporizhzhia"),
    "оріхів": (47.5667, 35.7833, "zaporizhzhia"), "орехов": (47.5667, 35.7833, "zaporizhzhia"),
    "гуляйполе": (47.6603, 36.2625, "zaporizhzhia"),
    "херсон": (46.6354, 32.6169, "kherson"),
    "антонівка": (46.6786, 32.7244, "kherson"), "антоновка": (46.6786, 32.7244, "kherson"),
    "берислав": (46.8414, 33.4286, "kherson"),
    "миколаїв": (46.9750, 31.9946, "mykolaiv"), "николаев": (46.9750, 31.9946, "mykolaiv"),
    "очаків": (46.6186, 31.5392, "mykolaiv"), "очаков": (46.6186, 31.5392, "mykolaiv"),
    "одеса": (46.4825, 30.7233, "odesa"), "одесса": (46.4825, 30.7233, "odesa"),
    "чорноморськ": (46.3017, 30.6569, "odesa"), "черноморск": (46.3017, 30.6569, "odesa"),
    "київ": (50.4501, 30.5234, "kyiv"), "киев": (50.4501, 30.5234, "kyiv"),
    "біла церква": (49.7989, 30.1153, "kyiv"), "белая церковь": (49.7989, 30.1153, "kyiv"),
    "суми": (50.9077, 34.7981, "sumy"), "суммы": (50.9077, 34.7981, "sumy"),
    "шостка": (51.8631, 33.4697, "sumy"),
    "конотоп": (51.2403, 33.2025, "sumy"),
    "чернігів": (51.4982, 31.2893, "chernihiv"), "чернигов": (51.4982, 31.2893, "chernihiv"),
    "ніжин": (51.0481, 31.8869, "chernihiv"), "нежин": (51.0481, 31.8869, "chernihiv"),
    "кропивницький": (48.5079, 32.2623, "kirovohrad"), "кропивницкий": (48.5079, 32.2623, "kirovohrad"),
    "вінниця": (49.2331, 28.4682, "vinnytsia"), "винница": (49.2331, 28.4682, "vinnytsia"),
}

DIRECTIONS = {
    'північно-схід': 45, 'северо-восток': 45, '↗': 45,
    'південно-схід': 135, 'юго-восток': 135, '↘': 135,
    'південно-захід': 225, 'юго-запад': 225, '↙': 225,
    'північно-захід': 315, 'северо-запад': 315, '↖': 315,
    'північ': 0, 'север': 0, '⬆': 0,
    'схід': 90, 'восток': 90, '➡': 90,
    'південь': 180, 'юг': 180, '⬇': 180,
    'захід': 270, 'запад': 270, '⬅': 270,
}

STOP_WORDS = [
    "#звіт", "відбій", "отбой", "реклама", "збір", "сбор", "збито", "сбито",
    "подавлено", "всього", "всего", "підсумки", "итоги", "вночі", "ночью",
    "за ніч", "за ночь", "статистика", "дякуємо ппо", "спасибо пво"
]

app = FastAPI()

radar_targets = []
tg_targets = {}
alerts_cache = []
status_info = {
    "status": "starting",
    "radar_source": RADAR_URL,
    "radar_targets_count": 0,
    "tg_targets_count": 0,
    "active_alerts": [],
    "last_check": None,
    "radar_error": None
}


def normalize_region(raw_name: str) -> str:
    low = raw_name.lower()
    for key, en_name in REGION_MAP.items():
        if key in low:
            return en_name
    return ""


def map_radar_type(raw_type: str) -> str:
    t = str(raw_type).lower()
    if any(k in t for k in ["iskander", "іскандер", "искандер", "ballistic", "баліст", "баллист", "kn23", "ракета", "missile"]):
        return "iskander"
    if any(k in t for k in ["kab", "каб", "уаб", "bomb"]):
        return "kab"
    if any(k in t for k in ["fpv", "фпв", "quad", "mavic"]):
        return "fpv"
    if any(k in t for k in ["geran-4", "герань-4", "geran4"]):
        return "geran4"
    if any(k in t for k in ["geran-3", "герань-3", "geran3"]):
        return "geran3"
    if any(k in t for k in ["su-34", "су-34", "su34", "су34", "авіац", "авиац", "plane", "aircraft"]):
        return "su34"
    return "geran2"


def calc_bearing(lat1, lon1, lat2, lon2):
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlon = math.radians(lon2 - lon1)
    y = math.sin(dlon) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlon)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


# --- 1. Прямой опрос API Vartova Map Radar (Фламинго) ---
async def fetch_radar_loop():
    global radar_targets
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Referer": RADAR_URL + "/"
    }
    endpoints = [
        f"{RADAR_URL}/api/targets",
        f"{RADAR_URL}/api/objects",
        f"{RADAR_URL}/api/state",
        f"{RADAR_URL}/targets.json",
        f"{RADAR_URL}/data.json"
    ]

    while True:
        found_any = False
        async with aiohttp.ClientSession(headers=headers) as session:
            for ep in endpoints:
                try:
                    async with session.get(ep, timeout=8, ssl=False) as resp:
                        if resp.status == 200:
                            text = await resp.text()
                            if text.strip().startswith(("{", "[")):
                                data = json.loads(text)
                                items = data if isinstance(data, list) else (
                                    data.get("targets") or data.get("objects") or data.get("items") or []
                                )
                                if isinstance(items, dict):
                                    items = list(items.values())

                                parsed_list = []
                                for idx, item in enumerate(items):
                                    if not isinstance(item, dict):
                                        continue
                                    lat = item.get("lat") or item.get("latitude") or (item.get("coords")[0] if isinstance(item.get("coords"), list) and len(item.get("coords")) >= 2 else None)
                                    lon = item.get("lon") or item.get("lng") or item.get("longitude") or (item.get("coords")[1] if isinstance(item.get("coords"), list) and len(item.get("coords")) >= 2 else None)
                                    if lat is None or lon is None:
                                        continue

                                    raw_t = item.get("type") or item.get("kind") or item.get("name") or item.get("label") or ""
                                    angle = item.get("angle") or item.get("heading") or item.get("course") or item.get("bearing") or 315
                                    count = int(item.get("count") or 1)

                                    parsed_list.append({
                                        "id": f"radar_{item.get('id', idx)}",
                                        "source": "vartovamapradar",
                                        "type": map_radar_type(raw_t),
                                        "lat": float(lat),
                                        "lon": float(lon),
                                        "angle": float(angle),
                                        "count": count
                                    })

                                radar_targets = parsed_list
                                status_info["radar_error"] = None
                                found_any = True
                                break
                except Exception as e:
                    status_info["radar_error"] = str(e)

        if not found_any and not radar_targets:
            status_info["radar_error"] = "Используется резервный парсинг ТГК (прямой JSON-эндпоинт радара закрыт или пуст)"
        await asyncio.sleep(10)


# --- 2. Резервный и дополнительный парсер Telegram-каналов ---
def parse_tg_post(post_id: str, text: str, post_dt: datetime):
    now_utc = datetime.now(timezone.utc)
    age_min = (now_utc - post_dt).total_seconds() / 60.0
    if age_min > TTL_NORMAL_MINUTES or age_min < -2:
        return None

    low = text.lower()
    if any(sw in low for sw in STOP_WORDS):
        return None

    target_type = None
    if any(w in low for w in ['іскандер', 'искандер', 'балістика', 'баллистика', 'кн-23']):
        target_type = 'iskander'
    elif any(w in low for w in ['каб', 'уаб']):
        target_type = 'kab'
    elif any(w in low for w in ['фпв', 'fpv']):
        target_type = 'fpv'
    elif 'герань-4' in low:
        target_type = 'geran4'
    elif 'герань-3' in low:
        target_type = 'geran3'
    elif any(w in low for w in ['су-34', 'су34']):
        target_type = 'su34'
    elif any(w in low for w in ['шахед', 'герань', 'бпла', 'мопед', 'розвід']):
        target_type = 'geran2'

    if not target_type:
        return None

    ttl = TTL_FAST_MINUTES if target_type in ('iskander', 'kab') else TTL_NORMAL_MINUTES
    if age_min > ttl:
        return None

    matched_cities = []
    for city, (lat, lon, reg) in CITIES.items():
        pos = low.find(city)
        if pos != -1:
            matched_cities.append((pos, city, lat, lon, reg))

    if not matched_cities:
        return None

    matched_cities.sort(key=lambda x: x[0])
    _, _, lat, lon, reg = matched_cities[0]

    # Если есть активный список тревог — проверяем, есть ли тревога в области (кроме ФПВ)
    if alerts_cache and target_type != 'fpv' and reg not in alerts_cache:
        return None

    if len(matched_cities) >= 2:
        _, _, lat2, lon2, _ = matched_cities[1]
        angle = calc_bearing(lat, lon, lat2, lon2)
    else:
        angle = 315
        for d_key, deg in DIRECTIONS.items():
            if d_key in low:
                angle = deg
                break

    count_m = re.search(r'(\d+)\s*(?:х|x|шт|бпла|шахед)', low)
    count = int(count_m.group(1)) if count_m else 1

    # Небольшой детерминированный сдвиг, чтобы метки не слипались в 1 точку
    rnd = random.Random(post_id)
    lat_j = lat + rnd.uniform(-0.025, 0.025)
    lon_j = lon + rnd.uniform(-0.035, 0.035)

    return {
        "id": post_id,
        "source": "telegram",
        "type": target_type,
        "lat": round(lat_j, 5),
        "lon": round(lon_j, 5),
        "angle": round(angle, 1),
        "count": count,
        "expires_at": post_dt + timedelta(minutes=ttl)
    }


async def fetch_tg_loop():
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0.0.0 Safari/537.36"}
    while True:
        async with aiohttp.ClientSession(headers=headers) as session:
            for ch in CHANNELS:
                try:
                    async with session.get(f"https://t.me/s/{ch}", timeout=10) as resp:
                        if resp.status == 200:
                            html = await resp.text()
                            soup = BeautifulSoup(html, "html.parser")
                            for msg in soup.select(".tgme_widget_message"):
                                post_id = msg.get("data-post", "")
                                text_el = msg.select_one(".tgme_widget_message_text")
                                time_el = msg.select_one("time[datetime]")
                                if not post_id or not text_el or not time_el:
                                    continue
                                dt_str = time_el.get("datetime")
                                post_dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
                                parsed = parse_tg_post(post_id, text_el.get_text(" ", strip=True), post_dt)
                                if parsed:
                                    tg_targets[post_id] = parsed
                except Exception as e:
                    print(f"Ошибка ТГК {ch}: {e}")

        now_utc = datetime.now(timezone.utc)
        expired = [k for k, v in tg_targets.items() if v["expires_at"] <= now_utc]
        for k in expired:
            del tg_targets[k]

        status_info["last_check"] = now_utc.strftime("%Y-%m-%d %H:%M:%S UTC")
        status_info["status"] = "ok"
        await asyncio.sleep(15)


# --- 3. Синхронизация воздушных тревог (alerts.in.ua + резерв ubilling) ---
async def fetch_alerts_loop():
    global alerts_cache
    headers = {"User-Agent": "Mozilla/5.0"}
    while True:
        active_set = set()
        success = False
        async with aiohttp.ClientSession(headers=headers) as session:
            # Основной источник: alerts.in.ua/llm
            try:
                async with session.get("https://alerts.in.ua/llm", timeout=10) as resp:
                    if resp.status == 200:
                        md_text = await resp.text()
                        for line in md_text.splitlines():
                            low_line = line.lower()
                            if any(w in low_line for w in ["тривога", "тревога", "active", "🔴", "⚠️", "область"]):
                                norm = normalize_region(low_line)
                                if norm:
                                    active_set.add(norm)
                        success = True
            except Exception as e:
                print(f"Ошибка alerts.in.ua: {e}")

            # Резервный источник: ubilling
            if not success:
                try:
                    async with session.get("https://ubilling.net.ua/aerialalerts/", timeout=10) as resp:
                        if resp.status == 200:
                            data = await resp.json(content_type=None)
                            for reg_name, info in data.get("states", {}).items():
                                if info.get("alertnow"):
                                    norm = normalize_region(reg_name)
                                    if norm:
                                        active_set.add(norm)
                except Exception as e:
                    print(f"Ошибка ubilling: {e}")

        alerts_cache = sorted(list(active_set))
        status_info["active_alerts"] = alerts_cache
        await asyncio.sleep(15)


@app.on_event("startup")
async def on_startup():
    asyncio.create_task(fetch_alerts_loop())
    asyncio.create_task(fetch_radar_loop())
    asyncio.create_task(fetch_tg_loop())


@app.get("/", response_class=HTMLResponse)
async def get_map():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()


@app.get("/api/targets")
async def get_targets():
    combined = list(radar_targets)
    for t in tg_targets.values():
        combined.append({k: v for k, v in t.items() if k != "expires_at"})
    return combined


@app.get("/api/alerts")
async def get_alerts():
    return alerts_cache


@app.get("/api/status")
async def get_status():
    status_info["radar_targets_count"] = len(radar_targets)
    status_info["tg_targets_count"] = len(tg_targets)
    return status_info


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
