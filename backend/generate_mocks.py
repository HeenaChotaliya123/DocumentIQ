"""
Mock PDF Invoice Generator for DocumentIQ.
Creates realistic sample PDF invoices for testing the extraction pipeline.
Uses reportlab to generate PDF files programmatically.
"""

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
import os

MOCK_DIR = os.path.join(os.path.dirname(__file__), "mock_invoices")


def create_invoice_pdf(
    filename: str,
    vendor_name: str,
    vendor_address: str,
    invoice_number: str,
    invoice_date: str,
    due_date: str,
    items: list,
    tax_rate: float = 0.08,
):
    """Generate a single mock PDF invoice."""
    os.makedirs(MOCK_DIR, exist_ok=True)
    filepath = os.path.join(MOCK_DIR, filename)

    doc = SimpleDocTemplate(filepath, pagesize=letter,
                            topMargin=0.5 * inch, bottomMargin=0.5 * inch)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        'InvoiceTitle', parent=styles['Title'],
        fontSize=24, textColor=colors.HexColor("#1a1a2e"), spaceAfter=6
    )
    header_style = ParagraphStyle(
        'Header', parent=styles['Normal'],
        fontSize=11, textColor=colors.HexColor("#333333"), spaceAfter=2
    )
    label_style = ParagraphStyle(
        'Label', parent=styles['Normal'],
        fontSize=10, textColor=colors.HexColor("#666666")
    )

    elements = []

    # Vendor / Company Name
    elements.append(Paragraph(vendor_name, title_style))
    elements.append(Paragraph(f"Address: {vendor_address}", header_style))
    elements.append(Spacer(1, 20))

    # Invoice metadata
    elements.append(Paragraph(f"<b>INVOICE</b>", styles['Title']))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph(f"Invoice Number: {invoice_number}", header_style))
    elements.append(Paragraph(f"Date: {invoice_date}", header_style))
    elements.append(Paragraph(f"Due Date: {due_date}", header_style))
    elements.append(Spacer(1, 20))

    # Items table
    subtotal = sum(item["qty"] * item["price"] for item in items)
    tax_amount = round(subtotal * tax_rate, 2)
    total = round(subtotal + tax_amount, 2)

    table_data = [["Description", "Qty", "Unit Price", "Amount"]]
    for item in items:
        amount = round(item["qty"] * item["price"], 2)
        table_data.append([
            item["description"],
            str(item["qty"]),
            f"${item['price']:.2f}",
            f"${amount:.2f}"
        ])

    table_data.append(["", "", "Subtotal:", f"${subtotal:.2f}"])
    table_data.append(["", "", f"Tax ({tax_rate*100:.0f}%):", f"${tax_amount:.2f}"])
    table_data.append(["", "", "Total Amount:", f"${total:.2f}"])

    table = Table(table_data, colWidths=[3.5 * inch, 0.8 * inch, 1.2 * inch, 1.2 * inch])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1a1a2e")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('ALIGN', (1, 0), (-1, -1), 'RIGHT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ('TOPPADDING', (0, 0), (-1, 0), 10),
        ('GRID', (0, 0), (-1, -4), 0.5, colors.HexColor("#cccccc")),
        ('FONTNAME', (2, -3), (-1, -1), 'Helvetica-Bold'),
        ('LINEABOVE', (2, -3), (-1, -3), 1, colors.HexColor("#1a1a2e")),
        ('LINEABOVE', (2, -1), (-1, -1), 2, colors.HexColor("#1a1a2e")),
        ('BACKGROUND', (2, -1), (-1, -1), colors.HexColor("#f0f0f0")),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 30))
    elements.append(Paragraph("Thank you for your business!", label_style))

    doc.build(elements)
    print(f"  [OK] Created: {filepath}")
    return filepath


def generate_all_mocks():
    """Generate a set of diverse mock invoices."""

    invoices = [
        {
            "filename": "invoice_acme_corp.pdf",
            "vendor_name": "Acme Corporation",
            "vendor_address": "123 Innovation Drive, San Francisco, CA 94102",
            "invoice_number": "INV-2024-001",
            "invoice_date": "01/15/2024",
            "due_date": "02/15/2024",
            "items": [
                {"description": "Cloud Hosting (Monthly)", "qty": 1, "price": 499.99},
                {"description": "SSL Certificate", "qty": 2, "price": 75.00},
                {"description": "Domain Registration", "qty": 3, "price": 12.99},
            ],
            "tax_rate": 0.085,
        },
        {
            "filename": "invoice_globex_inc.pdf",
            "vendor_name": "Globex Inc.",
            "vendor_address": "456 Commerce Blvd, New York, NY 10001",
            "invoice_number": "INV-2024-002",
            "invoice_date": "02/20/2024",
            "due_date": "03/20/2024",
            "items": [
                {"description": "Enterprise Software License", "qty": 5, "price": 1200.00},
                {"description": "Implementation Support (hrs)", "qty": 20, "price": 150.00},
            ],
            "tax_rate": 0.08,
        },
        {
            "filename": "invoice_stellar_design.pdf",
            "vendor_name": "Stellar Design Studio",
            "vendor_address": "789 Creative Ave, Austin, TX 73301",
            "invoice_number": "INV-2024-003",
            "invoice_date": "03/05/2024",
            "due_date": "04/05/2024",
            "items": [
                {"description": "Brand Identity Package", "qty": 1, "price": 3500.00},
                {"description": "Website Mockup", "qty": 4, "price": 800.00},
                {"description": "Logo Variations", "qty": 6, "price": 200.00},
            ],
            "tax_rate": 0.0625,
        },
        {
            "filename": "invoice_quantum_analytics.pdf",
            "vendor_name": "Quantum Analytics Ltd",
            "vendor_address": "321 Data Center Rd, Seattle, WA 98101",
            "invoice_number": "INV-2024-004",
            "invoice_date": "03/28/2024",
            "due_date": "04/28/2024",
            "items": [
                {"description": "Data Pipeline Setup", "qty": 1, "price": 5000.00},
                {"description": "Monthly Analytics (mo)", "qty": 3, "price": 899.00},
                {"description": "Custom Dashboard", "qty": 1, "price": 2200.00},
            ],
            "tax_rate": 0.10,
        },
        {
            "filename": "invoice_nexus_supplies.pdf",
            "vendor_name": "Nexus Office Supplies",
            "vendor_address": "555 Market St, Chicago, IL 60601",
            "invoice_number": "INV-2024-005",
            "invoice_date": "04/10/2024",
            "due_date": "05/10/2024",
            "items": [
                {"description": "Ergonomic Chair", "qty": 10, "price": 349.99},
                {"description": "Standing Desk", "qty": 5, "price": 599.99},
                {"description": "Monitor Arm", "qty": 10, "price": 89.99},
            ],
            "tax_rate": 0.075,
        },
    ]

    print("Generating mock PDF invoices...")
    paths = []
    for inv in invoices:
        path = create_invoice_pdf(**inv)
        paths.append(path)
    print(f"\n[OK] Generated {len(paths)} mock invoices in: {MOCK_DIR}")
    return paths


if __name__ == "__main__":
    generate_all_mocks()
