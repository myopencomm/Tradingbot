"""
Mode autonome : scan → entrée expert → suivi → sortie.
Le bot gère en totale autonomie un budget isolé.

- Entrée : ordre Expert achat (SL+TP sur BD) quand Playwright connecté
- Breakeven : SL relevé au PRU à +3% (vs +5% pour positions manuelles)
- Sorties : détectées via surveillance prix, exécutées par l'Expert BD
- Notifications Telegram pour chaque action
"""
import threading
import time
from datetime import datetime
import pytz

import analysis
import market
import portfolio
import prices
import bot_mode
import playwright_session

PARIS = pytz.timezone("Europe/Paris")
from config import AUTO_BREAKEVEN_PCT
BREAKEVEN_PCT = AUTO_BREAKEVEN_PCT  # trailing stop au PRU (défaut +6% — backtest 07/2026)
MAX_POSITIONS = 2     # Positions autonomes simultanées max

# ─── Budget, capacité, taille de position ───────────────────────────────────
# Ces fonctions vivent dans sizing.py : elles répondent à « ai-je le droit
# d'entrer, et pour combien ? », question que se posent aussi les scans
# présentés à l'utilisateur. C'est ce que `analysis` empruntait ici — et c'est
# ce qui faisait tourner en rond les deux modules.
import sizing
is_enabled            = sizing.is_enabled
get_budget_info       = sizing.get_budget_info
set_config            = sizing.set_config
compute_position_size = sizing.compute_position_size
entry_capacity_block  = sizing.entry_capacity_block
entry_blocked_reason  = sizing.entry_blocked_reason
MAX_POSITIONS         = sizing.MAX_POSITIONS



_entry_lock = threading.Lock()

# Tickers dont l'annulation trailing a déjà échoué + été notifiée (reset au
# redémarrage) : le cycle horaire réessaie silencieusement, sans re-spammer.
# Anti-spam fallback gain réduit : max 1 recherche toutes les 2h
_last_smallgain_ts = 0.0
SMALLGAIN_COOLDOWN = 2 * 3600

# ─── Trailing stop ──────────────────────────────────────────────────────────
# Le trailing vit dans trailing.py : entrer en position et protéger une
# position gagnante sont deux métiers, et il pesait un tiers de ce module.
# Les noms restent exposés ici — main, monitor et telegram_bot les appellent.
import trailing
tp_progress         = trailing.tp_progress
trailing_target     = trailing.trailing_target
trailing_stop_cycle = trailing.trailing_stop_cycle




# ─── Config ─────────────────────────────────────────────────────────────────







# ─── Helpers ─────────────────────────────────────────────────────────────────

# Horaires de marché : source unique dans market.py (voir son en-tête).
_is_market_open = market.any_market_open
market_open_for = market.is_open_now



# ─── Annulation des ordres d'entrée périmés ─────────────────────────────────
# Un ordre limite d'ACHAT resté non exécuté après la clôture souffre
# d'anti-sélection : il ne se remplit plus que si le cours retombe à travers la
# limite, c'est-à-dire quand la thèse momentum est déjà invalidée (cas AF.PA
# 07/2026 : limite 13.405 posée pendant que le titre montait à 14.25, remplie
# des jours plus tard à la cassure baissière → tout droit au SL, -68€).

def _cancel_bd_order(order_id: str) -> bool:
    import bourse_direct_orders as bd_orders
    try:
        res = playwright_session.run(
            lambda page, oid=order_id: bd_orders.cancel_order(page, oid),
            timeout=30,
        )
        return bool(res)
    except Exception as e:
        print(f"[Auto] cancel BD {order_id}: {e}")
        return False


def cancel_stale_entry_orders(send_fn) -> None:
    """Annule sur BD tout ordre d'entrée autonome non exécuté dont la validité
    logique (clôture du marché du titre le jour du placement) est dépassée.
    Appelé au début de chaque cycle d'entrée et par le sync horaire — un ordre
    expiré pendant une indisponibilité du bot est annulé au retour."""
    pending = portfolio.get_auto_pending_orders()
    if not pending:
        return
    if not (bot_mode.is_playwright() and playwright_session.is_connected()):
        return
    now = datetime.now(PARIS)
    for ticker, rec in list(pending.items()):
        exp = rec.get("expires_at")
        if exp:
            try:
                expired = now > datetime.fromisoformat(exp)
            except Exception:
                expired = False
        else:
            # Enregistrement d'avant cette protection : périmé si placé un jour précédent
            placed = rec.get("placed_at", "")
            expired = bool(placed) and placed[:10] < now.strftime("%Y-%m-%d")
        if not expired:
            continue
        oid = rec.get("order_id")
        if oid and _cancel_bd_order(oid):
            portfolio.clear_auto_pending_order(ticker)
            send_fn(
                f"🗑️ {ticker} : ordre d'entrée autonome EXPIRÉ annulé sur BD "
                f"(limite {rec.get('entry')} posée le {rec.get('placed_at', '?')[:10]}, "
                f"jamais exécutée). Un limite qui traîne ne se remplit que si le "
                f"momentum s'est retourné — budget libéré."
            )
        elif not oid:
            # Pas d'order_id mémorisé : le sync réconciliera si BD l'a annulé,
            # sinon annulation manuelle nécessaire.
            send_fn(
                f"⚠️ {ticker} : ordre d'entrée autonome périmé mais sans order_id "
                f"mémorisé — annule-le sur BD : /annuler_bd {ticker}"
            )


def cancel_auto_order_if_rejected(ticker: str, reason: str, send_fn=None) -> None:
    """Une validation vient de rendre EXCLUS sur `ticker` : si un ordre d'entrée
    autonome est encore en attente sur BD pour ce même titre, la thèse qui a
    motivé l'ordre est contredite → annulation immédiate (l'ordre ne doit pas
    rester à attendre une exécution par cassure baissière)."""
    base = (ticker or "").upper().split(".")[0]
    pending = portfolio.get_auto_pending_orders()
    match = next((t for t in pending if t.upper().split(".")[0] == base), None)
    if not match:
        return
    if not (bot_mode.is_playwright() and playwright_session.is_connected()):
        return
    rec = pending[match]
    oid = rec.get("order_id")
    notify = send_fn or (lambda m: print(f"[Auto] {m}"))
    if oid and _cancel_bd_order(oid):
        portfolio.clear_auto_pending_order(match)
        notify(
            f"🗑️ {match} : ordre d'entrée autonome ANNULÉ sur BD — une nouvelle "
            f"validation vient de rejeter ce titre (« {reason[:80]} »). "
            f"La thèse d'achat n'est plus valide, l'ordre ne doit pas traîner."
        )
    elif not oid:
        notify(
            f"⚠️ {match} : validation EXCLUS (« {reason[:60]} ») mais ordre autonome "
            f"en attente sans order_id — annule-le sur BD : /annuler_bd {match}"
        )


