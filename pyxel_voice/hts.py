"""Reads an HTS voice and works out pitch and colour of the voice for every moment. Only numpy is needed.

SPDX-License-Identifier: BSD-3-Clause
Copyright (c) 2026 haruka_apps
Copyright (c) 2023 JPreprocess Team            (jbonsai)
Copyright (c) 2001-2014 Nagoya Institute of Technology, Department of Computer Science
Copyright (c) 2001-2008 Tokyo Institute of Technology, Interdisciplinary Graduate School of
                        Science and Engineering (hts_engine API)

The calculation follows jbonsai (https://github.com/jpreprocess/jbonsai), which is a rewrite of the
hts_engine API. It stops where those two would begin to make a sound. The full licence is in
voices/LICENSE_hts.txt.

1. A label describes each sound of a sentence: its neighbours, its place in the word, and so on.
2. A decision tree asks questions about the label and ends at a mean and a variance. There is one
   tree for the lengths and one for each of the five parts of a sound, for colour, pitch and breath.
3. Means alone would jump from sound to sound. "MLPG" finds the smooth curve that fits best, and
   "global variance" gives it back the liveliness that means have lost.
"""

import re

import numpy as np

STATES = 5


class _Trees:
    """The decision trees of one kind of value, with the numbers at their ends."""

    def __init__(self, text, data, size):
        ask = {name: _question(patterns) for name, patterns in re.findall(r"^QS (\S+)\s*\{(.*)\}", text, re.M)}
        self.trees = []
        for state, body in re.findall(r"^\{\*\}\[(\d+)\]\s*(\{.*?^\}|\S+)", text, re.M | re.S):
            if body[0] != "{":
                self.trees.append(_leaf(body))
                continue
            nodes = {}
            for line in body.splitlines()[1:-1]:
                number, question, no, yes = line.split()
                nodes[int(number)] = (question, ask[question], _leaf(yes), _leaf(no))
            self.trees.append(nodes)
        counts = np.frombuffer(data, "<u4", len(self.trees))
        rows = np.frombuffer(data, "<f4", offset=4 * len(self.trees)).reshape(-1, size).astype(float)
        self.values = np.split(rows, np.cumsum(counts)[:-1])

    def find(self, state, label, known):
        """The row for a label. known remembers the answers, because the trees share many questions."""
        node = self.trees[state]
        if isinstance(node, dict):
            nodes, place = node, 0
            while True:
                question, ask, yes, no = nodes[place]
                answer = known.get(question)
                if answer is None:
                    answer = known[question] = bool(ask(label))
                place = yes if answer else no
                if place > 0:
                    node = place
                    break
        return self.values[state][node - 1]


def _leaf(text):
    """"dur_s2_12" is the end number 12, -3 is the node -3."""
    text = text.strip('"')
    return int(text) if text.lstrip("-").isdigit() and not text.startswith('"') else int(text.rsplit("_", 1)[1])


def _question(patterns):
    """Turns patterns such as "*-a+*","*-??" into one test of a label."""
    parts = []
    for pattern in re.findall(r'"([^"]*)"', patterns):
        body = re.escape(pattern).replace(r"\*", ".*").replace(r"\?", ".")
        parts.append(("" if pattern.startswith("*") else "^") + body.removeprefix(".*").removesuffix(".*")
                     + ("" if pattern.endswith("*") else "$"))
    return re.compile("|".join(parts)).search


