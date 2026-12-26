"""CSV and PDF export of report structures (see builders.py)."""
import csv
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

DEMO_TEXT = "DEMONSTRATION DATA - fictional company; simulated and illustrative figures."


def _safe(v):
    """Helvetica has no rupee sign etc.; replace unsupported characters rather than crash."""
    s = "" if v is None else str(v)
    return s.replace("₹", "INR ").replace("–", "-").replace("—", "-").replace("’", "'").replace("“", '"').replace("”", '"')


def to_csv(report):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([report["title"]])
    w.writerow([report["subtitle"]])
    w.writerow(["Generated", report["generated"]])
    if report["is_demo"]:
        w.writerow([DEMO_TEXT])
    for s in report["sections"]:
        w.writerow([])
        w.writerow([f"[{s['label']}] {s['heading']}"])
        for para in s["paragraphs"]:
            if para:
                w.writerow([para])
        for t in s["tables"]:
            w.writerow(t["headers"])
            for row in t["rows"]:
                w.writerow(row)
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def to_pdf(report):
    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title=_safe(report["title"]), author="EquipSales360 AI")
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=18, textColor=colors.HexColor("#101B2D"), alignment=0)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12, textColor=colors.HexColor("#101B2D"), spaceBefore=10)
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9, leading=12)
    cell = ParagraphStyle("c", parent=body, fontSize=8, leading=10)
    lab = ParagraphStyle("l", parent=body, fontSize=8, textColor=colors.HexColor("#B45F07"))
    story = [Paragraph(escape(_safe(report["title"])), h1), Paragraph(escape(_safe(report["subtitle"])), body),
             Paragraph(f"Generated {report['generated']}", body), Spacer(1, 6)]
    if report["is_demo"]:
        story.append(Paragraph(f"<b>{escape(DEMO_TEXT)}</b>", lab))
    story.append(Paragraph("Content labels: Fact = recorded in the system; Assumption/Estimate = human judgement or calculation from assumptions; "
                           "Simulated = demonstration data; Verified = checked against a source. A person must review this report.", lab))
    for s in report["sections"]:
        story.append(Paragraph(escape(_safe(s["heading"])), h2))
        story.append(Paragraph(f"[{escape(_safe(s['label']))}]", lab))
        for para in s["paragraphs"]:
            if para:
                story.append(Paragraph(escape(_safe(para)), body))
        for t in s["tables"]:
            if not t["rows"]:
                story.append(Paragraph("(no records)", body))
                continue
            data = [[Paragraph(f"<b>{escape(_safe(h))}</b>", cell) for h in t["headers"]]]
            data += [[Paragraph(escape(_safe(v)), cell) for v in row] for row in t["rows"]]
            tbl = Table(data, repeatRows=1, hAlign="LEFT")
            tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C9D2DE")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E9EDF3")),
                                     ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            story += [Spacer(1, 4), tbl]
    doc.build(story)
    return out.getvalue()
