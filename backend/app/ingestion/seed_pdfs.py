from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _build_pdf(output_path: Path, doc_title: str, subtitle: str, pages_content: list[dict]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=0.7 * inch,
        leftMargin=0.7 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
        title=doc_title,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "DocSub",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#475569"),
        spaceAfter=14,
    )
    section_style = ParagraphStyle(
        "SecHeading",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#1e3a8a"),
        spaceBefore=10,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontSize=10,
        leading=14,
        spaceAfter=8,
    )

    story = [
        Paragraph(doc_title, title_style),
        Paragraph(subtitle, subtitle_style),
    ]

    for idx, page_spec in enumerate(pages_content):
        if idx > 0:
            story.append(PageBreak())
        for block in page_spec["blocks"]:
            btype = block["type"]
            if btype == "section":
                story.append(Paragraph(block["text"], section_style))
            elif btype == "paragraph":
                story.append(Paragraph(block["text"], body_style))
            elif btype == "table":
                tbl = Table(block["rows"], repeatRows=1)
                tbl.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                            ("FONTSIZE", (0, 0), (-1, -1), 9),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                            ("TOPPADDING", (0, 0), (-1, -1), 5),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                            ("LEFTPADDING", (0, 0), (-1, -1), 6),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                        ]
                    )
                )
                story.append(tbl)
                story.append(Spacer(1, 10))

    doc.build(story)


