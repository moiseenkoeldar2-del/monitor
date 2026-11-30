
import os
import re
import math
import random
import asyncio
import aiohttp
from bs4 import BeautifulSoup
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
import uvicorn

# ================= НАСТРОЙКИ =================
CHANNEL_1 = "povitryanatrivogaaa"
CHANNEL_2 = "ny_i_dnipro"
CHANNEL_3 = ""
CHANNEL_4 = ""

# Время жизни меток на карте (в минутах)
FAST_TTL_MINUTES = 5     # Искандер-М, КАБ
NORMAL_TTL_MINUTES = 10  # Герань-2/3/4, Су-34, ФПВ
# =============================================

CHANNELS = [ch.lstrip("@").strip() for ch in (CHANNEL_1, CHANNEL_2, CHANNEL_3, CHANNEL_4) if str(ch).strip()][:4]

# Города: (широта, долгота, область_для_проверки_тревоги)
CITIES = {
    # Днепропетровская область
    "дніпро": (48.4647, 35.0462, "дніпропетровськ"), "днепр": (48.4647, 35.0462, "дніпропетровськ"),
    "кам'янське": (48.5113, 34.6021, "дніпропетровськ"), "каменское": (48.5113, 34.6021, "дніпропетровськ"),
    "павлоград": (48.5343, 35.8710, "дніпропетровськ"),
    "кривий ріг": (47.9105, 33.3918, "дніпропетровськ"), "кривой рог": (47.9105, 33.3918, "дніпропетровськ"),
    "нікополь": (47.5718, 34.3964, "дніпропетровськ"), "никополь": (47.5718, 34.3964, "дніпропетровськ"),
    "марганець": (47.6449, 34.6042, "дніпропетровськ"), "марганец": (47.6449, 34.6042, "дніпропетровськ"),
    "покров": (47.6533, 34.0841, "дніпропетровськ"),
    "самар": (48.6344, 35.2286, "дніпропетровськ"), "новомосковськ": (48.6344, 35.2286, "дніпропетровськ"),
    "синельникове": (48.3208, 35.5122, "дніпропетровськ"), "синельниково": (48.3208, 35.5122, "дніпропетровськ"),
    "підгородне": (48.5750, 35.1097, "дніпропетровськ"), "подгородное": (48.5750, 35.1097, "дніпропетровськ"),
    "слобожанське": (48.5333, 35.0750, "дніпропетровськ"), "ювілейне": (48.5333, 35.0750, "дніпропетровськ"),
    "жовті води": (48.3428, 33.5025, "дніпропетровськ"), "желтые воды": (48.3428, 33.5025, "дніпропетровськ"),
    "апостолове": (47.6594, 33.7153, "дніпропетровськ"), "апостолово": (47.6594, 33.7153, "дніпропетровськ"),
    "зеленодольськ": (47.5658, 33.6461, "дніпропетровськ"), "зеленодольск": (47.5658, 33.6461, "дніпропетровськ"),
    "п'ятихатки": (48.4136, 33.7028, "дніпропетровськ"), "пятихатки": (48.4136, 33.7028, "дніпропетровськ"),
    "верхньодніпровськ": (48.6433, 34.3392, "дніпропетровськ"),
    "вільногірськ": (48.4811, 34.0281, "дніпропетровськ"),
    "царичанка": (48.9411, 34.4828, "дніпропетровськ"),
    "магдалинівка": (48.9189, 34.9189, "дніпропетровськ"),
    "петропавлівка": (48.4556, 36.4367, "дніпропетровськ"),
    "межова": (48.2542, 36.7347, "дніпропетровськ"),
    "покровське": (47.9831, 36.2319, "дніпропетровськ"),
    "васильківка": (48.2044, 36.0419, "дніпропетровськ"),
    "солоне": (48.2058, 34.8722, "дніпропетровськ"),
    "томаківка": (47.8153, 34.7497, "дніпропетровськ"),
    "софіївка": (48.0539, 33.8686, "дніпропетровськ"),
    "кринички": (48.3742, 34.4608, "дніпропетровськ"),

    # Запорожская область
    "запоріжжя": (47.8388, 35.1396, "запорізьк"), "запорожье": (47.8388, 35.1396, "запорізьк"),
    "вільнянськ": (47.9436, 35.4328, "запорізьк"), "вольнянск": (47.9436, 35.4328, "запорізьк"),
    "оріхів": (47.5667, 35.7833, "запорізьк"), "орехов": (47.5667, 35.7833, "запорізьк"),
    "гуляйполе": (47.6611, 36.2597, "запорізьк"),
    "мелітополь": (46.8489, 35.3653, "запорізьк"), "мелитополь": (46.8489, 35.3653, "запорізьк"),
    "енергодар": (47.4989, 34.6558, "запорізьк"), "энергодар": (47.4989, 34.6558, "запорізьк"),
    "комишуваха": (47.7128, 35.5269, "запорізьк"),
    "степногірськ": (47.5858, 35.3611, "запорізьк"),

    # Харьковская область
    "харків": (49.9935, 36.2304, "харківськ"), "харьков": (49.9935, 36.2304, "харківськ"),
    "чугуїв": (49.8356, 36.6869, "харківськ"), "чугуев": (49.8356, 36.6869, "харківськ"),
    "ізюм": (49.2128, 37.2569, "харківськ"), "изюм": (49.2128, 37.2569, "харківськ"),
    "куп'янськ": (49.7064, 37.6167, "харківськ"), "купянск": (49.7064, 37.6167, "харківськ"),
    "лозова": (48.8894, 36.3161, "харківськ"), "лозовая": (48.8894, 36.3161, "харківськ"),
    "балаклія": (49.4658, 36.8678, "харківськ"), "балаклея": (49.4658, 36.8678, "харківськ"),
    "зміїв": (49.6878, 36.3558, "харківськ"),
    "дергачі": (50.1114, 36.1211, "харківськ"),
    "вовчанськ": (50.2881, 36.9461, "харківськ"),

    # Полтавская область
    "полтава": (49.5883, 34.5514, "полтавськ"),
    "кременчук": (49.0658, 33.4100, "полтавськ"), "кременчуг": (49.0658, 33.4100, "полтавськ"),
    "миргород": (49.9658, 33.6114, "полтавськ"),
    "лубни": (50.0161, 32.9997, "полтавськ"), "лубны": (50.0161, 32.9997, "полтавськ"),
    "горішні плавні": (49.0167, 33.6667, "полтавськ"),

    # Черкасская и Кировоградская области
    "черкаси": (49.4444, 32.0598, "черкаськ"), "черкассы": (49.4444, 32.0598, "черкаськ"),
    "умань": (48.7487, 30.2218, "черкаськ"),
    "сміла": (49.2228, 31.8731, "черкаськ"), "смела": (49.2228, 31.8731, "черкаськ"),
    "кропивницький": (48.5079, 32.2623, "кіровоградськ"), "кропивницкий": (48.5079, 32.2623, "кіровоградськ"),
    "олександрія": (48.6696, 33.1159, "кіровоградськ"), "александрия": (48.6696, 33.1159, "кіровоградськ"),

    # Херсонская, Николаевская, Одесская области
    "херсон": (46.6354, 32.6169, "херсонськ"),
    "антонівка": (46.6786, 32.7358, "херсонськ"), "антоновка": (46.6786, 32.7358, "херсонськ"),
    "берислав": (46.8414, 33.4286, "херсонськ"),
    "нова каховка": (46.7511, 33.3606, "херсонськ"),
    "миколаїв": (46.9750, 31.9946, "миколаївськ"), "николаев": (46.9750, 31.9946, "миколаївськ"),
    "очаків": (46.6186, 31.5392, "миколаївськ"), "очаков": (46.6186, 31.5392, "миколаївськ"),
    "вознесенськ": (47.5647, 31.3308, "миколаївськ"),
    "первомайськ": (48.0442, 30.8506, "миколаївськ"),
    "одеса": (46.4825, 30.7233, "одеськ"), "одесса": (46.4825, 30.7233, "одеськ"),
    "чорноморськ": (46.3017, 30.6569, "одеськ"),
    "ізмаїл": (45.3502, 28.8364, "одеськ"), "измаил": (45.3502, 28.8364, "одеськ"),

    # Север и Центр
    "київ": (50.4501, 30.5234, "київ"), "киев": (50.4501, 30.5234, "київ"),
    "біла церква": (49.7968, 30.1311, "київ"), "белая церковь": (49.7968, 30.1311, "київ"),
    "бориспіль": (50.3483, 30.9564, "київ"), "борисполь": (50.3483, 30.9564, "київ"),
    "бровари": (50.5111, 30.7903, "київ"), "бровары": (50.5111, 30.7903, "київ"),
    "суми": (50.9077, 34.7981, "сумськ"), "суммы": (50.9077, 34.7981, "сумськ"),
    "конотоп": (51.2403, 33.2025, "сумськ"),
    "шостка": (51.8631, 33.4697, "сумськ"),
    "чернігів": (51.4982, 31.2893, "чернігівськ"), "чернигов": (51.4982, 31.2893, "чернігівськ"),
    "ніжин": (51.0428, 31.8869, "чернігівськ"), "нежин": (51.0428, 31.8869, "чернігівськ"),
    "вінниця": (49.2331, 28.4682, "вінницьк"), "винница": (49.2331, 28.4682, "вінницьк"),
    "житомир": (50.2547, 28.6587, "житомирськ"),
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

# Стоп-слова для фильтрации сводок, новостей и отбоев
STOP_WORDS = [
    "#звіт", "відбій", "отбой", "реклама", "підписатися", "подписаться",
    "збито", "сбито", "подавлено", "всього", "всего", "підсумки", "итоги",
    "вночі", "ночью", "за ніч", "за ночь", "статистика", "знищено", "уничтожено"
]

app = FastAPI()
active_targets = []
alerts_cache = []
parser_stats = {"last_check": None, "posts_scanned": 0, "alerts_source": "init"}


def calc_bearing(lat1, lon1, lat2, lon2):
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlon = math.radians(lon2 - lon1)
    y = math.sin(dlon) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlon)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def is_region_under_alert(region_key: str) -> bool:
    if not alerts_cache:
        # Если сервис тревог временно недоступен, не блокируем данные
        return True
    return any(region_key in a or a in region_key for a in alerts_cache)


