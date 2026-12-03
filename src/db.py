import json
import os
from datetime import date
from sqlalchemy import (
    Boolean, Column, ForeignKey, Integer, String, Table, Text, create_engine, event
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from src.calc_module import find_negative_columns
from src.input_module import validate_and_prepare_payload
from src.output_module import format_report

Base = declarative_base()
DEFAULT_DB = "sqlite:///data/matrix.db"

calc_tags = Table(
    "calc_tags",
    Base.metadata,
    Column("calc_id", Integer, ForeignKey("calculations.id", ondelete="CASCADE"),
           primary_key=True),
    Column("tag_id", Integer, ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    full_name = Column(String(100), nullable=False)
    settings = relationship("UserSettings", back_populates="user", uselist=False)
    calculations = relationship("Calculation", back_populates="user")


class UserSettings(Base):
    __tablename__ = "user_settings"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    indexing_mode = Column(Integer, default=0, nullable=False)
    default_sort = Column(String(20), default="date_desc", nullable=False)
    only_negative = Column(Boolean, default=False, nullable=False)
    user = relationship("User", back_populates="settings")


class Calculation(Base):
    __tablename__ = "calculations"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(100), nullable=False)
    rows_count = Column(Integer, nullable=False)
    cols_count = Column(Integer, nullable=False)
    matrix_json = Column(Text, nullable=False)
    negative_cols_json = Column(Text, nullable=False)
    negative_count = Column(Integer, default=0, nullable=False)
    calc_date = Column(String(10), nullable=False)
    note = Column(String(200), default="")
    user = relationship("User", back_populates="calculations")
    tags = relationship("Tag", secondary=calc_tags, back_populates="calculations")


class Tag(Base):
    __tablename__ = "tags"
    id = Column(Integer, primary_key=True)
    name = Column(String(40), unique=True, nullable=False)
    calculations = relationship("Calculation", secondary=calc_tags, back_populates="tags")


def get_db_url(db_url=None):
    return db_url or os.environ.get("DATABASE_URL", DEFAULT_DB)


def make_engine(db_url=None):
    url = get_db_url(db_url)
    if url.startswith("sqlite:///") and not url.endswith(":memory:"):
        os.makedirs(os.path.dirname(url.replace("sqlite:///", "", 1)) or ".", exist_ok=True)
    engine = create_engine(url, connect_args={"check_same_thread": False}, future=True)

    @event.listens_for(engine, "connect")
    def _fk(conn, _rec):
        conn.cursor().execute("PRAGMA foreign_keys=ON")

    return engine


def init_db(engine):
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_default_user(s):
    u = s.query(User).filter_by(username="faba").first()
    if u is None:
        u = User(username="faba", full_name="Панков Артём Сергеевич")
        s.add(u)
        s.flush()
        s.add(UserSettings(user_id=u.id))
        s.commit()
    return u


def get_or_create_tags(s, names):
    res = []
    for raw in set(names or []):
        name = str(raw).strip().lower()
        if not name:
            continue
        t = s.query(Tag).filter_by(name=name).first()
        if t is None:
            t = Tag(name=name)
            s.add(t)
            s.flush()
        res.append(t)
    return res


def calc_to_dict(c):
    neg = json.loads(c.negative_cols_json)
    rep = format_report(neg, c.rows_count, c.cols_count)
    return {
        "id": c.id, "title": c.title, "rows_count": c.rows_count, "cols_count": c.cols_count,
        "matrix": json.loads(c.matrix_json), "negative_cols": neg,
        "negative_cols_1based": rep["negative_column_numbers_1based"],
        "negative_count": c.negative_count, "message": rep["message"],
        "calc_date": c.calc_date, "note": c.note or "", "tags": sorted(t.name for t in c.tags),
    }


def add_calculation(s, title, matrix, calc_date=None, tags=None, note=""):
    u = get_default_user(s)
    rows = len(matrix)
    cols = len(matrix[0]) if rows > 0 else 0
    p = validate_and_prepare_payload(rows, cols, matrix)
    neg = find_negative_columns(p["rows_count"], p["cols_count"], p["data_grid"])
    c = Calculation(
        user_id=u.id, title=str(title).strip() or "Расчёт", rows_count=p["rows_count"],
        cols_count=p["cols_count"], matrix_json=json.dumps(p["data_grid"]),
        negative_cols_json=json.dumps(neg), negative_count=len(neg),
        calc_date=calc_date or date.today().isoformat(), note=str(note or ""),
        tags=get_or_create_tags(s, tags),
    )
    s.add(c)
    s.commit()
    s.refresh(c)
    return c


def seed_data(s):
    get_default_user(s)
    if s.query(Calculation).count() > 0:
        return 0
    samples = [
        ("Матрица ЛР1 (3x3)", [[-1, 2, 2], [-1, 2, 2], [-1, 2, 2]],
         "2026-12-01", ["лаба", "тест"], "Пример из ТЗ"),
        ("Матрица 3x4", [[-2.5, 1, -0.1, 4], [-3, -5, -8.2, 0], [-0.4, 2.2, -1.9, -3.3]],
         "2026-12-01", ["лаба"], "Два отрицательных столбца"),
        ("Граничный случай с нулём", [[-0.0001, 0.0, 0.0001], [-1.5, -2.5, -3.5]],
         "2026-12-02", ["граничный", "тест"], "Проверка < 0"),
        ("Без отрицательных", [[-1.0, 2.0], [0.0, -5.0]],
         "2026-11-30", ["граничный"], "Ноль исключает столбец"),
        ("Полностью отрицательная 2x2", [[-4.2, -0.5], [-1.8, -9.9]],
         "2026-12-02", ["учебная"], "Оба столбца отрицательные"),
    ]
    for title, mat, dt, tags, note in samples:
        add_calculation(s, title, mat, dt, tags, note)
    return len(samples)
