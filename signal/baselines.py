"""Causal controls for the separate senders and a joint-encoder lower bound."""
from winners import bits, partition


def clipped(n, edges, fallback, method):
    """Certified alternatives. Each rule preserves the chosen route.

    feasible     drop a local pass if no peer can pass, or rank too low
    guaranteed   also drop if a single better route always passes
    local        also allow that rival to depend on this sender's symbol
    """
    if method not in ("feasible", "guaranteed", "local"):
        raise ValueError(method)
    rows = [[[-1,-1] for _ in range(k)] for k in n]
    mandatory = -1
    fixed = [[-1]*k for k in n]
    for i in sorted(range(len(edges)),key=lambda i: edges[i].rank):
        e = edges[i]
        if e.rank >= fallback:
            break
        for j, col, own, peer in ((i,1,e.left,e.right), (i+1,0,e.right,e.left)):
            top = max(peer)
            bottom = min(peer)
            for x, v in enumerate(own):
                last = min(v,top)
                if last > max(mandatory,fixed[j][x]):
                    rows[j][x][col] = last
                if method == 'local':
                    fixed[j][x] = max(fixed[j][x],min(v,bottom))
        if method != 'feasible':
            mandatory = max(mandatory,min(min(e.left),min(e.right)))
    return tuple(partition(map(tuple, row)) for row in rows)


def _add(path, rank, expiry):
    # One record per winner. The constant action is implicit.
    if expiry < 0:
        return path
    if any(r < rank and t >= expiry for r,t in path):
        return path
    return tuple(sorted([(r,t) for r,t in path if r < rank or t > expiry]+[(rank,expiry)]))


def paths(n, edges, fallback):
    """Exact set of winner sequences attainable with a single joint encoder.

    Eliminate one vertex at a time, retaining its expiry on the next edge.
    The output set can be exponential on general paths.
    """
    if not edges:
        return {()}
    reach = {a:{()} for a in edges[0].left}
    for i,e in enumerate(edges):
        after = {}
        next_left = edges[i+1].left if i+1 < len(edges) else [-1]*n[-1]
        for b,c in set(zip(e.right,next_left,strict=True)):
            out = after.setdefault(c,set())
            for a,histories in reach.items():
                t = min(a,b) if e.rank < fallback else -1
                out.update(_add(h,e.rank,t) for h in histories)
        reach = after
    return reach[-1]


def center(n, edges, fallback):
    return bits(len(paths(n,edges,fallback)))


def refines(fine, coarse):
    for a,b in zip(fine,coarse,strict=True):
        check = {}
        if any(check.setdefault(x,y) != y for x,y in zip(a,b,strict=True)):
            return False
    return True


def early_cost(true, times, clocks, deadline, service, fallback):
    """Carry the first choice and its expiry. Fall back when it expires.

    Buying a stale route ID alone cannot certify any remaining lifetime.
    Always using the last-slot winner respects the same clearance predicate.
    """
    k = len(true)
    def value(r,t):
        return max(0,min(241,deadline-t-times[r]+1))
    stop = late = hit = err = bad = prev = 0
    for rank, t in zip(true,clocks,strict=True):
        old = rank != true[0]
        err += old
        if old and rank != fallback:
            bad += 1
        r = fallback if old else true[0]
        stop += value(r,t)
        late += value(true[-1],t)
        hit += t+times[r]+service <= deadline
        prev += t+times[true[-1]]+service <= deadline
    return dict(stale=err/k, recover=bad/k, stop=stop/(241*k), late=late/(241*k),
                stop_won=hit/k, late_won=prev/k)
