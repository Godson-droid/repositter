"""Labelled benchmark: accuracy, latency, tokens and cost.

Ground truth is the maintainer label already on a closed issue. Labels are
stripped before classification, so the classifier sees only title and body.
A keyword baseline runs beside the model so the model lift is visible, not
assumed. Cost is computed from returned token usage and explicit per million
rates supplied by the caller; free tier runs report tokens and a modelled
paid equivalent, never a claimed invoice.
"""
from __future__ import annotations
import json, math, re, statistics, time, urllib.error, urllib.request
from dataclasses import dataclass, field
from .portal import _content_of, _extract_json_object, _validate_report
from .relay import attach_credential
from .schemas import TriageReport

LABEL_TO_CATEGORY={"bug":"bug","type: bug":"bug","enhancement":"feature","feature":"feature","type: enhancement":"feature","improvement":"feature","documentation":"docs","docs":"docs","type: docs":"docs","question":"question","*question":"question"}
LABEL_TO_CATEGORY_V5={**LABEL_TO_CATEGORY,"bug v2":"bug","bug v1":"bug","feature request":"feature","issue type: bug report":"bug","issue type: documentation":"docs","category: documentation":"docs","issue type: enhancement":"feature","issue type: feature request":"feature","issue type: question":"question","00 - bug":"bug","01 - enhancement":"feature","04 - documentation":"docs","33 - question":"question","usage question":"question","new feature":"feature"}
LABEL_QUERIES_V5=[("bug","bug"),("bug V2","bug"),("00 - Bug","bug"),("Issue Type: Bug Report","bug"),("enhancement","feature"),("feature","feature"),("feature request","feature"),("01 - Enhancement","feature"),("Issue Type: Enhancement","feature"),("New Feature","feature"),("documentation","docs"),("docs","docs"),("04 - Documentation","docs"),("Issue Type: Documentation","docs"),("question","question"),("33 - Question","question"),("Usage Question","question"),("Issue Type: Question","question")]
LABEL_TO_CATEGORY_V6={**LABEL_TO_CATEGORY_V5,"type: question":"question","kind/question":"question","triage/question":"question","area/question":"question","support question":"question","type: support":"question","type: bug report":"bug","type: feature request":"feature","kind/enhancement":"feature","type: documentation":"docs","type: documentation request":"docs","kind/documentation":"docs"}
LABEL_QUERIES_V6=[("bug","bug"),("bug V2","bug"),("00 - Bug","bug"),("Issue Type: Bug Report","bug"),("Type: Bug Report","bug"),("type: bug","bug"),("enhancement","feature"),("feature","feature"),("feature request","feature"),("01 - Enhancement","feature"),("Issue Type: Enhancement","feature"),("Type: Feature Request","feature"),("New Feature","feature"),("documentation","docs"),("docs","docs"),("04 - Documentation","docs"),("Issue Type: Documentation","docs"),("type: documentation","docs"),("question","question"),("33 - Question","question"),("Usage Question","question"),("Issue Type: Question","question"),("Type: Question","question"),("type: question","question")]
LABEL_QUERIES=[("bug","bug"),("type: bug","bug"),("enhancement","feature"),("type: enhancement","feature"),("improvement","feature"),("documentation","docs"),("docs","docs"),("type: docs","docs"),("question","question")]
CATEGORIES=["bug","feature","docs","question"]
INSTRUCTIONS="""Classify the GitHub issue. Reply with one JSON object only, keys: item_number, item_kind, title, category (bug|feature|question|docs|other), priority (critical|high|medium|low), summary, suggested_labels, suggested_next_action. bug=broken behaviour, feature=new capability, question=asking how, docs=documentation problem."""
CALIBRATED_INSTRUCTIONS="""Classify the GitHub issue by maintainer intent: what change would close it, not by symptom words alone. Reply with one JSON object only, keys: item_number, item_kind, title, category (bug|feature|question|docs|other), priority (critical|high|medium|low), summary, suggested_labels, suggested_next_action.
Rubric, apply in this order:
1 docs: the primary remedy is documentation, an example, a guide, clarification of supported behaviour, or endorsing or linking a resource. Choose docs even when the issue describes confusing, incompatible or surprising behaviour, if explaining or documenting it is the requested fix.
2 feature: the issue requests a new or changed capability, support for a platform or integration, a performance optimisation, or a behaviour change. Choose feature even when phrased as a question or as a current limitation, unless existing promised behaviour is demonstrably broken.
3 bug: existing promised behaviour is reproducibly wrong, crashes, regresses or violates its specification, and a code fix is the remedy.
4 question: the reporter only seeks an explanation and requests no code, capability or documentation change.
A title beginning Docs or Documentation is strong docs evidence. Words such as error, fails or incompatible do not by themselves make a bug. Words such as how, why or can I do not by themselves make a question."""
ADJUDICATION_INSTRUCTIONS="""You are adjudicating one GitHub issue category. Two independent first pass votes disagree. Re-read the issue and apply this maintainer intent rubric: docs when documentation, examples, clarification or endorsement is the primary remedy, even for confusing or incompatible behaviour; feature when a new or changed capability, support, optimisation or behaviour change is requested, even if phrased as a question or limitation; bug only when existing promised behaviour is reproducibly wrong and code is the remedy; question only when no change is requested. Symptom words and question phrasing are weak evidence. Reply with one JSON object only, keys: item_number, item_kind, title, category (bug|feature|question|docs|other), priority (critical|high|medium|low), summary, suggested_labels, suggested_next_action."""
# V2 capability remedy rubric, preregistered in
# docs/BENCHMARK_V2_PREREGISTRATION.md before the v2 run. V1 constants
# above stay frozen so the v1 proof remains reproducible.
CALIBRATED_V2_INSTRUCTIONS="""Classify the GitHub issue by remedy: what change would close it. Reply with one JSON object only, keys: item_number, item_kind, title, category (bug|feature|question|docs|other), priority (critical|high|medium|low), summary, suggested_labels, suggested_next_action.
Decision tree, apply in this order:
1 bug: existing promised behaviour is reproducibly wrong against its specification, and restoring the promised behaviour closes it. Documentation itself being wrong, missing or contradictory is not a bug.
2 feature: closing requires a new or changed capability, option, configuration, platform or integration support, API surface, default, deprecation, replacement or performance work. Choose feature even when the title begins Docs or Documentation, and even when phrased as a question or a current limitation: a Docs title shows where the reporter filed it, not what remedy closes it. If a code, config or behaviour change is needed, it is not docs.
3 docs: the remedy is text only. Correct, clarify or add documentation, an example or a guide, endorse or link a resource, or explain supported behaviour. No code or behaviour change is requested.
4 question: the reporter only seeks an explanation and requests no change of any kind.
Words such as error, fails or incompatible do not by themselves make a bug. Words such as how, why or can I do not by themselves make a question."""
ADJUDICATION_V3_INSTRUCTIONS="""You are adjudicating one GitHub issue category on the docs feature boundary. Re-read the issue and weigh two axes. Remedy axis: bug only when existing promised behaviour is reproducibly wrong against its specification and restoring it closes the issue, documentation being wrong is not a bug; feature when closing requires a new or changed capability, option, configuration, support, API surface, default, deprecation or performance work, even under a Docs title; docs when the remedy is text alone; question only when no change is requested. Taxonomy axis: maintainers also use enhancement and improvement labels for improving an existing surface, including a documentation, example or configuration surface, when the closing change updates that surface beyond correcting inaccurate text. Choose feature when the issue asks to improve or extend an existing surface, capability or example set; choose docs when correcting, clarifying or explaining existing text is the whole remedy. A Docs title is filing location, not remedy and not taxonomy. Symptom words and question phrasing are weak evidence. Reply with one JSON object only, keys: item_number, item_kind, title, category (bug|feature|question|docs|other), priority (critical|high|medium|low), summary, suggested_labels, suggested_next_action."""
ADJUDICATION_V2_INSTRUCTIONS="""You are adjudicating one GitHub issue category. First pass votes disagree or sit on the docs feature boundary. Re-read the issue and apply the capability remedy tree: bug only when existing promised behaviour is reproducibly wrong against its specification and restoring it closes the issue, documentation being wrong is not a bug; feature when closing requires a new or changed capability, option, configuration, support, API surface, default, deprecation or performance work, even under a Docs title or question phrasing; docs only when the remedy is text alone, documentation, example, guide, clarification or endorsement with no code or behaviour change; question only when no change is requested. A Docs title is filing location, not remedy. Reply with one JSON object only, keys: item_number, item_kind, title, category (bug|feature|question|docs|other), priority (critical|high|medium|low), summary, suggested_labels, suggested_next_action."""