def ensure_sample_pdfs(sample_dir: Path) -> list[dict]:
    """Generate multi-page Indian Tax Reference PDFs if not already present."""
    sample_dir.mkdir(parents=True, exist_ok=True)

    specs = [
        {
            "filename": "Income_Tax_Slabs_and_Regimes_AY2025_27.pdf",
            "title": "Indian Income Tax Slabs, Section 115BAC & Rebate Guide",
            "act": "Income-tax Act",
            "tax_year": "AY 2026-27",
            "pages": [
                {
                    "blocks": [
                        {"type": "section", "text": "Section 115BAC — New Tax Regime (AY 2025-26 vs AY 2026-27 / Tax Year 2026-27)"},
                        {
                            "type": "paragraph",
                            "text": (
                                "The New Tax Regime under Section 115BAC is the default tax regime for individuals, HUFs, and AOPs. "
                                "Under Finance Act 2024 (AY 2025-26 / FY 2024-25), the standard deduction for salaried employees and pensioners "
                                "under Section 16(ia) is Rs. 75,000, and the Section 87A tax rebate makes resident individuals with taxable income "
                                "up to Rs. 7,00,000 effectively tax-free (rebate up to Rs. 25,000)."
                            ),
                        },
                        {
                            "type": "paragraph",
                            "text": (
                                "Under Finance Act 2025 (effective FY 2025-26 / AY 2026-27, and carried forward into Tax Year 2026-27 under "
                                "the Income-tax Act, 2025), the New Tax Regime slabs were further relaxed and the Section 87A rebate threshold "
                                "was increased to Rs. 12,00,000 of normal taxable income (rebate up to Rs. 60,000), making salaried income up to "
                                "Rs. 12,75,000 effectively tax-free after Rs. 75,000 standard deduction. Marginal relief applies slightly above Rs. 12,00,000. "
                                "Note: Special-rate incomes like STCG u/s 111A or LTCG u/s 112A do not qualify for the enhanced 87A rebate."
                            ),
                        },
                        {
                            "type": "table",
                            "rows": [
                                ["Taxable Income Slab", "AY 2025-26 (New Regime)", "AY 2026-27 / Tax Year 2026-27 (New Regime)"],
                                ["Up to Rs. 3,00,000", "Nil", "Nil (Nil up to Rs. 4,00,000)"],
                                ["Rs. 3,00,001 - Rs. 4,00,000", "5%", "Nil"],
                                ["Rs. 4,00,001 - Rs. 7,00,000", "5%", "5% (Rs. 4L to Rs. 8L)"],
                                ["Rs. 7,00,001 - Rs. 8,00,000", "10%", "5% (Rs. 4L to Rs. 8L)"],
                                ["Rs. 8,00,001 - Rs. 10,00,000", "10%", "10% (Rs. 8L to Rs. 12L)"],
                                ["Rs. 10,00,001 - Rs. 12,00,000", "15%", "10% (Rs. 8L to Rs. 12L)"],
                                ["Rs. 12,00,001 - Rs. 15,00,000", "20%", "15% (Rs. 12L-16L) / 20% (Rs. 16L-20L)"],
                                ["Above Rs. 15,00,000 / Rs. 24,00,000", "30% (> Rs. 15L)", "25% (Rs. 20L-24L) / 30% (> Rs. 24L)"],
                            ],
                        },
                    ]
                },
                {
                    "blocks": [
                        {"type": "section", "text": "Section 4 & First Schedule — Old Tax Regime Slabs, Surcharge & Cess"},
                        {
                            "type": "paragraph",
                            "text": (
                                "Taxpayers who opt out of Section 115BAC may choose the Old Tax Regime (available before filing ITR under "
                                "Section 139(1) for business income, or annually for salaried individuals). Under the Old Regime, salaried "
                                "employees receive a Standard Deduction of Rs. 50,000 under Section 16(ia), and Section 87A rebate applies up to "
                                "Rs. 5,00,000 taxable income (maximum rebate Rs. 12,500)."
                            ),
                        },
                        {
                            "type": "table",
                            "rows": [
                                ["Old Regime Slab", "Below 60 Years", "Senior (60-80 yrs)", "Super Senior (80+ yrs)"],
                                ["Up to Rs. 2,50,000", "Nil", "Nil", "Nil"],
                                ["Rs. 2,50,001 - Rs. 3,00,000", "5%", "Nil", "Nil"],
                                ["Rs. 3,00,001 - Rs. 5,00,000", "5%", "5%", "Nil"],
                                ["Rs. 5,00,001 - Rs. 10,00,000", "20%", "20%", "20%"],
                                ["Above Rs. 10,00,000", "30%", "30%", "30%"],
                            ],
                        },
                        {"type": "section", "text": "Surcharge & Section 2(Health and Education Cess)"},
                        {
                            "type": "paragraph",
                            "text": (
                                "A 4% Health and Education Cess is levied on total income tax plus surcharge in both regimes. "
                                "Surcharge rates apply when total income exceeds Rs. 50 lakh: 10% (Rs. 50L to Rs. 1Cr), 15% (Rs. 1Cr to Rs. 2Cr), "
                                "25% (Rs. 2Cr to Rs. 5Cr). Under the New Tax Regime, the maximum surcharge is capped at 25% even above Rs. 5Cr, "
                                "whereas under the Old Regime surcharge above Rs. 5Cr is 37%. Marginal relief ensures surcharge does not exceed "
                                "the incremental income above the threshold."
                            ),
                        },
                    ]
                },
                {
                    "blocks": [
                        {"type": "section", "text": "Section 16 & Regime Selection — Allowed vs Disallowed Deductions"},
                        {
                            "type": "paragraph",
                            "text": (
                                "Under the New Tax Regime (Section 115BAC), most Chapter VI-A deductions and exemptions are disallowed: "
                                "HRA exemption u/s 10(13A), LTA u/s 10(5), Section 80C, Section 80D, Section 80CCD(1B), and home loan interest "
                                "on self-occupied property u/s 24(b) cannot be claimed. However, the New Regime explicitly ALLOWS: "
                                "(1) Standard Deduction of Rs. 75,000 u/s 16(ia), (2) Employer NPS contribution u/s 80CCD(2) up to 14% of Basic+DA "
                                "(10% in Old Regime for private-sector employees), (3) Agniveer Corpus Fund u/s 80CCH(2), and (4) Home loan interest "
                                "u/s 24(b) solely against let-out property rental income."
                            ),
                        },
                        {
                            "type": "paragraph",
                            "text": (
                                "CA Planning Rule of Thumb (AY 2026-27): Because the New Regime offers lower slabs and Rs. 75,000 standard deduction, "
                                "for a salaried earner at Rs. 15,00,000 gross salary, total Old Regime deductions (HRA + 80C + 80D + 80CCD(1B) + 24(b)) "
                                "must typically exceed Rs. 4,50,000 to Rs. 5,25,000 for the Old Regime to break even."
                            ),
                        },
                    ]
                },
            ],
        },
        {
            "filename": "Chapter_VIA_Deductions_and_Exemptions.pdf",
            "title": "Chapter VI-A Deductions, HRA (Sec 10(13A)) & Home Loan Planning",
            "act": "Income-tax Act",
            "tax_year": "AY 2026-27",
            "pages": [
                {
                    "blocks": [
                        {"type": "section", "text": "Section 80C, 80CCC & 80CCD — Investments & Retirement Planning"},
                        {
                            "type": "paragraph",
                            "text": (
                                "Section 80C allows a combined deduction of up to Rs. 1,50,000 per financial year under the Old Tax Regime "
                                "for eligible investments and expenses: Employee Provident Fund (EPF), Public Provident Fund (PPF), "
                                "Equity Linked Savings Scheme (ELSS mutual funds with 3-year lock-in), National Savings Certificate (NSC), "
                                "5-year tax-saver Fixed Deposits, Sukanya Samriddhi Yojana, life insurance premiums, children's tuition fees, "
                                "and principal repayment of a housing loan."
                            ),
                        },
                        {
                            "type": "paragraph",
                            "text": (
                                "Section 80CCD(1B) provides an ADDITIONAL exclusive deduction of up to Rs. 50,000 for voluntary contributions "
                                "to the National Pension System (NPS Tier-I), over and above the Rs. 1,50,000 limit of Section 80CCE. "
                                "Section 80CCD(2) covers employer contributions to NPS: up to 14% of (Basic + DA) for all employees under the "
                                "New Regime (and 14% for Central/State Govt, 10% for private sector under the Old Regime). This makes 80CCD(2) "
                                "one of the highest-impact tax planning tools under the New Tax Regime."
                            ),
                        },
                    ]
                },
                {
                    "blocks": [
                        {"type": "section", "text": "Section 80D, 80E, 80G & 80TTA/80TTB — Health, Education & Interest"},
                        {
                            "type": "paragraph",
                            "text": (
                                "Section 80D (Old Regime) covers medical insurance premiums and preventive health check-ups (capped at Rs. 5,000 "
                                "within overall limits): up to Rs. 25,000 for self, spouse, and dependent children (Rs. 50,000 if senior citizen), "
                                "plus an additional Rs. 25,000 for parents (Rs. 50,000 if parents are senior citizens aged 60+). Maximum combined "
                                "80D deduction can reach Rs. 1,00,000 if both taxpayer and parents are senior citizens."
                            ),
                        },
                        {
                            "type": "paragraph",
                            "text": (
                                "Section 80E allows deduction of 100% of interest paid on an education loan for higher studies for up to 8 consecutive "
                                "assessment years with no upper rupee cap. Section 80TTA allows up to Rs. 10,000 deduction on savings bank interest "
                                "for non-seniors, while Section 80TTB allows senior citizens (60+) up to Rs. 50,000 deduction on bank and post office "
                                "deposit interest (savings + FD)."
                            ),
                        },
                    ]
                },
                {
                    "blocks": [
                        {"type": "section", "text": "Section 10(13A) & Rule 2A — House Rent Allowance (HRA) & Section 24(b)"},
                        {
                            "type": "paragraph",
                            "text": (
                                "Salaried individuals living in rented accommodation under the Old Tax Regime can claim HRA exemption under "
                                "Section 10(13A) read with Rule 2A. The exempt amount is the MINIMUM of three components: "
                                "(1) Actual HRA received from employer; "
                                "(2) Actual rent paid minus 10% of Salary (Basic + Dearness Allowance forming part of retirement benefits); "
                                "(3) 50% of Salary if residing in Mumbai, Delhi, Kolkata, or Chennai (metro cities), or 40% of Salary in non-metro cities."
                            ),
                        },
                        {
                            "type": "paragraph",
                            "text": (
                                "Note: If annual rent paid exceeds Rs. 1,00,000, the employee must report the landlord's PAN to claim HRA. "
                                "Under Section 24(b), interest on a housing loan for a self-occupied property is deductible up to Rs. 2,00,000 "
                                "per year under the Old Regime (provided construction completes within 5 years). Both HRA and Home Loan benefits "
                                "can be claimed simultaneously if the taxpayer genuinely lives in a rented house in another city or near workplace."
                            ),
                        },
                    ]
                },
            ],
        },
        {
            "filename": "Capital_Gains_and_Presumptive_Tax_Guide.pdf",
            "title": "Capital Gains (Sec 111A, 112A, 54) & Presumptive Tax (44AD / 44ADA)",
            "act": "Income-tax Act",
            "tax_year": "AY 2026-27",
            "pages": [
                {
                    "blocks": [
                        {"type": "section", "text": "Section 111A & Section 112A — Capital Gains on Equity & Mutual Funds"},
                        {
                            "type": "paragraph",
                            "text": (
                                "Post Finance (No. 2) Act 2024 (effective for transfers on or after 23 July 2024), capital gains taxation was "
                                "rationalized across asset classes. Listed equity shares and equity-oriented mutual funds (STT paid) held for "
                                "more than 12 months qualify as Long-Term Capital Assets; 12 months or less is Short-Term."
                            ),
                        },
                        {
                            "type": "table",
                            "rows": [
                                ["Asset Class", "LTCG Holding Period", "STCG Rate", "LTCG Rate"],
                                ["Listed Equity / Equity MF (STT paid)", "> 12 months", "20% (Sec 111A)", "12.5% above Rs. 1.25L (Sec 112A)"],
                                ["Immovable Property (Land / Building)", "> 24 months", "Slab Rate", "12.5% without indexation*"],
                                ["Unlisted Shares", "> 24 months", "Slab Rate", "12.5% without indexation"],
                                ["Physical Gold / Gold ETF", "> 24 months (>12m listed ETF)", "Slab Rate", "12.5% without indexation"],
                                ["Debt Mutual Funds (>65% debt, post Apr 2023)", "N/A (Sec 50AA)", "Slab Rate", "Slab Rate (deemed STCG)"],
                            ],
                        },
                        {
                            "type": "paragraph",
                            "text": (
                                "*Grandfathering option for Resident Individuals/HUFs on Property acquired before 23 July 2024: Taxpayer may choose "
                                "the LOWER tax between 12.5% without indexation and 20% with indexation (Section 112). Under Section 112A, "
                                "Rs. 1,25,000 of aggregate LTCG on listed equity/equity MF per financial year is exempt."
                            ),
                        },
                    ]
                },
                {
                    "blocks": [
                        {"type": "section", "text": "Section 54 & Section 54EC — Capital Gains Rollover Exemptions"},
                        {
                            "type": "paragraph",
                            "text": (
                                "Section 54 allows an individual or HUF selling a long-term residential house property to claim exemption on LTCG "
                                "(capped at Rs. 10 Crore) by purchasing another residential house in India within 1 year before or 2 years after transfer, "
                                "or constructing one within 3 years. Unutilized gains before ITR due date must be deposited in the Capital Gains Account Scheme (CGAS)."
                            ),
                        },
                        {
                            "type": "paragraph",
                            "text": (
                                "Section 54EC allows exemption on LTCG from land or building (up to Rs. 50,00,000 per financial year) by investing "
                                "the capital gain in specified 5-year bonds (NHAI, REC, PFC, IRFC) within 6 months of the date of transfer."
                            ),
                        },
                    ]
                },
                {
                    "blocks": [
                        {"type": "section", "text": "Section 44AD & Section 44ADA — Presumptive Taxation for Businesses & Freelancers"},
                        {
                            "type": "paragraph",
                            "text": (
                                "Section 44ADA is designed for resident specified professionals (software/IT consultants, doctors, lawyers, CAs, "
                                "architects, technical consultants) whose gross receipts do not exceed Rs. 50,00,000 (extended to Rs. 75,00,000 "
                                "if cash receipts do not exceed 5% of total receipts). Under Section 44ADA, 50% of gross receipts (or a higher "
                                "declared profit) is deemed taxable business/profession income, with no requirement to maintain detailed books u/s 44AA "
                                "or undergo tax audit u/s 44AB. Advance tax is payable in a single installment by 15 March."
                            ),
                        },
                        {
                            "type": "paragraph",
                            "text": (
                                "Section 44AD applies to eligible small businesses (resident individuals, HUFs, partnership firms excluding LLPs) "
                                "with turnover up to Rs. 2 Crore (extended to Rs. 3 Crore if cash receipts <= 5%). Presumptive profit is 6% on "
                                "digital/banking receipts and 8% on cash receipts."
                            ),
                        },
                    ]
                },
            ],
        },
        {
            "filename": "GST_Compliance_and_Registration_Guide.pdf",
            "title": "CGST Act — Registration Thresholds, ITC & Return Filing Guide",
            "act": "CGST Act",
            "tax_year": "AY 2026-27",
            "pages": [
                {
                    "blocks": [
                        {"type": "section", "text": "Section 22 & Section 24 — GST Registration Thresholds & Mandatory Registration"},
                        {
                            "type": "paragraph",
                            "text": (
                                "Under Section 22 of the CGST Act, 2017, a supplier must obtain GST registration if aggregate turnover in a financial year "
                                "exceeds Rs. 20,00,000 for services (Rs. 10,00,000 in special category states: Manipur, Mizoram, Nagaland, Tripura). "
                                "For exclusive suppliers of goods, the threshold is Rs. 40,00,000 in most states (Rs. 20,00,000 in special states)."
                            ),
                        },
                        {
                            "type": "paragraph",
                            "text": (
                                "Under Section 24, certain persons require MANDATORY GST registration regardless of turnover: inter-state taxable "
                                "suppliers of goods, e-commerce operators required to collect TCS u/s 52, persons supplying goods through e-commerce "
                                "operators (unless covered by small-supplier intra-state exemption), and persons liable to pay tax under Reverse Charge Mechanism (RCM). "
                                "Export of services/IT consulting to foreign clients is treated as zero-rated supply; registration is required above Rs. 20L "
                                "and an LUT (Letter of Undertaking) allows exporting without paying IGST upfront."
                            ),
                        },
                    ]
                },
                {
                    "blocks": [
                        {"type": "section", "text": "Section 16, Section 17(5) & GSTR Filing Timelines"},
                        {
                            "type": "paragraph",
                            "text": (
                                "Section 16 governs Input Tax Credit (ITC) eligibility: the recipient must possess a tax invoice, have received the "
                                "goods/services, the supplier must have paid tax and filed GSTR-1 so it reflects in GSTR-2B, and payment to the supplier "
                                "must be made within 180 days. Section 17(5) lists Blocked Credits where ITC cannot be claimed: motor vehicles for "
                                "personal/passenger transport (<=13 seats, with exceptions), food & beverages, club memberships, health insurance (unless "
                                "statutorily obligatory), and works contract for immovable property construction."
                            ),
                        },
                        {
                            "type": "table",
                            "rows": [
                                ["Return / Scheme", "Applicability", "Due Date"],
                                ["GSTR-1 (Monthly)", "Outward supplies (turnover > Rs. 5Cr or non-QRMP)", "11th of succeeding month"],
                                ["GSTR-3B (Monthly)", "Summary return & tax payment", "20th of succeeding month"],
                                ["QRMP Scheme", "Turnover up to Rs. 5Cr (Quarterly GSTR-1/3B)", "13th / 22nd or 24th post-quarter"],
                                ["CMP-08 (Composition Sec 10)", "Turnover up to Rs. 1.5Cr (goods) / Rs. 50L (services)", "18th post-quarter"],
                            ],
                        },
                    ]
                },
            ],
        },
    ]

    for spec in specs:
        pdf_path = sample_dir / spec["filename"]
        if not pdf_path.exists():
            _build_pdf(
                output_path=pdf_path,
                doc_title=spec["title"],
                subtitle=f"Reference Knowledge Base | {spec['act']} | {spec['tax_year']}",
                pages_content=spec["pages"],
            )

    return specs
