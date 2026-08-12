# combined_analysis.py
# Upload: PDF 1 + PDF 2 + Excel
# PDF 1 vs PDF 2 → Mapping
# Excel Questions vs PDF 1 + PDF 2 → Gap Analysis
# Combined PDF Report

from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import StreamingResponse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.colors import HexColor, white
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer,
    Table, TableStyle, HRFlowable, PageBreak
)
from reportlab.lib.enums import TA_CENTER
from io import BytesIO
from datetime import datetime
from typing import List
import pdfplumber
import openpyxl
import spacy
import io

router = APIRouter(prefix="/combined", tags=["Combined Mapping + Gap Analysis"])

nlp = spacy.load("en_core_web_sm")

CONTROL_KEYWORDS = [
    "shall", "must", "should", "required", "mandatory",
    "ensure", "establish", "maintain", "implement", "document",
    "review", "monitor", "assess", "control", "protect",
    "define", "develop", "manage", "apply", "perform",
    "restrict", "authorize", "encrypt", "audit", "verify"
]

# ─── Text Extraction ────────────────────────────────────────

def extract_pdf_text(file_bytes: bytes, filename: str) -> str:
    text = ""
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                try:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
                except:
                    continue
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Cannot read PDF '{filename}': {str(e)[:100]}")
    if not text.strip():
        raise HTTPException(status_code=400, detail=f"No text found in '{filename}'. Must be text-based PDF.")
    return text

def extract_excel_questions(file_bytes: bytes) -> List[dict]:
    questions = []
    try:
        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True)
        for sheet in wb.worksheets:
            rows = list(sheet.iter_rows(values_only=True))
            if not rows:
                continue
            # Find header row
            header = [str(c).strip().upper() if c else "" for c in rows[0]]
            code_col = next((i for i, h in enumerate(header) if "CODE" in h), None)
            cat_col = next((i for i, h in enumerate(header) if "CATEGORY" in h or "CAT" in h), None)
            q_col = next((i for i, h in enumerate(header) if "QUESTION" in h or "QUEST" in h), None)

            if q_col is None:
                # Try to find any column with long text
                q_col = 2 if len(header) > 2 else 0

            for row in rows[1:]:
                if not row or all(c is None for c in row):
                    continue
                q_text = str(row[q_col]).strip() if row[q_col] else ""
                if len(q_text) < 10 or q_text.upper() == "NONE" or q_text.upper() == "QUESTION":
                    continue
                questions.append({
                    "code": str(row[code_col]).strip() if code_col is not None and row[code_col] else f"Q{len(questions)+1}",
                    "category": str(row[cat_col]).strip() if cat_col is not None and row[cat_col] else "General",
                    "question": q_text
                })
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Cannot read Excel file: {str(e)[:100]}")

    if not questions:
        raise HTTPException(status_code=400, detail="No questions found in Excel file.")
    return questions

def extract_clauses(text: str) -> List[str]:
    doc = nlp(text)
    clauses = []
    for sent in doc.sents:
        sentence = sent.text.strip()
        if len(sentence.split()) < 5:
            continue
        if any(kw in sentence.lower() for kw in CONTROL_KEYWORDS):
            clauses.append(sentence)
    return clauses

# ─── TF-IDF Engine ──────────────────────────────────────────

def tfidf_similarity(query: str, candidates: List[str]) -> float:
    if not candidates:
        return 0.0
    try:
        vec = TfidfVectorizer(stop_words='english', ngram_range=(1, 2))
        all_texts = [query] + candidates
        mat = vec.fit_transform(all_texts)
        sims = cosine_similarity(mat[0:1], mat[1:])[0]
        return float(max(sims))
    except:
        return 0.0

def confidence_from_sim(sim: float) -> float:
    return round(min(0.5 + sim * 0.49, 0.99), 2)

COVERED_THRESHOLD = 0.65

# ─── Main Analysis ──────────────────────────────────────────

