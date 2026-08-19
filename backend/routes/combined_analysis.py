from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import StreamingResponse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from reportlab.lib.pagesizes import A4, landscape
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
import pdfplumber, openpyxl, spacy, io

router = APIRouter(prefix="/combined", tags=["Combined Mapping + Gap Analysis"])
nlp = spacy.load("en_core_web_sm")

KEYWORDS = [
    "shall","must","should","required","mandatory","ensure","establish",
    "maintain","implement","document","review","monitor","assess","control",
    "protect","define","develop","manage","apply","restrict","authorize","encrypt","audit"
]
THRESHOLD = 0.55

DARK_NAVY   = HexColor('#0A1628')
MID_NAVY    = HexColor('#0F2044')
LIGHT_NAVY  = HexColor('#1E3A5F')
ROW_DARK    = HexColor('#111C30')
CYAN        = HexColor('#00D4FF')
TEAL        = HexColor('#00B4A6')
GREEN       = HexColor('#22C55E')
GREEN_BG    = HexColor('#0A2010')
ORANGE      = HexColor('#F59E0B')
ORANGE_BG   = HexColor('#1A1200')
RED         = HexColor('#EF4444')
RED_BG      = HexColor('#2A0808')
PURPLE      = HexColor('#7C3AED')
LIGHT_PURPLE= HexColor('#A78BFA')
GRAY        = HexColor('#94A3B8')
LIGHT_GRAY  = HexColor('#CBD5E1')
DARK_GRAY   = HexColor('#334155')
WHITE       = white

def extract_pdf_text(file_bytes, filename):
    text = ""
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                try:
                    t = page.extract_text()
                    if t: text += t + "\n"
                except: continue
    except Exception as e:
        raise HTTPException(400, detail=f"Cannot read '{filename}': {str(e)[:100]}")
    if not text.strip():
        raise HTTPException(400, detail=f"No readable text in '{filename}'. Use text-based PDF.")
    return text

def extract_excel_questions(file_bytes):
    questions = []
    try:
        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True)
        for sheet in wb.worksheets:
            rows = list(sheet.iter_rows(values_only=True))
            if not rows: continue
            header = [str(c).strip().upper() if c else "" for c in rows[0]]
            code_col = next((i for i,h in enumerate(header) if "CODE" in h), None)
            cat_col  = next((i for i,h in enumerate(header) if "CATEGORY" in h or "CAT" in h), None)
            q_col    = next((i for i,h in enumerate(header) if "QUESTION" in h), None)
            if q_col is None: q_col = 2 if len(header) > 2 else 0
            for row in rows[1:]:
                if not row or all(c is None for c in row): continue
                q = str(row[q_col]).strip() if row[q_col] else ""
                if len(q) < 10 or q.upper() in ("NONE","QUESTION","N/A"): continue
                questions.append({
                    "code":     str(row[code_col]).strip() if code_col is not None and row[code_col] else f"Q{len(questions)+1}",
                    "category": str(row[cat_col]).strip()  if cat_col  is not None and row[cat_col]  else "General",
                    "question": q
                })
    except Exception as e:
        raise HTTPException(400, detail=f"Cannot read Excel: {str(e)[:100]}")
    if not questions:
        raise HTTPException(400, detail="No questions found. Check column headers: Code, Category, Question")
    return questions

def extract_clauses(text):
    doc = nlp(text)
    return [s.text.strip() for s in doc.sents
            if len(s.text.split()) >= 5
            and any(k in s.text.lower() for k in KEYWORDS)]

def tfidf_sim(query, candidates):
    if not candidates: return 0.0
    try:
        v = TfidfVectorizer(stop_words='english', ngram_range=(1,2))
        m = v.fit_transform([query]+candidates)
        return float(max(cosine_similarity(m[0:1], m[1:])[0]))
    except: return 0.0

def conf(s): return round(min(0.5 + s * 0.49, 0.99), 2)

