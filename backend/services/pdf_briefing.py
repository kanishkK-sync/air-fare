"""1-page MoSPI Airfare CPI Monthly Briefing PDF generator using ReportLab."""

import io
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from backend.services.briefing_copilot import build_grounded_context, generate_deterministic_response


def generate_mospi_briefing_pdf(db: Session) -> bytes:
    """Render an executive 1-page MoSPI Airfare CPI briefing PDF from live SQLite metrics."""
    ctx = build_grounded_context(db)
    if not ctx.get("ready"):
        raise ValueError("No CPI index data available to generate PDF briefing")

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title="VayuIndex MoSPI Airfare CPI Monthly Briefing",
        author="VayuIndex (SIH26056 - MOSPI)",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "VayuTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=20,
        textColor=colors.HexColor("#181A1F"),
        spaceAfter=3,
    )
    subtitle_style = ParagraphStyle(
        "VayuSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#555C68"),
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "VayuSection",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#0052B3"),
        spaceBefore=8,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "VayuBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.2,
        leading=13.5,
        textColor=colors.HexColor("#181A1F"),
    )

    story = []

    # 1. Header
    story.append(Paragraph("VayuIndex — MoSPI Airfare CPI Monthly Briefing", title_style))
    story.append(
        Paragraph(
            f"SIH26056 · Ministry of Statistics and Programme Implementation (MoSPI CPI Base-2024 = 100.0) | "
            f"Reference Date: <b>{ctx['index_date']}</b> | Data Source Mode: <b>{ctx['freshness_status']}</b>",
            subtitle_style,
        )
    )

    # 2. Key Metrics Summary Table
    story.append(Paragraph("1. National Airfare CPI & DGCA Benchmark Validation", section_style))
    mom_val = f"{ctx['delta_mom_pct']:+.2f}%" if ctx.get("delta_mom_pct") is not None else "N/A"
    kpi_rows = [
        ["National Airfare CPI", "24h Delta", "7-Day Trend", "MoM Change", "DGCA Pearson r", "DGCA RMSE / Dir."],
        [
            f"{ctx['national_cpi']:.2f}",
            f"{ctx['delta_24h_pct']:+.2f}%",
            f"{ctx['delta_7d_pct']:+.2f}%",
            mom_val,
            f"{ctx['dgca_pearson_r']:.4f}",
            f"{ctx['dgca_rmse']:.2f} / {ctx['dgca_directional_accuracy']:.1f}%",
        ],
    ]
    kpi_table = Table(kpi_rows, colWidths=[30 * mm, 24 * mm, 24 * mm, 24 * mm, 28 * mm, 48 * mm])
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F3F4F6")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#181A1F")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 1), (-1, 1), 9.5),
                ("TEXTCOLOR", (0, 1), (0, 1), colors.HexColor("#0052B3")),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E5EA")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(kpi_table)
    story.append(Spacer(1, 4 * mm))

    # 3. Top 5 Routes by Surge / Volatility
    story.append(Paragraph("2. Top 5 Domestic Corridors by 7-Day Surge & Volatility", section_style))
    route_table_data = [
        ["Route", "Corridor", "Weight", "CPI Index", "Median Fare", "7D Trend", "Vol (CV %)"],
    ]
    for rt in ctx["routes"][:5]:
        route_table_data.append(
            [
                rt["route_code"],
                rt["corridor"],
                f"{rt['weight'] * 100:.0f}%",
                f"{rt['index_value']:.2f}",
                f"INR {rt['median_fare_inr']:,}",
                f"{rt['delta_7d_pct']:+.2f}%",
                f"{rt['volatility_cv']:.2f}%",
            ]
        )
    route_table = Table(
        route_table_data,
        colWidths=[22 * mm, 48 * mm, 16 * mm, 22 * mm, 26 * mm, 22 * mm, 22 * mm],
    )
    route_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0067D9")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -1), 8.2),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAF9F7")]),
                ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E5EA")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(route_table)
    story.append(Spacer(1, 4 * mm))

    # 4. Active Anomalies Summary
    story.append(Paragraph("3. Statistical Anomaly Flags (>2 Sigma Rule)", section_style))
    if ctx["anomalies"]:
        for anom in ctx["anomalies"][:3]:
            story.append(
                Paragraph(
                    f"• <b>{anom['route_code']} ({anom['booking_window']})</b> on {anom['date']}: "
                    f"z = +{anom['z_score']:.2f}σ ({anom['severity'].upper()}) — {anom['reason']}",
                    body_style,
                )
            )
    else:
        story.append(Paragraph("All 10 domestic corridors are within ±2σ of trailing 7-day baselines.", body_style))

    story.append(Spacer(1, 3 * mm))

    # 5. Grounded Executive Summary Paragraph
    story.append(Paragraph("4. Grounded Executive Assessment", section_style))
    summary_text = generate_deterministic_response("Summarize 7-day inflation risk and DGCA fit", ctx)
    story.append(Paragraph(summary_text, body_style))
    story.append(Spacer(1, 5 * mm))
    story.append(
        Paragraph(
            "Methodology: Elementary Jevons geometric mean across carrier relatives (6E 58%, AI 24%, QP 10%, SG 8%) "
            "and Laspeyres basket aggregation across booking windows (T+1 20%, T+7 45%, T+30 35%) and 10 Indian routes.",
            subtitle_style,
        )
    )

    doc.build(story)
    return buf.getvalue()
