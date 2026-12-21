"""Regenerate the two training submissions with python -m insurance.sample_proposals."""
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas

OUT = Path(__file__).parent / "samples"


def make(peril):
    flood = peril == "Flood"
    name = "Tideglass Pump Supply LLC" if flood else "Juniper Vale Instruments LLC"
    ref = "TG-4427" if flood else "JV-1817"
    OUT.mkdir(exist_ok=True)
    pdf = Canvas(str(OUT / f"{peril}-proposal.pdf"), pagesize=(612, 792), invariant=True)
    pdf.setTitle(f"{name} | Commercial property submission")
    navy, teal = "#122D43", "#006E68"

    def rect(x, y, w, h, color):
        pdf.setFillColor(HexColor(color))
        pdf.rect(x, y, w, h, fill=1, stroke=0)

    def line(y, value, size=11, color=navy, bold=False, x=44):
        pdf.setFillColor(HexColor(color))
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        assert pdf.stringWidth(value, pdf._fontname, size) < 580 - x, value
        pdf.drawString(x, y, value)

    def header(title, page):
        rect(0, 662, 612, 130, navy)
        rect(0, 658, 612, 4, teal)
        line(756, "NORTHLOOM  /  COMMERCIAL RISK ADVISORS", 10, "#7FE4CD", True)
        line(756, f"{ref}   /   09 DEC 2026", 10, "#FFFFFF", x=438)
        line(713, title, 25, "#FFFFFF", True)
        line(685, f"{name}    /    {peril}    /    New business", 12, "#FFFFFF")
        rect(44, 53, 524, 1, "#AECAC9")
        line(32, "TRAINING EXAMPLE    /    Invented submission. No coverage is bound.", 9, teal)
        line(32, f"0{page}   /   02", 9, navy, True, 522)

    def section(y, title, rows):
        line(y, title, 12, teal, True)
        for index, row in enumerate(rows):
            y -= 24
            if index % 2 == 0:
                rect(44, y-7, 524, 23, "#EEF5F5")
            line(y, row, 10.5, x=54)
        return y - 38

    header("Commercial property proposal", 1)
    y = section(623, "01    Applicant and premises", [
        f"Applicant: {name}",
        "Policy term: 01 Jan 2027 to 01 Jan 2028",
        "Locations: 1",
        "Site: 48 Lockbeam Way, Tideglass Landing, NJ" if flood else "Site: 81 Kestrel Spur, Juniper Vale, CA",
        "Occupancy: Wholesale pump storage and dispatch" if flood else "Occupancy: Optical instrument assembly",
        "Construction: Masonry, 1998, 22,000 sq ft, wet sprinklers" if flood else
        "Construction: Steel frame, 2016, 9,500 sq ft, wet sprinklers",
    ])
    y = section(y, "02    Statement of values   /   USD at replacement cost", [
        "Building: $3,200,000" if flood else "Building: $1,200,000",
        "Contents: $800,000" if flood else "Contents: $600,000",
        "Business income: $450,000" if flood else "Business income: $300,000",
        "Valuation date: 01 Dec 2026   /   Income reported separately for 12 months",
    ])
    y = section(y, "03    Requested coverage   /   USD", [
        f"Peril: {peril}",
        "Requested deductible: $50,000",
        "Requested sublimit: $1,000,000" if flood else "Requested sublimit: $1,500,000",
        "Limit basis: Annual aggregate" if flood else "Limit basis: Per occurrence",
        "Business income waiting period: 48 hours",
    ])
    line(y, "Broker request", 11, teal, True)
    line(y-19, "Please quote the terms above and identify any outstanding conditions before inception.", 10)
    pdf.showPage()
    header("Risk and loss declaration", 2)
    y = section(623, "04    Site assessment   /   Inspection dated 02 Dec 2026", [
        "Hazard tier: Elevated" if flood else "Hazard tier: Standard",
        "Tier verified: Yes",
        "Inspection reference: " + ref + "-R1   /   Risk engineering desk",
    ])
    y = section(y, "05    Risk controls and evidence", [
        "Current elevation certificate: Yes",
        "Site drainage plan: No",
        "Flood barriers: Yes",
        "Tested sump pump with backup power: No",
        "Inspection note: Dock barriers fitted. Generator connection awaits a load test.",
    ] if flood else [
        "Defensible space photographs: Yes",
        "Vegetation clearance inspection: Yes",
        "Ember-resistant vents: Yes",
        "Noncombustible roof: Yes",
        "Roof replacement year: 2024",
        "Inspection note: Metal roof and screened vents confirmed during the site visit.",
    ])
    y = section(y, "06    Five-year loss declaration   /   Valued 08 Dec 2026", [
        "Current five-year loss runs: Yes",
        "Prior catastrophe loss: Yes" if flood else "Prior catastrophe loss: No",
        "Loss period: 09 Dec 2021 to 08 Dec 2026",
        "Loss detail: 18 Sep 2024, flood damage to stock, $84,000 paid, closed." if flood else
        "Loss detail: No paid or outstanding claims reported during the period.",
    ])
    line(y, "Applicant declaration", 11, teal, True)
    line(y-18, "The information reflects our records at submission. Supporting files are held by the broker.", 10)
    line(y-40, "Submitted by the applicant's operations director    /    09 Dec 2026", 10)
    pdf.save()


if __name__ == "__main__":
    for hazard in ("Flood", "Wildfire"):
        make(hazard)
