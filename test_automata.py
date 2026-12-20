"""Проверки запускаются командой python -m unittest -v."""
from collections import deque
from itertools import combinations, product
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from automata import Automaton, determinize, load, minimize
from graph import draw_graph

BASE = Path(__file__).resolve().parent


def reference_accepts(automaton, word):
    """Независимый обход конфигураций (состояние, позиция в слове)."""
    pending = [(automaton.start, 0)]
    visited = set()
    while pending:
        state, position = pending.pop()
        if (state, position) in visited:
            continue
        visited.add((state, position))
        if position == len(word) and state in automaton.finals:
            return True
        pending.extend((q, position) for q in automaton.move(state, ''))
        if position < len(word):
            pending.extend((q, position + 1) for q in automaton.move(state, word[position]))
    return False


def distinguishable(automaton, first, second):
    """Поиск различающего слова обходом произведения двух полных ДКА."""
    pending = deque([(first, second)])
    visited = set()
    while pending:
        pair = pending.popleft()
        if pair in visited:
            continue
        visited.add(pair)
        left, right = pair
        if (left in automaton.finals) != (right in automaton.finals):
            return True
        for symbol in automaton.alphabet:
            pending.append((next(iter(automaton.move(left, symbol))),
                            next(iter(automaton.move(right, symbol)))))
    return False


class AutomataTests(unittest.TestCase):
    def test_random_languages_and_minimality(self):
        rng = random.Random(42)
        for count in range(1, 6):
            for trial in range(30):
                states = [str(i) for i in range(count)]
                source = Automaton(states, ['a', 'b'], '0',
                    {q for q in states if rng.random() < .5},
                    {q: {s: {t for t in states if rng.random() < .2}
                         for s in ['a', 'b', '']} for q in states})
                dfa, _ = determinize(source)
                minimal, _ = minimize(dfa)
                for length in range(6):
                    for word in product(source.alphabet, repeat=length):
                        expected = reference_accepts(source, word)
                        self.assertEqual(source.accepts(word), expected)
                        self.assertEqual(dfa.accepts(word), expected)
                        self.assertEqual(minimal.accepts(word), expected)
                for pair in combinations(minimal.states, 2):
                    self.assertTrue(distinguishable(minimal, *pair))
                again, _ = minimize(minimal)
                self.assertEqual(len(again.states), len(minimal.states))

    def test_textbook(self):
        result, steps = minimize(load(BASE / 'examples/dfa_textbook_4_6_2.json'))
        self.assertEqual(len(result.states), 3)
        for block in ('{A, F}', '{B, E}', '{C, D}'):
            self.assertTrue(any(block in line for line in steps))

    def test_empty_alphabet_and_incomplete_dfa(self):
        for alphabet in ([], ['token']):
            for finals in (set(), {'s'}, {'s', 'sink'}):
                source = Automaton(['s', 'sink'], alphabet, 's', finals, {})
                result, _ = minimize(source)
                self.assertEqual(result.accepts([]), source.accepts([]))
                for symbol in alphabet:
                    self.assertFalse(result.accepts([symbol]))
                for pair in combinations(result.states, 2):
                    self.assertTrue(distinguishable(result, *pair))

    def test_epsilon_cycle_and_nondeterminism_rejection(self):
        source = Automaton(['s', 'f'], ['a'], 's', {'f'},
                           {'s': {'': {'f'}}, 'f': {'': {'s'}}})
        self.assertTrue(source.accepts([]))
        self.assertFalse(source.accepts(['a']))
        self.assertEqual(source.closure({'s'}), {'s', 'f'})
        with self.assertRaises(ValueError):
            minimize(source)
        with self.assertRaises(ValueError):
            source.accepts(['unknown'])

    def test_json_and_invalid_files(self):
        source = load(BASE / 'examples/nfa_ends_ab.json')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'автомат.json'
            path.write_text(json.dumps(source.to_dict()), encoding='utf-8-sig')
            self.assertEqual(load(path).to_dict(), source.to_dict())
            invalid = [[], {}, {'states': None}, dict(source.to_dict(), states=['q0','q0']),
                       dict(source.to_dict(), start='unknown'),
                       dict(source.to_dict(), finals=['unknown']),
                       dict(source.to_dict(), transitions={'q0': {'a': 'q1'}}),
                       dict(source.to_dict(), transitions={'q0': {'x': ['q1']}}),
                       dict(source.to_dict(), transitions={'q0': {'a': ['unknown']}})]
            for data in invalid:
                path.write_text(json.dumps(data), encoding='utf-8')
                with self.assertRaises((ValueError, TypeError)):
                    load(path)

    def test_graph_export(self):
        source = Automaton(['<&"', 'f'], ['x'], '<&"', {'f'},
                           {'<&"': {'': {'f'}, 'x': {'<&"'}}, 'f': {'x': {'<&"'}}})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'graph.html'
            with patch('graph.webbrowser.open', return_value=True) as browser:
                draw_graph(source, path)
                browser.assert_called_once_with(path.resolve().as_uri())
            text = path.read_text(encoding='utf-8')
            root = ET.fromstring(text[text.index('<svg'):text.index('</svg>')+6])
            ns = {'s': 'http://www.w3.org/2000/svg'}
            self.assertEqual(len(root.findall('s:circle', ns)), 3)
            self.assertIn('&lt;&amp;', text)
            self.assertIn('ε', text)

    def test_menu_from_another_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'saved.json'
            commands = ['4', 'invalid', '1', '99', '1', '3', '6', '5', '6',
                        '8', 'ab', '9', str(path), '3', str(path), '10', '0']
            result = subprocess.run([sys.executable, '-S', str(BASE / 'main.py')],
                input='\n'.join(commands)+'\n', text=True, capture_output=True,
                encoding='utf-8', cwd=folder, timeout=20,
                env={**__import__('os').environ, 'PYTHONIOENCODING': 'utf-8'})
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn('Traceback', result.stdout + result.stderr)
            self.assertIn('Слово допускается.', result.stdout)
            self.assertTrue(load(path).is_deterministic())

    def test_manual_input(self):
        from main import manual_input
        answers = ['s f', 'a', 's', 'f', 'д', '', 'f', 'f', '']
        with patch('builtins.input', side_effect=answers):
            source = manual_input()
        self.assertTrue(source.accepts([]))
        self.assertTrue(source.accepts(['a', 'a']))


if __name__ == '__main__':
    unittest.main()
