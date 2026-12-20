"""Построение графа переходов в HTML/SVG средствами стандартной библиотеки."""
from collections import defaultdict
from html import escape
import math
from pathlib import Path
import webbrowser


def draw_graph(automaton, path, open_browser=True):
    count = len(automaton.states)
    radius = max(180, count * 32)
    size = 2 * radius + 220
    center = size / 2
    positions = {q: (center + radius * math.cos(2 * math.pi * i / count - math.pi / 2),
                     center + radius * math.sin(2 * math.pi * i / count - math.pi / 2))
                 for i, q in enumerate(automaton.states)}
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" '
             'role="img" aria-label="Граф переходов конечного автомата">',
             '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" '
             'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
             '<path d="M 0 0 L 10 5 L 0 10 z" fill="#475569"/></marker></defs>']
    edges = defaultdict(list)
    for q, row in automaton.transitions.items():
        for symbol, targets in row.items():
            for target in sorted(targets):
                edges[q, target].append(symbol or 'ε')
    for (q, target), symbols in edges.items():
        x, y = positions[q]
        tx, ty = positions[target]
        if q == target:
            path_data = f'M {x-16} {y-24} C {x-75} {y-105}, {x+75} {y-105}, {x+16} {y-24}'
            lx, ly = x, y - 85
        else:
            dx, dy = tx - x, ty - y
            distance = math.hypot(dx, dy)
            ux, uy = dx / distance, dy / distance
            bend = 35
            cx, cy = (x + tx) / 2 - uy * bend, (y + ty) / 2 + ux * bend
            start_length = math.hypot(cx-x, cy-y)
            end_length = math.hypot(tx-cx, ty-cy)
            sx, sy = x + 30*(cx-x)/start_length, y + 30*(cy-y)/start_length
            ex, ey = tx - 32*(tx-cx)/end_length, ty - 32*(ty-cy)/end_length
            path_data = f'M {sx} {sy} Q {cx} {cy} {ex} {ey}'
            lx, ly = (sx + 2*cx + ex)/4, (sy + 2*cy + ey)/4 - 7
        parts.append(f'<path d="{path_data}" fill="none" stroke="#475569" stroke-width="1.7" marker-end="url(#arrow)"/>')
        parts.append(f'<text x="{lx}" y="{ly}" text-anchor="middle" class="edge">{escape(", ".join(symbols))}</text>')
    for q, (x, y) in positions.items():
        parts.append(f'<circle cx="{x}" cy="{y}" r="28" fill="white" stroke="#1e293b" stroke-width="2"/>')
        if q in automaton.finals:
            parts.append(f'<circle cx="{x}" cy="{y}" r="23" fill="none" stroke="#1e293b" stroke-width="2"/>')
        parts.append(f'<text x="{x}" y="{y+5}" text-anchor="middle">{escape(q)}</text>')
    x, y = positions[automaton.start]
    parts.append(f'<path d="M {x} {y-70} L {x} {y-31}" stroke="#475569" stroke-width="2" marker-end="url(#arrow)"/>')
    parts.append('</svg>')
    document = '<!doctype html><html lang="ru"><meta charset="utf-8"><title>Граф автомата</title>'
    document += '<style>body{font-family:Arial,sans-serif;margin:24px;color:#1e293b}svg{width:100%;min-width:650px}text{font-size:14px}.edge{paint-order:stroke;stroke:white;stroke-width:5px;stroke-linejoin:round}main{overflow:auto}</style>'
    document += '<h1>Граф переходов</h1><p>Стрелка извне — начальное состояние. Двойной круг — допускающее состояние. ε — пустой переход.</p><main>'
    document += ''.join(parts) + '</main></html>'
    path = Path(path).resolve()
    path.write_text(document, encoding='utf-8')
    if open_browser:
        webbrowser.open(path.as_uri())
    return path
