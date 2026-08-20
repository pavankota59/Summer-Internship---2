import unittest
from unittest.mock import patch
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agents.news_agent import run_news_agent, evaluate_relevance_and_sentiment

class TestNewsAgent(unittest.TestCase):

    def test_evaluate_relevance_and_sentiment(self):
        rel, sent = evaluate_relevance_and_sentiment("TCS bags $1.5 billion deal", "Expansion into UK market")
        self.assertEqual(rel, "High")
        self.assertEqual(sent, "Positive")

        rel_cautious, sent_cautious = evaluate_relevance_and_sentiment("Quarterly margin drop headwinds", "Hiring slows down")
        self.assertEqual(sent_cautious, "Cautious")

    @patch('src.agents.news_agent.fetch_recent_news')
    def test_run_news_agent_success(self, mock_fetch):
        mock_fetch.return_value = [
            {
                "source": "Reuters",
                "title": "TCS bags mega $1.5 billion deal in UK insurance sector",
                "description": "Secures long term contract.",
                "url": "https://reuters.com/tcs-deal",
                "published_at": "2026-07-02T14:15:00Z"
            }
        ]

        result = run_news_agent("TCS.NS")
        self.assertTrue(result["success"])
        self.assertEqual(len(result["items"]), 1)
        self.assertIn("Reuters", result["digest"])
        self.assertEqual(result["items"][0]["relevance"], "High")

if __name__ == '__main__':
    unittest.main()
