import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  forceCenter,
  forceCollide,
  forceLink,
  forceManyBody,
  forceSimulation,
  type Simulation,
  type SimulationLinkDatum,
  type SimulationNodeDatum,
} from 'd3-force';
import {
  Compass,
  Maximize2,
  RefreshCw,
  Search,
  Sparkles,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { api } from '../api';
import type { EntityNode, GraphSnapshot, RelationEdge } from '../types';

const TYPE_COLORS: Record<string, string> = {
  Technology: '#22d3ee', // cyan-400
  Model: '#a78bfa', // violet-400
  System: '#38bdf8', // sky-400
  Algorithm: '#34d399', // emerald-400
  Organization: '#fbbf24', // amber-400
  Concept: '#fb7185', // rose-400
  Location: '#2dd4bf', // teal-400
  Event: '#fb923c', // orange-400
  Person: '#f472b6', // pink-400
  Dataset: '#818cf8', // indigo-400
  Metric: '#a3e635', // lime-400
};

function colorForType(type: string): string {
  return TYPE_COLORS[type] || '#94a3b8';
}

interface SimNode extends SimulationNodeDatum {
  id: string;
  data: EntityNode;
  radius: number;
}

interface SimLink extends SimulationLinkDatum<SimNode> {
  id: string;
  data: RelationEdge;
}

interface Props {
  graph: GraphSnapshot | null;
  highlightedNodeIds: Set<string>;
  highlightedEdgeIds: Set<string>;
  seedNodeIds: Set<string>;
  focusedNodeId: string | null;
  onSelectNode: (id: string | null) => void;
  onAskAboutEntity?: (entityName: string) => void;
}

export const KnowledgeGraphCanvas: React.FC<Props> = ({
  graph,
  highlightedNodeIds,
  highlightedEdgeIds,
  seedNodeIds,
  focusedNodeId,
  onSelectNode,
  onAskAboutEntity,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);

  const simRef = useRef<Simulation<SimNode, SimLink> | null>(null);
  const nodesRef = useRef<SimNode[]>([]);
  const linksRef = useRef<SimLink[]>([]);
  const transformRef = useRef({ x: 0, y: 0, k: 1 });
  const dragNodeRef = useRef<SimNode | null>(null);
  const panStartRef = useRef<{ x: number; y: number; tx: number; ty: number } | null>(null);
  const hoverNodeRef = useRef<SimNode | null>(null);

  const [searchTerm, setSearchTerm] = useState('');
  const [activeTypeFilter, setActiveTypeFilter] = useState<string>('ALL');
  const [hoveredName, setHoveredName] = useState<string | null>(null);
  const [selectedDetails, setSelectedDetails] = useState<{
    node: Record<string, unknown>;
    linked_chunks: Array<{ chunk_id: string; doc_title: string; text: string }>;
  } | null>(null);

  const entityTypes = useMemo(() => {
    if (!graph) return [];
    const counts = graph.stats.entity_types || {};
    return Object.entries(counts)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 7);
  }, [graph]);

  const filteredIds = useMemo(() => {
    if (!graph) return new Set<string>();
    const q = searchTerm.trim().toLowerCase();
    const set = new Set<string>();
    for (const n of graph.nodes) {
      const typeOk = activeTypeFilter === 'ALL' || n.type === activeTypeFilter;
      const searchOk = !q || n.name.toLowerCase().includes(q) || n.type.toLowerCase().includes(q);
      if (typeOk && searchOk) set.add(n.id);
    }
    return set;
  }, [graph, searchTerm, activeTypeFilter]);

  // Fetch node details when focused
  useEffect(() => {
    if (!focusedNodeId) {
      setSelectedDetails(null);
      return;
    }
    let cancelled = false;
    api
      .getNodeDetails(focusedNodeId)
      .then((res) => {
        if (!cancelled) setSelectedDetails(res);
      })
      .catch(() => {
        if (!cancelled) setSelectedDetails(null);
      });
    return () => {
      cancelled = true;
    };
  }, [focusedNodeId]);

  // Pan smoothly to focusedNodeId if requested from chat citations
  useEffect(() => {
    if (!focusedNodeId) return;
    const node = nodesRef.current.find((n) => n.id === focusedNodeId);
    const canvas = canvasRef.current;
    if (node && canvas && node.x !== undefined && node.y !== undefined) {
      const w = canvas.clientWidth;
      const h = canvas.clientHeight;
      const k = Math.max(transformRef.current.k, 1.15);
      transformRef.current = {
        k,
        x: w / 2 - node.x * k,
        y: h / 2 - node.y * k,
      };
    }
  }, [focusedNodeId]);

  // Initialize D3 simulation whenever graph changes
  useEffect(() => {
    const canvas = canvasRef.current;
    const container = containerRef.current;
    if (!canvas || !container || !graph) return;

    const width = container.clientWidth || 800;
    const height = container.clientHeight || 600;

    // Preserve previous positions when graph updates
    const prevPos = new Map(nodesRef.current.map((n) => [n.id, { x: n.x, y: n.y }]));

    const simNodes: SimNode[] = graph.nodes.map((n, idx) => {
      const prev = prevPos.get(n.id);
      const angle = (idx / Math.max(1, graph.nodes.length)) * Math.PI * 2;
      return {
        id: n.id,
        data: n,
        radius: Math.min(24, Math.max(8, 8 + Math.sqrt(n.degree + 1) * 3.1)),
        x: prev?.x ?? width / 2 + Math.cos(angle) * 140,
        y: prev?.y ?? height / 2 + Math.sin(angle) * 140,
      };
    });

    const nodeMap = new Map(simNodes.map((n) => [n.id, n]));
    const simLinks: SimLink[] = graph.edges
      .filter((e) => nodeMap.has(e.source) && nodeMap.has(e.target))
      .map((e) => ({
        id: e.id,
        source: nodeMap.get(e.source)!,
        target: nodeMap.get(e.target)!,
        data: e,
      }));

    nodesRef.current = simNodes;
    linksRef.current = simLinks;

    if (transformRef.current.x === 0 && transformRef.current.y === 0) {
      transformRef.current = { x: 0, y: 0, k: 1 };
    }

    simRef.current?.stop();
    const sim = forceSimulation<SimNode, SimLink>(simNodes)
      .force(
        'link',
        forceLink<SimNode, SimLink>(simLinks)
          .id((d) => d.id)
          .distance(108)
          .strength(0.55),
      )
      .force('charge', forceManyBody<SimNode>().strength(-290))
      .force('center', forceCenter(width / 2, height / 2))
      .force('collide', forceCollide<SimNode>().radius((d) => d.radius + 16));

    simRef.current = sim;
    return () => {
      sim.stop();
    };
  }, [graph]);

  // High-FPS animation loop for glowing nodes & retrieval particles
  useEffect(() => {
    const canvas = canvasRef.current;
    const container = containerRef.current;
    if (!canvas || !container) return;

    let rafId = 0;

    const render = (time: number) => {
      const dpr = window.devicePixelRatio || 1;
      const w = container.clientWidth;
      const h = container.clientHeight;
      if (canvas.width !== Math.floor(w * dpr) || canvas.height !== Math.floor(h * dpr)) {
        canvas.width = Math.floor(w * dpr);
        canvas.height = Math.floor(h * dpr);
      }

      const ctx = canvas.getContext('2d');
      if (!ctx) return;

      ctx.save();
      ctx.scale(dpr, dpr);
      ctx.clearRect(0, 0, w, h);

      const { x: tx, y: ty, k } = transformRef.current;
      ctx.translate(tx, ty);
      ctx.scale(k, k);

      const hasSubgraphHighlight = highlightedNodeIds.size > 0;
      const tSec = time * 0.001;

      // Draw edges
      for (const link of linksRef.current) {
        const s = link.source as SimNode;
        const t = link.target as SimNode;
        if (s.x === undefined || s.y === undefined || t.x === undefined || t.y === undefined) continue;
        if (!filteredIds.has(s.id) || !filteredIds.has(t.id)) continue;

        const isHighlightedEdge =
          highlightedEdgeIds.has(link.id) ||
          (highlightedNodeIds.has(s.id) && highlightedNodeIds.has(t.id));
        const isConnectedToFocus = focusedNodeId && (s.id === focusedNodeId || t.id === focusedNodeId);

        let alpha = 0.24;
        if (hasSubgraphHighlight) alpha = isHighlightedEdge ? 0.92 : 0.06;
        else if (focusedNodeId) alpha = isConnectedToFocus ? 0.9 : 0.09;

        ctx.beginPath();
        ctx.moveTo(s.x, s.y);
        ctx.lineTo(t.x, t.y);
        ctx.strokeStyle = isHighlightedEdge
          ? `rgba(34, 211, 238, ${alpha})`
          : isConnectedToFocus
            ? `rgba(167, 139, 250, ${alpha})`
            : `rgba(148, 163, 184, ${alpha})`;
        ctx.lineWidth = isHighlightedEdge || isConnectedToFocus ? 2 / Math.sqrt(k) : 1 / Math.sqrt(k);
        ctx.stroke();

        // Directional arrowhead near target radius
        const dx = t.x - s.x;
        const dy = t.y - s.y;
        const dist = Math.hypot(dx, dy) || 1;
        const ux = dx / dist;
        const uy = dy / dist;
        const tipX = t.x - ux * (t.radius + 4);
        const tipY = t.y - uy * (t.radius + 4);
        const arrowLen = 6;
        ctx.beginPath();
        ctx.moveTo(tipX, tipY);
        ctx.lineTo(tipX - ux * arrowLen - uy * 3, tipY - uy * arrowLen + ux * 3);
        ctx.lineTo(tipX - ux * arrowLen + uy * 3, tipY - uy * arrowLen - ux * 3);
        ctx.closePath();
        ctx.fillStyle = isHighlightedEdge
          ? `rgba(34, 211, 238, ${alpha})`
          : `rgba(148, 163, 184, ${alpha})`;
        ctx.fill();

        // Animated energy particle along active retrieved edges
        if (isHighlightedEdge || isConnectedToFocus) {
          const phase = (tSec * 0.55 + (link.index || 0) * 0.17) % 1;
          const px = s.x + dx * phase;
          const py = s.y + dy * phase;
          ctx.beginPath();
          ctx.arc(px, py, 3, 0, Math.PI * 2);
          ctx.fillStyle = isHighlightedEdge ? '#34d399' : '#c084fc';
          ctx.fill();
        }

        // Edge relationship label when zoomed in or active
        if ((k > 0.95 && !hasSubgraphHighlight) || isHighlightedEdge || isConnectedToFocus) {
          const mx = (s.x + t.x) / 2;
          const my = (s.y + t.y) / 2;
          ctx.font = `500 ${Math.max(7.5, 9 / Math.sqrt(k))}px "JetBrains Mono", monospace`;
          ctx.textAlign = 'center';
          ctx.fillStyle = isHighlightedEdge ? 'rgba(165, 243, 252, 0.95)' : 'rgba(148, 163, 184, 0.65)';
          ctx.fillText(link.data.type, mx, my - 3);
        }
      }

      // Draw nodes
      for (const node of nodesRef.current) {
        if (node.x === undefined || node.y === undefined) continue;
        if (!filteredIds.has(node.id)) continue;

        const baseColor = colorForType(node.data.type);
        const isHighlighted = highlightedNodeIds.has(node.id);
        const isSeed = seedNodeIds.has(node.id);
        const isFocused = focusedNodeId === node.id;
        const isHovered = hoverNodeRef.current?.id === node.id;

        let opacity = 1;
        if (hasSubgraphHighlight && !isHighlighted) opacity = 0.18;
        else if (!hasSubgraphHighlight && focusedNodeId && !isFocused) opacity = 0.55;

        ctx.globalAlpha = opacity;

        // Pulsing halo for seed / focused / retrieved subgraph nodes
        if (isSeed || isFocused || isHighlighted) {
          const pulse = isSeed || isFocused ? 4 + Math.sin(tSec * 4) * 2.5 : 3;
          ctx.beginPath();
          ctx.arc(node.x, node.y, node.radius + pulse, 0, Math.PI * 2);
          ctx.fillStyle = isFocused
            ? 'rgba(251, 191, 36, 0.25)'
            : isSeed
              ? 'rgba(52, 211, 153, 0.28)'
              : 'rgba(34, 211, 238, 0.18)';
          ctx.fill();
        }

        // Node circle
        ctx.beginPath();
        ctx.arc(node.x, node.y, node.radius, 0, Math.PI * 2);
        ctx.fillStyle = '#0b1120';
        ctx.fill();
        ctx.lineWidth = isFocused || isHovered ? 3 : 2;
        ctx.strokeStyle = isFocused ? '#fbbf24' : baseColor;
        ctx.stroke();

        // Inner glowing core
        ctx.beginPath();
        ctx.arc(node.x, node.y, node.radius * 0.52, 0, Math.PI * 2);
        ctx.fillStyle = baseColor;
        ctx.fill();

        // Label
        if (k > 0.55 || isHighlighted || isFocused || isHovered || node.data.degree >= 2) {
          const fontSize = isFocused || isHovered ? 12 : 10.5;
          ctx.font = `600 ${fontSize}px "Inter", sans-serif`;
          ctx.textAlign = 'center';
          ctx.fillStyle = isFocused ? '#fef3c7' : '#e2e8f0';
          ctx.fillText(node.data.name, node.x, node.y + node.radius + 14);
        }

        ctx.globalAlpha = 1;
      }

      ctx.restore();
      rafId = requestAnimationFrame(render);
    };

    rafId = requestAnimationFrame(render);
    return () => cancelAnimationFrame(rafId);
  }, [filteredIds, highlightedNodeIds, highlightedEdgeIds, seedNodeIds, focusedNodeId]);

  const screenToGraph = (clientX: number, clientY: number) => {
    const rect = canvasRef.current!.getBoundingClientRect();
    const sx = clientX - rect.left;
    const sy = clientY - rect.top;
    const { x, y, k } = transformRef.current;
    return { gx: (sx - x) / k, gy: (sy - y) / k, sx, sy };
  };

  const findNodeAt = (gx: number, gy: number): SimNode | null => {
    for (let i = nodesRef.current.length - 1; i >= 0; i--) {
      const n = nodesRef.current[i];
      if (!filteredIds.has(n.id) || n.x === undefined || n.y === undefined) continue;
      if (Math.hypot(gx - n.x, gy - n.y) <= n.radius + 5) return n;
    }
    return null;
  };

  const handleMouseDown = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const { gx, gy, sx, sy } = screenToGraph(e.clientX, e.clientY);
    const hit = findNodeAt(gx, gy);
    if (hit) {
      dragNodeRef.current = hit;
      hit.fx = hit.x;
      hit.fy = hit.y;
      simRef.current?.alphaTarget(0.25).restart();
      onSelectNode(hit.id);
    } else {
      panStartRef.current = {
        x: sx,
        y: sy,
        tx: transformRef.current.x,
        ty: transformRef.current.y,
      };
    }
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const { gx, gy, sx, sy } = screenToGraph(e.clientX, e.clientY);
    if (dragNodeRef.current) {
      dragNodeRef.current.fx = gx;
      dragNodeRef.current.fy = gy;
      return;
    }
    if (panStartRef.current) {
      transformRef.current = {
        ...transformRef.current,
        x: panStartRef.current.tx + (sx - panStartRef.current.x),
        y: panStartRef.current.ty + (sy - panStartRef.current.y),
      };
      return;
    }
    const hit = findNodeAt(gx, gy);
    hoverNodeRef.current = hit;
    setHoveredName(hit ? `${hit.data.name} (${hit.data.type})` : null);
  };

  const handleMouseUp = () => {
    if (dragNodeRef.current) {
      dragNodeRef.current.fx = null;
      dragNodeRef.current.fy = null;
      dragNodeRef.current = null;
      simRef.current?.alphaTarget(0);
    }
    panStartRef.current = null;
  };

  const handleWheel = (e: React.WheelEvent<HTMLCanvasElement>) => {
    e.preventDefault();
    const { sx, sy } = screenToGraph(e.clientX, e.clientY);
    const factor = e.deltaY < 0 ? 1.1 : 0.9;
    const prevK = transformRef.current.k;
    const nextK = Math.min(3.5, Math.max(0.28, prevK * factor));
    const ratio = nextK / prevK;
    transformRef.current = {
      k: nextK,
      x: sx - (sx - transformRef.current.x) * ratio,
      y: sy - (sy - transformRef.current.y) * ratio,
    };
  };

  const fitView = () => {
    const canvas = canvasRef.current;
    if (!canvas || nodesRef.current.length === 0) return;
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const n of nodesRef.current) {
      if (n.x !== undefined && n.y !== undefined) {
        minX = Math.min(minX, n.x);
        maxX = Math.max(maxX, n.x);
        minY = Math.min(minY, n.y);
        maxY = Math.max(maxY, n.y);
      }
    }
    if (!Number.isFinite(minX)) return;
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    const gw = Math.max(120, maxX - minX + 120);
    const gh = Math.max(120, maxY - minY + 120);
    const k = Math.min(1.6, Math.max(0.35, Math.min(w / gw, h / gh)));
    const cx = (minX + maxX) / 2;
    const cy = (minY + maxY) / 2;
    transformRef.current = { k, x: w / 2 - cx * k, y: h / 2 - cy * k };
  };

  return (
    <div ref={containerRef} className="relative h-full w-full overflow-hidden rounded-2xl glass-panel">
      {/* Top Floating Controls */}
      <div className="pointer-events-none absolute inset-x-3 top-3 z-10 flex flex-wrap items-center justify-between gap-2">
        <div className="pointer-events-auto flex items-center gap-2 rounded-xl border border-slate-700/60 bg-slate-950/80 px-2.5 py-1.5 backdrop-blur-md">
          <Search className="h-3.5 w-3.5 text-cyan-400" />
          <input
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Filter entities..."
            className="w-36 bg-transparent text-xs text-slate-100 placeholder-slate-500 outline-none"
          />
          {searchTerm && (
            <button onClick={() => setSearchTerm('')} className="text-slate-400 hover:text-white">
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>

        {/* Entity Type Filter Chips */}
        <div className="pointer-events-auto flex flex-wrap items-center gap-1.5">
          <button
            onClick={() => setActiveTypeFilter('ALL')}
            className={`rounded-lg px-2 py-1 text-[11px] font-medium transition ${
              activeTypeFilter === 'ALL'
                ? 'bg-cyan-500/20 text-cyan-200 ring-1 ring-cyan-400/50'
                : 'bg-slate-900/75 text-slate-400 hover:text-slate-200'
            }`}
          >
            All ({graph?.nodes.length || 0})
          </button>
          {entityTypes.map(([etype, count]) => (
            <button
              key={etype}
              onClick={() => setActiveTypeFilter(activeTypeFilter === etype ? 'ALL' : etype)}
              className={`flex items-center gap-1.5 rounded-lg px-2 py-1 text-[11px] font-medium transition ${
                activeTypeFilter === etype
                  ? 'bg-slate-800 text-white ring-1 ring-white/30'
                  : 'bg-slate-900/75 text-slate-400 hover:text-slate-200'
              }`}
            >
              <span className="h-2 w-2 rounded-full" style={{ backgroundColor: colorForType(etype) }} />
              {etype} ({count})
            </button>
          ))}
        </div>
      </div>

      {/* Empty State */}
      {(!graph || graph.nodes.length === 0) && (
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center p-6 text-center">
          <div className="mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-cyan-500/10 ring-1 ring-cyan-400/30">
            <Compass className="h-7 w-7 text-cyan-400" />
          </div>
          <h3 className="font-display text-lg font-semibold text-slate-100">Knowledge Graph Empty</h3>
          <p className="mt-1 max-w-sm text-xs text-slate-400">
            Load a 1-click Knowledge Dataset or ingest a PDF/Text document in the{' '}
            <span className="text-cyan-300">Ingest Studio</span> to watch Neo4j &amp; FAISS build your graph live.
          </p>
        </div>
      )}

      {/* Interactive Canvas */}
      <canvas
        ref={canvasRef}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onMouseLeave={handleMouseUp}
        onWheel={handleWheel}
        className={`h-full w-full ${hoveredName ? 'cursor-pointer' : 'cursor-grab active:cursor-grabbing'}`}
      />

      {/* Bottom Left Controls & Hovered Badge */}
      <div className="pointer-events-none absolute bottom-3 left-3 z-10 flex items-center gap-2">
        <div className="pointer-events-auto flex items-center gap-1 rounded-xl border border-slate-700/60 bg-slate-950/85 p-1 backdrop-blur-md">
          <button
            onClick={() => {
              transformRef.current.k = Math.min(3.5, transformRef.current.k * 1.2);
            }}
            title="Zoom In"
            className="rounded-lg p-1.5 text-slate-300 hover:bg-slate-800 hover:text-white"
          >
            <ZoomIn className="h-3.5 w-3.5" />
          </button>
          <button
            onClick={() => {
              transformRef.current.k = Math.max(0.28, transformRef.current.k * 0.85);
            }}
            title="Zoom Out"
            className="rounded-lg p-1.5 text-slate-300 hover:bg-slate-800 hover:text-white"
          >
            <ZoomOut className="h-3.5 w-3.5" />
          </button>
          <button
            onClick={fitView}
            title="Fit Graph"
            className="rounded-lg p-1.5 text-slate-300 hover:bg-slate-800 hover:text-white"
          >
            <Maximize2 className="h-3.5 w-3.5" />
          </button>
          <button
            onClick={() => simRef.current?.alpha(0.6).restart()}
            title="Re-run Force Layout"
            className="rounded-lg p-1.5 text-slate-300 hover:bg-slate-800 hover:text-white"
          >
            <RefreshCw className="h-3.5 w-3.5" />
          </button>
        </div>

        {hoveredName && (
          <div className="rounded-lg border border-cyan-500/30 bg-slate-950/90 px-2.5 py-1 text-[11px] font-medium text-cyan-200">
            {hoveredName}
          </div>
        )}
      </div>

      {/* Subgraph Legend when active */}
      {highlightedNodeIds.size > 0 && (
        <div className="pointer-events-none absolute bottom-3 right-3 z-10 flex items-center gap-3 rounded-xl border border-emerald-500/30 bg-slate-950/85 px-3 py-1.5 text-[11px] text-slate-300">
          <span className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" /> Seed Hit
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-cyan-400" /> 2-Hop Subgraph ({highlightedNodeIds.size} nodes)
          </span>
        </div>
      )}

      {/* Selected Node Floating Inspector Drawer */}
      {focusedNodeId && selectedDetails && (
        <div className="absolute right-3 top-14 z-20 max-h-[75%] w-72 overflow-y-auto rounded-2xl border border-slate-700/70 bg-slate-950/92 p-4 shadow-2xl backdrop-blur-xl">
          <div className="flex items-start justify-between gap-2">
            <div>
              <span
                className="inline-block rounded-md px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-slate-950"
                style={{ backgroundColor: colorForType(String(selectedDetails.node.type || 'Concept')) }}
              >
                {String(selectedDetails.node.type || 'Concept')}
              </span>
              <h4 className="mt-1.5 font-display text-base font-bold text-white">
                {String(selectedDetails.node.name || focusedNodeId)}
              </h4>
            </div>
            <button
              onClick={() => onSelectNode(null)}
              className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {Boolean(selectedDetails.node.description) && (
            <p className="mt-2 text-xs leading-relaxed text-slate-300">
              {String(selectedDetails.node.description)}
            </p>
          )}

          <div className="mt-3 grid grid-cols-2 gap-2 text-[11px]">
            <div className="rounded-lg bg-slate-900/90 p-2">
              <div className="text-slate-500">Degree</div>
              <div className="font-mono font-semibold text-cyan-300">
                {String(selectedDetails.node.degree ?? 0)} edges
              </div>
            </div>
            <div className="rounded-lg bg-slate-900/90 p-2">
              <div className="text-slate-500">Node ID</div>
              <div className="truncate font-mono text-slate-300">{focusedNodeId}</div>
            </div>
          </div>

          {onAskAboutEntity && (
            <button
              onClick={() => onAskAboutEntity(String(selectedDetails.node.name || focusedNodeId))}
              className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-cyan-500/20 to-violet-500/20 px-3 py-2 text-xs font-medium text-cyan-200 ring-1 ring-cyan-400/40 transition hover:from-cyan-500/30 hover:to-violet-500/30"
            >
              <Sparkles className="h-3.5 w-3.5" /> Ask Copilot about this Entity
            </button>
          )}

          {selectedDetails.linked_chunks.length > 0 && (
            <div className="mt-4">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Linked FAISS Chunks ({selectedDetails.linked_chunks.length})
              </div>
              <div className="mt-2 space-y-2">
                {selectedDetails.linked_chunks.slice(0, 3).map((ch) => (
                  <div key={ch.chunk_id} className="rounded-lg border border-slate-800 bg-slate-900/70 p-2">
                    <div className="text-[10px] font-medium text-violet-300">{ch.doc_title}</div>
                    <div className="mt-1 line-clamp-3 text-[11px] text-slate-400">{ch.text}</div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
