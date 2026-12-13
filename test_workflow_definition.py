"""Verificações estruturais básicas da definição da máquina de estados."""

import json
import unittest
from pathlib import Path


WORKFLOW_PATH = Path(__file__).resolve().parents[1] / "statemachine" / "assistant.asl.json"


class WorkflowDefinitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))
        cls.states = cls.workflow["States"]

    def test_workflow_starts_with_parallel_analysis(self):
        self.assertEqual(self.workflow["StartAt"], "ParallelAnalysis")
        self.assertEqual(self.states["ParallelAnalysis"]["Type"], "Parallel")
        self.assertEqual(len(self.states["ParallelAnalysis"]["Branches"]), 2)

    def test_workflow_contains_conditional_retrieval_and_fallback(self):
        self.assertEqual(self.states["ShouldRetrieveKnowledge"]["Type"], "Choice")
        self.assertIn("Catch", self.states["RetrieveKnowledge"])
        self.assertEqual(self.states["SkipRetrieval"]["Type"], "Pass")

    def test_final_response_preserves_dynamic_retrieval_flag(self):
        response_parameters = self.states["BuildResponse"]["Parameters"]
        self.assertEqual(response_parameters["retrievedKnowledge.$"], "$.retrieval.used")
        self.assertTrue(self.states["BuildResponse"]["End"])


if __name__ == "__main__":
    unittest.main()
