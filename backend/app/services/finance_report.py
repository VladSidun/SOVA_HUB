import csv
from decimal import Decimal
from io import BytesIO, StringIO

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell

from app.services.billing_rules import AMOUNT_KEYS, aggregate

LABELS = {
    "uk": (
        "Школа / простір",
        "Період",
        "Валюта",
        "Учень",
        "Формат",
        "Група",
        "Очікувано",
        "Отримано",
        "Залишок",
        "Надлишок",
        "Статус",
        "Разом",
    ),
    "en": (
        "School / workspace",
        "Period",
        "Currency",
        "Student",
        "Format",
        "Group",
        "Expected",
        "Received",
        "Balance due",
        "Surplus",
        "Status",
        "Total",
    ),
}
STATUS_LABELS = {
    "uk": dict(
        NOT_REQUIRED="Без зобов’язань",
        UNPAID="Не сплачено",
        PARTIAL="Частково",
        PAID="Сплачено",
        ADVANCE="Аванс",
        NO_CHARGES="Поки немає нарахувань",
        MISSING_TARIFF="Тариф не задано",
    ),
    "en": dict(
        NOT_REQUIRED="Not required",
        UNPAID="Unpaid",
        PARTIAL="Partial",
        PAID="Paid",
        ADVANCE="Advance",
        NO_CHARGES="No charges yet",
        MISSING_TARIFF="Tariff missing",
    ),
}
PRESETS = {
    "uk": dict(INDIVIDUAL="Індивідуальний", PAIR="Пара", GROUP="Група"),
    "en": dict(INDIVIDUAL="Individual", PAIR="Pair", GROUP="Group"),
}


def report_rows(workspace, period, rows, locale):
    *headers, total_label = LABELS[locale]
    yield headers
    for row in rows:
        yield [
            workspace,
            period,
            "UAH",
            row["name"],
            PRESETS[locale].get(row["preset"], row["format"]),
            row["unit"],
            *(row[key] for key in AMOUNT_KEYS),
            STATUS_LABELS[locale][row["status"]],
        ]
    totals = aggregate(rows)
    yield [
        workspace,
        period,
        "UAH",
        total_label,
        None,
        None,
        *(totals[key] for key in AMOUNT_KEYS),
        None,
    ]


def csv_value(value):
    if isinstance(value, str) and (
        value.startswith(("\t", "\r", "\n"))
        or value.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠"))
    ):
        return "'" + value
    return value


def report_content(workspace, period, rows, locale, kind):
    values = report_rows(workspace, period, rows, locale)
    if kind == "csv":
        output = StringIO(newline="")
        writer = csv.writer(output)
        writer.writerows([csv_value(value) for value in row] for row in values)
        return output.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8"
    output = BytesIO()
    book = Workbook(write_only=True)
    sheet = book.create_sheet("Оплати" if locale == "uk" else "Payments")
    sheet.freeze_panes = "D2"
    for row in values:
        cells = []
        for value in row:
            cell = WriteOnlyCell(sheet, value=value)
            if isinstance(value, str):
                cell.data_type = "s"
            if isinstance(value, Decimal):
                cell.number_format = "#,##0.00"
            cells.append(cell)
        sheet.append(cells)
    book.save(output)
    return (
        output.getvalue(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
