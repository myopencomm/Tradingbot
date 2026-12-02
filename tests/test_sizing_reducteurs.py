"""02/12/2026 : série de pertes et volatilité ne se cumulent plus : la plus faible des deux."""
import sizing


def _run(monkeypatch, factor, vol_r):
    import lessons, correlation_risk
    monkeypatch.setattr(lessons, "size_factor", lambda: factor)
    monkeypatch.setattr(lessons, "loss_streak", lambda: 2)
    monkeypatch.setattr(sizing.prices, "get_technicals", lambda t: {"vol_ratio_20_250": vol_r})
    monkeypatch.setattr(sizing.prices, "fx_to_eur", lambda c: 1.0)
    monkeypatch.setattr(sizing.prices, "_ticker_currency", lambda t: "EUR")
    monkeypatch.setattr(sizing.portfolio, "get_autonomous_config", lambda: {"budget_total": 10000})
    monkeypatch.setattr(sizing.portfolio, "get_managed_positions", lambda: {})
    monkeypatch.setattr(correlation_risk, "size_factor", lambda t, h: (1.0, "", None))
    return sizing.compute_position_size("X.PA", 100.0, 90.0, 100000.0)


def test_plus_faible_reduction_seule(monkeypatch):
    base = _run(monkeypatch, 1.0, 1.0)["risk_eur"]
    assert _run(monkeypatch, 0.75, 2.0)["risk_eur"] == base * 0.75
    assert _run(monkeypatch, 0.35, 2.0)["risk_eur"] == base * 0.5
    assert _run(monkeypatch, 1.0, 2.0)["risk_eur"] == base * 0.5
    assert _run(monkeypatch, 0.75, 1.0)["risk_eur"] == base * 0.75