def run_mapping(t1, t2, n1, n2):
    c1 = extract_clauses(t1)
    c2 = extract_clauses(t2)

    # PDF1 clauses matched against PDF2
    pdf1_results = []
    for clause in c1[:50]:
        cv = conf(tfidf_sim(clause, c2))
        matched = cv >= THRESHOLD
        pdf1_results.append({
            "source": n1,
            "clause": clause[:400],
            "confidence": cv,
            "covered": matched
        })

    # PDF2 clauses matched against PDF1
    pdf2_results = []
    for clause in c2[:50]:
        cv = conf(tfidf_sim(clause, c1))
        matched = cv >= THRESHOLD
        pdf2_results.append({
            "source": n2,
            "clause": clause[:400],
            "confidence": cv,
            "covered": matched
        })

    all_results = pdf1_results + pdf2_results

    # ── CONSISTENT statistics ──────────────────────────────
    total_pdf1 = len(pdf1_results)
    total_pdf2 = len(pdf2_results)
    total_all  = total_pdf1 + total_pdf2

    matched_pdf1 = sum(1 for r in pdf1_results if r["covered"])   # PDF1 clauses found in PDF2
    matched_pdf2 = sum(1 for r in pdf2_results if r["covered"])   # PDF2 clauses found in PDF1

    only_pdf1  = total_pdf1 - matched_pdf1   # in PDF1, not found in PDF2
    only_pdf2  = total_pdf2 - matched_pdf2   # in PDF2, not found in PDF1
    both_count = matched_pdf1                 # clauses from PDF1 that matched PDF2

    # Coverage = matched PDF1 clauses / total PDF1 clauses
    coverage_pct = round(matched_pdf1 / max(total_pdf1, 1) * 100, 1)

    # Verify: both + only_pdf1 + only_pdf2 must equal total
    # both_count + only_pdf1 = total_pdf1 ✅
    # matched_pdf2 + only_pdf2 = total_pdf2 ✅

    return {
        "n1": n1, "n2": n2,
        "total_pdf1_clauses": total_pdf1,
        "total_pdf2_clauses": total_pdf2,
        "total_all_clauses": total_all,
        "matched_in_pdf2": matched_pdf1,   # PDF1 clauses found in PDF2
        "matched_in_pdf1": matched_pdf2,   # PDF2 clauses found in PDF1
        "only_pdf1": only_pdf1,
        "only_pdf2": only_pdf2,
        "coverage_pct": f"{coverage_pct}%",
        "results": all_results
    }

def run_gap(questions, t1, t2, n1, n2):
    c1 = extract_clauses(t1)
    c2 = extract_clauses(t2)
    analyzed, cats = [], {}
    cb = cp1 = cp2 = gaps = 0

    for q in questions[:150]:
        v1 = conf(tfidf_sim(q["question"], c1))
        v2 = conf(tfidf_sim(q["question"], c2))
        in1 = v1 >= THRESHOLD
        in2 = v2 >= THRESHOLD

        if in1 and in2:   status = "✅ Both Covered"; cb  += 1
        elif in1:          status = f"⚠️ Only {n1}";  cp1 += 1
        elif in2:          status = f"⚠️ Only {n2}";  cp2 += 1
        else:              status = "❌ Gap";           gaps+= 1

        cat = q["category"]
        if cat not in cats:
            cats[cat] = {"total":0,"covered_both":0,"partial":0,"gaps":0}
        cats[cat]["total"] += 1
        if in1 and in2:   cats[cat]["covered_both"] += 1
        elif in1 or in2:  cats[cat]["partial"]      += 1
        else:             cats[cat]["gaps"]          += 1

        analyzed.append({
            "code": q["code"],
            "category": q["category"],
            "question": q["question"],
            "status": status
        })

    total = len(analyzed)
    # ── CONSISTENT gap statistics ─────────────────────────
    # total = cb + cp1 + cp2 + gaps  ← always true
    covered_any = cb + cp1 + cp2
    coverage_pct = round(covered_any / max(total, 1) * 100, 1)

    # Category coverage %
    for cat in cats:
        v = cats[cat]
        v["coverage_pct"] = round((v["covered_both"] + v["partial"]) / max(v["total"], 1) * 100, 1)

    return {
        "total": total,
        "covered_both": cb,
        "covered_pdf1_only": cp1,
        "covered_pdf2_only": cp2,
        "gaps": gaps,
        "covered_any": covered_any,
        "coverage_pct": f"{coverage_pct}%",
        # verify: cb + cp1 + cp2 + gaps == total
        "verify_sum": cb + cp1 + cp2 + gaps,
        "cats": cats,
        "details": analyzed
    }