# ─── Cycle d'entrée ─────────────────────────────────────────────────────────

def degrade(served: list | None) -> list[str]:
    """Modèles autres que Claude qui ont jugé une validation ([] = tout
    Claude, ou provenance inconnue d'une opportunité d'avant le 20/11/2026)."""
    from ai_provider import CLAUDE_PROVIDERS
    return [p for p in (served or []) if p not in CLAUDE_PROVIDERS]


def _jour() -> str:
    return datetime.now(PARIS).strftime("%Y-%m-%d")


def entrees_du_jour() -> int:
    """Achats autonomes passés aujourd'hui (autonomous_config.entrees)."""
    return sum(1 for d in portfolio.get_autonomous_config().get("entrees", []) if d == _jour())


def noter_entree() -> None:
    d = portfolio.load()
    cfg = d.setdefault("autonomous_config", {})
    cfg["entrees"] = [x for x in cfg.get("entrees", []) if x >= _jour()] + [_jour()]
    portfolio.save(d)


def _blocage_silencieux(ticker: str, available: float) -> str | None:
    """Raison pour laquelle aucun achat de `ticker` n'est possible MAINTENANT,
    connue sans rien demander à BD ni à l'IA — ou None. L'opportunité reste en
    attente (la situation peut changer : vente, place US libérée) ; on ne
    l'annonce simplement pas."""
    import market
    from config import auto_buy_allowed
    if not auto_buy_allowed(ticker):
        return None          # traité à part : signalé une fois, puis retiré
    if market.is_us(ticker):
        bloc = sizing.us_slots_block()
        if bloc:
            return bloc
    try:
        q = prices.get_quote(ticker)
        px = (q.get("price") or 0) * prices.fx_to_eur(q.get("currency") or "EUR")
        if px and px > available:
            return f"une action coûte {px:.0f} € > {available:.0f} € disponibles"
    except Exception:
        pass
    try:
        import analysis
        mini = analysis.min_ligne_rentable(ticker)
        if mini > available:
            return (f"ligne rentable dès {mini:.0f} € (frais du marché) > "
                    f"{available:.0f} € disponibles")
    except Exception:
        pass
    return None


def _deal_summary(ticker: str, reason: str = "") -> str:
    """3 lignes en langage SIMPLE pour un achat auto : ce que fait l'entreprise
    + pourquoi le deal peut être gagnant. Sert quand on ne reçoit qu'un ticker
    (ex: GLE.PA) sans savoir ce que c'est. Best-effort — jamais bloquant :
    généré APRÈS le placement de l'ordre, chaîne vide si l'IA/les données échouent."""
    try:
        funds = prices.get_fundamentals(ticker) or {}
        tech  = prices.get_technicals(ticker) or {}
        name  = funds.get("name") or ticker
        thesis = ""
        try:
            thesis = (portfolio.get_entry_context(ticker) or {}).get("thesis", "") or ""
        except Exception:
            pass
        thesis = thesis or reason

        facts = []
        if funds.get("sector"):
            facts.append(f"secteur {funds['sector']}")
        if tech.get("mom_12_1") is not None:
            facts.append(f"momentum 12 mois {tech['mom_12_1']:+.0f}%")
        if tech.get("above_ma200"):
            facts.append("au-dessus de sa moyenne 200 jours (tendance haussière)")
        if tech.get("rsi") is not None:
            facts.append(f"RSI {tech['rsi']:.0f}")
        if funds.get("analyst_target"):
            facts.append(f"objectif analystes {funds['analyst_target']}")
        if any(k in funds for k in ("analyst_buy", "analyst_hold", "analyst_sell")):
            facts.append(f"avis analystes {funds.get('analyst_buy',0)} achat / "
                         f"{funds.get('analyst_hold',0)} neutre / {funds.get('analyst_sell',0)} vente")
        facts_str = " ; ".join(facts) or "momentum haussier confirmé par le filtre quantitatif"

        prompt = (
            "Tu écris pour un investisseur particulier NON expert. "
            "Exactement 3 lignes, sans jargon, sans markdown, sans préambule :\n"
            f"Ligne 1 — ce que fait {name} ({ticker}) en une phrase simple et concrète.\n"
            "Ligne 2 — pourquoi ce trade peut être gagnant, en langage simple.\n"
            "Ligne 3 — la dynamique/le contexte qui soutient la hausse, en une phrase.\n\n"
            f"Données validées : {facts_str}.\n"
            f"Thèse du filtre : {thesis[:200]}\n"
            "Chaque ligne fait moins de 120 caractères."
        )
        from ai_provider import get_provider
        return get_provider().complete_cheap(prompt, max_tokens=200).strip()
    except Exception as e:
        print(f"[Auto] deal summary {ticker}: {e}")
        return ""








