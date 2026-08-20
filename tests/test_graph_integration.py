import unittest
from unittest.mock import patch
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.graph import app_graph

class TestGraphIntegration(unittest.TestCase):

    @patch('src.agents.financial_data.fetch_financial_data')
    @patch('src.agents.web_researcher.search_web')
    @patch('src.agents.news_agent.fetch_recent_news')
    def test_full_graph_execution(self, mock_news, mock_web, mock_fin):
        # Setup mocks
        mock_fin.return_value = {
            "success": True,
            "company_details": {
                "symbol": "RELIANCE.NS",
                "name": "Reliance Industries Limited",
                "sector": "Energy",
                "industry": "Oil & Gas / Retail / Telecom",
                "business_summary": "Largest Indian conglomerate."
            },
            "ratios": {
                "market_cap": 20000000000000,
                "pe_ratio": 25.0,
                "pb_ratio": 2.5,
                "ev_ebitda": 14.0,
                "debt_to_equity": 45.0,
                "profit_margin": 0.09,
                "operating_margin": 0.12,
                "revenue_growth": 0.11,
                "ebitda_growth": 0.10
            },
            "price_summary": {
                "current_price": 3100.0,
                "fifty_two_week_high": 3200.0,
                "fifty_two_week_low": 2700.0,
                "one_year_return_pct": 14.8
            }
        }

        mock_web.return_value = [
            {
                "title": "Reliance Competitors",
                "url": "https://www.financialexpress.com/reliance-competitors",
                "content": "Reliance competes with IOC and BPCL in energy.",
                "published_date": "2026-06-15"
            }
        ]

        mock_news.return_value = [
            {
                "source": "Economic Times",
                "title": "Reliance Industries green hydrogen expansion",
                "description": "Clean energy investments in Gujarat.",
                "url": "https://economictimes.indiatimes.com/reliance-green",
                "published_at": "2026-07-03T10:00:00Z"
            }
        ]

        # Execute compiled LangGraph workflow
        initial_state = {
            "query": "Comprehensive analysis of Reliance Industries",
            "ticker": "",
            "financial_data": {},
            "web_research": [],
            "news_data": {},
            "draft": "",
            "critic_feedback": [],
            "critic_verdict": "",
            "loop_count": 0,
            "published": False
        }

        final_state = app_graph.invoke(initial_state)

        # Assertions on state flow
        self.assertEqual(final_state["ticker"], "RELIANCE.NS")
        self.assertTrue(final_state["financial_data"]["success"])
        self.assertEqual(len(final_state["web_research"]), 1)
        self.assertTrue(final_state["news_data"]["success"])
        self.assertIn("Reliance Industries Limited", final_state["draft"])
        self.assertEqual(final_state["critic_verdict"], "APPROVED")
        self.assertGreaterEqual(final_state["loop_count"], 1)

if __name__ == '__main__':
    unittest.main()
