"""
Опрос цен CS2 скинов раз в 30 минут и хранение истории в SQLite.

Источник: публичная страница цен Steam Market (priceoverview).
Это неофициальный эндпоинт: Valve может его изменить или ограничить,
а условия Steam запрещают агрессивный скрейпинг. Держи частоту низкой.
"""
import json
import re
import sqlite3
import time
import urllib.parse
import urllib.request

INTERVAL_SEC = 30 * 60          # опрос каждые 30 минут
DELAY_BETWEEN_REQUESTS = 5      # пауза между скинами, чтобы не спамить
DB_PATH = "prices.db"
USER_AGENT = "Mozilla/5.0 (compatible; price-monitor/1.0; personal use)"

SKINS = [
    "Glock-18 | Umbral Rabbit (Factory New)",
    "Desert Eagle | Trigger Discipline (Factory New)",
    "SSG 08 | Rapid Transit (Factory New)",
]


def parse_price(raw):
    """'$1,250.00' -> 1250.0. Возвращает None, если разобрать не удалось."""
    if not raw:
        return None
    cleaned = re.sub(r"[^\d.]", "", raw.replace(",", ""))
    try:
        return float(cleaned)
    except ValueError:
        return None


def fetch_price(market_hash_name):
    """Текущая минимальная цена в USD с Steam Market, либо None."""
    params = urllib.parse.urlencode({
        "appid": 730,            # CS2
        "currency": 1,           # USD
        "market_hash_name": market_hash_name,
    })
    url = f"https://steamcommunity.com/market/priceoverview/?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.load(resp)
    if not data.get("success"):
        return None
    return parse_price(data.get("lowest_price"))


def init_db(path=DB_PATH):
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS prices ("
        " skin TEXT NOT NULL, ts INTEGER NOT NULL, price REAL NOT NULL,"
        " PRIMARY KEY (skin, ts))"
    )
    conn.commit()
    return conn


def save_price(conn, skin, ts, price):
    conn.execute(
        "INSERT OR REPLACE INTO prices (skin, ts, price) VALUES (?, ?, ?)",
        (skin, ts, price),
    )
    conn.commit()


def history(conn, skin, hours=24, now=None):
    """Точки цены за последние N часов, по возрастанию времени."""
    now = int(now if now is not None else time.time())
    rows = conn.execute(
        "SELECT ts, price FROM prices WHERE skin = ? AND ts >= ? ORDER BY ts",
        (skin, now - hours * 3600),
    ).fetchall()
    return [{"ts": ts, "price": price} for ts, price in rows]


def poll_once(conn, fetcher=fetch_price, skins=SKINS):
    ts = int(time.time())
    for skin in skins:
        try:
            price = fetcher(skin)
        except Exception as exc:  # сеть, блокировка, смена формата
            print(f"[{skin}] ошибка: {exc}")
            price = None
        if price is not None:
            save_price(conn, skin, ts, price)
            print(f"[{skin}] ${price:.2f}")
        else:
            print(f"[{skin}] цена не получена")
        time.sleep(DELAY_BETWEEN_REQUESTS)


def main():
    conn = init_db()
    while True:
        poll_once(conn)
        time.sleep(INTERVAL_SEC)


if __name__ == "__main__":
    main()
