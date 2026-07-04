import unittest
import pandas as pd
from data_generator import generate_waste_data

class TestWasteDataGeneration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Генерируем выборку по всем 50 бакам для соответствия спецификации (Таблица 4.2)
        cls.df = generate_waste_data(num_bins=50, days=7)

    def test_fill_level_range(self):
        """Значения Fill_Level_Percent строго в диапазоне 0-100."""
        self.assertTrue((self.df['Fill_Level_Percent'] >= 0.0).all(), "Found values less than 0.0")
        self.assertTrue((self.df['Fill_Level_Percent'] <= 100.0).all(), "Found values greater than 100.0")

    def test_tidy_data_format(self):
        """Формат таблицы соответствует Tidy Data (нет широких форматов)."""
        expected_columns = ['Timestamp', 'Bin_ID', 'Latitude', 'Longitude', 'Zone_Type', 'Fill_Level_Percent']
        self.assertListEqual(list(self.df.columns), expected_columns)
        
        # В формате Tidy Data каждая переменная является столбцом, а каждое наблюдение - строкой.
        # Количество строк должно быть равно num_bins * количество временных меток.
        # Для 50 баков (согласно спецификации) и freq = '2h' (12 меток в день):
        # За 7 дней = 84 + 1 (начальная и конечная метка) = 85 временных меток.
        # Итого = 50 * 85 = 4250 строк.
        self.assertEqual(len(self.df), 4250)

    def test_no_missing_values(self):
        """Отсутствие пропусков (NaN) в сгенерированном датасете."""
        self.assertFalse(self.df.isnull().values.any(), "Dataset contains NaN values")

    def test_garbage_truck_arrival(self):
        """Проверка логики вывоза: для каждого Bin_ID должно существовать хотя бы одно значение Fill_Level_Percent == 0.0."""
        zero_fills = self.df[self.df['Fill_Level_Percent'] == 0.0]
        unique_bins_with_zeros = zero_fills['Bin_ID'].nunique()
        total_bins = self.df['Bin_ID'].nunique()
        self.assertEqual(unique_bins_with_zeros, total_bins, "Не все баки были очищены (0.0) в течение симуляции.")

if __name__ == '__main__':
    unittest.main()
