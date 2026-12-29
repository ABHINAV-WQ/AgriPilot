"""PDF Report Generation Service using ReportLab and Matplotlib (Module 12)."""

from __future__ import annotations

import json
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _create_soil_chart(soil_test: Dict[str, Any], out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(5.6, 2.6), dpi=140)
    labels = ["N (kg/ha)", "P (kg/ha)", "K (kg/ha)", "pH x10", "OC x100"]
    vals = [
        float(soil_test["nitrogen"]),
        float(soil_test["phosphorus"]),
        float(soil_test["potassium"]),
        float(soil_test["ph"]) * 10.0,
        float(soil_test["organic_carbon"]) * 100.0,
    ]
    bar_colors = ["#2E7D32", "#43A047", "#0288D1", "#FBC02D", "#EF6C00"]
    bars = ax.bar(labels, vals, color=bar_colors)
    ax.set_title("Soil Test Nutrient & Reaction Profile", fontsize=10, fontweight="bold", color="#1B5E20")
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    for b in bars:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h + 3, f"{h:.1f}", ha="center", va="bottom", fontsize=8)
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def _create_fertilizer_chart(fert_rec: Dict[str, Any], out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(5.6, 2.5), dpi=140)
    labels = ["DAP (kg/ha)", "Urea (kg/ha)", "MOP (kg/ha)"]
    vals = [
        float(fert_rec["dap_kg_ha"]),
        float(fert_rec["urea_kg_ha"]),
        float(fert_rec["mop_kg_ha"]),
    ]
    bars = ax.bar(labels, vals, color=["#EF6C00", "#0288D1", "#C62828"])
    ax.set_title("Calculated Fertilizer Dose per Hectare", fontsize=10, fontweight="bold", color="#1B5E20")
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    for b in bars:
        h = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, h + 2, f"{h:.1f}", ha="center", va="bottom", fontsize=8)
    fig.tight_layout()
    fig.savefig(out_path)
    plt.close(fig)


