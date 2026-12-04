import React, { useRef, useState } from 'react';
import {
  Database,
  FileText,
  Globe,
  Loader2,
  Sparkles,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import { api } from '../api';
import type { DemoPreset, DocumentMeta } from '../types';

interface Props {
  documents: DocumentMeta[];
  presets: DemoPreset[];
  onRefresh: () => Promise<void>;
}

export const IngestStudio: React.FC<Props> = ({ documents, presets, onRefresh }) => {
  const [tab, setTab] = useState<'presets' | 'text' | 'file' | 'url'>('presets');
  const [title, setTitle] = useState('');
  const [text, setText] = useState('');
  const [url, setUrl] = useState('');
  const [chunkSize, setChunkSize] = useState(650);
  const [extractWithLlm, setExtractWithLlm] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<{ ok: boolean; msg: string } | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const runAction = async (label: string, fn: () => Promise<void>) => {
    setBusy(label);
    setStatusMsg(null);
    try {
      await fn();
      await onRefresh();
    } catch (err) {
      setStatusMsg({
        ok: false,
        msg: err instanceof Error ? err.message : String(err),
      });
    } finally {
      setBusy(null);
    }
  };

  const handleLoadPreset = (presetId: string, useLlm: boolean) =>
    runAction(`preset:${presetId}`, async () => {
      const res = await api.loadDemoPreset(presetId, useLlm);
      setStatusMsg({
        ok: true,
        msg: `Loaded ${res.documents.length} interconnected documents into FAISS + Knowledge Graph!`,
      });
    });

  const handleIngestText = (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !text.trim()) return;
    runAction('text', async () => {
      const res = await api.ingestText({
        title: title.trim(),
        text: text.trim(),
        chunk_size: chunkSize,
        chunk_overlap: 100,
        extract_with_llm: extractWithLlm,
      });
      setTitle('');
      setText('');
      setStatusMsg({
        ok: true,
        msg: `Indexed "${res.document.title}" (${res.document.chunk_count} chunks, ${res.document.entity_count} entities via ${res.document.extractor_model}).`,
      });
    });
  };

  const handleIngestUrl = (e: React.FormEvent) => {
    e.preventDefault();
    if (!url.trim()) return;
    runAction('url', async () => {
      const res = await api.ingestUrl({
        url: url.trim(),
        chunk_size: chunkSize,
        chunk_overlap: 100,
      });
      setUrl('');
      setStatusMsg({
        ok: true,
        msg: `Scraped & indexed "${res.document.title}" (${res.document.chunk_count} chunks, ${res.document.entity_count} entities).`,
      });
    });
  };

  const handleFiles = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const file = files[0];
    runAction('file', async () => {
      const res = await api.ingestFile(file, chunkSize, 100, extractWithLlm);
      setStatusMsg({
        ok: true,
        msg: `Parsed "${res.document.title}" (${res.document.chunk_count} chunks, ${res.document.entity_count} entities).`,
      });
    });
  };

  return (
    <div className="grid h-full grid-cols-1 gap-4 overflow-y-auto p-1 lg:grid-cols-12">
      {/* Left Ingestion Controls */}
      <div className="space-y-4 lg:col-span-7">
        <div className="rounded-2xl glass-panel p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-display text-lg font-bold text-white">Knowledge Ingestion Studio</h2>
              <p className="text-xs text-slate-400">
                Chunk documents, embed with 384d BGE into FAISS, and extract Neo4j triples via OpenRouter.
              </p>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <label className="flex cursor-pointer items-center gap-1.5 rounded-lg bg-slate-900 px-2.5 py-1.5 text-slate-300 ring-1 ring-slate-800">
                <input
                  type="checkbox"
                  checked={extractWithLlm}
                  onChange={(e) => setExtractWithLlm(e.target.checked)}
                  className="accent-cyan-400"
                />
                LLM Triple Extraction
              </label>
            </div>
          </div>

          {/* Tabs */}
          <div className="mt-4 flex flex-wrap gap-1.5 border-b border-slate-800 pb-3">
            {[
              { id: 'presets', label: '1-Click Datasets', icon: Sparkles },
              { id: 'file', label: 'Upload PDF / DOCX / MD', icon: UploadCloud },
              { id: 'text', label: 'Paste Text', icon: FileText },
              { id: 'url', label: 'Web URL', icon: Globe },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id as typeof tab)}
                  className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-medium transition ${
                    tab === item.id
                      ? 'bg-cyan-500/20 text-cyan-200 ring-1 ring-cyan-400/50'
                      : 'bg-slate-900/70 text-slate-400 hover:text-white'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {item.label}
                </button>
              );
            })}
          </div>

          {statusMsg && (
            <div
              className={`mt-4 rounded-xl px-3.5 py-2.5 text-xs ${
                statusMsg.ok
                  ? 'border border-emerald-500/30 bg-emerald-500/10 text-emerald-200'
                  : 'border border-rose-500/30 bg-rose-500/10 text-rose-200'
              }`}
            >
              {statusMsg.msg}
            </div>
          )}

          {/* Tab Content */}
          <div className="mt-4">
            {tab === 'presets' && (
              <div className="space-y-3">
                {presets.map((p) => (
                  <div
                    key={p.id}
                    className="flex flex-col justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-4 sm:flex-row sm:items-center"
                  >
                    <div>
                      <div className="font-display text-sm font-semibold text-white">{p.title}</div>
                      <p className="mt-0.5 text-xs text-slate-400">{p.description}</p>
                      <span className="mt-1.5 inline-block rounded-md bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-cyan-300">
                        {p.doc_count} documents
                      </span>
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      <button
                        disabled={Boolean(busy)}
                        onClick={() => handleLoadPreset(p.id, false)}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-3.5 py-2 text-xs font-semibold text-white transition hover:brightness-110 disabled:opacity-50"
                      >
                        {busy === `preset:${p.id}` ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Database className="h-3.5 w-3.5" />
                        )}
                        Instant Load
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {tab === 'file' && (
              <div
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  handleFiles(e.dataTransfer.files);
                }}
                onClick={() => fileInputRef.current?.click()}
                className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-700 bg-slate-900/40 p-10 text-center transition hover:border-cyan-400/60 hover:bg-slate-900/70"
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,.docx,.txt,.md,.html,.json,.csv"
                  onChange={(e) => handleFiles(e.target.files)}
                  className="hidden"
                />
                {busy === 'file' ? (
                  <Loader2 className="h-8 w-8 animate-spin text-cyan-400" />
                ) : (
                  <UploadCloud className="h-8 w-8 text-cyan-400" />
                )}
                <div className="mt-3 font-display text-sm font-semibold text-white">
                  {busy === 'file' ? 'Extracting & Embedding...' : 'Drop a file here or click to browse'}
                </div>
                <p className="mt-1 text-xs text-slate-400">Supports PDF, DOCX, Markdown, TXT, HTML, JSON, CSV</p>
              </div>
            )}

            {tab === 'text' && (
              <form onSubmit={handleIngestText} className="space-y-3">
                <input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Document Title (e.g., Quantum Computing Architecture)"
                  className="w-full rounded-xl border border-slate-800 bg-slate-900/80 px-3.5 py-2.5 text-xs text-white placeholder-slate-500 outline-none focus:border-cyan-400/60"
                />
                <textarea
                  rows={7}
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  placeholder="Paste technical articles, research notes, system specs..."
                  className="w-full rounded-xl border border-slate-800 bg-slate-900/80 p-3.5 text-xs text-white placeholder-slate-500 outline-none focus:border-cyan-400/60"
                />
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-2 text-xs text-slate-400">
                    <span>Chunk Size:</span>
                    <input
                      type="range"
                      min={300}
                      max={1500}
                      step={50}
                      value={chunkSize}
                      onChange={(e) => setChunkSize(Number(e.target.value))}
                      className="accent-cyan-400"
                    />
                    <span className="font-mono text-cyan-300">{chunkSize} chars</span>
                  </div>
                  <button
                    type="submit"
                    disabled={Boolean(busy) || !title.trim() || !text.trim()}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-cyan-500 to-violet-600 px-4 py-2 text-xs font-semibold text-white transition hover:brightness-110 disabled:opacity-40"
                  >
                    {busy === 'text' && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                    Extract Graph &amp; Embed
                  </button>
                </div>
              </form>
            )}

            {tab === 'url' && (
              <form onSubmit={handleIngestUrl} className="space-y-3">
                <input
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  placeholder="https://en.wikipedia.org/wiki/Graph_database"
                  className="w-full rounded-xl border border-slate-800 bg-slate-900/80 px-3.5 py-2.5 text-xs text-white placeholder-slate-500 outline-none focus:border-cyan-400/60"
                />
                <button
                  type="submit"
                  disabled={Boolean(busy) || !url.trim()}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:brightness-110 disabled:opacity-40"
                >
                  {busy === 'url' && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  Fetch Web Page &amp; Build Graph
                </button>
              </form>
            )}
          </div>
        </div>
      </div>

      {/* Right Document Registry */}
      <div className="lg:col-span-5">
        <div className="flex h-full flex-col rounded-2xl glass-panel p-5">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-display text-base font-bold text-white">
                Indexed Corpus ({documents.length})
              </h3>
              <p className="text-xs text-slate-400">Stored in FAISS IndexFlatIP &amp; Neo4j</p>
            </div>
            {documents.length > 0 && (
              <button
                onClick={() =>
                  runAction('reset', async () => {
                    await api.resetWorkspace();
                    setStatusMsg({ ok: true, msg: 'Cleared all documents, FAISS indices, and graph nodes.' });
                  })
                }
                className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-2.5 py-1 text-[11px] font-medium text-rose-300 hover:bg-rose-500/20"
              >
                Clear All
              </button>
            )}
          </div>

          <div className="mt-4 flex-1 space-y-2.5 overflow-y-auto pr-1">
            {documents.length === 0 ? (
              <div className="rounded-xl border border-slate-800/80 bg-slate-900/40 p-6 text-center text-xs text-slate-500">
                No documents indexed yet. Click <strong>Instant Load</strong> on a dataset to begin.
              </div>
            ) : (
              documents.map((doc) => (
                <div
                  key={doc.doc_id}
                  className="rounded-xl border border-slate-800/90 bg-slate-900/65 p-3.5"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="text-xs font-semibold text-white">{doc.title}</div>
                      <div className="mt-1 flex flex-wrap gap-2 font-mono text-[10px] text-slate-400">
                        <span className="text-violet-300">{doc.chunk_count} chunks</span>
                        <span className="text-cyan-300">{doc.entity_count} entities</span>
                        <span className="text-emerald-300">{doc.relation_count} edges</span>
                        <span>{doc.source_type.toUpperCase()}</span>
                      </div>
                    </div>
                    <button
                      onClick={() =>
                        runAction(`del:${doc.doc_id}`, async () => {
                          await api.deleteDocument(doc.doc_id);
                        })
                      }
                      title="Delete Document"
                      className="rounded-lg p-1.5 text-slate-500 hover:bg-rose-500/15 hover:text-rose-300"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
