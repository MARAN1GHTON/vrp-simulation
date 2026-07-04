import os
import math

# Run Pygame in headless mode (no window will open)
os.environ['SDL_VIDEODRIVER'] = 'dummy'
import pygame

def generate_flowchart():
    # Scale factor for Supersampling Anti-Aliasing (SSAA)
    # We render at 3x scale and downscale to 1x for crisp lines and text
    scale = 3
    
    # 1x Dimensions
    width_1x = 1000
    height_1x = 2160
    
    # 3x Dimensions
    width_3x = width_1x * scale
    height_3x = height_1x * scale
    
    pygame.init()
    
    # Create surface
    surface = pygame.Surface((width_3x, height_3x))
    
    # Color Palette (harmonious, modern, premium style)
    colors = {
        'bg': (255, 255, 255),                  # White background
        'terminal_fill': (240, 253, 244),       # Soft green
        'terminal_stroke': (22, 163, 74),       # Green border
        'process_fill': (239, 246, 255),        # Soft blue
        'process_stroke': (37, 99, 235),        # Blue border
        'decision_fill': (255, 251, 235),       # Soft amber
        'decision_stroke': (217, 119, 6),       # Amber border
        'subroutine_fill': (250, 245, 255),     # Soft purple
        'subroutine_stroke': (147, 51, 234),    # Purple border
        'cycle_fill': (240, 253, 250),          # Soft teal
        'cycle_stroke': (13, 148, 136),         # Teal border
        'line': (100, 116, 139),                # Slate grey for lines/arrows
        'text': (15, 23, 42)                    # Dark slate for text
    }
    
    surface.fill(colors['bg'])
    
    # Set up fonts with size scaled by 3
    # Try different font families to make sure it looks neat on Windows
    font_name = 'Segoe UI'
    font_bold_name = 'Segoe UI Semibold'
    
    # Check if Segoe UI is available, otherwise default to Arial
    available_fonts = pygame.font.get_fonts()
    if 'segoeui' not in available_fonts:
        font_name = 'Arial'
        font_bold_name = 'Arial'
        
    font_size = 13 * scale
    font = pygame.font.SysFont(font_name, font_size)
    font_bold = pygame.font.SysFont(font_bold_name, font_size, bold=True)
    font_label = pygame.font.SysFont(font_name, int(11 * scale))
    
    # Helper to wrap text
    def wrap_text(text, font_obj, max_width):
        paragraphs = text.split('\n')
        lines = []
        for p in paragraphs:
            words = p.split(' ')
            current_line = []
            for word in words:
                test_line = ' '.join(current_line + [word])
                tw, th = font_obj.size(test_line)
                if tw <= max_width:
                    current_line.append(word)
                else:
                    if current_line:
                        lines.append(' '.join(current_line))
                        current_line = [word]
                    else:
                        lines.append(word)
            if current_line:
                lines.append(' '.join(current_line))
        return lines

    # Helper to draw wrapped text centered at (cx, cy)
    def draw_text_centered(text, cx_scaled, cy_scaled, max_w_scaled, font_obj, color):
        lines = wrap_text(text, font_obj, max_w_scaled)
        line_height = font_obj.get_height()
        line_spacing = 3 * scale
        total_height = len(lines) * line_height + (len(lines) - 1) * line_spacing
        start_y = cy_scaled - total_height / 2
        
        for i, line in enumerate(lines):
            text_surf = font_obj.render(line, True, color)
            tw, th = text_surf.get_size()
            surface.blit(text_surf, (cx_scaled - tw / 2, start_y + i * (line_height + line_spacing)))

    # Drawing functions (all coordinate inputs are 1x, multiplied by scale internally)
    def draw_oval(cx, cy, w, h, text):
        # Scale coordinates
        cx_s, cy_s = cx * scale, cy * scale
        w_s, h_s = w * scale, h * scale
        x = cx_s - w_s / 2
        y = cy_s - h_s / 2
        
        rect = pygame.Rect(x, y, w_s, h_s)
        # Draw fill and stroke
        pygame.draw.rect(surface, colors['terminal_fill'], rect, border_radius=int(h_s / 2))
        pygame.draw.rect(surface, colors['terminal_stroke'], rect, width=int(2 * scale), border_radius=int(h_s / 2))
        
        # Draw text
        draw_text_centered(text, cx_s, cy_s, w_s - 30 * scale, font_bold, colors['text'])

    def draw_rect(cx, cy, w, h, text, is_subroutine=False):
        cx_s, cy_s = cx * scale, cy * scale
        w_s, h_s = w * scale, h * scale
        x = cx_s - w_s / 2
        y = cy_s - h_s / 2
        
        rect = pygame.Rect(x, y, w_s, h_s)
        
        fill_color = colors['subroutine_fill'] if is_subroutine else colors['process_fill']
        stroke_color = colors['subroutine_stroke'] if is_subroutine else colors['process_stroke']
        
        pygame.draw.rect(surface, fill_color, rect, border_radius=int(5 * scale))
        pygame.draw.rect(surface, stroke_color, rect, width=int(2 * scale), border_radius=int(5 * scale))
        
        if is_subroutine:
            # Subroutine side lines (GOST style)
            margin = int(10 * scale)
            pygame.draw.line(surface, stroke_color, (x + margin, y), (x + margin, y + h_s), int(2 * scale))
            pygame.draw.line(surface, stroke_color, (x + w_s - margin, y), (x + w_s - margin, y + h_s), int(2 * scale))
            padding = margin + 10 * scale
        else:
            padding = 15 * scale
            
        draw_text_centered(text, cx_s, cy_s, w_s - padding * 2, font, colors['text'])

    def draw_hexagon(cx, cy, w, h, text):
        cx_s, cy_s = cx * scale, cy * scale
        w_s, h_s = w * scale, h * scale
        x = cx_s - w_s / 2
        y = cy_s - h_s / 2
        
        # GOST preparation symbol hexagon corners
        p_margin = int(15 * scale)
        points = [
            (x + p_margin, y),
            (x + w_s - p_margin, y),
            (x + w_s, cy_s),
            (x + w_s - p_margin, y + h_s),
            (x + p_margin, y + h_s),
            (x, cy_s)
        ]
        
        pygame.draw.polygon(surface, colors['cycle_fill'], points)
        pygame.draw.polygon(surface, colors['cycle_stroke'], points, width=int(2 * scale))
        
        draw_text_centered(text, cx_s, cy_s, w_s - 35 * scale, font_bold, colors['text'])

    def draw_diamond(cx, cy, w, h, text):
        cx_s, cy_s = cx * scale, cy * scale
        w_s, h_s = w * scale, h * scale
        
        # 4 corners of diamond
        points = [
            (cx_s, cy_s - h_s / 2),  # Top
            (cx_s + w_s / 2, cy_s),  # Right
            (cx_s, cy_s + h_s / 2),  # Bottom
            (cx_s - w_s / 2, cy_s)   # Left
        ]
        
        pygame.draw.polygon(surface, colors['decision_fill'], points)
        pygame.draw.polygon(surface, colors['decision_stroke'], points, width=int(2 * scale))
        
        draw_text_centered(text, cx_s, cy_s, w_s - 50 * scale, font, colors['text'])

    def draw_arrow(p1, p2):
        # Scale coordinates
        x1, y1 = p1[0] * scale, p1[1] * scale
        x2, y2 = p2[0] * scale, p2[1] * scale
        
        dx = x2 - x1
        dy = y2 - y1
        length = math.hypot(dx, dy)
        
        if length == 0:
            return
            
        ux = dx / length
        uy = dy / length
        
        arrow_len = 8 * scale
        arrow_w = 4.5 * scale
        
        # Arrowhead points
        tip = (x2, y2)
        base_x = x2 - ux * arrow_len
        base_y = y2 - uy * arrow_len
        
        left_x = base_x - uy * arrow_w
        left_y = base_y + ux * arrow_w
        right_x = base_x + uy * arrow_w
        right_y = base_y - ux * arrow_w
        
        # Draw line up to the base of the arrowhead
        pygame.draw.line(surface, colors['line'], (x1, y1), (base_x, base_y), int(2 * scale))
        # Draw filled triangle for arrowhead
        pygame.draw.polygon(surface, colors['line'], [tip, (left_x, left_y), (right_x, right_y)])

    def draw_polyline(points, has_arrow=True):
        # Scale all points
        scaled_points = [(p[0] * scale, p[1] * scale) for p in points]
        
        # Draw segments
        for i in range(len(scaled_points) - 1):
            p1 = scaled_points[i]
            p2 = scaled_points[i+1]
            
            # If it's the last segment and we want an arrow
            if has_arrow and i == len(scaled_points) - 2:
                # Reuse draw_arrow with 1x coordinates
                draw_arrow(points[i], points[i+1])
            else:
                pygame.draw.line(surface, colors['line'], p1, p2, int(2 * scale))

    def draw_label(x, y, text, color=colors['decision_stroke']):
        x_s, y_s = x * scale, y * scale
        text_surf = font_label.render(text, True, color)
        surface.blit(text_surf, (x_s, y_s))

    # --- Flowchart Coordinates Setup ---
    # Center X
    cx = 450
    
    # 1. Start (Oval)
    draw_oval(cx, 80, 260, 60, "Начало шага симуляции t")
    draw_arrow((cx, 110), (cx, 160))
    
    # 2. Read History (Rect)
    draw_rect(cx, 195, 340, 70, "Чтение накопленной истории\nиз waste_data.csv")
    draw_arrow((cx, 230), (cx, 280))
    
    # 3. Cycle Start (Hexagon)
    draw_hexagon(cx, 310, 300, 60, "Цикл по контейнерам i = 1 ... M")
    draw_arrow((cx, 340), (cx, 395))
    
    # 4. Add Waste (Rect)
    draw_rect(cx, 430, 320, 70, "Добавление объема отходов\nза шаг Δt")
    draw_arrow((cx, 465), (cx, 510))
    
    # 5. Check Fill >= 100% (Diamond)
    draw_diamond(cx, 560, 260, 100, "Текущее заполнение\n≥ 100%?")
    
    # 5a. Penalty calculation (Rect) on YES branch
    draw_rect(780, 560, 280, 80, "Начисление штрафных часов\nпереполнения площадки")
    
    # YES branch arrows: Diamond (Right) -> 5a (Left)
    draw_arrow((cx + 130, 560), (780 - 140, 560))
    draw_label(cx + 140, 535, "Да")
    
    # Loop back from 5a: 5a (Right) -> x=950 -> y=310 -> Hexagon 3 (Right)
    draw_polyline([(780 + 140, 560), (950, 560), (950, 310), (cx + 150, 310)])
    
    # NO branch: Diamond (Bottom) -> y=630 -> x=950 -> y=310 -> Hexagon 3 (Right)
    draw_polyline([(cx, 610), (cx, 630), (950, 630), (950, 310)], has_arrow=False)
    draw_label(cx + 10, 612, "Нет")
    
    # Exit Loop 3: Hexagon 3 (Left) -> x=120 -> y=650 -> y=670 -> Enter Block 6
    draw_polyline([(cx - 150, 310), (120, 310), (120, 670), (cx, 670)])
    
    # 6. Check Time = 06:00 (Diamond)
    draw_diamond(cx, 720, 260, 100, "Текущее время = 06:00?")
    
    # 6a. Save stable state (Rect) on NO branch
    draw_rect(780, 720, 280, 80, "Сохранение стабильного состояния\nв историю")
    
    # NO branch arrows: Diamond (Right) -> 6a (Left)
    draw_arrow((cx + 130, 720), (780 - 140, 720))
    draw_label(cx + 145, 695, "Нет")
    
    # Loop from 6a all the way down to End (Block 14) along the right channel x=975
    draw_polyline([(780 + 140, 720), (975, 720), (975, 1940), (cx + 130, 1940)])
    
    # YES branch arrows: Diamond (Bottom) -> Block 7
    draw_arrow((cx, 770), (cx, 825))
    draw_label(cx + 10, 785, "Да")
    
    # 7. Subroutine predict_fill_level (Subroutine rect)
    draw_rect(cx, 860, 320, 70, "Вызов подпрограммы\npredict_fill_level", is_subroutine=True)
    draw_arrow((cx, 895), (cx, 950))
    
    # 7.5. OLS Regression (Rect)
    draw_rect(cx, 990, 360, 80, "Вычисление индивидуальных параметров\nOLS-регрессии по текущему\nциклу накопления")
    draw_arrow((cx, 1030), (cx, 1085))
    
    # 8. Check Condition L_curr >= 70% OR L_pred >= 90% (Diamond)
    draw_diamond(cx, 1140, 280, 110, "Условие:\nL_curr ≥ 70% ИЛИ L_pred ≥ 90%?")
    
    # 8a. Exclude container (Rect) on NO branch
    draw_rect(780, 1140, 280, 80, "Исключить контейнер из плана\nобслуживания на текущие сутки")
    
    # NO branch arrows: Diamond (Right) -> 8a (Left)
    draw_arrow((cx + 140, 1140), (780 - 140, 1140))
    draw_label(cx + 150, 1115, "Нет")
    
    # YES branch arrows: Diamond (Bottom) -> 8b
    draw_arrow((cx, 1195), (cx, 1245))
    draw_label(cx + 10, 1205, "Да")
    
    # 8b. Add to active set (Rect)
    draw_rect(cx, 1285, 340, 80, "Добавить ID контейнера\nво множество активных\nвершин V_active")
    
    # Merge paths:
    # 8a (Bottom) -> y=1355 -> x=cx -> Enter Block 9
    draw_polyline([(780, 1180), (780, 1355), (cx, 1355)], has_arrow=False)
    
    # 8b (Bottom) -> Enter Block 9
    draw_arrow((cx, 1325), (cx, 1395))
    
    # 9. SCC (Rect)
    draw_rect(cx, 1435, 340, 80, "Выделение сильно связных\nкомпонент (SCC) дорожного\nграфа Хамовников")
    draw_arrow((cx, 1475), (cx, 1520))
    
    # 10. Dijkstra (Rect)
    draw_rect(cx, 1565, 360, 90, "Многократный запуск алгоритма Дейкстры\nдля формирования асимметричной матрицы\nвременных стоимостей N x N")
    draw_arrow((cx, 1610), (cx, 1660))
    
    # 11. OR-Tools ATSP (Rect)
    draw_rect(cx, 1710, 360, 100, "Инициализация модели ATSP\nв Google OR-Tools и запуск\nGuided Local Search с функцией\nштрафования дуг")
    draw_arrow((cx, 1760), (cx, 1810))
    
    # 12. Gen Node_ID & empty levels (Rect)
    draw_rect(cx, 1855, 360, 90, "Генерация последовательности Node_ID,\nобнуление уровней заполнения\nвывезенных баков до 0%")
    draw_arrow((cx, 1900), (cx, 1945))
    
    # 13. Export GIS (Rect)
    draw_rect(cx, 1985, 340, 80, "Экспорт ГИС-карт (Folium)\nи аналитических графиков (Matplotlib)")
    draw_arrow((cx, 2025), (cx, 2070))
    
    # 14. End (Oval)
    draw_oval(cx, 2100, 260, 60, "Конец шага симуляции")
    
    # Adjust final height of height_1x dynamically if needed:
    # Here the lowest coordinate is y = 2100 + 30 = 2130.
    # So we need to increase height_1x to 2160, and height_3x to 2160 * 3.
    
    # Let's crop/resize if necessary or just write it out.
    # Actually, we can resize the surface before saving.
    # But since height_3x was set to 2050 * 3 = 6150, and 2130 * 3 = 6390,
    # let's modify the script to make sure the surface height is exactly 2160 * 3 = 6480.
    
    return surface

def main():
    # We will instantiate the surface and resize it at the end to make it high-quality
    # Let's adjust height to be 2160
    scale = 3
    surf = generate_flowchart()
    
    # Since we drew elements up to y=2130, let's make sure the surface height matches.
    # Let's create the final 1x surface
    target_w = 1000
    target_h = 2160
    
    print("Scaling down using smoothscale (SSAA)...")
    scaled_surf = pygame.transform.smoothscale(surf, (target_w, target_h))
    
    output_path = os.path.join("c:\\Users\\Amininmus\\Desktop\\Antigravity\\University\\magistracy", "flowchart.png")
    pygame.image.save(scaled_surf, output_path)
    print(f"Flowchart successfully saved to {output_path}")

if __name__ == "__main__":
    main()
