# Automated Test & Quality Assurance Report

**Project**: AlphaAgents — Multi-Agent Equity Research Analyst  
**Date**: July 24, 2026  
**Test Framework**: `pytest 9.1.1` | `Python 3.10` / `3.11`  
**Overall Status**: **PASSED (21 / 21 Tests, 100% Pass Rate)**

---

## 1. Summary of Test Coverage

The test suite covers unit tests for external tools, isolated agent logic, and end-to-end LangGraph state machine integration:

| Test Module | Component Under Test | Test Count | Status | Description |
| :--- | :--- | :---: | :---: | :--- |
| `test_yfinance_tool.py` | `src/tools/yfinance_tool.py` | 2 | PASSED | Tests API fetch success, ratio extraction, and invalid ticker handling. |
| `test_tavily_tool.py` | `src/tools/tavily_tool.py` | 2 | PASSED | Tests web search execution and fallback mock dataset matching. |
| `test_newsapi_tool.py` | `src/tools/newsapi_tool.py` | 2 | PASSED | Tests 7-day query window news fetch and fallback behavior. |
| `test_orchestrator.py` | `src/agents/orchestrator.py` | 4 | PASSED | Tests ticker resolution (`RELIANCE.NS`, `TCS.NS`, `AAPL.US`), fallback to `TCS.NS`, and plan structuring. |
| `test_financial_agent.py` | `src/agents/financial_data.py` | 2 | PASSED | Tests report formatting, currency formatting (INR Cr vs USD B), and error states. |
| `test_web_researcher.py` | `src/agents/web_researcher.py` | 2 | PASSED | Tests competitive summary generation and citation tag formatting. |
| `test_news_agent.py` | `src/agents/news_agent.py` | 2 | PASSED | Tests relevance tagging (`High`, `Medium`, `Low`) and sentiment classification (`Positive`, `Cautious`). |
| `test_writer_agent.py` | `src/agents/writer.py` | 1 | PASSED | Tests multi-agent data synthesis into structured 5-section investment memo. |
| `test_critic_agent.py` | `src/agents/critic.py` | 3 | PASSED | Tests critic verification rules (pass case, missing section error, missing citation error). |
| `test_graph_integration.py` | `src/graph.py` | 1 | PASSED | Tests full state graph execution from input query to compiled state transition and `APPROVED` verdict. |

---

## 2. Execution Command & Output Log

### Command
```bash
.venv\Scripts\python.exe -m pytest tests/ -v
```

### Console Output Log
```text
============================= test session starts =============================
platform win32 -- Python 3.10.0, pytest-9.1.1, pluggy-1.6.0 -- C:\Users\pavan kumar kota\OneDrive\Desktop\Internship - 2\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\pavan kumar kota\OneDrive\Desktop\Internship - 2
plugins: anyio-4.14.1, langsmith-0.9.7
collecting ... collected 21 items

tests/test_critic_agent.py::TestCriticAgent::test_run_critic_missing_citation PASSED [  4%]
tests/test_critic_agent.py::TestCriticAgent::test_run_critic_missing_section PASSED [  9%]
tests/test_critic_agent.py::TestCriticAgent::test_run_critic_pass PASSED [ 14%]
tests/test_financial_agent.py::TestFinancialDataAgent::test_run_financial_data_agent_error PASSED [ 19%]
tests/test_financial_agent.py::TestFinancialDataAgent::test_run_financial_data_agent_success PASSED [ 23%]
tests/test_graph_integration.py::TestGraphIntegration::test_full_graph_execution PASSED [ 28%]
tests/test_news_agent.py::TestNewsAgent::test_evaluate_relevance_and_sentiment PASSED [ 33%]
tests/test_news_agent.py::TestNewsAgent::test_run_news_agent_success PASSED [ 38%]
tests/test_newsapi_tool.py::TestNewsApiTool::test_fetch_recent_news_fallback_when_no_key PASSED [ 42%]
tests/test_newsapi_tool.py::TestNewsApiTool::test_fetch_recent_news_success PASSED [ 47%]
tests/test_orchestrator.py::TestOrchestratorAgent::test_resolve_ticker_explicit_symbol PASSED [ 52%]
tests/test_orchestrator.py::TestOrchestratorAgent::test_resolve_ticker_fallback PASSED [ 57%]
tests/test_orchestrator.py::TestOrchestratorAgent::test_resolve_ticker_known_company PASSED [ 61%]
tests/test_orchestrator.py::TestOrchestratorAgent::test_run_orchestrator_structure PASSED [ 66%]
tests/test_tavily_tool.py::TestTavilyTool::test_search_web_api_success PASSED [ 71%]
tests/test_tavily_tool.py::TestTavilyTool::test_search_web_fallback_when_no_key PASSED [ 76%]
tests/test_web_researcher.py::TestWebResearcherAgent::test_run_web_researcher_empty PASSED [ 80%]
tests/test_web_researcher.py::TestWebResearcherAgent::test_run_web_researcher_success PASSED [ 85%]
tests/test_writer_agent.py::TestWriterAgent::test_run_writer_synthesis PASSED [ 90%]
tests/test_yfinance_tool.py::TestYFinanceTool::test_fetch_financial_data_invalid_ticker PASSED [ 95%]
tests/test_yfinance_tool.py::TestYFinanceTool::test_fetch_financial_data_success PASSED [100%]

============================= 21 passed in 2.74s ==============================
```

---

## 3. Key QA Verification Highlights

- **Edge Case Protection**: Invalid stock queries smoothly log warnings and fall back to `TCS.NS` without crashing.
- **Fact Verification**: Draft memos missing mandatory sections or inline citations are caught by `critic.py` and returned for revision.
- **Network Independence**: The test suite executes completely offline or without active API keys via mock fallback layers.