def run_mapping(pdf1_text: str, pdf2_text: str,
                pdf1_name: str, pdf2_name: str) -> dict:
    """PDF 1 vs PDF 2 clause mapping"""
    clauses1 = extract_clauses(pdf1_text)
    clauses2 = extract_clauses(pdf2_text)

    results = []
    both_covered = 0
    only_1 = 0
    only_2 = 0

    # Match each clause from PDF1 against PDF2
    for clause in clauses1[:40]:
        sim = tfidf_similarity(clause, clauses2)
        conf = confidence_from_sim(sim)
        covered = conf >= COVERED_THRESHOLD
        if covered:
            both_covered += 1
        else:
            only_1 += 1
        results.append({
            "source": pdf1_name,
            "clause": clause[:200],
            "best_match_conf": conf,
            "covered_in_other": covered,
            "status": "✅ Matched" if covered else "⚠️ Not found in " + pdf2_name
        })

    # Match each clause from PDF2 against PDF1
    for clause in clauses2[:40]:
        sim = tfidf_similarity(clause, clauses1)
        conf = confidence_from_sim(sim)
        covered = conf >= COVERED_THRESHOLD
        if not covered:
            only_2 += 1
        results.append({
            "source": pdf2_name,
            "clause": clause[:200],
            "best_match_conf": conf,
            "covered_in_other": covered,
            "status": "✅ Matched" if covered else "⚠️ Not found in " + pdf1_name
        })

    total = len(results)
    return {
        "pdf1_name": pdf1_name,
        "pdf2_name": pdf2_name,
        "total_clauses": total,
        "both_covered": both_covered,
        "only_in_pdf1": only_1,
        "only_in_pdf2": only_2,
        "coverage_score": f"{round((both_covered / max(len(clauses1), 1)) * 100, 1)}%",
        "results": results
    }

def run_gap_analysis(questions: List[dict],
                     pdf1_text: str, pdf2_text: str,
                     pdf1_name: str, pdf2_name: str) -> dict:
    """Excel questions vs PDF 1 + PDF 2"""
    clauses1 = extract_clauses(pdf1_text)
    clauses2 = extract_clauses(pdf2_text)

    analyzed = []
    covered_both = 0
    covered_pdf1_only = 0
    covered_pdf2_only = 0
    gap_count = 0

    categories = {}

    for q in questions[:100]:  # limit for performance
        sim1 = tfidf_similarity(q["question"], clauses1)
        sim2 = tfidf_similarity(q["question"], clauses2)
        conf1 = confidence_from_sim(sim1)
        conf2 = confidence_from_sim(sim2)
        in_pdf1 = conf1 >= COVERED_THRESHOLD
        in_pdf2 = conf2 >= COVERED_THRESHOLD

        if in_pdf1 and in_pdf2:
            status = "✅ Both"
            covered_both += 1
        elif in_pdf1:
            status = f"⚠️ Only {pdf1_name}"
            covered_pdf1_only += 1
        elif in_pdf2:
            status = f"⚠️ Only {pdf2_name}"
            covered_pdf2_only += 1
        else:
            status = "❌ Gap — Not Covered"
            gap_count += 1

        cat = q["category"]
        if cat not in categories:
            categories[cat] = {"total": 0, "covered": 0, "gaps": 0}
        categories[cat]["total"] += 1
        if in_pdf1 or in_pdf2:
            categories[cat]["covered"] += 1
        else:
            categories[cat]["gaps"] += 1

        analyzed.append({
            "code": q["code"],
            "category": q["category"],
            "question": q["question"],
            f"conf_{pdf1_name[:15]}": f"{round(conf1*100, 1)}%",
            f"conf_{pdf2_name[:15]}": f"{round(conf2*100, 1)}%",
            "in_pdf1": in_pdf1,
            "in_pdf2": in_pdf2,
            "status": status
        })

    total = len(analyzed)
    return {
        "total_questions": total,
        "covered_both": covered_both,
        "covered_pdf1_only": covered_pdf1_only,
        "covered_pdf2_only": covered_pdf2_only,
        "gaps": gap_count,
        "overall_coverage": f"{round(((covered_both + covered_pdf1_only + covered_pdf2_only) / max(total, 1)) * 100, 1)}%",
        "category_breakdown": categories,
        "details": analyzed
    }

# ─── PDF Report ─────────────────────────────────────────────

