"""Thin client for the official USAJOBS Search API.

Docs: https://developer.usajobs.gov/api-reference/get-api-search
A free API key is required: https://developer.usajobs.gov/apirequest/

USAJOBS requires two headers on every request:
  - Authorization-Key: your API key
  - User-Agent: the email address you registered the key with

This client only reads public job postings. It never attempts to submit
applications on USAJOBS or any agency application system -- final
submission always happens on the government site itself, by a person.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import httpx

from app.config import settings

BASE_URL = "https://data.usajobs.gov/api/search"


class USAJobsAPIError(RuntimeError):
    pass


class USAJobsNotConfiguredError(USAJobsAPIError):
    pass


@dataclass
class JobListing:
    usajobs_id: str
    title: str
    agency: str = ""
    department: str = ""
    locations: list[str] = field(default_factory=list)
    salary_min: float | None = None
    salary_max: float | None = None
    pay_interval: str = ""
    grade_low: str = ""
    grade_high: str = ""
    series: str = ""
    open_date: str = ""
    close_date: str = ""
    summary: str = ""
    qualifications_summary: str = ""
    apply_url: str = ""
    position_url: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_api_item(cls, item: dict[str, Any]) -> "JobListing":
        descriptor = item.get("MatchedObjectDescriptor", {})
        remuneration = descriptor.get("PositionRemuneration") or [{}]
        pay = remuneration[0] if remuneration else {}
        job_grades = descriptor.get("JobGrade") or [{}]
        grade = job_grades[0] if job_grades else {}
        locations = [
            loc.get("LocationName", "")
            for loc in descriptor.get("PositionLocation", [])
            if loc.get("LocationName")
        ]
        user_area = descriptor.get("UserArea", {}).get("Details", {})
        apply_uris = descriptor.get("ApplyURI") or []

        def _to_float(value: Any) -> float | None:
            try:
                return float(value)
            except (TypeError, ValueError):
                return None

        return cls(
            usajobs_id=str(descriptor.get("PositionID") or item.get("MatchedObjectId") or ""),
            title=descriptor.get("PositionTitle", ""),
            agency=descriptor.get("OrganizationName", ""),
            department=descriptor.get("DepartmentName", ""),
            locations=locations or [descriptor.get("PositionLocationDisplay", "")],
            salary_min=_to_float(pay.get("MinimumRange")),
            salary_max=_to_float(pay.get("MaximumRange")),
            pay_interval=pay.get("RateIntervalCode", ""),
            grade_low=str(descriptor.get("JobGrade", [{}])[0].get("Code", "")) if job_grades else "",
            grade_high=str(grade.get("Code", "")),
            series=(descriptor.get("JobCategory") or [{}])[0].get("Code", "")
            if descriptor.get("JobCategory")
            else "",
            open_date=descriptor.get("PositionStartDate", ""),
            close_date=descriptor.get("PositionEndDate", ""),
            summary=user_area.get("JobSummary", ""),
            qualifications_summary=descriptor.get("QualificationSummary", ""),
            apply_url=apply_uris[0] if apply_uris else "",
            position_url=descriptor.get("PositionURI", ""),
            raw=item,
        )


class USAJobsClient:
    def __init__(self, api_key: str | None = None, user_agent: str | None = None, timeout: float = 15.0):
        self.api_key = api_key if api_key is not None else settings.usajobs_api_key
        self.user_agent = user_agent if user_agent is not None else settings.usajobs_user_agent
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        if not self.api_key or not self.user_agent:
            raise USAJobsNotConfiguredError(
                "USAJOBS_API_KEY and USAJOBS_USER_AGENT must be set (see .env.example)."
            )
        return {
            "Host": "data.usajobs.gov",
            "User-Agent": self.user_agent,
            "Authorization-Key": self.api_key,
        }

    def search(
        self,
        keyword: str = "",
        location_name: str = "",
        series: str | None = None,
        pay_grade_low: int | None = None,
        pay_grade_high: int | None = None,
        remote: bool | None = None,
        results_per_page: int = 25,
        page: int = 1,
    ) -> list[JobListing]:
        params: dict[str, Any] = {
            "ResultsPerPage": results_per_page,
            "Page": page,
        }
        if keyword:
            params["Keyword"] = keyword
        if location_name:
            params["LocationName"] = location_name
        if series:
            params["PositionSeries"] = series
        if pay_grade_low:
            params["PayGradeLow"] = pay_grade_low
        if pay_grade_high:
            params["PayGradeHigh"] = pay_grade_high
        if remote:
            params["RemoteIndicator"] = "true"

        try:
            response = httpx.get(
                BASE_URL, headers=self._headers(), params=params, timeout=self.timeout
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise USAJobsAPIError(
                f"USAJOBS API returned {exc.response.status_code}: {exc.response.text[:500]}"
            ) from exc
        except httpx.HTTPError as exc:
            raise USAJobsAPIError(f"Failed to reach USAJOBS API: {exc}") from exc

        payload = response.json()
        items = payload.get("SearchResult", {}).get("SearchResultItems", [])
        return [JobListing.from_api_item(item) for item in items]
