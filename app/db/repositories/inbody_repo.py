from datetime import date, timedelta

from sqlmodel import Session, desc, func, select

from app.db.tables import InBodyRecord
from app.domain.enums import Metric
from app.domain.models import Measurement


class InBodyRepo:
    def __init__(self, session: Session) -> None:
        self.s = session

    def upsert(self, user_id: int, record: InBodyRecord) -> InBodyRecord:
        existing = self.s.exec(
            select(InBodyRecord).where(
                InBodyRecord.user_id == user_id,
                InBodyRecord.measured_on == record.measured_on,
            )
        ).first()
        if existing is None:
            record.user_id = user_id
            self.s.add(record)
            self.s.flush()
            return record

        existing.skeletal_muscle_kg = record.skeletal_muscle_kg
        existing.body_fat_pct = record.body_fat_pct
        existing.visceral_fat_level = record.visceral_fat_level
        existing.muscle_std_min = record.muscle_std_min
        existing.muscle_std_max = record.muscle_std_max
        existing.fat_std_min = record.fat_std_min
        existing.fat_std_max = record.fat_std_max
        existing.visceral_std_min = record.visceral_std_min
        existing.visceral_std_max = record.visceral_std_max
        self.s.flush()
        return existing

    def history(
        self,
        user_id: int,
        until: date,
        days: int = 45,
    ) -> dict[Metric, list[Measurement]]:
        since = until - timedelta(days=days - 1)
        rows = self.s.exec(
            select(InBodyRecord)
            .where(
                InBodyRecord.user_id == user_id,
                InBodyRecord.measured_on >= since,
                InBodyRecord.measured_on <= until,
            )
            .order_by(InBodyRecord.measured_on)
        ).all()

        out: dict[Metric, list[Measurement]] = {
            Metric.MUSCLE: [],
            Metric.FAT: [],
            Metric.VISCERAL: [],
        }
        for row in rows:
            out[Metric.MUSCLE].append(
                Measurement(
                    measured_on=row.measured_on,
                    value=row.skeletal_muscle_kg,
                    std_min=row.muscle_std_min,
                    std_max=row.muscle_std_max,
                )
            )
            out[Metric.FAT].append(
                Measurement(
                    measured_on=row.measured_on,
                    value=row.body_fat_pct,
                    std_min=row.fat_std_min,
                    std_max=row.fat_std_max,
                )
            )
            out[Metric.VISCERAL].append(
                Measurement(
                    measured_on=row.measured_on,
                    value=float(row.visceral_fat_level),
                    std_min=row.visceral_std_min,
                    std_max=row.visceral_std_max,
                )
            )
        return out

    def count(self, user_id: int) -> int:
        result = self.s.exec(
            select(func.count()).select_from(InBodyRecord).where(InBodyRecord.user_id == user_id)
        ).one()
        return int(result)

    def has_measurement_in_range(
        self,
        user_id: int,
        start_date: date,
        end_date: date,
    ) -> bool:
        row = self.s.exec(
            select(InBodyRecord.id)
            .where(
                InBodyRecord.user_id == user_id,
                InBodyRecord.measured_on >= start_date,
                InBodyRecord.measured_on <= end_date,
            )
            .limit(1)
        ).first()
        return row is not None

    def latest_date(self, user_id: int) -> date | None:
        return self.s.exec(
            select(InBodyRecord.measured_on)
            .where(InBodyRecord.user_id == user_id)
            .order_by(desc(InBodyRecord.measured_on))
            .limit(1)
        ).first()

    def list_paginated(
        self,
        user_id: int,
        limit: int = 20,
        offset: int = 0,
    ) -> list[InBodyRecord]:
        return list(
            self.s.exec(
                select(InBodyRecord)
                .where(InBodyRecord.user_id == user_id)
                .order_by(desc(InBodyRecord.measured_on))
                .offset(offset)
                .limit(limit)
            ).all()
        )
