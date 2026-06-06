import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

import pandas as pd
import os
import osmnx as ox
import folium
from folium import plugins
from datetime import timedelta
import numpy as np

from simulator import run_simulation, calculate_average_rates
from data_generator import generate_waste_data
from graph_builder import get_or_create_graph
from vrp_solver import solve_vrp

def generate_map(G, df_solve, route, file_name, path_color, title_text, legend_desc):
    """
    Генерирует интерактивную карту маршрута с помощью Folium.
    """
    if df_solve is None or df_solve.empty:
        print(f"Нет данных для отрисовки карты {file_name}")
        return
        
    center_lat = df_solve['Latitude'].mean()
    center_lon = df_solve['Longitude'].mean()
    m = folium.Map(location=[center_lat, center_lon], zoom_start=14)
    
    # Отрисовка баков с цветовой кодировкой их реального уровня заполнения
    for _, row in df_solve.iterrows():
        fill = row.get('Actual_Fill_Level_Percent', row['Fill_Level_Percent'])
        
        # Определяем цвет по заполненности
        if fill < 40:
            color = 'green'
        elif fill >= 80:
            color = 'red'
        else:
            color = 'orange'
            
        # Был ли бак запланирован к вывозу в этом рейсе
        was_visited = (row['Fill_Level_Percent'] >= 40.0)
        radius = 8 if was_visited else 5
        opacity = 0.9 if was_visited else 0.4
        
        folium.CircleMarker(
            location=[row['Latitude'], row['Longitude']],
            radius=radius,
            color='black' if was_visited else color,
            weight=2 if was_visited else 1,
            fill=True,
            fill_color=color,
            fill_opacity=opacity,
            popup=f"Бак ID: {row['Bin_ID']}<br>Реальный уровень: {fill:.1f}%<br>Вывоз: {'Да' if was_visited else 'Нет'}"
        ).add_to(m)
        
    # Рисуем маршрут
    if route:
        route_coords = []
        for node in route:
            lat = G.nodes[node]['y']
            lon = G.nodes[node]['x']
            route_coords.append((lat, lon))
            
        # Добавляем маркер Депо (Старт)
        folium.Marker(
            location=route_coords[0],
            popup="<b>ДЕПО / СТАРТ</b>",
            icon=folium.Icon(color='black', icon='truck', prefix='fa')
        ).add_to(m)
        
        # Рисуем анимированную линию маршрута
        plugins.AntPath(
            locations=route_coords,
            delay=1200,
            weight=4,
            color=path_color,
            opacity=0.8,
            popup="Маршрут мусоровоза"
        ).add_to(m)
        
    # Добавляем легенду на карту
    legend_html = f'''
     <div style="position: fixed; 
                 bottom: 50px; left: 50px; width: auto; height: auto; 
                 border:2px solid grey; z-index:9999; font-size:14px;
                 background-color:white; opacity: 0.9; padding: 10px; border-radius: 5px;">
     <b>{title_text}</b><br>
     <i class="fa fa-circle" style="color:green"></i> &lt;40% (Мало мусора)<br>
     <i class="fa fa-circle" style="color:orange"></i> 40-80% (Средний уровень)<br>
     <i class="fa fa-circle" style="color:red"></i> &gt;80% (Критический уровень)<br>
     <span style="color:{path_color}; font-weight:bold;">—</span> {legend_desc}<br>
     <i>Крупные круги с черной обводкой — вывезенные контейнеры</i>
     </div>
     '''
     
    m.get_root().html.add_child(folium.Element(legend_html))
    m.save(file_name)
    print(f"Карта сохранена в {file_name}")

