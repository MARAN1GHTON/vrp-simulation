import pandas as pd
import numpy as np
import os
import osmnx as ox
import networkx as nx
from datetime import timedelta
from data_generator import generate_waste_data
from vrp_solver import solve_vrp, calculate_travel_time

def calculate_average_rates(train_df):
    """
    Вычисляет среднюю скорость заполнения в час для каждого бака
    на основе обучающей выборки (первые 7 дней).
    """
    rates = {}
    for bin_id in train_df['Bin_ID'].unique():
        bin_data = train_df[train_df['Bin_ID'] == bin_id].sort_values('Timestamp')
        # Разница между последовательными шагами
        diffs = bin_data['Fill_Level_Percent'].diff().values
        # Берем только положительные приращения (игнорируем сбросы при вывозе)
        pos_diffs = diffs[diffs > 0]
        # Всего часов в периоде
        t_min = pd.to_datetime(bin_data['Timestamp'].min())
        t_max = pd.to_datetime(bin_data['Timestamp'].max())
        total_hours = (t_max - t_min).total_seconds() / 3600.0
        
        rates[bin_id] = np.sum(pos_diffs) / total_hours if total_hours > 0 else 0.5
    return rates

def predict_fill_level(history_list, bin_id, current_time, forecast_horizon_hours=24, fallback_rate=0.75):
    """
    Прогнозирует уровень заполнения бака через forecast_horizon_hours часов
    на основе линейной регрессии текущего цикла (после последней очистки).
    """
    # Фильтруем историю по конкретному баку
    records = [r for r in history_list if r['Bin_ID'] == bin_id and r['Timestamp'] <= current_time]
    if not records:
        return 0.0
        
    # Сортируем по времени
    records = sorted(records, key=lambda r: r['Timestamp'])
    
    fill_levels = np.array([r['Fill_Level_Percent'] for r in records])
    timestamps = [r['Timestamp'] for r in records]
    
    # Находим последнюю очистку (резкое падение заполненности на 20% и более)
    reset_idx = 0
    for idx in range(1, len(fill_levels)):
        if fill_levels[idx] < fill_levels[idx-1] - 20.0:
            reset_idx = idx
            
    # Данные текущего цикла заполнения
    cycle_levels = fill_levels[reset_idx:]
    cycle_times = timestamps[reset_idx:]
    
    current_val = fill_levels[-1]
    
    if len(cycle_levels) < 3:
        # Недостаточно данных в текущем цикле для регрессии, используем средний темп
        pred_val = current_val + fallback_rate * forecast_horizon_hours
        return min(100.0, max(0.0, pred_val))
        
    # Переводим метки времени в часы относительно начала цикла
    t0 = pd.to_datetime(cycle_times[0])
    hours = np.array([(pd.to_datetime(t) - t0).total_seconds() / 3600.0 for t in cycle_times])
    
    try:
        # Линейная регрессия y = ax + b
        slope, intercept = np.polyfit(hours, cycle_levels, 1)
        slope = max(0.0, slope) # Скорость не может быть отрицательной
    except:
        slope = fallback_rate
        intercept = current_val - slope * hours[-1]
        
    # Прогнозируем значение
    current_hours = hours[-1]
    pred_hours = current_hours + forecast_horizon_hours
    pred_val = slope * pred_hours + intercept
    
    return min(100.0, max(0.0, pred_val))