# V5 docs/question intent rubric, preregistered in
# docs/BENCHMARK_V5_PREREGISTRATION.md before any v5 fetch or scoring.
CALIBRATED_V5_INSTRUCTIONS="""Classify the GitHub issue by maintainer intent and remedy: what would close it. Reply with one JSON object only, keys: item_number, item_kind, title, category (bug|feature|question|docs|other), priority (critical|high|medium|low), summary, suggested_labels, suggested_next_action.
Decision tree, apply in this order:
1 question: the reporter seeks an explanation, usage help, support confirmation or an expected behaviour judgement, and requests no change. Choose question even when a symptom, error, limitation or surprising behaviour is described, and even when the title states the symptom, if the body asks how, why, whether something is supported or intended, or whether they are missing something. A question mark is evidence, not a requirement.
2 docs: the remedy is text only. Correct, clarify or add documentation, an example, a guide or a tutorial, endorse or link a resource, or document supported behaviour. Choose docs even when capability words appear, if no code or behaviour change is requested.
3 feature: closing requires a new or changed capability, option, configuration, platform or integration support, API surface, default, deprecation, replacement or performance work, and that change is requested. An explicit change request beats question phrasing.
4 bug: existing promised behaviour is asserted reproducibly wrong against its specification, and restoring the promised behaviour closes it. Documentation itself being wrong is not a bug. A symptom described while asking whether it is intended is question, not bug.
Words such as error, fails or incompatible do not by themselves make a bug. Capability words do not by themselves make a feature when the remedy is text."""
ADJUDICATION_V5_INSTRUCTIONS="""You are adjudicating one GitHub issue category where deterministic intent signals conflict with a first model vote. Maintainer taxonomy: question when the reporter seeks explanation, usage help, support confirmation or expected behaviour judgement and requests no change, even if a symptom or limitation is described; docs when the remedy is documentation, example, guide, tutorial or clarification text, even if capability words appear; feature only when a capability, option, support, API or behaviour change is explicitly requested; bug only when promised behaviour is asserted reproducibly wrong and a code fix is the remedy. Decide from the issue itself; neither vote is ground truth. Reply with one JSON object only, keys: item_number, item_kind, title, category (bug|feature|question|docs|other), priority (critical|high|medium|low), summary, suggested_labels, suggested_next_action."""
# V6 symptom stated maintainer question, preregistered in
# docs/BENCHMARK_V6_PREREGISTRATION.md before any v6 fetch or scoring.
ADJUDICATION_V6_INSTRUCTIONS="""You are adjudicating one GitHub issue category where a symptom is stated but maintainer question semantics may apply. Maintainers label an issue question when a symptom is stated but no promised behaviour violation is asserted against a specification, no decisive reproduction settles it, or the reporter seeks a judgement on intended behaviour, compatibility, installation, support or usage, even if the title reads like a bug report and even if a limitation is described. Bug only when promised behaviour is asserted reproducibly wrong and a code fix is the remedy. Feature only when a capability, option, support, API or behaviour change is explicitly requested; a does not support symptom alone is not a request. Docs only when the remedy is documentation, example, guide or clarification text. Decide from the issue itself; neither vote is ground truth. Reply with one JSON object only, keys: item_number, item_kind, title, category (bug|feature|question|docs|other), priority (critical|high|medium|low), summary, suggested_labels, suggested_next_action."""
_SYMPTOM_TITLE=[r"\bfail(?:s|ed|ing|ure)?\b",r"\berror\b",r"\bdoes not\b",r"\bdoesn't\b",r"\bnot working\b",r"\bincompatible\b",r"\bwrong\b",r"\bunexpected\b",r"\bcrash(?:es|ed)?\b",r"^\s*\[?bug\]?\b",r"\bcan(?:not|'t)\b",r"\bunable\b",r"\bmissing\b",r"\bignored\b",r"\bno effect\b",r"\bthrows?\b",r"\bbroken\b",r"\bregression\b",r"\bnot applied\b",r"\bnot support(?:ed)?\b",r"\bdoes not support\b"]
_UNCERTAINTY=[r"\bexpected\b",r"\bintended\b",r"\bshould\b",r"\bwhy\b",r"\bhow\b",r"\bis this\b",r"\bnot sure\b",r"\bmaybe\b",r"\bseems?\b",r"\bappears?\b",r"\bhelp\b",r"\bworkaround\b",r"\bam i\b",r"\?",r"\binstall(?:ing|ation)?\b",r"\bcompatib(?:le|ility)\b",r"\bsupported\b",r"\bany (?:way|idea)\b"]
def symptom_stated(item):
    title=item["title"].lower()
    if re.match(r"^\s*(how|why|what|when|where|is|are|can|could|does|do|should)\b",title) or title.rstrip().endswith("?"):
        return False
    return any(re.search(p,title) for p in _SYMPTOM_TITLE) and not change_requested(item)
