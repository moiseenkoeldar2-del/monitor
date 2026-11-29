
import os
import re
import math
import random
import asyncio
import aiohttp
from datetime import datetime, timezone
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from bs4 import BeautifulSoup
import uvicorn

# ================= НАСТРОЙКИ =================
# До 4 публичных Telegram-каналов для мониторинга (юзернеймы без @)
CHANNEL_1 = "povitryanatrivogaaa"
CHANNEL_2 = "ny_i_dnipro"
CHANNEL_3 = ""
CHANNEL_4 = ""

# Максимальный возраст поста в минутах (чтобы не рисовать старые цели)
MAX_POST_AGE_MINUTES = 25
# =============================================

CHANNELS = [ch.lstrip("@").strip() for ch in (CHANNEL_1, CHANNEL_2, CHANNEL_3, CHANNEL_4) if str(ch).strip()][:4]

# Расширенная база городов, пгт и районов
CITIES = {
    # Днепропетровская область
    "дніпро": (48.4647, 35.0462), "днепр": (48.4647, 35.0462),
    "кам'янське": (48.5113, 34.6021), "каменское": (48.5113, 34.6021), "дніпродзержинськ": (48.5113, 34.6021),
    "павлоград": (48.5343, 35.8710),
    "кривий ріг": (47.9105, 33.3918), "кривой рог": (47.9105, 33.3918),
    "нікополь": (47.5718, 34.3964), "никополь": (47.5718, 34.3964),
    "марганець": (47.6449, 34.6042), "марганец": (47.6449, 34.6042),
    "покров": (47.6533, 34.0842),
    "самар": (48.6344, 35.2286), "новомосковськ": (48.6344, 35.2286), "новомосковск": (48.6344, 35.2286),
    "синельникове": (48.3208, 35.5122), "синельниково": (48.3208, 35.5122),
    "підгородне": (48.5750, 35.1097), "подгородное": (48.5750, 35.1097),
    "слобожанське": (48.5333, 35.0750), "слобожанское": (48.5333, 35.0750),
    "верхньодніпровськ": (48.6431, 34.3408), "верхнеднепровск": (48.6431, 34.3408),
    "вільногірськ": (48.4814, 34.0281), "вольногорск": (48.4814, 34.0281),
    "жовті води": (48.3444, 33.5025), "желтые воды": (48.3444, 33.5025),
    "п'ятихатки": (48.4144, 33.7028), "пятихатки": (48.4144, 33.7028),
    "апостолове": (47.6589, 33.7194), "апостолово": (47.6589, 33.7194),
    "зеленодольськ": (47.5653, 33.6458), "зеленодольск": (47.5653, 33.6458),
    "першотравенськ": (48.3458, 36.4017), "шахтарське": (48.3458, 36.4017),
    "тернівка": (48.5244, 36.0825), "терновка": (48.5244, 36.0825),
    "васильківка": (48.2036, 36.0322), "васильковка": (48.2036, 36.0322),
    "межова": (48.2547, 36.7347), "межевая": (48.2547, 36.7347),
    "петропавлівка": (48.4550, 36.4367), "петропавловка": (48.4550, 36.4367),
    "покровське": (47.9822, 36.2317), "покровское": (47.9822, 36.2317),
    "царичанка": (48.9389, 34.4828),
    "петриківка": (48.7289, 34.6289), "петриковка": (48.7289, 34.6289),
    "солоне": (48.2056, 34.8722), "соленое": (48.2056, 34.8722),
    "магдалинівка": (48.9214, 34.9189), "магдалиновка": (48.9214, 34.9189),
    "дніпропетровськ": (48.4647, 35.0462), "дніпропетровщина": (48.4647, 35.0462),

    # Запорожская область
    "запоріжжя": (47.8388, 35.1396), "запорожье": (47.8388, 35.1396),
    "вільнянськ": (47.9436, 35.4328), "вольнянск": (47.9436, 35.4328),
    "оріхів": (47.5681, 35.7864), "орехов": (47.5681, 35.7864),
    "гуляйполе": (47.6611, 36.2564),
    "мелітополь": (46.8489, 35.3653), "мелитополь": (46.8489, 35.3653),
    "бердянськ": (46.7556, 36.7889), "бердянск": (46.7556, 36.7889),
    "енергодар": (47.4989, 34.6558), "энергодар": (47.4989, 34.6558),
    "токмак": (47.2514, 35.7058),
    "василівка": (47.4358, 35.2764), "васильевка": (47.4358, 35.2764),
    "степногірськ": (47.5872, 35.3611), "степногорск": (47.5872, 35.3611),

    # Херсонская и Николаевская области
    "херсон": (46.6354, 32.6169),
    "антонівка": (46.6789, 32.7244), "антоновка": (46.6789, 32.7244),
    "берислав": (46.8414, 33.4286),
    "нова каховка": (46.7511, 33.3606), "новая каховка": (46.7511, 33.3606),
    "олешки": (46.6203, 32.7239), "алешки": (46.6203, 32.7239),
    "білозерка": (46.6247, 32.4414), "белозерка": (46.6247, 32.4414),
    "миколаїв": (46.9750, 31.9946), "николаев": (46.9750, 31.9946),
    "очаків": (46.6186, 31.5392), "очаков": (46.6186, 31.5392),
    "вознесенськ": (47.5647, 31.3308), "вознесенск": (47.5647, 31.3308),
    "первомайськ": (48.0442, 30.8503), "первомайск": (48.0442, 30.8503),
    "баштанка": (47.4058, 32.4436),
    "снігурівка": (47.0714, 32.7997), "снигиревка": (47.0714, 32.7997),

    # Харьковская, Полтавская, Сумская области
    "харків": (49.9935, 36.2304), "харьков": (49.9935, 36.2304),
    "чугуїв": (49.8356, 36.6864), "чугуев": (49.8356, 36.6864),
    "ізюм": (49.2128, 37.2569), "изюм": (49.2128, 37.2569),
    "куп'янськ": (49.7064, 37.6167), "купянск": (49.7064, 37.6167),
    "лозова": (48.8892, 36.3161), "лозовая": (48.8892, 36.3161),
    "балаклія": (49.4658, 36.8678), "балаклея": (49.4658, 36.8678),
    "богодухів": (50.1619, 35.5256), "богодухов": (50.1619, 35.5256),
    "красноград": (49.3719, 35.4569), "берестин": (49.3719, 35.4569),
    "вовчанськ": (50.2881, 36.9461), "волчанск": (50.2881, 36.9461),
    "полтава": (49.5883, 34.5514),
    "кременчук": (49.0658, 33.4100), "кременчуг": (49.0658, 33.4100),
    "миргород": (49.9658, 33.6114),
    "лубни": (50.0161, 32.9997), "лубны": (50.0161, 32.9997),
    "суми": (50.9077, 34.7981), "сум": (50.9077, 34.7981),
    "конотоп": (51.2403, 33.2025),
    "шостка": (51.8631, 33.4697),
    "охтирка": (50.3103, 34.8989), "ахтырка": (50.3103, 34.8989),
    "ромен": (50.7428, 33.4878), "ромни": (50.7428, 33.4878),

    # Донецкая и Луганская области
    "краматорськ": (48.7389, 37.5844), "краматорск": (48.7389, 37.5844),
    "слов'янськ": (48.8531, 37.6250), "славянск": (48.8531, 37.6250),
    "покровськ": (48.2828, 37.1828), "покровск": (48.2828, 37.1828),
    "костянтинівка": (48.5278, 37.7069), "константиновка": (48.5278, 37.7069),
    "добропілля": (48.4689, 37.0828), "доброполье": (48.4689, 37.0828),
    "дружківка": (48.6203, 37.5278), "дружковка": (48.6203, 37.5278),
    "лиман": (48.9853, 37.8011),
    "маріуполь": (47.0958, 37.5494), "мариуполь": (47.0958, 37.5494),

    # Центр, Юг, Север, Запад
    "кропивницький": (48.5079, 32.2623), "кропивницкий": (48.5079, 32.2623), "кіровоград": (48.5079, 32.2623),
    "олександрія": (48.6692, 33.1158), "александрия": (48.6692, 33.1158),
    "світловодськ": (49.0525, 33.2050), "светловодск": (49.0525, 33.2050),
    "черкаси": (49.4444, 32.0598), "черкассы": (49.4444, 32.0598),
    "умань": (48.7483, 30.2214),
    "сміла": (49.2228, 31.8731), "смела": (49.2228, 31.8731),
    "одеса": (46.4825, 30.7233), "одесса": (46.4825, 30.7233),
    "чорноморськ": (46.3017, 30.6569), "черноморск": (46.3017, 30.6569),
    "ізмаїл": (45.3503, 28.8364), "измаил": (45.3503, 28.8364),
    "білгород-дністровський": (46.1972, 30.3422), "затока": (46.0667, 30.4500),
    "південне": (46.6236, 31.1014), "южне": (46.6236, 31.1014),
    "київ": (50.4501, 30.5234), "киев": (50.4501, 30.5234),
    "біла церква": (49.7989, 30.1153), "белая церковь": (49.7989, 30.1153),
    "бровари": (50.5111, 30.7900), "бровары": (50.5111, 30.7900),
    "бориспіль": (50.3489, 30.9561), "борисполь": (50.3489, 30.9561),
    "чернігів": (51.4982, 31.2893), "чернигов": (51.4982, 31.2893),
    "ніжин": (51.0481, 31.8869), "нежин": (51.0481, 31.8869),
    "прилуки": (50.5886, 32.3875),
    "житомир": (50.2547, 28.6587),
    "вінниця": (49.2331, 28.4682), "винница": (49.2331, 28.4682),
    "хмельницький": (49.4230, 26.9871), "хмельницкий": (49.4230, 26.9871),
    "старокостянтинів": (49.7556, 27.2208), "староконстантинов": (49.7556, 27.2208),
    "тернопіль": (49.5535, 25.5948), "тернополь": (49.5535, 25.5948),
    "рівне": (50.6199, 26.2516), "ровно": (50.6199, 26.2516),
    "луцьк": (50.7472, 25.3254), "луцк": (50.7472, 25.3254),
    "львів": (49.8397, 24.0297), "львов": (49.8397, 24.0297),
    "івано-франківськ": (48.9226, 24.7111), "ивано-франковск": (48.9226, 24.7111),
}