def parse_post(post_id: str, text: str, post_time: datetime):
    now = datetime.now(timezone.utc)
    age_minutes = (now - post_time).total_seconds() / 60.0
    if age_minutes > NORMAL_TTL_MINUTES or age_minutes < -2:
        return None

    text_lower = text.lower()
    if any(skip in text_lower for skip in STOP_WORDS):
        return None

    # 1. Тип цели
    target_type = None
    if any(w in text_lower for w in ['іскандер', 'искандер', 'балістика', 'баллистика', 'кн-23', 'kn-23', 'ракета']):
        target_type = 'iskander'
    elif any(w in text_lower for w in ['каб', 'керован', 'уаб']):
        target_type = 'kab'
    elif any(w in text_lower for w in ['фпв', 'fpv']):
        target_type = 'fpv'
    elif 'герань-4' in text_lower or 'реактивн' in text_lower:
        target_type = 'geran4'
    elif 'герань-3' in text_lower:
        target_type = 'geran3'
    elif any(w in text_lower for w in ['су-34', 'су34', 'су-35', 'тактичн']):
        target_type = 'su34'
    elif any(w in text_lower for w in ['шахед', 'герань', 'бпла', 'мопед', 'розвід', 'развед', 'крило', 'крыло']):
        target_type = 'geran2'

    if not target_type:
        return None

    # Проверка времени жизни для быстрых целей
    if target_type in ('iskander', 'kab') and age_minutes > FAST_TTL_MINUTES:
        return None

    # 2. Поиск всех упомянутых городов по порядку в тексте
    found_cities = []
    for city, info in CITIES.items():
        idx = text_lower.find(city)
        if idx != -1:
            found_cities.append((idx, city, info))

    if not found_cities:
        return None

    found_cities.sort(key=lambda x: x[0])
    _, main_city, main_info = found_cities[0]
    base_lat, base_lon, region_key = main_info

    # 3. Проверка реальной воздушной тревоги в области (кроме локальных прифронтовых ФПВ)
    if target_type != 'fpv' and not is_region_under_alert(region_key):
        return None

    # 4. Расчет азимута (если указаны 2 города, например "из Павлограда на Днепр")
    angle = None
    if len(found_cities) >= 2:
        _, _, next_info = found_cities[1]
        if (base_lat, base_lon) != (next_info[0], next_info[1]):
            angle = calc_bearing(base_lat, base_lon, next_info[0], next_info[1])

    if angle is None:
        angle = 315
        for dir_name, deg in DIRECTIONS.items():
            if dir_name in text_lower:
                angle = deg
                break

    # 5. Количество целей
    count_match = re.search(r'(\d+)\s*(?:х|x|шт|бпла|шахед|каб|ракет|фпв)', text_lower)
    count = min(int(count_match.group(1)), 15) if count_match else 1

    # Детерминированный легкий разброс вокруг города
    rnd = random.Random(post_id)
    lat = round(base_lat + rnd.uniform(-0.025, 0.025), 5)
    lon = round(base_lon + rnd.uniform(-0.035, 0.035), 5)

    # Расчет шлейфа траектории для КАБ и Искандер-М
    trail = None
    if target_type in ('kab', 'iskander'):
        back_rad = math.radians((angle + 180) % 360)
        dist = 0.28 if target_type == 'kab' else 0.55
        trail_lat = round(lat + dist * math.cos(back_rad), 5)
        trail_lon = round(lon + dist * math.sin(back_rad) / math.cos(math.radians(lat)), 5)
        trail = [[trail_lat, trail_lon], [lat, lon]]

    return {
        'id': post_id,
        'type': target_type,
        'city': main_city,
        'region': region_key,
        'lat': lat,
        'lon': lon,
        'angle': round(angle, 1),
        'count': count,
        'trail': trail,
        'text': text[:120],
        'timestamp': post_time
    }


