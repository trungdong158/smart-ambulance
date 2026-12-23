import random, statistics
from scipy.optimize import linear_sum_assignment
from .graph import hav

TYPES = ['Chấn thương', 'Tim mạch', 'Đột quỵ', 'Hô hấp', 'Sản khoa', 'Ngộ độc', 'Khác']
SEV_W = {0: 1.0, 1: 1.5, 2: 2.5, 3: 4.0}
PEN = 900.0  # giả định: sai chuyên khoa hoặc hết giường = cộng 15 phút chuyển viện

def fits(h, c): return h['beds'] > 0 and c['type'] in h['sp']

def best_hospital(g, c, hosps):
    d, _ = g.dijkstra(c['node'], [h['node'] for h in hosps])
    h = min(hosps, key=lambda h: d.get(h['node'], 1e9) + (0 if fits(h, c) else PEN))
    return h, d.get(h['node'], 1e9)

def plan(g, ambs, hosps, cases):
    """Hungarian trên ma trận (thời gian đến x trọng số mức độ). Ca nặng nhất được xét trước khi thiếu xe."""
    free = [a for a in ambs if a['status'] == 'free']
    cases = sorted(cases, key=lambda c: (-c['sev'], c['id']))[:len(free)]
    if not free or not cases: return {}
    tg, cache, D = [c['node'] for c in cases], {}, []
    for a in free:  # xe cùng bệnh viện chung một lần Dijkstra
        if a['node'] not in cache: cache[a['node']] = g.dijkstra(a['node'], tg)[0]
        D.append(cache[a['node']])
    cost = [[D[i].get(c['node'], 1e9)*SEV_W[c['sev']] for c in cases] for i in range(len(free))]
    out = {}
    for i, j in zip(*linear_sum_assignment(cost)):
        if cost[i][j] >= 1e9: continue
        c = cases[j]; h, t2 = best_hospital(g, c, hosps)
        out[c['id']] = dict(amb=free[i], hosp=h, t1=D[i][c['node']], t2=t2, total=D[i][c['node']]+t2+(0 if fits(h, c) else PEN))
    return out

def baseline(g, free, hosps, c):
    """Cách điều phối thông thường: xe gần nhất và bệnh viện gần nhất (đường chim bay)."""
    p = g.nodes[c['node']]
    a = min(free, key=lambda a: hav(g.nodes[a['node']], p)); h = min(hosps, key=lambda h: hav(g.nodes[h['node']], p))
    t1 = g.dijkstra(a['node'], [c['node']])[0].get(c['node'], 1e9); t2 = g.dijkstra(c['node'], [h['node']])[0].get(h['node'], 1e9)
    return dict(amb=a, hosp=h, t1=t1, t2=t2, total=t1+t2+(0 if fits(h, c) else PEN))

def pct(x, q): x = sorted(x); return x[min(len(x)-1, int(q*len(x)))]
def summ(x): return dict(mean=round(statistics.mean(x)/60, 2), p50=round(pct(x, .5)/60, 2), p95=round(pct(x, .95)/60, 2)) if x else None

def benchmark(g, ambs, hosps, n=100, batches=30, seed=1):
    rnd = random.Random(seed); nodes = list(g.nodes)
    mk = lambda i: dict(id=i, node=rnd.choice(nodes), type=rnd.choice(TYPES), sev=rnd.choice([0, 1, 1, 2, 2, 3]))
    free = [dict(a, status='free') for a in ambs]; hs = [dict(h) for h in hosps]
    B, S, wrong = [], [], 0
    for i in range(n):
        c = mk(i); b = baseline(g, free, hs, c); s = plan(g, free, hs, [c])[i]
        B.append(b['total']); S.append(s['total']); wrong += not fits(b['hosp'], c)
    bb, ss = [], []
    for k in range(batches):  # 5 ca đồng thời, đo thời gian xe đến của ca nặng
        cs = [mk(1000+k*10+j) for j in range(5)]; pool = list(free); res = plan(g, free, hs, cs)
        for c in cs:
            if not pool: break
            r = baseline(g, pool, hs, c); pool.remove(r['amb'])
            if c['sev'] >= 2 and c['id'] in res: bb.append(r['t1']); ss.append(res[c['id']]['t1'])
    return dict(cases=n, tong_thoi_gian_phut=dict(gan_nhat=summ(B), smart=summ(S)),
                giam_trung_binh_pct=round((1-statistics.mean(S)/statistics.mean(B))*100, 1),
                gan_nhat_sai_benh_vien_pct=round(100*wrong/n, 1),
                ca_nang_dong_thoi_phut=dict(gan_nhat=summ(bb), smart=summ(ss)),
                gia_dinh=f'phạt {int(PEN/60)} phút nếu sai chuyên khoa hoặc hết giường')

if __name__ == '__main__':
    import json
    from .graph import load
    from .world import make_world
    g = load(); a, h = make_world(g); print(json.dumps(benchmark(g, a, h, 300), ensure_ascii=False, indent=1))