DIRECTIONS = {
    'північно-схід': 45, 'северо-восток': 45, 'пн-сх': 45, 'с-в': 45, '↗': 45,
    'південно-схід': 135, 'юго-восток': 135, 'пд-сх': 135, 'ю-в': 135, '↘': 135,
    'південно-захід': 225, 'юго-запад': 225, 'пд-зх': 225, 'ю-з': 225, '↙': 225,
    'північно-захід': 315, 'северо-запад': 315, 'пн-зх': 315, 'с-з': 315, '↖': 315,
    'північ': 0, 'север': 0, '⬆': 0,
    'схід': 90, 'восток': 90, '➡': 90,
    'південь': 180, 'юг': 180, '⬇': 180,
    'захід': 270, 'запад': 270, '⬅': 270,
}

app = FastAPI()
active_targets = []
alerts_cache = []
last_status = {"ok": False, "posts_checked": 0, "time": ""}


def jitter_coords(lat: float, lon: float, seed_str: str):
    """Стабильный небольшой разброс меток вокруг города, чтобы не слипались в одну точку"""
    rng = random.Random(seed_str)
    d_lat = rng.uniform(-0.045, 0.045)
    d_lon = rng.uniform(-0.065, 0.065)
    return round(lat + d_lat, 5), round(lon + d_lon, 5)


