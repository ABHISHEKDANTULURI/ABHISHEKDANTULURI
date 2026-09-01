"""Generates application material drafts for a (Profile, Job) pair.

Two modes:
  - Template mode (default, no external dependency): fills a
    straightforward, honest template using the profile's own resume text
    and the skills/keywords that matched the job. Nothing is invented.
  - LLM mode (optional): if ANTHROPIC_API_KEY is set, asks Claude to tailor
    the summary/cover letter using only the facts in the profile's resume
    text -- the prompt explicitly forbids fabricating experience, since a
    federal job application is a legal document.

Either way, output is a *draft for the user to review and paste into the
USAJOBS resume builder / application questionnaire themselves* -- this
module never submits anything.
"""
from __future__ import annotations

from app.config import settings
from app.matching import _tokenize
from app.models import Job, Profile

_SYSTEM_PROMPT = (
    "You help a job seeker tailor federal (USAJOBS) application materials. "
    "You may ONLY reorganize, rephrase, and emphasize facts already present "
    "in the candidate's resume text. Never invent employers, dates, degrees, "
    "clearances, or accomplishments. Federal applications carry legal "
    "certifications, so fabrication is a serious problem. If the resume "
    "lacks a qualification the job wants, say so plainly instead of making "
    "something up."
)


def _matched_keywords(profile: Profile, job: Job) -> list[str]:
    haystack = _tokenize(" ".join([job.title, job.summary, job.qualifications_summary]))
    terms = [t.lower() for t in (profile.keyword_list() + profile.skill_list()) if t]
    return sorted({t for t in terms if any(t in h or h in t for h in haystack)})


def _template_resume_summary(profile: Profile, job: Job, matched: list[str]) -> str:
    lines = [
        f"Tailored summary for: {job.title} ({job.agency or job.department})",
        "",
    ]
    if matched:
        lines.append("Relevant skills to highlight for this posting: " + ", ".join(matched) + ".")
    else:
        lines.append(
            "No direct keyword overlap was detected between your profile and this "
            "posting's listed qualifications -- review the vacancy announcement "
            "closely before applying."
        )
    lines.append("")
    lines.append("Your master resume text (paste/adapt into the USAJOBS resume builder):")
    lines.append("---")
    lines.append(profile.resume_text.strip() or "(no resume text on file -- add one to your profile)")
    return "\n".join(lines)


def _template_cover_letter(profile: Profile, job: Job, matched: list[str]) -> str:
    highlight = f" particularly my experience with {', '.join(matched)}" if matched else ""
    return (
        f"Dear Hiring Manager,\n\n"
        f"I am writing to express my interest in the {job.title} position "
        f"with {job.agency or job.department}. Based on the vacancy "
        f"announcement, I believe my background aligns well with this "
        f"role{highlight}.\n\n"
        f"{profile.resume_text.strip()[:600]}\n\n"
        f"I would welcome the opportunity to discuss how my experience can "
        f"contribute to your team. Thank you for your consideration.\n\n"
        f"Sincerely,\n{profile.name}"
    )


def _generate_with_anthropic(profile: Profile, job: Job, matched: list[str]) -> tuple[str, str] | None:
    if not settings.anthropic_api_key:
        return None
    try:
        import anthropic
    except ImportError:
        return None

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    user_prompt = (
        f"Candidate resume text:\n{profile.resume_text}\n\n"
        f"Job title: {job.title}\nAgency: {job.agency or job.department}\n"
        f"Qualification summary: {job.qualifications_summary}\n"
        f"Job summary: {job.summary}\n"
        f"Keywords already detected as overlapping: {', '.join(matched) or 'none'}\n\n"
        "Produce two sections separated by the exact line '---COVER LETTER---':\n"
        "1) A tailored resume summary/highlights section (bulleted).\n"
        "2) A concise, honest cover letter."
    )
    response = client.messages.create(
        model="claude-sonnet-5",
        max_tokens=1200,
        system=_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )
    text = "".join(block.text for block in response.content if getattr(block, "type", "") == "text")
    if "---COVER LETTER---" not in text:
        return None
    summary, cover_letter = text.split("---COVER LETTER---", 1)
    return summary.strip(), cover_letter.strip()


def generate_documents(profile: Profile, job: Job) -> tuple[str, str]:
    """Returns (resume_summary, cover_letter) draft text for the pair."""
    matched = _matched_keywords(profile, job)

    llm_result = _generate_with_anthropic(profile, job, matched)
    if llm_result:
        return llm_result

    return (
        _template_resume_summary(profile, job, matched),
        _template_cover_letter(profile, job, matched),
    )