def build_pdf_report(mapping: dict, gap: dict,
                     pdf1_name: str, pdf2_name: str) -> BytesIO:
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4,
        rightMargin=0.7*inch, leftMargin=0.7*inch,
        topMargin=0.7*inch, bottomMargin=0.7*inch)

    DARK_BLUE = HexColor('#0A0F2E')
    CYAN = HexColor('#00D4FF')
    GREEN = HexColor('#22C55E')
    ORANGE = HexColor('#F59E0B')
    RED = HexColor('#EF4444')
    PURPLE = HexColor('#7C3AED')
    LIGHT_GRAY = HexColor('#F1F5F9')
    DARK_GRAY = HexColor('#334155')

    styles = getSampleStyleSheet()
    title_s = ParagraphStyle('T', parent=styles['Title'], fontSize=18,
        textColor=DARK_BLUE, spaceAfter=6, alignment=TA_CENTER, fontName='Helvetica-Bold')
    sub_s = ParagraphStyle('S', parent=styles['Normal'], fontSize=9,
        textColor=DARK_GRAY, spaceAfter=4, alignment=TA_CENTER)
    h2_s = ParagraphStyle('H2', parent=styles['Heading2'], fontSize=13,
        textColor=DARK_BLUE, spaceBefore=14, spaceAfter=6, fontName='Helvetica-Bold')
    h3_s = ParagraphStyle('H3', parent=styles['Heading3'], fontSize=11,
        textColor=PURPLE, spaceBefore=10, spaceAfter=4, fontName='Helvetica-Bold')
    normal_s = ParagraphStyle('N', parent=styles['Normal'], fontSize=8, textColor=DARK_GRAY)
    small_s = ParagraphStyle('SM', parent=styles['Normal'], fontSize=7, textColor=DARK_GRAY)

    def make_table(data, col_widths, header_color=DARK_BLUE):
        t = Table(data, colWidths=col_widths)
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), header_color),
            ('TEXTCOLOR', (0,0), (-1,0), white),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,-1), 7),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [white, LIGHT_GRAY]),
            ('GRID', (0,0), (-1,-1), 0.3, DARK_GRAY),
            ('TOPPADDING', (0,0), (-1,-1), 3),
            ('BOTTOMPADDING', (0,0), (-1,-1), 3),
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ]))
        return t

    story = []

    # ── Title ──
    story.append(Paragraph("Compliance Mapping & Gap Analysis Report", title_s))
    story.append(Paragraph(f"{pdf1_name}  |  {pdf2_name}", sub_s))
    story.append(Paragraph("University of Dhaka | PMICS Batch 4 | H-411 & H-392", sub_s))
    story.append(Paragraph(f"Generated: {datetime.now().strftime('%B %d, %Y at %I:%M %p')}", sub_s))
    story.append(HRFlowable(width="100%", thickness=2, color=CYAN, spaceAfter=10))

    # ── PART 1: MAPPING ──
    story.append(Paragraph("Part 1: Framework Mapping", h2_s))
    story.append(Paragraph(f"{pdf1_name} ↔ {pdf2_name}", h3_s))

    map_sum = [
        ["Metric", "Value"],
        ["Total Clauses Analyzed", str(mapping["total_clauses"])],
        ["Matched in Both Frameworks", str(mapping["both_covered"])],
        [f"Only in {pdf1_name}", str(mapping["only_in_pdf1"])],
        [f"Only in {pdf2_name}", str(mapping["only_in_pdf2"])],
        ["Coverage Score", mapping["coverage_score"]],
    ]
    story.append(make_table(map_sum, [3*inch, 3*inch]))
    story.append(Spacer(1, 8))

    # Mapping detail table
    story.append(Paragraph("Clause Mapping Details", h3_s))
    map_det = [["Source", "Clause", "Confidence", "Status"]]
    for r in mapping["results"][:50]:
        map_det.append([
            r["source"][:20],
            Paragraph(r["clause"][:120], small_s),
            r["best_match_conf"],
            r["status"]
        ])
    story.append(make_table(map_det, [1.0*inch, 3.6*inch, 0.8*inch, 1.4*inch]))
    story.append(PageBreak())

    # ── PART 2: GAP ANALYSIS ──
    story.append(Paragraph("Part 2: Gap Analysis", h2_s))
    story.append(Paragraph("Based on uploaded Excel questionnaire vs both PDF frameworks", h3_s))

    gap_sum = [
        ["Metric", "Value"],
        ["Total Questions Analyzed", str(gap["total_questions"])],
        ["Covered by Both PDFs", str(gap["covered_both"])],
        [f"Only in {pdf1_name}", str(gap["covered_pdf1_only"])],
        [f"Only in {pdf2_name}", str(gap["covered_pdf2_only"])],
        ["❌ Gaps (Not Covered)", str(gap["gaps"])],
        ["Overall Coverage", gap["overall_coverage"]],
    ]
    story.append(make_table(gap_sum, [3*inch, 3*inch], PURPLE))
    story.append(Spacer(1, 8))

    # Category breakdown
    if gap["category_breakdown"]:
        story.append(Paragraph("Gap Analysis by Category", h3_s))
        cat_data = [["Category", "Total Questions", "Covered", "Gaps", "Coverage %"]]
        for cat, vals in list(gap["category_breakdown"].items())[:20]:
            pct = round(vals["covered"] / max(vals["total"], 1) * 100, 1)
            cat_data.append([
                Paragraph(cat[:35], small_s),
                str(vals["total"]),
                str(vals["covered"]),
                str(vals["gaps"]),
                f"{pct}%"
            ])
        story.append(make_table(cat_data, [2.8*inch, 1*inch, 0.9*inch, 0.8*inch, 1*inch], PURPLE))
        story.append(Spacer(1, 8))

    # GAP detail table — only show gaps and partial
    story.append(Paragraph("Detailed Question Analysis", h3_s))
    p1_key = f"conf_{pdf1_name[:15]}"
    p2_key = f"conf_{pdf2_name[:15]}"
    gap_det = [["Code", "Category", "Question", pdf1_name[:12], pdf2_name[:12], "Status"]]
    for d in gap["details"][:80]:
        gap_det.append([
            d["code"],
            Paragraph(d["category"][:25], small_s),
            Paragraph(d["question"][:100], small_s),
            d.get(p1_key, "N/A"),
            d.get(p2_key, "N/A"),
            d["status"]
        ])
    story.append(make_table(gap_det,
        [0.5*inch, 1.0*inch, 2.8*inch, 0.7*inch, 0.7*inch, 1.1*inch], PURPLE))

    # Footer
    story.append(Spacer(1, 16))
    story.append(HRFlowable(width="100%", thickness=1, color=CYAN, spaceAfter=6))
    story.append(Paragraph(
        "Automated Regulatory Compliance Mapping System | University of Dhaka — PMICS Batch 4 | H-411 & H-392",
        sub_s))

    doc.build(story)
    buffer.seek(0)
    return buffer

