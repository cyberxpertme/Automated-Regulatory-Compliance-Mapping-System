# compare.py
# Dynamic Framework Comparison + Gap Analysis
# User selects 2 frameworks + inputs text → system compares → gap analysis → PDF

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.colors import HexColor, white
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.enums import TA_CENTER
from io import BytesIO
from datetime import datetime
import spacy
import json
import os

router = APIRouter(prefix="/compare", tags=["Dynamic Framework Comparison"])

nlp = spacy.load("en_core_web_sm")
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CONTROL_KEYWORDS = [
    "shall", "must", "should", "required", "mandatory",
    "ensure", "establish", "maintain", "implement", "document",
    "review", "monitor", "assess", "control", "protect",
    "define", "develop", "manage", "apply", "perform", "restrict",
    "authorize", "encrypt", "audit", "verify", "validate"
]

# All available frameworks
FRAMEWORKS = {
    "iso27001": {
        "name": "ISO 27001:2022",
        "file": "complete_iso_nist_mapping.json",
        "id_field": "source_control_id",
        "title_field": "source_control_title",
        "text_field": "source_control_text",
        "category_field": "source_category"
    },
    "pci_dss": {
        "name": "PCI-DSS v4.0",
        "file": "pci_dss_nist_mapping.json",
        "id_field": "source_control_id",
        "title_field": "source_control_title",
        "text_field": "source_control_text",
        "category_field": "source_category"
    },
    "nist_csf": {
        "name": "NIST CSF 2.0",
        "file": "nist_csf_controls.json",
        "is_list": True
    }
}

def load_framework_controls(fw_id: str):
    fw = FRAMEWORKS.get(fw_id)
    if not fw:
        raise HTTPException(status_code=404, detail=f"Framework '{fw_id}' not supported")

    filepath = os.path.join(BASE_DIR, "mappings", fw["file"])
    with open(filepath) as f:
        data = json.load(f)

    if fw.get("is_list"):
        return [{"id": c["id"], "title": c["title"], "text": c["title"], "function": c.get("function", "")} for c in data["controls"]]
    else:
        return [
            {
                "id": v[fw["id_field"]],
                "title": v[fw["title_field"]],
                "text": v.get(fw["text_field"], v[fw["title_field"]]),
                "category": v.get(fw["category_field"], "")
            }
            for v in data.values()
        ]

def extract_clauses_from_text(text: str):
    doc = nlp(text)
    clauses = []
    for i, sent in enumerate(doc.sents):
        sentence = sent.text.strip()
        if len(sentence.split()) < 4:
            continue
        sentence_lower = sentence.lower()
        matched = [kw for kw in CONTROL_KEYWORDS if kw in sentence_lower]
        if matched:
            clauses.append({
                "id": f"INPUT_CLAUSE_{i+1}",
                "text": sentence,
                "keywords": matched
            })
    return clauses

def tfidf_best_match(query_text: str, candidates: list, top_n: int = 1):
    candidate_texts = [c["text"] for c in candidates]
    all_texts = [query_text] + candidate_texts
    try:
        vec = TfidfVectorizer(stop_words='english', ngram_range=(1, 2))
        mat = vec.fit_transform(all_texts)
        sims = cosine_similarity(mat[0:1], mat[1:])[0]
        top_indices = sims.argsort()[::-1][:top_n]
        results = []
        for idx in top_indices:
            score = float(sims[idx])
            confidence = round(min(0.5 + score * 0.49, 0.99), 2)
            results.append({
                "matched_id": candidates[idx]["id"],
                "matched_title": candidates[idx]["title"],
                "matched_text": candidates[idx]["text"],
                "confidence": confidence,
                "confidence_percent": f"{round(confidence * 100, 1)}%"
            })
        return results
    except:
        return []

# ─── Schemas ───────────────────────────────────────────────

class CompareRequest(BaseModel):
    framework_a: str        # e.g. "iso27001"
    framework_b: str        # e.g. "pci_dss"
    user_input: str         # free text the user typed
    top_n: int = 3

# ─── Routes ────────────────────────────────────────────────

