# AlphaAgents — Multi-Agent Equity Research Analyst

> **Automating institutional-grade investment research with a structured multi-agent LangGraph workflow.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python)](https://python.org)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2-green)](https://github.com/langchain-ai/langgraph)
[![Streamlit](https://img.shields.io/badge/Streamlit-Live%20App-red?logo=streamlit)](https://alphaagents.streamlit.app/)
[![Tests](https://img.shields.io/badge/Tests-21%20Passed-brightgreen)](tests/)
[![License](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

---

## Overview

**AlphaAgents** is a production-grade multi-agent system that automates end-to-end equity research. It orchestrates six specialized AI agents via a **LangGraph state machine** to fetch live financial data, perform web intelligence gathering, parse news sentiment, and synthesize professionally structured investment memos — complete with citations, critic verification, and a live Streamlit dashboard.

Institutional equity research typically takes analysts 4–8 hours per stock. AlphaAgents completes the same workflow in **under 5 seconds**.

---

## Live Demo

**Live App:** https://alphaagents.streamlit.app/

Or run it locally:

```bash
# Launch the Streamlit dashboard
streamlit run app.py
```

Open **http://localhost:8501**, sign in, pick a company, click **Analyze** — and get a full investment memo.

---

## Architecture

```mermaid
graph TD
    User([User Query / Ticker]) --> Orchestrator[Orchestrator Agent]
    Orchestrator --> |Resolve ticker & plan| State[Graph State]

    State --> FinancialAgent[Financial Data Agent]
    State --> ResearcherAgent[Web Researcher Agent]
    State --> NewsAgent[News Agent]

    FinancialAgent --> |Live fundamentals & ratios| JoinState[Merge Outputs]
    ResearcherAgent --> |Web search & citations| JoinState
    NewsAgent --> |Recent news & sentiment| JoinState

    JoinState --> WriterAgent[Writer Agent]
    WriterAgent --> |Generate draft memo| CriticAgent[Critic Agent]

    CriticAgent --> |REVISE: missing sections/citations| WriterAgent
    CriticAgent --> |APPROVED| Output([Published Investment Memo])
```

### Agent Responsibilities

| Agent | Role |
|---|---|
| **Orchestrator** | Parses user query, resolves stock ticker, structures the research plan |
| **Financial Data Agent** | Pulls live price, P/E, P/B, EV/EBITDA, margins, growth via `yfinance` |
| **Web Researcher Agent** | Searches competitor positioning and market dynamics via `Tavily` |
| **News Agent** | Fetches and scores last 7 days of headlines via `NewsAPI` |
| **Writer Agent** | Synthesizes all inputs into a structured, citation-backed investment memo |
| **Critic Agent** | Verifies sections completeness, citation presence, metric alignment — requests revision if needed |

---

## Tech Stack

| Component | Choice | Rationale |
|---|---|---|
| **Agent Orchestration** | LangGraph | Explicit graph state control, native feedback loops, parallel node execution |
| **LLM** | Google Gemini | High-context reasoning, reliable structured JSON output |
| **Financial Data** | yfinance | Zero-cost, comprehensive fundamentals — price, ratios, income statement |
| **Web Search** | Tavily Search API | LLM-optimized search with clean source snippets |
| **News** | NewsAPI | Recent headlines from business publishers with sentiment scoring |
| **UI** | Streamlit | Interactive data-rich dashboard in pure Python |
| **Testing** | pytest | 21 unit + integration tests across all agents and tools |

---

## Quickstart

### Prerequisites
- Python 3.10+
- API keys for: `GOOGLE_API_KEY`, `TAVILY_API_KEY`, `NEWS_API_KEY` (optional — graceful mock fallback built-in)

### Install

```bash
git clone https://github.com/pavankota59/Summer-Internship---2.git alphaagents
cd alphaagents

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### Configure

Create a `.env` file in the project root:

```env
GOOGLE_API_KEY=your_gemini_key_here
TAVILY_API_KEY=your_tavily_key_here
NEWS_API_KEY=your_newsapi_key_here
```

> All keys are optional — the system falls back to curated mock data automatically.

### Run the Dashboard

```bash
streamlit run app.py
```

### Run the CLI Workflow

```bash
python scratch/run_flow.py --query "Analyze Reliance Industries"
python scratch/run_flow.py --query "Analyze TCS"
python scratch/run_flow.py --query "Analyze Infosys"
```

### Run Tests

```bash
python -m pytest tests/ -v
# Expected: 21 passed
```

---

## Project Structure

```
alphaagents/
├── app.py                        # Streamlit dashboard
├── requirements.txt
├── .env                          # API keys (not committed)
│
├── src/
│   ├── graph.py                  # LangGraph state machine definition
│   ├── agents/
│   │   ├── orchestrator.py       # Query parsing & ticker resolution
│   │   ├── financial_data.py     # yfinance data fetching & formatting
│   │   ├── web_researcher.py     # Tavily web search & citation builder
│   │   ├── news_agent.py         # NewsAPI ingestion & sentiment scoring
│   │   ├── writer.py             # Memo synthesis from agent outputs
│   │   └── critic.py             # Structural verification & feedback loop
│   └── tools/
│       ├── yfinance_tool.py      # yfinance wrapper
│       ├── tavily_tool.py        # Tavily search wrapper (with mock fallback)
│       └── newsapi_tool.py       # NewsAPI wrapper (with mock fallback)
│
├── tests/                        # 21 pytest unit & integration tests
├── scratch/                      # CLI runner scripts
└── docs/                         # ADRs & technical documentation
    ├── adr/
    │   ├── adr_001.md            # LangGraph architecture decision
    │   ├── adr_002.md            # Critic review loop strategy
    │   └── adr_003.md            # Multi-layered API fallback strategy
    ├── data.md                   # Data sources documentation
    ├── thinking_artifact.md      # Deep technical design rationale
    └── test_report.md            # QA & test coverage report
```

---

## Sample Output

Running `python scratch/run_flow.py --query "Analyze TCS"` produces:

```
Resolved Ticker      : TCS.NS
Financial Data Status: Live (yfinance)
Web Research Items   : 3 results
News Digest Status   : Live (NewsAPI)
Critic Verdict       : APPROVED
Total Runtime        : ~3.2s

--- GENERATED INVESTMENT MEMO ---
# Institutional Equity Research Memo: Tata Consultancy Services (TCS.NS)
Sector: Technology | Industry: Information Technology Services
...
```

---

## Data Sources

- **yfinance** — Daily pricing, balance sheet, income statement, valuation multiples
- **Tavily Search API** — Current competitor intelligence and market positioning
- **NewsAPI** — Recent headlines from ET, Bloomberg, Reuters, and others

See [`docs/data.md`](docs/data.md) for full schema and field documentation.

---

## Design Decisions

- [**ADR-001**: LangGraph for Orchestration](docs/adr/adr_001.md)
- [**ADR-002**: Critic Review & Feedback Loop Strategy](docs/adr/adr_002.md)
- [**ADR-003**: Multi-Layered API Fallback Strategy](docs/adr/adr_003.md)
- [**Technical Deep Dive**](docs/thinking_artifact.md)
- [**Test & QA Report**](docs/test_report.md)

---

## Known Limitations

- **Data Latency**: `yfinance` data may be delayed by 15 minutes relative to live market feeds
- **NewsAPI Free Tier**: 100 req/day limit — handled gracefully via mock fallback
- **Critic Heuristics**: Rule-based critic checks section presence and citation format; LLM-based fact verification is a planned enhancement

---

## Roadmap

- [ ] **Debate Node** — Introduce Bull vs. Bear agent debate before final memo synthesis
- [ ] **PDF Export** — Automated export to professional PDF via ReportLab
- [ ] **Portfolio Mode** — Analyze a basket of tickers and generate comparative reports
- [ ] **LLM Critic** — Replace rule-based critic with Gemini-powered semantic verification

---

## License

Distributed under the MIT License. See [`LICENSE`](LICENSE) for details.
