"""
Document & QR Code Generator for Anna-Setu.
Generates scannable QR digital gate passes (PNG bytes) and printable
FSSAI Schedule II Surplus Food Handover Register & LNN Gate Pass PDFs (fpdf2).
"""

import hashlib
import io
import json
from datetime import datetime
from typing import Any, Dict, Optional

import qrcode
from fpdf import FPDF


def _ascii_safe(text: Any) -> str:
    """Normalize arbitrary strings safely for standard Helvetica PDF fonts."""
    s = str(text or "")
    s = s.replace("\u2014", "-").replace("\u2013", "-").replace("\u20b9", "Rs.")
    # Strip emojis / non-latin-1 characters gracefully
    return s.encode("latin-1", errors="ignore").decode("latin-1").strip()


def compute_batch_id(item: str, time_prepared: str, shelter: str) -> str:
    """Generate a deterministic short Batch ID and verification signature."""
    seed = f"{datetime.now().strftime('%Y-%m-%d')}|{item}|{time_prepared}|{shelter}"
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8].upper()
    return f"AS-{datetime.now().strftime('%m%d')}-{digest}"


def generate_gate_pass_qr(
    batch_id: str,
    item: str,
    servings: int,
    safe_until: str,
    status: str,
    shelter: str,
    pickup_loc: str,
) -> bytes:
    """Generate a scannable PNG QR code encoding the official Anna-Setu Gate Pass payload."""
    payload = {
        "system": "Anna-Setu FSSAI/LNN Gate Pass",
        "batch_id": batch_id,
        "item": item[:60],
        "servings": servings,
        "safe_until_ist": safe_until,
        "status": status,
        "shelter": shelter[:60],
        "pickup": pickup_loc[:60],
        "issued_at": datetime.now().strftime("%Y-%m-%d %H:%M IST"),
    }
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(json.dumps(payload, ensure_ascii=True))
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0d4a22", back_color="#ffffff")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def generate_schedule_ii_pdf(
    batch_id: str,
    eval_data: Dict[str, Any],
    facility: str,
    meal_type: str,
    pickup_loc: str,
    qr_png_bytes: Optional[bytes] = None,
) -> bytes:
    """
    Build a formal 1-page PDF for the FSSAI Schedule II Surplus Food Handover Register
    & Campus Security Digital Gate Pass using fpdf2.
    """
    params = eval_data["parameters"]
    timeline = eval_data["timeline"]

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()

    # Header banner
    pdf.set_fill_color(13, 74, 34)
    pdf.rect(10, 10, 190, 26, style="F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 15)
    pdf.set_xy(14, 14)
    pdf.cell(140, 7, "ANNA-SETU | FSSAI SCHEDULE II HANDOVER & GATE PASS")
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_xy(14, 22)
    pdf.cell(140, 5, "Food Safety and Standards (Recovery and Distribution of Surplus Food) Regulations, 2019")
    pdf.set_xy(14, 27)
    pdf.cell(140, 5, f"Batch ID: {batch_id}  |  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M IST')}")

    # Embed QR code in top-right if provided
    if qr_png_bytes:
        qr_stream = io.BytesIO(qr_png_bytes)
        pdf.image(qr_stream, x=164, y=39, w=34, h=34)

    pdf.set_text_color(20, 20, 20)
    pdf.set_xy(10, 40)

    # Status Badge Row
    status = eval_data.get("status", "")
    if status == "COMPLIANT_SAFE":
        pdf.set_fill_color(232, 245, 233)
        pdf.set_text_color(27, 94, 32)
    elif status == "COMPLIANT_URGENT":
        pdf.set_fill_color(255, 243, 224)
        pdf.set_text_color(230, 81, 0)
    else:
        pdf.set_fill_color(255, 235, 238)
        pdf.set_text_color(183, 28, 28)

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(150, 9, _ascii_safe(f"VERDICT: {eval_data.get('badge', status)}"), border=1, fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # Schedule II Fields Table
    rows = [
        ("Donor / FBO Facility", _ascii_safe(facility)),
        ("Batch Number & Meal", _ascii_safe(f"{batch_id} ({meal_type})")),
        ("Food Product & Category", _ascii_safe(f"{params['item']} - {params['category']}")),
        ("Quantity (Servings)", _ascii_safe(f"{int(params['servings'])} portions (~{int(params['servings']) * 0.35:.1f} kg)")),
        ("Storage / Temp Reading", _ascii_safe(f"{params['storage_condition'].upper()} | {timeline.get('temp_status_summary', 'NOT MEASURED')}")),
        ("Manufacture / Prep Time", _ascii_safe(f"{timeline['time_prepared']} IST (Today)")),
        ("Best-Before / Consume-By", _ascii_safe(f"{timeline['safe_pickup_by']} IST (Max window: {timeline.get('max_allowed_minutes', 240)} min)")),
        ("Transit Estimate & Gate", _ascii_safe(f"{timeline['transit_minutes']} min corridor | Pickup: {pickup_loc}")),
        ("Distribution Org / Area", _ascii_safe(f"{params['shelter']} (Zone {params['dest_zone']})")),
        ("Recipient FSSAI Reg No.", "______________________________ (Confirm before dispatch)"),
    ]

    pdf.set_text_color(20, 20, 20)
    for label, value in rows:
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.set_fill_color(244, 249, 245)
        pdf.cell(54, 7.5, label, border=1, fill=True)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.cell(100 if rows.index((label, value)) < 4 and qr_png_bytes else 136, 7.5, value[:78], border=1, new_x="LMARGIN", new_y="NEXT")

    pdf.ln(4)

    # Compliance & Municipal Action
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(13, 74, 34)
    pdf.cell(0, 6, "COMPLIANCE & DISPATCH DIRECTIVES", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(40, 40, 40)
    pdf.set_font("Helvetica", "", 9)
    pdf.multi_cell(0, 5, _ascii_safe(f"Safety Rationale: {eval_data.get('reason', '')}"))
    pdf.ln(1)
    pdf.multi_cell(0, 5, _ascii_safe(f"Municipal / LNN Directive: {eval_data.get('lnn_action', '')}"))
    pdf.ln(3)

    # Statutory Notice
    pdf.set_fill_color(255, 250, 235)
    pdf.set_font("Helvetica", "I", 8.5)
    pdf.multi_cell(
        0,
        4.8,
        "FBO ACCOUNTABILITY NOTICE: This record supports, and does not replace, the Food Business Operator's (FBO) "
        "Food Safety Management System (FSMS). The dining hall / mess manager remains responsible for verifying physical "
        "organoleptic wholesomeness, best-before limits, and recipient FSSAI registration under FSSAI Regulations 2019 (Schedule II). "
        "Archive for 1 year for Food Safety Officer inspection.",
        border=1,
        fill=True,
    )
    pdf.ln(10)

    # Sign-off lines
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(63, 6, "__________________________", align="C")
    pdf.cell(63, 6, "__________________________", align="C")
    pdf.cell(64, 6, "__________________________", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8.5)
    pdf.cell(63, 5, "Mess Manager (Donor FBO)", align="C")
    pdf.cell(63, 5, "Campus Gate Security (LNN Sec 21)", align="C")
    pdf.cell(64, 5, "Receiving Shelter Coordinator", align="C", new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())