def uncertainty_score(item):
    title=item["title"].lower(); body=item.get("body_excerpt","").lower()
    return sum(2*len(re.findall(p,title))+len(re.findall(p,body)) for p in _UNCERTAINTY)
def symptom_gate(item,base_category):
    """V6 selective adjudication gate, preregistered."""
    if base_category in ("bug","feature","docs") and symptom_stated(item) and uncertainty_score(item)>=2:
        return "symptom_question"
    return intent_gate(item,base_category)
@dataclass
class ClassifyOutcome:
    report: TriageReport
    seconds: float
    prompt_tokens: int=0
    completion_tokens: int=0
    model: str=""
    attempts: list=field(default_factory=list)

_PROVIDER_ROUTES={
 "groq":("https://api.groq.com/openai/v1/chat/completions","custom.groq",["api.groq.com"],"GROQ_API_KEY","openai/gpt-oss-120b"),
 "gemini":("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions","custom.gemini",["generativelanguage.googleapis.com"],"GEMINI_API_KEY","gemini-3.6-flash"),
 "openrouter":("https://openrouter.ai/api/v1/chat/completions","custom.openrouter",["openrouter.ai"],"OPENROUTER_API_KEY","cohere/north-mini-code:free"),
}
class GroqClassifier:
    """Direct OpenAI compatible classify route; env key for judges, surrogate locally.

    Name kept for compatibility. Provider defaults to Groq; Gemini and
    OpenRouter routes exist because free tier caps are a real benchmark
    constraint and the proof must name the route actually used.
    """
    def __init__(self, model=None, opener=None, instructions=INSTRUCTIONS, provider="groq", max_attempts=3, max_tokens=768, retry_wait=20, timeout=120):
        route=_PROVIDER_ROUTES[provider]
        self.provider=provider; self.url,self.credential,self.hosts,self.env_key,default_model=route
        self.model=model or default_model; self.opener=opener or urllib.request.urlopen; self.instructions=instructions; self.max_attempts=max_attempts; self.max_tokens=max_tokens; self.retry_wait=retry_wait; self.timeout=timeout
    def classify(self, *, item, repo_slug, context=""):
        prompt=f"{self.instructions}\n{context}\nRepo {repo_slug}\nNumber {item['number']}\nTitle {item['title']}\nBody:\n{item.get('body_excerpt','')[:1200]}"
        body=json.dumps({"model":self.model,"messages":[{"role":"user","content":prompt}],"max_tokens":self.max_tokens,"temperature":0,"response_format":{"type":"json_object"}}).encode()
        started=time.time()
        for attempt in range(self.max_attempts):
            req=urllib.request.Request(self.url,data=body,method="POST",headers={"Content-Type":"application/json","User-Agent":"RepoSitter benchmark"})
            attach_credential(req,self.credential,self.hosts,self.env_key)
            try:
                with self.opener(req,timeout=self.timeout) as resp:
                    payload=json.loads(resp.read().decode())
                break
            except urllib.error.HTTPError as exc:
                if exc.code not in (429,500,502,503) or attempt==self.max_attempts-1: raise
                time.sleep(self.retry_wait*(attempt+1))
            except (urllib.error.URLError,ConnectionError):
                if attempt==self.max_attempts-1: raise
                time.sleep(min(15,self.retry_wait)*(attempt+1))
        # Malformed gateway shapes are a stated ValueError the
        # fallback chain can record, never a KeyError crash.
        content,_finish=_content_of(payload if isinstance(payload,dict) else {})
        parsed=_extract_json_object(content) if content else None
        if parsed is None: raise ValueError("no JSON in model reply")
        usage=payload.get("usage") if isinstance(payload,dict) else None
        usage=usage if isinstance(usage,dict) else {}
        def _tokens(value):
            try: return max(0,int(float(value)))
            except (TypeError,ValueError): return 0
        return ClassifyOutcome(report=_validate_report(parsed,item),seconds=round(time.time()-started,3),prompt_tokens=_tokens(usage.get("prompt_tokens")),completion_tokens=_tokens(usage.get("completion_tokens")),model=self.model,attempts=[{"status":200,"completion_id":payload.get("id")}])

