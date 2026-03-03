from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from statistics import median
from typing import Iterable


@dataclass(frozen=True)
class Txn:
    posted_date: date
    description: str
    amount: Decimal  # +inflow, -outflow


@dataclass(frozen=True)
class RiskFlag:
    code: str
    title: str
    severity: str  # low|medium|high
    details: str


def summarize(txns: list[Txn]) -> dict:
    total_in = sum((t.amount for t in txns if t.amount > 0), Decimal("0"))
    total_out = sum((-t.amount for t in txns if t.amount < 0), Decimal("0"))
    net = total_in - total_out
    return {
        "count": len(txns),
        "total_in": total_in,
        "total_out": total_out,
        "net": net,
    }


def _contains_any(text: str, needles: Iterable[str]) -> bool:
    t = text.casefold()
    return any(n.casefold() in t for n in needles)


def compute_flags(txns: list[Txn]) -> list[RiskFlag]:
    flags: list[RiskFlag] = []
    if not txns:
        return flags

    s = summarize(txns)

    # 1) Outflows exceed inflows significantly (needs explanation: savings, loans, cash, etc.)
    if s["total_in"] > 0 and s["total_out"] > s["total_in"] * Decimal("1.20"):
        flags.append(
            RiskFlag(
                code="OUTFLOW_GT_INFLOW",
                title="Шығыстар түсімдерден айтарлықтай көп",
                severity="medium",
                details=(
                    f"Шығыстар {s['total_out']} түсімдерден {s['total_in']} "
                    "20%-дан артық. Қаражат көздерін тексеріңіз (жинақ, қарыз, қолма‑қол және т.б.)."
                ),
            )
        )

    # 2) Frequent cash withdrawals
    cash_keywords = [
        "atm",
        "банкомат",
        "налич",
        "cash",
        "снятие",
        "выдача налич",
    ]
    cash_withdrawals = [t for t in txns if t.amount < 0 and _contains_any(t.description, cash_keywords)]
    if len(cash_withdrawals) >= 10:
        flags.append(
            RiskFlag(
                code="FREQUENT_CASH",
                title="Қолма‑қол ақшаны жиі шешіп алу",
                severity="medium",
                details=f"Қолма‑қол шешіп алуға ұқсас {len(cash_withdrawals)} операция табылды. "
                "Қолма‑қол қолдануға қатысты негіздеме/құжаттар бар-жоғын тексеріңіз.",
            )
        )

    # 3) High volume of P2P inbound transfers (heuristic)
    p2p_keywords = [
        "p2p",
        "перевод",
        "card2card",
        "kaspi",
        "kaspipay",
        "halyk",
        "homebank",
        "qiwi",
    ]
    p2p_in = [t for t in txns if t.amount > 0 and _contains_any(t.description, p2p_keywords)]
    if s["total_in"] > 0:
        p2p_share = (sum((t.amount for t in p2p_in), Decimal("0")) / s["total_in"]) if s["total_in"] else Decimal("0")
        if len(p2p_in) >= 30 and p2p_share >= Decimal("0.50"):
            flags.append(
                RiskFlag(
                    code="P2P_INBOUND_HIGH",
                    title="Көп кіріс P2P-аударымдар",
                    severity="high",
                    details=(
                        f"Кіріс P2P-аударымдар: {len(p2p_in)}. "
                        f"Барлық түсімдегі үлесі ≈ {p2p_share:.2%}. "
                        "Егер бұл табыс/түсім болса — есепте және салық міндеттемелерінде дұрыс көрсетілгенін тексеріңіз."
                    ),
                )
            )

    # 4) Possible “splitting”: many similar-sized inflows within short period
    inflows = sorted((t for t in txns if t.amount > 0), key=lambda x: x.posted_date)
    if len(inflows) >= 20:
        amounts = [float(t.amount) for t in inflows]  # for median only
        m = median(amounts) if amounts else 0.0
        if m > 0:
            near_m = [t for t in inflows if abs(float(t.amount) - m) / m <= 0.03]  # within 3%
            if len(near_m) >= 15:
                flags.append(
                    RiskFlag(
                        code="MANY_SIMILAR_INFLOWS",
                        title="Сомасы ұқсас түсімдер көп",
                        severity="medium",
                        details=(
                            f"Медианаға жақын {len(near_m)} түсім табылды: {Decimal(str(m)).quantize(Decimal('0.01'))}. "
                            "Бұл тұрақты түсім болуы мүмкін немесе төлемдерді бөлу (splitting) болуы мүмкін — бастапқы құжаттарды тексерген дұрыс."
                        ),
                    )
                )

    return flags