def _place_order(ticker: str, entry: float, sl: float, tp: float,
                 available: float, reason: str, send_fn) -> bool:
    """
    Place un ordre Expert achat sur BD et enregistre la position.
    Retourne True si réussi. Facteur commun aux deux chemins d'entrée.
    `available` est en EUR ; `entry/sl/tp` sont dans la devise du titre —
    conversion FX appliquée pour le sizing et la rentabilité.
    """
    import lessons
    # ── Rotation US / Euronext : plafond de places US ────────────────────────
    if market.is_us(ticker):
        us_full = sizing.us_slots_block()
        if us_full:
            send_fn(f"🚫 {ticker} : achat auto annulé — {us_full}.")
            print(f"[Auto] {ticker} : {us_full}")
            return False
    quote_cur = prices._ticker_currency(ticker)
    fx  = prices.fx_to_eur(quote_cur)      # 1 unité devise → EUR
    sym = prices.currency_symbol(quote_cur)

    # ── Veto QUALITÉ D'ENTRÉE — les leçons appliquées, pas seulement lues ────
    # Dernier point de passage commun aux deux chemins d'entrée : c'est ici que
    # les défauts que le post-mortem sait nommer après la perte (volume sous la
    # moyenne, achat après une envolée d'un mois) doivent bloquer l'ordre.
    # Un rappel dans le prompt ne suffit pas — AGRO est passé avec les deux.
    tech_sizing = prices.get_technicals(ticker) or {}
    veto_quality = lessons.entry_quality_veto(tech_sizing)
    if veto_quality:
        send_fn(f"🚫 {ticker} : achat auto annulé — {veto_quality}.\n"
                f"Garde-fou qualité d'entrée (leçons des trades passés).")
        print(f"[Auto] {ticker} : veto qualité d'entrée — {veto_quality}")
        return False

    plan = compute_position_size(ticker, entry, sl, available, send_fn=send_fn)
    if plan["veto"]:
        send_fn(f"🚫 {ticker} : {plan['veto']}")
        return False
    qty = plan["qty"]
    if qty < 1:
        send_fn(f"🚫 {ticker} : {plan['reason']}")
        return False
    entry_eur = plan["entry_eur"]
    cost_eur = round(qty * entry_eur, 2)

    # ── Garde rentabilité : les frais A/R ne doivent pas manger le gain visé ──
    # Frais RÉELS de la place ET de la taille : courtage par tranches, plus la
    # TTF française (0.4% à l'achat) et la commission de change (0.08%) — sur
    # une grande valeur française la TTF pèse plus lourd que le courtage.
    from config import (roundtrip_fee, min_gain_fee_ratio, brokerage_fee,
                        is_foreign_currency, _ttf_liable, FX_COMMISSION_RATE, TTF_RATE)
    roundtrip  = roundtrip_fee(ticker, cost_eur)
    gain_ratio = min_gain_fee_ratio(ticker)
    gross_tp_eur = qty * (tp - entry) * fx
    if gross_tp_eur <= 0 or gross_tp_eur < roundtrip * gain_ratio:
        detail = [f"courtage {2 * brokerage_fee(ticker, cost_eur):.2f}€"]
        if is_foreign_currency(ticker):
            detail.append(f"change {2 * cost_eur * FX_COMMISSION_RATE:.2f}€")
        if _ttf_liable(ticker):
            detail.append(f"TTF {cost_eur * TTF_RATE:.2f}€")
        send_fn(
            f"🚫 {ticker} : achat auto annulé — gain visé {gross_tp_eur:.0f}€ trop faible "
            f"vs frais A/R {roundtrip:.2f}€ ({' + '.join(detail)}, seuil {gain_ratio:.0f}×). "
            f"Position trop petite pour rentabiliser les frais."
        )
        print(f"[Auto] {ticker} : gain {gross_tp_eur:.0f}€ < {roundtrip*gain_ratio:.0f}€ — skip frais")
        return False
    net_tp = gross_tp_eur - roundtrip

    # ── Sortie par stop suiveur : TP de l'ordre BD posé LOIN ─────────────────
    # Le TP de l'analyse reste le critère d'entrée (gain visé vs frais, R/R),
    # mais il ne plafonne plus le gain : sur BD, la limite de vente est mise à
    # +TRAIL_FAR_TP_PCT %, et c'est le stop suiveur (trailing.py) qui sort.
    from config import trail_exit_active, TRAIL_FAR_TP_PCT, TRAIL_ATR_MULT
    objectif_ia = tp
    if trail_exit_active():
        import ticks
        far = entry * (1 + TRAIL_FAR_TP_PCT / 100)
        tp = ticks.round_to_tick(far, ticks.tick_for(far, quote_cur), "down")

    # Filet de sécurité boucle d'apprentissage : AUCUN ordre autonome ne part
    # sans contexte d'entrée mémorisé. Si aucun chemin amont ne l'a capturé,
    # on enregistre au minimum les indicateurs techniques du moment — sinon le
    # post-mortem à la clôture est aveugle ("perte sans signal d'alerte" à tort).
    # `tech_sizing` n'était défini NULLE PART dans cette fonction : chaque
    # passage levait un NameError avalé par l'except, donc le filet ne capturait
    # jamais rien (BAC, clos le 14/09/2026 : « leçon inexploitable »).
    # `capture_entry_context` complète aussi un contexte de scan avec la
    # distance SL réelle, inconnue au moment de la décision.
    lessons.capture_entry_context(
        ticker, source="autonome (capture filet de sécurité)",
        thesis=(reason or "")[:150], entry=entry, sl=sl, tp=tp)

    fx_note = f" (≈{cost_eur:.0f}€ au taux {sym}→€ {fx:.3f})" if quote_cur != "EUR" else ""
    print(f"[Auto] Entrée : {ticker} {qty}t @ {entry}{sym} SL={sl} TP={tp} ({quote_cur}, coût {cost_eur:.0f}€)")
    send_fn(
        f"🤖 MODE AUTONOME — Entrée en cours\n"
        f"{ticker} | {qty} titre{'s' if qty > 1 else ''} @ {entry}{sym}\n"
        f"SL : {sl}{sym} ({(entry - sl) / entry * 100:.1f}%) | "
        + (f"Objectif de l'analyse : {objectif_ia}{sym} "
           f"(+{(objectif_ia - entry) / entry * 100:.1f}%) — non plafonnant : sortie par "
           f"stop suiveur {TRAIL_ATR_MULT:.0f} ATR sous le plus haut, TP BD posé à "
           f"{tp}{sym} (+{TRAIL_FAR_TP_PCT:.0f}%)\n" if tp != objectif_ia else
           f"TP : {tp}{sym} (+{(tp - entry) / entry * 100:.1f}%)\n")
        + f"Coût : {qty * entry:.0f}{sym}{fx_note} | Gain net à l'objectif ≈ +{net_tp:.0f}€ "
        f"(frais {roundtrip:.2f}€) | {reason}"
        + (f"\n💰 Taille portée de {plan['swept_from']} à {qty} titres : le "
           f"reliquat de cash ne pouvait financer aucun autre trade. "
           f"Perte au SL si touché ≈ -{qty * (entry - sl) * fx:.0f}€."
           if plan.get("swept_from") else "")
    )
    cost = cost_eur

    try:
        import bourse_direct_orders as bd_orders

        order_data = playwright_session.run(
            lambda page, t=ticker, q=qty, e=entry, s=sl, tp_=tp:
                bd_orders.create_expert_buy_order(page, t, q, e, s, tp_, "max"),
            timeout=30,
        )
        if not order_data and tp != objectif_ia:
            # BD a pu refuser une limite de vente aussi lointaine : on ne perd
            # pas l'achat pour ça — repli sur l'objectif de l'analyse, le stop
            # suiveur restant actif tant que le TP n'est pas touché.
            print(f"[Auto] {ticker} : TP lointain {tp} refusé "
                  f"({bd_orders._last_raw.get('status')}) — repli sur {objectif_ia}")
            send_fn(f"ℹ️ {ticker} : BD refuse le TP lointain ({tp}{sym}) — ordre "
                    f"reposé avec l'objectif de l'analyse ({objectif_ia}{sym}).")
            tp = objectif_ia
            order_data = playwright_session.run(
                lambda page, t=ticker, q=qty, e=entry, s=sl, tp_=tp:
                    bd_orders.create_expert_buy_order(page, t, q, e, s, tp_, "max"),
                timeout=30,
            )
        if not order_data:
            raw    = bd_orders._last_raw
            status = raw.get("status", "?")
            data   = raw.get("data", {}) or {}
            # BD renvoie son motif dans `message` — et c'est SOUVENT la seule
            # chose utile. On ne lisait que `fields`, si bien que « Cette valeur
            # n'est plus négociable sur les US et CANADA » restait dans le log
            # pendant que Telegram affichait un « HTTP 403 » nu (DSGN,
            # 14/09/2026 : rejet incompréhensible côté utilisateur).
            message = (data.get("message") or "").strip()
            detail  = f" — {message}" if message else ""
            try:
                fields = data.get("fields") or {}
                if fields:
                    detail += " — " + "; ".join(
                        f"{k}: {v[0] if isinstance(v, list) else v}"
                        for k, v in fields.items())
            except Exception:
                pass
            # Valeur retirée du périmètre BD : la mémoriser, sinon elle
            # remonte au scan suivant et repaie une validation IA complète
            # pour se faire refuser à l'identique.
            bloquee = False
            try:
                import bd_blocklist
                bloquee = bd_blocklist.ajouter(ticker, message)
            except Exception as e:
                print(f"[Auto] blocklist {ticker} : {e}")
            if bloquee:
                send_fn(
                    f"🚫 {ticker} : refusé par BD — {message}\n"
                    f"Valeur retirée des prochains scans "
                    f"({bd_blocklist.DUREE_JOURS} j). Le cycle continue sur le "
                    f"candidat suivant."
                )
                return False
            send_fn(
                f"⚠️ {ticker} : ordre rejeté par BD (HTTP {status}){detail}\n"
                f"Commande manuelle :\n"
                f"/ordre acheter {ticker} {qty} expert {entry} {sl} {tp}"
            )
            return False

        # Prix ré-arrondis au pas de cotation par le retry BD (SL haussé, TP baissé)
        adj = order_data.get("_adjusted") or {}
        if adj:
            entry = adj.get("limit") or entry
            sl    = adj.get("stop_loss") or sl
            tp    = adj.get("take_profit") or tp
            send_fn(
                f"ℹ️ {ticker} : prix ajustés au pas de cotation BD → "
                f"entrée {entry}{sym} | SL {sl}{sym} | TP {tp}{sym}"
            )

        order_id = order_data.get("id") or order_data.get("order_id")
        if not order_id:
            send_fn(f"⚠️ {ticker} : order_id manquant")
            return False
        # ── LES IDS DES PROTECTIONS SONT ICI, ET NULLE PART AILLEURS ────────
        # `children` de la réponse /order/create porte les ids des deux jambes
        # SL et TP de l'Expert. C'est la SEULE occasion de les obtenir : une
        # fois l'achat exécuté, ni la page portefeuille (qui n'expose que le
        # parent) ni le carnet legacy (qui ignore les protections d'achat) ne
        # les montrent. Ne pas les capturer condamnait la position à garder son
        # stop d'origine à vie — NVDA, figé du 03 au 05/08/2026.
        # Capture réseau du 05/08 : l'annulation manuelle poste exactement
        # {"order_id": "<id enfant>"} sur /order/cancel — le même endpoint que
        # le bot utilise déjà. Il ne manquait que l'id.
        children = [c for c in (order_data.get("children") or []) if c]
        if children:
            print(f"[Auto] {ticker} : protections enfants {children}")

        conf = playwright_session.run(
            lambda page, oid=order_id: bd_orders.confirm_order_auto(page, oid, True),
            timeout=30,
        )
        if not conf:
            raw = bd_orders._last_raw.get("data", {}) or {}
            msg = raw.get("message", "?")
            if "couverture" in msg.lower():
                send_fn(
                    f"⚠️ {ticker} : refusé par BD — {msg}\n"
                    f"Le cash ({portfolio.get_cash():.2f}€) ne couvre pas "
                    f"{qty} titres + frais avec la marge exigée par BD. Rien "
                    f"n'est parti au marché.\n"
                    f"Commande manuelle avec un titre de moins :\n"
                    f"/ordre acheter {ticker} {qty - 1} expert {entry} {sl} {tp}"
                )
                return False
            send_fn(
                f"⚠️ {ticker} : confirmation échouée ({msg})\n"
                f"Commande manuelle :\n"
                f"/ordre acheter {ticker} {qty} expert {entry} {sl} {tp}"
            )
            return False

        # PAS de position tant que l'ordre n'est pas EXÉCUTÉ (incident 07/07 :
        # position créée à la confirmation → confondue avec une exécution).
        # On enregistre un ordre en attente : il compte dans le budget engagé,
        # et le sync créera la position (flag autonome) à l'exécution réelle.
        # order_id + expires_at : un ordre d'entrée non exécuté à la clôture du
        # marché du titre sera ANNULÉ AUTO (cancel_stale_entry_orders) — un
        # limite qui traîne ne se remplit que si le momentum s'est retourné.
        noter_entree()
        portfolio.add_auto_pending_order(
            ticker, qty, round(entry, 4), round(sl, 4), round(tp, 4),
            order_id=order_id,
            expires_at=portfolio.market_close_expiry(ticker).isoformat(),
            protection_ids=children,
        )

        import tg as _tg
        blurb = "" if _tg.silencieux() else _deal_summary(ticker, reason)
        blurb_block = f"\n\n💡 EN BREF\n{blurb}" if blurb else ""
        send_fn(
            f"✅ ORDRE AUTONOME PLACÉ SUR BD\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"{ticker} | {qty} titre{'s' if qty > 1 else ''} @ {entry}{sym} (limite)\n"
            f"SL : {sl}{sym} | TP : {tp}{sym}\n"
            f"Coût : {cost:.0f}€ | Budget auto restant : {available - cost:.0f}€\n"
            f"Position créée automatiquement à l'exécution (sync)."
            + blurb_block
        )
        # Sync silencieux différé : aligne portefeuille + cash si l'ordre
        # est exécuté immédiatement (limite au cours).
        try:
            import sync_engine
            sync_engine.schedule_post_order_sync()
            # ...et on revient VÉRIFIER que BD n'a pas rejeté l'ordre après
            # l'avoir accepté (cas RTX, 18/08/2026).
            sync_engine.schedule_order_verification(order_id, ticker, send_fn)
        except Exception as e:
            print(f"[Auto] post-order sync : {e}")
        return True

    except Exception as e:
        send_fn(f"⚠️ Entrée autonome {ticker} : {e}")
        print(f"[Auto] _place_order error {ticker}: {e}")
        return False


