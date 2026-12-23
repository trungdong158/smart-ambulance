import random

def make_world(g, seed=3):
    """Danh mục cơ sở y tế và điểm xe theo địa chỉ thực tại TP.HCM.

    Số slot/xe là dữ liệu mô phỏng để chạy quy trình; không đại diện cho trạng thái
    trực tiếp hoặc năng lực vận hành của từng cơ sở.
    """
    spec = [
        ("Bệnh viện Chợ Rẫy", ["Chấn thương", "Tim mạch", "Đột quỵ", "Khác"], 6, 10.7557, 106.6592, 3),
        ("Bệnh viện Nhân dân 115", ["Chấn thương", "Tim mạch", "Hô hấp", "Khác"], 6, 10.7548, 106.6764, 3),
        ("Bệnh viện Quận 7", ["Chấn thương", "Hô hấp", "Khác"], 4, 10.7357, 106.7227, 2),
        ("Bệnh viện Gia Định", ["Chấn thương", "Ngộ độc", "Khác"], 5, 10.8043, 106.6781, 3),
        ("Bệnh viện Nhi đồng 1", ["Sản khoa", "Hô hấp", "Khác"], 4, 10.7689, 106.6657, 2),
        ("Bệnh viện Từ Dũ", ["Sản khoa", "Khác"], 4, 10.7684, 106.6855, 2),
        ("Bệnh viện Trưng Vương", ["Đột quỵ", "Tim mạch", "Chấn thương", "Khác"], 5, 10.7830, 106.6910, 3),
        ("Bệnh viện Thống Nhất", ["Chấn thương", "Đột quỵ", "Tim mạch", "Khác"], 5, 10.7902, 106.6543, 3),
    ]
    hosps, ambs = [], []
    for i, (name, specialties, beds, lat, lon, vehicle_count) in enumerate(spec):
        node = g.nearest(lat, lon)
        hosps.append(dict(id=i, name=name, sp=specialties, beds=beds, node=node))
        k = vehicle_count
        for j in range(k):
            ambs.append(dict(
                id=f"XE-{i + 1:02d}-{j + 1:02d}",
                home=i,
                node=node,
                pos=g.nodes[node],
                status="free",
                case=None,
                path=[],
                gps_t=0,
                carry=0.0,
            ))
    return ambs, hosps
