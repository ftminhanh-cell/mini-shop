"""Xuất báo cáo doanh thu ra Excel (.xlsx) có biểu đồ."""
import io



def _header(ws, row, titles):
    from openpyxl.styles import Alignment, Font, PatternFill
    HEAD_FILL = PatternFill("solid", fgColor="2563EB")
    HEAD_FONT = Font(bold=True, color="FFFFFF")
    for col, t in enumerate(titles, 1):
        c = ws.cell(row=row, column=col, value=t)
        c.fill, c.font = HEAD_FILL, HEAD_FONT
        c.alignment = Alignment(horizontal="center")


def build_revenue_workbook(title, labels, revenue, secondary, orders, secondary_label, detail_headers, detail_rows):
    from openpyxl import Workbook  # nạp khi cần: thiếu thư viện chỉ ảnh hưởng tính năng xuất Excel
    from openpyxl.chart import BarChart, Reference
    from openpyxl.styles import Font
    wb = Workbook()
    ws = wb.active
    ws.title = "Doanh thu"
    ws["A1"] = title
    ws["A1"].font = Font(bold=True, size=14)
    _header(ws, 3, ["Kỳ", "Doanh thu (đ)", f"{secondary_label} (đ)", "Số đơn đã giao"])
    for i, label in enumerate(labels):
        r = 4 + i
        ws.cell(row=r, column=1, value=label)
        ws.cell(row=r, column=2, value=revenue[i]).number_format = "#,##0"
        ws.cell(row=r, column=3, value=secondary[i]).number_format = "#,##0"
        ws.cell(row=r, column=4, value=orders[i])
    last = 3 + len(labels)
    tr = last + 1
    ws.cell(row=tr, column=1, value="Tổng cộng").font = Font(bold=True)
    for col, letter in ((2, "B"), (3, "C"), (4, "D")):
        c = ws.cell(row=tr, column=col, value=f"=SUM({letter}4:{letter}{last})")
        c.font = Font(bold=True)
        if col < 4:
            c.number_format = "#,##0"
    for letter, width in zip("ABCD", (14, 20, 22, 18)):
        ws.column_dimensions[letter].width = width
    if labels:
        chart = BarChart()
        chart.title, chart.height, chart.width = "Doanh thu theo kỳ", 8, 18
        chart.add_data(Reference(ws, min_col=2, min_row=3, max_row=last), titles_from_data=True)
        chart.set_categories(Reference(ws, min_col=1, min_row=4, max_row=last))
        ws.add_chart(chart, "F3")

    ws2 = wb.create_sheet("Chi tiết đơn")
    _header(ws2, 1, detail_headers)
    for r, row in enumerate(detail_rows, 2):
        for c, val in enumerate(row, 1):
            cell = ws2.cell(row=r, column=c, value=val)
            if isinstance(val, (int, float)) and c > 2:
                cell.number_format = "#,##0"
    for i in range(1, len(detail_headers) + 1):
        ws2.column_dimensions[chr(64 + i)].width = 20
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf
