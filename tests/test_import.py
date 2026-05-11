"""
tests/test_import.py — 純邏輯測試：dHash、Hamming、分類猜測、輔助方法。
不啟動 Qt、不讀真實資料庫、不呼叫 macOS Vision API。
"""
import pytest
from app.hash_utils import (
    compute_dhash, hamming, find_dup_id,
    guess_category, format_size, ratio_to_str,
)


# ── dHash 計算 ────────────────────────────────────────────────────────────────

class TestComputeDhash:
    def test_returns_hex_string(self, tmp_image):
        h = compute_dhash(str(tmp_image))
        assert isinstance(h, str)
        assert len(h) == 16
        int(h, 16)                      # 必須是合法 hex

    def test_invalid_path_returns_empty(self):
        assert compute_dhash("/nonexistent/photo.jpg") == ""

    def test_same_image_same_hash(self, tmp_image):
        assert compute_dhash(str(tmp_image)) == compute_dhash(str(tmp_image))

    def test_similar_images_close_hash(self, tmp_image, tmp_image_similar):
        dist = hamming(
            compute_dhash(str(tmp_image)),
            compute_dhash(str(tmp_image_similar))
        )
        assert dist <= 10

    def test_different_images_far_hash(self, tmp_image, tmp_image_different):
        dist = hamming(
            compute_dhash(str(tmp_image)),
            compute_dhash(str(tmp_image_different))
        )
        assert dist > 10


# ── Hamming distance ──────────────────────────────────────────────────────────

class TestHamming:
    def test_identical_hashes(self):
        assert hamming("0000000000000000", "0000000000000000") == 0

    def test_one_bit_different(self):
        assert hamming("0000000000000000", "0000000000000001") == 1

    def test_all_bits_different(self):
        assert hamming("0000000000000000", "ffffffffffffffff") == 64

    def test_invalid_hash_returns_64(self):
        assert hamming("gg", "00") == 64


# ── find_dup_id ───────────────────────────────────────────────────────────────

class TestFindDupId:
    def test_finds_identical_hash(self):
        seen = [("aaaaaaaaaaaaaaaa", 42)]
        assert find_dup_id("aaaaaaaaaaaaaaaa", seen) == 42

    def test_finds_close_hash(self):
        seen = [("0000000000000000", 7)]
        assert find_dup_id("0000000000000001", seen) == 7

    def test_no_match_returns_minus_one(self):
        seen = [("0000000000000000", 1)]
        assert find_dup_id("ffffffffffffffff", seen) == -1

    def test_empty_seen_list(self):
        assert find_dup_id("aaaaaaaaaaaaaaaa", []) == -1

    def test_empty_hash_returns_minus_one(self):
        assert find_dup_id("", [("aaaaaaaaaaaaaaaa", 1)]) == -1


# ── guess_category ────────────────────────────────────────────────────────────

class TestGuessCategory:
    def test_cat_in_filename(self):
        assert guess_category("my_cat_photo.jpg", []) == "pets"

    def test_dog_in_filename(self):
        assert guess_category("dog_walk.jpg", []) == "pets"

    def test_food_in_filename(self):
        assert guess_category("ramen_lunch.jpg", []) == "food"

    def test_mountain_in_filename(self):
        assert guess_category("mountain_hike.jpg", []) == "places"

    def test_portrait_in_filename(self):
        assert guess_category("portrait_2024.jpg", []) == "people"

    def test_default_objects(self):
        assert guess_category("img_0001.jpg", []) == "objects"


# ── format_size ───────────────────────────────────────────────────────────────

class TestFormatSize:
    def test_bytes_to_kb(self):
        assert format_size(512) == "0 KB"

    def test_kilobytes(self):
        assert format_size(2048) == "2 KB"

    def test_megabytes(self):
        assert format_size(2 * 1024 ** 2) == "2.0 MB"

    def test_gigabytes(self):
        assert format_size(3 * 1024 ** 3) == "3.0 GB"


# ── ratio_to_str (shutter speed) ─────────────────────────────────────────────

class TestRatioToStr:
    def test_fractional_shutter(self):
        assert ratio_to_str((1, 250)) == "1/250s"

    def test_long_exposure(self):
        assert ratio_to_str((2, 1)) == "2.0s"

    def test_invalid_returns_empty(self):
        assert ratio_to_str(None) == ""

    def test_zero_denominator_returns_empty(self):
        assert ratio_to_str((1, 0)) == ""
