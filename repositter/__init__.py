"""RepoSitter: a GitHub issue/PR triage agent built on OpenMinion 0.1.

The installable core is deterministic and offline:

    from repositter import classify_issue
    classify_issue("Crash on save", "Traceback when saving a draft")

The full agent pipeline lives in repositter.triage and needs the
optional agent extra.
"""

from .core import CATEGORIES, classify_issue, classify_items

__all__ = ["CATEGORIES", "classify_issue", "classify_items", "__version__"]
__version__ = "0.2.0"
