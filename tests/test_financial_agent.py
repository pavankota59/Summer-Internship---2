import unittest
from unittest.mock import patch
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agents.financial_data import run_financial_data_agent, format_financial_report

class TestFinancialDataAgent(unittest.TestCase):

    @patch('src.agents.financial_data.fetch_financial_data')
    def test_run_financial_data_agent_success(self, mock_fetch):
        mock_fetch.return_value = {
            "success": True,
            "company_details": {
                "symbol": "TCS.NS",
                "name": "Tata Consultancy Services",
                "sector": "Technology",
                "industry": "IT Services",
                "business_summary": "Global IT services company."
            },
            "ratios": {
                "market_cap": 14000000000000,
                "pe_ratio": 30.0,
                "pb_ratio": 12.0,
                "ev_ebitda": 20.0,
                "debt_to_equity": 8.0,
                "profit_margin": 0.19,
                "operating_margin": 0.24,
                "revenue_growth": 0.08,
                "ebitda_growth": 0.07
            },
            "price_summary": {
                "current_price": 3950.0,
                "fifty_two_week_high": 4000.0,
                "fifty_two_week_low": 3800.0,
                "one_year_return_pct": 12.5
            }
        }

        result = run_financial_data_agent("TCS.NS")
        self.assertTrue(result["success"])
        self.assertIn("Tata Consultancy Services", result["markdown"])
        self.assertIn("3,950.00", result["markdown"])

    @patch('src.agents.financial_data.fetch_financial_data')
    def test_run_financial_data_agent_error(self, mock_fetch):
        mock_fetch.return_value = {
            "success": False,
            "error": "Symbol not found"
        }

        result = run_financial_data_agent("INVALID")
        self.assertFalse(result["success"])
        self.assertIn("Symbol not found", result["markdown"])

if __name__ == '__main__':
    unittest.main()
