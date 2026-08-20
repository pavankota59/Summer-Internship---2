# Architecting an Institutional-Grade Equity Research Multi-Agent System with LangGraph and Automated Critic Verification

**Author**: Pavan Kumar Kota  
**Project**: AlphaAgents (Problem Statement E1: Agentic Research Analyst)  
**Track**: LLM Systems & Applied GenAI  
**Date**: July 2026  

---

## Executive Summary

Financial equity research demands high accuracy, strict citation enforcement, multi-source synthesis, and factual verification. Traditional single-prompt LLM architectures frequently suffer from hallucinated valuation metrics, uncited competitive claims, and uncontrolled context drift. 

This paper presents **AlphaAgents**, an open-source, production-grade multi-agent architecture built using **LangGraph**, **yfinance**, **Tavily Search API**, and **NewsAPI**. By decomposing equity research into six specialized agent nodes—Orchestrator, Financial Data Agent, Web Researcher Agent, News Agent, Writer Agent, and Critic Agent—the system produces structured 5-section investment memos backed by factual verification and automated critique loops.

---

## 1. The Challenge of Automated Equity Research

Analyzing a public equity ticker requires synthesizing diverse datasets:
1. **Quantitative Fundamentals**: Balance sheet ratios, income statements, operating margins, P/E multiples, and 52-week price ranges.
2. **Qualitative Market Positioning**: Market share, product portfolio differentiators, and competitor dynamics.
3. **Real-time News Sentiment**: Recent operational announcements, tariff developments, macro headwinds, and corporate deals from the past 7 days.

When attempting this task with a monolithic LLM prompt, three major failure modes emerge:
- **Fact Drift & Hallucination**: The model invents plausible-sounding financial metrics (e.g., misstating P/E ratio or revenue growth).
- **Citation Failure**: Qualitative claims regarding market share lack verifiable web source references.
- **Unstructured Synthesis**: The model skips crucial risk assessments or valuation disclosures when processing large context windows.

---

## 2. Multi-Agent System Architecture

To overcome these challenges, **AlphaAgents** organizes agents as a directed state machine using **LangGraph**. The workflow enforces strict node responsibilities, isolated state transitions, and deterministic routing loops.

```
                   +-------------------+
                   |   User Request    |
                   +---------+---------+
                             |
                             v
                   +-------------------+
                   | Orchestrator Node |
                   +---------+---------+
                             |
        +--------------------+--------------------+
        |                    |                    |
        v                    v                    v
+---------------+    +---------------+    +---------------+
|   Financial   |    | Web Researcher|    |  News Agent   |
|  Data Agent   |    |     Agent     |    |     Node      |
+-------+-------+    +-------+-------+    +-------+-------+
        |                    |                    |
        +--------------------+--------------------+
                             |
                             v
                   +-------------------+
                   |   Writer Agent    |
                   +---------+---------+
                             |
                             v
                   +-------------------+
                   |   Critic Agent    |
                   +---------+---------+
                             |
                  [Pass / Fail Verification]
                             |
             +---------------+---------------+
             |                               |
      (Status = REVISE)             (Status = APPROVED)
             |                               |
             v                               v
    +-----------------+             +-------------------+
    | Return to Writer|             |  End / Published  |
    | (Max 2 Loops)   |             +-------------------+
    +-----------------+
```

### Node Responsibilities

1. **Orchestrator Node (`orchestrator.py`)**:
   - Parses the user's natural language input.
   - Resolves ticker symbols using a hybrid dictionary lookup and exchange-regex parser (`RELIANCE.NS`, `TCS.NS`, `INFY.NS`, `AAPL.US`).
   - Decomposes the research plan into 4 target sub-questions.

2. **Financial Data Agent Node (`financial_data.py`)**:
   - Interfaces with `yfinance` to fetch primary balance sheet, income statement, valuation ratios, and 1-year price performance.
   - Formats large numbers cleanly into INR Crores (`Cr`) for Indian equities or USD Billions (`B`) for US equities.

3. **Web Researcher Agent Node (`web_researcher.py`)**:
   - Queries `Tavily Search API` for competitor benchmarking and strategic positioning.
   - Extracts source domains and publication dates to attach explicit inline citations (e.g., `[Source: domain, date]`).

4. **News Agent Node (`news_agent.py`)**:
   - Calls `NewsAPI` for articles published in the last 7 days.
   - Evaluates relevance (`High`, `Medium`, `Low`) and sentiment (`Positive`, `Neutral`, `Cautious`) using keyword impact heuristics.

5. **Writer Agent Node (`writer.py`)**:
   - Merges worker agent outputs into a 5-section investment memo: Executive Summary, Financial Health, Competitive Positioning, News & Sentiment Digest, and Key Investment Risks & Recommendation.