def run_entry_cycle(send_fn) -> None:
    """
    Cherche une opportunité et entre en position.

    CHEMIN 1 (prioritaire) : opportunités validées par le briefing ou /scan du jour.
      → Même analyse complète (news, graphique, web) que ce que tu reçois dans Telegram.
      → Vérifie que le cours actuel est toujours proche de l'entrée conseillée (±3%).

    CHEMIN 2 (fallback) : scan quantitatif propre sur SCAN_UNIVERSE.
      → Utilisé uniquement si aucune opportunité en attente n'est exploitable.

    Conditions communes : mode autonome activé + Playwright connecté + marché ouvert + budget dispo.
    """
    if not is_enabled():
        return
    if not _is_market_open():
        print("[Auto] Marché fermé — pas d'entrée")
        return
    if not bot_mode.is_playwright() or not playwright_session.is_connected():
        print("[Auto] Playwright non connecté — entrée impossible")
        playwright_session.alerter_si_deconnecte()
        return

    if not _entry_lock.acquire(blocking=False):
        print("[Auto] Cycle d'entrée déjà en cours — skip")
        return

    try:
        # Purge d'abord les ordres d'entrée périmés : libère le budget engagé
        # et supprime le risque d'exécution par anti-sélection.
        try:
            cancel_stale_entry_orders(send_fn)
        except Exception as e:
            print(f"[Auto] cancel stale orders: {e}")

        cfg      = portfolio.get_autonomous_config()
        max_pos  = cfg.get("max_positions", MAX_POSITIONS)
        auto_pos = portfolio.get_autonomous_positions()
        auto_pending = portfolio.get_auto_pending_orders()

        # Les ordres en attente comptent comme des positions (fonds réservés)
        if len(auto_pos) + len(auto_pending) >= max_pos:
            print(f"[Auto] Max positions atteint ({len(auto_pos)} positions "
                  f"+ {len(auto_pending)} ordres en attente / {max_pos})")
            return

        # Au plus AUTO_MAX_ENTRIES_PER_DAY achats autonomes par jour (14/10/2026 :
        # KRT puis DGII, issus du même scan, à quelques minutes d'écart — deux
        # paris corrélés pris d'un coup, 80 % du fonds sur deux titres US).
        from config import AUTO_MAX_ENTRIES_PER_DAY
        if entrees_du_jour() >= AUTO_MAX_ENTRIES_PER_DAY:
            print(f"[Auto] {AUTO_MAX_ENTRIES_PER_DAY} achat(s) autonome(s) déjà passé(s) "
                  f"aujourd'hui — suivant demain")
            return

        budget_info = get_budget_info()
        # Plafonné au cash RÉEL (synchronisé depuis BD) : les fonds réservés
        # par des ordres d'achat encore en attente ne sont pas réengageables —
        # le budget théorique seul ne les voit pas (ils ne sont pas des positions).
        available = min(budget_info["available"], portfolio.get_cash())
        if available < 50:
            print(f"[Auto] Budget insuffisant ({available:.0f}€ — "
                  f"budget {budget_info['available']:.0f}€, cash {portfolio.get_cash():.0f}€)")
            return

        all_pos = portfolio.load().get("positions", {})
        held    = {v.get("ticker", "").upper() for v in all_pos.values()}
        held   |= set(auto_pending.keys())  # pas de doublon sur un ordre en attente

        # ── Chemin 1 : opportunités validées par le briefing / scan ──────────
        pending = portfolio.get_pending_opportunities()
        if pending:
            print(f"[Auto] {len(pending)} opportunité(s) en attente du briefing/scan")
            # Résumé du cycle : ce qui va être tenté et ce qui attend son marché
            statuses, actionable = [], False
            for opp in pending:
                t = opp["ticker"]
                if t.upper() in held:
                    continue
                # Rien ne peut se passer pour ce titre (places US pleines, cash
                # sous le prix d'une action ou sous la ligne rentable) : pas
                # d'annonce. Le message partait à chaque cycle pour AAPL/GOOGL
                # avec 290 € de cash et 3/2 places US (01/10/2026), puis
                # l'achat échouait en silence dans le log.
                if _blocage_silencieux(t, available):
                    continue
                if market_open_for(t):
                    statuses.append(f"• {t} [{opp.get('source', '?')}] — marché ouvert, évaluation")
                    actionable = True
                else:
                    open_at = "15h35" if "." not in t else "9h05"
                    statuses.append(f"• {t} [{opp.get('source', '?')}] — attend l'ouverture ({open_at} Paris)")
            if actionable and statuses:
                send_fn("🤖 Cycle d'entrée auto — opportunités en attente :\n" + "\n".join(statuses))
            for opp in pending:
                ticker = opp["ticker"]
                if ticker.upper() in held:
                    portfolio.clear_pending_opportunity(ticker)
                    continue

                # Marché du TITRE ouvert ? (un ticker US ne se trade qu'à partir
                # de 15h35 Paris — BD rejette sinon). L'opportunité RESTE en
                # attente : le prochain cycle réessaiera quand le marché ouvre.
                if not market_open_for(ticker):
                    print(f"[Auto] {ticker} : marché fermé pour ce titre — "
                          f"opportunité conservée pour le prochain cycle")
                    continue

                raison = _blocage_silencieux(ticker, available)
                if raison:
                    print(f"[Auto] {ticker} : {raison} — opportunité conservée")
                    continue

                # Marché hors AUTO_BUY_MARKETS : repéré par le scan mondial,
                # mais aucun ordre n'y a encore été vérifié en réel sur BD.
                from config import auto_buy_allowed
                if not auto_buy_allowed(ticker):
                    send_fn(f"🌍 {ticker} : validé par l'analyse, mais l'achat "
                            f"automatique n'est pas activé sur ce marché.\n"
                            f"À passer à la main si tu le veux :\n"
                            f"/ordre acheter {ticker} <qté> expert "
                            f"{opp.get('entry')} {opp.get('sl')} {opp.get('tp')}")
                    portfolio.clear_pending_opportunity(ticker)
                    continue

                # Garde-fou piloté par les données : ne pas re-rentrer sur un
                # titre qui vient de coûter une perte (< 10 jours). L'IA peut
                # le re-proposer par momentum ; les données disent d'attendre.
                import lessons
                loss = lessons.recent_loss(ticker, days=10)
                if loss:
                    send_fn(f"⏸️ {ticker} : écarté — perte récente le {loss.get('date')} "
                            f"({loss.get('pnl')}€). Cooldown 10 jours pour éviter de répéter.")
                    portfolio.clear_pending_opportunity(ticker)
                    continue

                quote = prices.get_quote(ticker)
                price = quote.get("price")
                if not price:
                    continue
                # Un cours périmé ne peut PAS servir à passer un ordre : le
                # contrôle de dérive (±3%) le comparerait à une limite calculée
                # sur une réalité vieille de plusieurs séances, et l'ordre
                # partirait à côté du marché. Ici, contrairement au suivi de
                # position, aucun repli BD n'existe (titre non détenu) — on
                # attend le prochain cycle.
                if quote.get("stale"):
                    print(f"[Auto] {ticker} : cours yfinance périmé "
                          f"({quote.get('as_of')}) — entrée reportée")
                    continue

                entry = opp["entry"]
                sl    = opp["sl"]
                tp    = opp["tp"]

                # Vérifie que le cours n'a pas trop dérivé depuis la validation
                drift = abs(price - entry) / entry
                if drift > 0.03:
                    print(f"[Auto] {ticker} : cours {price} trop loin de l'entrée {entry} "
                          f"({drift*100:.1f}% > 3%) — skip")
                    continue

                # Comparaison budget en EUR (cours converti si titre en devise)
                fx_opp = prices.fx_to_eur(quote.get("currency") or "EUR")
                if price * fx_opp > available:
                    print(f"[Auto] {ticker} : cours {price} ({price*fx_opp:.0f}€) "
                          f"> budget {available:.0f}€")
                    continue

                # ── Gate pré-achat — SOURCE DE DÉCISION UNIQUE ───────────────
                # Les opportunités court_terme viennent d'être validées à
                # l'instant (données fraîches) → passage direct. Les autres
                # (briefing/scan validées il y a des heures) repassent par le
                # MÊME validate_candidate en mode confirm : mêmes règles, mêmes
                # leçons, même parsing que le scan — plus de veto sur des
                # critères divergents.
                # ── Pas d'achat autonome en mode dégradé ─────────────────────
                # 19/11/2026 : CLI claude à sa limite de 5 h → scan SWK jugé par
                # Gemini, thèse bâtie sur un « +10 % » faux, achat, puis thèse
                # cassée le lendemain matin par Claude (+4 % en réalité).
                # Seul Claude (CLI ou clé API) peut engager de l'argent : si un
                # autre modèle a jugé, l'opportunité est signalée, pas achetée.
                non_claude = degrade(opp.get("ai_served_by"))
                if non_claude:
                    send_fn(
                        f"⏸️ {ticker} : validé par {', '.join(non_claude)} (Claude "
                        f"indisponible) — pas d'achat autonome en mode dégradé.\n"
                        f"Opportunité seulement signalée. /scan quand Claude est revenu "
                        f"pour une vraie validation.")
                    portfolio.clear_pending_opportunity(ticker)
                    continue

                if opp.get("source") == "court_terme":
                    send_fn(f"⚡ {ticker} : validé à l'instant en gain réduit — passage direct à l'ordre.")
                else:
                    send_fn(f"🔍 Contrôle pré-achat autonome — {ticker}…")
                    try:
                        import analysis as _analysis
                        # Le SEUL appel qui engage de l'argent : le modèle de
                        # rôle « final » (Opus 5.5), le reste tourne sur Gemini.
                        from ai_provider import get_provider as _gp
                        res = _analysis.validate_candidate(ticker, mode="confirm",
                                                           cash=portfolio.get_cash(),
                                                           ai=_gp("final"))
                    except Exception as e:
                        send_fn(f"⚠️ {ticker} : contrôle échoué ({e}) — achat annulé par précaution")
                        portfolio.clear_pending_opportunity(ticker)
                        continue
                    non_claude = degrade(res.get("ai_served_by"))
                    if res.get("verdict") == "ACHAT" and non_claude:
                        send_fn(f"⏸️ {ticker} : contrôle pré-achat servi par "
                                f"{', '.join(non_claude)} (Claude indisponible) — achat "
                                f"autonome annulé.")
                        portfolio.clear_pending_opportunity(ticker)
                        continue
                    if res.get("verdict") != "ACHAT":
                        send_fn(
                            f"🔴 {ticker} : contrôle pré-achat = EXCLUS — achat annulé.\n"
                            f"« {res.get('reason', 'défaut disqualifiant')} »\n"
                            f"Opportunité supprimée. Lance /scan pour une nouvelle analyse."
                        )
                        portfolio.clear_pending_opportunity(ticker)
                        continue
                    preuves = "\n".join(f"  • {p}" for p in (res.get("evidence") or [])[:2])
                    send_fn(f"✅ {ticker} : contrôle pré-achat confirme ACHAT "
                            f"(conviction {res.get('conviction')}/5) — passage de l'ordre…\n"
                            f"Thèse : {res.get('thesis', '')}"
                            + (f"\nPreuves :\n{preuves}" if preuves else ""))
                    # Boucle d'apprentissage : mémorise le contexte FRAIS du
                    # contrôle (RSI/momentum au moment réel de l'achat, pas de
                    # la validation d'il y a des heures), en gardant la source
                    # d'origine. Sans ça, un trade peut se clôturer avec un
                    # contexte vide → post-mortem aveugle (cas AF.PA 07/2026).
                    try:
                        fresh_ctx = dict(res.get("context") or {})
                        if fresh_ctx:
                            fresh_ctx["source"] = opp.get("source", "briefing")
                            portfolio.set_entry_context(ticker, fresh_ctx)
                    except Exception as _cx:
                        print(f"[Auto] set_entry_context {ticker}: {_cx}")

                # Re-vérifie le prix après le research (~30-60s se sont écoulés)
                quote2 = prices.get_quote(ticker)
                price2 = quote2.get("price")
                if not price2:
                    portfolio.clear_pending_opportunity(ticker)
                    continue
                if quote2.get("stale"):
                    print(f"[Auto] {ticker} : cours yfinance périmé "
                          f"({quote2.get('as_of')}) — entrée reportée")
                    continue
                drift2 = abs(price2 - entry) / entry
                if drift2 > 0.03:
                    send_fn(
                        f"⚠️ {ticker} : prix dérivé pendant le research "
                        f"({price2} vs {entry} — {drift2*100:.1f}%) — achat annulé"
                    )
                    portfolio.clear_pending_opportunity(ticker)
                    continue

                # Limite MARCHANDE : légèrement AU-DESSUS du cours pour une
                # exécution immédiate. Une limite posée sous/au cours ne se
                # remplit que si le prix retombe dessus — c'est-à-dire quand le
                # momentum a déjà tourné (anti-sélection, cas AF.PA 07/2026).
                # Le surcoût max est de 0.3% ; l'ordre non exécuté est annulé
                # à la clôture par cancel_stale_entry_orders.
                actual_entry = round(price2 * 1.003, 3)
                source_tag   = f"[{opp.get('source','briefing')}] " + opp.get("reason", "")[:80]

                success = _place_order(ticker, actual_entry, sl, tp, available, source_tag, send_fn)
                portfolio.clear_pending_opportunity(ticker)
                if success:
                    return  # Une seule entrée par cycle

        # ── Fallback GAIN RÉDUIT ─────────────────────────────────────────────
        # Fin de cycle SANS entrée : tout a été vetoé par le research, dérivé,
        # ou attend l'ouverture de son marché. Plutôt que de finir sur "rien à
        # faire", cherche un trade COURT (TP +3-8%) sur les meilleurs candidats
        # quant dont le marché est OUVERT maintenant. Analyses complètes
        # conservées : validation IA gain réduit PUIS research pré-achat.
        global _last_smallgain_ts
        try:
            from config import SMALL_GAIN_MODE
            if not SMALL_GAIN_MODE:
                print("[Auto] Aucune opportunité exploitable — gain réduit désactivé "
                      "(SMALL_GAIN_MODE=off) : zéro trade est un résultat acceptable.")
                return
            pending_now = portfolio.get_pending_opportunities()
            has_ct = any(o.get("source") == "court_terme" for o in pending_now)
            if has_ct or time.time() - _last_smallgain_ts < SMALLGAIN_COOLDOWN:
                print("[Auto] Aucune opportunité exploitable — fallback gain réduit "
                      "déjà tenté récemment ou en attente.")
                return
            _last_smallgain_ts = time.time()

            import analysis
            regime_data = prices.get_market_regime()
            if regime_data["label"] == "CRISIS":
                print("[Auto] Régime CRISIS — pas de fallback gain réduit.")
                return
            _univ, _pre, _ = analysis.world_scan_universe()
            quant = analysis._quant_screen(
                _univ, held,
                regime_data["label"], regime_data.get("index_mom_avg", 0.0) or 0.0,
                precomputed=_pre,
            )
            quant = [c for c in quant if market_open_for(c["ticker"])]
            if not quant:
                print("[Auto] Fallback gain réduit : aucun candidat sur un marché ouvert.")
                return

            send_fn(
                "⚡ Mode auto : rien d'achetable à +10% pour l'instant "
                "(vetoé ou marché fermé) — recherche de trades courts (gain réduit)…"
            )
            opps, rej = analysis._small_gain_pass(
                analysis.get_provider(), quant, portfolio.get_cash(),
                analysis._trading_context(),
                datetime.now(PARIS).strftime("%d/%m/%Y"),
            )
            if opps:
                send_fn("⚡ OPPORTUNITÉS COURT TERME (gain réduit, 1-5 jours)\n\n"
                        + "\n\n".join(opps))
                # Nouveau cycle différé pour les traiter (le lock actuel sera libéré)
                threading.Timer(3.0, run_entry_cycle, args=(send_fn,)).start()
            else:
                msg = "⚡ Gain réduit : aucun candidat validé non plus."
                if rej:
                    msg += "\n" + "\n".join(rej)
                send_fn(msg)
        except Exception as e:
            print(f"[Auto] fallback gain réduit : {e}")

    finally:
        _entry_lock.release()


