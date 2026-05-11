"""
database.py — SQLite 資料庫管理
使用 Python 內建的 sqlite3，不需要額外安裝
"""
import sqlite3
import os
import hashlib
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime


# ── 資料模型 ──────────────────────────────────────────────
@dataclass
class Photo:
    id: int = 0
    name: str = ""
    path: str = ""
    folder: str = ""
    file_type: str = ""       # jpg, raw, png, heic
    category: str = ""        # people, pets, places, food, objects
    size_text: str = ""
    size_bytes: int = 0
    date_taken: str = ""
    time_taken: str = ""
    width: int = 0
    height: int = 0
    gps: Optional[str] = None
    location: str = ""
    is_dup: bool = False
    rating: int = 0
    is_fav: bool = False
    # EXIF
    camera: str = ""
    lens: str = ""
    iso: str = ""
    shutter: str = ""
    aperture: str = ""
    focal: str = ""
    # 關聯資料
    tags: list = field(default_factory=list)
    ai_tags: list = field(default_factory=list)
    faces: list = field(default_factory=list)
    # 縮圖快取路徑
    thumb_path: str = ""
    # 感知雜湊（用於視覺相似度去重）
    phash: str = ""

    @property
    def ext(self):
        return Path(self.name).suffix.upper().lstrip('.')

    @property
    def is_raw(self):
        return self.file_type == 'raw'

    def star_str(self):
        return '★' * self.rating + '☆' * (5 - self.rating)


