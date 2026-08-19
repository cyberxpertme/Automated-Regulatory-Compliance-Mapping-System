import { useState, useEffect } from "react"
import CombinedAnalysis from './CombinedAnalysis'
import axios from "axios"
import { PieChart, Pie, Cell, BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts"

const API = "http://localhost:8001"
const COLORS = ["#22c55e", "#f59e0b"]
const FN_COLORS = ["#38bdf8", "#a78bfa", "#22c55e", "#f59e0b", "#ec4899", "#06b6d4"]

export default function App({ user, token, onLogout }) {
  const [stats, setStats] = useState(null)
  const [analytics, setAnalytics] = useState(null)
  const [mappings, setMappings] = useState([])
  const [nlpResult, setNlpResult] = useState(null)
  const [activeTab, setActiveTab] = useState("dashboard")
  const [loading, setLoading] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [selectedFiles, setSelectedFiles] = useState([])
  const [uploadResult, setUploadResult] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState(null)
  const [liveStats, setLiveStats] = useState(null)
  const [history, setHistory] = useState(null)
  const [searchQuery, setSearchQuery] = useState("")
  const [searchResult, setSearchResult] = useState(null)
  const [searching, setSearching] = useState(false)
  const [isoSearch, setIsoSearch] = useState("")
  const [isoResult, setIsoResult] = useState(null)

  // Gap Analysis states
  const [availableFrameworks, setAvailableFrameworks] = useState([])
  const [frameworkA, setFrameworkA] = useState("iso27001")
  const [frameworkB, setFrameworkB] = useState("pci_dss")
  const [userInput, setUserInput] = useState("")
  const [compareResult, setCompareResult] = useState(null)
  const [comparing, setComparing] = useState(false)
  const [compareError, setCompareError] = useState(null)
  const [downloadingCompare, setDownloadingCompare] = useState(false)

  useEffect(() => {
    axios.get(`${API}/mapping/stats`).then(r => setStats(r.data)).catch(console.log)
    axios.get(`${API}/mapping/sample`).then(r => setMappings(r.data.mappings)).catch(console.log)
    axios.get(`${API}/search/analytics`).then(r => setAnalytics(r.data)).catch(console.log)
    axios.get(`${API}/compare/frameworks`).then(r => setAvailableFrameworks(r.data.available_frameworks)).catch(console.log)
    fetchLiveStats()
  }, [])

  const fetchLiveStats = () => {
    axios.get(`${API}/upload/live-stats`).then(r => {
      if (r.data.has_data) setLiveStats(r.data)
    }).catch(console.log)
  }

  const fetchHistory = () => {
    axios.get(`${API}/upload/history`).then(r => setHistory(r.data)).catch(console.log)
  }

  const runNlpDemo = async () => {
    setLoading(true)
    const res = await axios.get(`${API}/nlp/demo`)
    setNlpResult(res.data)
    setLoading(false)
  }

  const downloadReport = async () => {
    setDownloading(true)
    try {
      const response = await axios.get(`${API}/reports/download`, { responseType: "blob" })
      const url = window.URL.createObjectURL(new Blob([response.data]))
      const link = document.createElement("a")
      link.href = url
      link.setAttribute("download", `compliance_report_${Date.now()}.pdf`)
      document.body.appendChild(link)
      link.click()
      link.remove()
    } catch (err) { alert("Download failed: " + err.message) }
    setDownloading(false)
  }

  const handleFilesChange = (e) => {
    setSelectedFiles(Array.from(e.target.files))
    setUploadResult(null)
    setUploadError(null)
  }

  const handleMultiUpload = async () => {
    if (selectedFiles.length === 0) { setUploadError("Please select at least one file"); return }
    setUploading(true)
    setUploadError(null)
    const formData = new FormData()
    selectedFiles.forEach(f => formData.append("files", f))
    try {
      const res = await axios.post(`${API}/upload/analyze-multi`, formData, {
        headers: { "Content-Type": "multipart/form-data" }
      })
      setUploadResult(res.data)
      fetchLiveStats()
      fetchHistory()
    } catch (err) { setUploadError(err.response?.data?.detail || "Upload failed.") }
    setUploading(false)
  }

  const handleDownloadUploadReport = async () => {
    try {
      const response = await axios.get(`${API}/upload/download-report`, { responseType: "blob" })
      const url = window.URL.createObjectURL(new Blob([response.data]))
      const link = document.createElement("a")
      link.href = url
      link.setAttribute("download", `upload_report_${Date.now()}.pdf`)
      document.body.appendChild(link)
      link.click()
      link.remove()
    } catch (err) { alert("Download failed") }
  }

  const handleLiveSearch = async () => {
    if (!searchQuery.trim()) return
    setSearching(true)
    try {
      const res = await axios.post(`${API}/search/map`, { query: searchQuery, top_n: 3 })
      setSearchResult(res.data)
    } catch (err) { console.log(err) }
    setSearching(false)
  }

  const handleIsoSearch = async () => {
    if (!isoSearch.trim()) return
    setSearching(true)
    try {
      const res = await axios.get(`${API}/search/iso/${isoSearch}`)
      setIsoResult(res.data)
    } catch (err) { console.log(err) }
    setSearching(false)
  }

  // Gap Analysis
  const handleCompare = async () => {
    if (!userInput.trim()) { setCompareError("Please enter some compliance text"); return }
    if (frameworkA === frameworkB) { setCompareError("Please select two different frameworks"); return }
    setComparing(true)
    setCompareError(null)
    setCompareResult(null)
    try {
      const res = await axios.post(`${API}/compare/analyze`, {
        framework_a: frameworkA,
        framework_b: frameworkB,
        user_input: userInput,
        top_n: 3
      })
      setCompareResult(res.data)
    } catch (err) {
      setCompareError(err.response?.data?.detail || "Analysis failed. Try adding more compliance text.")
    }
    setComparing(false)
  }

  const handleDownloadGapReport = async () => {
    setDownloadingCompare(true)
    try {
      const response = await axios.post(`${API}/compare/report`, {
        framework_a: frameworkA,
        framework_b: frameworkB,
        user_input: userInput,
        top_n: 3
      }, { responseType: "blob" })
      const url = window.URL.createObjectURL(new Blob([response.data]))
      const link = document.createElement("a")
      link.href = url
      link.setAttribute("download", `gap_analysis_${frameworkA}_vs_${frameworkB}_${Date.now()}.pdf`)
      document.body.appendChild(link)
      link.click()
      link.remove()
    } catch (err) { alert("Report generation failed") }
    setDownloadingCompare(false)
  }

  const pieData = stats ? [
    { name: "Full Coverage", value: stats.full_coverage },
    { name: "Partial Coverage", value: stats.partial_coverage },
  ] : []

  const barData = mappings.map(m => ({
    name: m.source_control_id,
    confidence: Math.round(m.confidence_score * 100),
  }))

  const analyticsBarData = analytics?.confidence_distribution
    ? Object.entries(analytics.confidence_distribution).map(([name, value]) => ({ name, value }))
    : []

  const fnBarData = analytics?.nist_function_breakdown
    ? Object.entries(analytics.nist_function_breakdown).map(([name, value]) => ({ name, value }))
    : []

  const liveFunctionData = liveStats?.function_distribution
    ? Object.entries(liveStats.function_distribution).map(([name, value]) => ({ name, value }))
    : []

  const confBadge = (score) => {
    const num = typeof score === "string" ? parseFloat(score) : score * 100
    const color = num >= 85 ? "#22c55e" : num >= 70 ? "#f59e0b" : "#ef4444"
    const bg = num >= 85 ? "#14532d" : num >= 70 ? "#713f12" : "#7f1d1d"
    return (
      <span style={{ background: bg, color, padding: "2px 10px", borderRadius: "20px", fontSize: "0.8rem", fontWeight: "bold" }}>
        {typeof score === "string" ? score : `${Math.round(score * 100)}%`}
      </span>
    )
  }

  const TABS = [
    { id: "dashboard", label: "📊 Dashboard" },
    { id: "gap", label: "🔍 Gap Analysis" },
    { id: "demo", label: "🎯 Live Demo" },
    { id: "mappings", label: "🗺️ Mappings" },
    { id: "nlp", label: "🧠 NLP Engine" },
    { id: "upload", label: "📤 Upload" },
    { id: "history", label: "📋 History" },
          { id: "combined", label: "📊 Mapping + Gap" },
  ]

  const selectStyle = {
    padding: "10px 14px", borderRadius: "8px", border: "1px solid #334155",
    background: "#0f172a", color: "#e2e8f0", fontSize: "0.9rem", cursor: "pointer"
  }

  return (
    <div style={{ fontFamily: "sans-serif", background: "#0f172a", minHeight: "100vh", color: "white" }}>

      {/* Header */}
      <div style={{ background: "#1e293b", padding: "16px 40px", borderBottom: "1px solid #334155", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <h1 style={{ margin: 0, color: "#38bdf8", fontSize: "1.2rem" }}>🛡️ Automated Regulatory Compliance Mapping System</h1>
          <p style={{ margin: "4px 0 0", color: "#94a3b8", fontSize: "0.8rem" }}>University of Dhaka — PMICS Batch 4 | H-411 & H-392</p>
        </div>
        <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
          <div style={{ textAlign: "right" }}>
            <div style={{ color: "#e2e8f0", fontSize: "0.85rem", fontWeight: "bold" }}>{user?.full_name}</div>
            <div style={{ color: "#94a3b8", fontSize: "0.75rem" }}>{user?.role}</div>
          </div>
          <button onClick={onLogout} style={{ background: "#7f1d1d", color: "#fca5a5", padding: "8px 14px", borderRadius: "8px", border: "none", cursor: "pointer", fontSize: "0.8rem" }}>Logout</button>
          <button
            onClick={() => {
              const el = document.getElementById('combined-download-btn')
              if (el) el.click()
              else alert("Please go to Mapping + Gap tab and upload files first.")
            }}
            style={{ background: "#22c55e", color: "#0f172a", padding: "10px 18px", borderRadius: "8px", border: "none", cursor: "pointer", fontWeight: "bold", fontSize: "0.85rem" }}>
            📄 Download Combined Report
          </button>
        </div>
      </div>

      {liveStats && (
        <div style={{ background: "#0c1e3e", padding: "8px 40px", fontSize: "0.82rem", color: "#94a3b8", borderBottom: "1px solid #1e3a5f" }}>
          🔴 Live: <strong style={{ color: "#38bdf8" }}>{liveStats.total_files}</strong> files |
          <strong style={{ color: "#38bdf8" }}> {liveStats.total_clauses_mapped}</strong> clauses |
          Confidence: <strong style={{ color: "#22c55e" }}>{liveStats.average_confidence}%</strong>
        </div>
      )}

      <div style={{ display: "flex", gap: "6px", padding: "16px 40px 0", flexWrap: "wrap" }}>
        {TABS.map(tab => (
          <button key={tab.id}
            onClick={() => { setActiveTab(tab.id); if (tab.id === "history") fetchHistory() }}
            style={{ padding: "8px 16px", borderRadius: "8px", border: "none", cursor: "pointer", fontWeight: "bold", fontSize: "0.85rem",
              background: activeTab === tab.id ? "#38bdf8" : "#1e293b",
              color: activeTab === tab.id ? "#0f172a" : "#94a3b8" }}>
            {tab.label}
          </button>
        ))}
      </div>

      <div style={{ padding: "24px 40px" }}>

        {/* DASHBOARD */}
        {activeTab === "dashboard" && (
          <div>
            {stats && (
              <>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "14px", marginBottom: "20px" }}>
                  {[
                    { label: "Total Controls", value: stats.total_controls, color: "#38bdf8" },
                    { label: "Full Coverage", value: stats.full_coverage, color: "#22c55e" },
                    { label: "Partial Coverage", value: stats.partial_coverage, color: "#f59e0b" },
                    { label: "Avg Confidence", value: `${stats.average_confidence}%`, color: "#a78bfa" },
                  ].map(card => (
                    <div key={card.label} style={{ background: "#1e293b", borderRadius: "12px", padding: "18px", borderTop: `3px solid ${card.color}` }}>
                      <div style={{ fontSize: "1.8rem", fontWeight: "bold", color: card.color }}>{card.value}</div>
                      <div style={{ color: "#94a3b8", fontSize: "0.82rem", marginTop: "4px" }}>{card.label}</div>
                    </div>
                  ))}
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "16px", marginBottom: "16px" }}>
                  <div style={{ background: "#1e293b", borderRadius: "12px", padding: "18px" }}>
                    <h3 style={{ margin: "0 0 12px", color: "#e2e8f0", fontSize: "1rem" }}>Coverage Breakdown</h3>
                    <ResponsiveContainer width="100%" height={190}>
                      <PieChart>
                        <Pie data={pieData} cx="50%" cy="50%" outerRadius={70} dataKey="value" label={({ name, value }) => `${name}: ${value}`}>
                          {pieData.map((_, i) => <Cell key={i} fill={COLORS[i]} />)}
                        </Pie>
                        <Tooltip />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                  <div style={{ background: "#1e293b", borderRadius: "12px", padding: "18px" }}>
                    <h3 style={{ margin: "0 0 12px", color: "#e2e8f0", fontSize: "1rem" }}>Confidence by Control</h3>
                    <ResponsiveContainer width="100%" height={190}>
                      <BarChart data={barData}>
                        <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 9 }} />
                        <YAxis tick={{ fill: "#94a3b8" }} domain={[0, 100]} unit="%" />
                        <Tooltip formatter={(v) => `${v}%`} />
                        <Bar dataKey="confidence" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </>
            )}
            {analytics && (
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "16px" }}>
                <div style={{ background: "#1e293b", borderRadius: "12px", padding: "18px" }}>
                  <h3 style={{ margin: "0 0 12px", color: "#e2e8f0", fontSize: "1rem" }}>Confidence Distribution</h3>
                  <ResponsiveContainer width="100%" height={180}>
                    <BarChart data={analyticsBarData}>
                      <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 9 }} />
                      <YAxis tick={{ fill: "#94a3b8" }} />
                      <Tooltip />
                      <Bar dataKey="value" fill="#a78bfa" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <div style={{ background: "#1e293b", borderRadius: "12px", padding: "18px" }}>
                  <h3 style={{ margin: "0 0 12px", color: "#e2e8f0", fontSize: "1rem" }}>NIST Function Distribution</h3>
                  <ResponsiveContainer width="100%" height={180}>
                    <BarChart data={fnBarData}>
                      <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 9 }} />
                      <YAxis tick={{ fill: "#94a3b8" }} />
                      <Tooltip />
                      <Bar dataKey="value" fill="#22c55e" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}
          </div>
        )}

        {/* ─── GAP ANALYSIS TAB ─── */}
        {activeTab === "gap" && (
          <div>
            <div style={{ background: "#1e293b", borderRadius: "12px", padding: "24px", marginBottom: "20px", border: "1px solid #a78bfa" }}>
              <h3 style={{ margin: "0 0 6px", color: "#a78bfa" }}>🔍 Dynamic Framework Gap Analysis</h3>
              <p style={{ color: "#94a3b8", fontSize: "0.85rem", marginBottom: "20px" }}>
                Select any two frameworks, enter your compliance text — system compares both frameworks against your input and shows exactly where the gaps are.
              </p>

              {/* Framework selectors */}
              <div style={{ display: "grid", gridTemplateColumns: "1fr auto 1fr", gap: "12px", alignItems: "center", marginBottom: "16px" }}>
                <div>
                  <label style={{ color: "#e2e8f0", fontSize: "0.85rem", fontWeight: "bold", display: "block", marginBottom: "6px" }}>Framework A (Source)</label>
                  <select value={frameworkA} onChange={e => setFrameworkA(e.target.value)} style={{ ...selectStyle, width: "100%" }}>
                    {availableFrameworks.map(fw => (
                      <option key={fw.id} value={fw.id}>{fw.name}</option>
                    ))}
                  </select>
                </div>
                <div style={{ color: "#38bdf8", fontWeight: "bold", fontSize: "1.4rem", paddingTop: "20px" }}>vs</div>
                <div>
                  <label style={{ color: "#e2e8f0", fontSize: "0.85rem", fontWeight: "bold", display: "block", marginBottom: "6px" }}>Framework B (Target)</label>
                  <select value={frameworkB} onChange={e => setFrameworkB(e.target.value)} style={{ ...selectStyle, width: "100%" }}>
                    {availableFrameworks.map(fw => (
                      <option key={fw.id} value={fw.id}>{fw.name}</option>
                    ))}
                  </select>
                </div>
              </div>

              {/* User input */}
              <label style={{ color: "#e2e8f0", fontSize: "0.85rem", fontWeight: "bold", display: "block", marginBottom: "6px" }}>
                📝 Enter your compliance text / policy statement
              </label>
              <textarea
                value={userInput}
                onChange={e => setUserInput(e.target.value)}
                rows={5}
                placeholder={`Example:\n"The organization shall establish and maintain policies for information security. Access to systems shall be restricted to authorized users only. All personnel must complete security awareness training annually. Incident response procedures shall be documented and tested regularly."`}
                style={{ width: "100%", padding: "12px", borderRadius: "8px", border: "1px solid #334155",
                  background: "#0f172a", color: "#e2e8f0", fontSize: "0.9rem", resize: "vertical", boxSizing: "border-box" }}
              />

              <div style={{ display: "flex", gap: "10px", marginTop: "12px", flexWrap: "wrap" }}>
                <button onClick={handleCompare} disabled={comparing || !userInput.trim()}
                  style={{ background: comparing ? "#475569" : "#a78bfa", color: "#0f172a", padding: "10px 24px",
                    borderRadius: "8px", border: "none", cursor: comparing ? "not-allowed" : "pointer", fontWeight: "bold" }}>
                  {comparing ? "⏳ Analyzing..." : "🔍 Run Gap Analysis"}
                </button>

                {compareResult && (
                  <button onClick={handleDownloadGapReport} disabled={downloadingCompare}
                    style={{ background: "#22c55e", color: "#0f172a", padding: "10px 24px",
                      borderRadius: "8px", border: "none", cursor: "pointer", fontWeight: "bold" }}>
                    {downloadingCompare ? "⏳ Generating..." : "📄 Download Gap Report PDF"}
                  </button>
                )}
              </div>

              {compareError && (
                <div style={{ background: "#7f1d1d", color: "#fca5a5", padding: "10px 16px", borderRadius: "8px", fontSize: "0.85rem", marginTop: "10px" }}>
                  ⚠️ {compareError}
                </div>
              )}
            </div>

            {/* Results */}
            {compareResult && (
              <div>
                {/* Summary cards */}
                <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "12px", marginBottom: "20px" }}>
                  {[
                    { label: "Clauses Analyzed", value: compareResult.input_summary.total_clauses_extracted, color: "#38bdf8" },
                    { label: "Both Covered", value: compareResult.input_summary.both_frameworks_covered, color: "#22c55e" },
                    { label: `Gaps in ${compareResult.framework_b.name}`, value: compareResult.input_summary.only_in_framework_a, color: "#f59e0b" },
                    { label: `Gaps in ${compareResult.framework_a.name}`, value: compareResult.input_summary.only_in_framework_b, color: "#ef4444" },
                  ].map(card => (
                    <div key={card.label} style={{ background: "#1e293b", borderRadius: "12px", padding: "16px", borderTop: `3px solid ${card.color}` }}>
                      <div style={{ fontSize: "1.8rem", fontWeight: "bold", color: card.color }}>{card.value}</div>
                      <div style={{ color: "#94a3b8", fontSize: "0.78rem", marginTop: "4px" }}>{card.label}</div>
                    </div>
                  ))}
                </div>

                {/* Coverage scores */}
                <div style={{ background: "#1e293b", borderRadius: "12px", padding: "16px", marginBottom: "16px" }}>
                  <h4 style={{ color: "#e2e8f0", margin: "0 0 12px" }}>📊 Coverage Scores</h4>
                  <div style={{ display: "flex", gap: "20px" }}>
                    <div style={{ flex: 1 }}>
                      <div style={{ color: "#38bdf8", fontSize: "0.85rem", marginBottom: "4px" }}>{compareResult.framework_a.name}</div>
                      <div style={{ background: "#334155", borderRadius: "8px", height: "20px", overflow: "hidden" }}>
                        <div style={{ background: "#38bdf8", height: "100%", width: compareResult.input_summary.coverage_score_a, transition: "width 0.5s" }} />
                      </div>
                      <div style={{ color: "#38bdf8", fontWeight: "bold", marginTop: "4px" }}>{compareResult.input_summary.coverage_score_a}</div>
                    </div>
                    <div style={{ flex: 1 }}>
                      <div style={{ color: "#a78bfa", fontSize: "0.85rem", marginBottom: "4px" }}>{compareResult.framework_b.name}</div>
                      <div style={{ background: "#334155", borderRadius: "8px", height: "20px", overflow: "hidden" }}>
                        <div style={{ background: "#a78bfa", height: "100%", width: compareResult.input_summary.coverage_score_b, transition: "width 0.5s" }} />
                      </div>
                      <div style={{ color: "#a78bfa", fontWeight: "bold", marginTop: "4px" }}>{compareResult.input_summary.coverage_score_b}</div>
                    </div>
                  </div>
                </div>

                {/* Gaps in B */}
                {compareResult.gap_analysis[`gaps_in_${compareResult.framework_b.id}`]?.length > 0 && (
                  <div style={{ background: "#1e293b", borderRadius: "12px", padding: "20px", marginBottom: "16px", border: "1px solid #f59e0b" }}>
                    <h4 style={{ color: "#f59e0b", margin: "0 0 12px" }}>
                      ⚠️ Gaps in {compareResult.framework_b.name}
                      <span style={{ color: "#94a3b8", fontWeight: "normal", fontSize: "0.85rem", marginLeft: "8px" }}>
                        (covered in {compareResult.framework_a.name} but not in {compareResult.framework_b.name})
                      </span>
                    </h4>
                    {compareResult.gap_analysis[`gaps_in_${compareResult.framework_b.id}`].map((g, i) => (
                      <div key={i} style={{ background: "#0f172a", borderRadius: "8px", padding: "14px", marginBottom: "8px", borderLeft: "4px solid #f59e0b" }}>
                        <div style={{ color: "#e2e8f0", fontSize: "0.85rem", marginBottom: "8px" }}>📋 "{g.clause}"</div>
                        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px", fontSize: "0.8rem" }}>
                          <div style={{ background: "#14532d", borderRadius: "6px", padding: "8px" }}>
                            <div style={{ color: "#22c55e", fontWeight: "bold" }}>✅ {compareResult.framework_a.name}</div>
                            <div style={{ color: "#e2e8f0" }}>{g.covered_by_a}</div>
                            <div style={{ color: "#22c55e" }}>{g.conf_a}</div>
                          </div>
                          <div style={{ background: "#7f1d1d", borderRadius: "6px", padding: "8px" }}>
                            <div style={{ color: "#fca5a5", fontWeight: "bold" }}>❌ {compareResult.framework_b.name}</div>
                            <div style={{ color: "#e2e8f0" }}>{g.gap_in_b}</div>
                            <div style={{ color: "#fca5a5" }}>{g.conf_b} — Insufficient</div>
                          </div>
                        </div>
                        <div style={{ color: "#94a3b8", fontSize: "0.78rem", marginTop: "8px" }}>📌 {g.gap_description}</div>
                      </div>
                    ))}
                  </div>
                )}

                {/* Gaps in A */}
                {compareResult.gap_analysis[`gaps_in_${compareResult.framework_a.id}`]?.length > 0 && (
                  <div style={{ background: "#1e293b", borderRadius: "12px", padding: "20px", marginBottom: "16px", border: "1px solid #ef4444" }}>
                    <h4 style={{ color: "#ef4444", margin: "0 0 12px" }}>
                      ⚠️ Gaps in {compareResult.framework_a.name}
                      <span style={{ color: "#94a3b8", fontWeight: "normal", fontSize: "0.85rem", marginLeft: "8px" }}>
                        (covered in {compareResult.framework_b.name} but not in {compareResult.framework_a.name})
                      </span>
                    </h4>
                    {compareResult.gap_analysis[`gaps_in_${compareResult.framework_a.id}`].map((g, i) => (
                      <div key={i} style={{ background: "#0f172a", borderRadius: "8px", padding: "14px", marginBottom: "8px", borderLeft: "4px solid #ef4444" }}>
                        <div style={{ color: "#e2e8f0", fontSize: "0.85rem", marginBottom: "8px" }}>📋 "{g.clause}"</div>
                        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px", fontSize: "0.8rem" }}>
                          <div style={{ background: "#14532d", borderRadius: "6px", padding: "8px" }}>
                            <div style={{ color: "#22c55e", fontWeight: "bold" }}>✅ {compareResult.framework_b.name}</div>
                            <div style={{ color: "#e2e8f0" }}>{g.covered_by_b}</div>
                            <div style={{ color: "#22c55e" }}>{g.conf_b}</div>
                          </div>
                          <div style={{ background: "#7f1d1d", borderRadius: "6px", padding: "8px" }}>
                            <div style={{ color: "#fca5a5", fontWeight: "bold" }}>❌ {compareResult.framework_a.name}</div>
                            <div style={{ color: "#e2e8f0" }}>{g.gap_in_a}</div>
                            <div style={{ color: "#fca5a5" }}>{g.conf_a} — Insufficient</div>
                          </div>
                        </div>
                        <div style={{ color: "#94a3b8", fontSize: "0.78rem", marginTop: "8px" }}>📌 {g.gap_description}</div>
                      </div>
                    ))}
                  </div>
                )}

                {/* No gaps message */}
                {compareResult.gap_analysis[`gaps_in_${compareResult.framework_b.id}`]?.length === 0 &&
                 compareResult.gap_analysis[`gaps_in_${compareResult.framework_a.id}`]?.length === 0 && (
                  <div style={{ background: "#14532d", borderRadius: "12px", padding: "20px", textAlign: "center", border: "1px solid #22c55e" }}>
                    <div style={{ fontSize: "2rem" }}>✅</div>
                    <div style={{ color: "#22c55e", fontWeight: "bold", marginTop: "8px" }}>No significant gaps found!</div>
                    <div style={{ color: "#94a3b8", fontSize: "0.85rem" }}>Both frameworks adequately cover all detected compliance clauses.</div>
                  </div>
                )}

                {/* Clause detail table */}
                <div style={{ background: "#1e293b", borderRadius: "12px", overflow: "hidden", overflowX: "auto", marginTop: "16px" }}>
                  <div style={{ padding: "14px 16px", borderBottom: "1px solid #334155" }}>
                    <h4 style={{ color: "#e2e8f0", margin: 0 }}>📋 Full Clause-by-Clause Analysis</h4>
                  </div>
                  <table style={{ width: "100%", borderCollapse: "collapse" }}>
                    <thead>
                      <tr style={{ background: "#0f172a" }}>
                        {["Clause", compareResult.framework_a.name, compareResult.framework_b.name, "Status"].map(h => (
                          <th key={h} style={{ padding: "10px 14px", textAlign: "left", color: "#38bdf8", fontSize: "0.8rem" }}>{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {compareResult.clause_details.map((c, i) => {
                        const aInfo = c[compareResult.framework_a.name]
                        const bInfo = c[compareResult.framework_b.name]
                        return (
                          <tr key={i} style={{ borderTop: "1px solid #334155", background: c.gap ? "#1a0a0a" : "transparent" }}>
                            <td style={{ padding: "10px 14px", color: "#e2e8f0", fontSize: "0.8rem", maxWidth: "250px" }}>{c.clause_text}</td>
                            <td style={{ padding: "10px 14px", fontSize: "0.78rem" }}>
                              <div style={{ color: "#38bdf8" }}>{aInfo?.matched_control}</div>
                              <div style={{ color: "#94a3b8", fontSize: "0.72rem" }}>{aInfo?.matched_title?.substring(0, 40)}...</div>
                              <div style={{ marginTop: "4px" }}>{aInfo && confBadge(aInfo.confidence)}</div>
                            </td>
                            <td style={{ padding: "10px 14px", fontSize: "0.78rem" }}>
                              <div style={{ color: "#a78bfa" }}>{bInfo?.matched_control}</div>
                              <div style={{ color: "#94a3b8", fontSize: "0.72rem" }}>{bInfo?.matched_title?.substring(0, 40)}...</div>
                              <div style={{ marginTop: "4px" }}>{bInfo && confBadge(bInfo.confidence)}</div>
                            </td>
                            <td style={{ padding: "10px 14px" }}>
                              {c.both_covered
                                ? <span style={{ color: "#22c55e", fontWeight: "bold" }}>✅ Covered</span>
                                : <span style={{ color: "#ef4444", fontWeight: "bold" }}>⚠️ Gap</span>
                              }
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        )}

        {/* LIVE DEMO TAB */}
        {activeTab === "demo" && (
          <div>
            <div style={{ background: "#1e293b", borderRadius: "12px", padding: "24px", marginBottom: "20px", border: "1px solid #38bdf8" }}>
              <h3 style={{ margin: "0 0 8px", color: "#38bdf8" }}>🎯 Live End-to-End Demo</h3>
              <p style={{ color: "#94a3b8", marginBottom: "20px", fontSize: "0.85rem" }}>Type any compliance text or ISO Control ID to see real-time NLP + TF-IDF mapping.</p>
              <div style={{ marginBottom: "20px" }}>
                <label style={{ color: "#e2e8f0", fontSize: "0.9rem", fontWeight: "bold", display: "block", marginBottom: "8px" }}>📝 Enter compliance text</label>
                <textarea value={searchQuery} onChange={e => setSearchQuery(e.target.value)} rows={3}
                  placeholder="e.g. A set of policies for information security shall be defined and approved by management..."
                  style={{ width: "100%", padding: "12px", borderRadius: "8px", border: "1px solid #334155",
                    background: "#0f172a", color: "#e2e8f0", fontSize: "0.9rem", resize: "vertical", boxSizing: "border-box" }} />
                <button onClick={handleLiveSearch} disabled={searching || !searchQuery.trim()}
                  style={{ marginTop: "10px", background: "#38bdf8", color: "#0f172a", padding: "10px 24px",
                    borderRadius: "8px", border: "none", cursor: "pointer", fontWeight: "bold" }}>
                  {searching ? "⏳ Processing..." : "🚀 Run NLP + TF-IDF Mapping"}
                </button>
              </div>
              <div style={{ borderTop: "1px solid #334155", paddingTop: "16px" }}>
                <label style={{ color: "#e2e8f0", fontSize: "0.9rem", fontWeight: "bold", display: "block", marginBottom: "8px" }}>🔍 Search by ISO Control ID</label>
                <div style={{ display: "flex", gap: "10px" }}>
                  <input value={isoSearch} onChange={e => setIsoSearch(e.target.value)} placeholder="e.g. A.5.1"
                    style={{ flex: 1, padding: "10px 14px", borderRadius: "8px", border: "1px solid #334155", background: "#0f172a", color: "#e2e8f0", fontSize: "0.9rem" }}
                    onKeyDown={e => e.key === "Enter" && handleIsoSearch()} />
                  <button onClick={handleIsoSearch} disabled={searching || !isoSearch.trim()}
                    style={{ background: "#a78bfa", color: "#0f172a", padding: "10px 24px", borderRadius: "8px", border: "none", cursor: "pointer", fontWeight: "bold" }}>
                    🔍 Search
                  </button>
                </div>
                <p style={{ color: "#64748b", fontSize: "0.8rem", marginTop: "6px" }}>Try: A.5.1, A.8.7, A.6.3, A.8.15</p>
              </div>
            </div>

            {searchResult && (
              <div style={{ background: "#1e293b", borderRadius: "12px", padding: "20px", marginBottom: "16px" }}>
                <h4 style={{ color: "#38bdf8", margin: "0 0 16px" }}>🔄 Processing Results</h4>
                <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: "10px", marginBottom: "16px" }}>
                  {[
                    { num: "1", label: "Keywords", value: `${searchResult.processing_steps.step_1_keyword_detection.keyword_count} found`, detail: searchResult.processing_steps.step_1_keyword_detection.matched_keywords.join(", ") || "None", color: "#38bdf8" },
                    { num: "2", label: "NLP", value: `${searchResult.processing_steps.step_2_nlp_processing.sentence_count} sentence(s)`, detail: searchResult.processing_steps.step_2_nlp_processing.is_compliance_clause ? "✅ Compliance clause" : "⚠️ No keywords", color: "#22c55e" },
                    { num: "3", label: "TF-IDF", value: `${searchResult.processing_steps.step_3_tfidf_matching.corpus_size} controls searched`, detail: "Cosine similarity matching", color: "#a78bfa" }
                  ].map(s => (
                    <div key={s.num} style={{ background: "#0f172a", borderRadius: "8px", padding: "14px", borderLeft: `4px solid ${s.color}` }}>
                      <div style={{ color: s.color, fontWeight: "bold", marginBottom: "4px" }}>Step {s.num}: {s.label}</div>
                      <div style={{ color: "#e2e8f0", fontSize: "0.9rem", fontWeight: "bold" }}>{s.value}</div>
                      <div style={{ color: "#64748b", fontSize: "0.75rem", marginTop: "4px" }}>{s.detail}</div>
                    </div>
                  ))}
                </div>
                {searchResult.best_match && (
                  <div style={{ background: "#14532d", borderRadius: "8px", padding: "14px", marginBottom: "12px", border: "1px solid #22c55e" }}>
                    <div style={{ color: "#22c55e", fontWeight: "bold", marginBottom: "6px" }}>🏆 Best Match: {searchResult.best_match.nist_control_id}</div>
                    <div style={{ color: "#e2e8f0" }}>{searchResult.best_match.nist_control_title}</div>
                    <div style={{ display: "flex", gap: "12px", alignItems: "center", marginTop: "8px" }}>
                      {confBadge(searchResult.best_match.confidence_score)}
                      <span style={{ color: "#94a3b8", fontSize: "0.85rem" }}>Function: {searchResult.best_match.nist_function}</span>
                    </div>
                  </div>
                )}
                {searchResult.top_nist_matches.map((m, i) => (
                  <div key={i} style={{ background: "#0f172a", borderRadius: "8px", padding: "12px", marginBottom: "6px", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <div>
                      <span style={{ color: "#a78bfa", fontWeight: "bold", fontSize: "0.9rem" }}>{m.nist_control_id}</span>
                      <span style={{ color: "#e2e8f0", fontSize: "0.85rem", marginLeft: "10px" }}>{m.nist_control_title}</span>
                    </div>
                    {confBadge(m.confidence_score)}
                  </div>
                ))}
              </div>
            )}

            {isoResult && (
              <div style={{ background: "#1e293b", borderRadius: "12px", padding: "20px" }}>
                <h4 style={{ color: "#38bdf8", margin: "0 0 14px" }}>ISO Control: {isoResult.source_control?.id}</h4>
                <div style={{ background: "#0f172a", borderRadius: "8px", padding: "14px", marginBottom: "12px", borderLeft: "4px solid #38bdf8" }}>
                  <div style={{ color: "#38bdf8", fontWeight: "bold" }}>{isoResult.source_control?.title}</div>
                  <div style={{ color: "#94a3b8", fontSize: "0.85rem", marginTop: "6px" }}>{isoResult.source_control?.text}</div>
                </div>
                {isoResult.pre_mapped_result && (
                  <div style={{ background: "#14532d", borderRadius: "8px", padding: "14px", marginBottom: "12px", border: "1px solid #22c55e" }}>
                    <div style={{ color: "#22c55e", fontWeight: "bold", marginBottom: "6px" }}>✅ Mapped NIST Control</div>
                    <div style={{ color: "#e2e8f0" }}>{isoResult.pre_mapped_result.nist_control_id} — {isoResult.pre_mapped_result.nist_control_title}</div>
                    <div style={{ marginTop: "8px" }}>{confBadge(isoResult.pre_mapped_result.confidence_score)}</div>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* MAPPINGS */}
        {activeTab === "mappings" && (
          <div style={{ background: "#1e293b", borderRadius: "12px", overflow: "hidden", overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr style={{ background: "#0f172a" }}>
                  {["ISO 27001", "Title", "NIST CSF", "Confidence", "Gap"].map(h => (
                    <th key={h} style={{ padding: "12px 16px", textAlign: "left", color: "#38bdf8", fontSize: "0.85rem" }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {mappings.map((m, i) => (
                  <tr key={i} style={{ borderTop: "1px solid #334155" }}>
                    <td style={{ padding: "12px 16px", color: "#38bdf8", fontWeight: "bold" }}>{m.source_control_id}</td>
                    <td style={{ padding: "12px 16px", color: "#e2e8f0", fontSize: "0.85rem" }}>{m.source_control_title}</td>
                    <td style={{ padding: "12px 16px", color: "#a78bfa" }}>{m.target_control_id}</td>
                    <td style={{ padding: "12px 16px" }}>{confBadge(m.confidence_score)}</td>
                    <td style={{ padding: "12px 16px", color: "#94a3b8", fontSize: "0.8rem" }}>{m.gap_description || "✅ Full Match"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* NLP */}
        {activeTab === "nlp" && (
          <div>
            <div style={{ background: "#1e293b", borderRadius: "12px", padding: "24px", marginBottom: "20px" }}>
              <h3 style={{ margin: "0 0 12px", color: "#e2e8f0" }}>🧠 NLP Clause Extraction Demo</h3>
              <p style={{ color: "#94a3b8", marginBottom: "16px" }}>TF-IDF powered NLP extraction on sample ISO 27001 text.</p>
              <button onClick={runNlpDemo} disabled={loading}
                style={{ background: "#38bdf8", color: "#0f172a", padding: "10px 24px", borderRadius: "8px", border: "none", cursor: "pointer", fontWeight: "bold" }}>
                {loading ? "Processing..." : "▶ Run NLP Demo"}
              </button>
            </div>
            {nlpResult && (
              <div>
                <div style={{ color: "#22c55e", marginBottom: "14px" }}>
                  ✅ <strong>{nlpResult.total_clauses_found}</strong> clauses | Avg Confidence: <strong>{nlpResult.average_confidence}%</strong>
                </div>
                {nlpResult.clauses.map((c, i) => (
                  <div key={i} style={{ background: "#1e293b", borderRadius: "8px", padding: "14px", marginBottom: "8px", borderLeft: "3px solid #38bdf8" }}>
                    <div style={{ color: "#38bdf8", fontSize: "0.8rem", marginBottom: "4px" }}>{c.clause_id} | {Math.round(c.confidence * 100)}%</div>
                    <div style={{ color: "#e2e8f0", fontSize: "0.9rem" }}>{c.text}</div>
                    <div style={{ color: "#64748b", fontSize: "0.75rem", marginTop: "4px" }}>Keywords: {c.matched_keywords.join(", ")}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* UPLOAD */}
        {activeTab === "upload" && (
          <div>
            <div style={{ background: "#1e293b", borderRadius: "12px", padding: "24px", marginBottom: "20px" }}>
              <h3 style={{ margin: "0 0 12px", color: "#e2e8f0" }}>📤 Upload Documents for Auto-Mapping</h3>
              <p style={{ color: "#94a3b8", marginBottom: "16px" }}>Upload 2+ PDF or TXT files for combined NLP analysis.</p>
              <div style={{ display: "flex", gap: "12px", alignItems: "center", marginBottom: "12px", flexWrap: "wrap" }}>
                <input type="file" accept=".pdf,.txt" multiple onChange={handleFilesChange}
                  style={{ color: "#e2e8f0", background: "#0f172a", border: "1px solid #334155", borderRadius: "8px", padding: "10px", fontSize: "0.85rem" }} />
                <button onClick={handleMultiUpload} disabled={uploading || selectedFiles.length === 0}
                  style={{ background: uploading ? "#475569" : "#22c55e", color: "#0f172a", padding: "10px 24px",
                    borderRadius: "8px", border: "none", cursor: uploading ? "not-allowed" : "pointer", fontWeight: "bold" }}>
                  {uploading ? "⏳ Analyzing..." : `🚀 Upload (${selectedFiles.length})`}
                </button>
                {uploadResult && (
                  <button onClick={handleDownloadUploadReport}
                    style={{ background: "#a78bfa", color: "#0f172a", padding: "10px 24px", borderRadius: "8px", border: "none", cursor: "pointer", fontWeight: "bold" }}>
                    📄 Download Report
                  </button>
                )}
              </div>
              {uploadError && <div style={{ background: "#7f1d1d", color: "#fca5a5", padding: "10px 16px", borderRadius: "8px", fontSize: "0.85rem" }}>⚠️ {uploadError}</div>}
            </div>
            {uploadResult && (
              <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "14px" }}>
                {[
                  { label: "Files", value: uploadResult.combined_stats.total_files, color: "#38bdf8" },
                  { label: "Clauses", value: uploadResult.combined_stats.total_clauses_mapped, color: "#22c55e" },
                  { label: "Confidence", value: `${uploadResult.combined_stats.average_confidence}%`, color: "#a78bfa" },
                  { label: "High Conf.", value: uploadResult.combined_stats.high_confidence_count, color: "#f59e0b" },
                ].map(card => (
                  <div key={card.label} style={{ background: "#1e293b", borderRadius: "12px", padding: "16px", borderTop: `3px solid ${card.color}` }}>
                    <div style={{ fontSize: "1.6rem", fontWeight: "bold", color: card.color }}>{card.value}</div>
                    <div style={{ color: "#94a3b8", fontSize: "0.8rem" }}>{card.label}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {activeTab === "combined" && <CombinedAnalysis />}

        {/* HISTORY */}
        {activeTab === "history" && (
          <div>
            <div style={{ background: "#1e293b", borderRadius: "12px", padding: "20px", marginBottom: "16px" }}>
              <h3 style={{ margin: 0, color: "#e2e8f0" }}>📋 Upload History</h3>
            </div>
            {!history ? (
              <div style={{ color: "#94a3b8", textAlign: "center", padding: "40px" }}>Loading...</div>
            ) : history.total_batches === 0 ? (
              <div style={{ background: "#1e293b", borderRadius: "12px", padding: "40px", textAlign: "center", color: "#94a3b8" }}>No upload history yet.</div>
            ) : (
              history.history.map((batch, i) => (
                <div key={i} style={{ background: "#1e293b", borderRadius: "12px", padding: "18px", marginBottom: "10px", border: "1px solid #334155" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "10px" }}>
                    <span style={{ color: "#38bdf8", fontWeight: "bold" }}>Batch #{batch.upload_id}</span>
                    <span style={{ color: "#94a3b8", fontSize: "0.8rem" }}>{batch.created_at ? new Date(batch.created_at).toLocaleString() : "N/A"}</span>
                  </div>
                  <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: "10px" }}>
                    {[
                      { label: "Files", value: batch.total_files, color: "#38bdf8" },
                      { label: "Clauses", value: batch.total_clauses_mapped, color: "#22c55e" },
                      { label: "Confidence", value: `${batch.average_confidence}%`, color: "#a78bfa" }
                    ].map(s => (
                      <div key={s.label} style={{ background: "#0f172a", borderRadius: "8px", padding: "10px" }}>
                        <div style={{ fontSize: "1.2rem", fontWeight: "bold", color: s.color }}>{s.value}</div>
                        <div style={{ color: "#94a3b8", fontSize: "0.75rem" }}>{s.label}</div>
                      </div>
                    ))}
                  </div>
                </div>
              ))
            )}
          </div>
        )}

      </div>
    </div>
  )
}