async def scrape_channels_loop():
    global active_targets, parser_stats
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    while True:
        found_map = {}
        scanned = 0
        async with aiohttp.ClientSession(headers=headers) as session:
            for ch in CHANNELS:
                url = f"https://t.me/s/{ch}"
                try:
                    async with session.get(url, timeout=12) as resp:
                        if resp.status == 200:
                            html = await resp.text()
                            soup = BeautifulSoup(html, "html.parser")
                            messages = soup.select(".tgme_widget_message_wrap")[-20:]
                            for msg in messages:
                                scanned += 1
                                msg_div = msg.select_one(".tgme_widget_message")
                                text_div = msg.select_one(".tgme_widget_message_text")
                                time_tag = msg.select_one("time[datetime]")
                                if not (msg_div and text_div and time_tag):
                                    continue
                                post_id = msg_div.get("data-post", "")
                                dt_str = time_tag.get("datetime", "")
                                try:
                                    post_time = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
                                except Exception:
                                    continue
                                raw_text = text_div.get_text(" ", strip=True)
                                parsed = parse_post(post_id, raw_text, post_time)
                                if parsed:
                                    found_map[post_id] = parsed
                except Exception as e:
                    print(f"Ошибка проверки канала {ch}: {e}")

        now = datetime.now(timezone.utc)
        valid_targets = []
        for t in found_map.values():
            ttl = FAST_TTL_MINUTES if t['type'] in ('iskander', 'kab') else NORMAL_TTL_MINUTES
            if (now - t['timestamp']).total_seconds() <= ttl * 60:
                valid_targets.append(t)

        active_targets = valid_targets
        parser_stats["last_check"] = now.isoformat()
        parser_stats["posts_scanned"] = scanned
        await asyncio.sleep(15)


