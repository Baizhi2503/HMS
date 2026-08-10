import io
from django.http import HttpResponse
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle


def generate_prescription_pdf(prescription):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    story = []
    styles = getSampleStyleSheet()

    # Hospital Branding Header
    hospital_title_style = ParagraphStyle(
        'HospitalTitle',
        parent=styles['Heading1'],
        fontSize=20,
        textColor=colors.HexColor("#1e3a8a"),
        spaceAfter=4
    )
    subtitle_style = ParagraphStyle(
        'SubTitleStyle',
        parent=styles['Normal'],
        fontSize=12,
        textColor=colors.HexColor("#475569"),
        spaceAfter=12
    )

    story.append(Paragraph("<b>CENTRAL HEALTHCARE SYSTEM</b>", hospital_title_style))
    story.append(Paragraph("Official Medical Prescription", subtitle_style))
    story.append(Spacer(1, 10))

    # Patient & Doctor Info Block
    meta_data = [
        [
            Paragraph(f"<b>Patient Name:</b> {prescription.patient.full_name}"),
            Paragraph(f"<b>Patient ID:</b> {prescription.patient.patient_id}")
        ],
        [
            Paragraph(f"<b>Age / Sex:</b> {prescription.patient.age} / {prescription.patient.gender}"),
            Paragraph(f"<b>Date:</b> {prescription.issued_on.strftime('%Y-%m-%d')}")
        ],
        [
            Paragraph(f"<b>Attending Doctor:</b> Dr. {prescription.doctor.name if prescription.doctor else 'N/A'}"),
            Paragraph(f"<b>Department:</b> {prescription.doctor.department.name if prescription.doctor and prescription.doctor.department else 'General'}")
        ]
    ]
    meta_table = Table(meta_data, colWidths=[270, 270])
    meta_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#f8fafc")),
        ('PADDING', (0,0), (-1,-1), 8),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#cbd5e1")),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 15))

    # Rx Header
    rx_style = ParagraphStyle('RxHeader', fontSize=24, textColor=colors.HexColor("#0284c7"), spaceAfter=10)
    story.append(Paragraph("<b>Rx</b>", rx_style))

    # Prescription Details Table
    rx_data = [
        ["Medication", "Dosage", "Frequency", "Duration"],
        [
            prescription.medication,
            prescription.dosage,
            prescription.frequency,
            prescription.duration
        ]
    ]
    rx_table = Table(rx_data, colWidths=[160, 120, 140, 120])
    rx_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1e293b")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('PADDING', (0,0), (-1,-1), 8),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#e2e8f0")),
    ]))
    story.append(rx_table)
    story.append(Spacer(1, 15))

    # Doctor Notes
    if prescription.instructions:
        story.append(Paragraph("<b>Doctor Notes / Instructions:</b>", styles['Normal']))
        story.append(Paragraph(prescription.instructions, styles['Italic']))
        story.append(Spacer(1, 25))

    # Doctor Signature Line
    story.append(Spacer(1, 30))
    sig_data = [["", "_______________________"], ["", "Authorized Doctor Signature"]]
    sig_table = Table(sig_data, colWidths=[340, 200])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (1,0), (1,-1), 'CENTER'),
        ('FONTSIZE', (1,1), (1,1), 9),
        ('TEXTCOLOR', (1,1), (1,1), colors.HexColor("#64748b")),
    ]))
    story.append(sig_table)

    doc.build(story)
    buffer.seek(0)
    return buffer


def generate_invoice_pdf(invoice):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    story = []
    styles = getSampleStyleSheet()

    # Hospital Branding
    hospital_title_style = ParagraphStyle(
        'HospitalTitle',
        parent=styles['Heading1'],
        fontSize=20,
        textColor=colors.HexColor("#1e3a8a"),
        spaceAfter=4
    )
    subtitle_style = ParagraphStyle(
        'SubTitleStyle',
        parent=styles['Normal'],
        fontSize=12,
        textColor=colors.HexColor("#475569"),
        spaceAfter=12
    )

    story.append(Paragraph("<b>CENTRAL HEALTHCARE SYSTEM</b>", hospital_title_style))
    story.append(Paragraph("Official Billing Invoice & Receipt", subtitle_style))
    story.append(Spacer(1, 10))

    # Patient & Invoice Meta Table
    meta_data = [
        [
            Paragraph(f"<b>Invoice #:</b> INV-{invoice.pk:05d}"),
            Paragraph(f"<b>Status:</b> {invoice.status.upper()}")
        ],
        [
            Paragraph(f"<b>Patient:</b> {invoice.patient.full_name} ({invoice.patient.patient_id})"),
            Paragraph(f"<b>Due Date:</b> {invoice.due_date.strftime('%Y-%m-%d')}")
        ]
    ]
    meta_table = Table(meta_data, colWidths=[270, 270])
    meta_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#f8fafc")),
        ('PADDING', (0,0), (-1,-1), 8),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#cbd5e1")),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 15))

    # Line Items Table
    items_data = [["Service / Item", "Qty", "Unit Price (₹)", "Total Price (₹)"]]
    items = invoice.items.all() if hasattr(invoice, "items") else []

    if items:
        for item in items:
            items_data.append([
                item.service_name,
                str(item.quantity),
                f"{item.unit_price:.2f}",
                f"{item.total_price:.2f}"
            ])
    else:
        items_data.append([invoice.description, "1", f"{invoice.amount:.2f}", f"{invoice.amount:.2f}"])

    invoice_table = Table(items_data, colWidths=[260, 60, 110, 110])
    invoice_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0f172a")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('PADDING', (0,0), (-1,-1), 8),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#e2e8f0")),
        ('ALIGN', (1,0), (-1,-1), 'CENTER'),
    ]))
    story.append(invoice_table)
    story.append(Spacer(1, 15))

    # Summary Totals
    summary_data = [
        ["Total Amount:", f"₹{invoice.amount:.2f}"],
        ["Amount Paid:", f"₹{invoice.paid_amount:.2f}"],
        ["Remaining Balance:", f"₹{invoice.balance:.2f}"]
    ]
    summary_table = Table(summary_data, colWidths=[380, 160])
    summary_table.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'RIGHT'),
        ('FONTNAME', (0,-1), (-1,-1), 'Helvetica-Bold'),
        ('TEXTCOLOR', (0,-1), (-1,-1), colors.HexColor("#dc2626") if invoice.balance > 0 else colors.HexColor("#16a34a")),
        ('PADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(summary_table)

    doc.build(story)
    buffer.seek(0)
    return buffer