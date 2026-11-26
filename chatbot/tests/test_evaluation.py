from django.test import SimpleTestCase

from mlflow_eval.evaluate import every_case_passed


class EvaluationGateTests(SimpleTestCase):
    def test_run_fails_when_any_question_fails(self):
        self.assertFalse(every_case_passed([
            {"passed": True},
            {"passed": False},
        ]))

    def test_run_passes_only_when_every_question_passes(self):
        self.assertTrue(every_case_passed([
            {"passed": True},
            {"passed": True},
        ]))

    def test_empty_evaluation_is_not_a_pass(self):
        self.assertFalse(every_case_passed([]))
