from httpx import AsyncClient

from tests.helpers import (
    apply,
    candidate_payload,
    create_vacancy,
    login,
    recruiter_payload,
    register,
    set_status,
)


async def test_full_hiring_lifecycle_end_to_end(client: AsyncClient) -> None:
    """Simulate a complete end-to-end hiring workflow across all domain modules."""
    recruiter_data = recruiter_payload(contact_info="hr@frog.dev", company_name="Frog Software")
    first_candidate_data = candidate_payload(contact_info="@first_dev", expected_salary=3000)
    second_candidate_data = candidate_payload(contact_info="@second_dev", expected_salary=3200)

    await register(client, recruiter_data)
    await register(client, first_candidate_data)
    await register(client, second_candidate_data)

    recruiter_tokens = await login(client, recruiter_data["email"])
    first_tokens = await login(client, first_candidate_data["email"])
    second_tokens = await login(client, second_candidate_data["email"])

    recruiter_headers = {"Authorization": f"Bearer {recruiter_tokens['access_token']}"}
    first_headers = {"Authorization": f"Bearer {first_tokens['access_token']}"}
    second_headers = {"Authorization": f"Bearer {second_tokens['access_token']}"}

    profile_update = await client.patch(
        "/api/v1/users/me",
        json={"bio": "Senior backend engineer", "candidate": {"experience_years": 5}},
        headers=first_headers,
    )
    assert profile_update.status_code == 200
    assert profile_update.json()["candidate"]["experience_years"] == 5

    vacancy = await create_vacancy(
        client,
        recruiter_headers,
        title="Backend Python Engineer",
        domain="PYTHON",
        salary_min=2500,
        salary_max=4000,
    )
    vacancy_id = vacancy["id"]

    search = await client.get(
        "/api/v1/vacancies",
        params={"domain": "PYTHON", "salary_from": 2800, "work_format": "REMOTE"},
    )
    assert search.status_code == 200
    assert any(item["id"] == vacancy_id for item in search.json()["items"])

    first_app = await apply(client, first_headers, vacancy_id, cover_letter="5 years with FastAPI")
    second_app = await apply(client, second_headers, vacancy_id, cover_letter="Ready to start")

    pending_view = await client.get(
        f"/api/v1/applications/{first_app['id']}", headers=first_headers
    )
    assert pending_view.status_code == 200
    assert pending_view.json()["recruiter"]["contact_info"] is None

    accepted = await set_status(client, recruiter_headers, first_app["id"], "ACCEPTED")
    assert accepted.status_code == 200
    assert accepted.json()["candidate"]["contact_info"] == "@first_dev"

    candidate_accepted_view = await client.get(
        f"/api/v1/applications/{first_app['id']}", headers=first_headers
    )
    assert candidate_accepted_view.status_code == 200
    assert candidate_accepted_view.json()["recruiter"]["contact_info"] == "hr@frog.dev"

    hired = await set_status(client, recruiter_headers, first_app["id"], "HIRED")
    assert hired.status_code == 200
    assert hired.json()["status"] == "HIRED"

    vacancy_after_hire = await client.get(f"/api/v1/vacancies/{vacancy_id}")
    assert vacancy_after_hire.status_code == 200
    assert vacancy_after_hire.json()["status"] == "CLOSED"

    rejected_view = await client.get(
        f"/api/v1/applications/{second_app['id']}", headers=second_headers
    )
    assert rejected_view.status_code == 200
    assert rejected_view.json()["status"] == "REJECTED"
    assert rejected_view.json()["recruiter"]["contact_info"] is None

    third_candidate_data = candidate_payload()
    await register(client, third_candidate_data)
    third_tokens = await login(client, third_candidate_data["email"])
    late_apply = await client.post(
        f"/api/v1/vacancies/{vacancy_id}/apply",
        json={},
        headers={"Authorization": f"Bearer {third_tokens['access_token']}"},
    )
    assert late_apply.status_code == 409
