"""
Generate sample invoices (standard PDFs, non-standard layout PDFs, PNG image,
and scanned image-only PDF) matching evaluation/ground_truth.json.
"""

import os
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

EVAL_DIR = os.path.dirname(os.path.abspath(__file__))
SAMPLE_DIR = os.path.join(EVAL_DIR, "sample_invoices")


def _load_font(size: int):
    for candidate in ("arial.ttf", "C:\\Windows\\Fonts\\arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except Exception:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _create_standard_pdf(path: str, vendor: str, inv_num: str, date_str: str, items: list, tax: float, total: float):
    c = canvas.Canvas(path, pagesize=letter)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(72, 740, vendor)
    c.setFont("Helvetica", 11)
    c.drawString(72, 710, "INVOICE")
    c.drawString(72, 690, f"Invoice Number: {inv_num}")
    c.drawString(72, 672, f"Date: {date_str}")

    y = 630
    for desc, qty, price, amt in items:
        c.drawString(72, y, f"{desc}   Qty: {qty}   Unit: ${price:.2f}   ${amt:.2f}")
        y -= 20

    c.drawString(72, y - 20, f"Tax: ${tax:.2f}")
    c.setFont("Helvetica-Bold", 12)
    c.drawString(72, y - 42, f"Total Amount: ${total:.2f}")
    c.save()


def _create_nonstandard_pdf(path: str, header_lines: list):
    c = canvas.Canvas(path, pagesize=letter)
    c.setFont("Helvetica-Bold", 14)
    y = 735
    for idx, line in enumerate(header_lines):
        if idx > 0:
            c.setFont("Helvetica", 11)
        c.drawString(72, y, line)
        y -= 24
    c.save()


def _create_invoice_png(path: str, lines: list):
    img = Image.new("RGB", (1000, 680), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    title_font = _load_font(32)
    body_font = _load_font(22)

    y = 45
    for idx, line in enumerate(lines):
        font = title_font if idx == 0 else body_font
        draw.text((55, y), line, fill=(20, 20, 20), font=font)
        y += 52 if idx == 0 else 40
    img.save(path, format="PNG")


def generate_samples(output_dir: str = SAMPLE_DIR) -> None:
    os.makedirs(output_dir, exist_ok=True)

    # 1-3: Standard layout PDFs (regex-friendly)
    _create_standard_pdf(
        os.path.join(output_dir, "std_01_acme.pdf"),
        vendor="Acme Corporation",
        inv_num="INV-2025-101",
        date_str="01/15/2025",
        items=[("Cloud Server Subscription", 1, 500.00, 500.00)],
        tax=42.50,
        total=542.50,
    )
    _create_standard_pdf(
        os.path.join(output_dir, "std_02_nexus_office.pdf"),
        vendor="Nexus Office Supplies",
        inv_num="INV-2025-102",
        date_str="02/10/2025",
        items=[("Ergonomic Desk Chair", 1, 300.00, 300.00)],
        tax=24.00,
        total=324.00,
    )
    _create_standard_pdf(
        os.path.join(output_dir, "std_03_metro_power.pdf"),
        vendor="Metro Power Utilities",
        inv_num="INV-2025-103",
        date_str="03/04/2025",
        items=[("Monthly Electricity Service", 1, 200.00, 200.00)],
        tax=18.00,
        total=218.00,
    )

    # 4-6: Non-standard layout PDFs (omit standard labels like "Invoice Number:" / "Total:")
    _create_nonstandard_pdf(
        os.path.join(output_dir, "alt_04_northstar_consulting.pdf"),
        [
            "BILLING STATEMENT",
            "Prepared by Northstar Advisory Group",
            "Reference Code: NS-8841",
            "Issued on March 19, 2025",
            "1. Strategy Consulting (10 hrs @ 150.00) -> USD 1500.00",
            "Sales Tax (10%): USD 150.00",
            "Payable Sum: USD 1650.00",
        ],
    )
    _create_nonstandard_pdf(
        os.path.join(output_dir, "alt_05_cloudpulse_saas.pdf"),
        [
            "STATEMENT OF CHARGES",
            "Merchant: CloudPulse Systems",
            "Doc Ref: CP-2025-44",
            "Billing Period Start: April 02, 2025",
            "Team SaaS Seats x4 @ 100.00 = 400.00",
            "Applicable GST: 36.00",
            "Net Payable: $436.00",
        ],
    )
    _create_nonstandard_pdf(
        os.path.join(output_dir, "alt_06_apex_travel.pdf"),
        [
            "TRAVEL EXPENSE RECEIPT",
            "Provider: Apex Corporate Travel",
            "Booking Ref: TRV-7092",
            "Transaction Date: April 18, 2025",
            "Round-trip Airfare & Hotel Lodging = 600.00",
            "Airport & Occupancy Levy: 54.00",
            "Final Charge: USD 654.00",
        ],
    )

    # 7: PNG image invoice
    _create_invoice_png(
        os.path.join(output_dir, "scan_07_brightware_software.png"),
        [
            "BrightWare Software Ltd",
            "TAX INVOICE",
            "Invoice No: BW-3309",
            "Date: 2025-05-06",
            "Annual IDE License x5 @ $100.00 = $500.00",
            "Tax (9%): $45.00",
            "Total Amount: $545.00 USD",
        ],
    )

    # 8: Scanned image-only PDF (0 selectable text)
    temp_scan_png = os.path.join(output_dir, "_tmp_scan_08.png")
    _create_invoice_png(
        temp_scan_png,
        [
            "Summit Legal Services",
            "INVOICE",
            "Invoice #: SL-9920",
            "Date: 2025-05-21",
            "Contract Review Retainer = $900.00",
            "Tax: $90.00",
            "Total Due: $990.00 USD",
        ],
    )
    scan_pdf_path = os.path.join(output_dir, "scan_08_summit_services.pdf")
    c = canvas.Canvas(scan_pdf_path, pagesize=letter)
    c.drawImage(temp_scan_png, 40, 260, width=520, height=355)
    c.save()
    if os.path.exists(temp_scan_png):
        os.remove(temp_scan_png)

    print(f"Generated 8 sample invoices in: {output_dir}")


if __name__ == "__main__":
    generate_samples()