def build_report(mapping, gap, n1, n2):
    buffer = BytesIO()
    PW = landscape(A4)[0] - 1.2*inch
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4),
        rightMargin=0.6*inch, leftMargin=0.6*inch,
        topMargin=0.6*inch, bottomMargin=0.6*inch)

    styles = getSampleStyleSheet()
    def S(name, **kw): return ParagraphStyle(name, parent=styles['Normal'], **kw)

    title_s = S('TT', fontSize=20, textColor=WHITE,        alignment=TA_CENTER, fontName='Helvetica-Bold', spaceAfter=4)
    sub_s   = S('SS', fontSize=9,  textColor=CYAN,         alignment=TA_CENTER, spaceAfter=2)
    date_s  = S('DS', fontSize=8,  textColor=GRAY,         alignment=TA_CENTER, spaceAfter=0)
    h2_s    = S('H2', fontSize=14, textColor=CYAN,         fontName='Helvetica-Bold', spaceBefore=10, spaceAfter=6)
    h3_s    = S('H3', fontSize=10, textColor=LIGHT_PURPLE, fontName='Helvetica-Bold', spaceBefore=6,  spaceAfter=4)
    cell_s  = S('CS', fontSize=7.5,textColor=LIGHT_GRAY,   leading=10)
    src_s   = S('SR', fontSize=7.5,textColor=CYAN,         fontName='Helvetica-Bold', leading=10)
    hdr_s   = S('HS', fontSize=8,  textColor=WHITE,        fontName='Helvetica-Bold')
    foot_s  = S('FS', fontSize=7,  textColor=GRAY,         alignment=TA_CENTER)
    note_s  = S('NS', fontSize=7.5,textColor=ORANGE,       leading=10)

    def HR(color=CYAN, thick=1.5):
        return HRFlowable(width="100%", thickness=thick, color=color, spaceAfter=8, spaceBefore=4)

    story = []

    # ── COVER ────────────────────────────────────────────
    hdr_data = [[Paragraph("Compliance Mapping &amp; Gap Analysis Report", title_s)]]
    hdr_t = Table(hdr_data, colWidths=[PW])
    hdr_t.setStyle(TableStyle([
        ('BACKGROUND',   (0,0),(-1,-1), DARK_NAVY),
        ('TOPPADDING',   (0,0),(-1,-1), 22),
        ('BOTTOMPADDING',(0,0),(-1,-1), 22),
        ('LEFTPADDING',  (0,0),(-1,-1), 10),
        ('RIGHTPADDING', (0,0),(-1,-1), 10),
    ]))
    story.append(hdr_t)
    story.append(Spacer(1,4))
    story.append(Paragraph(f"<b>{n1}</b>  vs  <b>{n2}</b>", sub_s))
    story.append(Paragraph("Automated Regulatory Compliance Mapping System", sub_s))
    story.append(Paragraph("University of Dhaka | PMICS Batch 4 | H-411 &amp; H-392", sub_s))
    story.append(Paragraph(f"Generated: {datetime.now().strftime('%B %d, %Y  %I:%M %p')}", date_s))
    story.append(HR(CYAN, 2))

    # ── CONSISTENT SUMMARY STATS ─────────────────────────
    def stat_box(label, value, color, sub=""):
        rows = [[Paragraph(str(value), S('V', fontSize=20, textColor=color,
                    fontName='Helvetica-Bold', alignment=TA_CENTER))],
                [Paragraph(label, S('L', fontSize=6.5, textColor=GRAY, alignment=TA_CENTER))]]
        if sub:
            rows.append([Paragraph(sub, S('SB', fontSize=6, textColor=color, alignment=TA_CENTER))])
        t = Table(rows, colWidths=[PW/9])
        t.setStyle(TableStyle([
            ('BACKGROUND',   (0,0),(-1,-1), MID_NAVY),
            ('TOPPADDING',   (0,0),(-1,-1), 8),
            ('BOTTOMPADDING',(0,0),(-1,-1), 8),
            ('BOX',          (0,0),(-1,-1), 0.5, DARK_GRAY),
        ]))
        return t

    stats_row = Table([[
        stat_box(f"Clauses\n{n1[:10]}", mapping["total_pdf1_clauses"],  CYAN),
        stat_box(f"Clauses\n{n2[:10]}", mapping["total_pdf2_clauses"],  CYAN),
        stat_box("Matched\nIn PDF2", mapping["matched_in_pdf2"],         GREEN),
        stat_box("Matched\nIn PDF1", mapping["matched_in_pdf1"],         GREEN),
        stat_box(f"Only\n{n1[:10]}", mapping["only_pdf1"],               ORANGE),
        stat_box(f"Only\n{n2[:10]}", mapping["only_pdf2"],               ORANGE),
        stat_box("Mapping\nCoverage",  mapping["coverage_pct"],          GREEN),
        stat_box("Questions\nAnalyzed",gap["total"],                     LIGHT_PURPLE),
        stat_box("Gap\nCoverage",      gap["coverage_pct"],              GREEN if float(gap["coverage_pct"].replace("%","")) >= 80 else ORANGE),
    ]], colWidths=[PW/9]*9)
    stats_row.setStyle(TableStyle([
        ('ALIGN',  (0,0),(-1,-1), 'CENTER'),
        ('VALIGN', (0,0),(-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0),(-1,-1), 2),
        ('RIGHTPADDING',(0,0),(-1,-1), 2),
    ]))
    story.append(stats_row)

    # ── STATS VERIFICATION NOTE ──────────────────────────
    verify_note = (
        f"✔ Mapping verification: {n1} ({mapping['total_pdf1_clauses']} clauses) — "
        f"Matched {mapping['matched_in_pdf2']} + Only-in-{n1[:10]} {mapping['only_pdf1']} "
        f"= {mapping['matched_in_pdf2'] + mapping['only_pdf1']} ✓ | "
        f"Gap verification: Both({gap['covered_both']}) + Only-PDF1({gap['covered_pdf1_only']}) "
        f"+ Only-PDF2({gap['covered_pdf2_only']}) + Gaps({gap['gaps']}) "
        f"= {gap['verify_sum']} of {gap['total']} ✓"
    )
    story.append(Spacer(1,4))
    story.append(Paragraph(verify_note, note_s))
    story.append(Spacer(1,6))

    # ════════════════════════════════════════════════════
    # PART 1 — MAPPING
    # ════════════════════════════════════════════════════
    story.append(HR(TEAL, 1))
    story.append(Paragraph("Part 1 — Framework Clause Mapping", h2_s))
    story.append(Paragraph(
        f"Compliance clauses extracted from <b>{n1}</b> and <b>{n2}</b> using spaCy NLP. "
        f"Each clause from PDF1 matched against PDF2 clauses using TF-IDF cosine similarity "
        f"(threshold = {THRESHOLD}). "
        f"<b>Green rows</b> = match found | <b>Amber rows</b> = clause unique to that framework. "
        f"Note: This system identifies potentially related controls — it is a decision-support "
        f"mechanism, not a replacement for expert compliance judgment.", h3_s))
    story.append(Spacer(1,4))

    # Summary table
    sum_data = [
        ["Metric", f"{n1}", f"{n2}"],
        ["Total Clauses Extracted",    str(mapping["total_pdf1_clauses"]), str(mapping["total_pdf2_clauses"])],
        ["Matched in Other Framework", str(mapping["matched_in_pdf2"]),    str(mapping["matched_in_pdf1"])],
        ["Unique (not found in other)",str(mapping["only_pdf1"]),          str(mapping["only_pdf2"])],
        ["Coverage Score",             mapping["coverage_pct"],            f"{round(mapping['matched_in_pdf1']/max(mapping['total_pdf2_clauses'],1)*100,1)}%"],
    ]
    sum_t = Table(sum_data, colWidths=[PW*0.4, PW*0.3, PW*0.3])
    sum_t.setStyle(TableStyle([
        ('BACKGROUND',   (0,0),(-1,0),  LIGHT_NAVY),
        ('FONTSIZE',     (0,0),(-1,-1), 8),
        ('FONTNAME',     (0,0),(-1,0),  'Helvetica-Bold'),
        ('TEXTCOLOR',    (0,0),(-1,0),  WHITE),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[MID_NAVY, ROW_DARK]),
        ('TEXTCOLOR',    (0,1),(-1,-1), LIGHT_GRAY),
        ('GRID',         (0,0),(-1,-1), 0.3, HexColor('#1E3A5F')),
        ('TOPPADDING',   (0,0),(-1,-1), 5),
        ('BOTTOMPADDING',(0,0),(-1,-1), 5),
        ('LEFTPADDING',  (0,0),(-1,-1), 8),
        ('ALIGN',        (1,0),(-1,-1), 'CENTER'),
    ]))
    story.append(sum_t)
    story.append(Spacer(1,8))

    # Mapping detail — Framework + Clause (2 columns)
    story.append(Paragraph("Detailed Clause Mapping", h3_s))
    map_rows = [[Paragraph("Framework", hdr_s), Paragraph("Extracted Compliance Clause", hdr_s)]]
    for r in mapping["results"]:
        map_rows.append([Paragraph(r["source"], src_s), Paragraph(r["clause"], cell_s)])
    map_t = Table(map_rows, colWidths=[PW*0.17, PW*0.83])
    map_ts = [
        ('BACKGROUND',   (0,0),(-1,0),  LIGHT_NAVY),
        ('FONTSIZE',     (0,0),(-1,-1), 7.5),
        ('GRID',         (0,0),(-1,-1), 0.3, HexColor('#1E3A5F')),
        ('TOPPADDING',   (0,0),(-1,-1), 5),
        ('BOTTOMPADDING',(0,0),(-1,-1), 5),
        ('LEFTPADDING',  (0,0),(-1,-1), 7),
        ('RIGHTPADDING', (0,0),(-1,-1), 7),
        ('VALIGN',       (0,0),(-1,-1), 'TOP'),
    ]
    for i, r in enumerate(mapping["results"], start=1):
        map_ts.append(('BACKGROUND', (0,i),(-1,i), GREEN_BG if r["covered"] else ORANGE_BG))
    map_t.setStyle(TableStyle(map_ts))
    story.append(map_t)
    story.append(PageBreak())

    # ════════════════════════════════════════════════════
    # PART 2 — GAP ANALYSIS
    # ════════════════════════════════════════════════════
    story.append(Paragraph("Part 2 — Gap Analysis", h2_s))
    story.append(Paragraph(
        f"Each question from the Excel questionnaire checked against both frameworks. "
        f"<b>Green</b> = covered by both | <b>Amber</b> = partial coverage | <b>Red</b> = gap. "
        f"Total verified: Both({gap['covered_both']}) + Partial({gap['covered_pdf1_only']+gap['covered_pdf2_only']}) "
        f"+ Gaps({gap['gaps']}) = {gap['verify_sum']} of {gap['total']} questions.", h3_s))
    story.append(Spacer(1,6))

    # Gap summary table
    gap_sum = [
        ["Metric", "Count", "% of Total"],
        ["✅ Covered by Both Frameworks",  str(gap["covered_both"]),        f"{round(gap['covered_both']/max(gap['total'],1)*100,1)}%"],
        [f"⚠️ Only in {n1}",               str(gap["covered_pdf1_only"]),   f"{round(gap['covered_pdf1_only']/max(gap['total'],1)*100,1)}%"],
        [f"⚠️ Only in {n2}",               str(gap["covered_pdf2_only"]),   f"{round(gap['covered_pdf2_only']/max(gap['total'],1)*100,1)}%"],
        ["❌ Gap — Not Covered by Either", str(gap["gaps"]),                f"{round(gap['gaps']/max(gap['total'],1)*100,1)}%"],
        ["📊 Total Questions",             str(gap["total"]),               "100%"],
        ["📊 Overall Coverage",            str(gap["covered_any"]),         gap["coverage_pct"]],
    ]
    gs_t = Table(gap_sum, colWidths=[PW*0.55, PW*0.22, PW*0.23])
    gs_t.setStyle(TableStyle([
        ('BACKGROUND',   (0,0),(-1,0),  PURPLE),
        ('FONTSIZE',     (0,0),(-1,-1), 8),
        ('FONTNAME',     (0,0),(-1,0),  'Helvetica-Bold'),
        ('TEXTCOLOR',    (0,0),(-1,0),  WHITE),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[MID_NAVY, ROW_DARK]),
        ('TEXTCOLOR',    (0,1),(-1,-1), LIGHT_GRAY),
        ('GRID',         (0,0),(-1,-1), 0.3, HexColor('#4C3080')),
        ('TOPPADDING',   (0,0),(-1,-1), 5),
        ('BOTTOMPADDING',(0,0),(-1,-1), 5),
        ('LEFTPADDING',  (0,0),(-1,-1), 8),
        ('ALIGN',        (1,0),(-1,-1), 'CENTER'),
        ('FONTNAME',     (0,5),(-1,6),  'Helvetica-Bold'),
        ('TEXTCOLOR',    (0,5),(-1,6),  CYAN),
    ]))
    story.append(gs_t)
    story.append(Spacer(1,8))

    # Category breakdown
    if gap["cats"]:
        story.append(Paragraph("Coverage by Category", h3_s))
        cat_rows = [[
            Paragraph("Category",   hdr_s),
            Paragraph("Total Qs",   hdr_s),
            Paragraph("Both Covered",hdr_s),
            Paragraph("Partial",    hdr_s),
            Paragraph("Gaps",       hdr_s),
            Paragraph("Coverage %", hdr_s),
        ]]
        for cat, v in list(gap["cats"].items()):
            pct = v["coverage_pct"]
            cat_rows.append([
                Paragraph(cat, cell_s),
                Paragraph(str(v["total"]),        S('C', fontSize=8, textColor=CYAN,   alignment=TA_CENTER)),
                Paragraph(str(v["covered_both"]), S('C', fontSize=8, textColor=GREEN,  alignment=TA_CENTER)),
                Paragraph(str(v["partial"]),      S('C', fontSize=8, textColor=ORANGE, alignment=TA_CENTER)),
                Paragraph(str(v["gaps"]),         S('C', fontSize=8, textColor=RED,    alignment=TA_CENTER)),
                Paragraph(f"{pct}%", S('C', fontSize=8, fontName='Helvetica-Bold', alignment=TA_CENTER,
                    textColor=GREEN if pct>=80 else ORANGE if pct>=60 else RED)),
            ])
        cat_t = Table(cat_rows, colWidths=[PW*0.40, PW*0.10, PW*0.13, PW*0.10, PW*0.10, PW*0.17])
        cat_t.setStyle(TableStyle([
            ('BACKGROUND',    (0,0),(-1,0),  PURPLE),
            ('FONTSIZE',      (0,0),(-1,-1), 8),
            ('FONTNAME',      (0,0),(-1,0),  'Helvetica-Bold'),
            ('TEXTCOLOR',     (0,0),(-1,0),  WHITE),
            ('ROWBACKGROUNDS',(0,1),(-1,-1), [MID_NAVY, ROW_DARK]),
            ('GRID',          (0,0),(-1,-1), 0.3, HexColor('#4C3080')),
            ('TOPPADDING',    (0,0),(-1,-1), 5),
            ('BOTTOMPADDING', (0,0),(-1,-1), 5),
            ('LEFTPADDING',   (0,0),(-1,-1), 7),
            ('VALIGN',        (0,0),(-1,-1), 'MIDDLE'),
        ]))
        story.append(cat_t)
        story.append(Spacer(1,10))
        story.append(HR(PURPLE, 1))

    # Gap detail — Code + Category + Question (3 columns only)
    story.append(Paragraph("Detailed Question Analysis", h3_s))
    gap_rows = [[
        Paragraph("Code",     hdr_s),
        Paragraph("Category", hdr_s),
        Paragraph("Question", hdr_s),
    ]]
    for d in gap["details"]:
        gap_rows.append([
            Paragraph(d["code"],     S('GC', fontSize=7.5, textColor=LIGHT_PURPLE, fontName='Helvetica-Bold')),
            Paragraph(d["category"], S('GT', fontSize=7.5, textColor=LIGHT_GRAY)),
            Paragraph(d["question"], cell_s),
        ])
    gap_t = Table(gap_rows, colWidths=[PW*0.08, PW*0.22, PW*0.70])
    gap_ts = [
        ('BACKGROUND',   (0,0),(-1,0),  PURPLE),
        ('FONTSIZE',     (0,0),(-1,-1), 7.5),
        ('GRID',         (0,0),(-1,-1), 0.3, HexColor('#4C3080')),
        ('TOPPADDING',   (0,0),(-1,-1), 5),
        ('BOTTOMPADDING',(0,0),(-1,-1), 5),
        ('LEFTPADDING',  (0,0),(-1,-1), 7),
        ('RIGHTPADDING', (0,0),(-1,-1), 7),
        ('VALIGN',       (0,0),(-1,-1), 'TOP'),
    ]
    for i, d in enumerate(gap["details"], start=1):
        s = d["status"]
        bg = GREEN_BG if "✅" in s else RED_BG if "❌" in s else ORANGE_BG
        gap_ts.append(('BACKGROUND', (0,i),(-1,i), bg))
    gap_t.setStyle(TableStyle(gap_ts))
    story.append(gap_t)

    # Footer
    story.append(Spacer(1,14))
    story.append(HR(CYAN,1))
    story.append(Paragraph(
        "Automated Regulatory Compliance Mapping System  |  "
        "University of Dhaka — PMICS Batch 4  |  H-411 &amp; H-392  |  "
        "Note: This system is a decision-support tool, not a replacement for expert compliance judgment.",
        foot_s))

    doc.build(story)
    buffer.seek(0)
    return buffer

