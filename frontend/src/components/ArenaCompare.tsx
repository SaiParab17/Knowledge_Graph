import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { GitBranch, Layers, Loader2, Play, Scale, Sparkles } from 'lucide-react';
import { api } from '../api';
import type { CompareModeResult, CompareResponse, GraphSnapshot } from '../types';

interface Props {
  graph: GraphSnapshot | null;
  activeModel: string;
}

export const ArenaCompare: React.FC<Props> = ({ graph, activeModel }) => {
  const [question, setQuestion] = useState(
    'If Redis Cluster fails, how are Envoy API Gateway, Checkout Service, and PagerDuty Runbook RB-402 affected?',
  );
  const [hops, setHops] = useState(2);
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<CompareResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const presets = React.useMemo(() => {
    const names = new Set((graph?.nodes || []).map((n) => n.name));
    if (names.has('Redis Cluster') || names.has('Envoy API Gateway')) {
      return [
        'If Redis Cluster fails, how are Envoy API Gateway, Checkout Service, and PagerDuty Runbook RB-402 affected?',
        'Trace the end-to-end dependency path from Kubernetes Ingress to PostgreSQL Primary.',
      ];
    }
    if (names.has('Okta SSO IdP')) {
      return [
        'How do Okta SSO IdP and HashiCorp Vault KMS connect to SOC2 Type II compliance?',
      ];
    }
    return [
      'How do FAISS, BM25, and Neo4j work together via Reciprocal Rank Fusion?',
      'Trace the relationship between FastEmbed, BAAI/bge-small-en-v1.5, and KnowledgeMesh.',
    ];
  }, [graph]);

  const handleRun = async (customQ?: string) => {
    const q = (customQ ?? question).trim();
    if (!q || loading) return;
    if (customQ) setQuestion(customQ);

    setLoading(true);
    setError(null);
    try {
      const res = await api.compareModes({
        question: q,
        graph_hops: hops,
        top_k_chunks: 6,
        model: activeModel,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  const columns: Array<{
    key: 'vector' | 'graph' | 'hybrid';
    title: string;
    subtitle: string;
    badgeClass: string;
    borderClass: string;
    icon: React.ElementType;
  }> = [
    {
      key: 'vector',
      title: '1. Pure RAG Only',
      subtitle: 'FAISS IndexFlatIP + BM25 RRF chunks (Zero Graph)',
      badgeClass: 'bg-violet-500/20 text-violet-300 ring-violet-500/30',
      borderClass: 'border-violet-500/30',
      icon: Layers,
    },
    {
      key: 'graph',
      title: '2. Pure Knowledge Graph',
      subtitle: `Neo4j ${hops}-Hop Subgraph & Bridge Paths (Zero Chunks)`,
      badgeClass: 'bg-amber-500/20 text-amber-300 ring-amber-500/30',
      borderClass: 'border-amber-500/30',
      icon: GitBranch,
    },
    {
      key: 'hybrid',
      title: '3. KnowledgeMesh Hybrid',
      subtitle: 'Structured Neo4j Graph + FAISS RAG Fused',
      badgeClass: 'bg-cyan-500/20 text-cyan-200 ring-cyan-400/40',
      borderClass: 'border-cyan-400/50',
      icon: Sparkles,
    },
  ];

  return (
    <div className="flex h-full flex-col gap-3 overflow-hidden p-1">
      {/* Top Query Bar */}
      <div className="rounded-2xl glass-panel p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Scale className="h-5 w-5 text-cyan-400" />
            <div>
              <h2 className="font-display text-base font-bold text-white">
                Independent vs. Hybrid Evaluation Arena
              </h2>
              <p className="text-xs text-slate-400">
                Run the exact same enterprise technical question through <strong>Pure RAG (FAISS)</strong>,{' '}
                <strong>Pure Knowledge Graph (Neo4j)</strong>, and <strong>KnowledgeMesh Hybrid</strong> side-by-side.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-1.5">
            <span className="text-[11px] text-slate-400">Graph Depth:</span>
            {[1, 2, 3].map((h) => (
              <button
                key={h}
                onClick={() => setHops(h)}
                className={`rounded-md px-2 py-0.5 font-mono text-[11px] ${
                  hops === h
                    ? 'bg-cyan-500/20 text-cyan-200 ring-1 ring-cyan-400/50'
                    : 'bg-slate-900 text-slate-400 hover:text-white'
                }`}
              >
                {h}H
              </button>
            ))}
          </div>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleRun();
          }}
          className="mt-3 flex flex-col gap-2 sm:flex-row"
        >
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a multi-hop technical architecture or dependency question..."
            className="flex-1 rounded-xl border border-slate-800 bg-slate-950/85 px-3.5 py-2.5 text-xs text-white outline-none focus:border-cyan-400/60"
          />
          <button
            type="submit"
            disabled={loading || !question.trim()}
            className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-cyan-500 to-violet-600 px-4 py-2.5 text-xs font-semibold text-white transition hover:brightness-110 disabled:opacity-50"
          >
            {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
            {loading ? 'Evaluating 3 Modes...' : 'Run 3-Way Benchmark'}
          </button>
        </form>

        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {presets.map((p) => (
            <button
              key={p}
              onClick={() => handleRun(p)}
              className="rounded-lg border border-slate-800 bg-slate-900/70 px-2.5 py-1 text-left text-[11px] text-slate-300 transition hover:border-cyan-400/40 hover:text-white"
            >
              {p}
            </button>
          ))}
        </div>

        {error && (
          <div className="mt-2 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
            {error}
          </div>
        )}
      </div>

      {/* 3-Column Comparison Grid */}
      <div className="grid min-h-0 flex-1 grid-cols-1 gap-3 lg:grid-cols-3">
        {columns.map((col) => {
          const Icon = col.icon;
          const res: CompareModeResult | undefined = data?.results?.[col.key];
          return (
            <div
              key={col.key}
              className={`flex min-h-0 flex-col rounded-2xl glass-panel border ${col.borderClass} p-4`}
            >
              <div className="border-b border-slate-800/80 pb-3">
                <div className="flex items-center justify-between gap-2">
                  <span className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-semibold ring-1 ${col.badgeClass}`}>
                    <Icon className="h-3.5 w-3.5" />
                    {col.title}
                  </span>
                  {res && !res.error && (
                    <span className="font-mono text-[10px] text-slate-400">
                      {res.retrieval_ms}ms ret · {res.llm_ms}ms llm
                    </span>
                  )}
                </div>
                <p className="mt-1.5 text-[11px] text-slate-400">{col.subtitle}</p>

                {res && !res.error && (
                  <div className="mt-2 flex flex-wrap gap-1.5 font-mono text-[10px]">
                    <span className="rounded bg-slate-900 px-2 py-0.5 text-violet-300">
                      Chunks: {res.chunk_count ?? 0}
                    </span>
                    <span className="rounded bg-slate-900 px-2 py-0.5 text-cyan-300">
                      Nodes: {res.node_count ?? 0}
                    </span>
                    <span className="rounded bg-slate-900 px-2 py-0.5 text-emerald-300">
                      Edges: {res.edge_count ?? 0}
                    </span>
                  </div>
                )}
              </div>

              <div className="mt-3 flex-1 overflow-y-auto pr-1">
                {loading ? (
                  <div className="flex h-32 items-center justify-center gap-2 text-xs text-slate-400">
                    <Loader2 className="h-4 w-4 animate-spin text-cyan-400" />
                    Running {col.title}...
                  </div>
                ) : res ? (
                  <div className="space-y-3">
                    {res.paths && res.paths.length > 0 && (
                      <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/5 p-2.5 font-mono text-[10px] text-emerald-200">
                        <div className="mb-1 font-sans text-[10px] font-semibold uppercase tracking-wider text-emerald-300">
                          Graph Bridge Paths
                        </div>
                        {res.paths.slice(0, 3).map((p, idx) => (
                          <div key={idx}>{p.join(' -> ')}</div>
                        ))}
                      </div>
                    )}

                    <div className="prose prose-invert prose-xs max-w-none text-xs leading-relaxed text-slate-200 prose-strong:text-white">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>{res.answer}</ReactMarkdown>
                    </div>
                  </div>
                ) : (
                  <div className="flex h-32 items-center justify-center text-center text-xs text-slate-500">
                    Click <strong>Run 3-Way Benchmark</strong> above to compare Pure RAG, Pure Graph, and KnowledgeMesh Hybrid.
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