# ─── Trailing stop réel sur BD (positions auto ET manuelles) ────────────────







# ─── Surveillance des positions autonomes ────────────────────────────────────

def check_autonomous_positions(send_fn) -> None:
    """
    Appelé depuis monitor.check_positions à chaque check planifié.
    Surveille : breakeven +3%, sorties SL/TP.
    """
    auto_pos = portfolio.get_autonomous_positions()
    if not auto_pos:
        return

    # Cours et ranges récupérés AVANT de charger l'état : ces appels réseau
    # duraient plusieurs secondes ENTRE le `load()` et le `save()`, fenêtre
    # pendant laquelle toute autre écriture (un /sl, le sync horaire) était
    # ensuite écrasée par le `save()` final.
    marche = {}
    for name, pos in auto_pos.items():
        quote = prices.get_quote(pos["ticker"])
        price = portfolio.best_price(pos, quote)["price"]
        if not price:
            continue
        marche[name] = (price, prices.get_intraday_range(pos["ticker"], hours=4) or {})

    data    = portfolio.load()
    changed = False

    for name, pos in auto_pos.items():
        if name not in marche:
            continue
        price, rng = marche[name]

        entry      = pos["entry_price"]
        sl         = pos["target_low"]
        tp         = pos["target_high"]
        qty        = pos["qty"]
        change_pct = (price - entry) / entry * 100
        pnl        = (price - entry) * qty

        low4h  = rng.get("low", price)
        high4h = rng.get("high", price)

        auto_tag = "🤖"

        # Sortie SL
        if low4h <= sl and not pos.get("auto_sl_exit_notified"):
            data["positions"][name]["auto_sl_exit_notified"] = True
            changed = True
            send_fn(
                f"{auto_tag} AUTO STOP-LOSS — {name}\n"
                f"Cours touché : {price}€ ≤ SL {sl}€\n"
                f"P&L estimé : {pnl:+.0f}€\n"
                f"L'Expert BD s'est exécuté. Faire /sync pour confirmer puis /remove {name}."
            )

        # Sortie TP
        elif high4h >= tp and not pos.get("auto_tp_exit_notified"):
            data["positions"][name]["auto_tp_exit_notified"] = True
            changed = True
            send_fn(
                f"{auto_tag} AUTO TAKE-PROFIT 🎯 — {name}\n"
                f"Cours touché : {price}€ ≥ TP {tp}€\n"
                f"P&L estimé : {pnl:+.0f}€\n"
                f"L'Expert BD s'est exécuté. Faire /sync pour confirmer puis /remove {name}."
            )

        # Trailing : mêmes DEUX paliers que sur BD (trailing_target, source
        # unique). Playwright connecté → trailing_stop_cycle() modifie l'ordre
        # SUR BD ; ici on n'agit qu'en mode déconnecté (alerte + commande).
        else:
            if bot_mode.is_playwright() and playwright_session.is_connected():
                continue  # géré sur BD par trailing_stop_cycle
            from config import TRAIL_MIN_STEP_PCT
            pos = trailing.update_peak(name, pos)
            atr_pct = (prices.get_technicals(pos["ticker"]) or {}).get("atr_pct")
            target, step, step_label = trailing_target(pos, price, tp, atr_pct)
            if not target or target <= sl + entry * TRAIL_MIN_STEP_PCT / 100:
                continue
            # ⚠️ On n'écrit PAS target_low ici. Sans session BD, l'ordre n'est
            # pas replacé : `target_low` doit continuer de dire ce que BD
            # exécutera VRAIMENT, sinon /status affiche un stop qui n'existe
            # nulle part (AIR annoncé à 209.68 alors que BD tenait 205.25).
            # Le SL souhaité part en `pending_sl` jusqu'à ce que l'ordre soit
            # réellement posé — le prochain sync relira la valeur de BD.
            data["positions"][name]["pending_sl"] = round(target, 4)
            data["positions"][name]["auto_breakeven_notified"] = True
            changed = True
            if step == "suiveur":
                send_fn(
                    f"{auto_tag} STOP SUIVEUR À REMONTER — {name}\n"
                    f"{step_label}\n"
                    f"⚠️ SL PAS ENCORE POSÉ SUR BD (session déconnectée) : le "
                    f"stop actif reste {sl}. /connect, ou à la main :\n"
                    f"/ordre vendre {pos['ticker']} {qty} expert {target} {tp}"
                )
            elif step == "lock":
                send_fn(
                    f"{auto_tag} GAIN À SÉCURISER — {name}\n"
                    f"Position à {change_pct:+.1f}% au-dessus du PRU ({entry}€)\n"
                    f"{step_label}\n"
                    f"⚠️ SL PAS ENCORE POSÉ SUR BD (session déconnectée) : le "
                    f"stop actif reste {sl}. À placer pour verrouiller "
                    f"+{(target - entry) * qty:.0f}€.\n"
                    f"Passe un nouvel Expert (SL={target}€, TP={tp}€) via :\n"
                    f"/ordre vendre {pos['ticker']} {qty} expert {target} {tp}"
                )
            else:
                send_fn(
                    f"{auto_tag} AUTO BREAKEVEN — {name}\n"
                    f"Position à {change_pct:+.1f}% au-dessus du PRU ({entry}€)\n"
                    f"⚠️ SL PAS ENCORE POSÉ SUR BD (session déconnectée) : le "
                    f"stop actif reste {sl}. À placer pour garantir P&L ≥ 0.\n"
                    f"Passe un nouvel Expert (SL={entry}€, TP={tp}€) via :\n"
                    f"/ordre vendre {pos['ticker']} {qty} expert {entry} {tp}"
                )

    if changed:
        portfolio.save(data)


