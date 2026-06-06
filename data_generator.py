import pandas as pd
import numpy as np
from datetime import datetime, timedelta

def generate_waste_data(num_bins=50, days=14, start_date=None, simulate_emptying=True, cap_at_100=True):
    if start_date is None:
        start_date = datetime.now().replace(minute=0, second=0, microsecond=0)
        
    # Approximate bounding box for Khamovniki district in Moscow
    lat_min, lat_max = 55.7100, 55.7450
    lon_min, lon_max = 37.5500, 37.6000
    
    np.random.seed(42)
    
    # Generate bin info
    bins = []
    for i in range(1, num_bins + 1):
        bin_id = f"BIN_{i:03d}"
        lat = np.random.uniform(lat_min, lat_max)
        lon = np.random.uniform(lon_min, lon_max)
        zone_type = np.random.choice(['Residential', 'Commercial'])
        bins.append({
            'Bin_ID': bin_id,
            'Latitude': lat,
            'Longitude': lon,
            'Zone_Type': zone_type
        })
        
    bins_df = pd.DataFrame(bins)
    
    # Time series generation
    end_date = start_date + timedelta(days=days)
    timestamps = pd.date_range(start=start_date, end=end_date, freq='2h')
    
    records = []
    
    for _, bin_info in bins_df.iterrows():
        current_fill = 0.0
        for ts in timestamps:
            # Fill rate logic
            hour = ts.hour
            is_weekend = ts.weekday() >= 5
            
            base_rate = 1.5 # Base fill percentage per 2 hours
            
            if bin_info['Zone_Type'] == 'Residential':
                if is_weekend:
                    rate = base_rate * 2.5
                elif 18 <= hour <= 23:
                    rate = base_rate * 3.0
                else:
                    rate = base_rate * 0.5
            else: # Commercial
                if not is_weekend and 10 <= hour <= 17:
                    rate = base_rate * 4.0
                elif is_weekend:
                    rate = base_rate * 0.2
                else:
                    rate = base_rate * 0.5
                    
            # Add Gaussian noise
            noise = np.random.normal(0, 0.5)
            added_fill = max(0, rate + noise) # Cannot have negative addition
            
            current_fill += added_fill
            if cap_at_100:
                current_fill = min(100.0, current_fill) # Cap at 100%
            
            # Emptying logic: floating window from 05:00 to 07:00 morning if fill level >= 80%
            if simulate_emptying and 5 <= ts.hour <= 7 and current_fill >= 80.0:
                current_fill = 0.0

            
            records.append({
                'Timestamp': ts,
                'Bin_ID': bin_info['Bin_ID'],
                'Latitude': bin_info['Latitude'],
                'Longitude': bin_info['Longitude'],
                'Zone_Type': bin_info['Zone_Type'],
                'Fill_Level_Percent': current_fill
            })
            
    df = pd.DataFrame(records)
    return df

if __name__ == '__main__':
    df = generate_waste_data()
    df.to_csv('waste_data.csv', index=False)
    print("Data successfully generated and saved to waste_data.csv")