_KEYWORDS={"bug":["crash","error","fails","broken","regression","exception","wrong","bug","not working"],"feature":["add support","feature request","please add","enhancement","would be nice","allow"],"docs":["documentation","readme","docs","example","typo","guide"],"question":["how do","how to","is it possible","question","why does","can i"]}
_SIGNAL_PATTERNS={
 "docs":[r"^\s*docs?\b",r"\bdocumentation\b",r"\breadme\b",r"\bdocument(?:ed|ing)?\b",r"\bexample\b",r"\bguide\b",r"\bclarif(?:y|ication)\b",r"\bendorse\b"],
 "feature":[r"\bfeature request\b",r"\bplease add\b",r"\badd support\b",r"\bsupport for\b",r"\benhancement\b",r"\bwould be nice\b",r"\bperformance\b",r"\boptimi[sz]e\b",r"\bconsider adding\b",r"\bproposal\b"],
 "bug":[r"\bcrash(?:es|ed)?\b",r"\bregression\b",r"\btraceback\b",r"\bexception\b",r"\bnot working\b",r"\bbroken\b"],
 "question":[r"^\s*how (?:do|to|can)\b",r"\bis it possible\b",r"\bcan i\b",r"\bwhy does\b"],
}
_SIGNAL_PATTERNS_V2={
 **_SIGNAL_PATTERNS,
 "feature":_SIGNAL_PATTERNS["feature"]+[
  r"\ballow(?:s|ing)?\b",r"\benable(?:s|d)?\b",r"\boption\b",
  r"\bexpose\b",r"\bintroduce\b",r"\bimplement\b",r"\bability to\b",
  r"\bopt[ -](?:in|out)\b",r"\bconfigur(?:e|able|ation) option\b",
  r"\bmake it possible\b",r"\bdeprecat\w*\b",r"\badd (?:a|an|the)\b"],
}
_SIGNAL_PATTERNS_V5={
 "docs":[r"^\s*docs?\b",r"\bdocumentation\b",r"\breadme\b",r"\bdocument(?:ed|ing|ation)?\b",r"\bexample\b",r"\bguide\b",r"\btutorial\b",r"\bclarif(?:y|ication)\b",r"\bendorse\b",r"\bdocs? (?:say|page|site)\b"],
 "feature":_SIGNAL_PATTERNS_V2["feature"],
 "bug":_SIGNAL_PATTERNS["bug"],
 "question":[r"^\s*(?:how|why|what|when|where|is|are|can|could|does|do|should)\b",r"\?\s*$",r"\bhow (?:do|to|can)\b",r"\bis it possible\b",r"\bcan i\b",r"\bwhy (?:does|is|do)\b",r"\bis\b[^.]{0,60}\bsupported\b",r"\bam i missing\b",r"\bexpected behaviou?r\b",r"\bis this (?:intended|expected|normal)\b",r"\bany (?:way|idea|help)\b",r"\bwhat is the (?:right|correct|recommended) way\b"],
}
_CHANGE_REQUEST=[r"\bfeature request\b",r"\bplease add\b",r"\badd support\b",r"\bimplement\b",r"\benhancement\b",r"\brequest(?:ing)? (?:a|an|the)? ?(?:feature|option|support)\b"]
def change_requested(item):
    text=(item["title"]+" "+item.get("body_excerpt","")).lower()
    return any(re.search(p,text) for p in _CHANGE_REQUEST)