async def fetch_alerts_loop():
    global alerts_cache, parser_stats
    headers = {"User-Agent": "Mozilla/5.0"}
    while True:
        loaded = False
        # 1. Основной источник: alerts.in.ua/llm
        try:
            async with aiohttp.ClientSession(headers=headers) as session:
                async with session.get("https://alerts.in.ua/llm", timeout=10) as resp:
                    if resp.status == 200:
                        md_text = await resp.text()
                        active = []
                        for line in md_text.splitlines():
                            line_l = line.lower()
                            if "область" in line_l or "м. київ" in line_l:
                                if any(w in line_l for w in ["тривога", "активна", "air raid", "alert", "🔴", "🚨"]):
                                    clean = re.sub(r'[*#\-•🔴🚨]', '', line_l).split("область")[0].strip()
                                    if clean:
                                        active.append(clean)
                        if "немає" in md_text.lower() or "no active alerts" in md_text.lower():
                            alerts_cache = []
                            loaded = True
                        elif active:
                            alerts_cache = list(set(active))
                            loaded = True
                        if loaded:
                            parser_stats["alerts_source"] = "alerts.in.ua"
        except Exception as e:
            print(f"alerts.in.ua error: {e}")

        # 2. Резервный источник: ubilling.net.ua
        if not loaded:
            try:
                async with aiohttp.ClientSession(headers=headers) as session:
                    async with session.get("https://ubilling.net.ua/aerialalerts/", timeout=10) as resp:
                        if resp.status == 200:
                            data = await resp.json(content_type=None)
                            states = data.get("states", {})
                            active = []
                            for region_name, info in states.items():
                                if info.get("alertnow"):
                                    clean = region_name.lower().replace("область", "").replace("м.", "").strip()
                                    active.append(clean)
                            alerts_cache = active
                            parser_stats["alerts_source"] = "ubilling_backup"
            except Exception as e:
                print(f"Backup alerts error: {e}")

        await asyncio.sleep(15)


@app.on_event("startup")
async def on_startup():
    print(f"Сервер запущен. Каналы: {CHANNELS}")
    asyncio.create_task(scrape_channels_loop())
    asyncio.create_task(fetch_alerts_loop())


@app.get("/", response_class=HTMLResponse)
async def get_map():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()


@app.get("/api/targets")
async def get_targets():
    now = datetime.now(timezone.utc)
    result = []
    for t in active_targets:
        ttl = FAST_TTL_MINUTES if t['type'] in ('iskander', 'kab') else NORMAL_TTL_MINUTES
        if (now - t['timestamp']).total_seconds() <= ttl * 60:
            result.append({k: v for k, v in t.items() if k != 'timestamp'})
    return result


@app.get("/api/alerts")
async def get_alerts():
    return alerts_cache


@app.get("/api/status")
async def get_status():
    return {
        "status": "ok",
        "channels": CHANNELS,
        "alerts_source": parser_stats["alerts_source"],
        "active_alerts": alerts_cache,
        "last_check": parser_stats["last_check"],
        "posts_scanned": parser_stats["posts_scanned"],
        "active_targets_count": len(active_targets),
        "targets": [{k: v for k, v in t.items() if k != 'timestamp'} for t in active_targets]
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