@router.get("/frameworks")
def list_frameworks():
    return {
        "available_frameworks": [
            {"id": k, "name": v["name"]} for k, v in FRAMEWORKS.items()
        ]
    }

@router.post("/analyze")
def analyze_and_compare(body: CompareRequest):
    """
    Core endpoint:
    1. Extract clauses from user input
    2. Match each clause against Framework A controls
    3. Match each clause against Framework B controls
    4. Compute gap: what is covered in A but NOT in B (and vice versa)
    5. Return full analysis
    """
    if body.framework_a == body.framework_b:
        raise HTTPException(status_code=400, detail="Please select two different frameworks")

    fw_a_controls = load_framework_controls(body.framework_a)
    fw_b_controls = load_framework_controls(body.framework_b)

    fw_a_name = FRAMEWORKS[body.framework_a]["name"]
    fw_b_name = FRAMEWORKS[body.framework_b]["name"]

    # Step 1: Extract clauses from user input
    input_clauses = extract_clauses_from_text(body.user_input)

    if not input_clauses:
        raise HTTPException(
            status_code=400,
            detail="No compliance clauses detected in your input. Try text containing: shall, must, ensure, implement, review, etc."
        )

    # Step 2 & 3: Match each clause to both frameworks
    clause_results = []
    covered_in_a = []
    covered_in_b = []
    gaps_in_b = []     # covered in A but not well in B
    gaps_in_a = []     # covered in B but not well in A

    HIGH_CONF = 0.72   # threshold for "covered"

    for clause in input_clauses:
        match_a = tfidf_best_match(clause["text"], fw_a_controls, top_n=1)
        match_b = tfidf_best_match(clause["text"], fw_b_controls, top_n=1)

        best_a = match_a[0] if match_a else None
        best_b = match_b[0] if match_b else None

        conf_a = best_a["confidence"] if best_a else 0
        conf_b = best_b["confidence"] if best_b else 0

        covered_a = conf_a >= HIGH_CONF
        covered_b = conf_b >= HIGH_CONF

        if covered_a:
            covered_in_a.append(clause["id"])
        if covered_b:
            covered_in_b.append(clause["id"])

        # Gap: covered in A but NOT in B
        if covered_a and not covered_b:
            gaps_in_b.append({
                "clause": clause["text"],
                "covered_by_a": best_a["matched_title"],
                "conf_a": best_a["confidence_percent"],
                "gap_in_b": best_b["matched_title"] if best_b else "No match",
                "conf_b": best_b["confidence_percent"] if best_b else "0%",
                "gap_description": f"This requirement is addressed in {fw_a_name} ({best_a['matched_id']}) but has insufficient coverage in {fw_b_name}"
            })

        # Gap: covered in B but NOT in A
        if covered_b and not covered_a:
            gaps_in_a.append({
                "clause": clause["text"],
                "covered_by_b": best_b["matched_title"],
                "conf_b": best_b["confidence_percent"],
                "gap_in_a": best_a["matched_title"] if best_a else "No match",
                "conf_a": best_a["confidence_percent"] if best_a else "0%",
                "gap_description": f"This requirement is addressed in {fw_b_name} ({best_b['matched_id']}) but has insufficient coverage in {fw_a_name}"
            })

        clause_results.append({
            "clause_id": clause["id"],
            "clause_text": clause["text"],
            "keywords_detected": clause["keywords"],
            fw_a_name: {
                "matched_control": best_a["matched_id"] if best_a else "N/A",
                "matched_title": best_a["matched_title"] if best_a else "N/A",
                "confidence": best_a["confidence_percent"] if best_a else "0%",
                "covered": covered_a
            },
            fw_b_name: {
                "matched_control": best_b["matched_id"] if best_b else "N/A",
                "matched_title": best_b["matched_title"] if best_b else "N/A",
                "confidence": best_b["confidence_percent"] if best_b else "0%",
                "covered": covered_b
            },
            "both_covered": covered_a and covered_b,
            "gap": (not covered_a or not covered_b)
        })

    total = len(input_clauses)
    both_covered = sum(1 for r in clause_results if r["both_covered"])
    only_a = len(gaps_in_b)
    only_b = len(gaps_in_a)
    neither = total - both_covered - only_a - only_b

    return {
        "framework_a": {"id": body.framework_a, "name": fw_a_name},
        "framework_b": {"id": body.framework_b, "name": fw_b_name},
        "input_summary": {
            "total_clauses_extracted": total,
            "both_frameworks_covered": both_covered,
            "only_in_framework_a": only_a,
            "only_in_framework_b": only_b,
            "neither_covered": neither,
            "coverage_score_a": f"{round(len(covered_in_a)/total*100, 1)}%",
            "coverage_score_b": f"{round(len(covered_in_b)/total*100, 1)}%"
        },
        "gap_analysis": {
            f"gaps_in_{body.framework_b}": gaps_in_b,
            f"gaps_in_{body.framework_a}": gaps_in_a
        },
        "clause_details": clause_results
    }