class HtsVoice:
    """A voice file (.htsvoice) with the streams MCP (colour), LF0 (pitch) and LPF (share of voice and breath)."""

    def __init__(self, data):
        begin = data.index(b"[DATA]\n") + 7
        head = data[:begin].decode("ascii", "replace")
        self.info = dict(line.split(":", 1) for line in head.splitlines() if ":" in line)
        self.rate = int(self.info["SAMPLING_FREQUENCY"])
        self.frame_ms = int(self.info["FRAME_PERIOD"]) / self.rate * 1000
        self.alpha = float(re.search(r"ALPHA=([\d.]+)", self.info["OPTION[MCP]"])[1])

        def cut(name):
            first, last = map(int, self.info[name].split("-"))
            return data[begin + first:begin + last + 1]

        def trees(kind, size):
            return _Trees(cut(kind.replace("*", "TREE")).decode(), cut(kind.replace("*", "PDF")), size)

        self.lengths = trees("DURATION_*", 2 * STATES)
        self.size, self.windows, self.streams, self.variety = {}, {}, {}, {}
        for stream in ("MCP", "LF0", "LPF"):
            size = self.size[stream] = int(self.info[f"VECTOR_LENGTH[{stream}]"])
            spans = [span.split("-") for span in self.info[f"STREAM_WIN[{stream}]"].split(",")]
            windows = [data[begin + int(a):begin + int(b) + 1].split()[1:] for a, b in spans]
            self.windows[stream] = [np.array(window, float) for window in windows]
            count = 2 * size * len(windows) + (self.info[f"IS_MSD[{stream}]"] == "1")
            self.streams[stream] = trees(f"STREAM_*[{stream}]", count)
            if self.info[f"USE_GV[{stream}]"] == "1":
                self.variety[stream] = trees(f"GV_*[{stream}]", 2 * size)

    def frames(self, labels, speed=1.0, least=None):
        """Returns lengths of the labels (in frames), and pitch (log Hz, nan without voice), colour and filter.

        least: a length for each label that it must not fall below, to hold a sound (not in jbonsai)
        """
        known = [{} for _ in labels]
        rows = np.array([self.lengths.find(0, label, k) for label, k in zip(labels, known)])
        lengths = _lengths(rows[:, :STATES].ravel(), rows[:, STATES:].ravel(), speed)
        if least is not None:
            table = lengths.reshape(-1, STATES)
            longer = np.maximum(np.asarray(least) / table.sum(1), 1)
            lengths = _round(table * longer[:, None]).ravel()
        # Silence does not take part in the variance
        lively = np.repeat([re.search("-(sil|pau)[+]", label) is None for label in labels], STATES)
        lively = np.repeat(lively, lengths)
        result = {}
        for stream, trees in self.streams.items():
            table = np.array([trees.find(state, label, k)
                              for label, k in zip(labels, known) for state in range(STATES)])
            size = self.size[stream] * len(self.windows[stream])
            table = np.repeat(table, lengths, 0)
            mean, variance = table[:, :size], table[:, size:2 * size]
            voiced = table[:, -1] > 0.5 if table.shape[1] > 2 * size else np.ones(len(table), bool)
            goal = self.variety[stream].find(0, labels[0], known[0]) if stream in self.variety else None
            curve = np.full((len(table), self.size[stream]), np.nan)
            if voiced.any():
                curve[voiced] = _smooth(mean, variance, voiced, self.windows[stream], goal, lively[voiced])
            result[stream] = curve
        return lengths.reshape(-1, STATES).sum(1), result["LF0"][:, 0], result["MCP"], result["LPF"]


def _round(values):
    """Rounds halves up, as Rust does. numpy would round 2.5 down."""
    return np.maximum(np.floor(np.asarray(values) + 0.5), 1).astype(int)


def _lengths(mean, variance, speed):
    """How many frames each part of each sound lasts."""
    lengths = _round(mean)
    if speed == 1:
        return lengths
    goal = int(_round(lengths.sum() / speed))
    if goal <= len(mean):
        return np.ones(len(mean), int)
    # Parts that vary a lot give way first
    share = (goal - mean.sum()) / variance.sum()
    lengths = _round(mean + share * variance)
    while lengths.sum() != goal:
        step = 1 if lengths.sum() < goal else -1
        price = np.abs(share - (lengths + step - mean) / variance)
        price[lengths + step < 1] = np.inf
        lengths[price.argmin()] += step
    return lengths


