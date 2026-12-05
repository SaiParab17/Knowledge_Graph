# KnowledgeMesh Documentation Index

This index guides group members on how to use [KNOWLEDGEMESH_PROJECT_MASTER_DOSSIER.md](./KNOWLEDGEMESH_PROJECT_MASTER_DOSSIER.md) inside separate AI/ChatGPT conversations to draft consistent, verifiable academic and engineering documents without needing raw codebase access.

---

## Quick Usage Workflow

1. **Upload File:** Attach `KNOWLEDGEMESH_PROJECT_MASTER_DOSSIER.md` to your ChatGPT / LLM workspace.
2. **Respect Evidence Labels:** Instruct your prompt: *"Only state facts tagged `[VERIFIED]` as implemented features. Keep `[PLANNED]`, `[PENDING]`, and `[UNKNOWN]` items clearly separated and never invent test numbers or personal details."*
3. **Use Deliverable Mapping Below:** Copy the targeted section list for your assigned document.

---

## Deliverable-to-Section Map

| Deliverable | Primary Sections in Master Dossier | Missing Inputs Team Must Supply |
|---|---|---|
| **IEEE Research Paper** | Sections `1`, `2.2` (Diagrams 1–8), `3`, `4`, `5`, `6`, `8`, `12` | End-to-end live LLM Faithfulness/Relevance runs after OpenRouter reset; author names/affiliations |
| **VIT Major Project Report** | All sections `1–12` (see exact Chapter Table in Section `9`) | Team names & PRNs, Guide name, Certificate/Ack text, Project Schedule Gantt, UI Screenshots, Plagiarism & Exam Photos |
| **Project Synopsis** | Sections `1`, `2.1`, `3`, `5`, `11` | Team & guide details |
| **Software Requirements Specification (SRS)** | Sections `1.2–1.4`, `3`, `5`, `12` | Non-functional SLA targets if prescribed by guide |
| **System Design Document (SDD)** | Sections `2.2` (Mermaid diagrams), `3.A–3.I`, `4` | Exported SVG/PNG diagrams for print formatting |
| **Testing & Validation Report** | Sections `6.1–6.5`, `7` | Live Neo4j integration test logs if Neo4j Docker is started later |
| **Literature Survey** | Sections `8.3` (13 verified papers), `8.4` | Additional domain-specific institute citations if desired |
| **PPT Presentation / Research Poster** | Sections `1.2–1.4`, Diagrams `1 & 4`, Tables `5, 6.1, 6.2`, `11`, `12` | Live UI screenshots from `:8000` |
| **Project Viva Q&A Prep** | Sections `3`, `4` (algorithms & parameters), `6.2`, `7`, `12` | Individual module ownership per member |
| **Module-Level Technical Docs** | Individual subsections `3.A` through `3.I` | Member attribution from Section `11` |

---

## Mandatory Team Action Items Before Submission

- [ ] Fill all `[PLACEHOLDER]` fields in **Section 11** (Names, PRNs, Guide Name, Responsibility Matrix).
- [ ] Capture live UI screenshots of all 8 KnowledgeMesh views (`Dashboard`, `Explore & Copilot`, `Ingest Studio`, `Knowledge Graph`, `Compare Retrieval`, `Query Lab`, `LLM & Stack`, `Settings`).
- [ ] Export the 8 Mermaid diagrams from **Section 2.2** into high-resolution PNG/SVG assets for Word/LaTeX insertion.
- [ ] Start Neo4j (`docker compose up -d`) and replenish OpenRouter quota if demonstrating live Neo4j Cypher + live Compare LLM synthesis during examination.
- [ ] Reconcile `README.md` with actual `config.py` model chain (`google/gemma-4-26b-a4b-it:free` primary) if submitting repository documentation cleanly.
