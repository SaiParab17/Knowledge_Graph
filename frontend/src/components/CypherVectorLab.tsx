import React, { useState } from 'react';
import { Play, RefreshCw, Search, Terminal } from 'lucide-react';
import { api } from '../api';

const CYPHER_PRESETS = [
  {
    label: 'Top PageRank Hubs',
    query: 'MATCH (e:Entity) RETURN e.id, e.name, e.type ORDER BY e.degree DESC LIMIT 15',
  },
  {
    label: 'Knowledge Triples',
    query: 'MATCH (s:Entity)-[r]->(t:Entity) RETURN s.name, type(r), t.name LIMIT 25',
  },
  {
    label: 'Graph Counts',
    query: 'MATCH (n:Entity) RETURN count(n) AS nodes',
  },
];

interface Props {
  neo4jConnected: boolean;
  onRefresh: () => Promise<void>;
}

export const CypherVectorLab: React.FC<Props> = ({ neo4jConnected, onRefresh }) => {
  const [cypher, setCypher] = useState(CYPHER_PRESETS[1].query);
  const [cypherResult, setCypherResult] = useState<{
    backend: string;
    note?: string;
    error?: string;
    rows: Array<Record<string, unknown>>;
    count: number;
  } | null>(null);
  const [syncMsg, setSyncMsg] = useState<string | null>(null);

  const [vecQuery, setVecQuery] = useState('How does FAISS combine with Neo4j?');
  const [vecRes, setVecRes] = useState<{
    hybrid: Array<{ chunk_id: string; doc_title: string; text: string; rrf_score: number; dense_score: number; bm25_score: number }>;
    dense: Array<{ chunk_id: string; doc_title: string; text: string; score: number }>;
    bm25: Array<{ chunk_id: string; doc_title: string; text: string; score: number }>;
    entities: Array<{ id: string; name: string; type: string; score: number }>;
  } | null>(null);

  const handleRunCypher = async () => {
    const res = await api.runCypher(cypher);
    setCypherResult(res);
  };

  const handleSync = async () => {
    const res = await api.syncNeo4j();
    setSyncMsg(
      res.synced
        ? `Synced ${res.nodes} nodes and ${res.edges} edges to Neo4j!`
        : `Neo4j offline: ${res.error}`,
    );
    await onRefresh();
  };

  const handleRunVectorDebug = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!vecQuery.trim()) return;
    const res = await api.searchDebug(vecQuery.trim(), 5);
    setVecRes(res);
  };

  return (
    <div className="grid h-full grid-cols-1 gap-4 overflow-y-auto p-1 lg:grid-cols-2">
      {/* Left: Neo4j Cypher Console */}
      <div className="flex flex-col rounded-2xl glass-panel p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Terminal className="h-4 w-4 text-cyan-400" />
            <h2 className="font-display text-base font-bold text-white">Neo4j Cypher Inspector</h2>
          </div>
          <div className="flex items-center gap-2">
            <span
              className={`rounded-lg px-2 py-0.5 font-mono text-[10px] ${
                neo4jConnected
                  ? 'bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/30'
                  : 'bg-amber-500/15 text-amber-300 ring-1 ring-amber-500/30'
              }`}
            >
              {neo4jConnected ? 'Neo4j Bolt Live' : 'Local Mirror Emulator'}
            </span>
            <button
              onClick={handleSync}
              className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-2.5 py-1 text-[11px] text-slate-300 ring-1 ring-slate-700 hover:text-white"
            >
              <RefreshCw className="h-3 w-3" /> Sync Neo4j
            </button>
          </div>
        </div>

        {syncMsg && (
          <div className="mt-2 rounded-lg bg-slate-900/90 px-3 py-1.5 text-[11px] text-cyan-300">{syncMsg}</div>
        )}

        <div className="mt-3 flex flex-wrap gap-1.5">
          {CYPHER_PRESETS.map((p) => (
            <button
              key={p.label}
              onClick={() => setCypher(p.query)}
              className="rounded-lg bg-slate-900 px-2.5 py-1 text-[11px] text-slate-300 ring-1 ring-slate-800 hover:border-cyan-400/50 hover:text-white"
            >
              {p.label}
            </button>
          ))}
        </div>

        <textarea
          rows={3}
          value={cypher}
          onChange={(e) => setCypher(e.target.value)}
          className="mt-3 w-full rounded-xl border border-slate-800 bg-slate-950/90 p-3 font-mono text-xs text-cyan-200 outline-none focus:border-cyan-400/60"
        />

        <div className="mt-2 flex justify-end">
          <button
            onClick={handleRunCypher}
            className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:brightness-110"
          >
            <Play className="h-3.5 w-3.5" /> Run Cypher
          </button>
        </div>

        {cypherResult && (
          <div className="mt-3 flex-1 overflow-auto rounded-xl border border-slate-800 bg-slate-950/80 p-3">
            {cypherResult.note && <div className="mb-2 text-[10px] text-amber-300">{cypherResult.note}</div>}
            {cypherResult.error && <div className="text-xs text-rose-400">{cypherResult.error}</div>}
            {cypherResult.rows.length > 0 ? (
              <table className="w-full text-left font-mono text-[11px]">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    {Object.keys(cypherResult.rows[0]).map((col) => (
                      <th key={col} className="px-2 py-1.5">
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {cypherResult.rows.map((row, idx) => (
                    <tr key={idx} className="border-b border-slate-900 text-slate-200">
                      {Object.values(row).map((val, cidx) => (
                        <td key={cidx} className="px-2 py-1.5">
                          {typeof val === 'object' ? JSON.stringify(val) : String(val)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <div className="text-xs text-slate-500">0 rows returned.</div>
            )}
          </div>
        )}
      </div>

      {/* Right: FAISS vs BM25 vs Hybrid RRF Bench */}
      <div className="flex flex-col rounded-2xl glass-panel p-5">
        <div className="flex items-center gap-2">
          <Search className="h-4 w-4 text-violet-400" />
          <h2 className="font-display text-base font-bold text-white">FAISS + BM25 + Entity Linking Lab</h2>
        </div>
        <p className="mt-0.5 text-xs text-slate-400">
          Inspect exact cosine similarity scores from FAISS IndexFlatIP alongside BM25 and Reciprocal Rank Fusion.
        </p>

        <form onSubmit={handleRunVectorDebug} className="mt-3 flex gap-2">
          <input
            value={vecQuery}
            onChange={(e) => setVecQuery(e.target.value)}
            placeholder="Test vector + entity retrieval..."
            className="flex-1 rounded-xl border border-slate-800 bg-slate-950/90 px-3 py-2 text-xs text-white outline-none focus:border-violet-400/60"
          />
          <button
            type="submit"
            className="rounded-xl bg-gradient-to-r from-violet-500 to-cyan-600 px-3.5 py-2 text-xs font-semibold text-white hover:brightness-110"
          >
            Benchmark
          </button>
        </form>

        {vecRes && (
          <div className="mt-4 flex-1 space-y-3 overflow-y-auto pr-1">
            {vecRes.entities.length > 0 && (
              <div>
                <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-cyan-300">
                  Entity FAISS Seed Matches
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {vecRes.entities.map((e) => (
                    <span
                      key={e.id}
                      className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-2.5 py-1 font-mono text-[11px] text-cyan-200"
                    >
                      {e.name} ({e.score})
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div>
              <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-violet-300">
                Hybrid RRF Top Chunks
              </div>
              <div className="space-y-2">
                {vecRes.hybrid.map((item) => (
                  <div key={item.chunk_id} className="rounded-xl border border-slate-800 bg-slate-950/80 p-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-white">{item.doc_title}</span>
                      <span className="font-mono text-[10px] text-emerald-300">
                        RRF {item.rrf_score} · FAISS {item.dense_score} · BM25 {item.bm25_score}
                      </span>
                    </div>
                    <p className="mt-1 line-clamp-3 text-[11px] text-slate-400">{item.text}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
