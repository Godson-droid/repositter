"""V11 ensemble routing tests with fake classifiers, no network."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/"scripts"))
import benchmark_v11 as v11

class Fake:
    model="fake"
    def __init__(self,category=None,error=None):
        self.category=category; self.error=error
    def classify(self,item,repo_slug,context=""):
        if self.error: raise RuntimeError(self.error)
        class Report: pass
        class Outcome: pass
        outcome=Outcome(); outcome.report=Report()
        outcome.report.category=self.category
        outcome.seconds=0.01; outcome.prompt_tokens=3
        outcome.completion_tokens=2; outcome.model="fake"; outcome.attempts=[]
        return outcome

ENTRY={"repo":"example/example","url":"https://example.invalid/1",
  "truth":"question","maintainer_labels":["question"],
  "item":{"number":1,"kind":"issue","title":"How do I enable polling?",
    "body_excerpt":"The docs do not explain polling.","labels":[]}}

def run(gemini,groq,adjudicator):
    return v11.classify_entry(
      {"gemini":gemini,"groq":groq,"adjudicator":adjudicator},ENTRY)

def test_agreement_needs_no_adjudication():
    row=run(Fake("question"),Fake("question"),Fake(error="must not run"))
    assert row["ensemble_predicted"]=="question"
    assert row["route"]=="models_agree" and row["adjudication"] is None

def test_disagreement_adjudicates():
    row=run(Fake("docs"),Fake("question"),Fake("question"))
    assert row["ensemble_predicted"]=="question"
    assert row["route"]=="adjudicated"

def test_one_model_error_uses_other_and_records_error():
    row=run(Fake(error="429 capped"),Fake("question"),Fake(error="must not run"))
    assert row["ensemble_predicted"]=="question"
    assert row["route"]=="one_model_error"
    assert "429" in row["votes"]["gemini"]["error"]

def test_both_models_error_counts_as_error_not_fallback():
    row=run(Fake(error="down"),Fake(error="down"),Fake("question"))
    assert row["ensemble_predicted"]=="error"
    assert row["route"]=="both_models_error"
