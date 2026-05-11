"""
tests/test_database.py — DatabaseManager 與 Photo dataclass 的單元測試。
使用 in-memory SQLite，不依賴磁碟或 UI。
"""
import pytest
from app.database import DatabaseManager, Photo


# ── Photo dataclass ──────────────────────────────────────────────────────────

class TestPhotoDataclass:
    def test_ext_uppercase(self):
        p = Photo(name="IMG_0001.jpg")
        assert p.ext == "JPG"

    def test_ext_heic(self):
        p = Photo(name="photo.HEIC")
        assert p.ext == "HEIC"

    def test_is_raw_true(self):
        p = Photo(file_type="raw")
        assert p.is_raw is True

    def test_is_raw_false(self):
        p = Photo(file_type="jpg")
        assert p.is_raw is False

    def test_star_str_zero(self):
        p = Photo(rating=0)
        assert p.star_str() == "☆☆☆☆☆"

    def test_star_str_five(self):
        p = Photo(rating=5)
        assert p.star_str() == "★★★★★"

    def test_star_str_partial(self):
        p = Photo(rating=3)
        assert p.star_str() == "★★★☆☆"


# ── 基本 CRUD ─────────────────────────────────────────────────────────────────

class TestInsertAndRetrieve:
    def test_insert_returns_id(self, db, sample_photo):
        pid = db.insert_photo(sample_photo)
        assert isinstance(pid, int)
        assert pid > 0

    def test_retrieve_by_id(self, db, sample_photo):
        pid = db.insert_photo(sample_photo)
        photos = db.get_photos(nav='all')
        assert any(p.id == pid for p in photos)

    def test_insert_same_path_replaces(self, db, sample_photo):
        db.insert_photo(sample_photo)
        sample_photo.category = "people"
        db.insert_photo(sample_photo)
        assert db.count() == 1

    def test_count_increases_on_insert(self, db, sample_photo):
        assert db.count() == 0
        db.insert_photo(sample_photo)
        assert db.count() == 1

    def test_delete_photo(self, db, sample_photo):
        pid = db.insert_photo(sample_photo)
        db.delete_photo(pid)
        assert db.count() == 0


# ── 欄位更新 ──────────────────────────────────────────────────────────────────

class TestFieldUpdates:
    def test_set_rating(self, db, sample_photo):
        pid = db.insert_photo(sample_photo)
        db.set_rating(pid, 4)
        photos = db.get_photos(nav='all')
        assert photos[0].rating == 4

    def test_set_fav_true(self, db, sample_photo):
        pid = db.insert_photo(sample_photo)
        db.set_fav(pid, True)
        photos = db.get_photos(nav='favorites')
        assert len(photos) == 1

    def test_set_fav_false(self, db, sample_photo):
        pid = db.insert_photo(sample_photo)
        db.set_fav(pid, True)
        db.set_fav(pid, False)
        assert db.count_fav() == 0

    def test_set_dup(self, db, sample_photo):
        pid = db.insert_photo(sample_photo)
        db.set_dup(pid, True)
        assert db.count_dup() == 1
        db.set_dup(pid, False)
        assert db.count_dup() == 0


# ── 計數方法 ──────────────────────────────────────────────────────────────────

class TestCountMethods:
    def test_count_fav(self, db, sample_photo):
        pid = db.insert_photo(sample_photo)
        assert db.count_fav() == 0
        db.set_fav(pid, True)
        assert db.count_fav() == 1

    def test_count_dup(self, db, sample_photo):
        sample_photo.is_dup = True
        db.insert_photo(sample_photo)
        assert db.count_dup() == 1

    def test_count_rated5(self, db, sample_photo):
        pid = db.insert_photo(sample_photo)
        assert db.count_rated5() == 0
        db.set_rating(pid, 5)
        assert db.count_rated5() == 1

    def test_count_photos_filtered_by_type(self, db, sample_photo):
        db.insert_photo(sample_photo)
        assert db.count_photos_filtered(file_type='jpg') == 1
        assert db.count_photos_filtered(file_type='raw') == 0


# ── _build_where 查詢條件 ─────────────────────────────────────────────────────

