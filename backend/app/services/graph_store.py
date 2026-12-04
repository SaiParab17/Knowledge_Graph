from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import networkx as nx
from neo4j import AsyncGraphDatabase
from rapidfuzz import fuzz

from app.config import settings
from app.models import EntityItem, GraphSnapshot, RelationItem

logger = logging.getLogger(__name__)


def _canonical_id(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    return slug or "entity"


class KnowledgeGraphStore:
    """
    Production Neo4j Knowledge Graph Store with a resilient Local NetworkX+JSON Mirror.
    - Uses Neo4j AsyncDriver + Cypher MERGE when Neo4j Bolt is reachable.
    - Always persists a synchronized local NetworkX graph mirror so the studio runs
      smoothly even before Docker/Neo4j Aura is started, and offers 1-click sync to Neo4j.
    """

    def __init__(self, data_dir: Optional[Path] = None) -> None:
        self.base_dir = (data_dir or settings.data_path) / "graph_store"
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.mirror_path = self.base_dir / "graph_mirror.json"

        self.driver = None
        self.neo4j_connected = False
        self.last_neo4j_error: Optional[str] = None

        self.graph: nx.MultiDiGraph = nx.MultiDiGraph()
        self._load_mirror()

    def _load_mirror(self) -> None:
        if not self.mirror_path.exists():
            return
        try:
            data = json.loads(self.mirror_path.read_text(encoding="utf-8"))
            self.graph = nx.MultiDiGraph()
            for node in data.get("nodes", []):
                nid = node["id"]
                self.graph.add_node(nid, **{k: v for k, v in node.items() if k != "id"})
            for edge in data.get("edges", []):
                self.graph.add_edge(
                    edge["source"],
                    edge["target"],
                    key=edge["id"],
                    **{k: v for k, v in edge.items() if k not in ("source", "target")},
                )
            logger.info(
                "Loaded graph mirror: %d nodes, %d edges",
                self.graph.number_of_nodes(),
                self.graph.number_of_edges(),
            )
        except Exception as exc:
            logger.error("Failed loading graph mirror: %s", exc)

    def _save_mirror(self) -> None:
        nodes = []
        for nid, attrs in self.graph.nodes(data=True):
            nodes.append({"id": nid, **attrs})
        edges = []
        for u, v, key, attrs in self.graph.edges(keys=True, data=True):
            edges.append({"id": key, "source": u, "target": v, **attrs})
        self.mirror_path.write_text(json.dumps({"nodes": nodes, "edges": edges}, indent=2), encoding="utf-8")

    def _session(self):
        db = settings.neo4j_database or None
        return self.driver.session(database=db)

    async def connect_neo4j(self) -> bool:
        if self.driver is not None:
            try:
                await self.driver.close()
            except Exception:
                pass
            self.driver = None

        uris = [settings.neo4j_uri]
        if settings.neo4j_uri.startswith("neo4j+s://"):
            uris.append("neo4j+ssc://" + settings.neo4j_uri[len("neo4j+s://"):])

        last_exc: Optional[Exception] = None
        for uri in uris:
            driver = None
            try:
                driver = AsyncGraphDatabase.driver(
                    uri,
                    auth=(settings.neo4j_user, settings.neo4j_password),
                    connection_timeout=6.0,
                    max_connection_lifetime=120.0,
                    liveness_check_timeout=15.0,
                    keep_alive=True,
                )
                await driver.verify_connectivity()
                try:
                    async with driver.session(database=settings.neo4j_database or None) as session:
                        await session.run(
                            "CREATE CONSTRAINT entity_id_unique IF NOT EXISTS "
                            "FOR (e:Entity) REQUIRE e.id IS UNIQUE"
                        )
                except Exception:
                    settings.neo4j_database = None
                    async with driver.session() as session:
                        await session.run(
                            "CREATE CONSTRAINT entity_id_unique IF NOT EXISTS "
                            "FOR (e:Entity) REQUIRE e.id IS UNIQUE"
                        )

                settings.neo4j_uri = uri
                self.driver = driver
                self.neo4j_connected = True
                self.last_neo4j_error = None
                logger.info("Connected to Neo4j at %s", uri)
                return True
            except Exception as exc:
                last_exc = exc
                if driver is not None:
                    try:
                        await driver.close()
                    except Exception:
                        pass

        self.neo4j_connected = False
        self.last_neo4j_error = str(last_exc) if last_exc else "Unknown Neo4j connection error"
        logger.info("Neo4j not reachable at %s (%s); using local graph mirror", settings.neo4j_uri, self.last_neo4j_error)
        return False

    async def close(self) -> None:
        if self.driver is not None:
            await self.driver.close()
            self.driver = None

    async def ensure_neo4j(self) -> bool:
        if self.driver is not None and self.neo4j_connected:
            try:
                await self.driver.verify_connectivity()
                return True
            except Exception:
                pass
        return await self.connect_neo4j()

    def _resolve_entity_id(self, name: str) -> str:
        """Fuzzy + canonical entity resolution to prevent duplicate nodes like 'Neo4j' vs 'Neo4j DB'."""
        candidate = _canonical_id(name)
        if candidate in self.graph:
            return candidate

        lower_name = name.strip().lower()
        best_id: Optional[str] = None
        best_score = 0.0

        for nid, attrs in self.graph.nodes(data=True):
            existing_name = str(attrs.get("name", "")).lower()
            aliases = [a.lower() for a in attrs.get("aliases", [])]
            if lower_name == existing_name or lower_name in aliases:
                return nid
            score = fuzz.token_sort_ratio(lower_name, existing_name)
            if score >= 90 and score > best_score:
                best_score = score
                best_id = nid

        return best_id or candidate

    async def upsert_triples(
        self,
        entities: List[Dict[str, Any]],
        relations: List[Dict[str, Any]],
        doc_id: str,
    ) -> Tuple[List[Dict[str, str]], int, int]:
        """Merge extracted entities and relations into both local mirror and Neo4j (if connected)."""
        name_to_id: Dict[str, str] = {}
        canonical_entities: List[Dict[str, str]] = []
        new_nodes = 0
        new_edges = 0

        for ent in entities:
            raw_name = str(ent.get("name", "")).strip()
            if not raw_name or len(raw_name) < 2:
                continue
            eid = self._resolve_entity_id(raw_name)
            name_to_id[raw_name.lower()] = eid
            etype = str(ent.get("type", "Concept")).strip() or "Concept"
            desc = str(ent.get("description", "")).strip()

            if eid not in self.graph:
                new_nodes += 1
                self.graph.add_node(
                    eid,
                    name=raw_name,
                    type=etype,
                    description=desc,
                    aliases=[],
                    doc_ids=[doc_id],
                )
            else:
                attrs = self.graph.nodes[eid]
                aliases = list(attrs.get("aliases", []))
                if raw_name.lower() != str(attrs.get("name", "")).lower() and raw_name not in aliases:
                    aliases.append(raw_name)
                doc_ids = list(attrs.get("doc_ids", []))
                if doc_id not in doc_ids:
                    doc_ids.append(doc_id)
                if desc and len(desc) > len(str(attrs.get("description", ""))):
                    attrs["description"] = desc
                attrs["aliases"] = aliases
                attrs["doc_ids"] = doc_ids

            node_attrs = self.graph.nodes[eid]
            canonical_entities.append(
                {
                    "id": eid,
                    "name": node_attrs.get("name", raw_name),
                    "type": node_attrs.get("type", etype),
                    "description": node_attrs.get("description", desc),
                }
            )

        edge_records: List[Dict[str, Any]] = []
        for rel in relations:
            src_raw = str(rel.get("source", "")).strip()
            tgt_raw = str(rel.get("target", "")).strip()
            rel_type = re.sub(r"[^A-Z0-9_]+", "_", str(rel.get("relation", "RELATED_TO")).strip().upper()).strip("_")
            if not rel_type:
                rel_type = "RELATED_TO"
            if not src_raw or not tgt_raw or src_raw.lower() == tgt_raw.lower():
                continue

            src_id = name_to_id.get(src_raw.lower()) or self._resolve_entity_id(src_raw)
            tgt_id = name_to_id.get(tgt_raw.lower()) or self._resolve_entity_id(tgt_raw)

            for nid, rname in ((src_id, src_raw), (tgt_id, tgt_raw)):
                if nid not in self.graph:
                    new_nodes += 1
                    self.graph.add_node(
                        nid,
                        name=rname,
                        type="Concept",
                        description="",
                        aliases=[],
                        doc_ids=[doc_id],
                    )
                    canonical_entities.append({"id": nid, "name": rname, "type": "Concept", "description": ""})

            edge_id = f"{src_id}__{rel_type}__{tgt_id}"
            desc = str(rel.get("description", "")).strip()
            if not self.graph.has_edge(src_id, tgt_id, key=edge_id):
                new_edges += 1
                self.graph.add_edge(
                    src_id,
                    tgt_id,
                    key=edge_id,
                    type=rel_type,
                    description=desc,
                    weight=1.0,
                    doc_id=doc_id,
                )
            else:
                edata = self.graph[src_id][tgt_id][edge_id]
                edata["weight"] = float(edata.get("weight", 1.0)) + 0.5
                if desc and not edata.get("description"):
                    edata["description"] = desc

            edge_records.append(
                {
                    "id": edge_id,
                    "source": src_id,
                    "target": tgt_id,
                    "type": rel_type,
                    "description": desc,
                    "doc_id": doc_id,
                }
            )

        self._save_mirror()

        if await self.ensure_neo4j():
            await self._write_neo4j(canonical_entities, edge_records, doc_id)

        return canonical_entities, new_nodes, new_edges

    async def _write_neo4j(
        self, entities: List[Dict[str, str]], edges: List[Dict[str, Any]], doc_id: str
    ) -> None:
        for attempt in range(2):
            if not self.driver:
                if not await self.connect_neo4j():
                    return
            try:
                async with self._session() as session:
                    if entities:
                        await session.run(
                            """
                            UNWIND $entities AS ent
                            MERGE (e:Entity {id: ent.id})
                            ON CREATE SET
                                e.name = ent.name,
                                e.type = ent.type,
                                e.description = ent.description,
                                e.doc_ids = [$doc_id]
                            ON MATCH SET
                                e.description = CASE WHEN size(ent.description) > size(coalesce(e.description,'')) THEN ent.description ELSE e.description END,
                                e.doc_ids = CASE WHEN NOT $doc_id IN coalesce(e.doc_ids, []) THEN coalesce(e.doc_ids, []) + $doc_id ELSE e.doc_ids END
                            """,
                            entities=entities,
                            doc_id=doc_id,
                        )
                    for edge in edges:
                        rel_label = re.sub(r"[^A-Z0-9_]", "_", edge["type"]) or "RELATED_TO"
                        await session.run(
                            f"""
                            MATCH (s:Entity {{id: $source}}), (t:Entity {{id: $target}})
                            MERGE (s)-[r:`{rel_label}` {{id: $id}}]->(t)
                            ON CREATE SET r.description = $description, r.weight = 1.0, r.doc_id = $doc_id
                            ON MATCH SET r.weight = coalesce(r.weight, 1.0) + 0.5
                            """,
                            source=edge["source"],
                            target=edge["target"],
                            id=edge["id"],
                            description=edge["description"],
                            doc_id=doc_id,
                        )
                return
            except Exception as exc:
                logger.warning("Neo4j write attempt %d failed (%s)", attempt + 1, exc)
                self.neo4j_connected = False
                self.last_neo4j_error = str(exc)
                if attempt == 0:
                    await self.connect_neo4j()

    async def sync_local_to_neo4j(self) -> Dict[str, Any]:
        ok = await self.connect_neo4j()
        if not ok or not self.driver:
            return {"synced": False, "error": self.last_neo4j_error or "Neo4j unreachable"}

        entities = [
            {
                "id": nid,
                "name": attrs.get("name", nid),
                "type": attrs.get("type", "Concept"),
                "description": attrs.get("description", ""),
            }
            for nid, attrs in self.graph.nodes(data=True)
        ]
        edges = [
            {
                "id": key,
                "source": u,
                "target": v,
                "type": attrs.get("type", "RELATED_TO"),
                "description": attrs.get("description", ""),
                "doc_id": attrs.get("doc_id", "sync"),
            }
            for u, v, key, attrs in self.graph.edges(keys=True, data=True)
        ]
        await self._write_neo4j(entities, edges, "sync")
        return {"synced": True, "nodes": len(entities), "edges": len(edges)}

    def _compute_analytics(self) -> Tuple[Dict[str, float], Dict[str, int]]:
        if self.graph.number_of_nodes() == 0:
            return {}, {}
        simple = nx.DiGraph(self.graph)
        try:
            pr = nx.pagerank(simple, alpha=0.85)
        except Exception:
            pr = {n: 1.0 / max(1, simple.number_of_nodes()) for n in simple.nodes()}

        undirected = simple.to_undirected()
        communities: Dict[str, int] = {}
        try:
            comms = list(nx.algorithms.community.label_propagation_communities(undirected))
            for idx, group in enumerate(comms):
                for nid in group:
                    communities[nid] = idx
        except Exception:
            for idx, comp in enumerate(nx.connected_components(undirected)):
                for nid in comp:
                    communities[nid] = idx

        return pr, communities

    def get_snapshot(self, limit_nodes: int = 250) -> GraphSnapshot:
        pr, communities = self._compute_analytics()
        sorted_nodes = sorted(
            self.graph.nodes(data=True),
            key=lambda x: (self.graph.degree(x[0]), pr.get(x[0], 0.0)),
            reverse=True,
        )[:limit_nodes]
        kept_ids = {nid for nid, _ in sorted_nodes}

        nodes = [
            EntityItem(
                id=nid,
                name=attrs.get("name", nid),
                type=attrs.get("type", "Concept"),
                description=attrs.get("description", ""),
                aliases=attrs.get("aliases", []),
                degree=int(self.graph.degree(nid)),
                pagerank=round(float(pr.get(nid, 0.0)), 5),
                community=int(communities.get(nid, 0)),
                doc_ids=attrs.get("doc_ids", []),
            )
            for nid, attrs in sorted_nodes
        ]

        edges: List[RelationItem] = []
        for u, v, key, attrs in self.graph.edges(keys=True, data=True):
            if u in kept_ids and v in kept_ids:
                edges.append(
                    RelationItem(
                        id=key,
                        source=u,
                        target=v,
                        source_name=self.graph.nodes[u].get("name", u),
                        target_name=self.graph.nodes[v].get("name", v),
                        type=attrs.get("type", "RELATED_TO"),
                        description=attrs.get("description", ""),
                        weight=float(attrs.get("weight", 1.0)),
                        doc_id=attrs.get("doc_id", ""),
                    )
                )

        type_counts: Dict[str, int] = {}
        for n in nodes:
            type_counts[n.type] = type_counts.get(n.type, 0) + 1

        return GraphSnapshot(
            nodes=nodes,
            edges=edges,
            backend="neo4j" if self.neo4j_connected else "local_mirror",
            neo4j_connected=self.neo4j_connected,
            stats={
                "total_nodes": self.graph.number_of_nodes(),
                "total_edges": self.graph.number_of_edges(),
                "entity_types": type_counts,
                "neo4j_uri": settings.neo4j_uri,
                "neo4j_error": self.last_neo4j_error,
            },
        )

    async def expand_subgraph(
        self, seed_ids: List[str], hops: int = 2, max_nodes: int = 30, max_edges: int = 55
    ) -> Dict[str, Any]:
        """
        Multi-hop GraphRAG expansion around seed entities.
        Uses Neo4j Cypher traversal when live, with exact NetworkX mirror parity.
        """
        valid_seeds = [sid for sid in seed_ids if sid in self.graph]
        if not valid_seeds:
            return {"nodes": [], "edges": [], "paths": [], "cypher_used": ""}

        cypher_query = (
            f"MATCH (s:Entity)-[r*1..{hops}]-(t:Entity) "
            f"WHERE s.id IN $seed_ids "
            f"RETURN DISTINCT s.id AS sid, t.id AS tid LIMIT {max_edges}"
        )

        visited = set(valid_seeds)
        neo4j_used = False

        if await self.ensure_neo4j() and self.driver is not None:
            try:
                async with self._session() as session:
                    res = await session.run(cypher_query, seed_ids=valid_seeds)
                    records = [r.data() async for r in res]
                for rec in records:
                    for key in ("sid", "tid"):
                        val = rec.get(key)
                        if val and val in self.graph and len(visited) < max_nodes:
                            visited.add(val)
                neo4j_used = True
            except Exception as exc:
                logger.warning("Neo4j expand_subgraph failed (%s), using mirror", exc)

        frontier = set(valid_seeds)
        undirected = self.graph.to_undirected()

        if not neo4j_used:
            for _ in range(hops):
                next_frontier = set()
                for nid in frontier:
                    if nid in undirected:
                        neighbors = sorted(
                            undirected.neighbors(nid),
                            key=lambda x: self.graph.degree(x),
                            reverse=True,
                        )[:8]
                        for nb in neighbors:
                            if len(visited) < max_nodes:
                                visited.add(nb)
                                next_frontier.add(nb)
                frontier = next_frontier
                if not frontier or len(visited) >= max_nodes:
                    break

        # Shortest bridge paths between top seed pairs
        bridge_paths: List[List[str]] = []
        for i in range(min(3, len(valid_seeds))):
            for j in range(i + 1, min(4, len(valid_seeds))):
                try:
                    path = nx.shortest_path(undirected, valid_seeds[i], valid_seeds[j])
                    if 2 <= len(path) <= 5:
                        for pnode in path:
                            visited.add(pnode)
                        bridge_paths.append([self.graph.nodes[p].get("name", p) for p in path])
                except Exception:
                    pass

        pr, communities = self._compute_analytics()
        sub_nodes = [
            EntityItem(
                id=nid,
                name=self.graph.nodes[nid].get("name", nid),
                type=self.graph.nodes[nid].get("type", "Concept"),
                description=self.graph.nodes[nid].get("description", ""),
                aliases=self.graph.nodes[nid].get("aliases", []),
                degree=int(self.graph.degree(nid)),
                pagerank=round(float(pr.get(nid, 0.0)), 5),
                community=int(communities.get(nid, 0)),
                doc_ids=self.graph.nodes[nid].get("doc_ids", []),
            ).model_dump()
            for nid in visited
            if nid in self.graph
        ]

        sub_edges = []
        for u, v, key, attrs in self.graph.edges(keys=True, data=True):
            if u in visited and v in visited:
                sub_edges.append(
                    RelationItem(
                        id=key,
                        source=u,
                        target=v,
                        source_name=self.graph.nodes[u].get("name", u),
                        target_name=self.graph.nodes[v].get("name", v),
                        type=attrs.get("type", "RELATED_TO"),
                        description=attrs.get("description", ""),
                        weight=float(attrs.get("weight", 1.0)),
                        doc_id=attrs.get("doc_id", ""),
                    ).model_dump()
                )
                if len(sub_edges) >= max_edges:
                    break

        return {
            "seed_ids": valid_seeds,
            "nodes": sub_nodes,
            "edges": sub_edges,
            "paths": bridge_paths,
            "cypher_used": cypher_query,
        }

    async def run_cypher(self, query: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Execute live Neo4j Cypher if connected, or evaluate common Cypher patterns on the local mirror."""
        if await self.ensure_neo4j() and self.driver is not None:
            try:
                async with self._session() as session:
                    result = await session.run(query, **(params or {}))
                    records = [record.data() async for record in result]
                return {"backend": "neo4j", "rows": records[:100], "count": len(records)}
            except Exception as exc:
                return {"backend": "neo4j", "error": str(exc), "rows": [], "count": 0}

        # Local mirror Cypher interpreter for common graph inspection queries
        q_lower = query.lower()
        pr, comms = self._compute_analytics()
        rows: List[Dict[str, Any]] = []

        if "match" in q_lower and ("-[" in q_lower or "-->" in q_lower or "--(" in q_lower):
            limit_m = re.search(r"limit\s+(\d+)", q_lower)
            lim = int(limit_m.group(1)) if limit_m else 25
            for u, v, key, attrs in list(self.graph.edges(keys=True, data=True))[:lim]:
                rows.append(
                    {
                        "source": self.graph.nodes[u].get("name", u),
                        "source_type": self.graph.nodes[u].get("type", "Concept"),
                        "relation": attrs.get("type", "RELATED_TO"),
                        "target": self.graph.nodes[v].get("name", v),
                        "target_type": self.graph.nodes[v].get("type", "Concept"),
                        "weight": attrs.get("weight", 1.0),
                    }
                )
        elif "count" in q_lower:
            rows.append(
                {
                    "node_count": self.graph.number_of_nodes(),
                    "edge_count": self.graph.number_of_edges(),
                }
            )
        else:
            limit_m = re.search(r"limit\s+(\d+)", q_lower)
            lim = int(limit_m.group(1)) if limit_m else 25
            ranked = sorted(self.graph.nodes(data=True), key=lambda x: self.graph.degree(x[0]), reverse=True)[:lim]
            for nid, attrs in ranked:
                rows.append(
                    {
                        "id": nid,
                        "name": attrs.get("name", nid),
                        "type": attrs.get("type", "Concept"),
                        "degree": self.graph.degree(nid),
                        "pagerank": round(pr.get(nid, 0.0), 5),
                        "community": comms.get(nid, 0),
                    }
                )

        return {
            "backend": "local_mirror",
            "note": "Executed via local NetworkX Cypher emulator (start Neo4j via docker-compose for full native Cypher).",
            "rows": rows,
            "count": len(rows),
        }

    async def delete_document(self, doc_id: str) -> None:
        edges_to_remove = [
            (u, v, key)
            for u, v, key, attrs in self.graph.edges(keys=True, data=True)
            if attrs.get("doc_id") == doc_id
        ]
        for u, v, key in edges_to_remove:
            self.graph.remove_edge(u, v, key=key)

        nodes_to_remove = []
        for nid, attrs in list(self.graph.nodes(data=True)):
            doc_ids = [d for d in attrs.get("doc_ids", []) if d != doc_id]
            attrs["doc_ids"] = doc_ids
            if not doc_ids and self.graph.degree(nid) == 0:
                nodes_to_remove.append(nid)
        for nid in nodes_to_remove:
            self.graph.remove_node(nid)

        self._save_mirror()

        if await self.ensure_neo4j() and self.driver is not None:
            try:
                async with self._session() as session:
                    await session.run("MATCH ()-[r {doc_id: $doc_id}]-() DELETE r", doc_id=doc_id)
                    await session.run(
                        "MATCH (e:Entity) WHERE $doc_id IN e.doc_ids "
                        "SET e.doc_ids = [d IN e.doc_ids WHERE d <> $doc_id] "
                        "WITH e WHERE size(e.doc_ids) = 0 AND NOT (e)--() DELETE e",
                        doc_id=doc_id,
                    )
            except Exception as exc:
                logger.warning("Neo4j delete cleanup failed: %s", exc)

    async def clear(self) -> None:
        self.graph.clear()
        self._save_mirror()
        if await self.ensure_neo4j() and self.driver is not None:
            try:
                async with self._session() as session:
                    await session.run("MATCH (n:Entity) DETACH DELETE n")
            except Exception as exc:
                logger.warning("Neo4j clear failed: %s", exc)


graph_store = KnowledgeGraphStore()
