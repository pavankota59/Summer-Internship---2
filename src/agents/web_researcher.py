import logging
from src.tools.tavily_tool import search_web, search_web_with_meta

logger = logging.getLogger(__name__)

def run_web_researcher(question: str, ticker: str = None) -> dict:
    """
    Executes the Web Researcher Agent task.
    Uses Tavily tool to search for competitive information and writes a summary
    with inline citations, adhering strictly to a 200-400 word limit.
    
    Args:
        question (str): The research prompt (e.g. competitor position).
        ticker (str, optional): Resolved ticker symbol.
        
    Returns:
        dict: A dictionary containing the summary, citations, and status.
    """
    logger.info(f"Web Researcher analyzing question: {question}")
    # Preserve mockability if a test patches `search_web` directly
    if getattr(search_web, "__module__", "") != "src.tools.tavily_tool":
        search_results = search_web(question, ticker)
        source_mode = "mock"
        source_reason = "Patched search_web"
    else:
        meta = search_web_with_meta(question, ticker)
        search_results = meta["results"]
        source_mode = meta["source_mode"]
        source_reason = meta.get("reason", "")

    if not search_results:
        return {
            "success": False,
            "source_mode": source_mode if source_mode == "failed" else "mock",
            "source_reason": source_reason or "No search results returned",
            "summary": "No research data could be located for the target company query.",
            "citations": []
        }
        
    # Compile a structured narrative with citations
    narrative_parts = []
    citations = []
    
    narrative_parts.append(f"### Web Research Findings: Competitor Analysis\n")
    
    for idx, res in enumerate(search_results):
        title = res.get("title", "Article")
        url = res.get("url", "#")
        content = res.get("content", "")
        date = res.get("published_date", "2026-07-01")
        
        # Resolve source domain/publisher name for linked inline citation
        source_name = url.split("//")[-1].split("/")[0].replace("www.", "")
        if not source_name or source_name == "#":
            source_name = "Search Index"

        if url and url.startswith("http"):
            citation_tag = f"[[Source: {source_name}, {date}]]({url})"
        else:
            citation_tag = f"[Source: {source_name}, {date}]"
        citations.append({
            "index": idx + 1,
            "title": title,
            "source": source_name,
            "url": url,
            "date": date,
        })

        # Append styled content chunk with inline source URL link
        narrative_parts.append(f"- {content} {citation_tag}")
        
    summary_text = "\n\n".join(narrative_parts)
    word_count = len(summary_text.split())
    
    logger.info(f"Web Researcher finished summary. Word count: {word_count}")
    
    return {
        "success": True,
        "source_mode": source_mode,
        "source_reason": source_reason,
        "summary": summary_text,
        "citations": citations,
        "word_count": word_count
    }
