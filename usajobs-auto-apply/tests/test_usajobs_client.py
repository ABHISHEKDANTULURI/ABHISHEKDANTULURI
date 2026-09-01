import httpx
import pytest

from app.usajobs_client import USAJobsClient, USAJobsNotConfiguredError

SAMPLE_RESPONSE = {
    "SearchResult": {
        "SearchResultItems": [
            {
                "MatchedObjectId": "1",
                "MatchedObjectDescriptor": {
                    "PositionID": "ABC-24-123",
                    "PositionTitle": "Data Scientist",
                    "OrganizationName": "Department of Example",
                    "DepartmentName": "Department of Example",
                    "PositionLocationDisplay": "Washington, DC",
                    "PositionLocation": [{"LocationName": "Washington, DC"}],
                    "PositionRemuneration": [
                        {"MinimumRange": "90000", "MaximumRange": "120000", "RateIntervalCode": "Per Year"}
                    ],
                    "JobGrade": [{"Code": "12"}],
                    "JobCategory": [{"Code": "1560", "Name": "Data Science"}],
                    "PositionStartDate": "2026-01-01",
                    "PositionEndDate": "2026-02-01",
                    "QualificationSummary": "Must know python.",
                    "ApplyURI": ["https://apply.usajobs.gov/abc"],
                    "PositionURI": "https://usajobs.gov/job/abc",
                    "UserArea": {"Details": {"JobSummary": "Analyze federal program data."}},
                },
            }
        ]
    }
}


def test_search_requires_credentials():
    client = USAJobsClient(api_key="", user_agent="")
    with pytest.raises(USAJobsNotConfiguredError):
        client.search(keyword="python")


def test_search_parses_listing(monkeypatch):
    def fake_get(url, headers=None, params=None, timeout=None):
        assert headers["Authorization-Key"] == "test-key"
        assert headers["User-Agent"] == "me@example.com"
        return httpx.Response(200, json=SAMPLE_RESPONSE, request=httpx.Request("GET", url))

    monkeypatch.setattr("app.usajobs_client.httpx.get", fake_get)

    client = USAJobsClient(api_key="test-key", user_agent="me@example.com")
    results = client.search(keyword="python")

    assert len(results) == 1
    listing = results[0]
    assert listing.usajobs_id == "ABC-24-123"
    assert listing.title == "Data Scientist"
    assert listing.locations == ["Washington, DC"]
    assert listing.salary_min == 90000.0
    assert listing.apply_url == "https://apply.usajobs.gov/abc"
