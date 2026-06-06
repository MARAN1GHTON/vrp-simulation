import networkx as nx
import pandas as pd
from ortools.constraint_solver import routing_enums_pb2
from ortools.constraint_solver import pywrapcp

def calculate_travel_time(length, highway_type, hour, is_weekend):
    """
    Calculates the travel time for a road segment in seconds.
    - length: distance in meters
    - highway_type: OSM highway road type (can be a string or list of strings)
    - hour: hour of the day (0-23)
    - is_weekend: bool indicating if it's weekend
    """
    if isinstance(highway_type, list):
        is_primary_secondary = any(h in ['primary', 'secondary'] for h in highway_type)
    else:
        is_primary_secondary = (highway_type in ['primary', 'secondary'])

    # Base speed (V_base) in km/h
    if is_primary_secondary:
        v_base = 50.0
    else:
        v_base = 20.0

    # Traffic coefficient (K_traffic)
    if hour >= 23 or hour < 6:
        # Night time (23:00 - 06:00)
        k_traffic = 1.0
    elif not is_weekend and ((8 <= hour < 10) or (17 <= hour < 19)):
        # Weekday peak hours
        if is_primary_secondary:
            k_traffic = 0.15
        else:
            k_traffic = 0.7
    else:
        # Daytime off-peak and weekends
        k_traffic = 0.6

    # Convert speed from km/h to m/s
    speed_mps = (v_base * k_traffic) / 3.6
    if speed_mps <= 0:
        speed_mps = 20.0 / 3.6

    return length / speed_mps


