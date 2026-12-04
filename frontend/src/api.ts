import type {
  CompareResponse,
  DemoPreset,
  DocumentMeta,
  GraphSnapshot,
  RetrievedChunk,
  SubgraphContext,
  SystemStatus,
} from './types';

async function apiJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    const errText = await res.text();
    let msg = errText;
    try {
      const parsed = JSON.parse(errText);
      msg = parsed.detail || errText;
    } catch {
      // keep raw
    }
    throw new Error(msg || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getStatus: () => apiJson<SystemStatus>('/api/status'),
  getGraph: (limit = 250) => apiJson<GraphSnapshot>(`/api/graph?limit=${limit}`),
  getNodeDetails: (nodeId: string) =>
    apiJson<{
      node: Record<string, unknown>;
      neighborhood: SubgraphContext;
      linked_chunks: Array<{ chunk_id: string; doc_title: string; text: string }>;
    }>(`/api/graph/node/${encodeURIComponent(nodeId)}`),

  getDocuments: () => apiJson<{ documents: DocumentMeta[] }>('/api/documents'),
  getDemoPresets: () => apiJson<{ presets: DemoPreset[] }>('/api/demo/presets'),

  loadDemoPreset: (presetId: string, useLlm = false) =>
    apiJson<{ status: string; documents: DocumentMeta[] }>(
      `/api/demo/load/${encodeURIComponent(presetId)}?use_llm=${useLlm}`,
      { method: 'POST' },
    ),

  ingestText: (payload: {
    title: string;
    text: string;
    chunk_size: number;
    chunk_overlap: number;
    extract_with_llm: boolean;
  }) =>
    apiJson<{ status: string; document: DocumentMeta }>('/api/ingest/text', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  ingestUrl: (payload: { url: string; title?: string; chunk_size: number; chunk_overlap: number }) =>
    apiJson<{ status: string; document: DocumentMeta }>('/api/ingest/url', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  ingestFile: (file: File, chunkSize = 650, chunkOverlap = 100, extractWithLlm = true) => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('chunk_size', String(chunkSize));
    fd.append('chunk_overlap', String(chunkOverlap));
    fd.append('extract_with_llm', String(extractWithLlm));
    return apiJson<{ status: string; document: DocumentMeta }>('/api/ingest/file', {
      method: 'POST',
      body: fd,
    });
  },

  deleteDocument: (docId: string) =>
    apiJson<{ status: string }>(`/api/documents/${encodeURIComponent(docId)}`, {
      method: 'DELETE',
    }),

  resetWorkspace: () => apiJson<{ status: string }>('/api/reset', { method: 'POST' }),

  compareModes: (payload: { question: string; graph_hops: number; top_k_chunks: number; model?: string }) =>
    apiJson<CompareResponse>('/api/compare', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  searchDebug: (query: string, topK = 6) =>
    apiJson<{
      hybrid: Array<{ chunk_id: string; doc_title: string; text: string; rrf_score: number; dense_score: number; bm25_score: number }>;
      dense: Array<{ chunk_id: string; doc_title: string; text: string; score: number }>;
      bm25: Array<{ chunk_id: string; doc_title: string; text: string; score: number }>;
      entities: Array<{ id: string; name: string; type: string; score: number }>;
    }>('/api/search/debug', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, top_k: topK }),
    }),

  runCypher: (query: string) =>
    apiJson<{ backend: string; note?: string; error?: string; rows: Array<Record<string, unknown>>; count: number }>(
      '/api/cypher',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query }),
      },
    ),

  syncNeo4j: () =>
    apiJson<{ synced: boolean; nodes?: number; edges?: number; error?: string }>('/api/neo4j/sync', {
      method: 'POST',
    }),

  updateConfig: (payload: {
    openrouter_model?: string;
    neo4j_uri?: string;
    neo4j_user?: string;
    neo4j_password?: string;
    embedding_provider?: string;
  }) =>
    apiJson<{
      status: string;
      active_model: string;
      embedding_provider: string;
      neo4j_connected: boolean;
      neo4j_error?: string | null;
    }>('/api/config', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  streamQuery: async (
    payload: {
      question: string;
      mode: string;
      graph_hops: number;
      top_k_chunks: number;
      model?: string;
      history: Array<{ role: string; content: string }>;
    },
    handlers: {
      onStep?: (ev: { stage: string; status: string; label: string }) => void;
      onContext?: (ev: { retrieval_ms: number; chunks: RetrievedChunk[]; subgraph: SubgraphContext }) => void;
      onModel?: (model: string) => void;
      onToken?: (text: string) => void;
      onDone?: (ev: { model: string; llm_ms: number; retrieval_ms: number }) => void;
      onError?: (msg: string) => void;
    },
  ) => {
    const res = await fetch('/api/query/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok || !res.body) {
      throw new Error(`Query failed (${res.status})`);
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';
      for (const rawLine of lines) {
        const line = rawLine.trim();
        if (!line.startsWith('data:')) continue;
        const jsonStr = line.slice(5).trim();
        if (!jsonStr) continue;
        try {
          const ev = JSON.parse(jsonStr);
          if (ev.type === 'step') handlers.onStep?.(ev);
          else if (ev.type === 'context') handlers.onContext?.(ev);
          else if (ev.type === 'model') handlers.onModel?.(ev.model);
          else if (ev.type === 'token') handlers.onToken?.(ev.text);
          else if (ev.type === 'done') handlers.onDone?.(ev);
          else if (ev.type === 'error') handlers.onError?.(ev.message);
        } catch {
          // ignore malformed keepalive
        }
      }
    }
  },
};
