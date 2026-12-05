"""Один проход: берёт цены, дописывает точки в prices.json, оставляет последние 24 часа.
Запускается по расписанию (GitHub Actions) раз в 30 минут."""
import json
import time
import urllib.parse
import urllib.request

from price_poller import SKINS, USER_AGENT, fetch_price

ICON_BASE = "https://community.fastly.steamstatic.com/economy/image/"

OUT = "prices.json"
WINDOW_SEC = 24 * 3600


def load(path=OUT):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"updated": 0, "skins": {}}


def find_icon(obj):
    """Ищет первое поле icon_url в произвольно вложенном ответе Steam."""
    if isinstance(obj, dict):
        icon = obj.get("icon_url")
        if isinstance(icon, str) and icon:
            return icon
        obj = list(obj.values())
    if isinstance(obj, list):
        for item in obj:
            found = find_icon(item)
            if found:
                return found
    return None


def fetch_icon_url(market_hash_name):
    """Ссылка на картинку скина с CDN Steam, либо None."""
    query = urllib.parse.urlencode(
        {"start": 0, "count": 1, "currency": 1, "format": "json"}
    )
    name = urllib.parse.quote(market_hash_name, safe="")
    url = f"https://steamcommunity.com/market/listings/730/{name}/render/?{query}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.load(resp)
    icon = find_icon(data.get("assets", {}))
    return f"{ICON_BASE}{icon}/256fx256f" if icon else None


def update(data, fetcher=fetch_price, skins=SKINS, now=None, delay=5,
           icon_fetcher=fetch_icon_url):
    now = int(now if now is not None else time.time())
    icons = data.setdefault("icons", {})
    for skin in skins:
        if skin not in icons:  # картинку берём один раз на скин
            try:
                icon = icon_fetcher(skin)
            except Exception as exc:
                print(f"[{skin}] картинка не получена: {exc}")
                icon = None
            if icon:
                icons[skin] = icon
            time.sleep(delay)
        try:
            price = fetcher(skin)
        except Exception as exc:
            print(f"[{skin}] ошибка: {exc}")
            price = None
        if price is not None:
            points = data["skins"].setdefault(skin, [])
            points.append([now, price])
            data["skins"][skin] = [p for p in points if p[0] >= now - WINDOW_SEC]
            print(f"[{skin}] ${price:.2f}")
        else:
            print(f"[{skin}] цена не получена (проверь название и износ)")
        time.sleep(delay)
    data["updated"] = now
    return data


if __name__ == "__main__":
    result = update(load())
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
