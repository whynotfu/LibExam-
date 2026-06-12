"""Insert 15 sample books with placeholder covers into the running DB."""
import os, struct, zlib, hashlib, psycopg2

import os as _os
DB = dict(
    host=_os.environ.get('PG_HOST', '127.0.0.1'),
    port=int(_os.environ.get('PG_PORT', 5432)),
    user=_os.environ.get('PG_USER', 'postgres'),
    password=_os.environ.get('PG_PASSWORD', '1234'),
    dbname=_os.environ.get('PG_DB', 'library'),
)

BOOKS = [
    ("Мастер и Маргарита",      "Михаил Булгаков",     1967, "Художественная литература", 480, ["Роман","Классика"],
     "Роман о визите **дьявола** в Москву 1930-х годов и о трагической любви Мастера и Маргариты."),
    ("1984",                     "Джордж Оруэлл",       1949, "Secker & Warburg",          328, ["Фантастика","Классика"],
     "Антиутопия о тоталитарном государстве, где **Большой Брат** следит за каждым шагом."),
    ("Дюна",                     "Фрэнк Герберт",       1965, "Chilton Books",             412, ["Фантастика"],
     "Эпическая сага о пустынной планете Арракис — единственном источнике ценнейшего вещества во вселенной."),
    ("Преступление и наказание", "Фёдор Достоевский",   1866, "Русский вестник",           608, ["Роман","Классика"],
     "Студент Раскольников убивает старуху-процентщицу и переживает **мучительные нравственные терзания**."),
    ("Война и мир",              "Лев Толстой",         1869, "Русский вестник",          1274, ["Роман","Классика","История"],
     "Грандиозная эпопея о судьбах нескольких дворянских семей на фоне наполеоновских войн."),
    ("Гарри Поттер и философский камень", "Джоан Роулинг", 1997, "Bloomsbury",            309, ["Фэнтези","Приключения"],
     "Одиннадцатилетний мальчик узнаёт, что он **волшебник**, и поступает в школу Хогвартс."),
    ("Властелин колец: Братство кольца", "Дж. Р. Р. Толкин", 1954, "Allen & Unwin",       423, ["Фэнтези","Приключения"],
     "Хоббит Фродо отправляется в опасное путешествие, чтобы уничтожить Кольцо Всевластья."),
    ("Граф Монте-Кристо",        "Александр Дюма",      1844, "Journal des débats",       1276, ["Приключения","Роман","Классика"],
     "История моряка Эдмона Дантеса, несправедливо заключённого в тюрьму и разработавшего **план мести**."),
    ("Автостопом по Галактике",  "Дуглас Адамс",        1979, "Pan Books",                193, ["Фантастика"],
     "Комедийная фантастика о том, как Земля снесена для строительства гиперпространственного шоссе."),
    ("Маленький принц",          "Антуан де Сент-Экзюпери", 1943, "Gallimard",            96,  ["Классика"],
     "Философская сказка о маленьком принце, путешествующем по планетам и познающем мир взрослых."),
    ("Собака Баскервилей",       "Артур Конан Дойл",    1902, "George Newnes",            256, ["Детектив","Классика"],
     "Шерлок Холмс расследует таинственную гибель сэра Чарльза Баскервиля — жертвы семейного проклятия."),
    ("Алхимик",                  "Пауло Коэльо",        1988, "HarperCollins",            208, ["Роман"],
     "Притча об андалузском пастухе Сантьяго, отправившемся на поиски **своей Личной Легенды**."),
    ("Старик и море",            "Эрнест Хемингуэй",    1952, "Scribner",                 127, ["Классика","Роман"],
     "Старый рыбак Сантьяго три дня борется с огромным марлином в Мексиканском заливе."),
    ("Сапиенс: Краткая история человечества", "Юваль Харари", 2011, "Dvir Publishing",    443, ["Научная литература","История"],
     "Обзор всей истории человечества — от каменного века до **эпохи алгоритмов**."),
    ("Три мушкетёра",            "Александр Дюма",      1844, "Baudry",                   623, ["Приключения","Классика"],
     "Молодой гасконец д'Артаньян приезжает в Париж и вступает в **дружбу с тремя королевскими мушкетёрами**."),
]

def make_png(r, g, b):
    def chunk(name, data):
        c = zlib.crc32(name + data) & 0xffffffff
        return struct.pack('>I', len(data)) + name + data + struct.pack('>I', c)
    w = h = 80
    raw = b''.join(b'\x00' + bytes([r, g, b] * w) for _ in range(h))
    img = b'\x89PNG\r\n\x1a\n'
    img += chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
    img += chunk(b'IDAT', zlib.compress(raw))
    img += chunk(b'IEND', b'')
    return img

COVERS_DIR = os.path.join(os.path.dirname(__file__), 'static', 'covers')
os.makedirs(COVERS_DIR, exist_ok=True)

PALETTE = [(79,140,255),(255,99,71),(60,179,113),(255,165,0),(148,103,189),
           (220,20,60),(0,128,128),(255,215,0),(106,90,205),(72,209,204),
           (205,92,92),(143,188,143),(255,127,80),(70,130,180),(188,143,143)]

conn = psycopg2.connect(**DB)
cur  = conn.cursor()

cur.execute("SELECT id, name FROM genres")
genre_map = {name: gid for gid, name in cur.fetchall()}

added = 0
for i, (title, author, year, publisher, pages, genres, desc) in enumerate(BOOKS):
    cur.execute("SELECT id FROM books WHERE title=%s AND author=%s", (title, author))
    if cur.fetchone():
        print(f"  skip (exists): {title}")
        continue

    cur.execute(
        "INSERT INTO books (title,description,year,publisher,author,pages) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",
        (title, desc, year, publisher, author, pages)
    )
    book_id = cur.fetchone()[0]

    for g in genres:
        gid = genre_map.get(g)
        if gid:
            cur.execute("INSERT INTO book_genres (book_id,genre_id) VALUES (%s,%s) ON CONFLICT DO NOTHING", (book_id, gid))

    png = make_png(*PALETTE[i % len(PALETTE)])
    md5 = hashlib.md5(png).hexdigest()
    cur.execute("SELECT id FROM covers WHERE md5_hash=%s", (md5,))
    existing = cur.fetchone()
    if existing:
        cur.execute("UPDATE covers SET book_id=%s WHERE id=%s", (book_id, existing[0]))
    else:
        cur.execute(
            "INSERT INTO covers (filename,mime_type,md5_hash,book_id) VALUES (%s,'image/png',%s,%s) RETURNING id",
            ('tmp', md5, book_id)
        )
        cid = cur.fetchone()[0]
        fname = f"{cid}.png"
        cur.execute("UPDATE covers SET filename=%s WHERE id=%s", (fname, cid))
        with open(os.path.join(COVERS_DIR, fname), 'wb') as f:
            f.write(png)

    print(f"  + {title}")
    added += 1

conn.commit()
cur.close()
conn.close()
print(f"\nDone. Added {added} books.")
