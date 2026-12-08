from app.domain.boss_factory import create_bosses
from app.domain.enums import BossStatus, Direction, Metric
from app.domain.rules_config import RulesConfig
from tests.conftest import trend


def test_create_bosses_spawns_only_configured_abnormal_metrics(rules: RulesConfig) -> None:
    trends = {
        Metric.FAT: trend(30.0, std=(10.0, 25.0)),       # 초과 -> 지방의 군주 (T4, HP 200)
        Metric.MUSCLE: trend(42.0, std=(28.0, 36.0)),    # 근육 초과는 보스 없음
        Metric.VISCERAL: trend(10.0, std=(1.0, 9.0)),    # 초과 -> 내장의 괴수 (T3, HP 111)
    }
    bosses = create_bosses(trends, rules)
    assert [b.boss_type for b in bosses] == ["body_fat_excess", "visceral_fat_excess"]

    fat_boss, visceral_boss = bosses
    assert fat_boss.metric is Metric.FAT
    assert fat_boss.direction is Direction.ABOVE
    assert (fat_boss.tier, fat_boss.max_hp, fat_boss.attack) == (4, 200, 8)
    assert fat_boss.status is BossStatus.ACTIVE

    assert visceral_boss.tier == 3
    assert visceral_boss.max_hp == 111
    assert visceral_boss.attack == 6


def test_create_bosses_ignores_fat_deficit_and_all_normal(rules: RulesConfig) -> None:
    trends = {
        Metric.FAT: trend(8.0, std=(10.0, 25.0)),       # 체지방 미만(허기 유령)은 2차
        Metric.MUSCLE: trend(32.0, std=(28.0, 36.0)),   # 정상
        Metric.VISCERAL: trend(5.0, std=(1.0, 9.0)),    # 정상
    }
    assert create_bosses(trends, rules) == ()
