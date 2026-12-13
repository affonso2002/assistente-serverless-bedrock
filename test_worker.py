"""Testes unitários das funções puras do worker (sem chamadas à AWS)."""

import unittest

from worker import (
    fallback_keywords,
    normalize_keywords,
    parse_json_object,
)


class WorkerHelpersTests(unittest.TestCase):
    def test_parse_json_object_with_surrounding_text(self):
        parsed = parse_json_object('Resultado: {"keywords": ["AWS", "Bedrock"]} fim')
        self.assertEqual(parsed, {"keywords": ["AWS", "Bedrock"]})

    def test_parse_json_object_returns_none_for_invalid_content(self):
        self.assertIsNone(parse_json_object("não há JSON nesta resposta"))

    def test_normalize_keywords_keeps_only_non_empty_strings(self):
        self.assertEqual(
            normalize_keywords(["  Step Functions ", "", 10, "Bedrock"], "pergunta"),
            ["Step Functions", "Bedrock"],
        )

    def test_normalize_keywords_uses_fallback_for_invalid_value(self):
        keywords = normalize_keywords(None, "Como funciona o Amazon Bedrock?")
        self.assertIn("amazon", keywords)
        self.assertIn("bedrock", keywords)

    def test_fallback_keywords_removes_common_stopwords_and_duplicates(self):
        keywords = fallback_keywords("Como usar AWS com AWS e Step Functions?")
        self.assertEqual(keywords, ["usar", "aws", "step", "functions"])


if __name__ == "__main__":
    unittest.main()
