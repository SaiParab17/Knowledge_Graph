import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Cpu,
  Database,
  FilePlus2,
  GitFork,
  Layers,
  Scale,
  Sparkles,
  Terminal,
  Zap,
} from 'lucide-react';
import { api } from './api';
import { ArchitectureLab } from './components/ArchitectureLab';
import { ArenaCompare } from './components/ArenaCompare';
import { ChatCopilot } from './components/ChatCopilot';
import { CypherVectorLab } from './components/CypherVectorLab';
import { IngestStudio } from './components/IngestStudio';
import { KnowledgeGraphCanvas } from './components/KnowledgeGraphCanvas';
import type {
  DemoPreset,
  DocumentMeta,
  GraphSnapshot,
  SubgraphContext,
  SystemStatus,
} from './types';

type NavTab = 'explore' | 'compare' | 'ingest' | 'lab' | 'architecture';

export function App() {
  const [tab, setTab] = useState<NavTab>('explore');
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [graph, setGraph] = useState<GraphSnapshot | null>(null);
  const [documents, setDocuments] = useState<DocumentMeta[]>([]);
  const [presets, setPresets] = useState<DemoPreset[]>([]);

  const [activeSubgraph, setActiveSubgraph] = useState<SubgraphContext | null>(null);
  const [focusedNodeId, setFocusedNodeId] = useState<string | null>(null);
  const [draftPrompt, setDraftPrompt] = useState<string | undefined>(undefined);
  const [quickLoading, setQuickLoading] = useState(false);

  const refreshAll = useCallback(async () => {
    const [st, gr, docs, pre] = await Promise.all([
      api.getStatus(),
      api.getGraph(),
      api.getDocuments(),
      api.getDemoPresets(),
    ]);
    setStatus(st);
    setGraph(gr);
    setDocuments(docs.documents);
    setPresets(pre.presets);
  }, []);

  useEffect(() => {
    refreshAll().catch(console.error);
  }, [refreshAll]);

  const highlightedNodeIds = useMemo(
    () => new Set((activeSubgraph?.nodes || []).map((n) => n.id)),
    [activeSubgraph],
  );
  const highlightedEdgeIds = useMemo(
    () => new Set((activeSubgraph?.edges || []).map((e) => e.id)),
    [activeSubgraph],
  );
  const seedNodeIds = useMemo(
    () => new Set(activeSubgraph?.seed_ids || []),
    [activeSubgraph],
  );

  const handleQuickDemo = async () => {
    setQuickLoading(true);
    try {
      await api.loadDemoPreset('enterprise_microservices', false);
      await refreshAll();
    } finally {
      setQuickLoading(false);
    }
  };

  return (
    <div className="bg-cosmos-grid flex h-screen w-screen flex-col overflow-hidden">
      {/* Top Studio Header */}
      <header className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-slate-800/80 bg-slate-950/75 px-4 py-2.5 backdrop-blur-xl">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 via-blue-500 to-violet-600 shadow-lg shadow-cyan-500/20">
            <GitFork className="h-5 w-5 text-white" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="font-display text-base font-bold tracking-tight text-white">
                KnowledgeMesh
              </h1>
              <span className="rounded-md bg-cyan-500/15 px-1.5 py-0.5 font-mono text-[10px] font-medium text-cyan-300 ring-1 ring-cyan-500/30">
                Enterprise Tech Intelligence
              </span>
            </div>
            <p className="text-[11px] text-slate-400">
              Neo4j Knowledge Graph · FAISS IndexFlatIP · BM25 RRF · FastAPI
            </p>
          </div>
        </div>

        {/* Navigation Tabs */}
        <nav className="flex items-center gap-1 rounded-xl border border-slate-800/90 bg-slate-900/70 p-1">
          {[
            { id: 'explore', label: 'Explore & Copilot', icon: Sparkles },
            { id: 'compare', label: 'A/B Compare Arena', icon: Scale },
            { id: 'ingest', label: 'Ingest Studio', icon: FilePlus2 },
            { id: 'lab', label: 'Cypher & Vector Lab', icon: Terminal },
            { id: 'architecture', label: 'LLM & Stack', icon: Cpu },
          ].map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setTab(item.id as NavTab)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                  active
                    ? 'bg-gradient-to-r from-cyan-500/25 to-violet-500/25 text-white ring-1 ring-cyan-400/40'
                    : 'text-slate-400 hover:text-slate-100'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Live Telemetry Badges */}
        <div className="hidden items-center gap-2 xl:flex">
          <div
            title={status?.neo4j.error || status?.neo4j.uri}
            className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 font-mono text-[11px] ring-1 ${
              status?.neo4j.connected
                ? 'bg-emerald-500/10 text-emerald-300 ring-emerald-500/30'
                : 'bg-amber-500/10 text-amber-300 ring-amber-500/30'
            }`}
          >
            <Database className="h-3 w-3" />
            {status?.neo4j.connected ? 'Neo4j Live' : 'Neo4j Mirror'} ({status?.graph_stats.nodes ?? 0}N /{' '}
            {status?.graph_stats.edges ?? 0}E)
          </div>

          <div className="inline-flex items-center gap-1.5 rounded-lg bg-violet-500/10 px-2.5 py-1 font-mono text-[11px] text-violet-300 ring-1 ring-violet-500/30">
            <Layers className="h-3 w-3" />
            FAISS ({status?.vector_store.faiss_chunk_vectors ?? 0} vec)
          </div>

          {activeSubgraph && (
            <button
              onClick={() => setActiveSubgraph(null)}
              className="rounded-lg bg-slate-800 px-2.5 py-1 text-[11px] text-slate-200 hover:bg-slate-700"
            >
              Reset Highlight
            </button>
          )}
        </div>
      </header>

      {/* Empty-State Quick Onboarding Strip */}
      {tab === 'explore' && (!graph || graph.nodes.length === 0) && (
        <div className="mx-3 mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-cyan-500/30 bg-gradient-to-r from-cyan-500/10 via-blue-500/10 to-violet-500/10 px-4 py-2.5">
          <div className="text-xs text-slate-200">
            <strong className="text-cyan-300">Ready to explore:</strong> Load the{' '}
            <em>Enterprise Cloud &amp; Microservices Incident Mesh</em> dataset in 1 click, or upload your own docs in Ingest Studio.
          </div>
          <button
            onClick={handleQuickDemo}
            disabled={quickLoading}
            className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-cyan-500 to-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:brightness-110 disabled:opacity-50"
          >
            <Zap className="h-3.5 w-3.5" />
            {quickLoading ? 'Loading...' : 'Load Enterprise Mesh'}
          </button>
        </div>
      )}

      {/* Main Workspace */}
      <main className="min-h-0 flex-1 p-3">
        {tab === 'explore' && (
          <div className="grid h-full grid-cols-1 gap-3 lg:grid-cols-12">
            <div className="h-[46vh] min-h-0 lg:col-span-7 lg:h-full">
              <KnowledgeGraphCanvas
                graph={graph}
                highlightedNodeIds={highlightedNodeIds}
                highlightedEdgeIds={highlightedEdgeIds}
                seedNodeIds={seedNodeIds}
                focusedNodeId={focusedNodeId}
                onSelectNode={setFocusedNodeId}
                onAskAboutEntity={(name) => setDraftPrompt(name)}
              />
            </div>
            <div className="min-h-0 flex-1 lg:col-span-5 lg:h-full">
              <ChatCopilot
                graph={graph}
                activeModel={status?.llm.active_model || 'baidu/ernie-5.5-flash-preview:free'}
                draftPrompt={draftPrompt}
                onClearDraft={() => setDraftPrompt(undefined)}
                onHighlightSubgraph={setActiveSubgraph}
                onFocusNode={setFocusedNodeId}
              />
            </div>
          </div>
        )}

        {tab === 'compare' && (
          <ArenaCompare
            graph={graph}
            activeModel={status?.llm.active_model || 'baidu/ernie-5.5-flash-preview:free'}
          />
        )}

        {tab === 'ingest' && (
          <IngestStudio documents={documents} presets={presets} onRefresh={refreshAll} />
        )}

        {tab === 'lab' && (
          <CypherVectorLab
            neo4jConnected={Boolean(status?.neo4j.connected)}
            onRefresh={refreshAll}
          />
        )}

        {tab === 'architecture' && <ArchitectureLab status={status} onRefresh={refreshAll} />}
      </main>
    </div>
  );
}

export default App;