# ── 資料庫管理器 ──────────────────────────────────────────
class DatabaseManager:
    def __init__(self, db_path: str = None):
        if db_path is None:
            home = Path.home()
            data_dir = home / "Library" / "Application Support" / "PhotoVault"
            data_dir.mkdir(parents=True, exist_ok=True)
            db_path = str(data_dir / "photovault.db")

        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")   # 更快的寫入
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("PRAGMA cache_size=10000")
        self._create_schema()
        self._seed_if_empty()

    def _create_schema(self):
        self.conn.executescript("""
        CREATE TABLE IF NOT EXISTS photos (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            path        TEXT UNIQUE,
            folder      TEXT,
            file_type   TEXT,
            category    TEXT,
            size_text   TEXT,
            size_bytes  INTEGER DEFAULT 0,
            date_taken  TEXT,
            time_taken  TEXT,
            width       INTEGER DEFAULT 0,
            height      INTEGER DEFAULT 0,
            gps         TEXT,
            location    TEXT,
            is_dup      INTEGER DEFAULT 0,
            rating      INTEGER DEFAULT 0,
            is_fav      INTEGER DEFAULT 0,
            thumb_path  TEXT,
            phash       TEXT DEFAULT '',
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS exif (
            photo_id  INTEGER PRIMARY KEY,
            camera    TEXT,
            lens      TEXT,
            iso       TEXT,
            shutter   TEXT,
            aperture  TEXT,
            focal     TEXT,
            FOREIGN KEY (photo_id) REFERENCES photos(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS tags (
            photo_id  INTEGER,
            tag       TEXT,
            PRIMARY KEY (photo_id, tag),
            FOREIGN KEY (photo_id) REFERENCES photos(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS ai_tags (
            photo_id  INTEGER,
            tag       TEXT,
            PRIMARY KEY (photo_id, tag),
            FOREIGN KEY (photo_id) REFERENCES photos(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS faces (
            photo_id  INTEGER,
            name      TEXT,
            PRIMARY KEY (photo_id, name),
            FOREIGN KEY (photo_id) REFERENCES photos(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS albums (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            name      TEXT NOT NULL,
            type      TEXT DEFAULT 'manual',
            condition TEXT
        );

        CREATE TABLE IF NOT EXISTS album_photos (
            album_id  INTEGER,
            photo_id  INTEGER,
            PRIMARY KEY (album_id, photo_id)
        );

        CREATE INDEX IF NOT EXISTS idx_date     ON photos(date_taken);
        CREATE INDEX IF NOT EXISTS idx_rating   ON photos(rating);
        CREATE INDEX IF NOT EXISTS idx_fav      ON photos(is_fav);
        CREATE INDEX IF NOT EXISTS idx_folder   ON photos(folder);
        CREATE INDEX IF NOT EXISTS idx_category ON photos(category);
        CREATE INDEX IF NOT EXISTS idx_type     ON photos(file_type);
        CREATE INDEX IF NOT EXISTS idx_dup      ON photos(is_dup);
        CREATE INDEX IF NOT EXISTS idx_thumb    ON photos(thumb_path)
            WHERE thumb_path IS NOT NULL AND thumb_path != '';
        CREATE INDEX IF NOT EXISTS idx_phash    ON photos(phash)
            WHERE phash IS NOT NULL AND phash != '';
        """)
        self.conn.commit()
        # 舊資料庫 migration：補上 phash 欄位
        cols = {r[1] for r in self.conn.execute("PRAGMA table_info(photos)")}
        if 'phash' not in cols:
            self.conn.execute("ALTER TABLE photos ADD COLUMN phash TEXT DEFAULT ''")
            self.conn.commit()

    # ── Row → Photo ──────────────────────────────────────
    def _row_to_photo(self, row) -> Photo:
        if row is None:
            return None
        d = dict(row)
        pid = d['id']

        exif = self.conn.execute(
            "SELECT * FROM exif WHERE photo_id=?", (pid,)
        ).fetchone()
        exif = dict(exif) if exif else {}

        tags  = [r['tag'] for r in self.conn.execute("SELECT tag FROM tags WHERE photo_id=?", (pid,))]
        aitag = [r['tag'] for r in self.conn.execute("SELECT tag FROM ai_tags WHERE photo_id=?", (pid,))]
        faces = [r['name'] for r in self.conn.execute("SELECT name FROM faces WHERE photo_id=?", (pid,))]

        return Photo(
            id=pid, name=d.get('name',''), path=d.get('path',''),
            folder=d.get('folder',''), file_type=d.get('file_type',''),
            category=d.get('category',''), size_text=d.get('size_text',''),
            size_bytes=d.get('size_bytes',0), date_taken=d.get('date_taken',''),
            time_taken=d.get('time_taken',''), width=d.get('width',0),
            height=d.get('height',0), gps=d.get('gps'),
            location=d.get('location',''), is_dup=bool(d.get('is_dup',0)),
            rating=d.get('rating',0), is_fav=bool(d.get('is_fav',0)),
            thumb_path=d.get('thumb_path',''),
            camera=exif.get('camera',''), lens=exif.get('lens',''),
            iso=exif.get('iso',''), shutter=exif.get('shutter',''),
            aperture=exif.get('aperture',''), focal=exif.get('focal',''),
            tags=tags, ai_tags=aitag, faces=faces,
            phash=d.get('phash','') or ''
        )

    # ── Row → Photo（快速版，不查子表）──────────────────────
    def _row_to_photo_basic(self, row) -> Photo:
        """
        快速轉換：只讀取 photos 表，不做 exif/tags/faces 的額外查詢。
        適合格狀視圖大量顯示時使用，效能比 _row_to_photo 快 4–5 倍。
        """
        if row is None:
            return None
        d = dict(row)
        return Photo(
            id=d['id'], name=d.get('name', ''), path=d.get('path', ''),
            folder=d.get('folder', ''), file_type=d.get('file_type', ''),
            category=d.get('category', ''), size_text=d.get('size_text', ''),
            size_bytes=d.get('size_bytes', 0), date_taken=d.get('date_taken', ''),
            time_taken=d.get('time_taken', ''), width=d.get('width', 0),
            height=d.get('height', 0), gps=d.get('gps'),
            location=d.get('location', ''), is_dup=bool(d.get('is_dup', 0)),
            rating=d.get('rating', 0), is_fav=bool(d.get('is_fav', 0)),
            thumb_path=d.get('thumb_path', ''),
            phash=d.get('phash', '') or ''
            # tags / ai_tags / faces 保持空列表（預設值）
        )

    # ── 輔助：組建 WHERE 子句 ─────────────────────────────
    def _build_where(self, nav='all', folder=None, file_type=None,
                     show_dup=False, show_nogps=False,
                     rating_filter='all', search=''):
        """回傳 (where_clause_str, params_list)"""
        conds, params = [], []

        if nav == 'favorites':
            conds.append('is_fav=1')
        elif nav == 'rated5':
            conds.append('rating=5')
        elif nav == 'dup_scan':
            conds.append('is_dup=1')
        elif nav in ('people', 'pets', 'places', 'food', 'objects'):
            conds.append('category=?'); params.append(nav)

        if folder:
            conds.append('folder=?'); params.append(folder)

        if file_type:
            conds.append('file_type=?'); params.append(file_type)

        if show_dup:   conds.append('is_dup=1')
        if show_nogps: conds.append('gps IS NULL')

        if rating_filter == 'ge3':
            conds.append('rating>=3')
        elif rating_filter == '0':
            conds.append('rating=0')
        elif rating_filter.isdigit() and rating_filter != 'all':
            conds.append('rating=?'); params.append(int(rating_filter))

        if search:
            q = f'%{search}%'
            conds.append("""(
                name LIKE ? OR location LIKE ? OR category LIKE ?
                OR id IN (SELECT photo_id FROM tags WHERE tag LIKE ?)
                OR id IN (SELECT photo_id FROM ai_tags WHERE tag LIKE ?)
                OR id IN (SELECT photo_id FROM exif WHERE camera LIKE ?)
                OR id IN (SELECT photo_id FROM faces WHERE name LIKE ?)
            )""")
            params.extend([q, q, q, q, q, q, q])

        where = ('WHERE ' + ' AND '.join(conds)) if conds else ''
        return where, params

    @staticmethod
    def _sort_clause(sort: str) -> str:
        order_map = {
            'date-desc':   'date_taken DESC, time_taken DESC',
            'date-asc':    'date_taken ASC, time_taken ASC',
            'rating-desc': 'rating DESC',
            'name-asc':    'name ASC',
            'size-desc':   'size_bytes DESC',
        }
        return order_map.get(sort, 'date_taken DESC')

    # ── 快速分頁查詢（格狀視圖專用）─────────────────────────
    def get_photos_basic(self, nav='all', folder=None, file_type=None,
                         show_dup=False, show_nogps=False,
                         rating_filter='all', search='', sort='date-desc',
                         limit: int = None, offset: int = 0) -> list:
        """
        快速版查詢：只讀 photos 表（不 JOIN exif/tags/faces），
        支援 LIMIT/OFFSET 分頁。適合格狀視圖使用。
        """
        where, params = self._build_where(
            nav, folder, file_type, show_dup, show_nogps, rating_filter, search
        )
        order = self._sort_clause(sort)

        if limit is not None:
            sql = f"SELECT * FROM photos {where} ORDER BY {order} LIMIT ? OFFSET ?"
            params = params + [limit, offset]
        else:
            sql = f"SELECT * FROM photos {where} ORDER BY {order}"

        rows = self.conn.execute(sql, params).fetchall()
        return [self._row_to_photo_basic(r) for r in rows]

    def count_photos_filtered(self, nav='all', folder=None, file_type=None,
                               show_dup=False, show_nogps=False,
                               rating_filter='all', search='') -> int:
        """計算符合篩選條件的照片總數（用於分頁計算）"""
        where, params = self._build_where(
            nav, folder, file_type, show_dup, show_nogps, rating_filter, search
        )
        return self.conn.execute(
            f"SELECT COUNT(*) FROM photos {where}", params
        ).fetchone()[0]

    def update_thumb_path(self, photo_id: int, thumb_path: str):
        """更新快取縮圖路徑到資料庫（避免重複計算 hash）"""
        self.conn.execute(
            "UPDATE photos SET thumb_path=? WHERE id=?", (thumb_path, photo_id)
        )
        self.conn.commit()

    # ── 查詢 ─────────────────────────────────────────────
    def get_photos(self, nav='all', folder=None, file_type=None,
                   show_dup=False, show_nogps=False, rating_filter='all',
                   search='', sort='date-desc') -> list:
        """完整版查詢（含 exif/tags/faces JOIN），適合詳細資訊面板使用"""
        where, params = self._build_where(
            nav, folder, file_type, show_dup, show_nogps, rating_filter, search
        )
        order = self._sort_clause(sort)
        rows = self.conn.execute(
            f"SELECT * FROM photos {where} ORDER BY {order}", params
        ).fetchall()
        return [self._row_to_photo(r) for r in rows]

    def get_photo(self, photo_id: int) -> Optional[Photo]:
        row = self.conn.execute("SELECT * FROM photos WHERE id=?", (photo_id,)).fetchone()
        return self._row_to_photo(row)

    def count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM photos").fetchone()[0]

    def count_fav(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM photos WHERE is_fav=1").fetchone()[0]

    def count_dup(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM photos WHERE is_dup=1").fetchone()[0]

    def get_all_phashes(self) -> list:
        """回傳所有有 phash 的照片：[(id, phash), ...]"""
        rows = self.conn.execute(
            "SELECT id, phash FROM photos WHERE phash IS NOT NULL AND phash != ''"
        ).fetchall()
        return [(r['id'], r['phash']) for r in rows]

    def set_dup(self, photo_id: int, is_dup: bool):
        self.conn.execute("UPDATE photos SET is_dup=? WHERE id=?",
                          (1 if is_dup else 0, photo_id))
        self.conn.commit()

    def find_and_mark_duplicates(self, threshold: int = 10) -> int:
        """
        掃描現有照片庫，用 dHash Hamming distance 找視覺重複。
        threshold=10 表示 64 位元中最多允許 10 個位元不同。
        回傳：標記為重複的照片總數。
        """
        # 先清除舊的 is_dup 標記，再重新計算
        self.conn.execute("UPDATE photos SET is_dup=0")
        self.conn.commit()

        rows = self.get_all_phashes()
        if not rows:
            return 0

        dup_ids = set()
        for i, (id_a, hash_a) in enumerate(rows):
            if not hash_a:
                continue
            try:
                int_a = int(hash_a, 16)
            except ValueError:
                continue
            for id_b, hash_b in rows[i + 1:]:
                if not hash_b:
                    continue
                try:
                    dist = bin(int_a ^ int(hash_b, 16)).count('1')
                except ValueError:
                    continue
                if dist <= threshold:
                    dup_ids.add(id_a)
                    dup_ids.add(id_b)

        if dup_ids:
            self.conn.executemany("UPDATE photos SET is_dup=1 WHERE id=?",
                                  [(pid,) for pid in dup_ids])
            self.conn.commit()
        return len(dup_ids)

    def count_rated5(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM photos WHERE rating=5").fetchone()[0]

    # ── 更新 ─────────────────────────────────────────────
    def set_rating(self, photo_id: int, rating: int):
        self.conn.execute("UPDATE photos SET rating=? WHERE id=?", (rating, photo_id))
        self.conn.commit()

    def set_fav(self, photo_id: int, is_fav: bool):
        self.conn.execute("UPDATE photos SET is_fav=? WHERE id=?", (1 if is_fav else 0, photo_id))
        self.conn.commit()

    def set_fav_batch(self, photo_ids: list, is_fav: bool):
        val = 1 if is_fav else 0
        self.conn.executemany("UPDATE photos SET is_fav=? WHERE id=?",
                              [(val, pid) for pid in photo_ids])
        self.conn.commit()

    def set_rating_batch(self, photo_ids: list, rating: int):
        self.conn.executemany("UPDATE photos SET rating=? WHERE id=?",
                              [(rating, pid) for pid in photo_ids])
        self.conn.commit()

    def add_tags_batch(self, photo_ids: list, new_tags: list):
        rows = [(pid, tag) for pid in photo_ids for tag in new_tags]
        self.conn.executemany("INSERT OR IGNORE INTO tags VALUES (?,?)", rows)
        self.conn.commit()

    def delete_photo(self, photo_id: int):
        self.conn.execute("DELETE FROM photos WHERE id=?", (photo_id,))
        self.conn.commit()

    def delete_photos(self, photo_ids: list):
        self.conn.executemany("DELETE FROM photos WHERE id=?", [(pid,) for pid in photo_ids])
        self.conn.commit()

    def get_folder_photo_ids(self, folder: str) -> list:
        """回傳指定資料夾下所有照片的 ID 清單"""
        rows = self.conn.execute(
            "SELECT id FROM photos WHERE folder=?", (folder,)
        ).fetchall()
        return [r['id'] for r in rows]

    def delete_folder(self, folder: str):
        """從資料庫中刪除指定資料夾的所有照片（不刪除磁碟檔案）"""
        self.conn.execute("DELETE FROM photos WHERE folder=?", (folder,))
        self.conn.commit()

    def rename_folder(self, old_name: str, new_name: str):
        """將資料庫中所有 folder=old_name 的照片改為 new_name"""
        self.conn.execute(
            "UPDATE photos SET folder=? WHERE folder=?", (new_name, old_name)
        )
        self.conn.commit()

    # ── 新增照片 ─────────────────────────────────────────
    def insert_photo(self, p: Photo) -> int:
        cur = self.conn.execute("""
            INSERT OR REPLACE INTO photos
            (name, path, folder, file_type, category, size_text, size_bytes,
             date_taken, time_taken, width, height, gps, location,
             is_dup, rating, is_fav, thumb_path, phash)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (p.name, p.path, p.folder, p.file_type, p.category,
              p.size_text, p.size_bytes, p.date_taken, p.time_taken,
              p.width, p.height, p.gps, p.location,
              1 if p.is_dup else 0, p.rating, 1 if p.is_fav else 0,
              p.thumb_path, p.phash))
        pid = cur.lastrowid

        self.conn.execute("INSERT OR REPLACE INTO exif VALUES (?,?,?,?,?,?,?)",
                          (pid, p.camera, p.lens, p.iso, p.shutter, p.aperture, p.focal))

        self.conn.executemany("INSERT OR IGNORE INTO tags VALUES (?,?)",
                              [(pid, t) for t in p.tags])
        self.conn.executemany("INSERT OR IGNORE INTO ai_tags VALUES (?,?)",
                              [(pid, t) for t in p.ai_tags])
        self.conn.executemany("INSERT OR IGNORE INTO faces VALUES (?,?)",
                              [(pid, f) for f in p.faces])
        self.conn.commit()
        return pid

    def update_photo_ai(self, photo_id: int, category: str, tags: list, face_encodings: list):
        self.conn.execute("UPDATE photos SET category=? WHERE id=?", (category, photo_id))
        
        self.conn.execute("DELETE FROM ai_tags WHERE photo_id=?", (photo_id,))
        self.conn.executemany("INSERT OR IGNORE INTO ai_tags VALUES (?,?)",
                              [(photo_id, t) for t in tags])
        
        self.conn.execute("DELETE FROM faces WHERE photo_id=?", (photo_id,))
        
        import json
        import math
        
        # 抓出現存所有的臉部向量
        known_faces = {}
        rows = self.conn.execute("SELECT name, embedding FROM faces WHERE embedding IS NOT NULL").fetchall()
        for r in rows:
            name = r['name']
            try:
                emb = json.loads(r['embedding'])
                if name not in known_faces:
                    known_faces[name] = []
                known_faces[name].append(emb)
            except:
                pass
                
        def euclidean_distance(v1, v2):
            return math.sqrt(sum((a - b) ** 2 for a, b in zip(v1, v2)))

        for encoding in face_encodings:
            best_name = None
            best_dist = 0.52 # face_recognition 閥值，低於0.52代表很可能是同一個人
            
            for known_name, known_encs in known_faces.items():
                for known_enc in known_encs:
                    dist = euclidean_distance(encoding, known_enc)
                    if dist < best_dist:
                        best_dist = dist
                        best_name = known_name
            
            if not best_name:
                # 建立新的人物編號
                cursor = self.conn.execute("SELECT name FROM faces WHERE name LIKE '未命名人物 %'")
                nums = []
                for row in cursor.fetchall():
                    try:
                        n = int(row['name'].split(' ')[-1])
                        nums.append(n)
                    except:
                        pass
                next_num = max(nums) + 1 if nums else 1
                best_name = f"未命名人物 {next_num}"
                
            # 將這個新臉孔也加入本次比對池
            if best_name not in known_faces:
                known_faces[best_name] = []
            known_faces[best_name].append(encoding)
            
            self.conn.execute(
                "INSERT INTO faces (photo_id, name, embedding) VALUES (?, ?, ?)",
                (photo_id, best_name, json.dumps(encoding))
            )
            
        self.conn.commit()

    # ── 統計資料（給儀表板用）────────────────────────────
    def get_monthly_counts(self) -> dict:
        rows = self.conn.execute("""
            SELECT substr(date_taken,1,7) as month, COUNT(*) as cnt
            FROM photos WHERE date_taken != ''
            GROUP BY month ORDER BY month
        """).fetchall()
        return {r['month']: r['cnt'] for r in rows}

    def get_category_counts(self) -> dict:
        rows = self.conn.execute("""
            SELECT category, COUNT(*) as cnt FROM photos
            GROUP BY category
        """).fetchall()
        return {r['category']: r['cnt'] for r in rows}

    def get_camera_counts(self) -> dict:
        rows = self.conn.execute("""
            SELECT camera, COUNT(*) as cnt FROM exif
            WHERE camera != '' GROUP BY camera ORDER BY cnt DESC LIMIT 5
        """).fetchall()
        return {r['camera']: r['cnt'] for r in rows}

    def get_rating_dist(self) -> dict:
        rows = self.conn.execute("""
            SELECT rating, COUNT(*) as cnt FROM photos GROUP BY rating
        """).fetchall()
        return {r['rating']: r['cnt'] for r in rows}

    def get_all_faces(self) -> dict:
        rows = self.conn.execute("""
            SELECT f.name, COUNT(*) as cnt
            FROM faces f GROUP BY f.name ORDER BY cnt DESC
        """).fetchall()
        return {r['name']: r['cnt'] for r in rows}

    def get_locations(self) -> list:
        rows = self.conn.execute("""
            SELECT location, gps, COUNT(*) as cnt
            FROM photos WHERE gps IS NOT NULL
            GROUP BY location ORDER BY cnt DESC
        """).fetchall()
        return [dict(r) for r in rows]

    def get_folders(self) -> list:
        rows = self.conn.execute("""
            SELECT folder, COUNT(*) as cnt FROM photos
            GROUP BY folder ORDER BY cnt DESC
        """).fetchall()
        return [dict(r) for r in rows]

    # ── 智慧相簿條件 ─────────────────────────────────────
    def get_smart_album_count(self, sql_condition: str) -> int:
        try:
            return self.conn.execute(
                f"SELECT COUNT(*) FROM photos WHERE {sql_condition}"
            ).fetchone()[0]
        except:
            return 0

    # ── 匯出 CSV ─────────────────────────────────────────
    def export_csv(self, path: str, photo_ids: list = None):
        import csv
        photos = self.get_photos() if not photo_ids else [self.get_photo(pid) for pid in photo_ids]
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f)
            w.writerow(['檔名','路徑','日期','時間','相機','鏡頭','ISO',
                        '快門','光圈','焦距','評分','珍藏','GPS','地點','標籤'])
            for p in photos:
                w.writerow([p.name, p.path, p.date_taken, p.time_taken,
                            p.camera, p.lens, p.iso, p.shutter, p.aperture,
                            p.focal, p.rating, '是' if p.is_fav else '否',
                            p.gps or '', p.location, ', '.join(p.tags)])

    # ── 種子資料（示範用）───────────────────────────────
    def _seed_if_empty(self):
        if self.count() > 0:
            return

        seeds = [
            Photo(name='DSC_0421.CR3', path='/Photos/raw/DSC_0421.CR3',
                  folder='raw', file_type='raw', category='people',
                  size_text='24.3 MB', size_bytes=25481932,
                  date_taken='2024-12-15', time_taken='14:32:07',
                  width=6000, height=4000,
                  gps='25.0478, 121.5319', location='台北市信義區',
                  camera='Canon EOS R5', lens='RF 50mm f/1.2L',
                  iso='ISO 400', shutter='1/250s', aperture='f/2.0', focal='50mm',
                  rating=5, is_fav=True, is_dup=False,
                  tags=['家庭','2024'], ai_tags=['人物','家庭','室外'], faces=['小明','小花']),

            Photo(name='IMG_8812.JPEG', path='/Photos/dcim/IMG_8812.JPEG',
                  folder='dcim', file_type='jpg', category='food',
                  size_text='5.1 MB', size_bytes=5349000,
                  date_taken='2024-12-10', time_taken='19:45:22',
                  width=4032, height=3024,
                  gps='25.0339, 121.5645', location='台北市大安區',
                  camera='iPhone 15 Pro', lens='主鏡頭',
                  iso='ISO 100', shutter='1/60s', aperture='f/1.8', focal='24mm',
                  rating=3, is_fav=False, is_dup=False,
                  tags=['美食','2024'], ai_tags=['食物','日本料理','室內'], faces=[]),

            Photo(name='猫咪_0089.JPG', path='/Photos/dcim/猫咪_0089.JPG',
                  folder='dcim', file_type='jpg', category='pets',
                  size_text='3.8 MB', size_bytes=3984000,
                  date_taken='2024-11-28', time_taken='10:12:55',
                  width=7952, height=5304,
                  gps=None, location='無 GPS 資訊',
                  camera='Sony A7IV', lens='FE 85mm f/1.4',
                  iso='ISO 800', shutter='1/500s', aperture='f/2.8', focal='85mm',
                  rating=4, is_fav=True, is_dup=False,
                  tags=['寵物','橘貓'], ai_tags=['貓咪','寵物','室內'], faces=[]),

            Photo(name='DUPE_0421.JPG', path='/Photos/dcim/DUPE_0421.JPG',
                  folder='dcim', file_type='jpg', category='people',
                  size_text='4.9 MB', size_bytes=5138000,
                  date_taken='2024-12-15', time_taken='14:32:08',
                  width=6000, height=4000,
                  gps='25.0478, 121.5319', location='台北市信義區',
                  camera='Canon EOS R5', lens='RF 50mm f/1.2L',
                  iso='ISO 400', shutter='1/250s', aperture='f/2.0', focal='50mm',
                  rating=0, is_fav=False, is_dup=True,
                  tags=['家庭'], ai_tags=['人物','家庭','室外'], faces=['小明','小花']),

            Photo(name='mountain_trail.CR3', path='/Photos/raw/mountain_trail.CR3',
                  folder='raw', file_type='raw', category='places',
                  size_text='31.2 MB', size_bytes=32724000,
                  date_taken='2024-10-03', time_taken='08:15:30',
                  width=6000, height=4000,
                  gps='24.1477, 121.2969', location='花蓮縣秀林鄉合歡山',
                  camera='Canon EOS R5', lens='RF 16-35mm f/2.8L',
                  iso='ISO 100', shutter='1/500s', aperture='f/8.0', focal='16mm',
                  rating=5, is_fav=True, is_dup=False,
                  tags=['旅遊','合歡山','2024'], ai_tags=['山景','自然','晨光'], faces=[]),

            Photo(name='街拍_街頭藝人.JPG', path='/Photos/travel/街拍_街頭藝人.JPG',
                  folder='travel', file_type='jpg', category='people',
                  size_text='6.7 MB', size_bytes=7025000,
                  date_taken='2024-09-20', time_taken='20:33:11',
                  width=8240, height=5504,
                  gps='25.0479, 121.5159', location='台北市中正區西門町',
                  camera='Fujifilm X-T5', lens='XF 35mm f/1.4',
                  iso='ISO 3200', shutter='1/80s', aperture='f/1.4', focal='35mm',
                  rating=4, is_fav=False, is_dup=False,
                  tags=['街拍','西門町'], ai_tags=['人物','街頭','夜景','音樂'], faces=[]),

            Photo(name='家族聚餐.HEIC', path='/Photos/dcim/家族聚餐.HEIC',
                  folder='dcim', file_type='heic', category='people',
                  size_text='4.4 MB', size_bytes=4613000,
                  date_taken='2024-12-25', time_taken='12:00:00',
                  width=4032, height=3024,
                  gps='25.0500, 121.5600', location='台北市松山區',
                  camera='iPhone 15 Pro', lens='超廣角',
                  iso='ISO 250', shutter='1/60s', aperture='f/2.2', focal='13mm',
                  rating=5, is_fav=True, is_dup=False,
                  tags=['家庭','聖誕','2024'], ai_tags=['人物','群體','聚餐'], faces=['爸爸','媽媽','小明']),

            Photo(name='柴柴散步.JPG', path='/Photos/dcim/柴柴散步.JPG',
                  folder='dcim', file_type='jpg', category='pets',
                  size_text='5.5 MB', size_bytes=5767000,
                  date_taken='2024-11-05', time_taken='09:00:22',
                  width=7952, height=5304,
                  gps='25.0880, 121.5290', location='台北市士林區天母公園',
                  camera='Sony A7IV', lens='FE 85mm f/1.4',
                  iso='ISO 200', shutter='1/1000s', aperture='f/2.0', focal='85mm',
                  rating=3, is_fav=True, is_dup=False,
                  tags=['寵物','柴犬'], ai_tags=['狗狗','寵物','戶外'], faces=[]),

            Photo(name='拉麵_一蘭.HEIC', path='/Photos/travel/拉麵_一蘭.HEIC',
                  folder='travel', file_type='heic', category='food',
                  size_text='3.2 MB', size_bytes=3355000,
                  date_taken='2024-08-15', time_taken='13:25:40',
                  width=4032, height=3024,
                  gps='35.6986, 139.7697', location='日本東京澀谷区',
                  camera='iPhone 15 Pro', lens='主鏡頭',
                  iso='ISO 160', shutter='1/80s', aperture='f/1.8', focal='24mm',
                  rating=4, is_fav=False, is_dup=False,
                  tags=['旅遊','日本','美食'], ai_tags=['食物','拉麵','日本料理'], faces=[]),

            Photo(name='macro_flower.CR3', path='/Photos/raw/macro_flower.CR3',
                  folder='raw', file_type='raw', category='objects',
                  size_text='26.1 MB', size_bytes=27381000,
                  date_taken='2024-04-10', time_taken='11:30:00',
                  width=6000, height=4000,
                  gps='25.0769, 121.5685', location='台北市中山區植物園',
                  camera='Canon EOS R5', lens='RF 100mm f/2.8L Macro',
                  iso='ISO 100', shutter='1/200s', aperture='f/4.0', focal='100mm',
                  rating=5, is_fav=False, is_dup=False,
                  tags=['微距','花卉','2024'], ai_tags=['花卉','植物','微距'], faces=[]),
        ]
        for p in seeds:
            self.insert_photo(p)
