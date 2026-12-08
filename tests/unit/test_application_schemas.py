from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.applications.schemas import (
    ApplicationCreate,
    ApplicationQuery,
    ApplicationStatusUpdate,
    to_candidate_view,
    to_recruiter_view,
)
from app.common.enums import ApplicationStatus, EnglishLevel, TechDomain, VacancyStatus
from app.common.schemas import DEFAULT_PAGE_SIZE


def _fake_application(status: ApplicationStatus) -> SimpleNamespace:
    now = datetime(2026, 1, 1, tzinfo=UTC)
    candidate_user = SimpleNamespace(
        user_id=10,
        full_name="Ada Lovelace",
        bio="Python engineer",
        avatar_url="https://example.com/ada.png",
        contact_info="tg: @ada",
    )
    candidate = SimpleNamespace(
        user=candidate_user,
        age=28,
        domain=TechDomain.PYTHON,
        experience_years=4,
        english_level=EnglishLevel.UPPER_INTERMEDIATE,
        expected_salary=4000,
        resume_text="Built async APIs",
    )
    recruiter_user = SimpleNamespace(
        user_id=20,
        full_name="Grace Hopper",
        contact_info="hr@example.com",
    )
    recruiter = SimpleNamespace(
        user=recruiter_user,
        company_name="Analytical Engine Ltd",
    )
    vacancy = SimpleNamespace(
        id=100,
        title="Senior Python Developer",
        company_name="Analytical Engine Ltd",
        status=VacancyStatus.OPEN,
        recruiter=recruiter,
    )
    return SimpleNamespace(
        id=1,
        vacancy_id=100,
        candidate_id=10,
        cover_letter="Interested in the role",
        status=status,
        created_at=now,
        updated_at=now,
        candidate=candidate,
        vacancy=vacancy,
    )


def test_application_create_allows_optional_cover_letter() -> None:
    payload = ApplicationCreate()

    assert payload.cover_letter is None


def test_application_create_rejects_oversized_cover_letter() -> None:
    with pytest.raises(ValidationError, match="cover_letter"):
        ApplicationCreate(cover_letter="x" * 5_001)


@pytest.mark.parametrize("status", ["ACCEPTED", "REJECTED", "HIRED"])
def test_application_status_update_accepts_allowed_targets(status: str) -> None:
    payload = ApplicationStatusUpdate.model_validate({"status": status})

    assert payload.status == status


def test_application_status_update_rejects_unknown_status() -> None:
    with pytest.raises(ValidationError):
        ApplicationStatusUpdate.model_validate({"status": "ARCHIVED"})


def test_application_query_defaults() -> None:
    query = ApplicationQuery()

    assert query.status is None
    assert (query.limit, query.offset) == (DEFAULT_PAGE_SIZE, 0)


@pytest.mark.parametrize(
    ("status", "expected_contact"),
    [
        (ApplicationStatus.PENDING, None),
        (ApplicationStatus.REJECTED, None),
        (ApplicationStatus.ACCEPTED, "tg: @ada"),
        (ApplicationStatus.HIRED, "tg: @ada"),
    ],
)
def test_to_recruiter_view_masks_candidate_contact_until_approved(
    status: ApplicationStatus, expected_contact: str | None
) -> None:
    view = to_recruiter_view(_fake_application(status))  # type: ignore[arg-type]

    assert view.candidate.contact_info == expected_contact


@pytest.mark.parametrize(
    ("status", "expected_contact"),
    [
        (ApplicationStatus.PENDING, None),
        (ApplicationStatus.REJECTED, None),
        (ApplicationStatus.ACCEPTED, "hr@example.com"),
        (ApplicationStatus.HIRED, "hr@example.com"),
    ],
)
def test_to_candidate_view_masks_recruiter_contact_until_approved(
    status: ApplicationStatus, expected_contact: str | None
) -> None:
    view = to_candidate_view(_fake_application(status))  # type: ignore[arg-type]

    assert view.recruiter.contact_info == expected_contact
