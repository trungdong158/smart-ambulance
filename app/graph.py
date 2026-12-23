import math, heapq, os, pickle, random, datetime

def hav(a, b):
    la1, lo1 = map(math.radians, a); la2, lo2 = map(math.radians, b)
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 12742000*math.asin(math.sqrt(h))

def rush():
    t = datetime.datetime.now(); h = t.hour + t.minute/60
    return 1.5 if 7 <= h < 9 or 16.5 <= h < 19 else 1.0

class Graph:
    """Đồ thị đường có hướng. Thời gian đi = chiều dài / tốc độ x hệ số tắc đường x hệ số giờ cao điểm."""
    def __init__(s, nodes, edges):
        s.nodes, s.adj, s.base, s.mult, s.rush, s.jams = nodes, {n: [] for n in nodes}, {}, {}, rush(), []
        for u, v, l, kmh in edges:
            t = l/(kmh/3.6); s.adj[u].append((v, t)); s.base[(u, v)] = t
    def w(s, u, v): return s.base[(u, v)]*s.mult.get((u, v), 1.0)*s.rush
    def dijkstra(s, src, targets=()):
        d, prev, done, need, pq = {src: 0.0}, {}, set(), set(targets), [(0.0, src)]
        while pq:
            du, u = heapq.heappop(pq)
            if u in done: continue
            done.add(u); need.discard(u)
            if targets and not need: break
            for v, _ in s.adj[u]:
                nd = du + s.w(u, v)
                if nd < d.get(v, 1e18): d[v] = nd; prev[v] = u; heapq.heappush(pq, (nd, v))
        return d, prev
    def path(s, prev, src, dst):
        p = [dst]
        while p[-1] != src:
            if p[-1] not in prev: return [src]
            p.append(prev[p[-1]])
        return p[::-1]
    def nearest(s, lat, lon):
        return min(s.nodes, key=lambda n: (s.nodes[n][0]-lat)**2 + ((s.nodes[n][1]-lon)*0.98)**2)
    def add_jam(s, lat, lon, r, f):
        s.jams.append((lat, lon, r, f))
        for u, nb in s.adj.items():
            if hav(s.nodes[u], (lat, lon)) < r:
                for v, _ in nb: s.mult[(u, v)] = max(s.mult.get((u, v), 1), f)
    def clear_jams(s): s.mult.clear(); s.jams.clear()

def synthetic(c, n=32, step=160):
    random.seed(7); nodes, edges = {}, []
    for i in range(n):
        for j in range(n): nodes[i*n+j] = (c[0]+(i-n/2)*step/111320, c[1]+(j-n/2)*step/111320)
    for i in range(n):
        for j in range(n):
            for di, dj in ((0, 1), (1, 0)):
                if i+di < n and j+dj < n and random.random() > 0.08:
                    k, L = random.choice((20, 30, 40, 50)), step*random.uniform(.8, 1.3)
                    a, b = i*n+j, (i+di)*n+j+dj; edges += [(a, b, L, k), (b, a, L, k)]
    adj = {}
    for a, b, *_ in edges: adj.setdefault(a, []).append(b)
    seen, stack = set(), [0]
    while stack:
        u = stack.pop()
        if u in seen: continue
        seen.add(u); stack += adj.get(u, [])
    return {k: v for k, v in nodes.items() if k in seen}, [e for e in edges if e[0] in seen and e[1] in seen]

def speed(m):
    try: return float(str(m[0] if isinstance(m, list) else m).split()[0])
    except Exception: return 30.0

def load(center=(10.7769, 106.7009), dist=4000, cache='data/graph.pkl'):
    """Lần đầu: tải mạng đường thật quanh trung tâm TP.HCM từ OpenStreetMap (cần internet). Lỗi thì dùng đồ thị mô phỏng."""
    if os.path.exists(cache):
        g=pickle.load(open(cache,'rb'))
        if not hasattr(g,'source'): g.source='cached_graph'
        g.rush=rush()
        return g
    try:
        import osmnx as ox
        G = ox.truncate.largest_component(ox.graph_from_point(center, dist=dist, network_type='drive'), strongly=True)
        nodes = {n: (d['y'], d['x']) for n, d in G.nodes(data=True)}
        edges = [(u, v, d['length'], speed(d.get('maxspeed'))) for u, v, d in G.edges(data=True)]
        g = Graph(nodes, edges); g.source = 'openstreetmap'; os.makedirs(os.path.dirname(cache), exist_ok=True); pickle.dump(g, open(cache, 'wb'))
        print('Loaded OSM:', len(nodes), 'nodes'); return g
    except Exception as e:
        print('OSM unavailable, using synthetic demo graph:', repr(e)[:80]); g = Graph(*synthetic(center)); g.source = 'synthetic_demo'; return g
