"""Geometry and observation models for v1.2. Distances in mm and time in ms."""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import csv
import numpy as np
from envelope import Graph, Tile

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / 'replay' / 'inputs'
DATA = ROOT / 'data' / 'study'


@dataclass
class Scene:
    family: str
    block: str              # paired sampling unit
    config: str
    graph: Graph
    states: tuple           # positions at each frame
    now: np.ndarray         # current signature per terminal state
    cut: np.ndarray
    tiles: tuple
    sessions: np.ndarray    # complete paths, for offline comparison only


def records(path):
    with path.open(encoding='utf-8', newline='') as f:
        yield from csv.DictReader(f)


def signature(bits):
    return np.unique(np.packbits(bits, axis=1), axis=0, return_inverse=True)[1].ravel() if bits.shape[1] else np.zeros(len(bits), int)


def transitions(states, stride):
    return tuple(np.where(((a[:, None, :] - b[None, :, :])**2).sum(axis=-1) <= stride**2)
                 for a, b in zip(states, states[1:]))


def lattice(states, stride):
    return Graph.make(tuple(map(len, states)), transitions(states, stride))


def enumerate_paths(graph):
    rows = np.arange(graph.sizes[0])[:, None]
    for t, (a, b) in enumerate(graph.edges):
        # Group rows by their last index. Extend them in transition order.
        order = rows[:, -1].argsort(kind='stable')
        sizes = np.bincount(rows[:, -1], minlength=graph.sizes[t])
        start = sizes.cumsum() - sizes
        counts = sizes[a]
        rank = np.arange(counts.sum()) - np.repeat(counts.cumsum() - counts, counts)
        src = order[np.repeat(start[a], counts) + rank]
        rows = np.column_stack((rows[src], np.repeat(b, counts)))
    assert np.array_equal(np.bincount(rows[:, -1], minlength=graph.sizes[-1]), graph.prefix[-1])
    return rows


def bowl():
    x = np.arange(-112, 113)
    states = (x[:, None],) * 3
    graph = lattice(states, 4)
    walks = enumerate_paths(graph)
    assert len(walks) == 17925
    cut = np.loadtxt(ROOT / 'data/deadlines.csv', delimiter=',', skiprows=1, dtype=int)[:, -2:]
    ticks = np.arange(-158, 159, 4)
    hits = np.abs(x[:, None]-ticks) <= 8
    for row in records(ROOT / 'data/visibility.csv'):
        addresses = []
        for t, col in enumerate(('older', 'prior', 'current')):
            visible = np.repeat([bit == '1' for bit in row[col]], 4)
            if t == 2:
                current = signature(hits[:, visible])
            else:
                for name, lo, hi in [('A',-160,-24), ('B',-24,24), ('C',24,160)]:
                    m = visible & (ticks >= lo) & (ticks < hi)
                    if m.any():
                        addresses.append(Tile.make(t, name, hits[:, m]))
        yield Scene('bowl1' if int(row['mask']) < 192 else 'bowl2', row['mask'], row['mask'],
                    graph, states, current, cut, tuple(addresses), walks)


def cartons():
    states = tuple(np.arange(90-b, 151+b)[:, None] for b in (8, 4, 0))
    graph = lattice(states, 4)
    walks = enumerate_paths(graph)
    assert len(walks) == 4941
    threshold = 26 + 33 + np.sqrt(37**2-24**2) + 20
    cut = np.ceil(np.clip((states[-1]-threshold) * 10, 40, 81)).astype(int)
    vis = {}
    for r in records(INPUT / 'carton_visibility.csv'):
        key = tuple(r[k] for k in ['phase', 'camera', 'approach', 'side'])
        vis.setdefault(key, {})[int(r['ms'])] = np.array([v == '1' for v in r['visible_bits']])
    for key, masks in sorted(vis.items()):
        ticks = 16.25 + int(key[0]) + 8*np.arange(24)
        tiles = []
        for t, lag in enumerate((-80, -40, 0)):
            hits = abs(states[t] - ticks) <= 33
            if lag == 0:
                current = signature(hits[:, masks[lag]])
            else:
                for name, keep in [('in', ticks < 112), ('out', ticks >= 112)]:
                    mask = keep & masks[lag]
                    if mask.any():
                        tiles.append(Tile.make(t, name, hits[:, mask]))
        yield Scene('cartons', key[1], '_'.join(key), graph, states, current, cut, tuple(tiles), walks)


@lru_cache(None)
def plane_model():
    # The history grid models physically admissible moves by lattice edges.
    # The post-exposure clearance check instead allows motion in any direction.
    xy = np.array([(x,y) for x in range(56, 77, 4) for y in range(-68, 69, 4)])
    states = (xy,) * 4
    graph = lattice(states, 4)
    u = np.arange(121)
    progress = 0.5 - 0.5 * np.cos(np.pi * u / 120)
    end = np.array([[18, -22], [18, 22]])
    pos = progress[None, :, None] * end[:, None, :]
    distances = np.linalg.norm(xy[:, None, None, :] - pos[None, :, :, :], axis=-1)
    # Disk radius 22, load radius 19, clearance reserve 2.
    cut = np.ceil(np.clip(((distances - 43)*10 - u).min(axis=2) - 1e-10, 40, 81)).astype(int)
    return states, graph, cut, enumerate_paths(graph)


def plane():
    states, graph, cut, walks = plane_model()
    with np.load(DATA/'plane.npz', allow_pickle=False) as f:
        ids, visibility, predicted = (f[k] for k in ('ids','visibility','predicted'))
    for i, (cam, approach, phase) in enumerate(ids):
        tiles = []
        for t in range(3):
            for j, valid in enumerate(visibility[i,t]):
                if valid.any():
                    tiles.append(Tile.make(t, str(j), predicted[phase,1,:,j,:][:,valid]))
        now = signature(predicted[phase,1].reshape(len(cut), -1)[:,visibility[i,3].ravel()])
        yield Scene('plane', str(cam), f'{cam}_{approach}_{phase}', graph, states, now,
                    cut, tuple(tiles), walks)
