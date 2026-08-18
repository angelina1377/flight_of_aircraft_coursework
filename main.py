import time # Nominatim требует соблюдать лимиты частоты запросов
from typing import Optional, Dict, Any, List

import requests #  библиотека для отправки HTTP‑запросов из Python. Здесь она нужна для обращения к API Nominatim

from db_manager import DBManager
from data_fetchers import DataFetchers


# Используются 4 страны согласно заданию.
COUNTRIES = [
    "Russia",
    "Germany",
    "France",
    "Italy",
]


def get_country_bbox(
    country_name: str
) -> Optional[Dict[str, Any]]:
    """
    Получает географические границы страны через Nominatim.

    :param country_name: Название страны.
    :return: Словарь с названием страны и её границами
             или None, если страна не найдена.
    """
    url = "https://nominatim.openstreetmap.org/search"
# параметров запроса:
    params = {
        "q": country_name,
        "format": "json",
        "limit": 1
    }
# Задаётся заголовок User-Agent. Это обязательное требование Nominatim: сервис должен знать, кто делает запрос
    headers = {
        "User-Agent": "flight_of_aircraft_project"
    }
# Выполняется HTTP GET‑запрос
    response = requests.get(
        url,
        params=params,
        headers=headers,
        timeout=10
    )
# проверяет HTTP‑статус ответа
    response.raise_for_status()
# Преобразует тело ответа (JSON‑строку) в нативные структуры Python (список, словари, числа)
    data = response.json()

    if not data:
        return None

    bounding_box = data[0].get("boundingbox")

    if not bounding_box:
        return None

    min_lat, max_lat, min_lon, max_lon = map(
        float,
        bounding_box
    )

    return {
        "name": country_name,
        "min_lat": min_lat,
        "max_lat": max_lat,
        "min_lon": min_lon,
        "max_lon": max_lon,
    }


def get_airplanes_in_bbox(
    min_lat: float,
    max_lat: float,
    min_lon: float,
    max_lon: float
) -> List[List[Any]]:
    """
    Получает воздушные суда OpenSky
    в указанной географической области.

    :param min_lat: Минимальная широта.
    :param max_lat: Максимальная широта.
    :param min_lon: Минимальная долгота.
    :param max_lon: Максимальная долгота.
    :return: Список воздушных судов.
    """
    url = "https://opensky-network.org/api/states/all"

    params = {
        "lamin": min_lat,
        "lomin": min_lon,
        "lamax": max_lat,
        "lomax": max_lon,
    }

    response = requests.get(
        url,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    data = response.json()

    return data.get("states", [])


def main() -> None:
    """
    Запускает основной сценарий программы.

    Получает данные о странах через Nominatim,
    получает воздушные суда через OpenSky,
    сохраняет данные в PostgreSQL
    и выполняет аналитические SQL-запросы.
    """
    db = DBManager()
    fetcher = DataFetchers(db)

    # 1. Получение и сохранение стран.
    countries_data = []

    for country_name in COUNTRIES:
        try:
            bbox = get_country_bbox(country_name)

            if bbox:
                countries_data.append(bbox)
                print(
                    f"{country_name}: границы получены"
                )
            else:
                print(
                    f"{country_name}: границы не найдены"
                )

        except requests.RequestException as error:
            print(
                f"{country_name}: ошибка получения границ: "
                f"{error}"
            )

        # Ограничение частоты запросов к Nominatim.
        time.sleep(1)

    db.insert_countries(countries_data)

    # 2. Получение и сохранение воздушных судов.
    for country in countries_data:
        country_id = db.get_country_id_by_name(
            country["name"]
        )

        if country_id is None:
            print(
                f"{country['name']}: страна не найдена в БД"
            )
            continue

        try:
            airplanes = get_airplanes_in_bbox(
                country["min_lat"],
                country["max_lat"],
                country["min_lon"],
                country["max_lon"]
            )

            result = db.insert_airplanes(
                airplanes,
                country_id
            )

            print(
                f"{country['name']}: "
                f"добавлено {result['inserted']}, "
                f"пропущено {result['skipped']}"
            )

        except requests.RequestException as error:
            print(
                f"{country['name']}: "
                f"ошибка получения самолётов: {error}"
            )

        time.sleep(1)

    # 3. Отчёт: страны и количество самолётов.
    print("\nСтраны и количество самолётов:")

    for row in fetcher.get_countries_and_aeroplanes_count():
        print(row)

    # 4. Отчёт: средняя скорость.
    avg_speed = fetcher.get_avg_speed()

    if avg_speed is not None:
        print(
            f"\nСредняя скорость: "
            f"{avg_speed:.2f}"
        )
    else:
        print("\nСредняя скорость: данных нет")

    # 5. Самолёты быстрее средней скорости.
    print("\nСамолёты быстрее среднего:")

    for airplane in fetcher.get_aeroplanes_with_higher_speed():
        print(airplane)

    # 6. Поиск самолётов по ключевому слову.
    print(
        "\nСамолёты с позывным, "
        "содержащим 'AA':"
    )

    for airplane in fetcher.get_aeroplanes_with_keyword("AA"):
        print(airplane)


if __name__ == "__main__":
    main()