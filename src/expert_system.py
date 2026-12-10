"""Экспертная система для календарных задач MatrixNegativeColumns."""

import calendar
import re
import sqlite3
from datetime import datetime
from pathlib import Path


DB_PATH = Path(__file__).resolve().parents[1] / "data" / "matrix.db"


def recognize_date(text, applied_rules):
    # Р1–Р3: формат становится фактом для дальнейшего вывода.
    formats = (
        (r"[0-9]{4}-[0-9]{2}-[0-9]{2}", "%Y-%m-%d", "ГГГГ-ММ-ДД", 1),
        (r"[0-9]{2}\.[0-9]{2}\.[0-9]{4}", "%d.%m.%Y", "ДД.ММ.ГГГГ", 2),
    )
    for pattern, parser, label, rule in formats:
        if re.fullmatch(pattern, text):
            try:
                value = datetime.strptime(text, parser).date()
            except ValueError:
                break
            applied_rules.append(f"Р{rule}: дата {text} записана в формате {label}.")
            return value
    applied_rules.append(f"Р3: {text!r} не является допустимой датой.")
    return None


def run_expert_system(first, second=""):
    applied_rules = []
    left = recognize_date(first, applied_rules)
    right = recognize_date(second, applied_rules) if second else None

    # Р4–Р7: по распознанным датам выбирается календарная задача.
    if left is None or (second and right is None):
        result = "Введите действительную дату: ГГГГ-ММ-ДД или ДД.ММ.ГГГГ."
    elif right is not None:
        days = abs((right - left).days)
        if days == 0:
            applied_rules.append("Р4: две даты совпадают.")
            result = "Проверка совпадения: даты совпадают. Разность: 0 дн."
        else:
            applied_rules.append("Р5: введены две разные даты.")
            result = f"Вычисление разности дат: {days} дн."
    elif calendar.isleap(left.year):
        applied_rules.append("Р6: дана одна дата, её год високосный.")
        result = f"Проверка високосности: {left.year} год високосный."
    else:
        applied_rules.append("Р7: дана одна дата, её год невисокосный.")
        result = f"Проверка високосности: {left.year} год невисокосный."
    return result, applied_rules


def read_calculation_dates(first_id, second_id):
    # Из ЛР №5 читается calc_date исходных записей по их идентификаторам.
    with sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True) as db:
        dates = []
        for record_id in (first_id, second_id):
            if record_id:
                row = db.execute(
                    "SELECT calc_date FROM calculations WHERE id = ?", (int(record_id),)
                ).fetchone()
                if row is None:
                    raise ValueError(f"Расчёт №{record_id} не найден.")
                dates.append(row[0])
    return dates[0], dates[1] if second_id else ""


def main():
    print("Экспертная система — работа с датами")
    mode = input("Источник (1 — ввод дат, 2 — расчёты из ЛР №5): ").strip()
    if mode == "1":
        first = input("Первая дата: ").strip()
        second = input("Вторая дата (Enter для пропуска): ").strip()
    elif mode == "2":
        first_id = input("Номер первого расчёта: ").strip()
        second_id = input("Номер второго расчёта (Enter для пропуска): ").strip()
        if not first_id.isdecimal() or (second_id and not second_id.isdecimal()):
            raise ValueError("Номера расчётов должны быть целыми числами.")
        first, second = read_calculation_dates(first_id, second_id)
        print(f"Даты из SQLite: {first}" + (f", {second}" if second else ""))
    else:
        raise ValueError("Выберите источник 1 или 2.")

    result, rules = run_expert_system(first, second)
    print("Рекомендация:", result)
    print("Сработавшие правила:")
    print("\n".join(rules))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, sqlite3.Error) as error:
        print(f"Ошибка: {error}")
        raise SystemExit(1)