def generate_farmer_pdf_report(
    out_pdf_path: Path | str,
    farmer: Dict[str, Any],
    land: Optional[Dict[str, Any]],
    soil_test: Optional[Dict[str, Any]],
    soil_analysis: Optional[Dict[str, Any]],
    suitability_top: List[Dict[str, Any]],
    crop_rec: Optional[Dict[str, Any]],
    fert_rec: Optional[Dict[str, Any]],
    disease_risk: Optional[Dict[str, Any]],
    disease_scan: Optional[Dict[str, Any]],
    cultivation_stages: List[Dict[str, Any]],
) -> Path:
    """Build a complete multi-section AgriPilot advisory PDF with embedded charts."""
    out_path = Path(out_pdf_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "AgriTitle", parent=styles["Heading1"],
        fontSize=18, textColor=colors.HexColor("#1B5E20"), spaceAfter=4,
    )
    h2_style = ParagraphStyle(
        "AgriH2", parent=styles["Heading2"],
        fontSize=12, textColor=colors.HexColor("#2E7D32"), spaceBefore=10, spaceAfter=4,
    )
    body_style = ParagraphStyle("AgriBody", parent=styles["Normal"], fontSize=9.2, leading=13)
    warn_style = ParagraphStyle(
        "AgriWarn", parent=styles["Normal"],
        fontSize=9, textColor=colors.HexColor("#B71C1C"), backColor=colors.HexColor("#FFEBEE"),
        borderPadding=6,
    )

    story: List[Any] = []
    story.append(Paragraph("AgriPilot – Intelligent Farming Advisory Report", title_style))
    demo_tag = " [INCLUDES DEMONSTRATION RECORDS]" if farmer.get("is_demo") else ""
    story.append(
        Paragraph(
            f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M')}{demo_tag}",
            body_style,
        )
    )
    story.append(Spacer(1, 8))

    def _styled_table(rows: List[List[str]], col_widths: List[float]) -> Table:
        t = Table(rows, colWidths=col_widths)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2E7D32")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C8E6C9")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F8E9")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ]))
        return t

    # 1. Farmer & Land Details
    story.append(Paragraph("1. Farmer & Land Profile", h2_style))
    fl_rows = [
        ["Field", "Details"],
        ["Farmer ID / Name", f"{farmer['farmer_id']} — {farmer['full_name']}"],
        ["Location", f"{farmer['village']}, {farmer['district']}, {farmer['state']} | Mobile: {farmer['mobile_number']}"],
    ]
    if land:
        fl_rows.append(["Land ID & Area", f"{land['land_id']} — {land['land_area']} {land['area_unit']} ({land['area_hectares']:.3f} ha)"])
        fl_rows.append(["Soil & Irrigation", f"{land['soil_type']} | Irrigated: {'Yes' if land['irrigation_available'] else 'No'} ({land['water_source']}) | Prev Crop: {land.get('previous_crop', '-')}"])
    story.append(_styled_table(fl_rows, [4.2 * cm, 13.0 * cm]))

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)

        # 2. Soil Test & Soil Health Analysis
        if soil_test:
            story.append(Paragraph("2. Soil Test & Health Analysis", h2_style))
            st_rows = [
                ["Parameter", "Measured Value", "Status", "Agronomic Note"],
            ]
            if soil_analysis:
                for f in soil_analysis["findings"]:
                    st_rows.append([
                        f["parameter"],
                        f["value_str"],
                        f["status_color"],
                        f["reason"][:95],
                    ])
            else:
                st_rows.append(["pH / EC", f"{soil_test['ph']} / {soil_test['ec']} dS/m", "-", "Lab entry"])
                st_rows.append(["NPK (kg/ha)", f"N={soil_test['nitrogen']}, P={soil_test['phosphorus']}, K={soil_test['potassium']}", "-", "Lab entry"])
            story.append(_styled_table(st_rows, [3.6 * cm, 3.6 * cm, 2.0 * cm, 8.0 * cm]))
            story.append(Spacer(1, 6))
            soil_png = tmp / "soil_chart.png"
            _create_soil_chart(soil_test, soil_png)
            story.append(RLImage(str(soil_png), width=14.0 * cm, height=6.4 * cm))

        # 3. Land Suitability
        if suitability_top:
            story.append(Paragraph("3. Crop-Specific Land Suitability (Screening)", h2_style))
            su_rows = [["Crop", "Class", "Score", "Key Limiting / Supporting Factors"]]
            for item in suitability_top[:5]:
                su_rows.append([
                    item["name_en"],
                    item["suitability_class"],
                    f"{item['score']:.1f}%",
                    "; ".join(item["reasons"][:2]),
                ])
            story.append(_styled_table(su_rows, [3.5 * cm, 1.8 * cm, 2.0 * cm, 9.9 * cm]))

        # 4. ML Crop Recommendation
        if crop_rec:
            story.append(Paragraph("4. ML Crop Recommendation", h2_style))
            cr_rows = [
                ["Rank", "Crop", "Model Share", "Model Note"],
                ["Top 1", str(crop_rec["top1_crop"]).title(), f"{crop_rec['top1_score']:.1f}%", crop_rec.get("model_type", "")],
                ["Top 2", str(crop_rec.get("top2_crop") or "-").title(), f"{crop_rec.get('top2_score') or 0:.1f}%", "Alternative"],
                ["Top 3", str(crop_rec.get("top3_crop") or "-").title(), f"{crop_rec.get('top3_score') or 0:.1f}%", "Alternative"],
            ]
            story.append(_styled_table(cr_rows, [2.2 * cm, 4.0 * cm, 2.8 * cm, 8.2 * cm]))

        # 5. Precision Fertilizer Recommendation
        if fert_rec:
            story.append(Paragraph("5. Precision Fertilizer Recommendation", h2_style))
            fr_rows = [
                ["Fertilizer Grade", "Dose (kg/ha)", f"Total for {fert_rec['land_area_ha']:.2f} ha (kg)", "Notes"],
                ["DAP (18% N, 46% P2O5)", f"{fert_rec['dap_kg_ha']:.1f}", f"{fert_rec['total_dap_kg']:.1f}", f"Supplies {fert_rec['n_from_dap_kg_ha']:.1f} kg N/ha"],
                ["Urea (46% N)", f"{fert_rec['urea_kg_ha']:.1f}", f"{fert_rec['total_urea_kg']:.1f}", "Computed after deducting DAP-N"],
                ["MOP (60% K2O)", f"{fert_rec['mop_kg_ha']:.1f}", f"{fert_rec['total_mop_kg']:.1f}", "Basal / Split K2O"],
            ]
            story.append(_styled_table(fr_rows, [4.5 * cm, 3.0 * cm, 4.2 * cm, 5.5 * cm]))
            if fert_rec.get("warning_message"):
                story.append(Spacer(1, 4))
                story.append(Paragraph(fert_rec["warning_message"], warn_style))
            story.append(Spacer(1, 6))
            fert_png = tmp / "fert_chart.png"
            _create_fertilizer_chart(fert_rec, fert_png)
            story.append(RLImage(str(fert_png), width=13.5 * cm, height=5.8 * cm))

        # 6. Disease Risk & CNN Leaf Detection
        if disease_risk or disease_scan:
            story.append(Paragraph("6. Disease Risk & Leaf Screening Summary", h2_style))
            dr_rows = [["Check Type", "Crop", "Result", "Confidence / Advisory Note"]]
            if disease_risk:
                dr_rows.append([
                    "Weather Risk ML",
                    disease_risk["crop_key"].title(),
                    f"{disease_risk['risk_level']} Risk",
                    f"{disease_risk['confidence_pct']:.1f}% ({disease_risk['data_source']}) — Screening only",
                ])
            if disease_scan:
                dr_rows.append([
                    "Leaf Image Screening",
                    disease_scan["predicted_crop"],
                    disease_scan["predicted_disease"],
                    f"{disease_scan['confidence_pct']:.1f}% ({disease_scan['model_mode']})",
                ])
            story.append(_styled_table(dr_rows, [3.6 * cm, 3.0 * cm, 4.2 * cm, 6.4 * cm]))

        # 7. Cultivation Guidance Overview
        if cultivation_stages:
            story.append(Paragraph("7. 11-Stage Cultivation Guidance Summary", h2_style))
            cg_rows = [["Stage", "Recommended Activity", "Timing"]]
            for stg in cultivation_stages:
                cg_rows.append([stg["stage_name_en"], stg["activity_en"], stg["timing_en"]])
            story.append(_styled_table(cg_rows, [4.2 * cm, 9.0 * cm, 4.0 * cm]))

        story.append(Spacer(1, 10))
        story.append(
            Paragraph(
                "Disclaimer: AgriPilot provides educational and agronomic decision-support screening. "
                "Always verify soil test interpretations, fertilizer doses, and plant protection chemicals with a local KVK / agronomist.",
                body_style,
            )
        )

        doc = SimpleDocTemplate(str(out_path), pagesize=A4, leftMargin=1.5 * cm, rightMargin=1.5 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm)
        doc.build(story)
    return out_path
