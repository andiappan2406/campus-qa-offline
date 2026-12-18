"use client";

import React, { useState, useEffect, useRef } from "react";
import {
  FileText,
  UploadCloud,
  Trash2,
  CheckCircle2,
  AlertCircle,
  Loader2,
  X,
  FileCheck,
  BookOpen,
  Sparkles,
  HelpCircle,
  Database,
  RefreshCw,
  Table as TableIcon,
  Eye,
  Scissors,
  ArrowRight,
  Layers,
  Check,
  Copy,
  Download,
} from "lucide-react";

interface PdfDocument {
  pdf_id: string;
  filename: string;
  filepath: string;
  total_pages: number;
  total_chunks: number;
  file_size_kb: number;
  uploaded_at: string;
  status: string;
}

interface TableColumnInfo {
  name: string;
  type: string;
}

interface DatabaseTableInfo {
  table_name: string;
  row_count: number;
  columns: TableColumnInfo[];
  is_pdf_table: boolean;
}

interface TablePreviewData {
  table_name: string;
  total_rows: number;
  columns: TableColumnInfo[];
  rows: Record<string, unknown>[];
  is_pdf_table: boolean;
}

interface PdfDatabaseModalProps {
  isOpen: boolean;
  onClose: () => void;
  onAskQuestion?: (question: string) => void;
}

