import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
run_pipeline = importlib.import_module("run_pipeline")


def test_one_failing_step_does_not_stop_the_others_and_is_reported():
    ran = []

    def good():
        ran.append("good")

    def bad():
        raise RuntimeError("boom")

    failed = run_pipeline.run_steps([("first", good), ("broken", bad), ("last", good)])
    assert ran == ["good", "good"] and failed == ["broken"]


def test_daily_mode_ends_with_scores_and_snapshot():
    names = [n for n, _ in run_pipeline.DAILY]
    assert names[:2] == ["purge invalid prices", "daily prices"]
    assert names[-2:] == ["pillar scores", "company snapshot"]
    assert [n for n, _ in run_pipeline.FULL][:3] == ["companies", "fundamentals", "purge empty periods"]
