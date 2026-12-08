"""Seed demo user and 6 weeks of InBody + activity records via HTTP API only."""

import os
from datetime import date, timedelta

from client.api import ApiClient, ApiError


def main() -> None:
    api_url = os.getenv("API_URL", "http://127.0.0.1:8000")
    email = os.getenv("DEMO_EMAIL", "demo@example.com")
    password = os.getenv("DEMO_PASSWORD", "demo1234!")

    client = ApiClient(api_url)
    try:
        client.signup(email, password, "데모모험가")
    except ApiError as exc:
        if exc.code != "EMAIL_ALREADY_EXISTS":
            raise

    token = client.login(email, password)
    authed = ApiClient(api_url, token=token)

    today = date.today()  # noqa: DTZ011
    # 과거 6주(42일 전부터 7일 간격) 점진적 개선 데이터 입력
    fat_series = [31.0, 29.8, 28.5, 27.6, 26.2, 24.8]
    muscle_series = [27.5, 28.0, 28.4, 28.9, 29.3, 29.8]
    for i, (fat, muscle) in enumerate(zip(fat_series, muscle_series, strict=True)):
        d = today - timedelta(days=(len(fat_series) - 1 - i) * 7)
        try:
            authed.post_inbody(
                {
                    "measured_on": d.isoformat(),
                    "skeletal_muscle_kg": muscle,
                    "body_fat_pct": fat,
                    "visceral_fat_level": 10 if i < 2 else 9,
                    "muscle_std": {"min": 28.0, "max": 36.0},
                    "fat_std": {"min": 10.0, "max": 25.0},
                }
            )
        except ApiError as exc:
            if exc.code != "BACKDATED_MEASUREMENT":
                raise

    # 최근 10일 활동 기록
    for offset in range(10):
        d = today - timedelta(days=offset)
        authed.put_activity_log(
            d.isoformat(),
            {
                "exercised": True,
                "exercise_minutes": 40,
                "meal_logged": True,
                "sleep_hours": 7.5,
            },
        )
    print(f"Seeded demo account: {email} / {password}")


if __name__ == "__main__":
    main()