def main():
    print("Загрузка графа дорожной сети...")
    G = get_or_create_graph()
    
    # 1. Подготовка данных
    csv_file = "waste_data.csv"
    if not os.path.exists(csv_file):
        df_all = generate_waste_data(num_bins=50, days=14)
        df_all.to_csv(csv_file, index=False)
    else:
        df_all = pd.read_csv(csv_file)
        
    df_all['Timestamp'] = pd.to_datetime(df_all['Timestamp'])
    
    # Выделяем периоды
    start_date = df_all['Timestamp'].min()
    start_sim_time = start_date + timedelta(days=7)
    end_sim_time = df_all['Timestamp'].max()
    
    print("Генерация чистых данных накопления для точной симуляции...")
    df_raw = generate_waste_data(num_bins=50, days=14, start_date=start_date, simulate_emptying=False, cap_at_100=False)
    
    df_train = df_all[df_all['Timestamp'] < start_sim_time].copy()
    
    # Обучаем средние скорости заполнения баков
    average_rates = calculate_average_rates(df_train)
    
    # 2. Запускаем симуляции
    results = {}
    for strategy in ['Blind', 'Reactive', 'Predictive']:
        results[strategy] = run_simulation(strategy, G, df_all, df_raw, 
                                           start_sim_time, end_sim_time, average_rates)
        
    # 3. Генерация сравнительных графиков
    labels = ['Слепая логистика\n(Все баки)', 'Реактивная\n(Порог >= 70%)', 'Предиктивная\n(Прогноз на 24ч)']
    colors = ['#e74c3c', '#f39c12', '#2ecc71']
    
    # 3a. График пробега (distance_comparison.png)
    distances = [results['Blind']['total_distance_km'], 
                 results['Reactive']['total_distance_km'], 
                 results['Predictive']['total_distance_km']]
    
    plt.figure(figsize=(8, 6))
    bars_dist = plt.bar(labels, distances, color=colors)
    plt.ylabel('Суммарный пробег за неделю (км)', fontsize=12)
    plt.title('Сравнение суммарного пробега', fontsize=14, pad=15)
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    for bar in bars_dist:
        yval = bar.get_height()
        plt.text(bar.get_x() + bar.get_width()/2.0, yval + (max(distances)*0.02), 
                 f'{yval:.1f} км', ha='center', va='bottom', fontweight='bold')
    plt.ylim(0, max(distances) * 1.15 if max(distances) > 0 else 10.0)
    plt.tight_layout()
    plt.savefig("distance_comparison.png", dpi=300)
    plt.close()
    
    # 3b. График времени (time_comparison.png)
    times = [results['Blind']['total_time_min'], 
             results['Reactive']['total_time_min'], 
             results['Predictive']['total_time_min']]
             
    plt.figure(figsize=(8, 6))
    bars_time = plt.bar(labels, times, color=colors)
    plt.ylabel('Суммарное время в пути (мин)', fontsize=12)
    plt.title('Сравнение суммарного времени в пути', fontsize=14, pad=15)
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    for bar in bars_time:
        yval = bar.get_height()
        plt.text(bar.get_x() + bar.get_width()/2.0, yval + (max(times)*0.02), 
                 f'{yval:.1f} мин', ha='center', va='bottom', fontweight='bold')
    plt.ylim(0, max(times) * 1.15 if max(times) > 0 else 10.0)
    plt.tight_layout()
    plt.savefig("time_comparison.png", dpi=300)
    plt.close()
    
    # 3c. График переполнений (overflow_comparison.png)
    overflows = [results['Blind']['total_overflow_hours'], 
                 results['Reactive']['total_overflow_hours'], 
                 results['Predictive']['total_overflow_hours']]
                 
    plt.figure(figsize=(8, 6))
    bars_over = plt.bar(labels, overflows, color=colors)
    plt.ylabel('Суммарное время переполнения баков (часы)', fontsize=12)
    plt.title('Суммарное время переполнения контейнеров', fontsize=14, pad=15)
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    for bar in bars_over:
        yval = bar.get_height()
        plt.text(bar.get_x() + bar.get_width()/2.0, yval + (max(overflows)*0.02 + 0.5), 
                 f'{yval:.1f} ч', ha='center', va='bottom', fontweight='bold')
    plt.ylim(0, max(overflows) * 1.15 + 1.0 if max(overflows) > 0 else 5.0)
    plt.tight_layout()
    plt.savefig("overflow_comparison.png", dpi=300)
    plt.close()
    
    # 3d. Жизненный цикл контейнеров (bin_lifecycle_comparison.png)
    res_bins = df_train[df_train['Zone_Type'] == 'Residential']['Bin_ID'].unique()
    com_bins = df_train[df_train['Zone_Type'] == 'Commercial']['Bin_ID'].unique()
    
    bin_res = res_bins[0] if len(res_bins) > 0 else 'BIN_001'
    bin_com = com_bins[0] if len(com_bins) > 0 else 'BIN_002'
    
    fig, axes = plt.subplots(2, 1, figsize=(12, 8), sharex=True)
    
    # Жилой бак
    hist_reactive_res = results['Reactive']['history_df'][results['Reactive']['history_df']['Bin_ID'] == bin_res]
    hist_predictive_res = results['Predictive']['history_df'][results['Predictive']['history_df']['Bin_ID'] == bin_res]
    
    axes[0].plot(hist_reactive_res['Timestamp'], hist_reactive_res['Fill_Level_Percent'], 
                 label='Реактивная (порог 70%)', color='#e67e22', linestyle='--')
    axes[0].plot(hist_predictive_res['Timestamp'], hist_predictive_res['Fill_Level_Percent'], 
                 label='Предиктивная (прогноз)', color='#2ecc71', linewidth=2)
    axes[0].axhline(y=100.0, color='red', linestyle=':', label='Переполнение (100%)')
    axes[0].set_title(f'Жизненный цикл жилого контейнера ({bin_res})', fontsize=12)
    axes[0].set_ylabel('Заполнение (%)', fontsize=10)
    axes[0].legend(fontsize=9, loc='lower left')
    axes[0].grid(True, alpha=0.3)
    axes[0].set_ylim(0, 110)
    
    # Коммерческий бак
    hist_reactive_com = results['Reactive']['history_df'][results['Reactive']['history_df']['Bin_ID'] == bin_com]
    hist_predictive_com = results['Predictive']['history_df'][results['Predictive']['history_df']['Bin_ID'] == bin_com]
    
    axes[1].plot(hist_reactive_com['Timestamp'], hist_reactive_com['Fill_Level_Percent'], 
                 label='Реактивная (порог 70%)', color='#e67e22', linestyle='--')
    axes[1].plot(hist_predictive_com['Timestamp'], hist_predictive_com['Fill_Level_Percent'], 
                 label='Предиктивная (прогноз)', color='#2ecc71', linewidth=2)
    axes[1].axhline(y=100.0, color='red', linestyle=':', label='Переполнение (100%)')
    axes[1].set_title(f'Жизненный цикл коммерческого контейнера ({bin_com})', fontsize=12)
    axes[1].set_ylabel('Заполнение (%)', fontsize=10)
    axes[1].set_xlabel('Дата и время', fontsize=10)
    axes[1].legend(fontsize=9, loc='lower left')
    axes[1].grid(True, alpha=0.3)
    axes[1].set_ylim(0, 110)
    
    plt.tight_layout()
    plt.savefig('bin_lifecycle_comparison.png', dpi=300)
    plt.close()
    print("Графики сравнения успешно сохранены!")
    
    # 4. Отрисовка интерактивных карт для последнего рейса
    # Для наглядности слепого объезда используем уровни заполнения из реактивного сценария
    df_blind_visual = results['Blind']['last_df_solve'].copy()
    if not results['Reactive']['last_df_solve'].empty:
        df_blind_visual['Actual_Fill_Level_Percent'] = results['Reactive']['last_df_solve']['Actual_Fill_Level_Percent']
        
    generate_map(G, df_blind_visual, results['Blind']['last_route'], 
                 "route_map_blind.html", "red", 
                 "Слепая логистика (Полный объезд)", 
                 "Маршрут объезда всех контейнеров")
                 
    generate_map(G, results['Reactive']['last_df_solve'], results['Reactive']['last_route'], 
                 "route_map_smart.html", "blue", 
                 "Реактивная логистика (Порог >= 70%)", 
                 "Маршрут вывоза заполненных контейнеров")
                 
    generate_map(G, results['Predictive']['last_df_solve'], results['Predictive']['last_route'], 
                 "route_map_predictive.html", "green", 
                 "Предиктивная логистика (Прогноз заполнения)", 
                 "Оптимальный маршрут упреждающего вывоза")
                 
    # 5. Сравнение эффективности алгоритма маршрутизации по времени на последнем рейсе (comparison_chart.png)
    latest_time = df_all['Timestamp'].max()
    df_latest = df_all[df_all['Timestamp'] == latest_time].copy()
    
    # Для умной логистики теперь используем порог заполнения >= 70%
    df_smart = df_latest.copy()
    df_smart.loc[df_smart['Fill_Level_Percent'] < 70.0, 'Fill_Level_Percent'] = 0.0
    route_smart, time_smart = solve_vrp(G, df_smart)
    
    df_blind = df_latest.copy()
    df_blind['Fill_Level_Percent'] = 100.0
    route_blind, time_blind = solve_vrp(G, df_blind)
    
    time_blind_min = time_blind / 60.0
    time_smart_min = time_smart / 60.0
    
    labels_comp = ['Слепая логистика\n(Все баки)', 'Умная логистика\n(Баки >= 70%)']
    times_comp = [time_blind_min, time_smart_min]
    
    plt.figure(figsize=(8, 6))
    bars_comp = plt.bar(labels_comp, times_comp, color=['#e74c3c', '#2ecc71'])
    plt.ylabel('Суммарное время в пути (мин)', fontsize=12)
    plt.title('Эффективность алгоритма маршрутизации по времени', fontsize=14, pad=15)
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    
    for bar in bars_comp:
        yval = bar.get_height()
        plt.text(bar.get_x() + bar.get_width()/2.0, yval + (max(times_comp)*0.02), 
                 f'{yval:.1f} мин', ha='center', va='bottom', fontweight='bold', fontsize=11)
                 
    plt.ylim(0, max(times_comp) * 1.15 if max(times_comp) > 0 else 10.0)
    plt.tight_layout()
    plt.savefig("comparison_chart.png", dpi=300)
    plt.close()
    print("График эффективности алгоритма маршрутизации по времени сохранен!")

if __name__ == "__main__":
    main()
