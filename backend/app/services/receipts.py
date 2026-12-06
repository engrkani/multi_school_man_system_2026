from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.finance import Payment
from app.models.school import School


def render_payment_receipt(*, school: School, payment: Payment) -> bytes:
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"Receipt {payment.receipt_number}",
        author=school.name,
        pageCompression=0,
    )
    styles = getSampleStyleSheet()
    heading = ParagraphStyle(
        "ReceiptHeading",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=18,
        spaceAfter=4,
    )
    subtitle = ParagraphStyle(
        "ReceiptSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        spaceAfter=2,
    )
    story: list[object] = [
        Paragraph(escape(school.name), heading),
        Paragraph(
            escape(", ".join(filter(None, [school.address, school.state, school.lga]))),
            subtitle,
        ),
        Spacer(1, 6 * mm),
        Paragraph("PAYMENT RECEIPT", styles["Heading2"]),
        Spacer(1, 3 * mm),
    ]
    student = payment.student_fee.enrollment.student
    rows = [
        ["Receipt number", payment.receipt_number],
        ["Payment reference", payment.reference],
        ["Date", payment.paid_on.strftime("%d %b %Y")],
        ["Student", f"{student.first_name} {student.last_name}"],
        ["Admission number", student.admission_number],
        ["Fee", payment.student_fee.fee_structure.category.name],
        ["Method", payment.method.value.replace("_", " ").title()],
        ["Amount", f"{payment.amount:,.2f}"],
        ["Received by", _received_by(payment)],
    ]
    if payment.notes:
        rows.append(["Notes", payment.notes])
    table = Table(rows, colWidths=[42 * mm, 132 * mm], hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
                ("BACKGROUND", (0, 7), (-1, 7), colors.HexColor("#F1F5F9")),
            ]
        )
    )
    story.extend([table, Spacer(1, 8 * mm)])
    story.append(Paragraph(f"Amount paid: {payment.amount:,.2f}", styles["Heading3"]))
    document.build(story)
    return buffer.getvalue()


def _received_by(payment: Payment) -> str:
    if payment.received_by is None:
        return "________________"
    return f"{payment.received_by.first_name} {payment.received_by.last_name}"
