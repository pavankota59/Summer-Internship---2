import unittest
from unittest.mock import patch
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agents.web_researcher import run_web_researcher

class TestWebResearcherAgent(unittest.TestCase):

    @patch('src.agents.web_researcher.search_web')
    def test_run_web_researcher_success(self, mock_search):
        mock_search.return_value = [
            {
                "title": "TCS Market Leadership",
                "url": "https://www.financialexpress.com/tcs-market",
                "content": "TCS leads Indian IT exporters with high operating margins.",
                "published_date": "2026-07-01"
            }
        ]

        result = run_web_researcher("Competitors of TCS", ticker="TCS.NS")
        self.assertTrue(result["success"])
        self.assertIn("financialexpress.com", result["summary"])
        self.assertEqual(len(result["citations"]), 1)
        self.assertGreater(result["word_count"], 10)

    @patch('src.agents.web_researcher.search_web')
    def test_run_web_researcher_empty(self, mock_search):
        mock_search.return_value = []

        result = run_web_researcher("Unknown query")
        self.assertFalse(result["success"])
        self.assertEqual(len(result["citations"]), 0)

if __name__ == '__main__':
    unittest.main()
