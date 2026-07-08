import os
import sys
import unittest
import tempfile
import sqlite3
from datetime import datetime

# Ensure workspace root is in path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.schema import DatabaseClient, SQLITE_DB_PATH
from src.scoring import calculate_priority_score

class TestScoringEngine(unittest.TestCase):
    def setUp(self):
        # We will initialize a local SQLite db for testing
        self.db = DatabaseClient(use_local_db=True)
        self.db.initialize_database()
        
        # Insert mock block demographic data
        self.mock_blocks = [
            {
                "block_name": "Sevapuri",
                "population": 200000,
                "density": 760,
                "deprivation_water": 0.70,
                "deprivation_health": 0.60,
                "deprivation_education": 0.50,
                "deprivation_roads": 0.40,
                "deprivation_sanitation": 0.65
            },
            {
                "block_name": "Kashi Vidyapeeth",
                "population": 400000,
                "density": 2450,
                "deprivation_water": 0.35,
                "deprivation_health": 0.25,
                "deprivation_education": 0.20,
                "deprivation_roads": 0.45,
                "deprivation_sanitation": 0.30
            }
        ]
        self.db.insert_block_demographics(self.mock_blocks)
        
        # Insert mock MPLADS history
        self.mock_projects = [
            {
                "project_id": "TEST-001",
                "block_name": "Kashi Vidyapeeth",
                "category": "water",
                "description": "Borewell installation",
                "sanctioned_amount_inr": 1000000,
                "sanction_year": 2025,
                "status": "Completed"
            }
        ]
        self.db.insert_mplads_history(self.mock_projects)

    def test_priority_scoring_calculation(self):
        # Test Case 1: Water issue in Sevapuri (High deprivation = 0.7, no recent funding)
        issue_sevapuri = {
            "issue_id": "ISSUE-SEV-WATER",
            "block_name": "Sevapuri",
            "category": "water",
            "representative_title": "Water Leakage",
            "description_summary": "Pipes broken",
            "citizen_count": 5,
            "max_urgency": "High",
            "status": "Open"
        }
        
        scored_sevapuri = calculate_priority_score(issue_sevapuri, self.db)
        
        # Check priority score is calculated and is a float
        self.assertIn("priority_score", scored_sevapuri)
        self.assertIsInstance(scored_sevapuri["priority_score"], float)
        self.assertTrue(0.0 <= scored_sevapuri["priority_score"] <= 100.0)
        
        # Check justification exists
        self.assertIn("justification", scored_sevapuri)
        self.assertTrue(len(scored_sevapuri["justification"]) > 0)
        
        # Test Case 2: Water issue in Kashi Vidyapeeth (Low deprivation = 0.35, recent water funding in 2025)
        issue_kv = {
            "issue_id": "ISSUE-KV-WATER",
            "block_name": "Kashi Vidyapeeth",
            "category": "water",
            "representative_title": "Dirty Water",
            "description_summary": "Water is muddy",
            "citizen_count": 5,
            "max_urgency": "High",
            "status": "Open"
        }
        
        scored_kv = calculate_priority_score(issue_kv, self.db)
        
        # The score for Sevapuri water should be higher than Kashi Vidyapeeth water
        # because Sevapuri has higher deprivation (0.7 vs 0.35) and has NOT had recent MPLADS funding
        # (KV had a water project sanctioned in 2025, triggering a funding penalty).
        self.assertGreater(scored_sevapuri["priority_score"], scored_kv["priority_score"])

    def test_tunable_weights(self):
        issue = {
            "issue_id": "ISSUE-TEST",
            "block_name": "Sevapuri",
            "category": "water",
            "representative_title": "Water Leakage",
            "description_summary": "Pipes broken",
            "citizen_count": 1,
            "max_urgency": "Low",
            "status": "Open"
        }
        
        # Config 1: High weight on deprivation, zero on demand
        weights_deprivation_heavy = {
            "weight_demand": 0.0,
            "weight_deprivation": 1.0,
            "weight_density": 0.0,
            "weight_investment": 0.0
        }
        
        # Config 2: High weight on demand, zero on deprivation
        weights_demand_heavy = {
            "weight_demand": 1.0,
            "weight_deprivation": 0.0,
            "weight_density": 0.0,
            "weight_investment": 0.0
        }
        
        res_dep = calculate_priority_score(issue, self.db, weights=weights_deprivation_heavy)
        res_dem = calculate_priority_score(issue, self.db, weights=weights_demand_heavy)
        
        # For 1 report, demand score is min(100, 30*ln(2)+10) ~= 30.7 points
        # Deprivation score is 0.70 * 100 = 70.0 points
        # Therefore, deprivation heavy score should be around 70.0, and demand heavy should be around 30.7
        self.assertAlmostEqual(res_dep["priority_score"], 70.0, places=1)
        self.assertAlmostEqual(res_dem["priority_score"], 30.8, places=1)

if __name__ == "__main__":
    unittest.main()