def compute_trail(lat: float, lon: float, angle_deg: int, dist_deg: float = 0.28):
    """Вычисляет начальную точку пунктирного следа позади КАБа или Искандера-М"""
    back_rad = math.radians((angle_deg + 180) % 360)
    start_lat = lat + dist_deg * math.cos(back_rad)
    start_lon = lon + (dist_deg * math.sin(back_rad)) / max(math.cos(math.radians(lat)), 0.3)
    return [round(start_lat, 5), round(start_lon, 5)]


def parse_post_text(text: str, msg_id: str, post_time: datetime):
    text_lower = text.lower()

    # Отсеиваем отбои, итоги и рекламу
    if any(w in text_lower for w in ["#звіт", "відбій", "отбой", "реклама", "підписатися", "подписаться", "збір", "сбор"]):
        return []

    # 1. Определяем тип цели
    target_type = None
    if any(w in text_lower for w in ["іскандер", "искандер", "балістик", "баллистик", "кн-23", "kn-23"]):
        target_type = "iskander"
    elif any(w in text_lower for w in ["каб", "уаб", "авіабомб", "авиабомб", "пуск каба", "пуски каб"]):
        target_type = "kab"
    elif any(w in text_lower for w in ["фпв", "fpv"]):
        target_type = "fpv"
    elif any(w in text_lower for w in ["герань-4", "реактивн"]):
        target_type = "geran4"
    elif "герань-3" in text_lower:
        target_type = "geran3"
    elif any(w in text_lower for w in ["су-34", "су34", "су-35", "тактичн", "тактическ"]):
        target_type = "su34"
    elif any(w in text_lower for w in ["шахед", "shahed", "герань", "бпла", "мопед", "розвід", "развед", "крило", "орлан", "зала", "supercam", "молнія", "молния"]):
        target_type = "geran2"

    if not target_type:
        return []

    # 2. Ищем все упомянутые города в тексте поста
    found_cities = []
    # Сортируем ключи по длине (чтобы "нова каховка" нашлась раньше "каховка")
    for city in sorted(CITIES.keys(), key=len, reverse=True):
        if re.search(rf"(?<![а-яіїєґa-z]){re.escape(city)}", text_lower):
            coords = CITIES[city]
            if coords not in [c[1] for c in found_cities]:
                found_cities.append((city, coords))

    if not found_cities:
        return []

    # 3. Направление (курс)
    angle = 315
    for dir_key, deg in DIRECTIONS.items():
        if dir_key in text_lower:
            angle = deg
            break

    # Если написано "курс на <город2>", вычисляем точный азимут от города1 к городу2
    if len(found_cities) >= 2 and any(w in text_lower for w in ["курс на", "у напрямку", "в сторону", "на "]):
        lat1, lon1 = found_cities[0][1]
        lat2, lon2 = found_cities[1][1]
        d_lon = math.radians(lon2 - lon1)
        y = math.sin(d_lon) * math.cos(math.radians(lat2))
        x = math.cos(math.radians(lat1)) * math.sin(math.radians(lat2)) - math.sin(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.cos(d_lon)
        angle = round((math.degrees(math.atan2(y, x)) + 360) % 360)
        # Берем только первую точку как текущее положение цели
        found_cities = [found_cities[0]]

    # 4. Количество целей
    count_match = re.search(r'(\d+)\s*(?:х|x|шт|бпла|шахед|каб|ціл|цел)', text_lower)
    total_count = min(int(count_match.group(1)), 12) if count_match else 1

    results = []
    for idx_city, (city_name, (base_lat, base_lon)) in enumerate(found_cities):
        markers_to_spawn = total_count if len(found_cities) == 1 else 1
        for i in range(markers_to_spawn):
            seed = f"{msg_id}_{city_name}_{i}"
            lat, lon = jitter_coords(base_lat, base_lon, seed)
            item = {
                "id": seed,
                "type": target_type,
                "lat": lat,
                "lon": lon,
                "angle": angle,
                "count": 1,
                "city": city_name.capitalize(),
                "time": post_time.strftime("%H:%M")
            }
            if target_type in ("kab", "iskander"):
                item["trail_start"] = compute_trail(lat, lon, angle, 0.32)
            results.append(item)

    return results


async def scrape_telegram_web():
    """Читает открытые веб-страницы t.me/s/<channel> без API ключей и авторизации"""
    global active_targets, last_status
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept-Language": "uk-UA,uk;q=0.9,ru;q=0.8"
    }

    while True:
        collected = []
        posts_count = 0
        now_utc = datetime.now(timezone.utc)

        async with aiohttp.ClientSession(headers=headers) as session:
            for channel in CHANNELS:
                url = f"https://t.me/s/{channel}"
                try:
                    async with session.get(url, timeout=12) as resp:
                        if resp.status != 200:
                            print(f"[{channel}] HTTP {resp.status}")
                            continue
                        html = await resp.text()
                        soup = BeautifulSoup(html, "html.parser")
                        messages = soup.select(".tgme_widget_message_wrap")

                        # Берем последние 20 постов канала
                        for msg in messages[-20:]:
                            posts_count += 1
                            time_tag = msg.select_one("time[datetime]")
                            if not time_tag:
                                continue

                            dt_str = time_tag.get("datetime")
                            try:
                                post_dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
                            except Exception:
                                continue

                            age_minutes = (now_utc - post_dt).total_seconds() / 60.0
                            if age_minutes > MAX_POST_AGE_MINUTES or age_minutes < -5:
                                continue

                            text_div = msg.select_one(".tgme_widget_message_text")
                            if not text_div:
                                continue

                            raw_text = text_div.get_text(separator=" ", strip=True)
                            msg_id = msg.select_one(".tgme_widget_message").get("data-post", f"{channel}_{posts_count}")

                            parsed_items = parse_post_text(raw_text, msg_id, post_dt.astimezone())
                            collected.extend(parsed_items)
                except Exception as e:
                    print(f"Ошибка парсинга {channel}: {e}")

        active_targets = collected
        last_status = {
            "ok": True,
            "channels": CHANNELS,
            "posts_checked": posts_count,
            "targets_found": len(collected),
            "updated_at": datetime.now().strftime("%H:%M:%S")
        }
        await asyncio.sleep(15)


async def fetch_alerts_loop():
    """Обновление карты воздушных тревог по областям"""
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
            print(f"Ошибка тревог: {e}")
        await asyncio.sleep(15)


@app.on_event("startup")
async def on_startup():
    asyncio.create_task(scrape_telegram_web())
    asyncio.create_task(fetch_alerts_loop())


@app.get("/", response_class=HTMLResponse)
async def serve_index():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()


@app.get("/api/targets")
async def get_targets():
    return active_targets


@app.get("/api/alerts")
async def get_alerts():
    return alerts_cache


@app.get("/api/status")
async def get_status():
    return last_status


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
