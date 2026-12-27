"""Time-window code via a single sweep through the route priorities.

One monotone AND option per adjacent pair. Missing times are -1. An active
edge is a faster rival. Orient each such edge toward an endpoint responsible
for making it fail. A connected component remembers just four costs.
"""
from window import _intersect
from winners import partition


def _join(a, b):
    """2x2 min-max product, row major, over endpoint choices L and R."""
    x, y, z, w = a
    s, t, u, v = b
    return (min(max(x,s),max(y,u)), min(max(x,t),max(y,v)),
            min(max(z,s),max(w,u)), min(max(z,t),max(w,v)))


def _site(left, right):
    """Internal vertex cost given orientations of its two incident edges."""
    return (min(right), -1, min(map(max,left,right)), min(left))


def _boundary(component, edges, n, is_left):
    """Fix the symbol at the left/right boundary of a previous component."""
    if component is None:
        return [-1]*n
    a,b,(ll,lr,rl,rr) = component
    x, y = edges[a].left, edges[b].right
    if is_left:
        m = min(y)
        owned = min(ll, max(lr,m))
        free = min(rl, max(rr,m))
        return [min(free, max(owned,t)) for t in x]
    m = min(x)
    free = min(max(m,ll), rl)
    owned = min(max(m,lr), rr)
    return [min(free, max(owned,t)) for t in y]


def _both(component, left_min, right_min):
    a,b,(ll,lr,rl,rr) = component
    x, y = left_min[a], right_min[b]
    return min(max(x,ll), max(x,lr,y), rl, max(rr,y))


def _last(own, other):
    # If one interval covers the union, there is no need for sorting.
    first = min(t[0] for t in other)
    last = max(t[1] for t in other)
    if (first,last) in other:
        return [min(b,last) if max(a,first) <= min(b,last) else -1
                for a,b in own]
    return _intersect(own, other)


def signature(n, edges, fallback):
    """Return last attainable winning slots (left edge, right edge).

    Time O(L log L + sum_i n_i log(1+n_i)) for L gaps, independent
    of the number of dispatch slots once the expiries are indexed.
    """
    if len(n) != len(edges)+1 or min(n) < 1:
        raise ValueError("chain")
    if len({e.rank for e in edges} | {fallback}) != len(n):
        raise ValueError("ranks")
    for i, e in enumerate(edges):
        if len(e.left) != n[i] or len(e.right) != n[i+1]:
            raise ValueError("lengths")
    marks = [[[-1,-1] for _ in range(k)] for k in n]
    if not edges:
        return tuple(tuple(map(tuple,row)) for row in marks)
    top = 1 + max(max(max(e.left),max(e.right)) for e in edges)
    left_min = [min(e.left) for e in edges]
    right_min = [min(e.right) for e in edges]
    # Only the outermost links of each component are ever looked up.
    starts, ends = {}, {}
    global_min = -1
    for i in sorted(range(len(edges)), key=lambda j: edges[j].rank):
        e = edges[i]
        if e.rank >= fallback:
            break
        left = ends.pop(i-1, None)
        right = starts.pop(i+1, None)
        rows = []
        for j, comp, is_left, expires in ((i,left,False,e.left), (i+1,right,True,e.right)):
            h = _boundary(comp, edges, n[j], is_left)
            rows.append([(1+max(global_min,v),t) for v,t in zip(h,expires)])
        for j, col in ((0,1),(1,0)):
            for z,k in enumerate(_last(rows[j], rows[1-j])):
                marks[i+j][z][col] = k

        # A single edge has only one orientation, shared by both ends.
        a = b = i
        costs = (-1,top,top,-1)
        if left:
            a,_,ll = left
            costs = _join(ll, _site(edges[i-1].right, e.left))
        if right:
            _,b,rr = right
            costs = _join(_join(costs, _site(e.right, edges[i+1].left)), rr)
        comp = (a,b,costs)
        starts[a] = ends[b] = comp
        # Adding constraints cannot reduce a component's minimum.
        global_min = max(global_min, _both(comp, left_min, right_min))
    return tuple(tuple(map(tuple,row)) for row in marks)


def code(n, edges, fallback):
    return tuple(map(partition, signature(n, edges, fallback)))