def solve_vrp(G, df):
    """
    Solves the Vehicle Routing Problem for waste collection using Google OR-Tools.
    - Extracts the largest strongly connected component (SCC) to avoid isolated nodes.
    - Filters bins < 40% fill level.
    - Maps bins to graph nodes within the SCC.
    - Selects extreme node as depot based on min degree.
    - Builds an asymmetric travel time matrix using single-source Dijkstra.
    - Solves the ATSP using OR-Tools.
    Returns: (route_node_ids, total_travel_time_seconds)
    """
    # 1. Extract the largest strongly connected component
    if G.is_directed():
        scc = max(nx.strongly_connected_components(G), key=len)
    else:
        scc = max(nx.connected_components(G), key=len)
    G_scc = G.subgraph(scc).copy()
    
    # 2. Filter out bins that are less than 40% full
    df_filtered = df[df['Fill_Level_Percent'] >= 40].copy()
    
    if df_filtered.empty:
        return [], 0.0
        
    # 3. Map coordinates to graph nodes (only in the SCC)
    from graph_builder import snap_coordinates_to_graph
    bin_nodes = snap_coordinates_to_graph(G_scc, df_filtered)
    
    # 4. Choose an extreme node as virtual Depot from the SCC
    degrees = dict(G_scc.degree())
    if not degrees:
        return [], 0.0
    depot = min(degrees.keys(), key=lambda n: (degrees[n], str(n)))
    
    # Extract temporal context from df
    hour = 12
    weekday = 0
    is_weekend = False
    if 'Timestamp' in df.columns and not df.empty:
        first_ts = df['Timestamp'].iloc[0]
        if not isinstance(first_ts, pd.Timestamp):
            ts = pd.to_datetime(first_ts)
        else:
            ts = first_ts
        hour = ts.hour
        weekday = ts.weekday()
        is_weekend = (weekday >= 5)

    # 4b. Dynamic weight calculation: set travel_time attribute on G_scc edges
    if G_scc.is_multigraph():
        for u, v, key, data in G_scc.edges(keys=True, data=True):
            length = data.get('length', 0.0)
            highway_type = data.get('highway', 'residential')
            t_time = calculate_travel_time(length, highway_type, hour, is_weekend)
            G_scc[u][v][key]['travel_time'] = t_time
    else:
        for u, v, data in G_scc.edges(data=True):
            length = data.get('length', 0.0)
            highway_type = data.get('highway', 'residential')
            t_time = calculate_travel_time(length, highway_type, hour, is_weekend)
            G_scc[u][v]['travel_time'] = t_time

    # 5. Build directed asymmetric travel time matrix and paths using Dijkstra
    nodes_to_visit = list(set([depot] + list(bin_nodes)))
    n = len(nodes_to_visit)
    
    if n == 1:
        return [depot], 0.0
        
    node_to_idx = {node: i for i, node in enumerate(nodes_to_visit)}
    
    # Initialize matrix with large times
    INF = int(1e9)
    time_matrix = [[INF] * n for _ in range(n)]
    path_matrix = [[[] for _ in range(n)] for _ in range(n)]
    
    for i, u in enumerate(nodes_to_visit):
        lengths, paths = nx.single_source_dijkstra(G_scc, u, weight='travel_time')
        for j, v in enumerate(nodes_to_visit):
            if v in lengths:
                # OR-Tools expects integer costs
                time_matrix[i][j] = int(round(lengths[v]))
                path_matrix[i][j] = paths[v]
            if i == j:
                time_matrix[i][j] = 0
                
    # 6. Solve VRP with OR-Tools
    depot_idx = node_to_idx[depot]
    
    manager = pywrapcp.RoutingIndexManager(n, 1, depot_idx)
    routing = pywrapcp.RoutingModel(manager)
    
    def time_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return time_matrix[from_node][to_node]
        
    transit_callback_index = routing.RegisterTransitCallback(time_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)
    
    # Setup search parameters
    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC)
    search_parameters.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH)
    search_parameters.time_limit.seconds = 5 # Add a time limit for safety
    
    # Solve
    solution = routing.SolveWithParameters(search_parameters)
    
    if not solution:
        return [], 0.0
        
    # 7. Reconstruct the full path
    full_path = []
    total_time = 0.0
    
    index = routing.Start(0)
    while not routing.IsEnd(index):
        previous_index = index
        index = solution.Value(routing.NextVar(index))
        
        u_idx = manager.IndexToNode(previous_index)
        v_idx = manager.IndexToNode(index)
        
        path_uv = path_matrix[u_idx][v_idx]
        if not path_uv:
            # Should not happen since we took SCC, but as a fallback:
            continue
            
        if not full_path:
            full_path.extend(path_uv)
        else:
            full_path.extend(path_uv[1:])
            
        # Re-calculate actual exact float travel time using G_scc
        for k in range(len(path_uv)-1):
            n1 = path_uv[k]
            n2 = path_uv[k+1]
            if G_scc.is_multigraph():
                # Find min travel_time edge
                min_w = min([G_scc[n1][n2][key]['travel_time'] for key in G_scc[n1][n2]])
                total_time += min_w
            else:
                total_time += G_scc[n1][n2]['travel_time']
                
    return full_path, total_time

if __name__ == "__main__":
    import os
    import osmnx as ox
    
    graph_file = "khamovniki_drive.graphml"
    csv_file = "waste_data.csv"
    
    if os.path.exists(graph_file) and os.path.exists(csv_file):
        print("Loading graph...")
        G = ox.load_graphml(graph_file)
        
        print("Loading data...")
        df = pd.read_csv(csv_file)
        
        if 'Timestamp' in df.columns:
            latest_time = df['Timestamp'].max()
            df = df[df['Timestamp'] == latest_time].copy()
            print(f"Filtered for latest timestamp: {latest_time}")
            
        print("Solving VRP...")
        route, travel_time = solve_vrp(G, df)
        
        # Calculate physical distance along the route
        total_distance = 0.0
        for k in range(len(route)-1):
            n1 = route[k]
            n2 = route[k+1]
            if G.is_multigraph():
                min_w = min([G[n1][n2][key]['length'] for key in G[n1][n2]])
                total_distance += min_w
            else:
                total_distance += G[n1][n2]['length']
                
        print(f"Found optimal route with {len(route)} node hops.")
        print(f"Total distance: {total_distance:.2f} meters.")
        
        # Format travel time
        minutes = int(travel_time // 60)
        seconds = int(round(travel_time % 60))
        print(f"Estimated travel time: {travel_time:.2f} seconds ({minutes} min {seconds} sec).")
    else:
        print("Required files not found.")

