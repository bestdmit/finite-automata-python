"""Конечные автоматы и алгоритмы из § 3.2, 4.2, 4.6 учебника ЮФУ."""
from collections import deque
from dataclasses import dataclass
import json
from pathlib import Path


@dataclass
class Automaton:
    states: list[str]
    alphabet: list[str]
    start: str
    finals: set[str]
    transitions: dict[str, dict[str, set[str]]]

    def __post_init__(self):
        for name, values in (("состояния", self.states), ("алфавит", self.alphabet)):
            if not isinstance(values, list) or any(not isinstance(x, str) or not x for x in values):
                raise ValueError(f"Поле «{name}» должно быть списком непустых строк.")
            if len(set(values)) != len(values):
                raise ValueError(f"Поле «{name}» содержит повторы.")
        if not self.states or self.start not in self.states:
            raise ValueError("Начальное состояние должно принадлежать непустому множеству состояний.")
        if "" in self.alphabet or "ε" in self.alphabet:
            raise ValueError("ε обозначает пустой переход и не входит в алфавит.")
        if not self.finals <= set(self.states):
            raise ValueError("Неизвестное допускающее состояние.")
        for source, row in self.transitions.items():
            if source not in self.states or not isinstance(row, dict):
                raise ValueError("Неизвестное исходное состояние или неверная строка переходов.")
            for symbol, targets in row.items():
                if symbol not in self.alphabet and symbol != "":
                    raise ValueError(f"Неизвестный символ {symbol!r}.")
                if not targets <= set(self.states):
                    raise ValueError("Переход ведёт в неизвестное состояние.")

    def move(self, state, symbol):
        return self.transitions.get(state, {}).get(symbol, set())

    def closure(self, states):
        result = set(states)
        pending = list(states)
        while pending:
            for target in self.move(pending.pop(), "") - result:
                result.add(target)
                pending.append(target)
        return frozenset(result)

    def is_deterministic(self):
        return all(not row.get("") and all(len(targets) <= 1 for targets in row.values())
                   for row in self.transitions.values())

    def accepts(self, symbols):
        current = self.closure({self.start})
        for symbol in symbols:
            if symbol not in self.alphabet:
                raise ValueError(f"Символ {symbol!r} отсутствует в алфавите.")
            current = self.closure({t for q in current for t in self.move(q, symbol)})
        return bool(current & self.finals)

    def to_dict(self):
        return dict(states=self.states, alphabet=self.alphabet, start=self.start,
                    finals=sorted(self.finals), transitions={q: {s: sorted(t) for s, t in row.items()}
                                                           for q, row in self.transitions.items()})


def load(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("Корень JSON должен быть объектом.")
    for key in ("states", "alphabet", "start", "finals", "transitions"):
        if key not in data:
            raise ValueError(f"Отсутствует поле {key}.")
    if not isinstance(data['start'], str) or not isinstance(data['finals'], list):
        raise ValueError("start — строка, finals — список строк.")
    if any(not isinstance(q, str) for q in data['finals']):
        raise ValueError("finals должен содержать строки.")
    if not isinstance(data['transitions'], dict):
        raise ValueError("transitions должен быть объектом.")
    transitions = {}
    for q, row in data['transitions'].items():
        if not isinstance(row, dict):
            raise ValueError("Каждая строка переходов должна быть объектом.")
        transitions[q] = {}
        for symbol, targets in row.items():
            if not isinstance(targets, list) or any(not isinstance(t, str) for t in targets):
                raise ValueError("Назначения перехода должны быть списком строк.")
            transitions[q][symbol] = set(targets)
    return Automaton(data['states'], data['alphabet'], data['start'], set(data['finals']), transitions)


def subset_text(states):
    return "{" + ", ".join(sorted(states)) + "}"


def determinize(automaton):
    """Метод подмножеств. Создаёт только достижимые состояния, включая пустое."""
    start = automaton.closure({automaton.start})
    names = {start: "D0"}
    pending = deque([start])
    transitions, finals, steps = {}, set(), []
    while pending:
        subset = pending.popleft()
        name = names[subset]
        steps.append(f"{name} = {subset_text(subset)}")
        if subset & automaton.finals:
            finals.add(name)
        transitions[name] = {}
        for symbol in automaton.alphabet:
            target = automaton.closure({t for q in subset for t in automaton.move(q, symbol)})
            if target not in names:
                names[target] = f"D{len(names)}"
                pending.append(target)
            transitions[name][symbol] = {names[target]}
            steps.append(f"  δ({name}, {symbol}) = {names[target]} = {subset_text(target)}")
    return Automaton(list(names.values()), automaton.alphabet[:], 'D0', finals, transitions), steps


def minimize(automaton):
    """Удаление недостижимых состояний и уточнение разбиения (алгоритм 4.6.2)."""
    if not automaton.is_deterministic():
        raise ValueError("Для минимизации нужен ДКА. Сначала выполните детерминизацию.")
    states = automaton.states[:]
    delta = {q: {s: next(iter(automaton.move(q, s)), None) for s in automaton.alphabet}
             for q in states}
    steps = []
    if any(t is None for row in delta.values() for t in row.values()):
        sink = 'sink'
        while sink in states:
            sink += '_'
        states.append(sink)
        delta[sink] = {s: sink for s in automaton.alphabet}
        for row in delta.values():
            for symbol, target in row.items():
                if target is None:
                    row[symbol] = sink
        steps.append(f"Добавлено поглощающее состояние {sink} для полноты ДКА.")
    reachable = {automaton.start}
    pending = [automaton.start]
    while pending:
        for target in delta[pending.pop()].values():
            if target not in reachable:
                reachable.add(target)
                pending.append(target)
    steps.append('Удалены недостижимые состояния: ' + subset_text(set(states) - reachable))
    blocks = [b for b in (reachable & automaton.finals, reachable - automaton.finals) if b]
    steps.append('P0 = ' + ' | '.join(map(subset_text, blocks)))
    iteration = 0
    while True:
        block_of = {q: i for i, block in enumerate(blocks) for q in block}
        refined = []
        for block in blocks:
            groups = {}
            for q in sorted(block):
                signature = tuple(block_of[delta[q][s]] for s in automaton.alphabet)
                groups.setdefault(signature, set()).add(q)
            refined.extend(groups.values())
        iteration += 1
        steps.append(f'P{iteration} = ' + ' | '.join(map(subset_text, refined)))
        if refined == blocks:
            break
        blocks = refined
    names = {q: f'M{i}' for i, block in enumerate(blocks) for q in block}
    transitions = {}
    for i, block in enumerate(blocks):
        representative = min(block)
        transitions[f'M{i}'] = {s: {names[delta[representative][s]]} for s in automaton.alphabet}
        steps.append(f'M{i} = {subset_text(block)}')
    result = Automaton(list(transitions), automaton.alphabet[:], names[automaton.start],
                       {names[q] for q in reachable & automaton.finals}, transitions)
    return result, steps
