import psycopg2
from psycopg2 import extras
from typing import List, Dict, Optional, Any
import os
from dotenv import load_dotenv

load_dotenv()

class DBManager:
    def __init__(self, dbname: str, user: str, password: str, host: str = "localhost", port: int = 5432):
        self.conn_params = {
            "dbname": dbname,
            "user": user,
            "password": password,
            "host": host,
            "port": port
        }

    def _execute_query(self, query: str, params: Optional[tuple] = None, fetch: str = "all") -> Any:
        """Выполняет запрос и возвращает результат как список словарей."""
        with psycopg2.connect(**self.conn_params) as conn:
            with conn.cursor(cursor_factory=extras.RealDictCursor) as cur:
                cur.execute(query, params)
                if fetch == "one":
                    return cur.fetchone()
                elif fetch == "many":
                    return cur.fetchmany(100)
                else:
                    return cur.fetchall()

    def insert_countries(self, countries_data: List[Dict[str, Any]]) -> None:
        with psycopg2.connect(**self.conn_params) as conn:
            with conn.cursor() as cur:
                for c in countries_data:
                    cur.execute(
                        """
                        INSERT INTO countries (name, min_lat, max_lat, min_lon, max_lon)
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (name) DO NOTHING
                        """,
                        (c["name"], c["min_lat"], c["max_lat"], c["min_lon"], c["max_lon"])
                    )
                conn.commit()

    def get_country_id_by_name(self, country_name: str) -> Optional[int]:
        row = self._execute_query(
            "SELECT id FROM countries WHERE name = %s",
            (country_name,),
            fetch="one"
        )
        return row["id"] if row else None

    def insert_airplanes(self, airplanes_data: List[List[Any]], country_id: int) -> None:
        """
        Вставляет самолёты. Дубликаты по icao24 пропускаются без отката всей транзакции.
        """
        with psycopg2.connect(**self.conn_params) as conn:
            with conn.cursor() as cur:
                for row in airplanes_data:
                    if len(row) < 14:
                        continue

                    # Распаковка строго по порядку полей из OpenSky API
                    icao24, callsign, origin_country, time_position, last_contact, \
                    longitude, latitude, baro_altitude, on_ground, velocity, \
                    true_track, vertical_rate, squawk, _ = row[:14]

                    try:
                        cur.execute(
                            """
                            INSERT INTO airplanes (
                                icao24, callsign, origin_country, time_position,
                                last_contact, longitude, latitude, baro_altitude,
                                on_ground, velocity, true_track, vertical_rate,
                                squawk, country_id
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,                            %s, %s)
                            """,
                            (
                                icao24, callsign, origin_country, time_position,
                                last_contact, longitude, latitude, baro_altitude,
                                on_ground, velocity, true_track, vertical_rate,
                                squawk, country_id
                            )
                        )
                    except psycopg2.IntegrityError:
                        # Дубликат по icao24 (PRIMARY KEY) — просто пропускаем
                        # не откатывая всю транзакцию.
                        continue
                    except Exception as e:
                        # Любая другая ошибка - выводим и пропускаем строку
                        print(f"Ошибка при вставке самолёта {icao24}: {e}")
                        continue

                        # commit делаем один раз после обработки всех строк
                    conn.commit()