def _smooth(mean, variance, voiced, windows, goal, lively):
    """MLPG: the curve that fits the means of the values, of their slope and of their bend at once."""
    places = np.flatnonzero(voiced)
    if len(windows) == 1:
        return mean[places]
    total, size = len(places), mean.shape[1] // len(windows)
    # Slope and bend say nothing where the neighbour has no voice
    padded = np.concatenate([[False], voiced, [False]])
    inside = padded[places] & padded[places + 2]
    band = np.zeros((3, total, size))       # the matrix: its diagonal and the two beside it
    right = np.zeros((total, size))
    for number, window in enumerate(windows):
        part = slice(number * size, (number + 1) * size)
        weight = 1 / variance[places, part]
        if number:
            weight = weight * inside[:, None]
        value = weight * mean[places, part]
        reach = len(window) // 2
        for i, first in enumerate(window):
            shift = i - reach
            here = slice(max(0, -shift), total - max(0, shift))
            there = slice(max(0, shift), total + min(0, shift))
            right[there] += first * value[here]
            for j in range(i, len(window)):
                apart = j - i
                low = max(0, -shift)
                high = total - max(0, j - reach)
                if high > low:
                    band[apart, low + shift:high + shift] += first * window[j] * weight[low:high]
    curve = _solve(band, right)
    if goal is None or not lively.any():
        return curve
    return _enliven(curve, band, right, goal[:size], goal[size:], lively, len(windows))


def _solve(band, right):
    """Solves the banded equations of every column at once (LDL)."""
    main, one, two = (list(part) for part in band.copy())
    total = len(main)
    work = list(right.copy())
    for t in range(total):
        if t:
            main[t] = main[t] - one[t - 1] * one[t - 1] * main[t - 1]
        if t > 1:
            main[t] = main[t] - two[t - 2] * two[t - 2] * main[t - 2]
        if t:
            one[t] = one[t] - one[t - 1] * two[t - 1] * main[t - 1]
            work[t] = work[t] - one[t - 1] * work[t - 1]
        if t > 1:
            work[t] = work[t] - two[t - 2] * work[t - 2]
        one[t] = one[t] / main[t]
        two[t] = two[t] / main[t]
    for t in range(total - 1, -1, -1):
        work[t] = work[t] / main[t]
        if t + 1 < total:
            work[t] = work[t] - one[t] * work[t + 1]
        if t + 2 < total:
            work[t] = work[t] - two[t] * work[t + 2]
    return np.array(work)


def _enliven(curve, band, right, wanted, certainty, lively, windows):
    """Global variance: widens the curve until it moves as much as the speaker did."""
    total = len(curve)
    scale = 1 / (windows * total)

    def spread():
        middle = curve[lively].mean(0)
        return middle, ((curve[lively] - middle) ** 2).mean(0)

    middle, now = spread()
    curve[lively] = np.sqrt(wanted / now) * (curve[lively] - middle) + middle
    step = np.full(curve.shape[1], 0.1)
    before = None
    for _ in range(5):
        middle, now = spread()
        slope = band[0] * curve
        for apart in (1, 2):
            slope[:-apart] += band[apart, :total - apart] * curve[apart:]
            slope[apart:] += band[apart, :total - apart] * curve[:-apart]
        fit = (scale * curve * (right - 0.5 * slope)).sum(0)
        price = -(fit - 0.5 * now * certainty * (now - 2 * wanted))
        if before is not None:
            step = np.where(price > before, step * 0.5, np.where(price < before, step * 1.2, step))
        before = price
        away = curve - middle
        bend = -scale * band[0] - 2 / total ** 2 * (
            (total - 1) * certainty * (now - wanted) + 2 * certainty * away ** 2)
        push = scale * (right - slope)
        push = push + np.where(lively[:, None], -2 * certainty * (now - wanted) / total * away, 0)
        curve = curve + step * push / bend
    return curve
