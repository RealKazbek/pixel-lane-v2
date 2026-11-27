"""Бағдаршам фазалары: конфигурация, оны тексеру және жоспардың қауіпсіздік тексерісі.

Фаза — бір мезгілде жасыл жанатын кіреберістер жиыны (мысалы, north_south:
солтүстік пен оңтүстік). Қақтығысатын кіреберістер бір фазада болмауы керек.

Фазалар реті тұрақты: алгоритм тек жасылдың ұзақтығын өзгертеді, ретін және
сары / all-red аралықтарын ешқашан өзгертпейді.

Маңызды: бұл оқу прототипі. Сандар (min_green, yellow т.б.) — конфигурация
мысалы, нақты бағдаршамның нормативтік баптаулары емес.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import combinations

APPROACHES = ("north", "south", "east", "west")


@dataclass(frozen=True)
class Phase:
    id: str
    approaches: tuple[str, ...]


@dataclass(frozen=True)
class ControllerConfig:
    intersection_id: str
    phases: tuple[Phase, ...]          # орындалу реті
    conflicts: frozenset[frozenset[str]]
    cycle_seconds: int
    yellow_seconds: int
    all_red_seconds: int
    min_green_seconds: int
    max_green_seconds: int
    max_red_seconds: int               # кез келген кіреберіс жасылды осыдан ұзақ күтпейді
    fixed_green_seconds: dict[str, int]

    @property
    def clearance_seconds(self) -> int:
        """Бір фазадан кейінгі өтпелі уақыт (сары + all-red)."""
        return self.yellow_seconds + self.all_red_seconds

    @property
    def total_green_seconds(self) -> int:
        """Бір циклде фазаларға бөлінетін жасыл уақыттың қосындысы."""
        return self.cycle_seconds - len(self.phases) * self.clearance_seconds


class ConfigError(ValueError):
    """Конфигурация қате немесе қауіпті."""


def _int(data: dict, key: str, minimum: int = 0) -> int:
    value = data.get(key)
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise ConfigError(f"'{key}' ≥ {minimum} бүтін сан болуы керек, берілгені {value!r}")
    return value


def load_config(data: dict) -> ControllerConfig:
    """JSON конфигурациясын оқып, барлық қауіпсіздік шарттарын тексереді."""
    if not isinstance(data, dict):
        raise ConfigError("Конфигурация JSON объект болуы керек")

    raw_phases = data.get("phases")
    if not isinstance(raw_phases, list) or len(raw_phases) < 2:
        raise ConfigError("Кемінде екі фаза (phases) керек")
    phases = []
    for p in raw_phases:
        approaches = tuple(p.get("approaches") or ())
        if not p.get("id") or not approaches:
            raise ConfigError(f"Фазаның id мен approaches өрістері болуы керек: {p!r}")
        unknown = set(approaches) - set(APPROACHES)
        if unknown:
            raise ConfigError(f"Фаза '{p['id']}': белгісіз кіреберіс {sorted(unknown)}")
        phases.append(Phase(str(p["id"]), approaches))
    ids = [p.id for p in phases]
    if len(set(ids)) != len(ids):
        raise ConfigError(f"Фаза id-лері қайталанады: {ids}")

    conflicts = frozenset(frozenset(pair) for pair in data.get("conflicts", []))
    for pair in conflicts:
        if len(pair) != 2 or not pair <= set(APPROACHES):
            raise ConfigError(f"Қақтығыс жұбы екі белгілі кіреберіс болуы керек: {sorted(pair)}")

    timing = data.get("timing") or {}
    cfg = ControllerConfig(
        intersection_id=str(data.get("intersection_id", "intersection_001")),
        phases=tuple(phases),
        conflicts=conflicts,
        cycle_seconds=_int(timing, "cycle_seconds", 1),
        yellow_seconds=_int(timing, "yellow_seconds", 1),
        all_red_seconds=_int(timing, "all_red_seconds", 0),
        min_green_seconds=_int(timing, "min_green_seconds", 1),
        max_green_seconds=_int(timing, "max_green_seconds", 1),
        max_red_seconds=_int(timing, "max_red_seconds", 1),
        fixed_green_seconds={},
    )
    fixed = timing.get("fixed_green_seconds") or default_fixed_greens(cfg)
    cfg = replace(cfg, fixed_green_seconds=dict(fixed))
    validate_config(cfg)
    return cfg


def default_fixed_greens(cfg: ControllerConfig) -> dict[str, int]:
    """Жасыл уақытты фазаларға тең бөлу (қалдық бірінші фазаларға)."""
    n = len(cfg.phases)
    base, extra = divmod(max(cfg.total_green_seconds, 0), n)
    return {p.id: base + (1 if i < extra else 0) for i, p in enumerate(cfg.phases)}


def validate_config(cfg: ControllerConfig) -> None:
    # 1. Бір фазада қақтығысатын кіреберістер жоқ.
    for phase in cfg.phases:
        for a, b in combinations(phase.approaches, 2):
            if frozenset((a, b)) in cfg.conflicts:
                raise ConfigError(f"Фаза '{phase.id}': {a} мен {b} қақтығысады, "
                                  "оларға бір мезгілде жасыл беруге болмайды")

    # 2. Әр кіреберіс кемінде бір фазада қызмет көрсетіледі (ешкім ұмытылмайды).
    served = {a for p in cfg.phases for a in p.approaches}
    if not served:
        raise ConfigError("Фазалар ешбір кіреберісті қамтымайды")

    # 3. Уақыт шектеулері үйлесімді.
    if cfg.min_green_seconds > cfg.max_green_seconds:
        raise ConfigError("min_green_seconds max_green_seconds-тан үлкен")
    n = len(cfg.phases)
    g = cfg.total_green_seconds
    if g < n * cfg.min_green_seconds:
        raise ConfigError(f"Цикл тым қысқа: {g} с жасыл, ал әр фазаға кемінде "
                          f"{cfg.min_green_seconds} с керек ({n} фаза)")
    if g > n * cfg.max_green_seconds:
        raise ConfigError(f"Цикл тым ұзақ: {g} с жасылды max_green шегінде бөлу мүмкін емес")

    # 4. Голодание болмайды: ең нашар жағдайда да (өз фазасы min_green алса)
    #    кіреберіс max_red_seconds-тан ұзақ күтпейді.
    worst_red = cfg.cycle_seconds - cfg.min_green_seconds
    if worst_red > cfg.max_red_seconds:
        raise ConfigError(f"Ең ұзақ күту {worst_red} с, ал max_red_seconds = "
                          f"{cfg.max_red_seconds} с. Циклді қысқартыңыз немесе min_green-ді көбейтіңіз")

    # 5. Тұрақты жоспар да осы шектеулерді сақтайды.
    fixed = cfg.fixed_green_seconds
    if set(fixed) != {p.id for p in cfg.phases}:
        raise ConfigError("fixed_green_seconds әр фазаға мән беруі керек")
    if sum(fixed.values()) != g:
        raise ConfigError(f"fixed_green_seconds қосындысы {sum(fixed.values())}, ал циклде {g} с жасыл")
    for pid, value in fixed.items():
        if not cfg.min_green_seconds <= value <= cfg.max_green_seconds:
            raise ConfigError(f"fixed_green_seconds['{pid}'] = {value} шектен тыс")


def build_plan(cfg: ControllerConfig, greens: dict[str, int], mode: str, **extra) -> dict:
    """Шығыс JSON (Controller келісімшарты). Фазалар конфигурациядағы ретпен."""
    return {
        "intersection_id": cfg.intersection_id,
        "mode": mode,
        "cycle_seconds": cfg.cycle_seconds,
        "phases": [
            {
                "id": p.id,
                "approaches": list(p.approaches),
                "green_seconds": int(greens[p.id]),
                "yellow_seconds": cfg.yellow_seconds,
                "all_red_seconds": cfg.all_red_seconds,
            }
            for p in cfg.phases
        ],
        **extra,
    }


def check_plan_safety(plan: dict, cfg: ControllerConfig) -> list[str]:
    """Жоспарды тәуелсіз тексереді. Бос тізім = қауіпсіз; әйтпесе бұзылыстар тізімі."""
    errors = []
    phases = plan.get("phases") or []
    by_id = {p.id: p for p in cfg.phases}

    if [p.get("id") for p in phases] != [p.id for p in cfg.phases]:
        errors.append("Фазалар реті не құрамы конфигурациямен сәйкес емес")

    for p in phases:
        pid = p.get("id")
        green = p.get("green_seconds")
        if not isinstance(green, int) or not cfg.min_green_seconds <= green <= cfg.max_green_seconds:
            errors.append(f"{pid}: green_seconds={green!r} шектен тыс "
                          f"[{cfg.min_green_seconds}, {cfg.max_green_seconds}]")
        if p.get("yellow_seconds") != cfg.yellow_seconds:
            errors.append(f"{pid}: сары уақыт өзгертілген")
        if p.get("all_red_seconds") != cfg.all_red_seconds:
            errors.append(f"{pid}: all-red уақыты өзгертілген")
        approaches = p.get("approaches") or (by_id[pid].approaches if pid in by_id else ())
        for a, b in combinations(approaches, 2):
            if frozenset((a, b)) in cfg.conflicts:
                errors.append(f"{pid}: қақтығысатын {a} мен {b} бір мезгілде жасыл")

    total = sum(p.get("green_seconds", 0) + p.get("yellow_seconds", 0) + p.get("all_red_seconds", 0)
                for p in phases)
    if total != cfg.cycle_seconds:
        errors.append(f"Цикл ұзақтығы {total} с, күтілгені {cfg.cycle_seconds} с")

    # Әр кіреберістің ең ұзақ қызыл уақыты (өз фазасы жасыл емес кез).
    for approach in {a for p in cfg.phases for a in p.approaches}:
        own_green = sum(p.get("green_seconds", 0) for p in phases
                        if approach in (p.get("approaches") or by_id.get(p.get("id"), Phase("", ())).approaches))
        if own_green == 0:
            errors.append(f"{approach}: циклде жасыл мүлдем жоқ (голодание)")
        elif total - own_green > cfg.max_red_seconds:
            errors.append(f"{approach}: қызыл {total - own_green} с > max_red_seconds {cfg.max_red_seconds}")
    return errors