# ─── Enregistrement auprès d'analysis ───────────────────────────────────────
# `analysis` a besoin de DEUX actions du moteur : entrer immédiatement sur une
# opportunité qu'il vient de valider, et annuler un ordre d'entrée dont la
# thèse est contredite. Il ne nous importe pas pour autant — c'est nous qui
# venons nous déclarer, ce qui supprime le dernier cycle d'import du projet.
# Une vente vient de libérer du budget : on ne relance pas un scan complet plus
# souvent que ça (chaque scan coûte ~8 validations IA).
_RESCAN_COOLDOWN = 30 * 60
_last_rescan_ts = 0.0


def relancer_apres_vente(send_fn) -> None:
    """Une vente libère du budget — chercher où le remettre, tout de suite.

    Le sync appelait déjà le cycle d'entrée après une vente, mais celui-ci ne
    fait que CONSOMMER la file d'opportunités déjà validées. Or cette file est
    vide précisément dans ce cas : tant que les 3 emplacements sont pris, le
    briefing et le scan US sont SAUTÉS (`entry_capacity_block`) pour ne pas
    brûler des validations IA inachetables. Une vente rouvrait donc une place
    que rien n'allait remplir avant le briefing du lendemain 9h05.

    Constaté le 14/09/2026 : BAC vendu en séance US, 919€ de cash libérés,
    2 emplacements sur 3 occupés — et le moteur a répondu « Aucune opportunité
    exploitable ». Il n'avait simplement rien à examiner.

    Deux temps, du moins cher au plus cher :
      1. le cycle d'entrée (gratuit : il vide la file si elle contient
         quelque chose) ;
      2. s'il reste de la place APRÈS, un vrai scan sur le marché OUVERT —
         US en soirée, Euronext en journée.
    """
    if not (is_enabled() and bot_mode.is_playwright()
            and playwright_session.is_connected()):
        return
    threading.Thread(target=_chercher_apres_vente, args=(send_fn,),
                     daemon=True).start()