# ─── Routes ─────────────────────────────────────────────────

@router.post("/analyze")
async def combined_analyze(
    pdf1: UploadFile = File(..., description="Framework PDF 1"),
    pdf2: UploadFile = File(..., description="Framework PDF 2"),
    excel: UploadFile = File(..., description="Gap Analysis Excel questionnaire")
):
    """
    Upload PDF 1 + PDF 2 + Excel questionnaire.
    Returns: mapping result + gap analysis result combined.
    """
    # Validate file types
    if not pdf1.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail=f"'{pdf1.filename}' must be a PDF")
    if not pdf2.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail=f"'{pdf2.filename}' must be a PDF")
    if not excel.filename.lower().endswith(('.xlsx', '.xls')):
        raise HTTPException(status_code=400, detail=f"'{excel.filename}' must be an Excel file")

    # Read files
    pdf1_bytes = await pdf1.read()
    pdf2_bytes = await pdf2.read()
    excel_bytes = await excel.read()

    # Extract content
    pdf1_text = extract_pdf_text(pdf1_bytes, pdf1.filename)
    pdf2_text = extract_pdf_text(pdf2_bytes, pdf2.filename)
    questions = extract_excel_questions(excel_bytes)

    pdf1_name = pdf1.filename.replace(".pdf", "")[:25]
    pdf2_name = pdf2.filename.replace(".pdf", "")[:25]

    # Run both analyses
    mapping_result = run_mapping(pdf1_text, pdf2_text, pdf1_name, pdf2_name)
    gap_result = run_gap_analysis(questions, pdf1_text, pdf2_text, pdf1_name, pdf2_name)

    return {
        "status": "success",
        "files": {
            "pdf1": pdf1.filename,
            "pdf2": pdf2.filename,
            "excel": excel.filename,
            "questions_loaded": len(questions)
        },
        "mapping": {
            "total_clauses": mapping_result["total_clauses"],
            "both_covered": mapping_result["both_covered"],
            "only_in_pdf1": mapping_result["only_in_pdf1"],
            "only_in_pdf2": mapping_result["only_in_pdf2"],
            "coverage_score": mapping_result["coverage_score"]
        },
        "gap_analysis": {
            "total_questions": gap_result["total_questions"],
            "covered_both": gap_result["covered_both"],
            "covered_pdf1_only": gap_result["covered_pdf1_only"],
            "covered_pdf2_only": gap_result["covered_pdf2_only"],
            "gaps": gap_result["gaps"],
            "overall_coverage": gap_result["overall_coverage"],
            "category_breakdown": gap_result["category_breakdown"]
        },
        "mapping_details": mapping_result["results"][:20],
        "gap_details": gap_result["details"][:20]
    }

@router.post("/report")
async def combined_report(
    pdf1: UploadFile = File(...),
    pdf2: UploadFile = File(...),
    excel: UploadFile = File(...)
):
    """Generate combined PDF report — Mapping + Gap Analysis"""
    pdf1_bytes = await pdf1.read()
    pdf2_bytes = await pdf2.read()
    excel_bytes = await excel.read()

    pdf1_text = extract_pdf_text(pdf1_bytes, pdf1.filename)
    pdf2_text = extract_pdf_text(pdf2_bytes, pdf2.filename)
    questions = extract_excel_questions(excel_bytes)

    pdf1_name = pdf1.filename.replace(".pdf", "")[:25]
    pdf2_name = pdf2.filename.replace(".pdf", "")[:25]

    mapping_result = run_mapping(pdf1_text, pdf2_text, pdf1_name, pdf2_name)
    gap_result = run_gap_analysis(questions, pdf1_text, pdf2_text, pdf1_name, pdf2_name)

    pdf_buffer = build_pdf_report(mapping_result, gap_result, pdf1_name, pdf2_name)

    filename = f"compliance_mapping_gap_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    return StreamingResponse(pdf_buffer, media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"})
