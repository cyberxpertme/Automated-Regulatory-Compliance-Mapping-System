import { useState } from "react"
import axios from "axios"

const API = "http://localhost:8001"

export default function CombinedAnalysis() {
  const [pdf1, setPdf1] = useState(null)
  const [pdf2, setPdf2] = useState(null)
  const [excel, setExcel] = useState(null)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [error, setError] = useState(null)

  const handleAnalyze = async () => {
    if (!pdf1 || !pdf2 || !excel) {
      setError("Please select PDF 1, PDF 2, and Excel file")
      return
    }
    setLoading(true)
    setError(null)
    setResult(null)

    const formData = new FormData()
    formData.append("pdf1", pdf1)
    formData.append("pdf2", pdf2)
    formData.append("excel", excel)

    try {
      const res = await axios.post(`${API}/combined/analyze`, formData, {
        headers: { "Content-Type": "multipart/form-data" }
      })
      setResult(res.data)
    } catch (err) {
      setError(err.response?.data?.detail || "Analysis failed. Check your files.")
    }
    setLoading(false)
  }

  const handleDownloadReport = async () => {
    if (!pdf1 || !pdf2 || !excel) return
    setDownloading(true)
    const formData = new FormData()
    formData.append("pdf1", pdf1)
    formData.append("pdf2", pdf2)
    formData.append("excel", excel)

    try {
      const res = await axios.post(`${API}/combined/report`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
        responseType: "blob"
      })
      const url = window.URL.createObjectURL(new Blob([res.data]))
      const link = document.createElement("a")
      link.href = url
      link.setAttribute("download", `compliance_gap_report_${Date.now()}.pdf`)
      document.body.appendChild(link)
      link.click()
      link.remove()
    } catch (err) {
      setError("Report generation failed")
    }
    setDownloading(false)
  }

  const fileInput = (label, accept, onChange, file) => (
    <div style={{ marginBottom: "14px" }}>
      <label style={{ color: "#e2e8f0", fontSize: "0.85rem", fontWeight: "bold", display: "block", marginBottom: "6px" }}>
        {label}
      </label>
      <input type="file" accept={accept} onChange={e => onChange(e.target.files[0])}
        style={{ color: "#e2e8f0", background: "#0f172a", border: "1px solid #334155",
          borderRadius: "8px", padding: "10px", fontSize: "0.85rem", width: "100%", boxSizing: "border-box" }} />
      {file && <div style={{ color: "#38bdf8", fontSize: "0.8rem", marginTop: "4px" }}>✅ {file.name}</div>}
    </div>
  )

  const card = (label, value, color) => (
    <div style={{ background: "#0f172a", borderRadius: "10px", padding: "16px", borderTop: `3px solid ${color}` }}>
      <div style={{ fontSize: "1.8rem", fontWeight: "bold", color }}>{value}</div>
      <div style={{ color: "#94a3b8", fontSize: "0.8rem", marginTop: "4px" }}>{label}</div>
    </div>
  )

  return (
    <div>
      {/* Upload Section */}
      <div style={{ background: "#1e293b", borderRadius: "12px", padding: "24px", marginBottom: "20px", border: "1px solid #a78bfa" }}>
        <h3 style={{ margin: "0 0 6px", color: "#a78bfa" }}>📊 Combined Mapping + Gap Analysis</h3>
        <p style={{ color: "#94a3b8", fontSize: "0.85rem", marginBottom: "20px" }}>
          Upload 2 PDF framework documents and 1 Excel questionnaire.
          System will run Mapping (PDF vs PDF) and Gap Analysis (Excel vs PDFs) together.
        </p>

        {fileInput("📄 PDF 1 — Framework Document (e.g. ISO 27001)", ".pdf", setPdf1, pdf1)}
        {fileInput("📄 PDF 2 — Framework Document (e.g. PCI-DSS)", ".pdf", setPdf2, pdf2)}
        {fileInput("📊 Excel — Gap Analysis Questionnaire (.xlsx)", ".xlsx,.xls", setExcel, excel)}

        <div style={{ display: "flex", gap: "12px", marginTop: "8px", flexWrap: "wrap" }}>
          <button onClick={handleAnalyze} disabled={loading || !pdf1 || !pdf2 || !excel}
            style={{ background: loading ? "#475569" : "#a78bfa", color: "#0f172a",
              padding: "12px 28px", borderRadius: "8px", border: "none",
              cursor: loading ? "not-allowed" : "pointer", fontWeight: "bold", fontSize: "0.95rem" }}>
            {loading ? "⏳ Analyzing..." : "🚀 Run Combined Analysis"}
          </button>

          {result && (
            <button id="combined-download-btn" onClick={handleDownloadReport} disabled={downloading}
              style={{ background: "#22c55e", color: "#0f172a", padding: "12px 28px",
                borderRadius: "8px", border: "none", cursor: "pointer", fontWeight: "bold", fontSize: "0.95rem" }}>
              {downloading ? "⏳ Generating..." : "📄 Download Combined PDF Report"}
            </button>
          )}
        </div>

        {error && (
          <div style={{ background: "#7f1d1d", color: "#fca5a5", padding: "10px 16px",
            borderRadius: "8px", fontSize: "0.85rem", marginTop: "12px" }}>
            ⚠️ {error}
          </div>
        )}
      </div>

      {/* Results */}
      {result && (
        <div>
          {/* Files info */}
          <div style={{ background: "#1e293b", borderRadius: "10px", padding: "14px", marginBottom: "16px" }}>
            <div style={{ color: "#38bdf8", fontWeight: "bold", marginBottom: "8px" }}>📁 Files Processed</div>
            <div style={{ display: "flex", gap: "20px", flexWrap: "wrap", fontSize: "0.85rem" }}>
              <span style={{ color: "#94a3b8" }}>PDF 1: <strong style={{ color: "#e2e8f0" }}>{result.files.pdf1}</strong></span>
              <span style={{ color: "#94a3b8" }}>PDF 2: <strong style={{ color: "#e2e8f0" }}>{result.files.pdf2}</strong></span>
              <span style={{ color: "#94a3b8" }}>Excel: <strong style={{ color: "#e2e8f0" }}>{result.files.excel}</strong>
                <span style={{ color: "#22c55e", marginLeft: "8px" }}>({result.files.questions_loaded} questions loaded)</span>
              </span>
            </div>
          </div>

          {/* MAPPING RESULTS */}
          <div style={{ background: "#1e293b", borderRadius: "12px", padding: "20px", marginBottom: "16px", border: "1px solid #38bdf8" }}>
            <h4 style={{ color: "#38bdf8", margin: "0 0 16px", fontSize: "1.1rem" }}>
              🗺️ Part 1: Framework Mapping (PDF vs PDF)
            </h4>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "12px", marginBottom: "16px" }}>
              {card("Total Clauses", result.mapping.total_clauses, "#38bdf8")}
              {card("Both Matched", result.mapping.both_covered, "#22c55e")}
              {card("Only in PDF 1", result.mapping.only_in_pdf1, "#f59e0b")}
              {card("Only in PDF 2", result.mapping.only_in_pdf2, "#ef4444")}
            </div>
            <div style={{ background: "#0f172a", borderRadius: "8px", padding: "12px", marginBottom: "12px" }}>
              <span style={{ color: "#94a3b8" }}>Coverage Score: </span>
              <strong style={{ color: "#22c55e", fontSize: "1.2rem" }}>{result.mapping.coverage_score}</strong>
            </div>

            {/* Mapping detail */}
            <div style={{ overflowX: "auto" }}>
              <table style={{ width: "100%", borderCollapse: "collapse" }}>
                <thead>
                  <tr style={{ background: "#0f172a" }}>
                    {["Source", "Clause", "Confidence", "Status"].map(h => (
                      <th key={h} style={{ padding: "8px 12px", textAlign: "left", color: "#38bdf8", fontSize: "0.8rem" }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {result.mapping_details.map((r, i) => (
                    <tr key={i} style={{ borderTop: "1px solid #334155" }}>
                      <td style={{ padding: "8px 12px", color: "#94a3b8", fontSize: "0.75rem", whiteSpace: "nowrap" }}>{r.source}</td>
                      <td style={{ padding: "8px 12px", color: "#e2e8f0", fontSize: "0.78rem", maxWidth: "300px" }}>{r.clause}</td>
                      <td style={{ padding: "8px 12px" }}>
                        <span style={{
                          background: r.best_match_conf >= 0.85 ? "#14532d" : r.best_match_conf >= 0.65 ? "#713f12" : "#7f1d1d",
                          color: r.best_match_conf >= 0.85 ? "#22c55e" : r.best_match_conf >= 0.65 ? "#f59e0b" : "#fca5a5",
                          padding: "2px 8px", borderRadius: "12px", fontSize: "0.75rem"
                        }}>
                          {Math.round(r.best_match_conf * 100)}%
                        </span>
                      </td>
                      <td style={{ padding: "8px 12px", fontSize: "0.75rem",
                        color: r.covered_in_other ? "#22c55e" : "#f59e0b" }}>{r.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* GAP ANALYSIS RESULTS */}
          <div style={{ background: "#1e293b", borderRadius: "12px", padding: "20px", border: "1px solid #a78bfa" }}>
            <h4 style={{ color: "#a78bfa", margin: "0 0 16px", fontSize: "1.1rem" }}>
              🔍 Part 2: Gap Analysis (Excel vs PDFs)
            </h4>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "12px", marginBottom: "16px" }}>
              {card("Total Questions", result.gap_analysis.total_questions, "#a78bfa")}
              {card("Both PDFs Cover", result.gap_analysis.covered_both, "#22c55e")}
              {card("Partial Coverage", result.gap_analysis.covered_pdf1_only + result.gap_analysis.covered_pdf2_only, "#f59e0b")}
              {card("❌ Gaps", result.gap_analysis.gaps, "#ef4444")}
            </div>
            <div style={{ background: "#0f172a", borderRadius: "8px", padding: "12px", marginBottom: "16px" }}>
              <span style={{ color: "#94a3b8" }}>Overall Coverage: </span>
              <strong style={{ color: "#a78bfa", fontSize: "1.2rem" }}>{result.gap_analysis.overall_coverage}</strong>
            </div>

            {/* Category breakdown */}
            {Object.keys(result.gap_analysis.category_breakdown).length > 0 && (
              <div style={{ marginBottom: "16px" }}>
                <div style={{ color: "#e2e8f0", fontWeight: "bold", marginBottom: "10px", fontSize: "0.9rem" }}>
                  📋 Gap by Category:
                </div>
                {Object.entries(result.gap_analysis.category_breakdown).map(([cat, vals], i) => {
                  const pct = Math.round(vals.covered / Math.max(vals.total, 1) * 100)
                  return (
                    <div key={i} style={{ marginBottom: "8px" }}>
                      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "4px" }}>
                        <span style={{ color: "#e2e8f0", fontSize: "0.82rem" }}>{cat}</span>
                        <span style={{ color: pct >= 80 ? "#22c55e" : pct >= 50 ? "#f59e0b" : "#ef4444", fontSize: "0.82rem", fontWeight: "bold" }}>
                          {pct}% ({vals.covered}/{vals.total}) — {vals.gaps} gaps
                        </span>
                      </div>
                      <div style={{ background: "#334155", borderRadius: "4px", height: "8px" }}>
                        <div style={{ background: pct >= 80 ? "#22c55e" : pct >= 50 ? "#f59e0b" : "#ef4444",
                          width: `${pct}%`, height: "100%", borderRadius: "4px", transition: "width 0.5s" }} />
                      </div>
                    </div>
                  )
                })}
              </div>
            )}

            {/* Gap detail table */}
            <div style={{ overflowX: "auto" }}>
              <table style={{ width: "100%", borderCollapse: "collapse" }}>
                <thead>
                  <tr style={{ background: "#0f172a" }}>
                    {["Code", "Category", "Question", "PDF 1", "PDF 2", "Status"].map(h => (
                      <th key={h} style={{ padding: "8px 12px", textAlign: "left", color: "#a78bfa", fontSize: "0.8rem" }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {result.gap_details.map((d, i) => (
                    <tr key={i} style={{ borderTop: "1px solid #334155", background: d.status.includes("❌") ? "#1a0a0a" : "transparent" }}>
                      <td style={{ padding: "8px 12px", color: "#38bdf8", fontSize: "0.75rem", whiteSpace: "nowrap" }}>{d.code}</td>
                      <td style={{ padding: "8px 12px", color: "#94a3b8", fontSize: "0.75rem" }}>{d.category}</td>
                      <td style={{ padding: "8px 12px", color: "#e2e8f0", fontSize: "0.78rem", maxWidth: "250px" }}>{d.question}</td>
                      <td style={{ padding: "8px 12px", color: d.in_pdf1 ? "#22c55e" : "#ef4444", fontSize: "0.75rem", fontWeight: "bold" }}>
                        {Object.entries(d).find(([k]) => k.startsWith("conf_") )?.[1] || "N/A"}
                      </td>
                      <td style={{ padding: "8px 12px", color: d.in_pdf2 ? "#22c55e" : "#ef4444", fontSize: "0.75rem", fontWeight: "bold" }}>
                        {Object.entries(d).filter(([k]) => k.startsWith("conf_"))[1]?.[1] || "N/A"}
                      </td>
                      <td style={{ padding: "8px 12px", fontSize: "0.75rem",
                        color: d.status.includes("✅") ? "#22c55e" : d.status.includes("❌") ? "#ef4444" : "#f59e0b" }}>
                        {d.status}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
