import networkx as nx
import pandas as pd
from ortools.constraint_solver import routing_enums_pb2
from ortools.constraint_solver import pywrapcp

def calculate_travel_time(length, highway_type, hour, is_weekend):
    """
    Рассчитывает время в пути для сегмента дороги в секундах.
    - length: расстояние в метрах
    - highway_type: тип дороги OSM (может быть строкой или списком строк)
    - hour: час дня (0-23)
    - is_weekend: логическое значение, указывающее, является ли день выходным
    """
    if isinstance(highway_type, list):
        is_primary_secondary = any(h in ['primary', 'secondary'] for h in highway_type)
    else:
        is_primary_secondary = (highway_type in ['primary', 'secondary'])

    # Базовая скорость (V_base) в км/ч
    if is_primary_secondary:
        v_base = 50.0
    else:
        v_base = 20.0

    # Коэффициент трафика (K_traffic)
    if hour >= 23 or hour < 6:
        # Ночное время (23:00 - 06:00)
        k_traffic = 1.0
    elif not is_weekend and ((8 <= hour < 10) or (17 <= hour < 19)):
        # Часы пик в будние дни
        if is_primary_secondary:
            k_traffic = 0.15
        else:
            k_traffic = 0.7
    else:
        # Дневное время вне пиковых нагрузок и выходные
        k_traffic = 0.6

    # Перевод скорости из км/ч в м/с
    speed_mps = (v_base * k_traffic) / 3.6
    if speed_mps <= 0:
        speed_mps = 20.0 / 3.6

    return length / speed_mps


def solve_vrp(G, df):
    """
    Решает задачу маршрутизации транспортных средств (VRP) для сбора мусора с использованием Google OR-Tools.
    - Извлекает наибольшую компоненту сильной связности (SCC), чтобы избежать изолированных узлов.
    - Отфильтровывает баки с уровнем заполнения < 40%.
    - Привязывает баки к узлам графа внутри SCC.
    - Выбирает крайний узел в качестве депо на основе минимальной степени.
    - Строит асимметричную матрицу времени в пути с помощью алгоритма Дейкстры.
    - Решает ATSP с использованием OR-Tools.
    Возвращает: (route_node_ids, total_travel_time_seconds)
    """
    # 1. Извлечение наибольшей компоненты сильной связности
    if G.is_directed():
        scc = max(nx.strongly_connected_components(G), key=len)
    else:
        scc = max(nx.connected_components(G), key=len)
    G_scc = G.subgraph(scc).copy()
    
    # 2. Отфильтровываем баки, которые заполнены менее чем на 40%
    df_filtered = df[df['Fill_Level_Percent'] >= 40].copy()
    
    if df_filtered.empty:
        return [], 0.0
        
    # 3. Привязка координат к узлам графа (только в SCC)
    from graph_builder import snap_coordinates_to_graph
    bin_nodes = snap_coordinates_to_graph(G_scc, df_filtered)
    
    # 4. Выбор крайнего узла в качестве виртуального Депо из SCC
    degrees = dict(G_scc.degree())
    if not degrees:
        return [], 0.0
    depot = min(degrees.keys(), key=lambda n: (degrees[n], str(n)))
    
    # Извлечение временного контекста из df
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

    # 4b. Динамический расчет весов: установка атрибута travel_time на ребрах G_scc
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

    # 5. Построение ориентированной асимметричной матрицы времени в пути и путей с помощью алгоритма Дейкстры
    nodes_to_visit = list(set([depot] + list(bin_nodes)))
    n = len(nodes_to_visit)
    
    if n == 1:
        return [depot], 0.0
        
    node_to_idx = {node: i for i, node in enumerate(nodes_to_visit)}
    
    # Инициализация матрицы большими временами
    INF = int(1e9)
    time_matrix = [[INF] * n for _ in range(n)]
    path_matrix = [[[] for _ in range(n)] for _ in range(n)]
    
    for i, u in enumerate(nodes_to_visit):
        lengths, paths = nx.single_source_dijkstra(G_scc, u, weight='travel_time')
        for j, v in enumerate(nodes_to_visit):
            if v in lengths:
                # OR-Tools ожидает целочисленные затраты
                time_matrix[i][j] = int(round(lengths[v]))
                path_matrix[i][j] = paths[v]
            if i == j:
                time_matrix[i][j] = 0
                
    # 6. Решение VRP с помощью OR-Tools
    depot_idx = node_to_idx[depot]
    
    manager = pywrapcp.RoutingIndexManager(n, 1, depot_idx)
    routing = pywrapcp.RoutingModel(manager)
    
    def time_callback(from_index, to_index):
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return time_matrix[from_node][to_node]
        
    transit_callback_index = routing.RegisterTransitCallback(time_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)
    
    # Настройка параметров поиска
    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC)
    search_parameters.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH)
    search_parameters.time_limit.seconds = 5 # Добавляем лимит времени для безопасности
    
    # Решение
    solution = routing.SolveWithParameters(search_parameters)
    
    if not solution:
        return [], 0.0
        
    # 7. Восстановление полного пути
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
            # Этого не должно случиться, так как мы взяли SCC, но в качестве резервного варианта:
            continue
            
        if not full_path:
            full_path.extend(path_uv)
        else:
            full_path.extend(path_uv[1:])
            
        # Пересчет фактического точного времени в пути с плавающей запятой с использованием G_scc
        for k in range(len(path_uv)-1):
            n1 = path_uv[k]
            n2 = path_uv[k+1]
            if G_scc.is_multigraph():
                # Поиск ребра с минимальным временем в пути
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
        print("Загрузка графа...")
        G = ox.load_graphml(graph_file)
        
        print("Загрузка данных...")
        df = pd.read_csv(csv_file)
        
        if 'Timestamp' in df.columns:
            latest_time = df['Timestamp'].max()
            df = df[df['Timestamp'] == latest_time].copy()
            print(f"Отфильтровано по последней временной метке: {latest_time}")
            
        print("Решение VRP...")
        route, travel_time = solve_vrp(G, df)
        
        # Вычисление физического расстояния по маршруту
        total_distance = 0.0
        for k in range(len(route)-1):
            n1 = route[k]
            n2 = route[k+1]
            if G.is_multigraph():
                min_w = min([G[n1][n2][key]['length'] for key in G[n1][n2]])
                total_distance += min_w
            else:
                total_distance += G[n1][n2]['length']
                
        print(f"Найден оптимальный маршрут с {len(route)} узлами.")
        print(f"Общее расстояние: {total_distance:.2f} метров.")
        
        # Форматирование времени в пути
        minutes = int(travel_time // 60)
        seconds = int(round(travel_time % 60))
        print(f"Расчетное время в пути: {travel_time:.2f} секунд ({minutes} мин {seconds} сек).")
    else:
        print("Необходимые файлы не найдены.")