def run_simulation(strategy, G, df_all, df_raw, start_sim_time, end_sim_time, average_rates, threshold=70.0):
    """
    Запускает имитационное моделирование сбора мусора для выбранной стратегии.
    """
    print(f"Запуск симуляции для стратегии: {strategy}...")
    
    # Фильтруем историю до начала симуляции
    history = df_all[df_all['Timestamp'] < start_sim_time].to_dict('records')
    for r in history:
        r['Timestamp'] = pd.to_datetime(r['Timestamp'])
        
    # Инициализируем текущие уровни заполнения баков из исходных данных на момент старта
    df_start = df_all[df_all['Timestamp'] == start_sim_time]
    current_levels = {row['Bin_ID']: row['Fill_Level_Percent'] for _, row in df_start.iterrows()}
    
    # Географические данные баков для создания новых записей
    bin_coords = {row['Bin_ID']: (row['Latitude'], row['Longitude'], row['Zone_Type']) 
                  for _, row in df_all.iterrows()}
    
    # Метрики
    total_distance_m = 0.0
    total_time_s = 0.0
    overflow_hours = {bin_id: 0.0 for bin_id in current_levels}
    
    last_route = []
    last_df_solve = pd.DataFrame()
    
    # Временные метки симуляции
    timestamps = sorted(df_raw[(df_raw['Timestamp'] >= start_sim_time) & 
                               (df_raw['Timestamp'] <= end_sim_time)]['Timestamp'].unique())
    timestamps = [pd.to_datetime(t) for t in timestamps]
    
    # Для построения графиков будем сохранять историю симулированных заполнений
    sim_history = []
    
    # Подготавливаем приращения
    df_raw_sorted = df_raw.sort_values(['Bin_ID', 'Timestamp'])
    df_raw_sorted['Timestamp'] = pd.to_datetime(df_raw_sorted['Timestamp'])
    
    # Вычисляем приращения для каждого шага
    raw_increments = {}
    for bin_id in current_levels:
        bin_raw = df_raw_sorted[df_raw_sorted['Bin_ID'] == bin_id]
        levels = bin_raw['Fill_Level_Percent'].values
        times = bin_raw['Timestamp'].values
        increments = {}
        for idx in range(len(times)):
            t = times[idx]
            if idx == 0:
                increments[t] = levels[idx]
            else:
                increments[t] = max(0.0, levels[idx] - levels[idx-1])
        raw_increments[bin_id] = increments
        
    # Цикл симуляции по времени
    for t_idx, current_t in enumerate(timestamps):
        # 1. Добавляем мусор за текущий двухчасовой шаг
        for bin_id in current_levels:
            inc = raw_increments[bin_id].get(current_t, 0.0)
            
            # Если бак уже переполнен (100%), накапливаем штрафные часы
            if current_levels[bin_id] >= 100.0:
                overflow_hours[bin_id] += 2.0 # Шаг равен 2 часам
                
            current_levels[bin_id] = min(100.0, current_levels[bin_id] + inc)
            
        # 2. Проверяем вывоз (только в 06:00 утра)
        is_collection_time = (current_t.hour == 6)
        
        visited_bins = []
        
        if is_collection_time:
            # Отбираем баки по правилам стратегии
            bins_to_visit = []
            
            for bin_id in current_levels:
                curr_val = current_levels[bin_id]
                
                if strategy == 'Blind':
                    # Вывозим все баки
                    bins_to_visit.append(bin_id)
                elif strategy == 'Reactive':
                    # Вывозим если сейчас заполнен на заданный порог и более
                    if curr_val >= threshold:
                        bins_to_visit.append(bin_id)
                elif strategy == 'Predictive':
                    # Вывозим если сейчас >= порога ИЛИ прогнозируем переполнение (>= 90%) завтра утром
                    avg_rate = average_rates.get(bin_id, 0.75)
                    pred_val = predict_fill_level(history, bin_id, current_t, 
                                                  forecast_horizon_hours=24, 
                                                  fallback_rate=avg_rate)
                    
                    if curr_val >= threshold or pred_val >= 90.0:
                        bins_to_visit.append(bin_id)
            
            if bins_to_visit:
                # Строим DataFrame для решателя VRP
                df_solve = []
                for b_id in current_levels:
                    lat, lon, z_type = bin_coords[b_id]
                    # Имитируем заполненность: 100% для вывозимых, 0% для игнорируемых
                    fill = 100.0 if b_id in bins_to_visit else 0.0
                    df_solve.append({
                        'Bin_ID': b_id,
                        'Latitude': lat,
                        'Longitude': lon,
                        'Fill_Level_Percent': fill,
                        'Actual_Fill_Level_Percent': current_levels[b_id],
                        'Timestamp': current_t
                    })
                df_solve_df = pd.DataFrame(df_solve)
                
                # Запускаем VRP Solver
                route, travel_time = solve_vrp(G, df_solve_df)
                
                if route:
                    total_time_s += travel_time
                    last_route = route
                    last_df_solve = df_solve_df.copy()
                    
                    # Считаем пройденное физическое расстояние
                    dist = 0.0
                    for k in range(len(route)-1):
                        n1, n2 = route[k], route[k+1]
                        if G.is_multigraph():
                            dist += min([G[n1][n2][key]['length'] for key in G[n1][n2]])
                        else:
                            dist += G[n1][n2]['length']
                    total_distance_m += dist
                    
                    # Сбрасываем заполненность всех запланированных к вывозу баков
                    for b_id in bins_to_visit:
                        current_levels[b_id] = 0.0
                        visited_bins.append(b_id)
                            
        # 3. Сохраняем состояние в историю для следующих шагов прогнозирования
        for bin_id in current_levels:
            lat, lon, z_type = bin_coords[bin_id]
            rec = {
                'Timestamp': current_t,
                'Bin_ID': bin_id,
                'Latitude': lat,
                'Longitude': lon,
                'Zone_Type': z_type,
                'Fill_Level_Percent': current_levels[bin_id]
            }
            history.append(rec)
            sim_history.append(rec)
            
        # Логируем ход симуляции посуточно
        if is_collection_time:
            print(f"  [{current_t.strftime('%Y-%m-%d %H:%M')}] Посещено баков: {len(visited_bins)}/{len(current_levels)}. Текущий пробег: {total_distance_m/1000.0:.2f} км")
            
    return {
        'total_distance_km': total_distance_m / 1000.0,
        'total_time_min': total_time_s / 60.0,
        'total_overflow_hours': sum(overflow_hours.values()),
        'history_df': pd.DataFrame(sim_history),
        'last_route': last_route,
        'last_df_solve': last_df_solve
    }

