import logging
import time
from typing import TypedDict, List, Dict, Any, Annotated
from langgraph.graph import StateGraph, END


def _merge_dicts(left: Dict[str, float] | None, right: Dict[str, float] | None) -> Dict[str, float]:
    merged = dict(left or {})
    merged.update(right or {})
    return merged

# Import agent nodes
from src.agents.orchestrator import run_orchestrator
from src.agents.financial_data import run_financial_data_agent
from src.agents.web_researcher import run_web_researcher
from src.agents.news_agent import run_news_agent
from src.agents.bull_bear import run_bull_agent, run_bear_agent, run_synthesis_agent
from src.agents.writer import run_writer
from src.agents.critic import run_critic

logger = logging.getLogger(__name__)


# Define state structure
class AgentState(TypedDict, total=False):
    query: str
    ticker: str
    resolution_method: str
    news_lookback_days: int
    report_depth: str
    risk_tone: str
    ai_model: str
    financial_data: Dict[str, Any]
    web_research: List[Dict[str, Any]]
    news_data: Dict[str, Any]
    bull_case: Dict[str, Any]
    bear_case: Dict[str, Any]
    synthesis: Dict[str, Any]
    draft: str
    llm_status: Dict[str, str]
    critic_feedback: List[str]
    critic_verdict: str  # APPROVED or REVISE
    critic_history: List[Dict[str, Any]]
    node_timings: Annotated[Dict[str, float], _merge_dicts]
    loop_count: int
    published: bool


def orchestrator_node(state: AgentState) -> Dict[str, Any]:
    t0 = time.time()
    logger.info("Executing Orchestrator Node...")
    plan = run_orchestrator(state["query"])
    return {
        "ticker": plan["ticker"],
        "resolution_method": plan.get("resolution_method", "dictionary"),
        "node_timings": {"orchestrator": round(time.time() - t0, 2)},
    }


def financial_data_node(state: AgentState) -> Dict[str, Any]:
    t0 = time.time()
    logger.info("Executing Financial Data Agent Node...")
    result = run_financial_data_agent(state["ticker"])
    return {"financial_data": result, "node_timings": {"financial_data_agent": round(time.time() - t0, 2)}}


def web_research_node(state: AgentState) -> Dict[str, Any]:
    t0 = time.time()
    logger.info("Executing Web Researcher Agent Node...")
    result = run_web_researcher(
        question=f"Perform market position analysis for {state['ticker']}",
        ticker=state["ticker"],
    )
    return {"web_research": [result], "node_timings": {"web_research_agent": round(time.time() - t0, 2)}}


def news_node(state: AgentState) -> Dict[str, Any]:
    t0 = time.time()
    days = int(state.get("news_lookback_days") or 7)
    logger.info(f"Executing News Agent Node ({days}-day lookback)...")
    result = run_news_agent(state["ticker"], days=days)
    return {"news_data": result, "node_timings": {"news_agent": round(time.time() - t0, 2)}}


def bull_bear_synthesis_node(state: AgentState) -> Dict[str, Any]:
    t0 = time.time()
    logger.info("Executing Bull, Bear & Synthesis Agents...")
    inputs = {
        "financial_data": state.get("financial_data"),
        "web_research": state.get("web_research"),
        "news_data": state.get("news_data"),
        "ai_model": state.get("ai_model", "gemini-2.5-flash"),
        "risk_tone": state.get("risk_tone", "Balanced"),
    }
    bull_res = run_bull_agent(inputs)
    bear_res = run_bear_agent(inputs)
    synth_res = run_synthesis_agent(bull_res, bear_res, inputs)
    return {
        "bull_case": bull_res,
        "bear_case": bear_res,
        "synthesis": synth_res,
        "node_timings": {"bull_bear_synthesis": round(time.time() - t0, 2)},
    }


def writer_node(state: AgentState) -> Dict[str, Any]:
    t0 = time.time()
    logger.info("Executing Writer Agent Node...")
    inputs = {
        "financial_data": state.get("financial_data"),
        "web_research": state.get("web_research"),
        "news_data": state.get("news_data"),
        "bull_case": state.get("bull_case"),
        "bear_case": state.get("bear_case"),
        "synthesis": state.get("synthesis"),
        "critic_feedback": state.get("critic_feedback", []),
        "news_lookback_days": state.get("news_lookback_days", 7),
        "report_depth": state.get("report_depth", "Deep-Dive Memo"),
        "risk_tone": state.get("risk_tone", "Balanced"),
        "ai_model": state.get("ai_model", "gemini-2.5-flash"),
    }
    result = run_writer(inputs)
    return {
        "draft": result["draft"],
        "llm_status": {
            "mode": result.get("source_mode", "mock"),
            "reason": result.get("source_reason", ""),
        },
        "node_timings": {"writer": round(time.time() - t0, 2)},
    }


def critic_node(state: AgentState) -> Dict[str, Any]:
    t0 = time.time()
    logger.info("Executing Critic Agent Node...")
    inputs = {
        "financial_data": state.get("financial_data"),
        "web_research": state.get("web_research"),
        "news_data": state.get("news_data"),
    }
    result = run_critic(state.get("draft", ""), inputs)
    existing_feedback = state.get("critic_feedback") or []
    existing_history = state.get("critic_history") or []
    iteration = state.get("loop_count", 0) + 1
    history_entry = {
        "iteration": iteration,
        "status": result["status"],
        "feedback": result["feedback"],
        "issues": result.get("issues", []),
        "checks": result.get("checks", []),
    }
    return {
        "critic_verdict": result["status"],
        "critic_feedback": existing_feedback + [result["feedback"]],
        "critic_history": existing_history + [history_entry],
        "loop_count": iteration,
        "node_timings": {"critic": round(time.time() - t0, 2)},
    }


def critic_routing_logic(state: AgentState) -> str:
    if state.get("critic_verdict") == "APPROVED" or state.get("loop_count", 0) >= 2:
        return "approve"
    return "revise"


# Build State Graph
workflow = StateGraph(AgentState)

# Add Nodes
workflow.add_node("orchestrator", orchestrator_node)
workflow.add_node("financial_data_agent", financial_data_node)
workflow.add_node("web_research_agent", web_research_node)
workflow.add_node("news_agent", news_node)
workflow.add_node("bull_bear_synthesis", bull_bear_synthesis_node)
workflow.add_node("writer", writer_node)
workflow.add_node("critic", critic_node)

# Wire edges
workflow.set_entry_point("orchestrator")

workflow.add_edge("orchestrator", "financial_data_agent")
workflow.add_edge("orchestrator", "web_research_agent")
workflow.add_edge("orchestrator", "news_agent")

workflow.add_edge("financial_data_agent", "bull_bear_synthesis")
workflow.add_edge("web_research_agent", "bull_bear_synthesis")
workflow.add_edge("news_agent", "bull_bear_synthesis")

workflow.add_edge("bull_bear_synthesis", "writer")
workflow.add_edge("writer", "critic")

workflow.add_conditional_edges(
    "critic",
    critic_routing_logic,
    {
        "revise": "writer",
        "approve": END,
    },
)

app_graph = workflow.compile()
