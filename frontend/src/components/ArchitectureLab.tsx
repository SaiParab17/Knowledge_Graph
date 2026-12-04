import React, { useEffect, useState } from 'react';
import { CheckCircle2, Cpu, Database, KeyRound, Layers, ShieldCheck } from 'lucide-react';
import { api } from '../api';
import type { SystemStatus } from '../types';

interface Props {
  status: SystemStatus | null;
  onRefresh: () => Promise<void>;
}

export const ArchitectureLab: React.FC<Props> = ({ status, onRefresh }) => {
  const [neo4jUri, setNeo4jUri] = useState(status?.neo4j.uri || 'bolt://localhost:7687');
  const [neo4jUser, setNeo4jUser] = useState(status?.neo4j.user || 'neo4j');
  const [neo4jPassword, setNeo4jPassword] = useState('');
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (status?.neo4j.uri) setNeo4jUri(status.neo4j.uri);
    if (status?.neo4j.user) setNeo4jUser(status.neo4j.user);
  }, [status?.neo4j.uri, status?.neo4j.user]);

  const handleSelectModel = async (modelId: string) => {
    setSaving(true);
    try {
      await api.updateConfig({ openrouter_model: modelId });
      setNotice(`Switched primary OpenRouter LLM to ${modelId}`);
      await onRefresh();
    } finally {
      setSaving(false);
    }
  };

  const handleEmbeddingSwitch = async (provider: 'local' | 'openrouter') => {
    setSaving(true);
    try {
      await api.updateConfig({ embedding_provider: provider });
      setNotice(`Switched embedding engine to ${provider}`);
      await onRefresh();
    } finally {
      setSaving(false);
    }
  };

  const handleConnectNeo4j = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setNotice(null);
    try {
      const res = await api.updateConfig({
        neo4j_uri: neo4jUri,
        neo4j_user: neo4jUser,
        ...(neo4jPassword.trim() ? { neo4j_password: neo4jPassword } : {}),
      });
      setNotice(
        res.neo4j_connected
          ? 'Connected live to Neo4j Bolt!'
          : `Could not reach Neo4j (${res.neo4j_error || 'offline'}). Continuing on Local Graph Mirror.`,
      );
      await onRefresh();
    } finally {
      setSaving(false);
    }
  };

  const keyData = status?.llm.openrouter_key || {};
  const freeDaily = keyData.free_model_daily_requests as
    | { used?: number; limit?: number; remaining?: number }
    | undefined;

  return (
    <div className="space-y-4 overflow-y-auto p-1">
      {/* Top Architecture Summary Cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="rounded-2xl glass-panel p-4">
          <div className="flex items-center gap-2 text-cyan-300">
            <KeyRound className="h-4 w-4" />
            <span className="text-xs font-semibold uppercase tracking-wider">OpenRouter Key Status</span>
          </div>
          <div className="mt-2 font-display text-lg font-bold text-white">
            {keyData.is_free_tier ? 'Free Tier Active' : 'OpenRouter Connected'}
          </div>
          <div className="mt-1 font-mono text-xs text-slate-400">
            Daily Free Quota: {freeDaily?.remaining ?? '—'} / {freeDaily?.limit ?? 50} remaining
          </div>
        </div>

        <div className="rounded-2xl glass-panel p-4">
          <div className="flex items-center gap-2 text-violet-300">
            <Layers className="h-4 w-4" />
            <span className="text-xs font-semibold uppercase tracking-wider">FAISS + Embeddings</span>
          </div>
          <div className="mt-2 font-display text-lg font-bold text-white">
            {status?.vector_store.embedding_model || 'BAAI/bge-small-en-v1.5'}
          </div>
          <div className="mt-1 flex items-center gap-2 text-xs text-slate-400">
            <span>{status?.vector_store.embedding_dimension || 384}d IndexFlatIP</span>
            <button
              onClick={() =>
                handleEmbeddingSwitch(
                  status?.vector_store.embedding_provider === 'local' ? 'openrouter' : 'local',
                )
              }
              className="rounded-md bg-slate-800 px-2 py-0.5 text-[10px] text-cyan-300 hover:bg-slate-700"
            >
              Switch to {status?.vector_store.embedding_provider === 'local' ? 'OpenRouter 8B' : 'Local ONNX'}
            </button>
          </div>
        </div>

        <div className="rounded-2xl glass-panel p-4">
          <div className="flex items-center gap-2 text-emerald-300">
            <Database className="h-4 w-4" />
            <span className="text-xs font-semibold uppercase tracking-wider">Neo4j Graph Engine</span>
          </div>
          <div className="mt-2 font-display text-lg font-bold text-white">
            {status?.neo4j.connected ? 'Neo4j Bolt Live' : 'Local Mirror + Neo4j Ready'}
          </div>
          <div className="mt-1 font-mono text-xs text-slate-400">
            {status?.graph_stats.nodes ?? 0} entities · {status?.graph_stats.edges ?? 0} edges
          </div>
        </div>
      </div>

      {notice && (
        <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-200">
          {notice}
        </div>
      )}

      {/* LLM Selection Matrix */}
      <div className="rounded-2xl glass-panel p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 font-display text-lg font-bold text-white">
              <Cpu className="h-5 w-5 text-cyan-400" />
              OpenRouter LLM Selection &amp; Benchmark Rationale
            </h2>
            <p className="mt-0.5 text-xs text-slate-400">
              Evaluated live against your OpenRouter key for JSON triple extraction accuracy, context window, and free-tier reliability.
            </p>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
          {(status?.llm.model_profiles || []).map((m) => {
            const isActive = status?.llm.active_model === m.id;
            return (
              <div
                key={m.id}
                className={`rounded-xl border p-4 transition ${
                  isActive
                    ? 'border-cyan-400/60 bg-cyan-500/10 shadow-lg shadow-cyan-500/5'
                    : 'border-slate-800 bg-slate-900/60'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-display text-sm font-bold text-white">{m.name}</span>
                      <span
                        className={`rounded-md px-2 py-0.5 text-[10px] font-semibold ${
                          m.verdict === 'Chosen'
                            ? 'bg-emerald-500/20 text-emerald-300'
                            : m.verdict === 'Fallback'
                              ? 'bg-amber-500/20 text-amber-300'
                              : 'bg-slate-800 text-slate-400'
                        }`}
                      >
                        {m.role}
                      </span>
                    </div>
                    <div className="mt-0.5 font-mono text-[11px] text-cyan-300">{m.id}</div>
                  </div>

                  <button
                    disabled={saving || isActive}
                    onClick={() => handleSelectModel(m.id)}
                    className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold transition ${
                      isActive
                        ? 'bg-emerald-500/20 text-emerald-300'
                        : 'bg-slate-800 text-slate-200 hover:bg-cyan-500/20 hover:text-cyan-200'
                    }`}
                  >
                    {isActive ? 'Active' : 'Use Model'}
                  </button>
                </div>

                <div className="mt-2 flex flex-wrap gap-2 font-mono text-[10px] text-slate-400">
                  <span>{m.params}</span>
                  <span>·</span>
                  <span>{(m.context / 1000).toFixed(0)}K ctx</span>
                  <span>·</span>
                  <span className={m.structured_outputs ? 'text-emerald-300' : 'text-rose-300'}>
                    {m.structured_outputs ? 'Strict JSON Schema' : 'No Strict JSON'}
                  </span>
                </div>

                <p className="mt-2 text-xs leading-relaxed text-slate-300">{m.reason}</p>
              </div>
            );
          })}
        </div>
      </div>

      {/* Neo4j Connection Config */}
      <div className="rounded-2xl glass-panel p-5">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-emerald-400" />
          <h3 className="font-display text-base font-bold text-white">Neo4j Bolt / AuraDB Connection</h3>
        </div>
        <p className="mt-1 text-xs text-slate-400">
          Run <code className="rounded bg-slate-900 px-1.5 py-0.5 text-cyan-300">docker compose up -d</code> in the project root to start Neo4j 5.26 + APOC locally, or paste your Neo4j AuraDB URI below.
        </p>

        <form onSubmit={handleConnectNeo4j} className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-4">
          <input
            value={neo4jUri}
            onChange={(e) => setNeo4jUri(e.target.value)}
            placeholder="bolt://localhost:7687"
            className="rounded-xl border border-slate-800 bg-slate-900/80 px-3 py-2 font-mono text-xs text-white outline-none focus:border-cyan-400/60 sm:col-span-2"
          />
          <input
            value={neo4jUser}
            onChange={(e) => setNeo4jUser(e.target.value)}
            placeholder="neo4j"
            className="rounded-xl border border-slate-800 bg-slate-900/80 px-3 py-2 font-mono text-xs text-white outline-none focus:border-cyan-400/60"
          />
          <div className="flex gap-2">
            <input
              type="password"
              value={neo4jPassword}
              onChange={(e) => setNeo4jPassword(e.target.value)}
              placeholder="password (kept if blank)"
              className="w-full rounded-xl border border-slate-800 bg-slate-900/80 px-3 py-2 font-mono text-xs text-white outline-none focus:border-cyan-400/60"
            />
            <button
              type="submit"
              disabled={saving}
              className="inline-flex shrink-0 items-center gap-1 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-500"
            >
              <CheckCircle2 className="h-3.5 w-3.5" /> Test
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
