from app.matching import score_job
from app.models import Job, Profile


def make_profile(**overrides):
    defaults = dict(
        name="Test User",
        email="test@example.com",
        keywords="python, data analysis",
        skills="sql, tableau",
        locations="Washington, DC",
        series_codes="2210",
        min_grade=9,
        max_grade=12,
        remote_ok=False,
    )
    defaults.update(overrides)
    return Profile(**defaults)


def make_job(**overrides):
    defaults = dict(
        usajobs_id="abc123",
        title="Data Analyst",
        summary="Use python and sql to analyze program data.",
        qualifications_summary="Experience with tableau preferred.",
        locations="Washington, DC",
        series="2210",
        grade_low="09",
        grade_high="11",
    )
    defaults.update(overrides)
    return Job(**defaults)


def test_strong_match_scores_high():
    profile = make_profile()
    job = make_job()
    score, reasons = score_job(profile, job)
    assert score >= 70
    assert "python" in reasons


def test_no_overlap_scores_low():
    profile = make_profile(keywords="nursing", skills="patient care", locations="Denver, CO", series_codes="0610")
    job = make_job()
    score, _ = score_job(profile, job)
    assert score < 40


def test_remote_ok_matches_remote_job():
    profile = make_profile(locations="", remote_ok=True)
    job = make_job(locations="Remote / Nationwide")
    score, reasons = score_job(profile, job)
    assert "remote" in reasons.lower()


def test_open_preferences_get_partial_credit_not_full():
    profile = make_profile(keywords="", skills="", locations="", series_codes="", min_grade=None, max_grade=None)
    job = make_job()
    score, reasons = score_job(profile, job)
    # location(10) + series(5) + grade(10) = 25, keywords contribute 0
    assert score == 25.0


def test_score_is_bounded():
    profile = make_profile(keywords="python", skills="python", locations="", series_codes="", min_grade=None, max_grade=None)
    job = make_job(summary="python python python")
    score, _ = score_job(profile, job)
    assert 0 <= score <= 100
