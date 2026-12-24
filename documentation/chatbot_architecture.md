# AI-Powered Farming Assistant Chatbot Documentation

## 1. Chatbot Architecture

The **PigFarm AI Farming Assistant** combines **Retrieval-Augmented Generation (RAG)**, **Role-Based Live Database Query Tools**, **Veterinary Safety Guardrails**, and a **Configurable LLM Synthesis Layer** integrated into the FastAPI backend and React dashboard:

```text
React Frontend (/chatbot)
   │  JWT Bearer Auth
   ▼
FastAPI Router (/api/v1/chatbot/*)
   ├── Per-user ChatSession & ChatMessage persistence (SQLite/SQLAlchemy)
   ├── Role-Based Live DB Tools (ai_engine/chatbot/db_tools.py)
   ├── TF-IDF Cosine RAG Retriever (ai_engine/chatbot/retriever.py)
   ├── Veterinary & Safety Guardrails (ai_engine/chatbot/safety.py)
   └── LLM Client (ai_engine/chatbot/llm_client.py)
         ├── grounded_rag (offline verified synthesis default)
         ├── gemini (Google Gemini REST API via LLM_API_KEY)
         ├── openai (OpenAI-compatible Chat Completions REST API)
         └── ollama (Local Ollama REST API at LLM_BASE_URL)
```

---

## 2. AI Model & Provider Configuration

The backend (`backend/app/core/config.py` + `ai_engine/chatbot/llm_client.py`) loads all provider settings from environment variables inside `.env` (never hardcoded, never sent to the frontend):

| Variable | Purpose | Default / Supported Values |
| --- | --- | --- |
| `LLM_PROVIDER` | Selects response generator | `""` / `"grounded_rag"` (offline grounded RAG default), `"gemini"`, `"openai"`, `"ollama"` |
| `LLM_API_KEY` | Secret API key (server-side only; also reads `GEMINI_API_KEY` fallback) | `""` |
| `LLM_MODEL` | Override default model tag | `gemini-2.5-flash` (Gemini), `gpt-4o-mini` (OpenAI), `llama3.2` (Ollama), `swine-tfidf-rag-v1` (offline RAG) |
| `LLM_BASE_URL` | Optional endpoint override | Default vendor URL or `http://localhost:11434` for Ollama |
| `LLM_TIMEOUT_SECONDS` | HTTP request timeout | `20` |

When no external API key is supplied, the portal operates in **`grounded_rag`** mode, retrieving verified agricultural sections and live database facts cleanly without network dependencies. When an external provider (`gemini`, `openai`, `ollama`) is configured and fails (invalid key `401/403`, rate limit `429`, timeout, or connection error), the backend returns structured HTTP `502`/`503` errors without exposing credentials.

---

## 3. Knowledge Sources Integrated (`ai_engine/chatbot/knowledge_base/`)

All 7 indexed Markdown reference documents use public institutional veterinary & agricultural sources:

1. `01_breeds_and_selection.md` — **FAO & Iowa State University Pork Information Gateway** (breed roles, selection principles, configurable SK Farm breed policy).
2. `02_breeding_reproduction_gestation.md` — **Merck Veterinary Manual & ISU Extension** (21-day estrous cycle, standing heat signs, 114-day gestation baseline, ultrasound pregnancy checking).
3. `03_farrowing_and_piglet_care.md` — **FAO & Pork Information Gateway** (pre-farrowing sanitation, 32–35 °C piglet creep heat, colostrum within 6 hours, weaning transition).
4. `04_vaccination_and_biosecurity_hygiene.md` — **FAO Pig Biosecurity Guide & WOAH Terrestrial Animal Health Code** (perimeter control, 21–30 day quarantine, wash-before-disinfect, non-prescriptive vaccination policy).
5. `05_feeding_nutrition_and_water.md` — **National Swine Nutrition Guide (U.S. Pork Center / Extension)** (phase feeding, water requirements, mycotoxin storage prevention, heat-stress feed drops).
6. `06_common_swine_diseases_warning_signs.md` — **Merck Veterinary Manual & USDA APHIS Swine Health** (non-diagnostic observable warning signs, mandatory veterinary escalation).
7. `07_housing_environment_and_portal_procedures.md` — **Midwest Plan Service & SK Swine Farm Portal Procedures** (thermal comfort, stocking zones, unique Pig IDs, breeding-farrowing traceability).

---

## 4. Database Integration & RBAC Controls

`ai_engine/chatbot/db_tools.py` runs **read-only SQLAlchemy queries** scoped by `current_user.role` against `pig_master`, `breed_master`, `breeding_records`, `farrowing_records`, `vaccination_records`, `health_treatment_records`, `farm_locations`, `biosecurity_events`, `cleaning_tasks`, `visitor_logs`, `purchase_records`, and `suppliers`:

- **`admin` / `farm_manager`**: Full operational queries including herd overview, pig code lookup, vaccinations, breeding/farrowing schedules, health/quarantine, biosecurity, and full purchase expenditure summaries.
- **`veterinarian`**: Herd, clinical health/treatments, vaccinations, breeding/farrowing, biosecurity/quarantine, and **only** veterinary/vaccine/livestock purchase categories; general feed/equipment spend and audit logs are blocked.
- **`staff`**: Herd counts, breeds, vaccination reminders, health alerts, biosecurity cleaning/locations, and breeding/farrowing schedules; **purchase financials, supplier costs, user accounts, visitor phone numbers, and audit logs are explicitly denied**.
- **Session Isolation**: Every `ChatSession` is bound to `user_id == current_user.id`; cross-user access returns HTTP `403`.

---

## 5. Safety & Anti-Hallucination Rules

- **Strict Fact Separation**: UI and API responses display **Live Farm Database Facts** separately from **General Swine Farming Guidance** and clickable source citations.
- **No Disease Diagnosis or Drug Prescriptions**: `ai_engine/chatbot/safety.py` blocks dosage/prescription requests and clinical diagnosis claims, appending veterinary escalation warnings for red-flag symptoms.
- **No Invented Answers**: Off-topic queries with low RAG similarity and no DB intent receive an explicit *"I do not have verified agricultural reference documentation..."* reply.

---

## 6. Known Limitations

1. **Offline TF-IDF Retrieval vs Semantic Embeddings**: When running without an external LLM (`grounded_rag`), responses assemble exact curated document passages via TF-IDF cosine similarity rather than free-form conversational paraphrasing. Configuring `LLM_PROVIDER=gemini` (or `openai`/`ollama`) unlocks fluent constrained synthesis.
2. **Read-Only DB Queries**: The chatbot intentionally never mutates database rows (no auto-creation of pigs, treatments, or vaccinations through free-text chat) to protect audit integrity and validation rules.
3. **Rule/Keyword DB Intent Routing**: Live database queries currently map recognized operational intents (herd, pig code lookup, vaccinations, breeding/farrowing, health/quarantine, biosecurity, purchases) rather than executing arbitrary LLM-generated SQL, preventing SQL injection and unauthorized schema exposure.