6. **Critic Agent Node (`critic.py`)**:
   - Performs factual, structural, and citation validation on the draft before publication.

---

## 3. Automated Critic Verification Loop

The key innovation in AlphaAgents is the **Automated Critic Verification Loop**. Rather than assuming the Writer node produces a perfect draft on the first attempt, the Critic node independently evaluates the draft against three strict criteria:

1. **Structural Completeness**: Confirms all 5 mandatory sections exist.
2. **Citation Presence**: Verifies that qualitative statements contain source links or tags.
3. **Metric Alignment**: Ensures key numbers (ticker symbol, market cap, current price) match worker agent inputs.

### State Schema & Conditional Routing

The state transitions are defined in `src/graph.py` using LangGraph's `AgentState` schema:

```python
class AgentState(TypedDict):
    query: str
    ticker: str
    financial_data: Dict[str, Any]
    web_research: List[Dict[str, Any]]
    news_data: Dict[str, Any]
    draft: str
    critic_feedback: List[str]
    critic_verdict: str  # APPROVED or REVISE
    loop_count: int
    published: bool
```

The conditional router evaluates the Critic's output:

```python
def critic_routing_logic(state: AgentState) -> str:
    if state.get("critic_verdict") == "APPROVED" or state.get("loop_count", 0) >= 2:
        return "approve"
    return "revise"
```

If `critic_verdict` is `REVISE`, execution loops back to `writer_node`, which injects the feedback into context:

```python
if critic_feedback:
    revision_note = f"\n\n*Note on Revision Loop*: Incorporating feedback from Critic Agent review ({len(critic_feedback)} iteration(s)): {critic_feedback[-1]}"
```

---

## 4. Multi-Layer API Fallback Architecture

To guarantee zero downtime in local development and automated CI environments, all data ingestion tools implement a multi-layered fallback strategy:

| Data Layer | Primary Endpoint | Fallback Mechanism | Schema Output |
| :--- | :--- | :--- | :--- |
| **Financial Data** | `yfinance` API | Local ticker info cache | Standardized dict with `success` flag |
| **Web Research** | `Tavily Search API` | Pre-indexed company competitor dataset | Dict list with title, url, content, date |
| **News Ingestion** | `NewsAPI` endpoint | 7-day curated business headline mock | Article list with impact tags |

This design allows the entire test suite (`pytest tests/`) to run deterministically in under 4 seconds without requiring live network calls or environment keys.

---

## 5. Empirical Results & Verification

The system was evaluated across unit, agent, and integration test suites:

- **Total Test Cases**: 21 passed out of 21 tests.
- **Coverage**:
  - `test_yfinance_tool.py`: Successful fetch and invalid ticker handling.
  - `test_tavily_tool.py`: API execution and keyless mock fallback.
  - `test_newsapi_tool.py`: 7-day query window filtering.
  - `test_orchestrator.py`: Ticker parsing (`RELIANCE.NS`, `TCS.NS`, `AAPL.US`).
  - `test_financial_agent.py`: Report formatting and currency conversion.
  - `test_web_researcher.py`: Citation indexing and word count validation.
  - `test_news_agent.py`: Impact relevance and sentiment tagging.
  - `test_writer_agent.py`: Synthesis of multi-agent inputs.
  - `test_critic_agent.py`: Pass, missing section, and missing citation rules.
  - `test_graph_integration.py`: Full state machine execution from query to `APPROVED` verdict.

---

## 6. Lessons Learned & Production Engineering Insights

1. **State Isolation is Essential**: By restricting node mutations to explicit state keys, agents avoid accidental overwrites during parallel graph execution.
2. **Explicit Verification Outperforms Generic Prompting**: Having a dedicated Critic node with deterministic checks provides far stronger quality guarantees than asking a single LLM prompt to "be accurate and cite sources."
3. **Graceful Fallbacks Enable CI/CD**: Engineering fallback mock layers from Day 1 ensures CI test suites remain reliable and fast.

---

## 7. Conclusion & Next Steps

AlphaAgents demonstrates how a structured multi-agent state machine built with LangGraph can automate institutional equity research while maintaining high factual consistency. 

Future developments (Week 4 & beyond) will focus on:
- Deploying an interactive **Streamlit UI** with human-in-the-loop approval controls.
- Integrating a **Bull vs. Bear Debate Node** prior to final memo drafting.
- Automated PDF report generation with embedded charts.

---
*For code, documentation, and installation instructions, visit the repository: [AlphaAgents GitHub Repository](https://github.com/pavankota59/Summer-Internship---2)*
