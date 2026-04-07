import tempfile
import unittest
from pathlib import Path

from storage import SurveyStorage


class TestSurveyStorage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "test.db"
        self.storage = SurveyStorage(str(self.db))

    def tearDown(self):
        self.tmp.cleanup()

    def test_create_and_get_survey(self):
        survey_id = self.storage.create_survey("Test", ["Q1", "Q2"])
        survey, questions = self.storage.get_survey(survey_id)
        self.assertEqual(survey["title"], "Test")
        self.assertEqual(len(questions), 2)

    def test_submit_and_aggregate(self):
        survey_id = self.storage.create_survey("Feedback", ["How?", "Why?"])
        _, questions = self.storage.get_survey(survey_id)

        answers = {int(q["id"]): "sample" for q in questions}
        self.storage.submit_answers(survey_id, answers)

        results = self.storage.aggregated_results(survey_id)
        self.assertEqual(len(results), 2)
        for row in results:
            self.assertEqual(row["answers_count"], 1)


if __name__ == "__main__":
    unittest.main()
