from typing import List, Dict, Any, Optional

from db_manager import DBManager


class DataFetchers:
    """Содержит SQL-запросы для получения и анализа данных."""

    def __init__(self, db_manager: DBManager):
        """
        Инициализирует объект для выполнения запросов к базе данных.

        :param db_manager: Объект управления базой данных.
        """
        self.db = db_manager

    def get_countries_and_aeroplanes_count(
        self
    ) -> List[Dict[str, Any]]:
        """
        Возвращает список стран и количество самолётов
        в воздушном пространстве каждой страны.

        Используется LEFT JOIN, поэтому страны без самолётов
        также присутствуют в результате.
        """
        query = """
            SELECT
                c.name,
                COUNT(a.icao24) AS airplanes_count
            FROM countries c
            LEFT JOIN aircraft a
                ON c.id = a.country_id
            GROUP BY c.id, c.name
            ORDER BY c.name;
        """

        return self.db._execute_query(query)

    def get_all_aeroplanes(self) -> List[Dict[str, Any]]:
        """
        Возвращает полную информацию обо всех воздушных судах.
        """
        query = """
            SELECT *
            FROM aircraft;
        """

        return self.db._execute_query(query)

    def get_avg_speed(self) -> Optional[float]:
        """
        Вычисляет среднюю скорость всех воздушных судов.

        Воздушные суда без указанной скорости не учитываются.
        """
        query = """
            SELECT AVG(velocity) AS avg_velocity
            FROM aircraft
            WHERE velocity IS NOT NULL;
        """

        row = self.db._execute_query(
            query,
            fetch="one"
        )

        if row and row["avg_velocity"] is not None:
            return float(row["avg_velocity"])

        return None

    def get_aeroplanes_with_higher_speed(
        self
    ) -> List[Dict[str, Any]]:
        """
        Возвращает воздушные суда, скорость которых выше средней.
        """
        query = """
            SELECT a.*
            FROM aircraft a
            WHERE a.velocity > (
                SELECT AVG(velocity)
                FROM aircraft
                WHERE velocity IS NOT NULL
            )
            AND a.velocity IS NOT NULL;
        """

        return self.db._execute_query(query)

    def get_aeroplanes_with_keyword(
        self,
        keyword: str
    ) -> List[Dict[str, Any]]:
        """
        Ищет воздушные суда по ключевому слову в callsign.

        Поиск выполняется без учёта регистра.

        :param keyword: Ключевое слово для поиска.
        :return: Список найденных воздушных судов.
        """
        query = """
            SELECT *
            FROM aircraft
            WHERE callsign ILIKE %s;
        """

        parameter = f"%{keyword}%"

        return self.db._execute_query(
            query,
            params=(parameter,)
        )