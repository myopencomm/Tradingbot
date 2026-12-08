"""Session BD perdue : une alerte Telegram, qui passe le mode silencieux."""
import playwright_session as ps
import tg


def test_alerte_si_deconnecte(monkeypatch):
    import bot_mode
    monkeypatch.setattr(bot_mode, "is_playwright", lambda: True)
    monkeypatch.setattr(ps, "is_connected", lambda: False)
    monkeypatch.setattr(ps, "_derniere_alerte_deco", 0.0)
    envoyes = []
    assert ps.alerter_si_deconnecte(envoyes.append) is True
    assert "/connect" in envoyes[0]
    assert tg.est_erreur(envoyes[0])          # passe le filtre silencieux
    # pas de répétition dans les 4 h
    assert ps.alerter_si_deconnecte(envoyes.append) is False
    assert len(envoyes) == 1


def test_pas_d_alerte_si_connecte_ou_classic(monkeypatch):
    import bot_mode
    monkeypatch.setattr(ps, "_derniere_alerte_deco", 0.0)
    monkeypatch.setattr(bot_mode, "is_playwright", lambda: True)
    monkeypatch.setattr(ps, "is_connected", lambda: True)
    assert ps.alerter_si_deconnecte(lambda m: None) is False
    monkeypatch.setattr(bot_mode, "is_playwright", lambda: False)
    monkeypatch.setattr(ps, "is_connected", lambda: False)
    assert ps.alerter_si_deconnecte(lambda m: None) is False