def intent_gate(item,base_category,scores=None):
    """V5 selective adjudication gate; strong intent conflict only."""
    scores=scores or signal_scores(item,"v5")
    if scores.get("question",0)>=3 and base_category!="question" and not change_requested(item):
        return "question_intent"
    if scores.get("docs",0)>=3 and base_category in ("feature","bug") and scores.get("feature",0)<=scores.get("docs",0):
        return "docs_remedy"
    return None

def signal_scores(item,version="v1"):
    """Deterministic maintainer intent signals; title evidence weighs double.

    Versioned so v1 benchmark signals stay reproducible after v2.
    """
    patterns=_SIGNAL_PATTERNS_V5 if version=="v5" else _SIGNAL_PATTERNS_V2 if version in ("v2","v3") else _SIGNAL_PATTERNS
    title=item["title"].lower(); body=item.get("body_excerpt","").lower()
    return {c:sum(2*len(re.findall(p,title))+len(re.findall(p,body)) for p in pats)
            for c,pats in patterns.items()}
def signal_category(item,version="v1"):
    scores=signal_scores(item,version); best=max(scores,key=scores.get)
    return best if scores[best] else "bug"
def heuristic_category(item):
    text=(item["title"]+" "+item.get("body_excerpt","")).lower()
    scores={c:sum(text.count(k) for k in words) for c,words in _KEYWORDS.items()}
    best=max(scores,key=scores.get)
    return best if scores[best] else "bug"

