"""Scores how well a cached Job fits a Profile.

The score is a transparent, explainable 0-100 blend of keyword overlap,
location fit, occupational series fit, and grade-range fit. No ML/black
box -- the "match_reasons" string is meant to be read by the user so they
can trust (or override) the auto-queue decision.
"""
from __future__ import annotations

import re

from app.models import Job, Profile

_WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9+#.]*")


def _tokenize(text: str) -> set[str]:
    return {w.lower() for w in _WORD_RE.findall(text or "")}


def score_job(profile: Profile, job: Job) -> tuple[float, str]:
    reasons: list[str] = []
    score = 0.0

    # --- Keyword / skill overlap against title + summary + qualifications (60 pts) ---
    haystack = _tokenize(
        " ".join([job.title, job.summary, job.qualifications_summary, job.series])
    )
    terms = [t.lower() for t in (profile.keyword_list() + profile.skill_list())]
    terms = [t for t in terms if t]
    if terms:
        matched_terms = sorted({t for t in terms if any(t in h or h in t for h in haystack)})
        overlap_ratio = len(matched_terms) / len(set(terms))
        keyword_points = round(overlap_ratio * 60, 1)
        score += keyword_points
        if matched_terms:
            reasons.append(f"matched keywords: {', '.join(matched_terms)} (+{keyword_points})")
        else:
            reasons.append("no keyword/skill overlap (+0)")
    else:
        reasons.append("no keywords configured on profile (+0/60)")

    # --- Location fit (20 pts) ---
    profile_locations = [loc.lower() for loc in profile.location_list()]
    job_locations = [loc.lower() for loc in (job.locations or "").split(",") if loc.strip()]
    if profile.remote_ok and any("remote" in loc or "nationwide" in loc for loc in job_locations):
        score += 20
        reasons.append("remote/nationwide position matches remote_ok (+20)")
    elif profile_locations and any(
        pl in jl or jl in pl for pl in profile_locations for jl in job_locations
    ):
        score += 20
        reasons.append("location matches profile preference (+20)")
    elif not profile_locations:
        score += 10
        reasons.append("no location preference set, treated as open (+10/20)")
    else:
        reasons.append("location does not match preference (+0/20)")

    # --- Occupational series fit (10 pts) ---
    profile_series = set(profile.series_list())
    if profile_series and job.series and job.series in profile_series:
        score += 10
        reasons.append(f"occupational series {job.series} matches preference (+10)")
    elif not profile_series:
        score += 5
        reasons.append("no series preference set, treated as open (+5/10)")
    else:
        reasons.append("occupational series does not match preference (+0/10)")

    # --- Grade range fit (10 pts) ---
    def _grade_num(value: str) -> int | None:
        digits = re.sub(r"\D", "", value or "")
        return int(digits) if digits else None

    job_low = _grade_num(job.grade_low)
    job_high = _grade_num(job.grade_high) or job_low
    if profile.min_grade is None and profile.max_grade is None:
        score += 10
        reasons.append("no grade preference set, treated as open (+10)")
    elif job_low is not None and job_high is not None:
        p_low = profile.min_grade if profile.min_grade is not None else job_low
        p_high = profile.max_grade if profile.max_grade is not None else job_high
        overlaps = job_low <= p_high and job_high >= p_low
        if overlaps:
            score += 10
            reasons.append(f"grade range {job.grade_low}-{job.grade_high} overlaps preference (+10)")
        else:
            reasons.append(f"grade range {job.grade_low}-{job.grade_high} outside preference (+0/10)")
    else:
        reasons.append("job grade unknown, skipped (+0/10)")

    score = max(0.0, min(100.0, round(score, 1)))
    return score, "; ".join(reasons)
