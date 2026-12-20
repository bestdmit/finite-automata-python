"""Запуск: python main.py"""
import json
import sys

if sys.version_info < (3, 10):
    raise SystemExit("Для запуска нужен Python 3.10 или новее. Установите его с python.org.")

from datetime import datetime
from pathlib import Path
from automata import Automaton, load, determinize, minimize
from graph import draw_graph

BASE = Path(__file__).resolve().parent


def show(automaton):
    print('\nСостояния:', ', '.join(automaton.states))
    print('Алфавит:', ', '.join(automaton.alphabet) or '(пустой)')
    print('Начальное:', automaton.start)
    print('Допускающие:', ', '.join(sorted(automaton.finals)) or '(нет)')
    print('Тип:', 'ДКА' if automaton.is_deterministic() else 'НКА')
    symbols = automaton.alphabet + ([''] if any(row.get('') for row in automaton.transitions.values()) else [])
    rows = [['Состояние'] + [s or 'ε' for s in symbols]]
    for q in automaton.states:
        label = ('→' if q == automaton.start else '') + ('*' if q in automaton.finals else '') + q
        rows.append([label] + [', '.join(sorted(automaton.move(q, s))) or '∅' for s in symbols])
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    for row in rows:
        print(' | '.join(cell.ljust(width) for cell, width in zip(row, widths)))


def manual_input():
    states = input('Состояния через пробел: ').split()
    alphabet = input('Символы алфавита через пробел (без ε): ').split()
    start = input('Начальное состояние: ').strip()
    finals = set(input('Допускающие состояния через пробел (можно пусто): ').split())
    # Проверяем основные поля до ввода таблицы переходов.
    Automaton(states, alphabet, start, finals, {})
    transitions = {}
    print('Введите назначения через пробел. Enter — нет перехода.')
    use_epsilon = input('Добавить ε-переходы? [д/Н]: ').strip().lower() in ('д', 'да', 'y', 'yes')
    for q in states:
        transitions[q] = {}
        for symbol in alphabet + ([''] if use_epsilon else []):
            targets = set(input(f'δ({q}, {symbol or "ε"}) = ').split())
            if not targets <= set(states):
                raise ValueError('Указано неизвестное состояние. Повторите ввод автомата.')
            transitions[q][symbol] = targets
    return Automaton(states, alphabet, start, finals, transitions)


def user_path(prompt):
    value = input(prompt).strip().strip('"')
    if not value:
        raise ValueError('Путь не указан.')
    path = Path(value).expanduser()
    return path if path.is_absolute() else BASE / path


def main():
    current = None
    history = []
    print('Конечные автоматы • Python 3.10+\nОтносительные пути отсчитываются от папки программы.')
    while True:
        print('\n1 — Загрузить пример\n2 — Ввести автомат вручную\n3 — Загрузить JSON\n4 — Показать автомат\n5 — Детерминизация НКА → ДКА\n6 — Минимизация ДКА\n7 — Открыть граф в браузере (масштаб и сохранение SVG)\n8 — Проверить слово\n9 — Сохранить автомат в JSON\n10 — Показать шаги последнего преобразования\n0 — Выход')
        try:
            choice = input('Ваш выбор: ').strip()
            if choice == '0':
                return
            if choice == '1':
                examples = sorted((BASE / 'examples').glob('*.json'))
                for i, path in enumerate(examples, 1):
                    print(f'{i} — {path.stem}')
                index = int(input('Номер примера: '))
                if not 1 <= index <= len(examples):
                    raise ValueError('Неверный номер примера.')
                current = load(examples[index - 1])
                history = []
                show(current)
            elif choice == '2':
                current = manual_input()
                history = []
                show(current)
            elif choice == '3':
                current = load(user_path('Путь к JSON: '))
                history = []
                show(current)
            elif choice not in {'4', '5', '6', '7', '8', '9', '10'}:
                print('Выберите пункт меню от 0 до 10.')
            elif current is None:
                print('Сначала загрузите или введите автомат (пункты 1–3).')
            elif choice == '4':
                show(current)
            elif choice in ('5', '6'):
                operation = determinize if choice == '5' else minimize
                result, steps = operation(current)
                history = steps
                current = result
                print('\n'.join(history))
                show(current)
            elif choice == '7':
                folder = BASE / 'results'
                folder.mkdir(exist_ok=True)
                filename = 'graph_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.html'
                print('Граф сохранён:', draw_graph(current, folder / filename))
                print('В браузере доступны масштаб, перемещение и сохранение SVG.')
            elif choice == '8':
                if all(len(s) == 1 for s in current.alphabet):
                    word = list(input('Слово (Enter — пустое): '))
                else:
                    word = input('Символы слова через пробел (Enter — пустое): ').split()
                print('Слово допускается.' if current.accepts(word) else 'Слово отвергается.')
            elif choice == '9':
                path = user_path('Путь сохранения JSON: ')
                if path.exists() and input('Файл существует. Перезаписать? [д/Н]: ').strip().lower() != 'д':
                    continue
                path.write_text(json.dumps(current.to_dict(), ensure_ascii=False, indent=2), encoding='utf-8')
                print('Сохранено:', path)
            elif choice == '10':
                print('\n'.join(history) or 'Преобразований пока нет.')
        except (ValueError, OSError, TypeError) as error:
            print('Ошибка:', error)
        except (EOFError, KeyboardInterrupt):
            print('\nРабота завершена.')
            return


if __name__ == '__main__':
    main()