if __name__ == "__main__":
    from graph_builder import get_or_create_graph
    
    G = get_or_create_graph()
    
    # Загружаем базовые данные с вывозом для обучения
    csv_file = "waste_data.csv"
    if not os.path.exists(csv_file):
        df_all = generate_waste_data(num_bins=50, days=14)
        df_all.to_csv(csv_file, index=False)
    else:
        df_all = pd.read_csv(csv_file)
        
    df_all['Timestamp'] = pd.to_datetime(df_all['Timestamp'])
    
    # Определяем временные интервалы
    # Первые 7 дней — тренировочные, вторые 7 дней — симуляция
    start_date = df_all['Timestamp'].min()
    start_sim_time = start_date + timedelta(days=7)
    end_sim_time = df_all['Timestamp'].max()
    
    # Загружаем "чистые" данные без очисток для симуляции
    print("Генерация чистых данных накопления для точной симуляции...")
    df_raw = generate_waste_data(num_bins=50, days=14, start_date=start_date, simulate_emptying=False, cap_at_100=False)
    
    df_train = df_all[df_all['Timestamp'] < start_sim_time].copy()
    
    # Обучаем средние скорости
    average_rates = calculate_average_rates(df_train)
    
    # Запускаем симуляцию трех стратегий
    results = {}
    for strategy in ['Blind', 'Reactive', 'Predictive']:
        results[strategy] = run_simulation(strategy, G, df_all, df_raw, 
                                           start_sim_time, end_sim_time, average_rates)
        
    print("\n--- РЕЗУЛЬТАТЫ СРАВНЕНИЯ ---")
    for strategy, metrics in results.items():
        print(f"Стратегия {strategy}:")
        print(f"  Пробег: {metrics['total_distance_km']:.2f} км")
        print(f"  Время в пути: {metrics['total_time_min']:.2f} мин")
        print(f"  Суммарное время переполнения баков: {metrics['total_overflow_hours']:.1f} ч")