class TestBuildWhere:
    def test_nav_all_no_condition(self, db):
        where, params = db._build_where(nav='all')
        assert 'is_fav' not in where
        assert 'is_dup' not in where

    def test_nav_favorites(self, db):
        where, _ = db._build_where(nav='favorites')
        assert 'is_fav=1' in where

    def test_nav_rated5(self, db):
        where, _ = db._build_where(nav='rated5')
        assert 'rating=5' in where

    def test_nav_dup_scan(self, db):
        where, _ = db._build_where(nav='dup_scan')
        assert 'is_dup=1' in where

    def test_nav_category(self, db):
        where, params = db._build_where(nav='people')
        assert 'category=?' in where
        assert 'people' in params

    def test_search_adds_conditions(self, db):
        where, params = db._build_where(search='beach')
        assert 'LIKE ?' in where
        assert any('%beach%' == p for p in params)

    def test_folder_filter(self, db):
        where, params = db._build_where(folder='Vacation')
        assert 'folder=?' in where
        assert 'Vacation' in params

    def test_rating_filter_ge3(self, db):
        where, _ = db._build_where(rating_filter='ge3')
        assert 'rating>=3' in where

    def test_rating_filter_zero(self, db):
        where, _ = db._build_where(rating_filter='0')
        assert 'rating=0' in where


# ── phash / 重複偵測 ──────────────────────────────────────────────────────────

class TestDuplicateDetection:
    def test_get_all_phashes_empty(self, db):
        assert db.get_all_phashes() == []

    def test_get_all_phashes_returns_list(self, db, sample_photo):
        sample_photo.phash = 'abcd1234abcd1234'
        pid = db.insert_photo(sample_photo)
        result = db.get_all_phashes()
        assert (pid, 'abcd1234abcd1234') in result

    def test_get_all_phashes_skips_empty(self, db, sample_photo):
        sample_photo.phash = ''
        db.insert_photo(sample_photo)
        assert db.get_all_phashes() == []

    def test_find_and_mark_duplicates_identical_hash(self, db):
        p1 = Photo(name="a.jpg", path="/a.jpg", folder="f", file_type="jpg",
                   phash="aaaaaaaaaaaaaaaa")
        p2 = Photo(name="b.jpg", path="/b.jpg", folder="f", file_type="jpg",
                   phash="aaaaaaaaaaaaaaaa")
        db.insert_photo(p1)
        db.insert_photo(p2)
        count = db.find_and_mark_duplicates(threshold=10)
        assert count == 2
        assert db.count_dup() == 2

    def test_find_and_mark_duplicates_different_hash(self, db):
        # 兩張完全不同的圖（hash 差距大）
        p1 = Photo(name="a.jpg", path="/a.jpg", folder="f", file_type="jpg",
                   phash="0000000000000000")
        p2 = Photo(name="b.jpg", path="/b.jpg", folder="f", file_type="jpg",
                   phash="ffffffffffffffff")
        db.insert_photo(p1)
        db.insert_photo(p2)
        count = db.find_and_mark_duplicates(threshold=10)
        assert count == 0
        assert db.count_dup() == 0

    def test_find_and_mark_duplicates_no_phash(self, db, sample_photo):
        db.insert_photo(sample_photo)
        count = db.find_and_mark_duplicates()
        assert count == 0

    def test_find_and_mark_clears_old_flags(self, db):
        # 先手動標記，再重新掃描，確認舊標記被清除
        p = Photo(name="a.jpg", path="/a.jpg", folder="f", file_type="jpg",
                  is_dup=True, phash="")
        db.insert_photo(p)
        assert db.count_dup() == 1
        db.find_and_mark_duplicates()
        assert db.count_dup() == 0

    def test_phash_persisted_after_insert(self, db, sample_photo):
        sample_photo.phash = "deadbeefdeadbeef"
        pid = db.insert_photo(sample_photo)
        row = db.conn.execute(
            "SELECT phash FROM photos WHERE id=?", (pid,)
        ).fetchone()
        assert row["phash"] == "deadbeefdeadbeef"
