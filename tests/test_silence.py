"""Mode silencieux (03/12/2026) : seules les erreurs passent, résumées."""
import tg


def _setup(monkeypatch, tmp_path, silent=True, actif_il_y_a=10_000):
    monkeypatch.setattr(tg, "is_silent", lambda: silent)
    monkeypatch.setattr(tg, "_derniere_activite", tg.time.time() - actif_il_y_a)
    monkeypatch.setattr(tg, "_erreurs_envoyees", {})
    envoyes = []

    class _Envoi(list):
        def send(self, text):            # = tg.send, sans le POST HTTP
            t = tg._filtrer(text)
            if t is not None:
                self.append(t)
    return _Envoi()


def test_info_tue_erreur_resumee(monkeypatch, tmp_path):
    env = _setup(monkeypatch, tmp_path)
    env.send("🔍 SCAN OPPORTUNITÉS\nrien")
    env.send("🚨 SWK : protection annulée mais VENTE NON ENVOYÉE — position SANS STOP.\n"
            "/ordre vendre SWK 11 marche")
    assert env == ["🚨 SWK : protection annulée mais VENTE NON ENVOYÉE — position SANS STOP."
                   "\n/ordre vendre SWK 11 marche"]


def test_meme_erreur_une_fois(monkeypatch, tmp_path):
    env = _setup(monkeypatch, tmp_path)
    env.send("Erreur connexion BD : timeout 20000ms")
    env.send("Erreur connexion BD : timeout 30000ms")
    assert len(env) == 1


def test_conversation_tout_passe(monkeypatch, tmp_path):
    env = _setup(monkeypatch, tmp_path, actif_il_y_a=60)
    env.send("📊 STATUS\n5 positions")
    assert env == ["📊 STATUS\n5 positions"]


def test_mode_normal(monkeypatch, tmp_path):
    env = _setup(monkeypatch, tmp_path, silent=False)
    env.send("📊 STATUS")
    assert env == ["📊 STATUS"]


def test_etapes_totp_pas_des_erreurs():
    assert not tg.est_erreur("Formulaire TOTP détecté (0 spinbuttons, 6 inputs num).")
    assert tg.est_erreur("Code TOTP Bourse Direct ?")
    assert not tg.est_erreur("🔮 Pronostics de résultats vérifiés\n2 échecs")


def test_taches_message_seul_sautees(monkeypatch, tmp_path):
    """Les tâches qui ne produisent qu'un message ne tournent pas du tout."""
    import analysis, news_alert
    _setup(monkeypatch, tmp_path)
    appels = []
    monkeypatch.setattr(analysis, "get_provider", lambda *a, **k: appels.append(1))
    analysis.weekly_swap_analysis(lambda t: appels.append(t))
    analysis.monthly_breach_review(lambda t: appels.append(t))
    assert news_alert.news_alert_cycle(lambda t: appels.append(t)) == 0
    assert appels == []
