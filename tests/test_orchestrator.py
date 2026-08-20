import unittest
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agents.orchestrator import resolve_ticker, run_orchestrator

class TestOrchestratorAgent(unittest.TestCase):

    def test_resolve_ticker_known_company(self):
        self.assertEqual(resolve_ticker("Analyze Reliance Industries"), "RELIANCE.NS")
        self.assertEqual(resolve_ticker("Report on TCS quarterly performance"), "TCS.NS")
        self.assertEqual(resolve_ticker("Infosys growth metrics"), "INFY.NS")

    def test_resolve_ticker_explicit_symbol(self):
        self.assertEqual(resolve_ticker("Check AAPL.US stock"), "AAPL.US")
        self.assertEqual(resolve_ticker("Look up INFY.NS"), "INFY.NS")

    def test_resolve_ticker_fallback(self):
        # Unrecognized ticker defaults safely to TCS.NS with log warning
        self.assertEqual(resolve_ticker("Unknown Conglomerate XYZ"), "TCS.NS")

    def test_run_orchestrator_structure(self):
        query = "Detailed research on Reliance"
        plan = run_orchestrator(query)
        self.assertEqual(plan["ticker"], "RELIANCE.NS")
        self.assertEqual(plan["query"], query)
        self.assertEqual(len(plan["sub_questions"]), 4)

if __name__ == '__main__':
    unittest.main()
