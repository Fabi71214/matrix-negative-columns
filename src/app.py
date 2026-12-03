import json
import os
from flasgger import Swagger
from flask import Flask, jsonify, redirect, render_template, request, url_for
from src.analytics import get_stats
from src.calc_module import find_negative_columns
from src.db import (
    Calculation, Tag, add_calculation, calc_to_dict, get_default_user,
    get_or_create_tags, init_db, make_engine, seed_data,
)
from src.input_module import validate_and_prepare_payload

SWAGGER_SPEC = {
    "swagger": "2.0",
    "info": {"title": "MatrixNegativeColumns API", "version": "1.2.0"},
    "paths": {
        "/api/calculations": {
            "get": {"summary": "Список расчётов", "responses": {"200": {"description": "OK"}}},
            "post": {
                "summary": "Вычислить и сохранить матрицу",
                "parameters": [{"name": "body", "in": "body", "required": True, "schema": {
                    "type": "object",
                    "example": {"title": "Тест", "calc_date": "2026-12-02",
                                "matrix": [[-1, 2], [-3, 4]], "tags": ["тест"]},
                }}],
                "responses": {"201": {"description": "Создано"}, "400": {"description": "Ошибка"}},
            },
        },
        "/api/calculations/{calc_id}": {
            "get": {"summary": "Расчёт по ID", "responses": {"200": {"description": "OK"}}},
            "put": {"summary": "Обновить расчёт", "responses": {"200": {"description": "OK"}}},
            "delete": {"summary": "Удалить расчёт", "responses": {"200": {"description": "OK"}}},
        },
        "/api/settings": {
            "get": {"summary": "Настройки", "responses": {"200": {"description": "OK"}}},
            "put": {"summary": "Обновить настройки", "responses": {"200": {"description": "OK"}}},
        },
        "/api/analytics": {
            "get": {"summary": "Статистика и прогноз", "responses": {"200": {"description": "OK"}}}
        },
    },
}


def _query_calcs(s, calc_date=None, tag=None, search=None, only_neg=False, sort="date_desc"):
    q = s.query(Calculation)
    if calc_date:
        q = q.filter(Calculation.calc_date == calc_date)
    if only_neg:
        q = q.filter(Calculation.negative_count > 0)
    if search:
        q = q.filter(Calculation.title.ilike(f"%{search.strip()}%"))
    if tag:
        q = q.join(Calculation.tags).filter(Tag.name == tag.strip().lower())
    if sort == "date_asc":
        q = q.order_by(Calculation.calc_date.asc(), Calculation.id.asc())
    elif sort == "neg_desc":
        q = q.order_by(Calculation.negative_count.desc(), Calculation.id.desc())
    else:
        q = q.order_by(Calculation.calc_date.desc(), Calculation.id.desc())
    return [calc_to_dict(c) for c in q.all()]


def _parse_matrix(text):
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    return [[float(x) for x in line.split()] for line in lines]


