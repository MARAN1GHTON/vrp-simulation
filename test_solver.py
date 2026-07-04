import unittest
import networkx as nx
import pandas as pd
from unittest.mock import patch
from vrp_solver import solve_vrp

class TestVRPSolver(unittest.TestCase):
    def setUp(self):
        # Создаем ориентированный граф для проверки ATSP и SCC
        self.G = nx.DiGraph()
        
        # 1. Компонента сильной связности с четким Депо
        self.G.add_edge('Depot', 'A', length=10)
        self.G.add_edge('C', 'Depot', length=10)
        
        # Делаем A, B, C сильно связанными, чтобы Депо имело уникальную минимальную степень (2)
        self.G.add_edge('A', 'B', length=10)
        self.G.add_edge('B', 'A', length=10)
        self.G.add_edge('B', 'C', length=10)
        self.G.add_edge('C', 'B', length=10)
        self.G.add_edge('C', 'A', length=10)
        self.G.add_edge('A', 'C', length=10)
        
        # 2. Изолированный узел, который должен быть проигнорирован при извлечении SCC
        self.G.add_node('Isolated')
        self.G.add_edge('Isolated', 'Isolated_2', length=5)
        self.G.add_edge('Isolated_2', 'Isolated', length=5)
        
        # Тестовый датафрейм с 3 баками
        self.df = pd.DataFrame({
            'Bin_ID': [1, 2, 3],
            'Latitude': [55.1, 55.2, 55.3],
            'Longitude': [37.1, 37.2, 37.3],
            'Fill_Level_Percent': [80, 20, 90] # Бак 2 (индекс 1) должен быть отфильтрован (< 40%)
        })

    @patch('graph_builder.snap_coordinates_to_graph')
    def test_vrp_shortest_path_no_circles(self, mock_snap):
        # Мы имитируем snap_coordinates_to_graph, чтобы он возвращал узлы 'B' и 'C'
        mock_snap.return_value = ['B', 'C']
        
        # Депо будет выбрано решателем из SCC на основе минимальной степени.
        # Узлы SCC: 'Depot', 'A', 'B', 'C'.
        # Степени: Depot(2), A(5), B(4), C(5).
        # Поэтому 'Depot' будет выбран в качестве начальной точки.
        
        route, travel_time = solve_vrp(self.G, self.df)
        
        # Оптимальный тур ATSP с посещением Depot, B, C:
        # Depot -> A -> B -> C -> Depot (расстояние 40)
        # С резервным значением по умолчанию (hour=12, weekday=0, is_weekend=False):
        # V_base = 20.0, K_traffic = 0.6 => скорость = 12.0 км/ч = 3.3333 м/с.
        # Время для 40 метров: 40 / (12.0 / 3.6) = 12.0 секунд.
        
        self.assertAlmostEqual(travel_time, 12.0)
        expected_route = ['Depot', 'A', 'B', 'C', 'Depot']
        self.assertEqual(route, expected_route)

if __name__ == '__main__':
    unittest.main()
