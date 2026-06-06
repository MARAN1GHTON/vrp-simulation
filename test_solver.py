import unittest
import networkx as nx
import pandas as pd
from unittest.mock import patch
from vrp_solver import solve_vrp

class TestVRPSolver(unittest.TestCase):
    def setUp(self):
        # Create a directed graph to test ATSP and SCC
        self.G = nx.DiGraph()
        
        # 1. Strongly Connected Component with a clear Depot
        self.G.add_edge('Depot', 'A', length=10)
        self.G.add_edge('C', 'Depot', length=10)
        
        # Make A, B, C highly connected so Depot has the unique minimum degree (2)
        self.G.add_edge('A', 'B', length=10)
        self.G.add_edge('B', 'A', length=10)
        self.G.add_edge('B', 'C', length=10)
        self.G.add_edge('C', 'B', length=10)
        self.G.add_edge('C', 'A', length=10)
        self.G.add_edge('A', 'C', length=10)
        
        # 2. An isolated node that should be ignored by the SCC extraction
        self.G.add_node('Isolated')
        self.G.add_edge('Isolated', 'Isolated_2', length=5)
        self.G.add_edge('Isolated_2', 'Isolated', length=5)
        
        # Test dataframe with 3 bins
        self.df = pd.DataFrame({
            'Bin_ID': [1, 2, 3],
            'Latitude': [55.1, 55.2, 55.3],
            'Longitude': [37.1, 37.2, 37.3],
            'Fill_Level_Percent': [80, 20, 90] # Bin 2 (index 1) should be filtered out (< 40%)
        })

    @patch('graph_builder.snap_coordinates_to_graph')
    def test_vrp_shortest_path_no_circles(self, mock_snap):
        # We mock snap_coordinates_to_graph to return nodes 'B' and 'C'
        mock_snap.return_value = ['B', 'C']
        
        # Depot will be chosen by the solver from the SCC based on min degree.
        # SCC nodes: 'Depot', 'A', 'B', 'C'.
        # Degrees: Depot(2), A(5), B(4), C(5).
        # So 'Depot' will be chosen as the starting point.
        
        route, travel_time = solve_vrp(self.G, self.df)
        
        # The optimal ATSP tour visiting Depot, B, C:
        # Depot -> A -> B -> C -> Depot (distance 40)
        # With default fallback (hour=12, weekday=0, is_weekend=False):
        # V_base = 20.0, K_traffic = 0.6 => speed = 12.0 km/h = 3.3333 m/s.
        # Time for 40 meters: 40 / (12.0 / 3.6) = 12.0 seconds.
        
        self.assertAlmostEqual(travel_time, 12.0)
        expected_route = ['Depot', 'A', 'B', 'C', 'Depot']
        self.assertEqual(route, expected_route)

if __name__ == '__main__':
    unittest.main()