def create_app(db_url=None, seed=True):
    app = Flask(__name__, template_folder=os.path.join(os.path.dirname(__file__), "templates"))
    app.config["JSON_AS_ASCII"] = False
    Swagger(app, template=SWAGGER_SPEC)
    Session = init_db(make_engine(db_url))
    if seed:
        with Session() as s:
            seed_data(s)

    @app.route("/", methods=["GET", "POST"])
    def index():
        error = None
        with Session() as s:
            st = get_default_user(s).settings
            if request.method == "POST":
                try:
                    mat = _parse_matrix(request.form.get("matrix", ""))
                    tags = [t.strip() for t in request.form.get("tags", "").split(",")]
                    add_calculation(
                        s, request.form.get("title", "Расчёт"), mat,
                        request.form.get("calc_date") or None, tags, request.form.get("note", ""),
                    )
                    return redirect(url_for("index"))
                except (ValueError, TypeError) as exc:
                    error = str(exc)
            dt = request.args.get("date", "")
            tg = request.args.get("tag", "")
            q = request.args.get("q", "")
            sort = request.args.get("sort") or st.default_sort
            items = _query_calcs(s, dt or None, tg or None, q or None, st.only_negative, sort)
            all_items = _query_calcs(s)
            return render_template(
                "index.html", items=items, stats=get_stats(all_items), settings=st, error=error,
                dates=sorted({x["calc_date"] for x in all_items}, reverse=True),
                all_tags=[t.name for t in s.query(Tag).order_by(Tag.name).all()],
                selected_date=dt, selected_tag=tg, search=q, sort=sort,
            )

    @app.route("/settings", methods=["POST"])
    def save_settings():
        with Session() as s:
            st = get_default_user(s).settings
            st.indexing_mode = 1 if request.form.get("indexing_mode") == "1" else 0
            st.default_sort = request.form.get("default_sort", "date_desc")
            st.only_negative = "only_negative" in request.form
            s.commit()
        return redirect(url_for("index"))

    @app.route("/delete/<int:calc_id>", methods=["POST"])
    def delete_item(calc_id):
        with Session() as s:
            item = s.get(Calculation, calc_id)
            if item:
                s.delete(item)
                s.commit()
        return redirect(url_for("index"))

    @app.route("/api/calculations", methods=["GET"])
    def api_list():
        with Session() as s:
            items = _query_calcs(
                s, request.args.get("date") or None, request.args.get("tag") or None,
                request.args.get("q") or None, False, request.args.get("sort", "date_desc"),
            )
            return jsonify({"count": len(items), "items": items})

    @app.route("/api/calculations", methods=["POST"])
    def api_create():
        data = request.get_json(silent=True) or {}
        try:
            with Session() as s:
                item = add_calculation(
                    s, data.get("title", "Расчёт"), data["matrix"],
                    data.get("calc_date"), data.get("tags", []), data.get("note", ""),
                )
                return jsonify(calc_to_dict(item)), 201
        except (KeyError, TypeError, ValueError) as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/calculations/<int:calc_id>", methods=["GET"])
    def api_get(calc_id):
        with Session() as s:
            item = s.get(Calculation, calc_id)
            return (jsonify(calc_to_dict(item)), 200) if item else (jsonify({"error": "404"}), 404)

    @app.route("/api/calculations/<int:calc_id>", methods=["PUT"])
    def api_update(calc_id):
        data = request.get_json(silent=True) or {}
        try:
            with Session() as s:
                item = s.get(Calculation, calc_id)
                if not item:
                    return jsonify({"error": "Не найдено"}), 404
                for field in ("title", "calc_date", "note"):
                    if field in data:
                        setattr(item, field, str(data[field]))
                if "tags" in data:
                    item.tags = get_or_create_tags(s, data["tags"])
                if "matrix" in data:
                    mat = data["matrix"]
                    rows = len(mat)
                    cols = len(mat[0]) if rows > 0 else 0
                    p = validate_and_prepare_payload(rows, cols, mat)
                    neg = find_negative_columns(p["rows_count"], p["cols_count"], p["data_grid"])
                    item.rows_count, item.cols_count = p["rows_count"], p["cols_count"]
                    item.matrix_json = json.dumps(p["data_grid"])
                    item.negative_cols_json = json.dumps(neg)
                    item.negative_count = len(neg)
                s.commit()
                s.refresh(item)
                return jsonify(calc_to_dict(item))
        except (TypeError, ValueError) as exc:
            return jsonify({"error": str(exc)}), 400

    @app.route("/api/calculations/<int:calc_id>", methods=["DELETE"])
    def api_delete(calc_id):
        with Session() as s:
            item = s.get(Calculation, calc_id)
            if not item:
                return jsonify({"error": "Не найдено"}), 404
            s.delete(item)
            s.commit()
            return jsonify({"status": "deleted", "id": calc_id})

    @app.route("/api/settings", methods=["GET", "PUT"])
    def api_settings():
        with Session() as s:
            st = get_default_user(s).settings
            if request.method == "PUT":
                data = request.get_json(silent=True) or {}
                if data.get("indexing_mode") in (0, 1):
                    st.indexing_mode = data["indexing_mode"]
                if data.get("default_sort") in ("date_desc", "date_asc", "neg_desc"):
                    st.default_sort = data["default_sort"]
                if "only_negative" in data:
                    st.only_negative = bool(data["only_negative"])
                s.commit()
            return jsonify({
                "indexing_mode": st.indexing_mode,
                "default_sort": st.default_sort,
                "only_negative": st.only_negative,
            })

    @app.route("/api/analytics", methods=["GET"])
    def api_analytics():
        with Session() as s:
            return jsonify(get_stats(_query_calcs(s)))

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=5055, debug=False)
