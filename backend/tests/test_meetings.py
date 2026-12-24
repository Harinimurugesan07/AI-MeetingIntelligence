import pytest

from main import app
from app.database import db
from app.models.transcription import Meeting


@pytest.fixture
def client():
    app.config.update(TESTING=True)

    with app.app_context():
        db.drop_all()
        db.create_all()

    with app.test_client() as test_client:
        yield test_client

    with app.app_context():
        db.drop_all()
        db.create_all()


def create_meeting(client, title="Quarterly Planning"):
    response = client.post("/meetings", json={
        "title": title,
        "meeting_date": "2026-12-24T10:00:00",
        "transcript": "The team agreed to launch in January.",
        "summary": "The team planned the January launch.",
        "key_points": ["January launch"],
        "decisions": [{"decision": "Launch in January", "made_by": "Team"}],
        "action_items": [{
            "task": "Prepare launch plan",
            "person": "Priya",
            "deadline": "2026-12-30",
            "status": "Pending",
        }],
        "speaker_analytics": [{
            "speaker": "Speaker 1",
            "duration_seconds": 90,
            "participation_percentage": 100,
        }],
    })
    assert response.status_code == 201
    return response.json["meeting"]


def test_create_and_get_meeting(client):
    created = create_meeting(client)

    response = client.get(f"/meetings/{created['id']}")

    assert response.status_code == 200
    assert response.json["meeting"]["title"] == "Quarterly Planning"
    assert response.json["meeting"]["meeting_intelligence"]["action_items"][0]["person"] == "Priya"


def test_meeting_history_search_and_filter(client):
    create_meeting(client, "Quarterly Planning")
    create_meeting(client, "Sprint Review")

    response = client.get("/meetings?q=quarterly")
    assert response.status_code == 200
    assert response.json["total"] == 1
    assert response.json["meetings"][0]["title"] == "Quarterly Planning"

    status_response = client.get("/meetings?status=Pending")
    assert status_response.status_code == 200
    assert status_response.json["total"] == 2


def test_update_meeting_and_action_item(client):
    created = create_meeting(client)
    meeting_id = created["id"]
    item_id = created["meeting_intelligence"]["action_items"][0]["id"]

    meeting_response = client.patch(f"/meetings/{meeting_id}", json={
        "title": "Updated Quarterly Planning",
    })
    assert meeting_response.status_code == 200
    assert meeting_response.json["meeting"]["title"] == "Updated Quarterly Planning"

    item_response = client.patch(
        f"/meetings/{meeting_id}/action-items/{item_id}",
        json={"task": "Publish launch plan", "status": "In Progress", "deadline": "2026-12-31"},
    )
    assert item_response.status_code == 200
    assert item_response.json["action_item"] == {
        "id": item_id,
        "task": "Publish launch plan",
        "person": "Priya",
        "deadline": "2026-12-31",
        "status": "In Progress",
    }


def test_delete_meeting(client):
    created = create_meeting(client)
    meeting_id = created["id"]

    response = client.delete(f"/meetings/{meeting_id}")

    assert response.status_code == 200
    assert response.json["deleted_id"] == meeting_id

    missing = client.get(f"/meetings/{meeting_id}")
    assert missing.status_code == 404


def test_download_meeting_report_pdf(client):
    created = create_meeting(client)

    response = client.get(f"/meetings/{created['id']}/report.pdf")

    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert response.data.startswith(b"%PDF")
