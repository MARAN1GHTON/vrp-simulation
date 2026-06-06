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
        print(f"Loading graph from {GRAPH_FILE}...")
        G = ox.load_graphml(GRAPH_FILE)
    else:
        print("Downloading graph for Khamovniki District...")
        G = ox.graph_from_place("Khamovniki District, Moscow, Russia", network_type='drive')
        ox.save_graphml(G, GRAPH_FILE)
        print(f"Graph saved to {GRAPH_FILE}")
    return G

def snap_coordinates_to_graph(G, df):
    """
    Привязка координат к графу.
    Принимает DataFrame с колонками Latitude и Longitude.
    Возвращает список ID ближайших узлов графа.
    """
    if 'Longitude' not in df.columns or 'Latitude' not in df.columns:
        raise ValueError("DataFrame must contain 'Latitude' and 'Longitude' columns.")
    
    lons = df['Longitude'].tolist()
    lats = df['Latitude'].tolist()
    nearest_nodes = ox.distance.nearest_nodes(G, X=lons, Y=lats)
    return nearest_nodes

if __name__ == "__main__":
    print("Initializing map engine...")
    G = get_or_create_graph()
    print(f"Graph loaded with {len(G.nodes)} nodes and {len(G.edges)} edges.")
    
    csv_file = "waste_data.csv"
    if os.path.exists(csv_file):
        df = pd.read_csv(csv_file)
        print(f"Loaded {len(df)} records from {csv_file}")
        nodes = snap_coordinates_to_graph(G, df)
        df['Node_ID'] = nodes
        print("Successfully snapped coordinates to graph. Sample:")
        print(df[['Bin_ID', 'Latitude', 'Longitude', 'Node_ID']].head())
    else:
        print(f"File {csv_file} not found.")
