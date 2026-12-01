import os
from datetime import datetime
from flask import Blueprint, send_file, jsonify, current_app

from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch

from app.models.models import Recommendation
from app.ml.subsidy import compute_realistic_financials

report_bp = Blueprint("report", __name__, url_prefix="/api/report")

SHADING_LABELS = {0: "Full Sun", 1: "Partial Shade", 2: "Heavy Shade", None: "Not assessed"}


def _build_pdf(rec: Recommendation, output_path: str):
    doc = SimpleDocTemplate(output_path, pagesize=letter, topMargin=0.75 * inch, bottomMargin=0.75 * inch)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleCustom", parent=styles["Title"], fontSize=20, spaceAfter=6)
    subtitle_style = ParagraphStyle("Subtitle", parent=styles["Normal"], textColor=colors.grey, spaceAfter=20)
    heading_style = styles["Heading2"]

    story = []

    story.append(Paragraph("Solar Installation Recommendation Report", title_style))
    story.append(Paragraph(
        f"Generated {datetime.utcnow().strftime('%d %b %Y, %H:%M UTC')} &nbsp;|&nbsp; Report ID: REC-{rec.id:05d}",
        subtitle_style,
    ))

    # Site details
    story.append(Paragraph("Site Details", heading_style))
    site_rows = [
        ["Location", rec.location_text or "N/A"],
        ["Coordinates", f"{rec.latitude:.4f}, {rec.longitude:.4f}" if rec.latitude else "N/A"],
        ["Monthly Consumption", f"{rec.monthly_consumption_kwh:.0f} kWh"],
        ["Roof Area", f"{rec.roof_area_m2:.0f} m2"],
        ["Budget", f"{rec.budget:,.0f}"],
        ["Roof Shading", SHADING_LABELS.get(rec.shading_class, "Not assessed")],
    ]
    site_table = Table(site_rows, colWidths=[2.2 * inch, 3.8 * inch])
    site_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.lightgrey),
    ]))
    story.append(site_table)
    story.append(Spacer(1, 24))

    # Recommended system
    story.append(Paragraph("Recommended System", heading_style))
    rec_rows = [
        ["Panel Type", rec.panel_type or "N/A"],
        ["Recommended Capacity", f"{rec.recommended_capacity_kw:.2f} kW" if rec.recommended_capacity_kw else "N/A"],
        ["Predicted Annual Output", f"{rec.predicted_output_kwh:,.0f} kWh/year" if rec.predicted_output_kwh else "N/A"],
        ["Estimated ROI", f"{rec.roi_years:.1f} years" if rec.roi_years else "N/A"],
    ]
    rec_table = Table(rec_rows, colWidths=[2.2 * inch, 3.8 * inch])
    rec_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f5f9f5")),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.lightgrey),
        ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#4a7c4a")),
    ]))
    story.append(rec_table)
    story.append(Spacer(1, 16))

    # Subsidy and realistic cost (PM Surya Ghar)
    if rec.recommended_capacity_kw and rec.panel_type:
        subsidy = compute_realistic_financials(
            capacity_kw=rec.recommended_capacity_kw,
            panel_type=rec.panel_type,
            predicted_output_kwh=rec.predicted_output_kwh or 0,
        )
        story.append(Paragraph("Government Subsidy &amp; Realistic Cost Estimate (India)", heading_style))
        subsidy_rows = [
            ["Estimated Installed Cost", f"Rs {subsidy['estimated_cost_inr']:,.0f}"],
            ["PM Surya Ghar Subsidy", f"Rs {subsidy['subsidy_inr']:,.0f}"],
            ["Net Cost After Subsidy", f"Rs {subsidy['net_cost_inr']:,.0f}"],
            ["Assumed Grid Tariff", f"Rs {subsidy['assumed_tariff_per_kwh_inr']:.1f} / kWh"],
            ["Estimated Annual Savings", f"Rs {subsidy['annual_savings_inr']:,.0f}"],
            ["Realistic Payback (After Subsidy)", f"{subsidy['payback_years_after_subsidy']} years" if subsidy['payback_years_after_subsidy'] else "N/A"],
        ]
        subsidy_table = Table(subsidy_rows, colWidths=[2.6 * inch, 3.4 * inch])
        subsidy_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fff8ee")),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.lightgrey),
            ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#e8722c")),
        ]))
        story.append(subsidy_table)
        story.append(Paragraph(
            f"Based on {subsidy['subsidy_scheme']}. {subsidy['note']} Tariff rates vary by state/DISCOM; "
            "this is an illustrative estimate, not a final quote.",
            ParagraphStyle("SubsidyNote", parent=styles["Normal"], fontSize=7.5, textColor=colors.grey, spaceBefore=4, spaceAfter=12),
        ))

    story.append(Paragraph(
        "This report is generated by an automated recommendation system based on "
        "modeled solar irradiance, historical consumption patterns, and site "
        "characteristics. Actual installation costs and output may vary; consult "
        "a certified installer for a final quote.",
        ParagraphStyle("Disclaimer", parent=styles["Normal"], fontSize=8, textColor=colors.grey, spaceBefore=20),
    ))

    doc.build(story)


@report_bp.route("/<int:recommendation_id>", methods=["GET"])
def get_report(recommendation_id):
    rec = Recommendation.query.get(recommendation_id)
    if not rec:
        return jsonify({"error": "Recommendation not found"}), 404

    filename = f"solar_report_{recommendation_id}.pdf"
    output_path = os.path.join(current_app.config["REPORTS_FOLDER"], filename)

    try:
        _build_pdf(rec, output_path)
    except Exception as e:
        return jsonify({"error": f"PDF generation failed: {e}"}), 500

    return send_file(output_path, as_attachment=True, download_name=filename, mimetype="application/pdf")