export function PdfDatabaseModal({
  isOpen,
  onClose,
  onAskQuestion,
}: PdfDatabaseModalProps) {
  const [activeTab, setActiveTab] = useState<"documents" | "tables">("documents");
  const [documents, setDocuments] = useState<PdfDocument[]>([]);
  const [tables, setTables] = useState<DatabaseTableInfo[]>([]);
  const [isLoadingDocs, setIsLoadingDocs] = useState(false);
  const [isLoadingTables, setIsLoadingTables] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [previewData, setPreviewData] = useState<TablePreviewData | null>(null);
  const [isLoadingPreview, setIsLoadingPreview] = useState(false);
  const [deduplicatingTable, setDeduplicatingTable] = useState<string | null>(null);
  const [copiedCell, setCopiedCell] = useState<string | null>(null);
  const [copiedPreview, setCopiedPreview] = useState(false);

  const copyPreviewCsv = (columns: { name: string }[], rows: Record<string, unknown>[]) => {
    const colNames = columns.map((c) => c.name);
    const csvContent = [
      colNames.map((c) => `"${c.replace(/"/g, '""')}"`).join(","),
      ...rows.map((r) =>
        colNames.map((c) => `"${String(r[c] ?? "").replace(/"/g, '""')}"`).join(",")
      ),
    ].join("\n");
    navigator.clipboard.writeText(csvContent);
    setCopiedPreview(true);
    setTimeout(() => setCopiedPreview(false), 2000);
  };

  const downloadPreviewCsv = (
    tableName: string,
    columns: { name: string }[],
    rows: Record<string, unknown>[]
  ) => {
    const colNames = columns.map((c) => c.name);
    const csvContent = [
      colNames.map((c) => `"${c.replace(/"/g, '""')}"`).join(","),
      ...rows.map((r) =>
        colNames.map((c) => `"${String(r[c] ?? "").replace(/"/g, '""')}"`).join(",")
      ),
    ].join("\n");
    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${tableName}_export.csv`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  const fileInputRef = useRef<HTMLInputElement>(null);

  // Fetch registered PDF documents
  const fetchDocuments = async () => {
    setIsLoadingDocs(true);
    try {
      const endpoints = ["/api/v1/pdf/documents"];
      let loaded = false;
      for (const ep of endpoints) {
        try {
          const res = await fetch(ep, { signal: AbortSignal.timeout(3000) });
          if (res.ok) {
            const data = await res.json();
            setDocuments(data.documents || []);
            loaded = true;
            break;
          }
        } catch {
          // Continue to next endpoint
        }
      }
      if (!loaded) setDocuments([]);
    } catch {
      setDocuments([]);
    } finally {
      setIsLoadingDocs(false);
    }
  };

  // Fetch all database tables
  const fetchTables = async () => {
    setIsLoadingTables(true);
    try {
      const endpoints = ["/api/v1/database/tables"];
      let loaded = false;
      for (const ep of endpoints) {
        try {
          const res = await fetch(ep, { signal: AbortSignal.timeout(3000) });
          if (res.ok) {
            const data = await res.json();
            setTables(data.tables || []);
            loaded = true;
            break;
          }
        } catch {
          // Continue to next endpoint
        }
      }
      if (!loaded) setTables([]);
    } catch {
      setTables([]);
    } finally {
      setIsLoadingTables(false);
    }
  };

  // Fetch live table preview
  const fetchTablePreview = async (tableName: string) => {
    setIsLoadingPreview(true);
    setPreviewData(null);
    try {
      const endpoints = [
        `/api/v1/database/tables/${encodeURIComponent(tableName)}/preview`,
      ];
      for (const ep of endpoints) {
        try {
          const res = await fetch(ep, { signal: AbortSignal.timeout(4000) });
          if (res.ok) {
            const data = await res.json();
            setPreviewData(data);
            break;
          }
        } catch {
          // Continue to next endpoint
        }
      }
    } catch (err) {
      console.error("Preview fetch error:", err);
    } finally {
      setIsLoadingPreview(false);
    }
  };

  // Trigger on-demand deduplication routine
  const handleDeduplicate = async (tableName: string) => {
    setDeduplicatingTable(tableName);
    setUploadError(null);
    setUploadSuccess(null);
    try {
      const endpoints = [
        `/api/v1/database/deduplicate?table_name=${encodeURIComponent(tableName)}`,
      ];
      let handled = false;
      for (const ep of endpoints) {
        try {
          const res = await fetch(ep, { method: "POST", signal: AbortSignal.timeout(6000) });
          if (res.ok) {
            const data = await res.json();
            const stats = data.deduplication_stats || {};
            const removed = stats.total_duplicates_removed || 0;
            if (removed > 0) {
              setUploadSuccess(`Deduplication Complete: Removed ${removed} duplicate rows from "${tableName}".`);
            } else {
              setUploadSuccess(`Clean Schema Verified: 0 duplicates found in "${tableName}". Table is 100% unique.`);
            }
            fetchTables();
            if (previewData && previewData.table_name === tableName) {
              fetchTablePreview(tableName);
            }
            handled = true;
            break;
          }
        } catch {
          // Continue
        }
      }
      if (!handled) {
        setUploadError(`Could not deduplicate table "${tableName}". Check backend connection.`);
      }
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Deduplication error.";
      setUploadError(message);
    } finally {
      setDeduplicatingTable(null);
    }
  };

  useEffect(() => {
    if (!isOpen) return;
    const timer = window.setTimeout(() => {
      void fetchDocuments();
      void fetchTables();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [isOpen]);

  const handleUploadFile = async (file: File) => {
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setUploadError("Only PDF files (.pdf) are supported.");
      return;
    }
    if (file.size > 35 * 1024 * 1024) {
      setUploadError("File size exceeds 35MB limit.");
      return;
    }

    setIsUploading(true);
    setUploadError(null);
    setUploadSuccess(null);

    const formData = new FormData();
    formData.append("file", file);

    const uploadEndpoints = ["/api/v1/pdf/upload"];
    let success = false;

    for (const ep of uploadEndpoints) {
      try {
        const res = await fetch(ep, {
          method: "POST",
          body: formData,
        });
        if (res.ok) {
          const data = await res.json();
          const dbInfo = data.database_conversion;
          let msg = `Successfully indexed "${file.name}" into Vector Knowledge Base (${data.document?.total_chunks || 0} chunks across ${data.document?.total_pages || 0} pages).`;
          if (dbInfo && dbInfo.table_name) {
            const dedup = dbInfo.deduplication || {};
            msg += ` Converted to SQL Table "${dbInfo.table_name}" with ${dbInfo.rows_inserted || 0} clean records (${dedup.total_duplicates_removed || 0} duplicates automatically removed).`;
          }
          setUploadSuccess(msg);
          fetchDocuments();
          fetchTables();
          success = true;
          break;
        } else {
          const err = await res.json().catch(() => ({}));
          setUploadError(err.detail || `Upload failed with status ${res.status}`);
        }
      } catch {
        // Try fallback endpoint
      }
    }

    if (!success && !uploadError) {
      setUploadError("Backend service unavailable. Please check that the server on port 9000 is active.");
    }
    setIsUploading(false);
  };

  const handleDelete = async (pdfId: string, filename: string) => {
    if (!confirm(`Are you sure you want to delete and unindex "${filename}"?`)) return;

    const deleteEndpoints = [
      `/api/v1/pdf/documents/${pdfId}`,
    ];

    for (const ep of deleteEndpoints) {
      try {
        const res = await fetch(ep, { method: "DELETE" });
        if (res.ok) {
          setDocuments((prev) => prev.filter((d) => d.pdf_id !== pdfId));
          setUploadSuccess(`Deleted and unindexed "${filename}".`);
          break;
        }
      } catch {
        // Try next endpoint
      }
    }
  };

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") {
      setDragActive(true);
    } else if (e.type === "dragleave") {
      setDragActive(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleUploadFile(e.dataTransfer.files[0]);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-black/75 backdrop-blur-md animate-in fade-in duration-200">
      <div className="relative w-full max-w-4xl max-h-[92vh] flex flex-col rounded-2xl bg-slate-900 border border-slate-800 shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-800 bg-slate-900/95 sticky top-0 z-10">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-rose-500/20 to-sky-500/20 border border-rose-500/30 flex items-center justify-center">
              <Database className="w-5 h-5 text-rose-400" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base font-semibold text-white">PDF-to-Database Engine & Deduplication Addon</h2>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-sky-500/15 text-sky-300 border border-sky-500/30 uppercase tracking-wide">
                  Neuro-Symbolic
                </span>
              </div>
              <p className="text-xs text-slate-400">
                Upload PDFs to extract structured SQL tables, eliminate duplicates automatically, and query via natural language.
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Tab Navigation */}
        <div className="flex items-center gap-2 px-5 pt-3 border-b border-slate-800/80 bg-slate-950/60">
          <button
            type="button"
            onClick={() => setActiveTab("documents")}
            className={`flex items-center gap-2 px-3.5 py-2 text-xs font-semibold rounded-t-lg border-b-2 transition-all cursor-pointer ${
              activeTab === "documents"
                ? "border-rose-400 text-rose-300 bg-rose-500/10"
                : "border-transparent text-slate-400 hover:text-slate-200 hover:bg-slate-900/50"
            }`}
          >
            <BookOpen className="w-3.5 h-3.5" />
            <span>PDF Documents ({documents.length})</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("tables")}
            className={`flex items-center gap-2 px-3.5 py-2 text-xs font-semibold rounded-t-lg border-b-2 transition-all cursor-pointer ${
              activeTab === "tables"
                ? "border-sky-400 text-sky-300 bg-sky-500/10"
                : "border-transparent text-slate-400 hover:text-slate-200 hover:bg-slate-900/50"
            }`}
          >
            <TableIcon className="w-3.5 h-3.5" />
            <span>Database Tables & Deduplication ({tables.length})</span>
          </button>
        </div>

        {/* Content Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          {/* Feedback messages */}
          {uploadError && (
            <div className="flex items-center gap-2.5 p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-red-300 text-xs animate-in fade-in">
              <AlertCircle className="w-4 h-4 shrink-0 text-red-400" />
              <span>{uploadError}</span>
            </div>
          )}
          {uploadSuccess && (
            <div className="flex items-center gap-2.5 p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-300 text-xs animate-in fade-in">
              <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-400" />
              <span>{uploadSuccess}</span>
            </div>
          )}

          {activeTab === "documents" ? (
            <>
              {/* Upload Dropzone */}
              <div
                onDragEnter={handleDrag}
                onDragLeave={handleDrag}
                onDragOver={handleDrag}
                onDrop={handleDrop}
                onClick={() => fileInputRef.current?.click()}
                className={`border-2 border-dashed rounded-xl p-6 text-center cursor-pointer transition-all duration-200 ${
                  dragActive
                    ? "border-rose-400 bg-rose-500/10 scale-[0.99]"
                    : "border-slate-700 hover:border-slate-600 bg-slate-950/40 hover:bg-slate-800/40"
                }`}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf"
                  className="hidden"
                  onChange={(e) => {
                    if (e.target.files && e.target.files[0]) {
                      handleUploadFile(e.target.files[0]);
                    }
                  }}
                />
                {isUploading ? (
                  <div className="flex flex-col items-center justify-center py-3 space-y-2">
                    <Loader2 className="w-8 h-8 text-rose-400 animate-spin" />
                    <p className="text-sm font-medium text-slate-200">
                      Extracting tables, deduplicating records, and embedding into Vector RAG...
                    </p>
                    <p className="text-xs text-slate-400">Creating queryable SQL table & FAISS vector indices</p>
                  </div>
                ) : (
                  <div className="flex flex-col items-center justify-center py-2 space-y-2">
                    <div className="w-12 h-12 rounded-full bg-slate-800/80 flex items-center justify-center text-slate-400 border border-slate-700">
                      <UploadCloud className="w-6 h-6 text-rose-400" />
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-slate-200">
                        Click to select or drag & drop PDF files here
                      </p>
                      <p className="text-xs text-slate-400 mt-0.5">
                        Converts student lists, marks, entrance results, or handbooks into SQL tables (with auto duplicate removal)
                      </p>
                    </div>
                  </div>
                )}
              </div>

              {/* Active PDF Documents List */}
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider flex items-center gap-1.5">
                    <BookOpen className="w-3.5 h-3.5 text-rose-400" />
                    Indexed PDF Documents ({documents.length})
                  </h3>
                  <button
                    type="button"
                    onClick={fetchDocuments}
                    className="text-[11px] text-slate-400 hover:text-white transition-colors cursor-pointer"
                  >
                    Refresh List
                  </button>
                </div>

                {isLoadingDocs ? (
                  <div className="flex items-center justify-center py-8">
                    <Loader2 className="w-6 h-6 text-rose-400 animate-spin" />
                  </div>
                ) : documents.length === 0 ? (
                  <div className="text-center py-8 px-4 rounded-xl border border-slate-800/80 bg-slate-950/20">
                    <FileCheck className="w-8 h-8 text-slate-600 mx-auto mb-2" />
                    <p className="text-sm font-medium text-slate-300">No external PDF documents uploaded yet</p>
                    <p className="text-xs text-slate-500 mt-1 max-w-sm mx-auto">
                      Upload an official college PDF above to enable questions with exact page citations and SQL queries.
                    </p>
                  </div>
                ) : (
                  <div className="space-y-2.5">
                    {documents.map((doc) => (
                      <div
                        key={doc.pdf_id}
                        className="flex flex-col sm:flex-row sm:items-center justify-between p-3.5 rounded-xl border border-slate-800 bg-slate-950/50 hover:border-slate-700 transition-all gap-3"
                      >
                        <div className="flex items-start gap-3 min-w-0">
                          <div className="w-8 h-8 rounded-lg bg-rose-500/10 border border-rose-500/20 flex items-center justify-center shrink-0 mt-0.5">
                            <FileText className="w-4 h-4 text-rose-400" />
                          </div>
                          <div className="min-w-0">
                            <h4 className="text-sm font-medium text-slate-200 truncate" title={doc.filename}>
                              {doc.filename}
                            </h4>
                            <div className="flex flex-wrap items-center gap-2 mt-1 text-[11px] text-slate-400">
                              <span className="px-1.5 py-0.2 rounded bg-slate-800 text-slate-300 font-mono">
                                {doc.total_pages} {doc.total_pages === 1 ? "page" : "pages"}
                              </span>
                              <span>•</span>
                              <span className="text-rose-300 font-medium">{doc.total_chunks} chunks indexed</span>
                              <span>•</span>
                              <span>{doc.file_size_kb} KB</span>
                              <span>•</span>
                              <span className="text-slate-500">{new Date(doc.uploaded_at).toLocaleDateString()}</span>
                            </div>
                          </div>
                        </div>

                        <div className="flex items-center gap-2 self-end sm:self-center shrink-0">
                          {onAskQuestion && (
                            <button
                              type="button"
                              onClick={() => {
                                onAskQuestion(`What are the key details outlined in ${doc.filename}?`);
                                onClose();
                              }}
                              className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-rose-500/10 text-rose-300 hover:bg-rose-500/20 border border-rose-500/25 transition-all cursor-pointer"
                            >
                              <Sparkles className="w-3 h-3" />
                              <span>Ask Questions</span>
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() => handleDelete(doc.pdf_id, doc.filename)}
                            title="Delete and unindex from memory"
                            className="p-1.5 rounded-lg text-slate-400 hover:text-red-400 hover:bg-red-500/10 transition-colors cursor-pointer"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          ) : (
            /* Tables Tab */
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider flex items-center gap-1.5">
                    <Database className="w-3.5 h-3.5 text-sky-400" />
                    Relational Tables & Addon Schemas ({tables.length})
                  </h3>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Click &ldquo;Preview&rdquo; to inspect rows, &ldquo;Deduplicate&rdquo; to purge redundant records, or &ldquo;Query&rdquo; to ask in natural language.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={fetchTables}
                  className="flex items-center gap-1 text-[11px] text-slate-400 hover:text-white transition-colors cursor-pointer"
                >
                  <RefreshCw className="w-3 h-3" />
                  <span>Refresh</span>
                </button>
              </div>

              {isLoadingTables ? (
                <div className="flex items-center justify-center py-12">
                  <Loader2 className="w-6 h-6 text-sky-400 animate-spin" />
                </div>
              ) : tables.length === 0 ? (
                <div className="text-center py-8 px-4 rounded-xl border border-slate-800 bg-slate-950/20">
                  <Database className="w-8 h-8 text-slate-600 mx-auto mb-2" />
                  <p className="text-sm font-medium text-slate-300">No database tables available</p>
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {tables.map((tbl) => {
                    const isDeduplicating = deduplicatingTable === tbl.table_name;
                    return (
                      <div
                        key={tbl.table_name}
                        className={`p-3.5 rounded-xl border transition-all flex flex-col justify-between gap-3 ${
                          tbl.is_pdf_table
                            ? "bg-rose-950/20 border-rose-800/40 hover:border-rose-700/60"
                            : "bg-slate-950/50 border-slate-800 hover:border-slate-700"
                        }`}
                      >
                        <div>
                          <div className="flex items-center justify-between gap-2 mb-1.5">
                            <span className="font-mono text-xs font-bold text-white flex items-center gap-1.5 truncate">
                              <TableIcon className={`w-3.5 h-3.5 shrink-0 ${tbl.is_pdf_table ? "text-rose-400" : "text-sky-400"}`} />
                              <span className="truncate">{tbl.table_name}</span>
                            </span>
                            <span
                              className={`px-2 py-0.5 rounded-full text-[10px] font-semibold shrink-0 border ${
                                tbl.is_pdf_table
                                  ? "bg-rose-500/15 text-rose-300 border-rose-500/30"
                                  : "bg-slate-800 text-slate-300 border-slate-700"
                              }`}
                            >
                              {tbl.is_pdf_table ? "PDF Table" : "System Table"}
                            </span>
                          </div>

                          <div className="flex items-center gap-2 text-[11px] text-slate-400 mb-2">
                            <span className="font-mono font-semibold text-slate-200">{tbl.row_count.toLocaleString()}</span> rows
                            <span>•</span>
                            <span>{tbl.columns.length} columns</span>
                          </div>

                          {/* Column Pills */}
                          <div className="flex flex-wrap gap-1 max-h-16 overflow-y-auto">
                            {tbl.columns.map((col, idx) => (
                              <span
                                key={idx}
                                className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-800 text-[10px] text-slate-300 font-mono"
                                title={`Type: ${col.type}`}
                              >
                                {col.name} <span className="text-slate-500 text-[9px]">({col.type})</span>
                              </span>
                            ))}
                          </div>
                        </div>

                        {/* Actions */}
                        <div className="flex items-center justify-between pt-2 border-t border-slate-800/80 gap-1.5">
                          <button
                            type="button"
                            onClick={() => fetchTablePreview(tbl.table_name)}
                            className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium bg-slate-800/70 hover:bg-slate-800 text-slate-200 border border-slate-700/60 transition-colors cursor-pointer"
                          >
                            <Eye className="w-3 h-3 text-sky-400" />
                            <span>Preview</span>
                          </button>

                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              disabled={isDeduplicating}
                              onClick={() => handleDeduplicate(tbl.table_name)}
                              title="Purge exact and fuzzy duplicate rows from table"
                              className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium bg-amber-500/10 hover:bg-amber-500/20 text-amber-300 border border-amber-500/25 transition-colors cursor-pointer disabled:opacity-50"
                            >
                              {isDeduplicating ? (
                                <Loader2 className="w-3 h-3 animate-spin" />
                              ) : (
                                <Scissors className="w-3 h-3" />
                              )}
                              <span>Deduplicate</span>
                            </button>

                            {onAskQuestion && (
                              <button
                                type="button"
                                onClick={() => {
                                  onAskQuestion(`Show all records from ${tbl.table_name}`);
                                  onClose();
                                }}
                                className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium bg-sky-500/15 hover:bg-sky-500/25 text-sky-300 border border-sky-500/30 transition-colors cursor-pointer"
                              >
                                <Sparkles className="w-3 h-3" />
                                <span>Query</span>
                              </button>
                            )}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}

              {/* Table Preview Drawer */}
              {isLoadingPreview && (
                <div className="p-6 rounded-xl border border-slate-800 bg-slate-950/60 text-center flex flex-col items-center gap-2">
                  <Loader2 className="w-6 h-6 text-sky-400 animate-spin" />
                  <p className="text-xs text-slate-400">Loading table preview...</p>
                </div>
              )}

              {previewData && (
                <div className="p-4 rounded-xl border border-sky-500/30 bg-[#070b14] space-y-3 shadow-2xl animate-in fade-in duration-150">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <TableIcon className="w-4 h-4 text-sky-400" />
                      <h4 className="text-xs font-semibold text-white font-mono">
                        {previewData.table_name} (Showing top {previewData.rows.length} of {previewData.total_rows} rows)
                      </h4>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => copyPreviewCsv(previewData.columns, previewData.rows)}
                        className="flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-mono text-slate-300 hover:text-white bg-slate-900 border border-slate-700/80 cursor-pointer"
                        title="Copy table to clipboard as CSV"
                      >
                        {copiedPreview ? (
                          <>
                            <Check className="w-3 h-3 text-emerald-400" />
                            <span className="text-emerald-300">Copied</span>
                          </>
                        ) : (
                          <>
                            <Copy className="w-3 h-3 text-slate-400" />
                            <span>Copy CSV</span>
                          </>
                        )}
                      </button>
                      <button
                        type="button"
                        onClick={() => downloadPreviewCsv(previewData.table_name, previewData.columns, previewData.rows)}
                        className="flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-mono text-sky-400 hover:text-sky-300 bg-sky-950/60 border border-sky-800/80 cursor-pointer"
                        title="Download table as .CSV file"
                      >
                        <Download className="w-3 h-3" />
                        <span>Download CSV</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setPreviewData(null)}
                        className="text-slate-400 hover:text-white p-1 rounded-lg cursor-pointer"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>

                  <div className="overflow-x-auto rounded-lg border border-slate-800 max-h-60 overflow-y-auto">
                    <table className="w-full text-left text-xs border-collapse">
                      <thead className="sticky top-0 bg-slate-900 border-b border-slate-800">
                        <tr>
                          {previewData.columns.map((c, idx) => (
                            <th key={idx} className="py-2 px-3 text-[11px] font-semibold text-sky-300 font-mono whitespace-nowrap">
                              {c.name}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800/60 bg-slate-950/40">
                        {previewData.rows.map((row, rIdx) => (
                          <tr key={rIdx} className="hover:bg-slate-800/30 transition-colors">
                            {previewData.columns.map((c, cIdx) => (
                              <td key={cIdx} className="py-1.5 px-3 text-slate-200 whitespace-nowrap font-mono text-[11px]">
                                {String(row[c.name] ?? "")}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Explanation Footer Card */}
          <div className="p-3.5 rounded-xl border border-slate-800/80 bg-slate-950/40 text-xs text-slate-400 space-y-1.5">
            <div className="flex items-center gap-1.5 font-semibold text-slate-300">
              <HelpCircle className="w-3.5 h-3.5 text-rose-400" />
              <span>How PDF Addon & Deduplication Work:</span>
            </div>
            <p>
              When a PDF is uploaded, tabular data is automatically extracted, passed through SHA-256 cryptographic exact deduplication and fuzzy key matching, then stored into dedicated SQLite tables (<code>tbl_*</code>).
            </p>
            <p className="text-slate-500">
              Concurrently, unstructured paragraphs are chunked and indexed into the FastEmbed FAISS vector index, allowing both exact relational SQL queries and semantic policy lookups with citations.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