@router.post("/analyze")
async def combined_analyze(
    pdf1:  UploadFile = File(...),
    pdf2:  UploadFile = File(...),
    excel: UploadFile = File(...)
):
    if not pdf1.filename.lower().endswith('.pdf'):
        raise HTTPException(400, detail=f"'{pdf1.filename}' must be PDF")
    if not pdf2.filename.lower().endswith('.pdf'):
        raise HTTPException(400, detail=f"'{pdf2.filename}' must be PDF")
    if not excel.filename.lower().endswith(('.xlsx','.xls')):
        raise HTTPException(400, detail=f"'{excel.filename}' must be Excel (.xlsx)")

    b1=await pdf1.read(); b2=await pdf2.read(); be=await excel.read()
    t1=extract_pdf_text(b1, pdf1.filename)
    t2=extract_pdf_text(b2, pdf2.filename)
    qs=extract_excel_questions(be)
    n1=pdf1.filename.replace(".pdf","")[:25]
    n2=pdf2.filename.replace(".pdf","")[:25]
    m=run_mapping(t1, t2, n1, n2)
    g=run_gap(qs, t1, t2, n1, n2)

    return {
        "status": "success",
        "files": {
            "pdf1": pdf1.filename, "pdf2": pdf2.filename,
            "excel": excel.filename, "questions_loaded": len(qs)
        },
        "mapping": {
            "total_pdf1_clauses":  m["total_pdf1_clauses"],
            "total_pdf2_clauses":  m["total_pdf2_clauses"],
            "matched_in_pdf2":     m["matched_in_pdf2"],
            "matched_in_pdf1":     m["matched_in_pdf1"],
            "only_pdf1":           m["only_pdf1"],
            "only_pdf2":           m["only_pdf2"],
            "coverage_pct":        m["coverage_pct"],
            "verify": f"{m['matched_in_pdf2']}+{m['only_pdf1']}={m['matched_in_pdf2']+m['only_pdf1']} of {m['total_pdf1_clauses']} ✓"
        },
        "gap_analysis": {
            "total_questions":    g["total"],
            "covered_both":       g["covered_both"],
            "covered_pdf1_only":  g["covered_pdf1_only"],
            "covered_pdf2_only":  g["covered_pdf2_only"],
            "gaps":               g["gaps"],
            "covered_any":        g["covered_any"],
            "coverage_pct":       g["coverage_pct"],
            "category_breakdown": g["cats"],
            "verify": f"{g['covered_both']}+{g['covered_pdf1_only']}+{g['covered_pdf2_only']}+{g['gaps']}={g['verify_sum']} of {g['total']} ✓"
        },
        "mapping_details": m["results"][:20],
        "gap_details": g["details"][:20]
    }

@router.post("/report")
async def combined_report(
    pdf1:  UploadFile = File(...),
    pdf2:  UploadFile = File(...),
    excel: UploadFile = File(...)
):
    b1=await pdf1.read(); b2=await pdf2.read(); be=await excel.read()
    t1=extract_pdf_text(b1, pdf1.filename)
    t2=extract_pdf_text(b2, pdf2.filename)
    qs=extract_excel_questions(be)
    n1=pdf1.filename.replace(".pdf","")[:25]
    n2=pdf2.filename.replace(".pdf","")[:25]
    m=run_mapping(t1, t2, n1, n2)
    g=run_gap(qs, t1, t2, n1, n2)
    buf=build_report(m, g, n1, n2)
    fname=f"compliance_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    return StreamingResponse(buf, media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={fname}"})