def secondary_category(item,primary):
    """Boundary second label for the held proposal, never a score claim.

    Docs titled enhancement issues are primary docs by remedy and
    secondary feature by maintainer taxonomy; capability issues with
    documentation signals are the reverse. Recording both axes lets a
    maintainer approve both labels instead of forcing one taxonomy.
    """
    scores=signal_scores(item,"v2")
    if primary=="docs" and scores["feature"]>0: return "feature"
    if primary=="feature" and scores["docs"]>0: return "docs"
    if primary=="docs" and item["title"].lower().startswith(("docs","documentation")):
        return "feature"
    v5=signal_scores(item,"v5")
    if primary in ("bug","feature") and v5["question"]>=3 and not change_requested(item):
        return "question"
    if primary=="question" and v5["docs"]>=3: return "docs"
    if primary in ("feature","bug") and v5["docs"]>=3: return "docs"
    return None

class CalibratedEnsembleClassifier:
    """Calibrated model vote plus deterministic signals.

    Agreement is accepted. Any disagreement, and any low signal margin
    feature or docs vote against a bug or question model vote, goes to a
    second model adjudication with the rubric. Every vote is recorded in
    attempts so the proof shows the ensemble path, not just the answer.
    """
    def __init__(self, primary=None, adjudicator=None, provider="groq", model=None, rubric="v2", max_tokens=None, timeout=None, max_attempts=None):
        self.provider=provider; self.rubric=rubric
        primary_instructions=CALIBRATED_V5_INSTRUCTIONS if rubric in ("v5","v6") else CALIBRATED_V2_INSTRUCTIONS if rubric in ("v2","v3") else CALIBRATED_INSTRUCTIONS
        adjudication_instructions=ADJUDICATION_V6_INSTRUCTIONS if rubric=="v6" else ADJUDICATION_V5_INSTRUCTIONS if rubric=="v5" else ADJUDICATION_V3_INSTRUCTIONS if rubric=="v3" else ADJUDICATION_V2_INSTRUCTIONS if rubric=="v2" else ADJUDICATION_INSTRUCTIONS
        latency_bound=rubric in ("v3","v5","v6")
        self.primary=primary or GroqClassifier(instructions=primary_instructions,provider=provider,model=model,max_tokens=max_tokens or (384 if rubric in ("v5","v6") else 768),max_attempts=max_attempts or (2 if rubric in ("v5","v6") else 3),retry_wait=5 if rubric in ("v5","v6") else 8 if rubric=="v3" else 20,timeout=timeout or (45 if rubric in ("v5","v6") else 60 if rubric=="v3" else 120))
        self.adjudicator=adjudicator or GroqClassifier(instructions=adjudication_instructions,provider=provider,model=model,max_tokens=max_tokens or (384 if latency_bound else 768),max_attempts=max_attempts or (2 if rubric in ("v5","v6") else 3),retry_wait=5 if rubric in ("v5","v6") else 8 if rubric=="v3" else 20,timeout=timeout or (45 if rubric in ("v5","v6") else 60 if rubric=="v3" else 120))
        self.model=getattr(self.primary,"model","ensemble")
    def classify(self, *, item, repo_slug):
        started=time.time()
        first=self.primary.classify(item=item,repo_slug=repo_slug)
        scores=signal_scores(item,"v5" if self.rubric=="v6" else self.rubric); signal=signal_category(item,"v5" if self.rubric=="v6" else self.rubric)
        votes={"calibrated_model":first.report.category,"signal":signal,"signal_scores":scores,"rubric":self.rubric,"secondary_category":secondary_category(item,first.report.category)}
        needs_adjudication=signal!=first.report.category and max(scores.values())>0
        if self.rubric in ("v5","v6"):
            gate=symptom_gate(item,first.report.category) if self.rubric=="v6" else intent_gate(item,first.report.category,scores)
            needs_adjudication=bool(gate)
            if gate: votes["boundary"]=gate
            votes["base_category"]=first.report.category
        if self.rubric=="v2" and not needs_adjudication:
            # Docs feature boundary: a docs vote with feature signals
            # close behind is adjudicated, not accepted silently. This
            # trigger was fixed in the v2 preregistration.
            if (first.report.category=="docs" and scores["feature"]>0
                    and scores["feature"]>=scores["docs"]-2):
                needs_adjudication=True; votes["boundary"]="docs_feature"
        if self.rubric=="v3" and not needs_adjudication:
            # V3 boundary both directions, fixed in the v3
            # preregistration: a docs or feature primary vote with any
            # signal for the other boundary category is adjudicated
            # with enhancement semantics, never accepted silently.
            pair={"docs":"feature","feature":"docs"}
            if (first.report.category in pair
                    and scores[pair[first.report.category]]>0):
                needs_adjudication=True; votes["boundary"]="docs_feature_v3"
        if not needs_adjudication:
            first.seconds=round(time.time()-started,3)
            first.attempts=[{"stage":"ensemble","votes":votes,"adjudicated":False}]+first.attempts
            return first
        context=(f"First pass votes disagree: calibrated model={first.report.category}, "
                 f"deterministic signals={signal}, signal scores={scores}. "
                 "Decide from the issue itself; neither vote is ground truth.")
        second=self.adjudicator.classify(item=item,repo_slug=repo_slug,context=context)
        return ClassifyOutcome(
            report=second.report,seconds=round(time.time()-started,3),
            prompt_tokens=first.prompt_tokens+second.prompt_tokens,
            completion_tokens=first.completion_tokens+second.completion_tokens,
            model=self.model,
            attempts=[{"stage":"ensemble","votes":votes,"adjudicated":True,
                       "adjudicator_category":second.report.category}]
                     +first.attempts+second.attempts)

