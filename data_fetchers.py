from typing import List, Dict, Any, Optional

class DataFetchers:
    def __init__(self, db_manager: DBManager):
        self.db = db_manager

    def get_countries_and_aeroplanes_count(self) -> List[Dict[str, Any]]:
        """
        Получает список всех стран и количество самолётов в их воздушных пространствах.
        """
        query = """
            SELECT c.name, COUNT(a.icao24) AS airplanes_count
            FROM countries c
            LEFT JOIN airplanes a ON c.id = a.country_id
            GROUP BY c.id, c.name
            ORDER BY c.name;
        """
        return self.db._execute_query(query)

    def get_all_aeroplanes(self) -> List[Dict[str, Any]]:
        """Получает полный список всех воздушных судов."""
        query = "SELECT * FROM airplanes;"
        return self.db._execute_query(query)

    def get_avg_speed(self) -> Optional[float]:
        """Вычисляет среднюю скорость по всем самолётам."""
        query = """
            SELECT AVG(velocity) AS avg_velocity
            FROM airplanes
            WHERE velocity IS NOT NULL;
        """
        row = self.db._execute_query(query, fetch="one")
        return row["avg_velocity"] if row and row["avg_velocity"] is not None else None

    def get_aeroplanes_with_higher_speed(self) -> List[Dict[str, Any]]:
        """Самолёты со скоростью выше средней (через подзапрос)."""
        query = """
            SELECT a.*
            FROM airplanes a
            WHERE a.velocity > (
                SELECT AVG(velocity)
                FROM airplanes
                WHERE velocity IS NOT NULL
            )
            AND a.velocity IS NOT NULL;
        """
        return self.db._execute_query(query)

    def get_aeroplanes_with_keyword(self, keyword: str) -> List[Dict[str, Any]]:
        """Поиск самолётов по подстроке в callsign (регистронезависимо)."""
        query = "SELECT * FROM airplanes WHERE callsign ILIKE %s;"
        param = f"%{keyword}%"
        return self.db._execute_query(query, params=(param,))
