"""
hash_utils.py — 純函式工具集（無 Qt / macOS 依賴，可獨立測試）。
包含：感知雜湊、Hamming distance、分類猜測、尺寸格式化、快門速度轉換。
"""


def compute_dhash(path: str, hash_size: int = 8) -> str:
    """
    計算 dHash（差異雜湊）。
    回傳 16 進位字串（64 bits → 16 chars）；讀取失敗回傳空字串。
    """
    try:
        from PIL import Image
        img = Image.open(path).convert('L').resize(
            (hash_size + 1, hash_size), Image.LANCZOS)
        pixels = list(img.getdata()) if not hasattr(img, 'get_flattened_data') \
            else list(img.get_flattened_data())
        bits = []
        for row in range(hash_size):
            for col in range(hash_size):
                left  = pixels[row * (hash_size + 1) + col]
                right = pixels[row * (hash_size + 1) + col + 1]
                bits.append('1' if left > right else '0')
        return format(int(''.join(bits), 2), '016x')
    except Exception:
        return ''


def hamming(h1: str, h2: str) -> int:
    """兩個 hex 字串之間的 Hamming distance；格式非法時回傳 64。"""
    try:
        return bin(int(h1, 16) ^ int(h2, 16)).count('1')
    except Exception:
        return 64


def find_dup_id(phash: str, seen_hashes: list, threshold: int = 10) -> int:
    """
    在 seen_hashes [(phash_hex, photo_id), ...] 中找視覺重複。
    Hamming distance ≤ threshold 即視為重複，回傳對應 photo_id；找不到回傳 -1。
    """
    if not phash:
        return -1
    for existing_hash, existing_id in seen_hashes:
        if hamming(phash, existing_hash) <= threshold:
            return existing_id
    return -1


def guess_category(filename: str, tags: list) -> str:
    """根據檔名關鍵字猜測分類，無法判斷時回傳 'objects'。"""
    name = filename.lower()
    if any(w in name for w in ['cat', 'dog', 'pet', 'animal', '猫', '狗', '柴']):
        return 'pets'
    if any(w in name for w in ['food', 'meal', 'ramen', '拉麵', '美食', '料理']):
        return 'food'
    if any(w in name for w in ['mountain', 'trail', 'sea', 'nature', '山', '海', '風景']):
        return 'places'
    if any(w in name for w in ['portrait', 'family', '聚餐', '合照', '人物']):
        return 'people'
    return 'objects'


def format_size(b: int) -> str:
    """將位元組數轉換為人類可讀的尺寸字串。"""
    if b > 1024 ** 3:
        return f"{b / 1024 ** 3:.1f} GB"
    if b > 1024 ** 2:
        return f"{b / 1024 ** 2:.1f} MB"
    return f"{b / 1024:.0f} KB"


def ratio_to_str(val) -> str:
    """將 EXIF ExposureTime tuple 轉換為快門速度字串，格式不合回傳空字串。"""
    if isinstance(val, tuple) and val[1] != 0:
        r = val[0] / val[1]
        return f"1/{int(1 / r)}s" if r < 1 else f"{r:.1f}s"
    return ''
