import random

def make_world(g, seed=3):
    """8 bệnh viện mẫu, mỗi bệnh viện có đội xe cứu thương riêng. Thay bằng bệnh viện thật: sửa tên, tọa độ lệch, số xe."""
    lat = sum(v[0] for v in g.nodes.values())/len(g.nodes); lon = sum(v[1] for v in g.nodes.values())/len(g.nodes)
    spec = [('BV mẫu 1 - Chấn thương', ['Chấn thương', 'Khác'], 5, .014, -.018, 3), ('BV mẫu 2 - Tim mạch', ['Tim mạch', 'Khác'], 4, -.010, .016, 3),
            ('BV mẫu 3 - Đột quỵ', ['Đột quỵ', 'Khác'], 3, -.018, -.012, 2), ('BV mẫu 4 - Đa khoa', ['Hô hấp', 'Ngộ độc', 'Khác'], 6, .008, .020, 3),
            ('BV mẫu 5 - Sản Nhi', ['Sản khoa', 'Khác'], 4, .019, .004, 2), ('BV mẫu 6 - Hô hấp', ['Hô hấp', 'Ngộ độc', 'Khác'], 4, -.004, -.022, 2),
            ('BV mẫu 7 - Đa khoa', ['Chấn thương', 'Tim mạch', 'Khác'], 5, -.019, .003, 3), ('BV mẫu 8 - Cấp cứu', ['Chấn thương', 'Đột quỵ', 'Tim mạch', 'Khác'], 5, .002, .002, 3)]
    hosps, ambs = [], []
    for i, (n, sp, b, dy, dx, k) in enumerate(spec):
        node = g.nearest(lat+dy, lon+dx); hosps.append(dict(id=i, name=n, sp=sp, beds=b, node=node))
        for j in range(k):
            ambs.append(dict(id=f'XE-{i+1}{j+1}', home=i, node=node, pos=g.nodes[node], status='free', case=None, path=[], gps_t=0, carry=0.0))
    return ambs, hosps
