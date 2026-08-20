import unittest
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agents.writer import run_writer

class TestWriterAgent(unittest.TestCase):

    def test_run_writer_synthesis(self):
        sample_inputs = {
            "financial_data": {
                "ticker": "TCS.NS",
                "raw_data": {
                    "company_details": {
                        "symbol": "TCS.NS",
                        "name": "Tata Consultancy Services",
                        "sector": "Technology",
                        "industry": "IT Services",
                        "business_summary": "Leading IT exporter."
                    },
                    "ratios": {
                        "market_cap": 14000000000000,
                        "pe_ratio": 30.5
                    },
                    "price_summary": {
                        "current_price": 3950.0
                    }
                }
            },
            "web_research": [
                {
                    "summary": "TCS maintains market share against Infosys. [Source: Livemint, 2026-07-01]"
                }
            ],
            "news_data": {
                "digest": "### Recent News\n- **TCS bags $1.5B deal** [Source: Reuters, 2026-07-02]"
            }
        }

        result = run_writer(sample_inputs)
        self.assertIn("draft", result)
        draft = result["draft"]

        self.assertIn("Tata Consultancy Services", draft)
        self.assertIn("TCS.NS", draft)
        self.assertIn("1. Executive Summary", draft)
        self.assertIn("2. Financial Health", draft)
        self.assertIn("3. Competitive Positioning", draft)
        self.assertIn("4. 7-Day News", draft)
        self.assertIn("5. Key Investment Risks", draft)
        self.assertGreater(result["word_count"], 150)

if __name__ == '__main__':
    unittest.main()
