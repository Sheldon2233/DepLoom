"""One packet before the sparse preview exists.

The receiver later learns each local preview class. Site i can encode only
its own old observation. Public geometry and the possible clocks are known.
No peer symbols, current sample or delivery time are available at send time.
"""
from functools import lru_cache
from winners import bits, partition


def conflicts(pairs, marks, n):
    """pairs[k] = (old ID, preview ID) for a supported local situation.

    All neighboring inputs are drawn from the product of supported pairs.
    Different symbols conflict only when a shared preview can distinguish
    their downstream effects.
    """
    groups = {}
    for (z, q), tag in zip(pairs, marks, strict=True):
        row = groups.setdefault(q, {})
        if z in row:
            raise ValueError("duplicate local situation")
        row[z] = tag
    g = [0]*n
    for row in groups.values():
        parts = {}
        active = 0
        for z, label in row.items():
            bit = 1 << z
            parts[label] = parts.get(label, 0) | bit
            active |= bit
        for z, label in row.items():
            g[z] |= (active ^ parts[label])
    return tuple(g)


def _members(mask):
    while mask:
        v = mask & -mask
        yield v.bit_length()-1
        mask ^= v


def clique_lower(graph):
    """Return a witness, not an assumption of graph perfectness."""
    best = ()
    for i in sorted(range(len(graph)), key=lambda k: -graph[k].bit_count()):
        cand = graph[i]
        if cand.bit_count() < len(best):
            continue
        clique = [i]
        while cand:
            j = max(_members(cand), key=lambda k: (cand & graph[k]).bit_count())
            clique.append(j)
            cand &= graph[j]
        if len(clique) > len(best):
            best = tuple(clique)
    return best


def greedy(graph):
    """Saturation-degree heuristic with a stable tie order."""
    used = [0]*len(graph)
    rem = (1 << len(graph))-1
    answer = [-1]*len(graph)
    while rem:
        i = max(_members(rem), key=lambda j:
                (used[j].bit_count(), (rem & graph[j]).bit_count(), -j))
        color = ((used[i]+1) & ~used[i]).bit_length()-1
        answer[i] = color
        rem ^= 1 << i
        for j in _members(graph[i] & rem):
            used[j] |= 1 << color
    return tuple(answer)


def try_color(graph, seed, limit):
    """Exact branch search. Try at most one new color at each node."""
    n = len(graph)
    rem = (1 << n)-1
    ans = [-1]*n
    used = [0]*n
    for color, i in enumerate(seed):
        ans[i] = color
        rem ^= 1 << i
        for j in _members(graph[i]):
            used[j] |= 1 << color

    def visit(left, k):
        if not left:
            return tuple(ans)
        i = max(_members(left), key=lambda j:
                (used[j].bit_count(), (left & graph[j]).bit_count(), -j))
        if used[i].bit_count() >= limit:
            return None
        after = left ^ (1 << i)
        for color in _members(((1 << min(k+1, limit))-1) & ~used[i]):
            flag = 1 << color
            ans[i] = color
            modified = []
            for j in _members(graph[i] & after):
                if not used[j] & flag:
                    modified.append(j)
                    used[j] |= flag
            out = visit(after, max(k, color+1))
            if out is not None:
                return out
            for j in modified:
                used[j] ^= flag
        return None
    return visit(rem, len(seed))


@lru_cache(maxsize=16000)
def solve(graph):
    """Exact minimum alphabet. Also report the easy clique certificate."""
    n = len(graph)
    if not n:
        raise ValueError("empty input")
    if not any(graph):
        return (0,)*n, 1, 0
    if all(row.bit_count() == n-1 for row in graph):
        return tuple(range(n)), n, 0
    c = greedy(graph)
    seed = clique_lower(graph)
    lo = len(seed)
    trials = 0
    while max(c)+1 > lo:
        trials += 1
        better = try_color(graph, seed, max(c))
        if better is None:
            break
        c = better
    c = partition(c)
    for i, a in enumerate(c):
        if any(c[j] == a for j in _members(graph[i])):
            raise ArithmeticError("conflicting symbols merged")
    return c, lo, trials


def compile_fields(locals_, tags, sizes):
    """Produce sensor tables plus decoded representatives for each q."""
    fields = []
    for pairs, row, size in zip(locals_, tags, sizes, strict=True):
        g = conflicts(pairs, row, size)
        table, lower, steps = solve(g)
        inv = {}
        for k, (z, q) in enumerate(pairs):
            i = inv.setdefault((q, table[z]), k)
            if row[i] != row[k]:
                raise ArithmeticError("non-equivalent symbols")
        fields.append((table, inv, bits(max(table)+1), lower, steps))
    return fields
