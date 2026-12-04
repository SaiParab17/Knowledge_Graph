import React, { useEffect, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  ChevronDown,
  ChevronRight,
  Cpu,
  GitBranch,
  Layers,
  Send,
  Sparkles,
  Zap,
} from 'lucide-react';
import { api } from '../api';
import type { ChatMessage, GraphSnapshot, SubgraphContext } from '../types';

interface Props {
  graph: GraphSnapshot | null;
  activeModel: string;
  draftPrompt?: string;
  onClearDraft?: () => void;
  onHighlightSubgraph: (subgraph: SubgraphContext | null) => void;
  onFocusNode: (nodeId: string) => void;
}

const MODE_OPTIONS = [
  { id: 'hybrid', label: 'KnowledgeMesh (Graph+RAG)' },
  { id: 'graph', label: 'Graph-Only (Neo4j)' },
  { id: 'vector', label: 'RAG-Only (FAISS+BM25)' },
];

export const ChatCopilot: React.FC<Props> = ({
  graph,
  activeModel,
  draftPrompt,
  onClearDraft,
  onHighlightSubgraph,
  onFocusNode,
}) => {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [mode, setMode] = useState('hybrid');
  const [hops, setHops] = useState(2);
  const [isStreaming, setIsStreaming] = useState(false);
  const [expandedEvidence, setExpandedEvidence] = useState<Record<string, boolean>>({});
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (draftPrompt) {
      setInput(`Explain how ${draftPrompt} connects to the rest of the knowledge graph and cite key relationships.`);
      onClearDraft?.();
    }
  }, [draftPrompt, onClearDraft]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' });
  }, [messages]);

  const suggestedQueries = React.useMemo(() => {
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
        'What logs into Immutable Audit Log and feeds Enterprise SIEM?',
      ];
    }
    return [
      'How do FAISS, BM25, and Neo4j work together via Reciprocal Rank Fusion?',
      'Why is ERNIE 5.5 Flash paired with OpenRouter in KnowledgeMesh?',
    ];
  }, [graph]);

  const handleSend = async (customText?: string) => {
    const q = (customText ?? input).trim();
    if (!q || isStreaming) return;
    if (!customText) setInput('');

    const userMsg: ChatMessage = {
      id: `u_${Date.now()}`,
      role: 'user',
      content: q,
    };
    const assistantId = `a_${Date.now() + 1}`;
    const assistantMsg: ChatMessage = {
      id: assistantId,
      role: 'assistant',
      content: '',
      mode,
      streaming: true,
      steps: [],
    };

    const history = messages
      .filter((m) => !m.streaming && m.content)
      .slice(-4)
      .map((m) => ({ role: m.role, content: m.content }));

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    setIsStreaming(true);

    try {
      await api.streamQuery(
        {
          question: q,
          mode,
          graph_hops: hops,
          top_k_chunks: 6,
          model: activeModel,
          history,
        },
        {
          onStep: (ev) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? {
                      ...m,
                      steps: [...(m.steps || []).filter((s) => s.stage !== ev.stage), ev],
                    }
                  : m,
              ),
            );
          },
          onContext: (ev) => {
            onHighlightSubgraph(ev.subgraph);
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? {
                      ...m,
                      retrieval_ms: ev.retrieval_ms,
                      chunks: ev.chunks,
                      subgraph: ev.subgraph,
                    }
                  : m,
              ),
            );
          },
          onModel: (model) => {
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, model } : m)),
            );
          },
          onToken: (text) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, content: m.content + text } : m,
              ),
            );
          },
          onDone: (ev) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? {
                      ...m,
                      streaming: false,
                      model: ev.model,
                      llm_ms: ev.llm_ms,
                      retrieval_ms: ev.retrieval_ms,
                    }
                  : m,
              ),
            );
          },
          onError: (msg) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? { ...m, streaming: false, content: `**Error:** ${msg}` }
                  : m,
              ),
            );
          },
        },
      );
    } catch (err) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId
            ? {
                ...m,
                streaming: false,
                content: `**Request failed:** ${err instanceof Error ? err.message : String(err)}`,
              }
            : m,
        ),
      );
    } finally {
      setIsStreaming(false);
    }
  };

  return (
    <div className="flex h-full flex-col overflow-hidden rounded-2xl glass-panel">
      {/* Header & Retrieval Mode Controls */}
      <div className="border-b border-slate-800/80 px-4 py-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-cyan-400/20 to-violet-500/20 ring-1 ring-cyan-400/40">
              <Sparkles className="h-4 w-4 text-cyan-300" />
            </div>
            <div>
              <h2 className="font-display text-sm font-semibold text-white">GraphRAG Copilot</h2>
              <div className="font-mono text-[10px] text-slate-400">{activeModel}</div>
            </div>
          </div>

          <div className="flex items-center gap-1.5">
            <span className="text-[10px] text-slate-400">Hops:</span>
            {[1, 2, 3].map((h) => (
              <button
                key={h}
                onClick={() => setHops(h)}
                className={`rounded-md px-2 py-0.5 font-mono text-[11px] transition ${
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

        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {MODE_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              onClick={() => setMode(opt.id)}
              className={`rounded-lg px-2.5 py-1 text-[11px] font-medium transition ${
                mode === opt.id
                  ? 'bg-gradient-to-r from-cyan-500/25 to-violet-500/25 text-white ring-1 ring-cyan-400/50'
                  : 'bg-slate-900/80 text-slate-400 hover:text-slate-200'
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* Messages Feed */}
      <div ref={scrollRef} className="flex-1 space-y-4 overflow-y-auto p-4">
        {messages.length === 0 && (
          <div className="space-y-4 py-4">
            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-3.5 text-xs leading-relaxed text-slate-300">
              Ask multi-hop questions across your documents. NexusGraph fuses{' '}
              <span className="text-violet-300">FAISS Dense Vectors</span> +{' '}
              <span className="text-amber-300">BM25 Lexical</span> via{' '}
              <span className="text-emerald-300">RRF</span>, expands a{' '}
              <span className="text-cyan-300">Neo4j {hops}-Hop Subgraph</span>, and highlights active reasoning paths on the canvas.
            </div>

            <div className="space-y-2">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                Try a Multi-Hop Prompt
              </div>
              {suggestedQueries.map((sq) => (
                <button
                  key={sq}
                  onClick={() => handleSend(sq)}
                  className="flex w-full items-center justify-between gap-2 rounded-xl border border-slate-800/90 bg-slate-900/60 px-3 py-2.5 text-left text-xs text-slate-200 transition hover:border-cyan-500/40 hover:bg-slate-900"
                >
                  <span>{sq}</span>
                  <Zap className="h-3.5 w-3.5 shrink-0 text-cyan-400" />
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m) => (
          <div key={m.id} className={m.role === 'user' ? 'flex justify-end' : 'space-y-2.5'}>
            {m.role === 'user' ? (
              <div className="max-w-[88%] rounded-2xl rounded-br-sm bg-gradient-to-r from-cyan-500/20 to-blue-600/20 px-3.5 py-2.5 text-xs text-cyan-50 ring-1 ring-cyan-400/30">
                {m.content}
              </div>
            ) : (
              <div className="rounded-2xl border border-slate-800/90 bg-slate-950/70 p-3.5">
                {/* Live Pipeline Trace */}
                {m.steps && m.steps.length > 0 && (
                  <div className="mb-2.5 flex flex-wrap items-center gap-1.5">
                    {m.steps.map((st, idx) => (
                      <span
                        key={idx}
                        className="inline-flex items-center gap-1 rounded-md bg-slate-900 px-2 py-0.5 font-mono text-[10px] text-cyan-300 ring-1 ring-slate-800"
                      >
                        <Cpu className="h-2.5 w-2.5" />
                        {st.label}
                      </span>
                    ))}
                  </div>
                )}

                {/* Answer Markdown */}
                <div className="prose prose-invert prose-xs max-w-none text-xs leading-relaxed text-slate-200 prose-headings:font-display prose-headings:text-cyan-200 prose-strong:text-white prose-code:text-cyan-300">
                  {m.content ? (
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{m.content}</ReactMarkdown>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 text-slate-400">
                      <span className="h-2 w-2 animate-ping rounded-full bg-cyan-400" />
                      Traversing graph &amp; synthesizing...
                    </span>
                  )}
                </div>

                {/* Telemetry Footer & Subgraph Evidence Toggle */}
                {!m.streaming && (m.chunks?.length || m.subgraph?.nodes.length) ? (
                  <div className="mt-3 border-t border-slate-800/80 pt-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2 font-mono text-[10px] text-slate-400">
                        {m.retrieval_ms !== undefined && <span>Retrieval: {m.retrieval_ms}ms</span>}
                        {m.llm_ms !== undefined && <span>LLM: {m.llm_ms}ms</span>}
                        {m.model && <span className="text-violet-300">{m.model}</span>}
                      </div>
                      <button
                        onClick={() =>
                          setExpandedEvidence((prev) => ({ ...prev, [m.id]: !prev[m.id] }))
                        }
                        className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-2 py-1 text-[11px] font-medium text-cyan-300 hover:bg-slate-800"
                      >
                        {expandedEvidence[m.id] ? (
                          <ChevronDown className="h-3.5 w-3.5" />
                        ) : (
                          <ChevronRight className="h-3.5 w-3.5" />
                        )}
                        Inspect Evidence ({m.chunks?.length || 0} chunks, {m.subgraph?.nodes.length || 0} nodes)
                      </button>
                    </div>

                    {/* Interactive Entity Chips */}
                    {m.subgraph && m.subgraph.nodes.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1">
                        {m.subgraph.nodes.slice(0, 10).map((node) => (
                          <button
                            key={node.id}
                            onClick={() => {
                              onHighlightSubgraph(m.subgraph!);
                              onFocusNode(node.id);
                            }}
                            className="rounded-md bg-cyan-500/10 px-1.5 py-0.5 text-[10px] font-medium text-cyan-300 ring-1 ring-cyan-500/25 transition hover:bg-cyan-500/25"
                          >
                            {node.name}
                          </button>
                        ))}
                      </div>
                    )}

                    {/* Expanded Chunks & Bridge Paths */}
                    {expandedEvidence[m.id] && (
                      <div className="mt-3 space-y-2.5">
                        {m.subgraph && m.subgraph.paths.length > 0 && (
                          <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/5 p-2.5">
                            <div className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-emerald-300">
                              <GitBranch className="h-3 w-3" /> Discovered Multi-Hop Bridge Paths
                            </div>
                            <div className="space-y-1 font-mono text-[11px] text-emerald-100">
                              {m.subgraph.paths.map((p, idx) => (
                                <div key={idx}>{p.join(' -> ')}</div>
                              ))}
                            </div>
                          </div>
                        )}

                        {m.chunks?.map((ch) => (
                          <div
                            key={ch.chunk_id}
                            className="rounded-xl border border-slate-800 bg-slate-900/75 p-2.5"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-violet-300">
                                <Layers className="h-3 w-3" /> {ch.citation} · {ch.doc_title}
                              </span>
                              <span className="font-mono text-[10px] text-slate-400">
                                RRF {ch.rrf_score} | Vec {ch.dense_score} | BM25 {ch.bm25_score}
                              </span>
                            </div>
                            <p className="mt-1.5 text-[11px] leading-relaxed text-slate-300">{ch.text}</p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ) : null}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Input Composer */}
      <div className="border-t border-slate-800/80 p-3">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="flex items-center gap-2 rounded-xl border border-slate-700/70 bg-slate-900/80 px-3 py-2 focus-within:border-cyan-400/60"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a multi-hop question across your Knowledge Graph..."
            disabled={isStreaming}
            className="flex-1 bg-transparent text-xs text-white placeholder-slate-500 outline-none"
          />
          <button
            type="submit"
            disabled={isStreaming || !input.trim()}
            className="flex items-center gap-1 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:brightness-110 disabled:opacity-40"
          >
            <Send className="h-3.5 w-3.5" />
            Ask
          </button>
        </form>
      </div>
    </div>
  );
};
