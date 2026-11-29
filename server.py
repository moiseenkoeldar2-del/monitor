
import re
import time
import asyncio
import aiohttp
from bs4 import BeautifulSoup
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
import uvicorn

# ================= НАСТРОЙКИ КАНАЛОВ (до 4 штук) =================
CHANNEL_1 = "povitryanatrivogaaa"
CHANNEL_2 = "ny_i_dnipro"
CHANNEL_3 = ""
CHANNEL_4 = ""
# =================================================================

CHANNELS = [ch.lstrip("@").strip() for ch in (CHANNEL_1, CHANNEL_2, CHANNEL_3, CHANNEL_4) if str(ch).strip()][:4]

# База координат городов и районов
CITIES = {
    "дніпро": (48.4647, 35.0462), "днепр": (48.4647, 35.0462),
    "кам'янське": (48.5113, 34.6021), "каменское": (48.5113, 34.6021),
    "павлоград": (48.5343, 35.8710),
    "кривий ріг": (47.9105, 33.3918), "кривой рог": (47.9105, 33.3918),
    "нікополь": (47.5718, 34.3964), "никополь": (47.5718, 34.3964),
    "самар": (48.6344, 35.2286), "новомосковськ": (48.6344, 35.2286),
    "синельникове": (48.3208, 35.5122), "синельниково": (48.3208, 35.5122),
    "харків": (49.9935, 36.2304), "харьков": (49.9935, 36.2304),
    "полтава": (49.5883, 34.5514),
    "кременчук": (49.0658, 33.4100), "кременчуг": (49.0658, 33.4100),
    "черкаси": (49.4444, 32.0598), "черкассы": (49.4444, 32.0598),
    "запоріжжя": (47.8388, 35.1396), "запорожье": (47.8388, 35.1396),
    "мелітополь": (46.8489, 35.3653), "мелитополь": (46.8489, 35.3653),
    "херсон": (46.6354, 32.6169),
    "миколаїв": (46.9750, 31.9946), "николаев": (46.9750, 31.9946),
    "одеса": (46.4825, 30.7233), "одесса": (46.4825, 30.7233),
    "київ": (50.4501, 30.5234), "киев": (50.4501, 30.5234),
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

app = FastAPI()
verified_targets = []
alerts_cache = []


def parse_post(text: str, post_id: str):
    text_lower = text.lower()
    if any(skip in text_lower for skip in ["#звіт", "відбій", "отбой", "реклама", "підписатися"]):
        return None

    target_type = None
    if 'герань-4' in text_lower or 'реактивн' in text_lower:
        target_type = 'geran4'
    elif 'герань-3' in text_lower:
        target_type = 'geran3'
    elif 'су-34' in text_lower or 'су34' in text_lower or 'каб' in text_lower:
        target_type = 'su34'
    elif any(w in text_lower for w in ['шахед', 'герань', 'бпла', 'мопед', 'розвід']):
        target_type = 'geran2'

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
    for dir_name, deg in DIRECTIONS.items():
        if dir_name in text_lower:
            angle = deg
            break

    count_match = re.search(r'(\d+)\s*(?:х|x|шт|бпла|шахед)', text_lower)
    count = int(count_match.group(1)) if count_match else 1

    return {
        "id": post_id,
        "type": target_type,
        "lat": found_coords[0],
        "lon": found_coords[1],
        "angle": angle,
        "count": count,
        "time": time.time()
    }


async def check_channels_loop():
    global verified_targets
    headers = {"User-Agent": "Mozilla/5.0"}
    while True:
        new_list = []
        async with aiohttp.ClientSession(headers=headers) as session:
            for channel in CHANNELS:
                url = f"https://t.me/s/{channel}"
                try:
                    async with session.get(url, timeout=10) as resp:
                        if resp.status == 200:
                            html = await resp.text()
                            soup = BeautifulSoup(html, "html.parser")
                            messages = soup.find_all("div", class_="tgme_widget_message")[-8:]
                            for msg in messages:
                                post_id = msg.get("data-post", str(time.time()))
                                text_div = msg.find("div", class_="tgme_widget_message_text")
                                if text_div:
                                    parsed = parse_post(text_div.get_text(" "), post_id)
                                    if parsed:
                                        new_list.append(parsed)
                except Exception as e:
                    print(f"Ошибка проверки канала {channel}: {e}")

        # Оставляем уникальные посты за последние 25 минут
        seen = set()
        deduped = []
        for item in new_list:
            key = (item["type"], item["lat"], item["lon"])
            if key not in seen:
                seen.add(key)
                deduped.append(item)
        verified_targets = deduped
        await asyncio.sleep(15)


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
            print(f"Ошибка проверки тревог: {e}")
        await asyncio.sleep(15)


@app.on_event("startup")
async def startup_event():
    print(f"Проверка запущена для каналов: {CHANNELS}")
    asyncio.create_task(check_channels_loop())
    asyncio.create_task(fetch_alerts_loop())


@app.get("/", response_class=HTMLResponse)
async def serve_map():
    with open("index.html", "r", encoding="utf-8") as f:
        return f.read()


@app.get("/api/targets")
async def get_targets():
    return verified_targets


@app.get("/api/alerts")
async def get_alerts():
    return alerts_cache


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