def _chercher_apres_vente(send_fn) -> None:
    global _last_rescan_ts
    try:
        run_entry_cycle(send_fn)
    except Exception as e:
        print(f"[Auto] cycle d'entrée après vente : {e}")

    # A-t-on encore de la place ? C'est l'ÉTAT qui répond, pas la valeur de
    # retour du cycle : s'il vient d'acheter, la capacité est reprise et il n'y
    # a plus rien à chercher.
    try:
        import sizing
        bloque = sizing.entry_capacity_block()
    except Exception as e:
        print(f"[Auto] capacité indisponible après vente : {e}")
        return
    if bloque:
        print(f"[Auto] après vente — pas de recherche : {bloque}")
        return

    if time.time() - _last_rescan_ts < _RESCAN_COOLDOWN:
        print("[Auto] après vente — scan déjà relancé récemment, on attend")
        return

    # Chercher là où l'on peut ACHETER maintenant. Scanner Euronext à 21h
    # produirait des candidats dont le marché rouvre demain : le cycle
    # d'entrée les écarterait un par un (`market_open_for`), ce qui est
    # exactement ce qui s'est passé le 14/09.
    import analysis
    # Rotation (24/09/2026) : pas de scan US si les places US sont prises, et
    # quand les deux séances sont ouvertes (15h30-17h30), priorité au marché
    # le moins représenté — Euronext à égalité, il coûte moins cher.
    us_ok = market.is_open_now("NVDA") and not sizing.us_slots_block()
    eu_ok = market.is_open_now("AIR.PA")
    if us_ok and eu_ok:
        n_us, n_eu = sizing.market_counts()
        us_ok = n_us < n_eu
    if us_ok:                                   # sonde : séance de Wall Street
        _last_rescan_ts = time.time()
        send_fn("💰 Vente encaissée — recherche d'un remplaçant sur le marché US…")
        analysis.scan_us_opportunities(send_fn)
    elif eu_ok:                                 # sonde : séance Euronext
        _last_rescan_ts = time.time()
        send_fn("💰 Vente encaissée — recherche d'un remplaçant sur Euronext…")
        analysis.scan_opportunities(send_fn)
    else:
        print("[Auto] après vente — aucun marché ouvert, le scan planifié prendra le relais")


def _entrer_maintenant(send_fn) -> None:
    """Entre tout de suite si le mode autonome est actif ET Playwright connecté.
    Sans ça, une opportunité validée attend le prochain check planifié."""
    if not (is_enabled() and bot_mode.is_playwright()
            and playwright_session.is_connected()):
        return
    threading.Thread(target=run_entry_cycle, args=(send_fn,), daemon=True).start()


analysis.register_autonomous(
    entry_cycle=_entrer_maintenant,
    order_rejected=cancel_auto_order_if_rejected,
    after_sale=relancer_apres_vente,
)
