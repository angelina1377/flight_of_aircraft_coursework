import os # Доступ к переменным окруения
from datetime import datetime, timezone # Для обработки временных меток из opensky
from typing import List, Dict, Optional, Any

import psycopg2 # драйвер для работы с PostgreSQL из Python, позволяет делать SQL запросы
from psycopg2 import extras # дополнительные утилиты, который возвращает строки результатов как словари(доступ по именам колонок)
from dotenv import load_dotenv # загружает переменные окружения из файла .env


load_dotenv()


class DBManager:
    """Управляет подключением к PostgreSQL и операциями с базой данных."""

    def __init__(self):
        """Инициализирует параметры подключения к базе данных из .env."""
        # os.getenv("KEY", "default") — пытается взять значение из переменных окружения
        # И если его нет, подставляет значение по умолчанию
        self.conn_params = {
            "dbname": os.getenv("DB_NAME", "postgres"),
            "user": os.getenv("DB_USER", "postgres"),
            "password": os.getenv("DB_PASSWORD", ""),
            "host": os.getenv("DB_HOST", "localhost"),
            "port": int(os.getenv("DB_PORT", "5432"))
        }

# Вспомогательный метод для выполнения SELECT‑запросов. Префикс _ сигнализирует, что это внутренний метод (не для прямого вызова извне)
    def _execute_query(
        self,
        query: str,
        params: Optional[tuple] = None,
        fetch: str = "all"
    ) -> Any:
        """
        Выполняет SQL-запрос и возвращает результат.

        :param query: SQL-запрос.
        :param params: Параметры SQL-запроса.
        :param fetch: Тип получения результата: all, one или many.
        :return: Результат выполнения запроса.
        """
        with psycopg2.connect(**self.conn_params) as conn: # создаёт соединение с БД
            with conn.cursor(
                cursor_factory=extras.RealDictCursor # курсор, который возвращает строки как словари
            ) as cur:
                cur.execute(query, params) # безопасное выполнение запроса с передачей параметров

                if fetch == "one":
                    return cur.fetchone() # методы курсора для получения результатов

                if fetch == "many":
                    return cur.fetchmany(100)# первые 100 строк

                return cur.fetchall() # все строки

    def insert_countries(
        self,
        countries_data: List[Dict[str, Any]]
    ) -> None:
        """
        Добавляет страны в таблицу countries.

        Дубликаты стран не добавляются благодаря ON CONFLICT.
        """
        with psycopg2.connect(**self.conn_params) as conn:
            with conn.cursor() as cur:
                for country in countries_data:# построчная вставка данных
                    cur.execute(
                        """
                        INSERT INTO countries (
                            name,
                            min_lat,
                            max_lat,
                            min_lon,
                            max_lon
                        )
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (name) DO NOTHING # Если страна с таким name уже есть,вставка пропускается без ошибки
                        """,
                        (
                            country["name"],
                            country["min_lat"],
                            country["max_lat"],
                            country["min_lon"],
                            country["max_lon"]
                        )
                    )

                conn.commit() # фиксирует транзакцию. Без этого изменения не сохранятся в БД

    def get_country_id_by_name(
        self,
        country_name: str
    ) -> Optional[int]:
        """
        Возвращает идентификатор страны по её названию.

        :param country_name: Название страны.
        :return: ID страны или None, если страна не найдена.
        """
        row = self._execute_query(
            """
            SELECT id
            FROM countries
            WHERE name = %s
            """,
            (country_name,),
            fetch="one" # ожидается максимум одна
        )

        return row["id"] if row else None # Возвращает row["id"], если строка найдена, или None

    def insert_airplanes(
        self,
        airplanes_data: List[List[Any]],# входные данные в виде списка списков (типичная структура при чтении CSV или JSON)
        country_id: int
    ) -> Dict[str, int]:
        """
        Добавляет воздушные суда в таблицу aircraft.

        Дубликаты по icao24 пропускаются.
        Некорректные строки не останавливают обработку остальных самолётов.

        :param airplanes_data: Данные воздушных судов из OpenSky.
        :param country_id: ID страны, в воздушном пространстве которой
                           обнаружено воздушное судно.
        :return: Количество добавленных и пропущенных записей.
        """
        inserted_count = 0
        skipped_count = 0

        with psycopg2.connect(**self.conn_params) as conn:
            with conn.cursor() as cur:

                for row in airplanes_data:

                    if len(row) < 14: # защита от битых строк: если в строке меньше 14 полей, она пропускается
                        skipped_count += 1
                        continue

                    (
                        icao24,
                        callsign,
                        origin_country,
                        time_position,
                        last_contact,
                        longitude,
                        latitude,
                        baro_altitude,
                        on_ground,
                        velocity,
                        true_track,
                        vertical_rate,
                        squawk,
                        _
                    ) = row[:14] # извлекает первые 14 значений в именованные переменные

                    try:
                        # OpenSky передаёт время как Unix timestamp.
                        if time_position is not None:
                            time_position = datetime.fromtimestamp(
                                time_position,
                                tz=timezone.utc
                            ).replace(tzinfo=None) # убирает информацию о часовом поясе, чтобы сохранить в БД «наивное» время

                        if last_contact is not None:
                            last_contact = datetime.fromtimestamp(
                                last_contact,
                                tz=timezone.utc
                            ).replace(tzinfo=None)

                        cur.execute(
                            """
                            INSERT INTO aircraft (
                                icao24,
                                callsign,
                                origin_country,
                                time_position,
                                last_contact,
                                longitude,
                                latitude,
                                baro_altitude,
                                on_ground,
                                velocity,
                                true_track,
                                vertical_rate,
                                squawk,
                                country_id
                            )
                            VALUES (
                                %s, %s, %s, %s, %s, %s, %s,
                                %s, %s, %s, %s, %s, %s, %s
                            )
                            ON CONFLICT (icao24) DO NOTHING # защита от дубликатов по уникальному идентификатору борта (icao24)
                            """,
                            (
                                icao24,
                                callsign,
                                origin_country,
                                time_position,
                                last_contact,
                                longitude,
                                latitude,
                                baro_altitude,
                                on_ground,
                                velocity,
                                true_track,
                                vertical_rate,
                                squawk,
                                country_id
                            )
                        )

                        if cur.rowcount == 1: # атрибут курсора, показывающий количество затронутых строк
                            # Если rowcount == 1, значит, вставка прошла успешно; иначе — строка была пропущена из‑за конфликта
                            inserted_count += 1
                        else:
                            skipped_count += 1

                    except Exception as error:
                        # Ошибка одной строки не должна ломать
                        # обработку остальных самолётов.
                        conn.rollback()
                    # простой способ логирования ошибок
                        print(
                            f"Ошибка при вставке самолёта "
                            f"{icao24}: {error}"
                        )

                        skipped_count += 1

            conn.commit()
        # Возврат словаря {"inserted": ..., "skipped": ...} — позволяет вызывающему коду оценить качество загрузки данных
        return {
            "inserted": inserted_count,
            "skipped": skipped_count
        }