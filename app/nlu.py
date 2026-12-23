"""Phân loại nội dung cuộc gọi cấp cứu (đã chuyển giọng nói thành chữ) thành loại bệnh và mức độ. Dựa trên từ khóa có trọng số, giải thích được."""
import re, unicodedata

def norm(t):
    t = unicodedata.normalize('NFD', t.lower().replace('đ', 'd'))
    return ''.join(c for c in t if unicodedata.category(c) != 'Mn')

TYPE_KW = {
 'Tim mạch': {'đau ngực': 3, 'tức ngực': 3, 'nhồi máu cơ tim': 4, 'nhồi máu': 3, 'đau tim': 4, 'tim đập': 2, 'ngừng tim': 4, 'đau lan ra tay': 3, 'toát mồ hôi': 1},
 'Đột quỵ': {'méo miệng': 4, 'liệt': 3, 'yếu nửa người': 4, 'tê nửa người': 3, 'nói ngọng': 3, 'nói khó': 2, 'đột quỵ': 4, 'tai biến': 3, 'mất tiếng': 2, 'nhìn mờ': 2, 'nói không rõ': 3},
 'Chấn thương': {'tai nạn': 3, 'té xe': 3, 'ngã': 2, 'gãy': 3, 'chảy máu': 3, 'xe tông': 4, 'va chạm': 3, 'rơi từ cao': 4, 'bị thương': 2, 'bỏng': 2, 'bị đâm': 3, 'bị chém': 3, 'đứt tay': 2},
 'Hô hấp': {'khó thở': 3, 'không thở được': 4, 'ngạt thở': 4, 'hen suyễn': 3, 'nghẹt thở': 3, 'đuối nước': 4, 'thở khò khè': 3, 'thiếu oxy': 3},
 'Sản khoa': {'chuyển dạ': 4, 'sắp sinh': 4, 'vỡ ối': 4, 'co thắt': 2, 'mang thai': 2, 'thai phụ': 3, 'ra máu âm đạo': 4, 'đau đẻ': 3},
 'Ngộ độc': {'ngộ độc': 4, 'uống nhầm': 4, 'ăn nhầm': 3, 'thuốc trừ sâu': 4, 'ngạt khí': 3, 'nhiễm độc': 3, 'quá liều': 4, 'uống thuốc ngủ': 3, 'rò rỉ gas': 3},
}
SEV_KW = {
 3: ['bất tỉnh', 'ngừng thở', 'không thở', 'ngừng tim', 'không tỉnh', 'co giật', 'mất nhiều máu', 'chảy máu nhiều', 'không phản ứng', 'hôn mê', 'tím tái', 'đuối nước', 'xe tông', 'rơi từ cao'],
 2: ['khó thở', 'đau ngực', 'tức ngực', 'méo miệng', 'liệt', 'yếu nửa người', 'gãy', 'chảy máu', 'tai nạn', 'chuyển dạ', 'vỡ ối', 'nói ngọng', 'ngộ độc', 'uống nhầm', 'quá liều', 'nhồi máu', 'té xe', 'ngất'],
 1: ['đau', 'sốt', 'nôn', 'chóng mặt', 'mệt', 'bỏng'],
}
def _has(t, k): return re.search(r'(?<!\w)' + re.escape(norm(k)) + r'(?!\w)', t) is not None

def analyze(text):
    t = norm(text); score, hits = {}, {}
    for ty, kws in TYPE_KW.items():
        for k, w in kws.items():
            if _has(t, k): score[ty] = score.get(ty, 0) + w; hits.setdefault(ty, []).append(k)
    sev, sev_hits = 1, []
    for lv in (1, 2, 3):
        for k in SEV_KW[lv]:
            if _has(t, k): sev = max(sev, lv); sev_hits.append(k)
    if not score: return dict(type='Khác', sev=sev, conf=0.0, keywords=sev_hits[:4])
    ty = max(score, key=score.get); tot = sum(score.values())
    return dict(type=ty, sev=sev, conf=round(min(1, score[ty]/4)*score[ty]/tot, 2), keywords=list(dict.fromkeys(hits[ty]+sev_hits))[:5])
