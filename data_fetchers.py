from typing import List, Dict, Any, Optional

from db_manager import DBManager


class DataFetchers:
    """Содержит SQL-запросы для получения и анализа данных."""
    # Его назначение - централизовать все SQL запросы, если изменится схема БД или способ подключения, правки вносятся в одном месте
    def __init__(self, db_manager: DBManager): # Конструктор класса
        # Принимает экземпляр DBManager и сохраняет его в атрибут self.db
        # Класс не создает подключение к БД сам, а получает готовый объект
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
                COUNT(a.icao24) AS airplanes_count # Выбираем название страны и считаем кол-во записей о самолетах
            FROM countries c  # Соединяем таблицы
            LEFT JOIN aircraft a # LEFT JOIN гарантирует, что все страны попадут в результат
                ON c.id = a.country_id
            GROUP BY c.id, c.name # Группируем по странам, чтобы COUNT сработал
            ORDER BY c.name; # Сортируем по названию в алфавитном порядке
        """

        return self.db._execute_query(query) # Вызов метода: возвращение в виде списка словарей(каждая строка-словарь с ключами-колонками)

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
            WHERE velocity IS NOT NULL; # Исключает записи, где скорость не указана
        """

        row = self.db._execute_query(
            query,
            fetch="one" # Указывает DBManager вернуть только 1 строку
        )

        if row and row["avg_velocity"] is not None: # Защищает от случаев, когда в таблице нет записей со скоростью
            return float(row["avg_velocity"]) # Возвращает

        return None

    def get_aeroplanes_with_higher_speed(
        self
    ) -> List[Dict[str, Any]]:
        """
        Возвращает воздушные суда, скорость которых выше средней.
        БД вычисляет среднюю скорость, а затем фильтрует строки, где velocity больше этого значения
        """
        query = """
            SELECT a.*
            FROM aircraft a
            WHERE a.velocity > (
                SELECT AVG(velocity)
                FROM aircraft
                WHERE velocity IS NOT NULL
            )
            AND a.velocity IS NOT NULL; # Нужно, чтобы исключить самолеты без данных о скорости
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
# Оператор ILIKE  в PostgreSQL выполняетт поиск без учета регистра, %s - заполнитель для параметра
        parameter = f"%{keyword}%" # Формирует шаблон поиска
        # % - любой набор символов

        return self.db._execute_query(
            query,
            params=(parameter,) # Вместо подстановки строки прямо в SQL, драйвер БД экранирует спецсимволы
        )