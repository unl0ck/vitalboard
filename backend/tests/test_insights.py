from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.db import TZ, run_db
from tests.helpers import sign_up
from vitalboard.samples.models import DailyRecord


def seed(user_id: int) -> None:
    today = datetime.now(TZ).date()

    async def work(db: AsyncSession) -> None:
        for age in range(1, 100):
            day = today - timedelta(days=age)
            for metric, value, extra in (
                ("resting_heart_rate", 55 + age * 0.15, {}),
                ("sleep", 6 + age % 5 * 0.5, {"asleep_at": "23:10"}),
            ):
                db.add(
                    DailyRecord(
                        user_id=user_id,
                        metric=metric,
                        day=day,
                        value=value,
                        low=value,
                        high=value,
                        count=1,
                        extra=extra,
                    )
                )

    run_db(work)


def test_insights_for_own_data_only(app_client: TestClient) -> None:
    assert app_client.get("/api/insights").status_code == 401
    sign_up(app_client, "anna")
    seed(1)
    body = app_client.get("/api/insights").json()
    assert body["highlights"][0]["metric"] == "resting_heart_rate"
    pulse = app_client.get("/api/metrics/resting_heart_rate/insights").json()
    assert pulse["trend"]["direction"] == "falling"
    assert pulse["records"]["highest"]["value"] > pulse["records"]["lowest"]["value"]
    assert len(pulse["weekdays"]) == 7
    assert pulse["texts"]
    night = app_client.get("/api/metrics/sleep/insights").json()
    assert night["regularity_minutes"] == 0
    assert app_client.get("/api/metrics/gibtsnicht/insights").status_code == 404

    app_client.cookies.clear()
    sign_up(app_client, "ben")
    assert app_client.get("/api/insights").json() == {"highlights": [], "correlations": []}
    empty = app_client.get("/api/metrics/resting_heart_rate/insights").json()
    assert (empty["usual"], empty["trend"], empty["texts"]) == (None, None, [])