def percentile(values,p):
    if not values: return 0.0
    s=sorted(values); idx=min(len(s)-1,max(0,math.ceil(p/100*len(s))-1)); return round(s[idx],3)

def metrics(rows):
    n=len(rows); correct=sum(r["predicted"]==r["truth"] for r in rows)
    per={}
    for c in CATEGORIES:
        tp=sum(r["predicted"]==c and r["truth"]==c for r in rows)
        fp=sum(r["predicted"]==c and r["truth"]!=c for r in rows)
        fn=sum(r["predicted"]!=c and r["truth"]==c for r in rows)
        per[c]={"support":tp+fn,"precision":round(tp/(tp+fp),4) if tp+fp else None,"recall":round(tp/(tp+fn),4) if tp+fn else None}
    lat=[r["seconds"] for r in rows]
    return {"n":n,"accuracy":round(correct/n,4) if n else 0,"correct":correct,"per_category":per,
      "latency_seconds":{"mean":round(statistics.mean(lat),3) if lat else 0,"p50":percentile(lat,50),"p95":percentile(lat,95),"max":round(max(lat),3) if lat else 0},
      "prompt_tokens":sum(r.get("prompt_tokens",0) for r in rows),"completion_tokens":sum(r.get("completion_tokens",0) for r in rows)}

def modelled_cost(rows,input_per_million,output_per_million):
    cost=sum(r.get("prompt_tokens",0) for r in rows)/1e6*input_per_million+sum(r.get("completion_tokens",0) for r in rows)/1e6*output_per_million
    return {"input_usd_per_million":input_per_million,"output_usd_per_million":output_per_million,"total_usd":round(cost,6),"per_issue_usd":round(cost/len(rows),6) if rows else 0,"per_1000_issues_usd":round(cost/len(rows)*1000,4) if rows else 0,"note":"Modelled from returned token usage at caller supplied rates. Free tier runs are not invoiced at this amount."}
