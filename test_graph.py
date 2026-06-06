import unittest
import pandas as pd
from graph_builder import get_or_create_graph, snap_coordinates_to_graph

class TestGraphBuilder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Однократная загрузка графа для всех тестов
        cls.G = get_or_create_graph()

    def test_graph_loaded_and_has_nodes(self):
        """Тест проверяет, что граф загружен и содержит узлы."""
        self.assertIsNotNone(self.G, "Граф не должен быть None")
        self.assertGreater(len(self.G.nodes), 0, "В графе должен быть хотя бы один узел")

    def test_snap_coordinates_to_graph(self):
        """Тест проверяет, что координаты привязываются к реально существующему узлу в графе."""
        # Тестовые координаты в Хамовниках (например, район метро Фрунзенская)
        test_df = pd.DataFrame({
            'Latitude': [55.727],
            'Longitude': [37.580]
        })
        
        nearest_nodes = snap_coordinates_to_graph(self.G, test_df)
        self.assertEqual(len(nearest_nodes), 1, "Должен вернуться список из одного ID узла")
        
        node_id = nearest_nodes[0]
        # Проверяем, существует ли этот узел в графе
        self.assertIn(node_id, self.G.nodes, f"Узел {node_id} должен существовать в графе")

if __name__ == "__main__":
    unittest.main()
