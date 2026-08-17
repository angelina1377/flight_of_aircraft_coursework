import time
import requests
from db_manager import DBManager  # предположим, класс в файле db_manager.py

# --- Конфигурация ---
DB_CONFIG = {
    "dbname": "flight_db",
    "user": "postgres",
    "password": "твой_пароль",
    "host": "localhost",
    "port": 5432,
}

COUNTRIES = ["Russia", "Germany", "France", "Italy"]  # минимум 4 страны

def get_country_bbox(country_name: str):
    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": country_name, "format": "json", "limit": 1}
    headers = {"User-Agent": "flight_of_aircraft_project"}
    r = requests.get(url, params=params, headers=headers)
    r.raise_for_status()
    data = r.json()
    if not data:
        return None
    bbox = data[0].get("boundingbox")
    if bbox:
        min_lat, max_lat, min_lon, max_lon = map(float, bbox)
        return {
            "name": country_name,
            "min_lat": min_lat,
            "max_lat": max_lat,
            "min_lon": min_lon,
            "max_lon": max_lon,
        }
    return None

def get_airplanes_in_bbox(min_lat: float, max_lat: float, min_lon: float, max_lon: float):
    url = "https://opensky-network.org/api/states/all"
    params = {
        "lamin": min_lat,
        "lomin": min_lon,
        "lamax": max_lat,
        "lomax": max_lon,
    }
    r = requests.get(url, params=params)
    r.raise_for_status()
    # states: {"time": ..., "states": [[...], [...]]}
    data = r.json()
    return data.get("states", [])

def main():
    db = DBManager(**DB_CONFIG)

    # 1. Получаем и сохраняем страны
    countries_data = []
    for name in COUNTRIES:
        bbox = get_country_bbox(name)
        if bbox:
            countries_data.append(bbox)
            time.sleep(1)  # соблюдаем вежливость к Nominatim
    db.insert_countries(countries_data)

    # 2. Для каждой страны получаем самолёты и сохраняем
    for country in countries_data:
        country_id = db.get_country_id_by_name(country["name"])
        if not country_id:
            continue

        airplanes = get_airplanes_in_bbox(
            country["min_lat"], country["max_lat"],
            country["min_lon"], country["max_lon"]
        )
        db.insert_airplanes(airplanes, country_id)
        time.sleep(1)  # тоже полезно для лимитов

    # 3. Выводим отчёты (методы из задания)
    print("Страны и количество самолётов:")
    for row in db.get_countries_and_aeroplanes_count():
        print(row)

    avg_speed = db.get_avg_speed()
    print(f"Средняя скорость: {avg_speed}")

    print("Самолёты быстрее среднего:")
    for plane in db.get_aeroplanes_with_higher_speed():
        print(plane)

    print("Самолёты с позывным, содержащим 'AA':")
    for plane in db.get_aeroplanes_with_keyword("AA"):
        print(plane)

if __name__ == "__main__":
    main()
