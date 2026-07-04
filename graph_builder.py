import os
import osmnx as ox
import pandas as pd

GRAPH_FILE = "khamovniki_drive.graphml"

def get_or_create_graph():
    """
    Загружает дорожную сеть района Хамовники.
    Если файл khamovniki_drive.graphml существует, загружает его.
    В противном случае скачивает через API и сохраняет локально.
    """
    if os.path.exists(GRAPH_FILE):
        print(f"Загрузка графа из {GRAPH_FILE}...")
        G = ox.load_graphml(GRAPH_FILE)
    else:
        print("Скачивание графа для района Хамовники...")
        G = ox.graph_from_place("Khamovniki District, Moscow, Russia", network_type='drive')
        ox.save_graphml(G, GRAPH_FILE)
        print(f"Граф сохранен в {GRAPH_FILE}")
    return G

def snap_coordinates_to_graph(G, df):
    """
    Привязка координат к графу.
    Принимает DataFrame с колонками Latitude и Longitude.
    Возвращает список ID ближайших узлов графа.
    """
    if 'Longitude' not in df.columns or 'Latitude' not in df.columns:
        raise ValueError("DataFrame должен содержать столбцы 'Latitude' и 'Longitude'.")
    
    lons = df['Longitude'].tolist()
    lats = df['Latitude'].tolist()
    nearest_nodes = ox.distance.nearest_nodes(G, X=lons, Y=lats)
    return nearest_nodes

if __name__ == "__main__":
    print("Инициализация картографического движка...")
    G = get_or_create_graph()
    print(f"Граф загружен с {len(G.nodes)} узлами и {len(G.edges)} ребрами.")
    
    csv_file = "waste_data.csv"
    if os.path.exists(csv_file):
        df = pd.read_csv(csv_file)
        print(f"Загружено {len(df)} записей из {csv_file}")
        nodes = snap_coordinates_to_graph(G, df)
        df['Node_ID'] = nodes
        print("Координаты успешно привязаны к графу. Пример:")
        print(df[['Bin_ID', 'Latitude', 'Longitude', 'Node_ID']].head())
    else:
        print(f"Файл {csv_file} не найден.")
