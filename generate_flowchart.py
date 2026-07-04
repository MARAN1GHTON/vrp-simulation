import os

def create_flowchart_svg():
    # Grid and layout settings
    svg_w = 900
    svg_h = 1700
    
    # Color palette
    colors = {
        'bg': '#ffffff',
        'terminal_fill': '#f0fdf4',   # Soft green
        'terminal_stroke': '#16a34a',
        'process_fill': '#eff6ff',    # Soft blue
        'process_stroke': '#2563eb',
        'decision_fill': '#fffbeb',   # Soft amber
        'decision_stroke': '#d97706',
        'subroutine_fill': '#faf5ff', # Soft purple
        'subroutine_stroke': '#9333ea',
        'cycle_fill': '#f0fdfa',      # Soft teal
        'cycle_stroke': '#0d9488',
        'line': '#64748b',            # Slate grey
        'text': '#0f172a'             # Dark slate
    }

    svg_content = []
    
    # Header
    svg_content.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {svg_w} {svg_h}" width="100%" height="100%" style="background-color: {colors["bg"]}; font-family: system-ui, -apple-system, sans-serif;">')
    
    # Definitions (markers for arrows)
    svg_content.append('''  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#64748b" />
    </marker>
  </defs>''')

    # Helper function to wrap text
    def wrap_text(text, max_chars=35):
        words = text.split(' ')
        lines = []
        current_line = []
        for word in words:
            if '\n' in word:
                parts = word.split('\n')
                current_line.append(parts[0])
                lines.append(' '.join(current_line))
                current_line = [parts[1]]
            elif len(' '.join(current_line + [word])) <= max_chars:
                current_line.append(word)
            else:
                lines.append(' '.join(current_line))
                current_line = [word]
        if current_line:
            lines.append(' '.join(current_line))
        return lines

    # Drawing helper functions
    def draw_oval(cx, cy, w, h, text, id_num):
        x = cx - w/2
        y = cy - h/2
        svg_content.append(f'  <!-- Block {id_num}: Oval -->')
        svg_content.append(f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h/2}" ry="{h/2}" fill="{colors["terminal_fill"]}" stroke="{colors["terminal_stroke"]}" stroke-width="2" />')
        
        lines = wrap_text(text)
        line_height = 15
        start_y = cy - (len(lines) - 1) * line_height / 2 + 4
        for i, line in enumerate(lines):
            ly = start_y + i * line_height
            svg_content.append(f'  <text x="{cx}" y="{ly}" text-anchor="middle" fill="{colors["text"]}" font-size="12" font-weight="bold">{line}</text>')

    def draw_rect(cx, cy, w, h, text, id_num):
        x = cx - w/2
        y = cy - h/2
        svg_content.append(f'  <!-- Block {id_num}: Rectangle -->')
        svg_content.append(f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" ry="4" fill="{colors["process_fill"]}" stroke="{colors["process_stroke"]}" stroke-width="2" />')
        
        lines = wrap_text(text)
        line_height = 15
        start_y = cy - (len(lines) - 1) * line_height / 2 + 4
        for i, line in enumerate(lines):
            ly = start_y + i * line_height
            svg_content.append(f'  <text x="{cx}" y="{ly}" text-anchor="middle" fill="{colors["text"]}" font-size="12">{line}</text>')

    def draw_subroutine(cx, cy, w, h, text, id_num):
        x = cx - w/2
        y = cy - h/2
        svg_content.append(f'  <!-- Block {id_num}: Subroutine -->')
        svg_content.append(f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="2" fill="{colors["subroutine_fill"]}" stroke="{colors["subroutine_stroke"]}" stroke-width="2" />')
        # Double side lines for subroutine (GOST style)
        svg_content.append(f'  <line x1="{x+10}" y1="{y}" x2="{x+10}" y2="{y+h}" stroke="{colors["subroutine_stroke"]}" stroke-width="2" />')
        svg_content.append(f'  <line x1="{x+w-10}" y1="{y}" x2="{x+w-10}" y2="{y+h}" stroke="{colors["subroutine_stroke"]}" stroke-width="2" />')
        
        lines = wrap_text(text)
        line_height = 15
        start_y = cy - (len(lines) - 1) * line_height / 2 + 4
        for i, line in enumerate(lines):
            ly = start_y + i * line_height
            svg_content.append(f'  <text x="{cx}" y="{ly}" text-anchor="middle" fill="{colors["text"]}" font-size="12" font-weight="600">{line}</text>')

    def draw_hexagon(cx, cy, w, h, text, id_num):
        x = cx - w/2
        y = cy - h/2
        svg_content.append(f'  <!-- Block {id_num}: Hexagon (Cycle) -->')
        # GOST 19.701-90 preparation symbol (hexagon)
        points = f"{x+15},{y} {x+w-15},{y} {x+w},{cy} {x+w-15},{y+h} {x+15},{y+h} {x},{cy}"
        svg_content.append(f'  <polygon points="{points}" fill="{colors["cycle_fill"]}" stroke="{colors["cycle_stroke"]}" stroke-width="2" />')
        
        lines = wrap_text(text)
        line_height = 15
        start_y = cy - (len(lines) - 1) * line_height / 2 + 4
        for i, line in enumerate(lines):
            ly = start_y + i * line_height
            svg_content.append(f'  <text x="{cx}" y="{ly}" text-anchor="middle" fill="{colors["text"]}" font-size="12" font-weight="600">{line}</text>')

    def draw_diamond(cx, cy, w, h, text, id_num):
        x = cx - w/2
        y = cy - h/2
        svg_content.append(f'  <!-- Block {id_num}: Diamond -->')
        points = f"{cx},{y} {cx+w/2},{cy} {cx},{y+h} {cx-w/2},{cy}"
        svg_content.append(f'  <polygon points="{points}" fill="{colors["decision_fill"]}" stroke="{colors["decision_stroke"]}" stroke-width="2" />')
        
        lines = wrap_text(text)
        line_height = 14
        start_y = cy - (len(lines) - 1) * line_height / 2 + 4
        for i, line in enumerate(lines):
            ly = start_y + i * line_height
            svg_content.append(f'  <text x="{cx}" y="{ly}" text-anchor="middle" fill="{colors["text"]}" font-size="11">{line}</text>')

    def draw_line(x1, y1, x2, y2, arrow=True):
        marker = ' marker-end="url(#arrow)"' if arrow else ''
        svg_content.append(f'  <line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{colors["line"]}" stroke-width="2"{marker} />')

    def draw_polyline(points, arrow=True):
        marker = ' marker-end="url(#arrow)"' if arrow else ''
        points_str = ' '.join([f"{p[0]},{p[1]}" for p in points])
        svg_content.append(f'  <polyline points="{points_str}" fill="none" stroke="{colors["line"]}" stroke-width="2"{marker} />')

    def draw_text(x, y, text, anchor="start", color=None, font_weight="normal"):
        c = color if color else colors['text']
        svg_content.append(f'  <text x="{x}" y="{y}" text-anchor="{anchor}" fill="{c}" font-size="11" font-weight="{font_weight}">{text}</text>')

    # Coordinates mapping
    # Center X = 400
    # Left channel X = 150
    # Right channel X = 650
    # Loop back channel X = 820
    cx = 400
    
    # Draw Blocks
    draw_oval(cx, 50, 200, 50, "Начало шага симуляции t", 1)
    draw_line(cx, 75, cx, 105)
    
    draw_rect(cx, 140, 260, 70, "Чтение накопленной истории из waste_data.csv", 2)
    draw_line(cx, 175, cx, 200)
    
    draw_hexagon(cx, 230, 240, 60, "Цикл по контейнерам i = 1 ... M", 3)
    draw_line(cx, 260, cx, 285)
    
    draw_rect(cx, 320, 260, 70, "Добавление объема отходов за шаг Δt", 4)
    draw_line(cx, 355, cx, 370)
    
    draw_diamond(cx, 420, 220, 100, "Текущее заполнение >= 100%?", 5)
    
    # YES branch of Block 5
    draw_line(cx + 110, 420, 515, 420)
    draw_text(520, 415, "Да", color=colors['decision_stroke'], font_weight="bold")
    draw_rect(650, 420, 240, 70, "Начисление штрафных часов переполнения площадки", "5a")
    
    # Loop back lines
    # From 5a to right and up
    draw_polyline([(770, 420), (820, 420), (820, 230), (cx + 120, 230)])
    
    # NO branch of Block 5
    draw_polyline([(cx, 470), (cx, 490), (820, 490), (820, 230)], arrow=False)
    draw_text(cx + 10, 485, "Нет", color=colors['decision_stroke'], font_weight="bold")
    
    # Exit cycle 3 (bottom-left of hexagon to left channel and down)
    draw_polyline([(cx - 120, 230), (150, 230), (150, 510), (cx, 510)])
    
    draw_diamond(cx, 580, 220, 100, "Текущее время = 06:00?", 6)
    
    # NO branch of Block 6
    draw_line(cx + 110, 580, 520, 580)
    draw_text(525, 575, "Нет", color=colors['decision_stroke'], font_weight="bold")
    draw_rect(650, 580, 240, 70, "Сохранение стабильного состояния в историю", "6a")
    # Line from 6a all the way down to End (Block 14)
    draw_polyline([(770, 580), (850, 580), (850, 1580), (cx + 100, 1580)])
    
    # YES branch of Block 6
    draw_line(cx, 630, cx, 665)
    draw_text(cx + 10, 650, "Да", color=colors['decision_stroke'], font_weight="bold")
    
    draw_subroutine(cx, 700, 260, 70, "Вызов подпрограммы predict_fill_level", 7)
    draw_line(cx, 735, cx, 755)
    
    draw_rect(cx, 790, 280, 70, "Вычисление индивидуальных параметров OLS-регрессии по текущему циклу накопления", "7.5")
    draw_line(cx, 825, cx, 850)
    
    draw_diamond(cx, 900, 220, 100, "Условие: L_curr >= 70% ИЛИ L_pred >= 90%?", 8)
    
    # NO branch of Block 8
    draw_line(cx + 110, 900, 520, 900)
    draw_text(525, 895, "Нет", color=colors['decision_stroke'], font_weight="bold")
    draw_rect(650, 900, 240, 70, "Исключить контейнер из плана обслуживания на текущие сутки", "8a")
    # Connect 8a to merge point below 8b
    draw_polyline([(770, 900), (790, 900), (790, 1045), (cx, 1045)])
    
    # YES branch of Block 8
    draw_line(cx, 950, cx, 955)
    draw_text(cx + 10, 962, "Да", color=colors['decision_stroke'], font_weight="bold")
    
    draw_rect(cx, 990, 260, 70, "Добавить ID контейнера во множество активных вершин V_active", "8b")
    draw_line(cx, 1025, cx, 1065) # Merges automatically at top of 9
    
    draw_rect(cx, 1100, 260, 70, "Выделение сильно связных компонент (SCC) дорожного графа Хамовников", 9)
    draw_line(cx, 1135, cx, 1155)
    
    draw_rect(cx, 1190, 280, 70, "Многократный запуск алгоритма Дейкстры для формирования асимметричной матрицы временных стоимостей N x N", 10)
    draw_line(cx, 1225, cx, 1255)
    
    draw_rect(cx, 1295, 280, 80, "Инициализация модели ATSP в Google OR-Tools и запуск Guided Local Search с функцией штрафования дуг", 11)
    draw_line(cx, 1335, cx, 1365)
    
    draw_rect(cx, 1400, 280, 70, "Генерация последовательности Node_ID, обнуление уровней заполнения вывезенных баков до 0%", 12)
    draw_line(cx, 1435, cx, 1455)
    
    draw_rect(cx, 1490, 260, 70, "Экспорт ГИС-карт (Folium) и аналитических графиков (Matplotlib)", 13)
    draw_line(cx, 1525, cx, 1555)
    
    draw_oval(cx, 1580, 200, 50, "Конец шага симуляции", 14)
    
    svg_content.append('</svg>')
    
    # Write to file
    svg_filepath = os.path.join("c:\\Users\\Amininmus\\Desktop\\Antigravity\\University\\magistracy", "flowchart.svg")
    with open(svg_filepath, "w", encoding="utf-8") as f:
        f.write('\n'.join(svg_content))
    print(f"Flowchart successfully saved to {svg_filepath}")

if __name__ == "__main__":
    create_flowchart_svg()