@router.post("/report")
def generate_comparison_report(body: CompareRequest):
    """Generate PDF report from the comparison analysis"""

    result = analyze_and_compare(body)

    fw_a_name = result["framework_a"]["name"]
    fw_b_name = result["framework_b"]["name"]
    summary = result["input_summary"]
    gap_analysis = result["gap_analysis"]
    clauses = result["clause_details"]

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4,
        rightMargin=0.75*inch, leftMargin=0.75*inch,
        topMargin=0.75*inch, bottomMargin=0.75*inch)

    DARK_BLUE = HexColor('#0A0F2E')
    CYAN = HexColor('#00D4FF')
    GREEN = HexColor('#22C55E')
    ORANGE = HexColor('#F59E0B')
    RED = HexColor('#EF4444')
    LIGHT_GRAY = HexColor('#F1F5F9')
    DARK_GRAY = HexColor('#334155')

    styles = getSampleStyleSheet()
    title_s = ParagraphStyle('T', parent=styles['Title'], fontSize=18,
        textColor=DARK_BLUE, spaceAfter=6, alignment=TA_CENTER, fontName='Helvetica-Bold')
    sub_s = ParagraphStyle('S', parent=styles['Normal'], fontSize=10,
        textColor=DARK_GRAY, spaceAfter=4, alignment=TA_CENTER)
    h2_s = ParagraphStyle('H2', parent=styles['Heading2'], fontSize=13,
        textColor=DARK_BLUE, spaceBefore=14, spaceAfter=6, fontName='Helvetica-Bold')
    normal_s = ParagraphStyle('N', parent=styles['Normal'], fontSize=9, textColor=DARK_GRAY)

    story = []

    story.append(Paragraph("Framework Gap Analysis Report", title_s))
    story.append(Paragraph(f"{fw_a_name}  vs  {fw_b_name}", sub_s))
    story.append(Paragraph("University of Dhaka | PMICS Batch 4 | H-411 & H-392", sub_s))
    story.append(Paragraph(f"Generated: {datetime.now().strftime('%B %d, %Y at %I:%M %p')}", sub_s))
    story.append(HRFlowable(width="100%", thickness=2, color=CYAN, spaceAfter=14))

    # Executive Summary
    story.append(Paragraph("Executive Summary", h2_s))
    sum_data = [
        ["Metric", "Value"],
        ["Framework A (Source)", fw_a_name],
        ["Framework B (Target)", fw_b_name],
        ["Total Clauses Analyzed", str(summary["total_clauses_extracted"])],
        ["Covered by Both Frameworks", str(summary["both_frameworks_covered"])],
        [f"Only in {fw_a_name}", str(summary["only_in_framework_a"])],
        [f"Only in {fw_b_name}", str(summary["only_in_framework_b"])],
        [f"Coverage Score — {fw_a_name}", summary["coverage_score_a"]],
        [f"Coverage Score — {fw_b_name}", summary["coverage_score_b"]],
    ]
    t = Table(sum_data, colWidths=[3.5*inch, 3*inch])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), DARK_BLUE),
        ('TEXTCOLOR', (0,0), (-1,0), white),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 9),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [white, LIGHT_GRAY]),
        ('GRID', (0,0), (-1,-1), 0.5, DARK_GRAY),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
    ]))
    story.append(t)
    story.append(Spacer(1, 12))

    # Gap Analysis
    gaps_b = gap_analysis.get(f"gaps_in_{body.framework_b}", [])
    gaps_a = gap_analysis.get(f"gaps_in_{body.framework_a}", [])

    if gaps_b:
        story.append(Paragraph(f"Gaps in {fw_b_name} (covered by {fw_a_name} but not {fw_b_name})", h2_s))
        gap_data = [["Clause", f"{fw_a_name} Control", f"{fw_b_name} Coverage", "Gap Description"]]
        for g in gaps_b:
            gap_data.append([
                Paragraph(g["clause"][:80], normal_s),
                Paragraph(f"{g['covered_by_a']} ({g['conf_a']})", normal_s),
                Paragraph(f"{g['gap_in_b']} ({g['conf_b']})", normal_s),
                Paragraph(g["gap_description"], normal_s)
            ])
        gt = Table(gap_data, colWidths=[1.8*inch, 1.6*inch, 1.6*inch, 1.8*inch])
        gt.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), HexColor('#7C3AED')),
            ('TEXTCOLOR', (0,0), (-1,0), white),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,-1), 7),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [white, HexColor('#FEF3C7')]),
            ('GRID', (0,0), (-1,-1), 0.3, DARK_GRAY),
            ('TOPPADDING', (0,0), (-1,-1), 4),
            ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ]))
        story.append(gt)
        story.append(Spacer(1, 12))

    if gaps_a:
        story.append(Paragraph(f"Gaps in {fw_a_name} (covered by {fw_b_name} but not {fw_a_name})", h2_s))
        gap_data2 = [["Clause", f"{fw_b_name} Control", f"{fw_a_name} Coverage", "Gap Description"]]
        for g in gaps_a:
            gap_data2.append([
                Paragraph(g["clause"][:80], normal_s),
                Paragraph(f"{g['covered_by_b']} ({g['conf_b']})", normal_s),
                Paragraph(f"{g['gap_in_a']} ({g['conf_a']})", normal_s),
                Paragraph(g["gap_description"], normal_s)
            ])
        gt2 = Table(gap_data2, colWidths=[1.8*inch, 1.6*inch, 1.6*inch, 1.8*inch])
        gt2.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), HexColor('#DC2626')),
            ('TEXTCOLOR', (0,0), (-1,0), white),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,-1), 7),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [white, HexColor('#FEE2E2')]),
            ('GRID', (0,0), (-1,-1), 0.3, DARK_GRAY),
            ('TOPPADDING', (0,0), (-1,-1), 4),
            ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ]))
        story.append(gt2)
        story.append(Spacer(1, 12))

    # Full clause detail table
    story.append(Paragraph("Complete Clause Analysis", h2_s))
    detail_data = [["Clause", f"{fw_a_name}", f"{fw_b_name}", "Both?"]]
    for c in clauses:
        a_info = c[fw_a_name]
        b_info = c[fw_b_name]
        detail_data.append([
            Paragraph(c["clause_text"][:70], normal_s),
            Paragraph(f"{a_info['matched_control']}\n{a_info['confidence']}", normal_s),
            Paragraph(f"{b_info['matched_control']}\n{b_info['confidence']}", normal_s),
            "✅" if c["both_covered"] else "⚠️ Gap"
        ])
    dt = Table(detail_data, colWidths=[2.5*inch, 1.8*inch, 1.8*inch, 0.7*inch])
    dt.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), DARK_BLUE),
        ('TEXTCOLOR', (0,0), (-1,0), white),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 7),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [white, LIGHT_GRAY]),
        ('GRID', (0,0), (-1,-1), 0.3, DARK_GRAY),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
    ]))
    story.append(dt)

    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=1, color=CYAN, spaceAfter=6))
    story.append(Paragraph(
        "Automated Regulatory Compliance Mapping System | University of Dhaka — PMICS Batch 4 | H-411 & H-392",
        sub_s))

    doc.build(story)
    buffer.seek(0)
    filename = f"gap_analysis_{body.framework_a}_vs_{body.framework_b}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    return StreamingResponse(buffer, media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"})
