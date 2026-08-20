import unittest
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agents.critic import run_critic

class TestCriticAgent(unittest.TestCase):

    def setUp(self):
        self.raw_inputs = {
            "financial_data": {
                "ticker": "TCS.NS",
                "raw_data": {
                    "company_details": {"symbol": "TCS.NS", "name": "Tata Consultancy Services"}
                }
            }
        }

    def test_run_critic_pass(self):
        valid_draft = """
        # Research Memo: TCS.NS
        ## 1. Executive Summary
        TCS.NS shows strong health.
        ## 2. Financial Health
        Price: 3950.0.
        ## 3. Competitive Positioning
        Positioning against rivals [Source: Livemint, 2026-07-01].
        ## 4. 7-Day News & Market Sentiment
        No material events.
        ## 5. Key Investment Risks & Recommendation
        Risks include FX exposure. BUY recommendation.
        """
        result = run_critic(valid_draft, self.raw_inputs)
        self.assertEqual(result["status"], "APPROVED")
        self.assertEqual(len(result["issues"]), 0)

    def test_run_critic_missing_section(self):
        incomplete_draft = """
        # Research Memo: TCS.NS
        ## 1. Executive Summary
        TCS.NS summary here.
        [Source: Financial Digest]
        """
        result = run_critic(incomplete_draft, self.raw_inputs)
        self.assertEqual(result["status"], "REVISE")
        self.assertTrue(any("Missing mandatory section" in issue for issue in result["issues"]))

    def test_run_critic_missing_citation(self):
        no_citation_draft = """
        # Research Memo: TCS.NS
        ## 1. Executive Summary
        Overview text.
        ## 2. Financial Health
        Numbers text.
        ## 3. Competitive Positioning
        No sources listed anywhere here.
        ## 4. 7-Day News & Market Sentiment
        News overview.
        ## 5. Key Investment Risks & Recommendation
        Risk assessment.
        """
        result = run_critic(no_citation_draft, self.raw_inputs)
        self.assertEqual(result["status"], "REVISE")
        self.assertTrue(any("Missing explicit source citations" in issue for issue in result["issues"]))

if __name__ == '__main__':
    unittest.main()
