from app import rules


def types(text):
    return {f.type for f in rules.scan(text)}


def test_clearance_and_government():
    t = types("Candidates must hold an active TS/SCI security clearance to support DoD programs.")
    assert {"clearance", "government"} <= t


def test_hybrid_search_is_not_hybrid_work():
    assert "hybrid" not in types("Build hybrid search and hybrid retrieval pipelines. Fully remote, US.")


def test_hybrid_work():
    assert "hybrid" in types("This is a hybrid role, 3 days a week in the office in Austin.")


def test_onsite():
    assert "onsite" in types("This position is on-site in Seattle, WA.")


def test_non_us():
    assert "non_us" in types("We are hiring India-based engineers for this team.")


def test_closed():
    assert rules.looks_closed("Sorry, this job is no longer accepting applications.")
    assert not rules.looks_closed("Apply now! We review applications weekly.")
