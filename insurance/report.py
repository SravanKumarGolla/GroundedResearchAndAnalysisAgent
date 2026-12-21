"""Print a review snapshot without rerunning retrieval."""
from io import BytesIO
from html import escape

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, PageBreak

from .decisions import money


def report(snapshot, record=None):
    stream = BytesIO()
    row = snapshot["row"]
    doc = SimpleDocTemplate(stream, pagesize=letter, leftMargin=42, rightMargin=42,
                            topMargin=60, bottomMargin=52, title=row["name"]+" | Renewal review")
    story = []
    navy, teal = "#15354D", "#006F70"

    def para(text, size=10, bold=False, color=navy):
        style = ParagraphStyle("review", fontName="Helvetica-Bold" if bold else "Helvetica",
                               fontSize=size, leading=size*1.32, textColor=colors.HexColor(color),
                               spaceAfter=7, keepWithNext=bold)
        story.append(Paragraph(escape(str(text)).replace("\n", "<br/>"), style))

    def frame(canvas, doc):
        canvas.setFillColor(colors.HexColor(navy))
        canvas.rect(0, 750, 612, 42, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 10)
        canvas.drawString(48, 766, "COMMERCIAL PROPERTY    /    RENEWAL REVIEW")
        canvas.drawRightString(564, 766, row["code"])
        canvas.setFillColor(colors.HexColor(teal))
        canvas.setFont("Helvetica", 9)
        canvas.drawString(48, 28, "Training case  /  Internal review only  /  No coverage is bound")
        canvas.drawRightString(564, 28, f"Page {doc.page}")

    para(row["name"], 22, True)
    para(f"{row['peril']}   /   {row['status']}   /   Recommendation: {row['recommendation']}", 12, True, teal)
    table = Table([
        ["Declared property", "Draft deductible", "Selected loss incurred"],
        [money(row[k]) for k in ("tiv", "deductible", "incurred")],
        ["SUB · Building + contents", "POL · Per occurrence", "CLM · Paid + reserve"]
    ], colWidths=[172]*3, rowHeights=[22, 28, 21])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), colors.HexColor("#E6F3F2")),
        ("TEXTCOLOR", (0,0), (-1,-1), colors.HexColor(navy)),
        ("FONTSIZE", (0,0), (-1,-1), 9), ("FONTSIZE", (0,1), (-1,1), 16),
        ("FONTNAME", (0,1), (-1,1), "Helvetica-Bold"),
    ]))
    story.append(table)
    para("Underwriter decision", 13, True, teal)
    if record:
        para(f"{record['choice']}   /   {record['reviewer']}   /   {record['time']}")
        para(record["rationale"])
    else:
        para("Pending review. No decision recorded in this draft.")
    para("Basis for review", 13, True, teal)
    para(f"SUB / POL  |  {money(row['building'])} building + {money(row['contents'])} contents. "
         f"Apply {row['rate']}% with a {money(row['floor'])} minimum. Draft limit {money(row['limit'])}.")
    para(f"CLM  |  Paid {money(row['paid'])}. Reserve {money(row['reserve'])}. {row['loss']}")
    for label, field in [("UW  |  Rationale","rationale"),("ENG  |  Site findings","findings"),
                         ("ENG  |  Follow-up","action"),("POL  |  Special terms","terms")]:
        para(label, 11, True, teal)
        para(row[field])
    story.append(PageBreak())
    para("Question and supporting evidence", 17, True)
    para(snapshot["question"], 12)
    para("Draft response", 12, True, teal)
    para(snapshot["answer"] or "No generated answer. Review the evidence below.")
    for i, item in enumerate(snapshot["evidence"], 1):
        para(f"[{i}] {item['source']}", 10, True, teal)
        para(item["text"].replace("## ", ""))
    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    return stream.getvalue()
