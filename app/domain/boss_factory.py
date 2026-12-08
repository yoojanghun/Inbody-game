from app.domain.enums import BossStatus, Metric
from app.domain.models import Boss, TrendPoint
from app.domain.rules_config import BossDefinition, RulesConfig
from app.domain.standard_range import evaluate, round_half_up, tier_of


def make_boss(
    spec: BossDefinition,
    d0: float,
    rules: RulesConfig,
    revive_count: int = 0,
) -> Boss:
    """Create an active Boss instance from its catalog spec and initial deviation."""
    tier = tier_of(d0, rules.tier_thresholds)
    max_hp = max(rules.bosses.min_hp, round_half_up(d0 * rules.bosses.hp_multiplier))
    return Boss(
        boss_type=spec.key,
        metric=rules.metric_for_spec(spec),
        direction=rules.direction_for_spec(spec),
        tier=tier,
        max_hp=max_hp,
        current_hp=max_hp,
        attack=tier * rules.tiers.attack_per_tier,
        initial_d=d0,
        best_d=d0,
        regress_streak=0,
        status=BossStatus.ACTIVE,
        revive_count=revive_count,
        crack_weeks=0,
    )


def create_bosses(
    trends: dict[Metric, TrendPoint],
    rules: RulesConfig,
) -> tuple[Boss, ...]:
    """Spawn initial bosses in deterministic metric order for out-of-range metrics."""
    out: list[Boss] = []
    for metric in sorted(trends, key=lambda m: m.value):
        tp = trends[metric]
        dev = evaluate(tp.value, tp.std_min, tp.std_max)
        spec = rules.boss_spec_for(metric, dev.position)
        if spec is not None and dev.d > 0:
            out.append(make_boss(spec, dev.d, rules))
    return tuple(out)
