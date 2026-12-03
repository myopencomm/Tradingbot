import math
import os as _os
import re
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime
import pytz
import portfolio
import position_view
import prices
import research
from ai_provider import get_provider, VISION_PROMPT
from config import (TRADING_CONTEXT_PATH, MACRO_ANALYSIS_PATH,
                    DEFAULT_SL_PCT, DEFAULT_TP_PCT,
                    POSITION_BUDGET_PCT, POSITION_BUDGET_MAX,
                    roundtrip_fee, min_gain_fee_ratio, brokerage_fee,
                    is_foreign_currency, min_viable_amount,
                    FX_COMMISSION_RATE, TTF_RATE, _ttf_liable,
                    FALLBACK_TP_MIN_PCT, FALLBACK_TP_MAX_PCT,
                    RSI_ENTRY_MIN, RSI_ENTRY_MAX, RSI_HARD_MAX,
                    ATR_SL_MULT, MIN_SL_PCT, MAX_SL_PCT, MIN_RR,
                    SMALL_GAIN_MODE, EARNINGS_VETO_DAYS)

# ── Univers de scan (~150 actions Bourse Direct) ──────────────────────────────
# Le filtre quantitatif (RSI/momentum/volume) élimine les tickers invalides
# ou sans données — inutile de maintenir cette liste à la main.
#
# POURQUOI UNE LISTE FIXE (commit 5a7dc2f, 24/06/2026) : avant, l'IA inventait
# 6-10 tickers depuis sa mémoire de training — certains inexistants ou non
# traitables chez BD. La liste garantit des valeurs réelles et cotées.
#
# EXTENSION DU 29/07/2026 (+34 Euronext) : chaque ajout a été validé sur
# données réelles — technicals yfinance exploitables (RSI, momentum 12-1,
# MM200) ET liquidité médiane ≥ 2 M€ échangés/jour sur 3 mois. Le seuil de
# liquidité n'est pas cosmétique : avec ~4€ de frais aller-retour et un seuil
# de rentabilité à 5×, une valeur au spread large coûte plus que les frais
# eux-mêmes. 23 candidats ont été écartés à ce titre (micro-caps, 0.01 à
# 1.97 M€/jour). Ne PAS ajouter de ticker sans repasser ces deux tests.
SCAN_UNIVERSE = [
    # CAC 40
    "AI.PA", "AIR.PA", "ALO.PA", "BN.PA", "BNP.PA", "CA.PA", "CAP.PA",
    "CS.PA", "DG.PA", "DSY.PA", "EL.PA", "EN.PA", "ENGI.PA", "ERF.PA",
    "TTE.PA", "GLE.PA", "HO.PA", "KER.PA", "LR.PA", "MC.PA", "ML.PA",
    "MT.AS", "ORA.PA", "PUB.PA", "RI.PA", "RMS.PA", "RNO.PA", "SAF.PA",
    "SAN.PA", "SGO.PA", "STM.PA", "SU.PA", "TEP.PA", "VIE.PA", "AC.PA",
    "ACA.PA", "STLAM.PA",
    # CAC 40 / grandes capitalisations — ajoutés 29/07/2026 (absents à tort,
    # dont L'Oréal, l'un des premiers poids de l'indice)
    "OR.PA", "AKE.PA", "BVI.PA", "SW.PA", "VIV.PA", "URW.PA", "FGR.PA",
    # Euronext Paris — Midcap / SBF 120
    "AF.PA", "AMUN.PA", "BIM.PA", "DASSAV.PA", "FDJ.PA", "FR.PA",
    "GET.PA", "GTT.PA", "RXL.PA", "SEB.PA", "SFCA.PA", "UBI.PA",
    "VK.PA", "COFA.PA", "SCOR.PA", "SPIE.PA", "TFI.PA", "LI.PA",
    "TKTT.PA", "FNAC.PA", "WLN.PA", "BOL.PA", "EDEN.PA", "FLO.PA",
    "OREP.PA", "LANC.PA", "TNG.PA", "SESL.PA", "CAPP.PA",
    # Euronext Paris — SBF 120 complément (ajoutés 29/07/2026)
    "ATO.PA", "COV.PA", "DBV.PA", "ELIS.PA", "ETL.PA", "GFC.PA",
    "GNFT.PA", "IPN.PA", "IPS.PA", "MF.PA", "NEX.PA", "RCO.PA",
    "RUI.PA", "SESG.PA", "SOI.PA", "SOP.PA", "TE.PA", "VCT.PA",
    # Euronext Amsterdam
    "ASML.AS", "INGA.AS", "PHIA.AS", "UNA.AS", "ADYEN.AS", "HEIA.AS",
    "NN.AS", "AKZA.AS", "WKL.AS",
    # Euronext Amsterdam — complément (ajoutés 29/07/2026)
    "AD.AS", "ASM.AS", "BESI.AS", "DSFIR.AS", "KPN.AS", "RAND.AS",
    # Euronext Bruxelles
    "UCB.BR", "ABI.BR", "SOLB.BR", "GBLB.BR",
    # Euronext Bruxelles — complément (ajoutés 29/07/2026)
    "AGS.BR", "KBC.BR", "PROX.BR",
    # US — Tech
    "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA",
    "AMD", "QCOM", "NFLX", "CRM", "ORCL", "INTC", "MU",
    # US — Finance
    "JPM", "GS", "V", "MA", "BAC",
    # US — Pharma / Santé
    "JNJ", "PFE", "ABBV", "LLY", "MRK", "AMGN",
    # US — Énergie / Défense / Industrie
    "XOM", "CVX", "RTX", "LMT", "BA", "NOC",
    # US — Conso / Autre
    "COST", "WMT", "DIS", "PYPL", "SBUX",
]

PARIS = pytz.timezone("Europe/Paris")

# ─── Contexte des prompts ───────────────────────────────────────────────────
# Ces briques FABRIQUENT du texte à partir de données locales ; ce module-ci
# ORCHESTRE les appels IA. Deux métiers, deux fichiers. Les noms restent
# exposés ici : une quinzaine d'appelants les utilisent.
import prompt_context
_earnings_note       = prompt_context._earnings_note
_lessons_block       = prompt_context._lessons_block
_entry_ctx           = prompt_context._entry_ctx
_strip_markdown      = prompt_context._strip_markdown
_trading_context     = prompt_context._trading_context
_macro_summary       = prompt_context._macro_summary
_macro_context       = prompt_context._macro_context
_portfolio_snapshot  = prompt_context._portfolio_snapshot
_breach_warning      = prompt_context._breach_warning
_parse_verdict       = prompt_context._parse_verdict
_regime_instructions = prompt_context._regime_instructions









# ─── Points d'ancrage du moteur autonome ────────────────────────────────────
# `analysis` n'importe PAS `autonomous_engine` : c'est le moteur qui vient
# s'enregistrer ici, à son propre import. Les deux modules s'importaient
# mutuellement — chacun contournant par un import différé au fond d'une
# fonction, ce qui rendait le graphe de dépendances illisible.
#
# Hooks non posés (moteur jamais importé) = comportement inchangé : le mode
# autonome n'est simplement pas là pour réagir.
_hook_entry_cycle = None      # callable(send_fn) — entrer maintenant
_hook_order_rejected = None   # callable(ticker, raison) — thèse contredite
_hook_after_sale = None       # callable(send_fn) — une vente a libéré du budget


def register_autonomous(entry_cycle=None, order_rejected=None,
                        after_sale=None) -> None:
    """Appelé par `autonomous_engine` au moment de son import.

    Cette indirection n'est pas de la décoration : `autonomous_engine` importe
    `sync_engine`, donc `sync_engine` ne peut pas l'importer en retour — le
    graphe d'imports est vérifié sans cycle par les tests. Le hook est le seul
    chemin praticable dans ce sens.
    """
    global _hook_entry_cycle, _hook_order_rejected, _hook_after_sale
    if entry_cycle:
        _hook_entry_cycle = entry_cycle
    if order_rejected:
        _hook_order_rejected = order_rejected
    if after_sale:
        _hook_after_sale = after_sale


def _trigger_after_sale(send_fn) -> None:
    """Une vente vient d'être détectée : réinvestir sans attendre le briefing."""
    try:
        if _hook_after_sale:
            _hook_after_sale(send_fn)
    except Exception as e:
        print(f"[Auto après vente] {e}")


def _trigger_autonomous(send_fn) -> None:
    """Si le mode autonome est actif + Playwright connecté, entre immédiatement
    sur les opportunités validées à l'instant, sans attendre le check planifié."""
    try:
        if _hook_entry_cycle:
            _hook_entry_cycle(send_fn)
    except Exception as e:
        print(f"[Auto trigger] {e}")


_SL = f"{DEFAULT_SL_PCT:.0f}"
_TP = f"{DEFAULT_TP_PCT:.0f}"

# Empêche deux scans simultanés (le scan est lourd : web + vision IA × 8 candidats).
# Deux scans concurrents doublent la charge réseau et peuvent se figer mutuellement.
_scan_lock = threading.Lock()

# Validation IA du scan par vagues (03/11/2026) : avant, seul le top 8 du
# filtre était analysé — 45 titres passaient, 8 étaient refusés (résultats
# imminents, résistance…) et le scan concluait « aucune opportunité » sans
# regarder les 37 autres. Désormais, tant qu'aucun ACHAT n'est trouvé, on
# descend dans le classement, dans la limite d'un nombre d'analyses IA et
# d'un temps (le scan US planifié a un budget de job).
SCAN_FIRST_WAVE = int(_os.getenv("SCAN_FIRST_WAVE", "6"))
# 23/11/2026 : 48 → 6. Une analyse IA (recherche web + graphique + verdict,
# Opus via la CLI) coûte ≈ 1,5 % de la limite 5 h de l'abonnement ; 27 par scan
# en prenaient ≈ 40 %. Les garde-fous quantitatifs passent désormais AVANT
# l'IA (_pre_veto) : les 6 analyses portent sur de vrais candidats.
SCAN_MAX_AI = int(_os.getenv("SCAN_MAX_AI", "6"))
SCAN_TIME_BUDGET_S = int(_os.getenv("SCAN_TIME_BUDGET_S", "1560"))


def _pre_veto(ticker: str, today: date | None = None) -> str | None:
    """Motif d'exclusion connu SANS l'IA, ou None. Mêmes règles que
    validate_candidate, appliquées avant la recherche web et l'IA (≈ 30 s à
    4 min par titre) : un candidat qui publie dans moins de
    EARNINGS_VETO_DAYS jours, ou dont le cours dépasse l'objectif moyen des
    analystes, ou qu'un garde-fou quantitatif (RSI, MM200, ATR) exclut, serait
    refusé quoi qu'il arrive."""
    funds = prices.get_fundamentals(ticker) or {}
    today = today or datetime.now(PARIS).date()
    ne = funds.get("next_earnings")
    if ne:
        try:
            jours = (date.fromisoformat(ne[:10]) - today).days
            if 0 <= jours < EARNINGS_VETO_DAYS:
                return f"résultats le {ne[8:10]}/{ne[5:7]} (dans {jours} j)"
        except ValueError:
            pass
    # Garde-fous QUANTITATIFS de validate_candidate, appliqués AVANT l'IA
    # (23/11/2026) : ils excluent le titre quel que soit le verdict de Claude,
    # inutile de payer recherche web + graphique + verdict pour l'apprendre.
    # Au scan US du 20/11, 20 des 27 analyses IA finissaient sur l'un d'eux
    # (le screen en régime CORRECTION ne filtre ni l'ATR ni la MM200) —
    # ≈ 40 % de la limite 5 h de la CLI claude par scan.
    tech = prices.get_technicals(ticker) or {}
    rsi, atr = tech.get("rsi"), tech.get("atr_pct")
    if rsi is not None and rsi > RSI_HARD_MAX:
        return f"surchauffe (RSI {rsi} > {RSI_HARD_MAX:.0f})"
    if tech.get("above_ma200") is False:
        return "cours sous la MM200"
    if atr and ATR_SL_MULT * atr > MAX_SL_PCT:
        return f"trop volatil ({ATR_SL_MULT:.0f}×ATR = {ATR_SL_MULT * atr:.1f}% > {MAX_SL_PCT:.0f}%)"
    tgt = funds.get("analyst_target")
    n_an = sum(funds.get(k, 0) or 0 for k in ("analyst_buy", "analyst_hold", "analyst_sell"))
    if tgt and n_an >= MIN_ANALYSTES_OBJECTIF:
        price = (prices.get_quote(ticker) or {}).get("price")
        if price and price > tgt:
            return f"cours au-dessus de l'objectif moyen de {n_an} analystes ({price} > {tgt})"
    return None

TRADER_SYSTEM = f"""Tu es un expert trader actif sur tous les marchés accessibles via Bourse Direct (France).
Compte-titres ordinaire (CTO), horizon swing/momentum : semaines à quelques mois —
on laisse courir les gagnants, on coupe vite les perdants. Pas de levier.
Règles strictes :
- STOP-LOSS technique : sous le dernier support, ≈ 2×ATR sous l'entrée
  (l'ATR 14j est fourni), jamais plus de {MAX_SL_PCT:.0f}% ni moins de {MIN_SL_PCT:.0f}%.
- TAKE-PROFIT : minimum {MIN_RR:.1f}× la distance du SL (ratio risque/rendement),
  objectif type +{_TP}%. +{_TP}% est un MINIMUM, pas un plafond : si le potentiel
  le justifie, vise plus haut — indique TOUJOURS le TP exact en prix ET en %.
Univers : Euronext Paris/Growth, Euronext Amsterdam/Bruxelles, NYSE, NASDAQ, LSE, Xetra — tout ce qu'on peut acheter sur Bourse Direct.
Priorité au meilleur rapport risque/rendement, peu importe le marché."""

ANALYSIS_RULES = f"""
RÈGLES D'ANALYSE CRITIQUE — à appliquer AVANT tout signal ACHAT :
- STRATÉGIE DE FOND (validée par la recherche académique) : on achète la FORCE
  ÉTABLIE (momentum 12 mois hors dernier mois positif, cours > MM200) au moment
  d'un REPLI SAIN — jamais la surchauffe du mois en cours. Le momentum 1 mois
  seul S'INVERSE statistiquement : un titre qui vient de faire +15% sur le mois
  avec RSI > {RSI_HARD_MAX:.0f} est un MAUVAIS point d'entrée, pas un signal d'achat.
- RSI : survente = RSI < 30. Zone d'ENTRÉE saine : {RSI_ENTRY_MIN:.0f}-{RSI_ENTRY_MAX:.0f}
  (pullback dans une tendance haussière au-dessus de la MM200).
  RSI > {RSI_HARD_MAX:.0f} : PAS de nouvelle entrée — attendre le repli (réversion
  court terme documentée). Ce seuil est appliqué aussi par un garde-fou
  quantitatif indépendant de ton verdict.
  Ne jamais parler de « survente relative » pour un RSI à 40-50.
- MM200 : cours sous la MM200 = tendance long terme non confirmée → EXCLUS
  (sauf mission CORRECTION explicite avec force relative).
- COUTEAU QUI TOMBE : si perf 1 an < -30% OU cours à moins de +15% du plus bas
  52 semaines → risque HIGH obligatoire, et ACHAT uniquement avec un catalyseur
  de RETOURNEMENT précis et daté. Des résultats trimestriels ordinaires ne
  suffisent PAS à retourner un titre en chute.
- OBJECTIFS ANALYSTES : cibles à 12 mois, souvent EN RETARD après une forte
  baisse (les analystes abaissent progressivement). Ne JAMAIS utiliser un
  objectif analyste comme TP ni comme preuve d'upside court terme — mention
  indicative uniquement.
- SL : technique, sous le dernier support, ≈ {ATR_SL_MULT:.0f}×ATR sous l'entrée,
  borné {MIN_SL_PCT:.0f}-{MAX_SL_PCT:.0f}%. Si {ATR_SL_MULT:.0f}×ATR dépasse {MAX_SL_PCT:.0f}%,
  le titre est trop volatil pour la taille de compte → EXCLUS.
- TP : minimum {MIN_RR:.1f}× la distance du SL, atteignable dans l'horizon du
  trade (semaines à quelques mois). Plafond +{2 * DEFAULT_TP_PCT:.0f}% sauf événement
  binaire daté (OPA en cours, décision FDA). Une mégacap ne fait pas +50% sur
  des résultats trimestriels.
- OPA / OFFRE DE RACHAT — RÈGLE ABSOLUE : si une OPA, offre de rachat ou fusion
  est en cours à un prix P, le cours ne peut PHYSIQUEMENT pas dépasser P (sauf
  surenchère). Le TP DOIT être ≤ P. Si le spread (P − cours_actuel) / cours_actuel
  est inférieur au TP minimum requis (+{_TP}%) → EXCLUS OBLIGATOIRE, sans exception.
  Exemple : OPA à 15.60€, cours 15.35€ → spread +1.6% → EXCLUS (min +{_TP}% requis).
  Une OPA n'est PAS un catalyseur haussier au-delà du prix d'offre — c'est un plafond dur.
  Si la recherche web mentionne une OPA, une acquisition, un rachat ou un "takeover bid"
  sur ce titre → vérifier immédiatement le prix d'offre avant tout autre raisonnement.
- CATALYSEUR : l'absence de catalyseur daté n'est PAS un motif d'exclusion —
  le momentum 12 mois + tendance MM200 EST la thèse. Mais un événement binaire
  IMMINENT (résultats dans moins de {EARNINGS_VETO_DAYS} jours, décision
  réglementaire datée) sur une position swing = risque HIGH, à signaler.
  Au-delà de {EARNINGS_VETO_DAYS} jours, des résultats ne justifient PAS un veto.
- SENTIMENT SOCIAL : signal d'appoint — jamais un argument principal d'achat.
"""

# Directive injectée dans les prompts de validation. Le candidat a passé un
# filtre quantitatif (momentum 12-1 + MM200 + zone RSI saine) — nécessaire,
# PAS suffisant : le backtest de juillet 2026 a montré que ce filtre seul n'a
# pas d'edge robuste. Jusqu'au 01/10/2026 la directive disait « si tu hésites,
# dis ACHAT » : l'IA ne faisait que chercher des défauts, et validait 8
# candidats sur 8 sans rien savoir d'eux (KBC.BR). La charge de la preuve est
# désormais sur l'ACHAT, et thesis_gate la vérifie dans le code.
SCREEN_DIRECTIVE = f"""
CADRE DE DÉCISION — ce candidat a passé le filtre quantitatif validé par la
recherche : momentum 12 mois (hors dernier mois) positif, cours > MM200, RSI
en zone d'entrée {RSI_ENTRY_MIN:.0f}-{RSI_ENTRY_MAX:.0f} (pullback, pas surchauffe).
Ce filtre est NÉCESSAIRE MAIS PAS SUFFISANT : seul, il n'a pas d'edge
démontré. Un ACHAT exige une thèse SPÉCIFIQUE à cette société, appuyée sur
les DONNÉES fournies ci-dessous (news, recherche web, catalyseurs, analystes).
La charge de la preuve est sur l'ACHAT : sans au moins deux faits concrets
tirés de ces données qui expliquent pourquoi CE titre devrait monter MAINTENANT,
la réponse est EXCLUS — « information insuffisante ». Des pages de navigation,
des titres de rubriques ou un agenda vide ne sont PAS des informations.

NE SONT PAS, À EUX SEULS, des motifs d'exclusion :
- « pas de catalyseur daté » — À CONDITION que les données montrent une raison
  concrète à la force du titre (croissance publiée, relèvement d'objectifs,
  contrat, guidance relevée…). Le momentum seul n'est PAS une thèse.
- « objectif analyste sous le cours » (cible 12 mois, en retard sur le prix)
- sentiment de marché « fear » général (non spécifique au titre)
- un repli récent du cours : c'est précisément le point d'entrée recherché,
  tant que le support tient et que la tendance MM200 est intacte

SONT des motifs d'EXCLUSION légitimes :
- une NEWS précise qui invalide la tendance (profit warning, scandale, perte
  de contrat, guidance abaissée)
- OPA plafonnée (spread < +{_TP}%)
- résultats (ou décision réglementaire datée) dans MOINS de {EARNINGS_VETO_DAYS} jours
  — un SL ne protège PAS d'un gap de résultats (le titre ouvre au-delà du stop).
  RÈGLE STRICTE ET NUMÉRIQUE : ce veto s'applique UNIQUEMENT sous ce seuil. Des
  résultats dans {EARNINGS_VETO_DAYS} jours OU PLUS ne sont JAMAIS un motif
  d'exclusion — un swing momentum tient des semaines et croisera de toute façon
  des résultats. Dans ce cas : signale-les, mets risque MEDIUM, mais VALIDE si
  le reste tient. N'invente PAS de fenêtre plus large que {EARNINGS_VETO_DAYS} jours.
- illiquidité réelle / société en difficulté financière
- structure technique cassée : support majeur perdu, cours repassé sous MM200
- couteau qui tombe (perf 1 an < -30% ou cours < +15% du plus bas 52s)
Si tu hésites, dis EXCLUS. Un trade raté ne coûte rien ; un achat sans
raison coûte le stop. N'invente AUCUN fait : chaque preuve doit pouvoir être
retrouvée dans les données fournies.
"""

TICKER_RULES = """
RÈGLES ABSOLUES — TICKERS (format Yahoo Finance) :
- Euronext Paris / Growth : suffixe .PA (ex: AIR.PA, GNFT.PA)
- Euronext Amsterdam     : suffixe .AS (ex: ASML.AS, INPST.AS)
- Euronext Bruxelles     : suffixe .BR (ex: UCB.BR)
- NYSE / NASDAQ (US)     : pas de suffixe (ex: NVDA, AAPL, TSLA)
- London Stock Exchange  : suffixe .L (ex: GSK.L, BP.L)
- Xetra / Frankfurt      : suffixe .DE (ex: SAP.DE, SIE.DE)
- Si incertain du ticker exact : écris NOM_SOCIÉTÉ (TICKER?) et signale l'incertitude
- Ne JAMAIS inventer ou approximer un ticker

CRITÈRES DE RISQUE — définitions strictes :
- LOW : valeur liquide, tendance haussière confirmée, pas d'événement binaire
- MEDIUM : catalyseur identifié mais résultat incertain, volatilité normale
- HIGH : événement binaire (résultats pivots, OPA seuil non atteint), small cap illiquide
- OPA en cours : TOUJOURS MEDIUM minimum, HIGH si seuil non atteint
- Arbitrage OPA : préciser le seuil requis, le % atteint, et le risque de chute si échec
"""

FORMAT_TELEGRAM = """
RÈGLES DE FORMAT STRICTES — message Telegram mobile :
- Texte brut uniquement. Zéro Markdown : pas de #, ##, **, *, `, ```, pas de tableaux avec |
- Séparateurs : une ligne vide entre les sections
- Titres de section : en MAJUSCULES, pas d'emojis sauf 1 max par section
- Listes : tirets simples (- item)
- Chiffres : toujours avec unité (€, %, t)
- Maximum 25 lignes au total — va à l'essentiel
"""





def _analyze_chart(ticker: str, ai) -> str:
    """Génère un graphique chandeliers et l'envoie au modèle vision. Retourne l'analyse en texte."""
    try:
        image_bytes = prices.get_chart_image(ticker)
        if not image_bytes:
            return ""
        prompt = (
            "Analyse ce graphique en chandeliers japonais (3 mois, MM20 bleue, MM50 orange, volume).\n"
            "Réponds en 4 lignes MAX, texte brut, sans markdown :\n"
            "- Tendance : haussière / baissière / range (court terme 1-2 semaines et moyen terme 1-3 mois)\n"
            "- Patterns de chandeliers récents significatifs (si aucun : sans pattern clair)\n"
            "- Niveaux clés visibles : support principal et résistance principale en prix\n"
            "- Signal technique global : POSITIF / NEUTRE / NÉGATIF — justification en 5 mots"
        )
        # Modèle principal (06/11/2026) : supports et résistances lus ici
        # alimentent directement le verdict ACHAT/EXCLUS.
        result = ai.complete_with_image(prompt, image_bytes)
        return result.strip()
    except Exception as e:
        print(f"[chart vision] {ticker}: {e}")
        return ""


# Au-delà de ce seuil, macro_analysis.md est résumé par le modèle cheap avant
# injection : un document de 47 Ko (~12k tokens) envoyé entier dans chaque
# revue de positions représentait ~60-70% de la facture API, et un dump aussi
# long DILUE l'attention du modèle — le condensé sert mieux la décision.
# Résumé regénéré uniquement quand le fichier change (cache sur mtime).
_MACRO_SUMMARY_THRESHOLD = 6000   # chars ; en dessous : texte intégral
_MACRO_CACHE_PATH = MACRO_ANALYSIS_PATH.parent / "macro_summary_cache.json"














def validate_candidate(ticker: str, *, mode: str = "standard",
                       regime: str = "BULL", regime_summary: str = "",
                       index_mom: float = 0.0, item: dict | None = None,
                       cash: float = 0.0, ai=None) -> dict:
    """
    SOURCE DE DÉCISION UNIQUE — tous les chemins (scan, briefing, gain réduit,
    gate pré-achat autonome) appellent cette fonction. Elle rassemble les
    données, construit le prompt canonique (règles + leçons + directive selon
    le mode) et parse le verdict de façon cohérente.

    La stratégie d'analyse IA est IDENTIQUE à celle du scan actuel — seul le
    `mode` fait varier l'objectif de TP et le cadrage :
      - "standard"    : TP ≥ +{_TP}% (briefing, scan)
      - "confirm"     : dernier contrôle pré-achat (défaut disqualifiant only)
      - "gain_reduit" : TP +{FALLBACK_TP_MIN_PCT:.0f} à +{FALLBACK_TP_MAX_PCT:.0f}%, SL ≤ TP

    Retourne un dict : verdict, entry, sl, tp, tp_pct, risk, reason, raw,
    context (pour la boucle d'apprentissage), + infos société/devise.
    """
    ai = ai or get_provider()
    # Le même provider sert tout un scan : on ne compte que les réponses de
    # CET appel (vision du graphique + verdict).
    _served_debut = len(getattr(ai, "served", []))
    ctx = _trading_context()
    today_str = datetime.now(PARIS).strftime("%d/%m/%Y")
    item = item or {}

    q = prices.get_quote(ticker)
    price = q.get("price")
    out = {"ticker": ticker, "verdict": "EXCLUS", "reason": "cours indisponible",
           "price": price, "raw": ""}
    if not price:
        return out
    cur = q.get("currency") or "EUR"
    sym = prices.currency_symbol(cur)
    fx  = prices.fx_to_eur(cur)

    tech   = prices.get_technicals(ticker) or {}
    funds  = prices.get_fundamentals(ticker) or {}
    pctx   = prices.get_price_context(ticker) or {}
    ltc    = prices.get_long_term_context(ticker) or {}
    yf_news = prices.get_yf_news(ticker, max_items=6)
    # Le nom complet, pas le seul ticker : « KBC » ramenait des pages de
    # navigation, « KBC Group » ramène l'actualité de la société.
    _name  = funds.get("name") or ""
    # Recherche SOURCÉE du jour (Claude + recherche web). Sans elle, pas
    # d'achat : DuckDuckGo ne ramène que des titres de pages et l'IA finissait
    # par s'appuyer sur StockTwits (DGII, 14/10/2026). DDG reste en complément.
    deep   = research.deep_research(ticker, _name, api=(mode == "confirm"))
    web    = research.research_stock(ticker, _name) if not deep else ""
    cats   = research.search_catalysts(ticker, _name) if not deep else ""
    # Le sentiment des réseaux sociaux n'entre plus dans la décision d'achat :
    # ce n'est pas une preuve, et il servait de béquille faute de vraie info.
    social = ""
    if not deep:
        out.update({"reason": "recherche web fiable indisponible — pas d'achat à l'aveugle",
                    "tech": tech, "pctx": pctx, "funds": funds, "currency": cur,
                    "sym": sym, "fx": fx, "company_name": _name or ticker,
                    "company_label": _name or ticker})
        print(f"[validate] {ticker} : {out['reason']}")
        try:
            import decisions
            decisions.enregistrer(out, mode)
        except Exception:
            pass
        return out

    company_name = funds.get("name", ticker)
    company_sector = funds.get("sector", "")
    company_label = f"{company_name} ({ticker})" + (f" — {company_sector}" if company_sector else "")

    # Blocs de données — format identique au scan actuel
    pctx_block = ""
    if pctx:
        pctx_block = (f"\nCONTEXTE 52 SEMAINES\n"
                      f"- Performance 1 an : {pctx['perf_1y']:+}%"
                      + (f" | 3 mois : {pctx['perf_3m']:+}%" if "perf_3m" in pctx else "") + "\n"
                      f"- Cours actuel : +{pctx['from_52w_low']}% au-dessus du plus bas 52s, "
                      f"{pctx['from_52w_high']}% vs plus haut 52s\n")
    tech_block = ""
    if tech:
        rel = item.get("rel_strength")
        rel_line = (f"- Force relative vs indice : {rel:+.1f}% (indice : {index_mom:+.1f}%)\n"
                    if rel is not None else "")
        score_line = f"- Score quant : {item['score']:+.1f}\n" if item.get("score") is not None else ""
        m121 = tech.get("mom_12_1")
        m121_line = (f"- Momentum 12 mois (hors dernier mois) : {m121:+}% — signal de formation\n"
                     if m121 is not None else "")
        ma_dist = tech.get("ma200_dist_pct")
        ma_line = (f"- Cours vs MM200 : {ma_dist:+}% ({'AU-DESSUS' if tech.get('above_ma200') else 'SOUS la MM200 ⚠️'})\n"
                   if ma_dist is not None else "")
        atr = tech.get("atr_pct")
        atr_line = (f"- ATR 14j : {atr}% du cours → SL technique ≈ -{min(max(ATR_SL_MULT * atr, MIN_SL_PCT), MAX_SL_PCT):.1f}%\n"
                    if atr else "")
        # `{'N/A':+}` lève ValueError : un format signé ne s'applique pas à une
        # chaîne. Le défaut textuel et le format signé ne peuvent donc PAS
        # cohabiter — ici ça faisait planter toute la validation du candidat
        # dès qu'un titre n'avait pas de momentum 1 mois (assez d'historique
        # manquant, titre récemment listé). Les lignes voisines évitaient le
        # piège en testant `is not None` ; celle-ci l'avait oublié.
        m1 = tech.get("momentum_1m")
        m1_txt = f"{m1:+}%" if m1 is not None else "N/A"
        tech_block = (f"\nINDICATEURS TECHNIQUES\n"
                      f"- RSI 14j : {tech.get('rsi', 'N/A')}\n"
                      f"- Momentum 1 mois : {m1_txt}\n"
                      f"{m121_line}{ma_line}{atr_line}"
                      f"- Volume ratio : {tech.get('vol_ratio', 'N/A')}x moyenne 20j\n"
                      f"{rel_line}{score_line}")
    funds_lines = []
    if funds.get("analyst_target"):
        funds_lines.append(f"- Objectif analyste : {funds['analyst_target']}")
    if funds.get("next_earnings"):
        funds_lines.append(f"- Prochains résultats : {_earnings_note(funds['next_earnings'])}")
    if "analyst_buy" in funds:
        funds_lines.append(f"- Consensus : {funds['analyst_buy']} Achat / "
                           f"{funds['analyst_hold']} Neutre / {funds['analyst_sell']} Vente")
    funds_block = ("\nFONDAMENTAUX\n" + "\n".join(funds_lines)) if funds_lines else ""
    news_lines = [f"- {n.get('date', '')} {n['title']} ({n['publisher']})"
                  + (f" — {n['summary'][:200]}" if n.get("summary") else "")
                  for n in yf_news]
    news_block = ("\nACTUALITÉS\n" + "\n".join(news_lines)) if news_lines else ""
    social_block = f"\nSENTIMENT SOCIAL\n{social}" if social and "aucune donnée" not in social else ""
    chart_txt = _analyze_chart(ticker, ai)
    chart_block = f"\nANALYSE GRAPHIQUE (vision IA)\n{chart_txt}\n" if chart_txt else ""
    ctx_v = (f"\nCONTEXTE PERSONNEL — règles et contraintes à respecter "
             f"IMPÉRATIVEMENT (toute violation → EXCLUS) :\n{ctx}\n") if ctx else ""

    # Contexte 10 ans + bilan : sans eux, TEVA a été validé à 3 % de son plus
    # haut de 10 ans avec un objectif au-delà (13/10/2026).
    ltc_block = ""
    if ltc:
        ltc_block = (f"\nCONTEXTE LONG TERME ({ltc['years']:.0f} ans, mensuel)\n"
                     f"- Plus haut : {ltc['high']} ({ltc['high_date']}) — cours à {ltc['from_high_pct']:+}%\n"
                     f"- Plus bas : {ltc['low']} ({ltc['low_date']}) — cours à {ltc['from_low_pct']:+}%\n"
                     + (f"- Performance 3 ans : {ltc['perf_3y']:+}% | 5 ans : {ltc.get('perf_5y', 'N/A')}%\n"
                        if "perf_3y" in ltc else "")
                     + (f"- Résistance historique la plus proche au-dessus du cours : {ltc['next_resistance']}\n"
                        if ltc.get("next_resistance") else
                        "- Aucun plus haut des 10 ans au-dessus du cours (zone inexplorée)\n"))
    bilan = []
    if funds.get("debt_ebitda") is not None:
        bilan.append(f"dette / EBITDA {funds['debt_ebitda']}×")
    if funds.get("debt_to_equity") is not None:
        bilan.append(f"dette / capitaux propres {funds['debt_to_equity']:.0f} %")
    bilan_block = ("\nBILAN\n- " + " | ".join(bilan) + "\n") if bilan else ""
    profil_block = profil_historique(tech)
    data_blocks = (f"{pctx_block}{ltc_block}{tech_block}{profil_block}{funds_block}"
                   f"{bilan_block}{news_block}{social_block}{chart_block}")

    # ── Prompt selon le mode — la stratégie d'analyse reste celle du scan ────
    if mode == "gain_reduit":
        directive = f"""⚡ MODE GAIN RÉDUIT — TRADE COURT TERME (1 à 5 jours)
Aucune opportunité à +{_TP}% n'a passé la validation aujourd'hui. Ta mission :
un trade COURT à objectif RÉDUIT mais très atteignable, plutôt que rien.
Ce candidat est dans le top du filtre quantitatif momentum du jour.
RÈGLES DU TRADE COURT :
- TP : +{FALLBACK_TP_MIN_PCT:.0f}% à +{FALLBACK_TP_MAX_PCT:.0f}% — cale-le SOUS la première résistance.
  Ici une résistance proche est une CIBLE à exploiter, PAS un motif d'exclusion.
- SL : serré, sous le dernier support — en %, jamais plus de la moitié du TP visé.
- Momentum sain exigé : tendance 1 mois positive, RSI < {RSI_HARD_MAX:.0f}, pas de couteau qui tombe.
- EXCLUS si résultats ou événement binaire daté dans moins de {EARNINGS_VETO_DAYS} jours
  (un trade court tiendrait le gap) — au-delà, non bloquant."""
        tp_line = (f"{company_name} ({ticker}) — Entrée : {price}{sym}  "
                   f"SL : X{sym} (-X%)  TP : X{sym} (+X%)")
        rules_head = f"{ANALYSIS_RULES}\n{_lessons_block()}{TICKER_RULES}"
    elif mode == "confirm":
        directive = f"""{SCREEN_DIRECTIVE}
⚡ MODE CONFIRMATION PRÉ-ACHAT :
Ce titre a été validé ACHAT aujourd'hui par l'analyse complète. Ton rôle est un
DERNIER contrôle avant l'ordre réel : vérifie qu'aucun défaut disqualifiant de
la liste ci-dessus n'est apparu ou n'a été manqué (news invalidante, OPA
plafonnée, événement binaire imminent, illiquidité, structure cassée, RSI
repassé > {RSI_HARD_MAX:.0f}). Ne re-juge pas l'attractivité générale de
l'opportunité — mais si un défaut CONCRET est présent, EXCLUS sans hésiter :
mieux vaut un trade raté qu'une perte évitable. La thèse doit TOUJOURS être
écrite et prouvée par les données du jour (format ci-dessous) : sans elle,
EXCLUS."""
        tp_line = (f"{company_name} ({ticker}){(' — ' + company_sector) if company_sector else ''}\n"
                   f"- Entrée : {price}{sym}  SL : X{sym} (-{_SL}%)  "
                   f"TP : X{sym} (+X% — minimum +{_TP}%)")
        rules_head = f"{ANALYSIS_RULES}\n{_lessons_block()}{directive}\n{TICKER_RULES}"
        directive = ""  # déjà inclus dans rules_head
    else:  # standard
        rel = item.get("rel_strength", 0.0)
        directive = _regime_instructions(regime, regime_summary or regime, rel, index_mom)
        tp_line = (f"{company_name} ({ticker}){(' — ' + company_sector) if company_sector else ''}\n"
                   f"- Cours actuel : {price}{sym} | Entrée : X  SL : X (-{_SL}%)  "
                   f"TP : X (+X% — minimum +{_TP}%, plus si le potentiel le justifie)")
        rules_head = f"{ANALYSIS_RULES}\n{_lessons_block()}{SCREEN_DIRECTIVE}\n{TICKER_RULES}"

    prompt = f"""{TRADER_SYSTEM}
{rules_head}
{FORMAT_TELEGRAM}
{ctx_v}
AUJOURD'HUI : {today_str}
{directive}
SOCIÉTÉ ANALYSÉE : {company_label} — JE NE DÉTIENS PAS. CASH DISPONIBLE : {cash}€.
Cours actuel : {price}{sym} (devise {cur})
{data_blocks}
RECHERCHE WEB — DOSSIER SOURCÉ DU JOUR (recherche web de Claude : la source
principale ; les preuves doivent en venir ou des données ci-dessus)
{deep}
{("RECHERCHE COMPLÉMENTAIRE" + chr(10) + web) if web else ""}
{("CATALYSEURS" + chr(10) + cats) if cats else ""}

Signal ACHAT ou EXCLUS ? La PREMIÈRE ligne est OBLIGATOIREMENT le verdict.
Réponds UNIQUEMENT dans le format ci-dessous : aucune autre section, aucun titre,
aucun champ omis — un champ manquant fait rejeter l'achat.
Si EXCLUS : « VERDICT : EXCLUS — [raison 5 mots] » et rien d'autre.
RÈGLE : données insuffisantes sur la société → VERDICT : EXCLUS — information insuffisante
RÈGLE : ticker contraire au contexte personnel → VERDICT : EXCLUS — [raison]
Si ACHAT : format exact (symbole {sym}, le titre cote en {cur}) :
VERDICT : ACHAT
{tp_line}
- Thèse : [2 phrases SPÉCIFIQUES à cette société : ce qui fait monter le titre
  et pourquoi ça doit continuer — pas le nom du secteur, pas « momentum »]
- Pourquoi maintenant : [1 phrase — ce qui rend l'entrée opportune AUJOURD'HUI]
- Preuve 1 : [fait précis TIRÉ DES DONNÉES ci-dessus, avec chiffre ou date, et sa source]
- Preuve 2 : [autre fait précis tiré des données, avec chiffre ou date, et sa source]
- Contexte long terme : [où est le cours dans son histoire de 10 ans, quelle résistance
  historique se trouve entre le cours et le TP, et pourquoi elle serait franchie —
  un TP au-delà d'une résistance proche SANS raison de la franchir = EXCLUS]
- Risque principal : [scénario précis et falsifiable qui invaliderait la thèse]
- Autres risques : [au moins un risque de bilan, de valorisation ou d'événement daté
  (résultats, journée investisseurs…) tiré des données]
- Invalidation : [niveau de cours ou événement qui prouverait la thèse fausse]
- Conviction : [1 à 5 — 5 = thèse forte et étayée ; 3 ou moins = ne pas acheter]
- Risque : LOW / MEDIUM / HIGH"""

    val = _strip_markdown(ai.complete(prompt, max_tokens=900))
    # Réponse COMPLÈTE au log : sans elle, impossible de savoir après coup sur
    # quoi un achat a été décidé (KBC.BR, 01/10/2026 : thèse introuvable).
    print(f"[validate] {ticker} ({mode}) — réponse IA :\n{val}\n[/validate]")
    verdict, reason = _parse_verdict(val)

    # ── Porte « analyse forte » : pas d'ACHAT sans thèse prouvée ─────────────
    # Avant : toute réponse sans le mot EXCLU valait ACHAT, thèse ou pas.
    import thesis_gate
    donnees = "\n".join([deep or "", web or "", cats or "", news_block, funds_block])
    gate_ok, gate_reason, fields = thesis_gate.check(val, donnees, company_name)
    thesis = thesis_gate.resume(fields)
    if verdict == "ACHAT" and not gate_ok:
        verdict, reason = "EXCLUS", f"analyse insuffisante — {gate_reason}"
        print(f"[validate] {ticker} : ACHAT refusé par la porte — {gate_reason}")

    # ── Cours au-dessus de l'objectif moyen des analystes → pas d'achat ──────
    # KRT acheté le 14/10/2026 à 54 $ pour un objectif moyen de 46,50 $ : le
    # marché avait déjà payé plus que ce que les analystes estiment. Règle de
    # prudence (non backtestable : pas d'historique des objectifs), seulement
    # quand au moins 3 analystes suivent le titre.
    if verdict == "ACHAT":
        _n_an = sum(funds.get(k, 0) or 0 for k in ("analyst_buy", "analyst_hold", "analyst_sell"))
        _tgt = funds.get("analyst_target")
        if _tgt and _n_an >= MIN_ANALYSTES_OBJECTIF and price > _tgt:
            verdict, reason = "EXCLUS", (f"cours au-dessus de l'objectif moyen de {_n_an} "
                                         f"analystes ({price} > {_tgt})")
            print(f"[validate] {ticker} : ACHAT refusé — {reason}")

    # ── Profil historique sous la moyenne → pas d'achat (14/10/2026) ────────
    profil = None
    if verdict == "ACHAT":
        profil = profil_score(tech)
        if profil and profil[0] < profil[1]:
            verdict, reason = "EXCLUS", (f"profil historique sous la moyenne "
                                         f"({profil[0]:.0f} % de TP atteints vs {profil[1]:.0f} %)")
            print(f"[validate] {ticker} : ACHAT refusé — {reason}")

    # ── Contre-avis Jev : un second juge, indépendant du modèle qui a écrit
    # la thèse. Veto seul (jamais il ne transforme un EXCLUS en ACHAT) ; avis
    # absent (clé, panne) → la porte du code suffit.
    jev_avis = None
    if verdict == "ACHAT":
        jev_avis = thesis_gate.jev_review(fields, donnees, company_label)
        if jev_avis and jev_avis.get("veto"):
            verdict, reason = "EXCLUS", f"contre-avis Jev — {jev_avis['veto']}"
            print(f"[validate] {ticker} : ACHAT refusé par Jev — {jev_avis}")

    entry_m = re.search(r"Entr[ée]e?\s*:?\s*[$€£]?\s*(\d+(?:[.,]\d+)?)", val)
    sl_m    = re.search(r"\bSL\s*:?\s*[$€£]?\s*(\d+(?:[.,]\d+)?)", val)
    tp_m    = re.search(r"\bTP\s*:?\s*[$€£]?\s*(\d+(?:[.,]\d+)?)", val)
    entry = float(entry_m.group(1).replace(",", ".")) if entry_m else price
    sl_v  = float(sl_m.group(1).replace(",", ".")) if sl_m else None
    tp_v  = float(tp_m.group(1).replace(",", ".")) if tp_m else None
    risk_m = re.search(r"Risque\s*:?\s*(LOW|MEDIUM|HIGH)", val, re.I)

    # Garde-fou commun : une opportunité valide DOIT avoir entrée+SL+TP cohérents
    if verdict == "ACHAT" and not (sl_v and tp_v and sl_v < entry < tp_v):
        verdict, reason = "EXCLUS", reason or "niveaux entrée/SL/TP incohérents"

    # ── Garde-fous QUANTITATIFS — indépendants du verdict IA ─────────────────
    # La recherche est sans ambiguïté sur ces points ; aucun prompt ne doit
    # pouvoir les contourner (les achats en surchauffe de 06-07/2026 venaient
    # d'une directive qui écrasait la prudence de l'IA).
    if verdict == "ACHAT":
        rsi_now  = tech.get("rsi")
        above_ma = tech.get("above_ma200")
        atr      = tech.get("atr_pct")
        if rsi_now is not None and rsi_now > RSI_HARD_MAX:
            # Réversion court terme (Jegadeesh 1990) : pas d'entrée en surchauffe
            verdict, reason = "EXCLUS", (f"surchauffe court terme (RSI {rsi_now} > "
                                         f"{RSI_HARD_MAX:.0f}) — attendre le repli")
        elif above_ma is False:
            verdict, reason = "EXCLUS", "cours sous la MM200 — tendance long terme non confirmée"
        elif atr and ATR_SL_MULT * atr > MAX_SL_PCT:
            verdict, reason = "EXCLUS", (f"trop volatil ({ATR_SL_MULT:.0f}×ATR = "
                                         f"{ATR_SL_MULT * atr:.1f}% > SL max {MAX_SL_PCT:.0f}%)")
    if verdict == "ACHAT" and sl_v and tp_v:
        sl_pct = (entry - sl_v) / entry * 100
        # SL dans le bruit du titre → élargi à ATR_SL_MULT×ATR (borné) : un stop
        # plus serré que la volatilité normale se fait toucher sans signal.
        atr = tech.get("atr_pct")
        if atr:
            tech_sl = min(max(ATR_SL_MULT * atr, MIN_SL_PCT), MAX_SL_PCT)
            if sl_pct < tech_sl * 0.75:
                sl_v   = round(entry * (1 - tech_sl / 100), 4)
                sl_pct = tech_sl
                val   += (f"\n(SL élargi à -{tech_sl:.1f}% = {ATR_SL_MULT:.0f}×ATR — "
                          f"le SL proposé était dans le bruit du titre)")
        if sl_pct > MAX_SL_PCT:
            verdict, reason = "EXCLUS", f"SL requis -{sl_pct:.1f}% > max {MAX_SL_PCT:.0f}% — trop volatil"
        else:
            rr = ((tp_v - entry) / entry * 100) / sl_pct if sl_pct else 0
            if rr < MIN_RR:
                verdict, reason = "EXCLUS", (f"ratio risque/rendement {rr:.1f} < {MIN_RR:.1f} "
                                             f"(TP +{(tp_v - entry) / entry * 100:.1f}% vs SL -{sl_pct:.1f}%)")

    # Cohérence décision ↔ ordres réels : si un ordre d'entrée AUTONOME est
    # encore en attente sur BD pour ce titre et que la décision du jour est
    # EXCLUS, la thèse qui a motivé l'ordre est contredite → annulation
    # immédiate (sinon l'ordre attend une exécution par cassure baissière —
    # cas AF.PA 07/2026).
    if verdict == "EXCLUS":
        try:
            if _hook_order_rejected:
                _hook_order_rejected(ticker, reason or "EXCLUS")
        except Exception as _ce:
            print(f"[validate] cancel auto order {ticker}: {_ce}")

    # ── Arrondi au pas de cotation, À LA SOURCE ─────────────────────────────
    # Avant : le prix restait à quatre décimales jusqu'à l'envoi, où seul
    # l'ordre était arrondi. Le message Telegram annonçait donc « Entrée
    # 224.4312 » pour un ordre parti à 224.43 — trois chiffres pour un même
    # achat, entre l'annonce, le contexte mémorisé et le carnet BD.
    #
    # Ici, le prix décidé EST le prix traitable : tout ce qui suit en hérite,
    # et l'arrondi de l'envoi ne fait plus que confirmer. Le sens est
    # conservateur (entrée et TP vers le bas, SL vers le haut) — cf. ticks.
    import ticks
    entry, sl_v, tp_v = ticks.round_levels(entry, sl_v, tp_v, cur)

    try:
        from ai_provider import served_by as _served_by
        out["ai_served_by"] = (list(dict.fromkeys(ai.served[_served_debut:]))
                               if hasattr(ai, "served") else _served_by(ai))
    except Exception:
        out["ai_served_by"] = []
    out.update({
        "verdict": verdict, "reason": reason, "raw": _validate_tickers(val),
        "entry": entry, "sl": sl_v, "tp": tp_v,
        "tp_pct": round((tp_v / entry - 1) * 100, 1) if (tp_v and entry) else None,
        "risk": risk_m.group(1).upper() if risk_m else "MEDIUM",
        "currency": cur, "sym": sym, "fx": fx,
        "company_name": company_name, "company_sector": company_sector,
        "company_label": company_label, "tech": tech, "pctx": pctx, "funds": funds,
        "thesis": thesis, "evidence": fields.get("preuves", []),
        "conviction": fields.get("conviction"), "jev": jev_avis,
        "context": _entry_ctx(tech, pctx, thesis, mode, regime),
    })
    # Boucle d'apprentissage : CHAQUE décision est notée pour être mesurée
    # (decisions.py, /apprentissage) — achats comme rejets.
    try:
        import decisions
        decisions.enregistrer(out, mode)
    except Exception as _de:
        print(f"[validate] journal des décisions : {_de}")
    return out


def _small_gain_pass(ai, candidates: list[dict], cash: float,
                     ctx: str, today_str: str) -> tuple[list[str], list[str]]:
    """
    Passe GAIN RÉDUIT : appelée quand AUCUNE opportunité à +DEFAULT_TP_PCT% n'a
    été validée. Re-teste les meilleurs candidats quant avec un objectif court
    terme réduit (+FALLBACK_TP_MIN_PCT à +FALLBACK_TP_MAX_PCT%, 1-5 jours).
    Philosophie : mieux vaut un petit gain net que rien — tant que les frais
    restent une part faible du gain (MIN_NET_GAIN_FEE_RATIO).
    Les opportunités validées sont stockées en pending (source="court_terme")
    pour le moteur autonome. Retourne (opportunités, écartés).
    """
    opps, rejected = [], []

    for c in candidates[:3]:
        t = c["ticker"]
        try:
            # SOURCE DE DÉCISION UNIQUE — même moteur que le scan, mode gain_reduit
            res = validate_candidate(t, mode="gain_reduit", cash=cash, ai=ai, item=c)
            company_label = res.get("company_label", t)
            if res.get("verdict") != "ACHAT":
                rejected.append(f"- {company_label} : {res.get('reason', 'écarté')}")
                continue

            price = res["price"]
            g_cur, g_sym, g_fx = res["currency"], res["sym"], res["fx"]
            tech, pctx = res.get("tech", {}), res.get("pctx", {})
            val   = res["raw"]
            entry = res["entry"]
            sl_v  = res["sl"]
            tp_v  = res["tp"]
            # Plafonne le TP dans la fourchette gain réduit
            tp_max = round(entry * (1 + FALLBACK_TP_MAX_PCT / 100), 2)
            if tp_v > tp_max:
                tp_v = tp_max

            # ── Ratio risque/gain : le SL ne doit JAMAIS risquer plus que le
            # TP ne vise (l'IA ignore souvent cette consigne — on l'impose).
            # Ex: TP +2.9% avec SL -6.9% = ratio 2.4:1 → SL resserré à -2.9%.
            tp_pct = (tp_v / entry - 1) * 100
            sl_pct = (1 - sl_v / entry) * 100
            sl_note = ""
            if sl_pct > tp_pct:
                new_sl = round(entry * (1 - tp_pct / 100), 2)
                sl_note = (f"\n⚠️ SL resserré : {sl_v}{g_sym} (-{sl_pct:.1f}%) → "
                           f"{new_sl}{g_sym} (-{tp_pct:.1f}%) — règle gain réduit : "
                           f"risque ≤ gain visé")
                sl_v = new_sl

            # ── Rentabilité nette : mêmes règles que le moteur autonome ──────
            # Budget en EUR, cours en devise du titre → conversion FX
            budget   = min(cash * POSITION_BUDGET_PCT / 100, POSITION_BUDGET_MAX)
            qty      = max(1, int(budget / (entry * g_fx)))
            # Frais réels de la place ET de la taille : le barème BD est par
            # tranches, et la TTF (0.4% à l'achat sur une grande valeur
            # française) comme la commission de change sont proportionnelles.
            cost_eur   = qty * entry * g_fx
            roundtrip  = roundtrip_fee(t, cost_eur)
            gain_ratio = min_gain_fee_ratio(t)
            gross_tp = qty * (tp_v - entry) * g_fx
            net_tp   = gross_tp - roundtrip
            if gross_tp < roundtrip * gain_ratio:
                rejected.append(
                    f"- {company_label} : gain net {net_tp:.0f}€ trop faible vs frais "
                    f"({gain_ratio:.0f}× {roundtrip:.2f}€ requis)"
                )
                continue

            val = _validate_tickers(val)
            fx_note = f" ≈ {qty * entry * g_fx:.0f}€" if g_cur != "EUR" else ""
            val += sl_note
            val += (f"\n→ {qty} titres ≈ {qty * entry:.0f}{g_sym}{fx_note} | "
                    f"Gain net au TP ≈ +{net_tp:.0f}€ (frais {roundtrip:.2f}€ inclus)")
            opps.append(val)
            portfolio.add_pending_opportunity(
                t, entry, sl_v, tp_v,
                reason=res.get("thesis", "")[:150],
                source="court_terme",
                context=_entry_ctx(tech, pctx, res.get("thesis", ""), "court_terme"),
                ai_served_by=res.get("ai_served_by"),
            )
        except Exception as e:
            print(f"[gain réduit] {t}: {e}")

    return opps, rejected


# Verdicts acceptés dans le briefing court, du plus calme au plus urgent.
# L'icône est posée par le CODE et non par l'IA : le format d'un message
# quotidien ne doit pas dépendre de l'humeur d'un modèle.
_VERDICT_ICONES = {
    "MAINTENIR":   "✅",
    "SURVEILLER":  "👀",
    "ALLEGER":     "⚠️",
    "ALLÉGER":     "⚠️",
    "VENDRE":      "🔴",
    "ARBITRER":    "🔴",
}


def briefing_lines(analyse: str, noms: list[str], max_mots: int = 14) -> list[str]:
    """Une ligne par position gérée, quoi qu'ait répondu l'IA.

    Le briefing envoyait 30 lignes dont 20 de contexte (snapshot, bloc HOLD,
    risque global, capacité, mode d'emploi) pour 3 lignes de décision. Demandé
    le 09/09/2026 : « est-ce que mes positions sont sur la bonne lancée, ou
    y a-t-il des arbitrages à faire ? Le reste c'est du bruit. »

    Fonction PURE et défensive : une position que l'IA aurait oubliée sort
    quand même, avec un verdict neutre. Mieux vaut une ligne pauvre qu'une
    position absente du seul message quotidien.
    """
    lignes = []
    for nom in noms:
        trouvee = None
        for l in analyse.splitlines():
            l = l.strip().lstrip("-•* ").strip()
            if not l:
                continue
            tete = l.split(":")[0].split("(")[0].strip().upper()
            if tete == nom.upper() or tete.startswith(nom.upper() + " "):
                trouvee = l
                break
        if not trouvee:
            lignes.append(f"⬜ {nom} — pas d'avis rendu ce matin")
            continue
        corps = trouvee.split(":", 1)[1].strip() if ":" in trouvee else trouvee
        icone, verdict = "⬜", None
        for mot, ic in _VERDICT_ICONES.items():
            if corps.upper().startswith(mot):
                icone, verdict = ic, mot
                corps = corps[len(mot):].lstrip(" .:—-").strip()
                break
        if verdict is None:
            for mot, ic in _VERDICT_ICONES.items():
                if mot in corps.upper():
                    icone = ic
                    break
        mots = corps.split()
        if len(mots) > max_mots:
            corps = " ".join(mots[:max_mots]).rstrip(",;") + "…"
        lignes.append(f"{icone} {nom} — {corps}" if corps else f"{icone} {nom}")
    return lignes


def morning_briefing(send_fn) -> None:
    """
    Briefing quotidien 9h05.
    - Analyse portefeuille : prompt direct avec données réelles.
    - Opportunités (si cash >= 1000€ ET une entrée reste possible) : même 2
      passes que scan_opportunities pour éviter que l'IA invente des prix
      depuis des articles web périmés.
    """
    print(f"[{datetime.now(PARIS).strftime('%Y-%m-%d %H:%M:%S')}] Analyse matinale...")
    try:
        ai = get_provider()
        snapshot = _portfolio_snapshot()
        macro = research.market_context()
        cash = portfolio.get_cash()
        ctx = _trading_context()
        ctx_block = f"\n--- CONTEXTE PERSONNEL ---\n{ctx}\n" if ctx else ""
        today_str = datetime.now(PARIS).strftime("%d/%m/%Y")

        # News yfinance + fondamentaux clés par position
        enriched_lines = []
        for name, cfg in portfolio.load().get("positions", {}).items():
            pos_news = prices.get_yf_news(cfg["ticker"], max_items=2)
            funds    = prices.get_fundamentals(cfg["ticker"])
            parts    = []
            if funds.get("analyst_target"):
                parts.append(f"objectif analyste {funds['analyst_target']}")
            if funds.get("next_earnings"):
                parts.append(f"résultats le {_earnings_note(funds['next_earnings'])}")
            for n in pos_news:
                parts.append(n["title"])
            if parts:
                enriched_lines.append(f"  {name} : " + " | ".join(parts))
        enriched_block = ("\nNEWS & DONNÉES ANALYSTES\n" + "\n".join(enriched_lines)) if enriched_lines else ""

        # ── Chasse aux candidats : seulement si un achat est POSSIBLE ────────
        # Cash suffisant ET, en mode autonome, un emplacement libre avec du
        # budget. Sinon les validations IA produiraient des opportunités que
        # personne ne pourra acheter (le moteur les refuserait, et l'utilisateur
        # n'a rien demandé) — l'analyse portefeuille, elle, reste faite.
        auto_block = None
        try:
            import sizing as _ae
            auto_block = _ae.entry_capacity_block()
        except Exception as _be:
            print(f"[briefing] capacité autonome indisponible : {_be}")
        hunt = cash >= 1000 and not auto_block
        if auto_block:
            print(f"[briefing] recherche de candidats sautée — {auto_block}")

        # Mode silencieux (03/12/2026) : seule la chasse aux ACHATS est une
        # décision. Le verdict par position n'est qu'un message (aucune vente
        # n'en découle — les ventes viennent des stops et de la réanalyse) :
        # sans achat possible, le briefing ne tourne pas du tout.
        import tg as _tg
        muet = _tg.silencieux()
        if muet and not hunt:
            print("[silencieux] briefing sauté — aucun achat possible")
            return

        # ── Passe 1 : analyse portefeuille (+ candidats si achat possible) ───
        if hunt:
            catalysts = research.market_catalysts()
            opps_mission = f"""

Puis écris EXACTEMENT cette ligne séparatrice seule : ===CANDIDATS===
Et APRÈS cette ligne uniquement, identifie 6 à 10 tickers CANDIDATS de deux types
(tous marchés Bourse Direct) :
   A) CATALYSEUR : événement futur daté après le {today_str} (résultats, OPA, FDA, contrat).
   B) MOMENTUM : tendance haussière sur 3+ mois rendant +{_TP}% atteignable.
   Propose LARGEMENT — ne pré-filtre pas, la validation technique (RSI, couteau qui tombe,
   tendance) sera faite ensuite avec les données réelles. Seules exclusions à ce stade :
   les secteurs ou valeurs explicitement bannis dans le contexte personnel.
   Après ===CANDIDATS===, réponds UNIQUEMENT avec les tickers Yahoo Finance, un par
   ligne (ex: ALFRE.PA puis MSFT). AUCUN en-tête, AUCUN prix, AUCUNE explication, AUCUN
   numéro — juste les tickers bruts un par ligne."""
        else:
            catalysts = ""
            why = auto_block or f"Cash {cash}€ insuffisant pour nouvelles positions"
            opps_mission = ""

        mission_positions = (
            "N'analyse PAS les positions détenues : aucune ligne sur elles."
            if muet else
            """Pour CHAQUE position active, écris UNE seule ligne, exactement :
TICKER : VERDICT — justification de 14 mots MAXIMUM
VERDICT vaut MAINTENIR, SURVEILLER, ALLEGER ou VENDRE.
La justification dit ce qui CHANGE la décision (niveau franchi, catalyseur,
rupture de tendance), jamais le rappel du cours, du PRU ou des seuils : ils
sont déjà sous les yeux du lecteur.
N'écris RIEN d'autre : ni titre de section, ni synthèse, ni conseil général,
ni ligne sur les positions HOLD.""")
        macro_ctx = _macro_context() if hunt else ""
        prompt1 = f"""{TRADER_SYSTEM}
{FORMAT_TELEGRAM}
{macro_ctx}
AUJOURD'HUI : {today_str}
RÈGLE CATALYSEURS : événements futurs uniquement, datés après le {today_str}.
{ctx_block}
PORTEFEUILLE — SOURCE DE VÉRITÉ
{snapshot}
{enriched_block}

CONTEXTE MARCHÉ
{macro}

{f"CATALYSEURS — TOUS MARCHÉS{chr(10)}{catalysts}" if catalysts else ""}

MISSION
{mission_positions}{opps_mission}"""

        pass1 = _strip_markdown(ai.complete(prompt1, max_tokens=600))

        # ── Passe 2 : validation des candidats avec prix réels ───────────────
        opportunities = []
        rejected_morning = []
        # Sépare proprement l'analyse portefeuille des tickers candidats via le
        # délimiteur ===CANDIDATS=== (évite que des en-têtes/tickers fuitent dans
        # l'analyse affichée).
        if "===CANDIDATS===" in pass1:
            pass1_analysis, _, pass1_candidates = pass1.partition("===CANDIDATS===")
        else:
            pass1_analysis, pass1_candidates = pass1, pass1

        if hunt:
            held_tickers = {cfg["ticker"].upper()
                            for cfg in portfolio.load().get("positions", {}).values()}
            ai_tickers = _extract_tickers(pass1_candidates)

            # Amorce avec les meilleurs candidats RÉELS du filtre quantitatif
            # (liquides, en tendance) — évite de dépendre de l'imagination de l'IA
            # et garantit des candidats momentum chaque matin.
            quant_tickers = []
            quant = []
            try:
                regime_data = prices.get_market_regime()
                _univ, _pre, _ = world_scan_universe()
                quant = _quant_screen(
                    _univ, held_tickers,
                    regime_data["label"], regime_data.get("index_mom_avg", 0.0) or 0.0,
                    precomputed=_pre,
                )
                quant_tickers = [c["ticker"] for c in quant[:6]]
                print(f"[briefing] quant screen ({regime_data['label']}): "
                      f"{len(quant)} candidats, top6 {quant_tickers}")
            except Exception as _qe:
                print(f"[briefing] quant screen error: {_qe}")

            # Quant d'abord (fiable), puis suggestions IA (catalyseurs), dédupliqué
            raw_tickers = list(dict.fromkeys(quant_tickers + ai_tickers))

            for t in raw_tickers[:10]:
                if t.upper() in held_tickers:
                    continue
                # SOURCE DE DÉCISION UNIQUE — même moteur que scan/gate, mode standard
                _reg = (regime_data or {}).get("label", "BULL")
                _idx = (regime_data or {}).get("index_mom_avg", 0.0) or 0.0
                try:
                    res = validate_candidate(t, mode="standard", regime=_reg,
                                             regime_summary=_reg, index_mom=_idx,
                                             cash=cash, ai=ai)
                except Exception as _ve:
                    print(f"[briefing] validation {t} impossible : {_ve}")
                    continue
                current_price = res.get("price")
                if not current_price:
                    continue
                company_name = res.get("company_name", t)
                if res.get("verdict") != "ACHAT":
                    label = f"{company_name} ({t})" if company_name != t else t
                    rejected_morning.append(f"- {label} : {res.get('reason', 'écarté')}")
                    continue
                val = res["raw"]
                opportunities.append(val)
                # Stocke pour le moteur autonome
                try:
                    if res.get("sl") and res.get("tp"):
                        portfolio.add_pending_opportunity(
                            t, res["entry"], res["sl"], res["tp"],
                            reason=res.get("thesis", "")[:150],
                            source="briefing",
                            context=res.get("context"),
                            ai_served_by=res.get("ai_served_by"),
                        )
                except Exception as _pe:
                    print(f"[briefing] pending_opp store error {t}: {_pe}")

        # ── Passe 3 : GAIN RÉDUIT si rien ne passe à +TP% ────────────────────
        # DÉSACTIVÉE par défaut (SMALL_GAIN_MODE) : forcer un trade quand rien
        # ne passe est le schéma « overtrading » documenté (Barber & Odean
        # 2000) — c'est cette passe qui proposait AF.PA à résistance en 07/2026.
        # Zéro trade est un résultat acceptable.
        small_opps, small_rejected = [], []
        if SMALL_GAIN_MODE and hunt and not opportunities and quant:
            print(f"[briefing] 0 opportunité à +{_TP}% — passe gain réduit sur "
                  f"{[c['ticker'] for c in quant[:3]]}")
            small_opps, small_rejected = _small_gain_pass(ai, quant, cash, ctx, today_str)

        # ── Assemblage final ─────────────────────────────────────────────────
        # L'analyse portefeuille = tout ce qui précède ===CANDIDATS===.
        # Filet de sécurité : retire toute ligne candidate résiduelle (ticker nu
        # ou en-tête type "CANDIDAT A — ...") au cas où le délimiteur manque.
        portfolio_analysis = "\n".join(
            l for l in pass1_analysis.splitlines()
            if not re.match(r"^\s*CANDIDAT\b", l, re.I)
            and not re.match(r"^\s*[A-Za-z]{1,8}(?:\.[A-Za-z]{1,3})?\s*$", l.strip())
        ).strip()

        date = datetime.now(PARIS).strftime("%d/%m/%Y")

        # ── Message COURT : une ligne par position, puis l'arbitrage ──────
        # Le snapshot reste la source de vérité DU PROMPT, il n'a jamais eu
        # sa place dans le message : le lecteur a déjà ses chiffres dans
        # /status et le dashboard. Idem pour le bloc HOLD (par définition
        # hors décision), le risque global (que personne ne lisait, et que
        # rien dans le code ne consommait) et le mode d'emploi du /scan.
        geres = [n for n, c in portfolio.load().get("positions", {}).items()
                 if not c.get("hold") and c.get("qty")]
        lignes = briefing_lines(portfolio_analysis, geres)
        # Verdicts NOTÉS pour être mesurés (verdicts.py, /verdicts) et rendus
        # actionnables : distance au SL/TP, commande de sortie propre.
        _pos = portfolio.load().get("positions", {})
        try:
            import verdicts
            if muet:
                raise RuntimeError("mode silencieux — pas de verdicts par position")
            verdicts.enregistrer(lignes, _pos)
            affichees = []
            for l in lignes:
                ic = verdicts.icone_de(l)
                nom = l[len(ic):].strip().split(" — ")[0].strip() if ic else ""
                cfg = _pos.get(nom) or {}
                plan = ""
                if cfg and ic in ("👀", "⚠️", "🔴"):
                    plan = verdicts.plan_action(
                        l, cfg, prices.get_quote(cfg["ticker"]).get("price"))
                affichees.append(l + (f"\n{plan}" if plan else ""))
            lignes = affichees
        except Exception as _ve:
            print(f"[briefing] verdicts : {_ve}")
        msg = f"🌅 BRIEFING — {date}\n\n" + "\n".join(lignes)

        if opportunities:
            msg += "\n\n💡 ARBITRAGE POSSIBLE\n" + "\n\n".join(opportunities)
        elif small_opps:
            msg += ("\n\n⚡ ARBITRAGE COURT TERME (gain réduit, 1-5 jours)\n"
                    + "\n\n".join(small_opps))
        elif hunt:
            msg += "\n\nAucun arbitrage à faire aujourd'hui."
        # Capacité saturée : une ligne, pas un paragraphe. Le détail des
        # candidats écartés reste disponible à la demande via /scan.
        elif auto_block:
            msg += f"\n\nAucun arbitrage possible : {auto_block}"
        send_fn(msg)

        # Mode autonome : si actif + Playwright connecté + opportunités trouvées
        # → entre immédiatement après le briefing, sans attendre le check planifié
        if opportunities or small_opps:
            _trigger_autonomous(send_fn)

    except Exception as e:
        print(f"Erreur briefing: {e}")
        send_fn(f"⚠️ Erreur briefing matinal: {e}")


def monthly_breach_review(send_fn) -> None:
    """Revue mensuelle (1er du mois) des positions dont le SL est dépassé."""
    import tg as _tg
    if _tg.silencieux():        # message seul, aucune action : pas d'IA
        print(f"[silencieux] monthly_breach_review sautée")
        return
    data = portfolio.load()
    positions = data.get("positions", {})
    breach = {k: v for k, v in positions.items()
              if v.get("sl_breach_notified") and not v.get("hold")}

    if not breach:
        return

    print(f"[{datetime.now(PARIS).strftime('%Y-%m-%d %H:%M:%S')}] Revue mensuelle SL dépassés...")
    try:
        ai = get_provider()
        ctx = _trading_context()
        ctx_block = f"\n{ctx}\n" if ctx else ""

        lines = []
        for name, cfg in breach.items():
            quote = prices.get_quote(cfg["ticker"])
            _b    = portfolio.best_price(cfg, quote)
            price = _b["price"]
            sym = prices.currency_symbol(_b["currency"])
            if price:
                chg = ((price - cfg["entry_price"]) / cfg["entry_price"]) * 100
                pnl = (price - cfg["entry_price"]) * cfg["qty"]
                lines.append(
                    f"  {name} ({cfg['ticker']}): {sym}{price} ({chg:+.2f}%) | "
                    f"PRU {sym}{cfg['entry_price']} | {cfg['qty']}t | P&L {sym}{pnl:+.0f} | "
                    f"SL initial {sym}{cfg['target_low']}"
                )
            else:
                lines.append(f"  {name} ({cfg['ticker']}): cours indisponible | PRU {sym}{cfg['entry_price']}")

        snapshot = "\n".join(lines)
        prompt = f"""{TRADER_SYSTEM}
{FORMAT_TELEGRAM}
{ctx_block}
POSITIONS EN SL DÉPASSÉ — REVUE MENSUELLE
{snapshot}

MISSION
Pour chaque position :
1. La thesis de départ est-elle encore valide ?
2. Signal : CONSERVER / COUPER / ATTENDRE CATALYSEUR
3. Raison courte (1-2 lignes)
4. Horizon de rétablissement estimé si on conserve"""

        result = _strip_markdown(ai.complete(prompt, max_tokens=600))
        date = datetime.now(PARIS).strftime("%d/%m/%Y")
        send_fn(f"📋 REVUE MENSUELLE — SL DÉPASSÉS\n{date}\n\n{snapshot}\n\n{result}")

    except Exception as e:
        print(f"Erreur revue mensuelle: {e}")
        send_fn(f"⚠️ Erreur revue mensuelle: {e}")


def _fetch_candidate_prices(tickers: list[str]) -> str:
    """Récupère cours réel + techniques pour une liste de tickers candidats au swap."""
    lines = []
    for t in tickers:
        quote = prices.get_quote(t)
        price = quote.get("price")
        if not price:
            lines.append(f"- {t} : cours indisponible (ticker incorrect ?)")
            continue
        sym = prices.currency_symbol(quote.get("currency", "EUR"))
        chg = quote.get("change_pct", 0)
        tech = prices.get_technicals(t)
        tech_str = ""
        if tech:
            rsi = tech.get("rsi")
            mom = tech.get("momentum_1m")
            vol = tech.get("vol_ratio")
            parts = []
            if rsi is not None:
                parts.append(f"RSI {rsi}")
            if mom is not None:
                parts.append(f"mom1m {mom:+.1f}%")
            if vol is not None:
                parts.append(f"vol {vol:.2f}x")
            if parts:
                tech_str = f" | {', '.join(parts)}"
        lines.append(f"- {t} : {sym}{price} ({chg:+.2f}% J-1){tech_str}")
    return "\n".join(lines) if lines else "Aucun cours récupéré."


def weekly_swap_analysis(send_fn) -> None:
    """Analyse hebdomadaire en 2 étapes : d'abord identification des tickers candidats,
    puis fetch des cours réels avant de générer l'analyse complète avec les vrais prix."""
    import tg as _tg
    if _tg.silencieux():        # message seul, aucune action : pas d'IA
        print(f"[silencieux] weekly_swap_analysis sautée")
        return
    print(f"[{datetime.now(PARIS).strftime('%Y-%m-%d %H:%M:%S')}] Analyse swap hebdo...")
    try:
        ai = get_provider()
        snapshot = _portfolio_snapshot()
        macro = research.market_context()
        cash = portfolio.get_cash()

        ctx = _trading_context()
        ctx_block = f"\n--- CONTEXTE PERSONNEL ---\n{ctx}\n" if ctx else ""

        # ÉTAPE 1 — identifier les tickers candidats (sans prix, sans SL/TP)
        step1_prompt = f"""{TRADER_SYSTEM}
{ctx_block}
PORTEFEUILLE
{snapshot}

CONTEXTE MARCHÉ
{macro}

MISSION ÉTAPE 1 — IDENTIFICATION UNIQUEMENT
Cash disponible : {cash}€

Un swap n'est PAS obligatoire. Ne swappe QUE si une position remplit un de ces critères :
- thèse clairement invalidée (cassure de support, catalyseur raté, news négative dure), OU
- momentum durablement négatif SANS potentiel restant vers le TP, OU
- SL réellement menacé ET pas de catalyseur proche pour rebondir.

NE PAS swapper une position qui :
- conserve un potentiel raisonnable vers son TP (objectif analyste au-dessus du cours), OU
- a un catalyseur daté proche (résultats, etc.), OU
- est trop petite pour que la rotation vaille les frais (valeur < ~600€ → friction > gain marginal).

Si AUCUNE position ne mérite un swap, réponds EXACTEMENT :
NE_RIEN_FAIRE: [raison en 1 ligne]

Sinon, réponds UNIQUEMENT dans ce format, sans analyse ni commentaire :
VENDRE: TICKER_A
ACHETER: TICKER_B
ACHETER: TICKER_C (optionnel)
RAISON_VENTE: [1 ligne — pourquoi la thèse est cassée, pas juste "momentum faible"]
RAISON_ACHAT_B: [1 ligne]"""

        step1 = ai.complete(step1_prompt, max_tokens=250).strip()
        print(f"[swap step1] {step1}")

        date = datetime.now(PARIS).strftime("%d/%m/%Y")

        # Décision explicite de ne rien faire → on respecte et on s'arrête là
        if "NE_RIEN_FAIRE" in step1.upper():
            reason = step1.split(":", 1)[1].strip() if ":" in step1 else "aucune rotation justifiée"
            send_fn(
                f"🔄 ANALYSE SWAP — {date}\n\n"
                f"✋ AUCUN SWAP CETTE SEMAINE\n{reason}\n\n"
                f"Les positions actuelles gardent leur potentiel — la rotation "
                f"générerait des frais sans gain net. On conserve."
            )
            return

        # Extraction des tickers candidats à l'achat
        buy_tickers = re.findall(r'ACHETER\s*:\s*([A-Z][A-Z0-9]{0,7}(?:\.[A-Z]{1,3})?)', step1)
        if not buy_tickers:
            # Fallback : pas de candidat identifié
            send_fn(f"🔄 ANALYSE SWAP — {date}\n\n{step1}\n\n⚠️ Aucun ticker candidat extrait — relance manuelle si besoin.")
            return

        # ÉTAPE 2 — fetch cours réels pour les candidats
        candidates_data = _fetch_candidate_prices(buy_tickers)
        print(f"[swap step2 prices] {candidates_data}")

        # ÉTAPE 3 — analyse complète avec cours réels injectés
        step2_prompt = f"""{TRADER_SYSTEM}
{FORMAT_TELEGRAM}
{ctx_block}
PORTEFEUILLE
{snapshot}

CONTEXTE MARCHÉ
{macro}

COURS RÉELS EN TEMPS RÉEL — CANDIDATS AU SWAP (source Yahoo Finance, prix du jour) :
{candidates_data}

MISSION — ANALYSE DE ROTATION HEBDOMADAIRE
Cash disponible : {cash}€

Pré-sélection issue de l'analyse : {step1}

Maintenant rédige l'analyse complète :
1. Position(s) à vendre — raison en 1 ligne
2. Pour chaque candidat achat (en te basant UNIQUEMENT sur les cours réels ci-dessus) :
   - Entrée : utilise le cours réel fourni ± 0.5% max (jamais un prix de mémoire)
   - SL : -{_SL}% du cours réel
   - TP : +{_TP}% minimum du cours réel (plus si catalyseur fort)
   - Ratio risque/rendement chiffré
   - Raison du choix
3. ARBITRAGE HONNÊTE — compare le candidat à la position à vendre :
   - La position à vendre a-t-elle ENCORE du potentiel vers son TP (objectif analyste,
     catalyseur proche) ? Si oui, le swap doit être nettement supérieur pour se justifier.
   - Friction : combien de titres, quelle valeur ? Un swap sur < ~600€ ne vaut souvent
     pas les frais — dis-le clairement si c'est le cas.
   - Le R/R du candidat bat-il VRAIMENT celui de garder la position actuelle ?
4. CONCLUSION — sois prêt à dire NON : "swapper maintenant" OU "conserver, ne pas swapper"
   (avec la raison). Ne recommande un swap QUE si l'avantage est net et chiffré. Dans le
   doute, conserver. Cette conclusion doit être cohérente avec ce qu'un /research dirait
   sur la position concernée."""

        result = _strip_markdown(ai.complete(step2_prompt, max_tokens=800))
        send_fn(f"🔄 ANALYSE SWAP — {date}\n\n{result}")

    except Exception as e:
        print(f"Erreur weekly swap: {e}")
        send_fn(f"⚠️ Erreur analyse swap: {e}")


def _validate_tickers(text: str) -> str:
    """Extrait les tickers du texte IA et avertit pour ceux non reconnus par yfinance."""
    import yfinance as yf
    found = re.findall(r'\(([A-Z][A-Z0-9]{1,7}(?:\.[A-Z]{1,3})?)\)', text)
    bad = []
    for t in set(found):
        try:
            hist = yf.Ticker(t).history(period="5d")
            if hist.empty:
                bad.append(t)
        except Exception:
            bad.append(t)
    if bad:
        text += (
            f"\n\n⚠️ TICKER(S) NON VERIFIE(S) : {', '.join(bad)}\n"
            "Ces tickers n'ont pas de cours sur Yahoo Finance — verifie le symbole exact avant de passer un ordre."
        )
    return text


def research_ticker(send_fn, ticker: str, question: str = "",
                    min_tp_pct: float | None = None,
                    confirm_mode: bool = False) -> None:
    """
    Analyse approfondie d'un ticker. Si question fournie, répond à cette question précise.
    min_tp_pct : remplace le TP minimum par défaut (+DEFAULT_TP_PCT%) — utilisé par le
    moteur autonome pour confirmer un trade court terme à objectif réduit sans que le
    critère +10% ne le fasse rejeter à tort.
    confirm_mode : confirmation pré-achat du moteur autonome. Le titre a DÉJÀ été
    validé par l'analyse complète du scan/briefing — le research ne re-juge pas
    l'opportunité, il cherche uniquement un défaut DISQUALIFIANT (même contrat que
    SCREEN_DIRECTIVE). Sans ce mode, le research re-analysait librement et vetoait
    sur des motifs interdits (volume faible, résistance proche) → aucun trade ne
    passait jamais les deux couches.
    """
    try:
        ai   = get_provider()
        ctx  = _trading_context()
        ctx_block = f"\nCONTEXTE PERSONNEL\n{ctx}\n" if ctx else ""

        # Cherche si le ticker est en portefeuille
        # Correspondance : ticker exact, ticker sans suffixe, nom de position
        data      = portfolio.load()
        positions = data.get("positions", {})
        query_up  = ticker.upper()
        query_base = query_up.split(".")[0]  # ex: "EXENS" depuis "EXENS.PA"

        held_name = None
        held      = None
        for pos_name, cfg in positions.items():
            stored = cfg["ticker"].upper()
            stored_base = stored.split(".")[0]
            if (stored == query_up
                    or stored_base == query_base
                    or pos_name.upper() == query_up
                    or pos_name.upper() == query_base):
                held      = cfg
                held_name = pos_name
                break

        # Fallback flou : nom de société complet vs mnémonique abrégé
        # (ex: /research EXOSENS → position EXENS, /research ILLUMINA → ILMN)
        if not held and positions:
            import difflib

            def _subseq(short: str, long_: str) -> bool:
                """Les lettres de short apparaissent dans l'ordre dans long_."""
                it = iter(long_)
                return all(ch in it for ch in short)

            scores = {}
            for pos_name, cfg in positions.items():
                stored_base = cfg["ticker"].upper().split(".")[0]
                score = max(
                    difflib.SequenceMatcher(None, query_base, pos_name.upper()).ratio(),
                    difflib.SequenceMatcher(None, query_base, stored_base).ratio(),
                )
                # Mnémonique (≥4 lettres) contenu en ordre dans le nom tapé
                if (len(stored_base) >= 4 and len(query_base) > len(stored_base)
                        and _subseq(stored_base, query_base)):
                    score = max(score, 0.9)
                scores[pos_name] = score
            best = max(scores, key=scores.get)
            if scores[best] >= 0.75:
                held      = positions[best]
                held_name = best
                send_fn(f"ℹ️ {ticker} interprété comme ta position {best} "
                        f"({positions[best]['ticker']})")

        # Utilise le ticker stocké (exact) pour toutes les requêtes de données
        real_ticker = held["ticker"] if held else ticker

        # Fail-safe : ticker inconnu et non détenu → suggestions Yahoo au lieu
        # d'une analyse complète sur un symbole qui ne cote pas
        if not held and not prices.get_quote(real_ticker).get("price"):
            sugg = prices.search_ticker(ticker, max_results=3)
            if sugg:
                lines = [f"❓ {ticker} ne cote pas sur Yahoo Finance. Tu cherchais peut-être :"]
                for s in sugg:
                    lines.append(f"  • {s['symbol']} — {s['name']} ({s['exchange']})")
                lines.append(f"\nRelance : /research {sugg[0]['symbol']}")
                send_fn("\n".join(lines))
                return
            send_fn(f"❓ {ticker} introuvable sur Yahoo Finance — vérifie le format "
                    f"(.PA pour Paris, .DE pour Xetra, rien pour NYSE/NASDAQ).")
            return

        web       = research.research_stock(real_ticker)
        catalysts = research.search_catalysts(real_ticker)
        tech      = prices.get_technicals(real_ticker)
        funds     = prices.get_fundamentals(real_ticker)
        pctx      = prices.get_price_context(real_ticker)
        yf_news   = prices.get_yf_news(real_ticker)
        social    = research.get_social_sentiment(real_ticker)

        tech_block = ""
        if tech:
            rsi = tech.get("rsi", "N/A")
            mom = tech.get("momentum_1m", "N/A")
            vol = tech.get("vol_ratio", "N/A")
            tech_block = (
                f"\nINDICATEURS TECHNIQUES\n"
                f"- RSI 14j : {rsi}\n"
                f"- Momentum 1 mois : {mom:+}%\n"
                f"- Volume ratio : {vol}x moyenne 20j\n"
            )
        if pctx:
            tech_block += (
                f"- Performance 1 an : {pctx['perf_1y']:+}%"
                + (f" | 3 mois : {pctx['perf_3m']:+}%" if "perf_3m" in pctx else "") + "\n"
                f"- Range 52 semaines : +{pctx['from_52w_low']}% vs plus bas, "
                f"{pctx['from_52w_high']}% vs plus haut\n"
            )

        funds_lines = []
        if funds.get("analyst_target"):
            funds_lines.append(f"- Objectif analyste moyen : {funds['analyst_target']}")
        if funds.get("pe"):
            funds_lines.append(f"- P/E : {funds['pe']}")
        if funds.get("beta"):
            funds_lines.append(f"- Beta : {funds['beta']}")
        if funds.get("week52_low") and funds.get("week52_high"):
            funds_lines.append(f"- Range 52 semaines : {funds['week52_low']} — {funds['week52_high']}")
        if funds.get("market_cap_m"):
            funds_lines.append(f"- Capitalisation : {funds['market_cap_m']:.0f}M€")
        if "analyst_buy" in funds:
            funds_lines.append(
                f"- Consensus analystes : {funds['analyst_buy']} Achat / "
                f"{funds['analyst_hold']} Neutre / {funds['analyst_sell']} Vente"
            )
        if funds.get("next_earnings"):
            funds_lines.append(f"- Prochains résultats : {_earnings_note(funds['next_earnings'])}")
        funds_block = ("\nFONDAMENTAUX\n" + "\n".join(funds_lines)) if funds_lines else ""

        news_block = ""
        if yf_news:
            news_lines = [f"- {n.get('date', '')} {n['title']} ({n['publisher']})"
                  + (f" — {n['summary'][:200]}" if n.get("summary") else "")
                  for n in yf_news]
            news_block = "\nACTUALITÉS RÉCENTES (Yahoo Finance)\n" + "\n".join(news_lines)

        chart_txt   = _analyze_chart(real_ticker, ai)
        chart_block = f"\nANALYSE GRAPHIQUE (vision IA)\n{chart_txt}\n" if chart_txt else ""

        if held:
            quote = prices.get_quote(held["ticker"])
            _b    = portfolio.best_price(held, quote)
            price = _b["price"] or "?"
            sym   = prices.currency_symbol(_b["currency"])
            chg   = ((price - held["entry_price"]) / held["entry_price"]) * 100 if isinstance(price, float) else 0
            pnl   = (price - held["entry_price"]) * held["qty"] if isinstance(price, float) else 0
            pct_to_tp = ((held["target_high"] - price) / price * 100) if isinstance(price, float) else "?"
            pct_to_sl = ((price - held["target_low"]) / price * 100) if isinstance(price, float) else "?"

            social_block = f"\nSENTIMENT SOCIAL\n{social}" if social and "aucune donnée" not in social else ""
            question_block = f"\nQUESTION SPÉCIFIQUE : {question}" if question else ""
            prompt = f"""{TRADER_SYSTEM}
{FORMAT_TELEGRAM}
{ctx_block}
JE DÉTIENS {ticker} — ANALYSE MA POSITION, PAS UNE NOUVELLE ENTRÉE.

MA POSITION
- Cours actuel : {sym}{price} ({chg:+.2f}%)
- PRU : {sym}{held['entry_price']} | {held['qty']} titres | P&L : {sym}{pnl:+.0f}
- SL actuel : {sym}{held['target_low']} (marge : {pct_to_sl:.1f}%)
- TP actuel : {sym}{held['target_high']} (potentiel restant : {pct_to_tp:.1f}%)
{tech_block}{funds_block}{news_block}{social_block}{chart_block}
RECHERCHE WEB
{web}

CATALYSEURS IMMINENTS
{catalysts}
{question_block}
INTERDICTIONS ABSOLUES : ne mentionne pas de point d'entrée, pas de "si tu n'as pas encore la position", pas de signal ACHAT, pas de niveau d'achat recommandé. Je suis déjà en position — tout conseil d'entrée est hors sujet.

RÉPONDS EN 3 BLOCS UNIQUEMENT :

POTENTIEL RESTANT
- L'action a-t-elle encore du chemin vers le TP ? Pourquoi ?
- Quels catalyseurs peuvent débloquer la hausse ?
- Quels risques peuvent faire plonger le cours ?

MON SL / TP SONT-ILS ENCORE BONS ?
- Faut-il remonter le SL pour protéger des gains, ou le laisser ?
- Le TP est-il toujours réaliste au vu des news ?

DÉCISION
- Réponds directement à la question spécifique si elle est posée.
- CONSERVER / VENDRE MAINTENANT / ALLÉGER / AJUSTER SL ou TP — aucune autre option.
- Une phrase de justification. Pas de bla-bla."""

        else:
            social_block = f"\nSENTIMENT SOCIAL\n{social}" if social and "aucune donnée" not in social else ""
            question_block = f"\nQUESTION SPÉCIFIQUE : {question}" if question else ""
            confirm_directive = ""
            if confirm_mode:
                confirm_directive = f"""{SCREEN_DIRECTIVE}
⚡ MODE CONFIRMATION PRÉ-ACHAT — PRIME SUR TON INSTINCT DE PRUDENCE :
Ce titre a DÉJÀ été validé ACHAT aujourd'hui par l'analyse complète (filtre
quantitatif + validation IA avec web, news, graphique). Ton rôle N'EST PAS de
re-juger l'opportunité ni d'exiger un meilleur point d'entrée : c'est un
DERNIER contrôle pour détecter un défaut DISQUALIFIANT apparu depuis ou manqué
(voir liste dans la directive ci-dessus : couteau qui tombe, RSI > 80, news
invalidante, OPA plafonnée, illiquidité réelle).
« volume faible », « résistance proche », « consolidation », « attendre un
repli » ne sont PAS des défauts disqualifiants — ne les utilise JAMAIS pour
rejeter. Si aucun défaut disqualifiant concret → SIGNAL : ACHAT.
"""
            short_directive = ""
            if min_tp_pct:
                short_directive = f"""
⚡ DIRECTIVE PRIORITAIRE — TRADE COURT TERME (GAIN RÉDUIT) — PRIME SUR TOUT :
Ce trade vise +{min_tp_pct}% en 1 à 5 jours. La règle « TP minimum +{_TP}% » est
SUSPENDUE pour cette analyse — y compris si le contexte personnel ou les règles
ci-dessus la mentionnent. INTERDIT de reformuler la question en trade à +{_TP}%,
INTERDIT de proposer un autre TP. Juge UNIQUEMENT la probabilité que le cours
atteigne +{min_tp_pct}% AVANT de toucher le SL dans les 1-5 prochains jours
(momentum, distance à la résistance, volume). SIGNAL : ACHAT si probable,
NEUTRE ou ÉVITER sinon — sur CE trade, pas un autre.
"""
            prompt = f"""{TRADER_SYSTEM}
{ANALYSIS_RULES}
{TICKER_RULES}
{FORMAT_TELEGRAM}
{ctx_block}{confirm_directive}{short_directive}
TICKER ANALYSÉ : {ticker} — JE NE DÉTIENS PAS CETTE ACTION.
{tech_block}{funds_block}{news_block}{social_block}{chart_block}
RECHERCHE WEB
{web}

CATALYSEURS IMMINENTS
{catalysts}
{question_block}
Y a-t-il une opportunité d'entrée sur {ticker} ?
Réponds directement à la question spécifique si elle est posée.
Format : SIGNAL (ACHAT / NEUTRE / ÉVITER), prix d'entrée, SL (-{_SL}%), TP (+{f"{min_tp_pct:.1f}" if min_tp_pct else _TP}% minimum — plus haut si le potentiel le justifie, % exact obligatoire), catalyseur principal, risque (LOW/MEDIUM/HIGH).
Si NEUTRE ou ÉVITER : explique pourquoi en 2 lignes max."""

        result = _strip_markdown(ai.complete(prompt, max_tokens=600))
        if not held:
            result = _validate_tickers(result)
        label = f"{held_name} ({real_ticker})" if held else real_ticker
        send_fn(f"🔍 ANALYSE {label}\n\n{result}")

    except Exception as e:
        send_fn(f"Erreur analyse {ticker}: {e}")


def _quant_screen(universe: list[str], held_tickers: set[str],
                  regime: str = "BULL", index_mom: float = 0.0,
                  precomputed: dict[str, dict] | None = None) -> list[dict]:
    """
    Filtre quantitatif parallèle sur tout l'univers de scan.

    STRATÉGIE VALIDÉE PAR LA RECHERCHE (Phase 1, 07/2026) — on classe par
    momentum 12 mois HORS dernier mois (Jegadeesh & Titman 1993), PLUS JAMAIS
    par momentum 1 mois : à cet horizon les gagnants s'inversent (Jegadeesh
    1990, Lehmann 1990) — c'est ce qui a produit les achats de sommets
    (RSI 65-75, +11-18% sur le mois) et la série de pertes de 06-07/2026.

    Filtres communs BULL/NEUTRAL :
      - cours > MM200 (filtre de tendance — Moskowitz-Ooi-Pedersen 2012)
      - mom_12_1 > 0 (formation momentum positive)
      - RSI dans [RSI_ENTRY_MIN, RSI_ENTRY_MAX] : on achète le PULLBACK dans
        la tendance, pas la surchauffe
      - momentum 1 mois ≥ ENTRY_MIN_MOM_1M (défaut 0 : on n'achète pas ce
        qui stagne — le KPI est la vitesse du gain) et jamais sous
        ENTRY_CRASH_MOM_1M (-12% : le repli est OK, l'effondrement non)

    BULL       : score = mom_12_1 (plafonné à 80 pour écarter les loteries).
    NEUTRAL    : idem + force relative > 0 exigée. Score = 0.5×mom_12_1 + 0.5×rel.
    CORRECTION : défensif — force_relative > 0, RSI 28-70, cours > MM200.
                 Score = rel. Fallback si 0 candidats : force_relative > -3%.
    CRISIS     : retourne [] immédiatement, aucun trade.
    """
    from config import (RSI_ENTRY_MIN, RSI_ENTRY_MAX, ATR_SL_MULT, MAX_SL_PCT,
                        ENTRY_MIN_MOM_1M, ENTRY_CRASH_MOM_1M)

    if regime == "CRISIS":
        return []

    candidates = [t for t in universe if t.upper() not in held_tickers]
    # Valeurs que BD a déclarées non négociables : les classer coûterait une
    # validation IA complète pour un ordre qu'il refusera à l'identique.
    try:
        import bd_blocklist
        bloques = bd_blocklist.tickers_bloques()
        if bloques:
            avant = len(candidates)
            candidates = [t for t in candidates if t.upper() not in bloques]
            if avant != len(candidates):
                print(f"[screen] {avant - len(candidates)} valeur(s) écartée(s) "
                      f"— non négociables chez BD")
    except Exception as e:
        print(f"[screen] blocklist indisponible : {e}")
    precomputed = precomputed or {}

    def fetch_one(ticker):
        # Indicateurs déjà calculés en lot (univers étendu) : on évite un appel
        # d'un an d'historique par ticker, impossible à tenir sur des milliers
        # de valeurs. Format strictement identique à get_technicals — contrôle
        # d'équivalence fait le 29/07/2026, 0 écart.
        tech = precomputed.get(ticker) or prices.get_technicals(ticker)
        if not tech:
            return None
        rsi  = tech.get("rsi")
        mom  = tech.get("momentum_1m")
        vol  = tech.get("vol_ratio") or 1.0
        m121 = tech.get("mom_12_1")
        above_ma = tech.get("above_ma200")
        if rsi is None or mom is None:
            return None
        # VETO QUALITÉ D'ENTRÉE, appliqué DÈS LE SCREEN — même logique que le
        # veto volatilité plus bas : `lessons.entry_quality_veto` écarte les
        # défauts que le post-mortem ne savait nommer qu'APRÈS la perte (volume
        # sous sa moyenne 20 j, envolée du dernier mois). Les filtrer ici évite
        # de leur brûler une validation IA et de les proposer dans /scan.
        # `tech` brut et non `vol` : ce dernier vaut 1.0 quand la donnée manque,
        # ce qui transformerait une absence d'information en feu vert.
        import lessons as _lessons
        if _lessons.entry_quality_veto(tech):
            return None

        rel = round(mom - index_mom, 1)  # force relative vs indice
        base = {"ticker": ticker, "rsi": rsi, "mom_1m": mom, "mom_12_1": m121,
                "vol_ratio": vol, "rel_strength": rel,
                "atr_pct": tech.get("atr_pct"),
                "above_ma200": above_ma,
                "vol_ratio_20_250": tech.get("vol_ratio_20_250")}

        if regime == "CORRECTION":
            if rsi > 70 or rsi < 28 or above_ma is False:
                return None
            base["score"] = round(rel * (1 + vol * 0.2), 2)
            # Premier passage : rel > 0 (mieux que l'indice)
            return base

        # BULL / NEUTRAL — mêmes fondations, exigence de force relative en NEUTRAL
        if above_ma is not True:          # MM200 inconnue (IPO) = pas de thèse tendance
            return None
        if m121 is None or m121 <= 0:
            return None
        if not (RSI_ENTRY_MIN <= rsi <= RSI_ENTRY_MAX):
            return None
        # Momentum 1 mois : DEUX seuils, pas un. L'effondrement est un veto dur
        # (le repli est OK, la chute non) ; le plancher, lui, sert la VITESSE —
        # un titre plat depuis un mois peut finir gagnant, mais lentement, et le
        # capital dort pendant ce temps. Carrefour, entré le 19/08/2026 à -2.5%
        # de momentum 1 mois, n'avait rien fait 8 jours plus tard.
        if mom < ENTRY_CRASH_MOM_1M or mom < ENTRY_MIN_MOM_1M:
            return None
        # VETO VOLATILITÉ, appliqué DÈS LE SCREEN (29/07/2026). validate_candidate
        # rejette déjà tout titre dont le SL technique (ATR_SL_MULT × ATR)
        # dépasse MAX_SL_PCT — autant ne pas le classer ni lui brûler une
        # validation IA. Sans ce filtre, l'ouverture de l'univers US (2500
        # valeurs) faisait remonter en tête des micro-caps biotech à +485% ou
        # +785% sur 12 mois : le plafond de score (80) limite leur note mais ne
        # les empêche pas de saturer le top 8, évinçant les valeurs de qualité.
        atr_screen = tech.get("atr_pct")
        if atr_screen and ATR_SL_MULT * atr_screen > MAX_SL_PCT:
            return None
        if regime == "NEUTRAL":
            if rel <= 0:
                return None
            base["score"] = round(0.5 * min(m121, 80) + 0.5 * rel, 2)
        else:  # BULL
            base["score"] = round(min(m121, 80), 2)
        return base

    results = []
    with ThreadPoolExecutor(max_workers=10) as executor:
        future_to_ticker = {executor.submit(fetch_one, t): t for t in candidates}
        for future in as_completed(future_to_ticker, timeout=120):
            try:
                r = future.result(timeout=20)
                if r:
                    results.append(r)
            except Exception as e:
                print(f"[quant_screen] {future_to_ticker.get(future, '?')}: {e}")

    all_results = sorted(results, key=lambda x: x["score"], reverse=True)

    # En CORRECTION : filtre rel > 0, fallback rel > -3% si vide
    if regime == "CORRECTION":
        strong = [r for r in all_results if r["rel_strength"] > 0]
        if strong:
            return strong
        fallback = [r for r in all_results if r["rel_strength"] > -3]
        print(f"[quant_screen] CORRECTION fallback rel>-3% : {len(fallback)} candidats")
        return fallback

    return all_results


def _extract_tickers(text: str) -> list[str]:
    """Extrait les tickers format Yahoo Finance d'un texte (ex: GET.PA, MSFT, BP.L)."""
    return list(dict.fromkeys(re.findall(
        r'\b([A-Z]{2,8}(?:\.[A-Z]{1,3})?)\b', text
    )))


def world_scan_universe() -> tuple[list, dict, dict]:
    """Univers du scan complet : liste manuelle + univers MONDIAL (toutes les
    bourses que BD traite en ligne, rafraîchi chaque matin) avec ses
    indicateurs précalculés. Repli sur le gisement US, puis sur la liste
    manuelle seule : jamais de scan sur des données mortes.

    Partagé par /scan, le briefing et le repli du mode autonome : le briefing
    ne regardait que les 149 valeurs manuelles (6 candidats, 28-29/10/2026)."""
    universe, ind, world_names = list(SCAN_UNIVERSE), {}, {}
    try:
        import market_universe as _mu
        _ind = _mu.load_indicators("world")
        if _ind:
            world_names = {e["ticker"]: e for e in _mu.load_cache("world", max_age_days=8)}
            # Seulement les tickers de l'univers courant (dédoublonné) :
            # le cache d'indicateurs peut en garder d'un passage antérieur.
            if world_names:
                _ind = {t: v for t, v in _ind.items() if t in world_names}
            src = "mondiaux"
        else:
            from config import SCAN_US_MIN_DOLLAR_VOLUME as _MINDV
            _ind = _mu.load_indicators("us") if _MINDV > 0 else {}
            if _ind:
                _liq = {e["ticker"]: e["dollar_volume"] for e in _mu.load_cache("us")}
                _ind = {t: v for t, v in _ind.items() if _liq.get(t, 0) >= _MINDV}
            src = "US"
        if _ind:
            extra = [t for t in _ind if t not in set(universe)]
            universe += extra
            ind = _ind
            print(f"[scan] univers étendu : {len(SCAN_UNIVERSE)} manuels "
                  f"+ {len(extra)} {src} = {len(universe)}")
        else:
            print("[scan] caches univers absents/périmés — liste manuelle seule")
    except Exception as _ue:
        print(f"[scan] univers étendu indisponible : {_ue}")
    return universe, ind, world_names


def scan_opportunities(send_fn, ticker: str = None, progress_fn=None, update_fn=None,
                       universe: list = None, scan_label: str = "",
                       precomputed: dict | None = None) -> None:
    """
    Scanner pro en 3 étapes :
    - Étape 0 : filtre quantitatif parallèle sur ~100 actions réelles (RSI/momentum/volume)
    - Étape 1 : analyse IA des positions + context marché
    - Étape 2 : validation IA complète des top 8 candidats filtrés

    update_fn(text) — édite un message de progression en place (optionnel).
    Si fourni, tous les messages intermédiaires + ticker passent par update_fn.
    Le send_fn est réservé à l'envoi du résultat final.
    universe — sous-ensemble à scanner (défaut : SCAN_UNIVERSE complet).
    scan_label — préfixe d'en-tête (ex "🇺🇸 " pour un scan de séance US).
    """
    # ── Univers : liste manuelle + gisement US découvert automatiquement ──
    # SCAN_UNIVERSE est curatée à la main (149 valeurs). Le cache
    # market_universe apporte les actions US liquides issues de la liste
    # OFFICIELLE Nasdaq Trader — sans lui, on regarde 36 valeurs sur ~5000.
    # Repli silencieux sur la liste manuelle si le cache est absent ou périmé :
    # jamais de scan sur des données mortes.
    precomputed_tech: dict = precomputed or {}
    world_names: dict = {}
    if universe is None:
        universe, precomputed_tech, world_names = world_scan_universe()
    # Compat : progress_fn ancienne API → update_fn
    if progress_fn and not update_fn:
        _pf = progress_fn
        update_fn = lambda text: _pf(text.split("Analyse ")[-1].split("...")[0] if "Analyse " in text else text, 0, 0)
    _upd = update_fn if update_fn else send_fn

    # Recherche ciblée sur un ticker : pas de verrou (rapide, pas de conflit)
    if ticker:
        return research_ticker(send_fn, ticker)

    # Verrou : refuse un 2e scan tant qu'un scan complet tourne déjà
    if not _scan_lock.acquire(blocking=False):
        send_fn("⏳ Un scan est déjà en cours — patiente quelques instants, "
                "le résultat arrive. (Inutile de relancer /scan.)")
        return

    t_start = datetime.now(PARIS)
    try:
        ai = get_provider()
        cash = portfolio.get_cash()
        snapshot = _portfolio_snapshot()
        ctx = _trading_context()
        today_str = datetime.now(PARIS).strftime("%d/%m/%Y")

        held_tickers = {cfg["ticker"].upper() for cfg in portfolio.load().get("positions", {}).values()}

        # ── Détection du régime de marché ────────────────────────────────────
        regime_data  = prices.get_market_regime()
        regime       = regime_data["label"]
        index_mom    = regime_data.get("index_mom_avg", 0.0) or 0.0
        regime_summary = regime_data.get("summary", f"RÉGIME {regime}")

        REGIME_EMOJI = {"BULL": "🟢", "NEUTRAL": "🟡", "CORRECTION": "🔴", "CRISIS": "⛔"}
        emoji = REGIME_EMOJI.get(regime, "🟡")

        REGIME_SCAN_MODE = {
            "BULL":       "momentum standard",
            "NEUTRAL":    "momentum + qualité défensive",
            "CORRECTION": "force relative + bénéficiaires macro",
            "CRISIS":     "suspendu — préservation du capital",
        }
        scan_mode = REGIME_SCAN_MODE.get(regime, "standard")

        _upd(
            f"{scan_label}{emoji} {regime_summary}\n"
            f"Mode scan : {scan_mode}\n\n"
            f"Analyse quantitative de {len(universe)} actions... (~30 sec)"
        )

        # ── Étape 0 : filtre quantitatif parallèle ───────────────────────────
        screened = _quant_screen(universe, held_tickers, regime=regime,
                                 index_mom=index_mom, precomputed=precomputed_tech)
        print(f"[scan] régime={regime} | {len(screened)}/{len(universe)} candidats")

        # Achetable de façon RENTABLE à notre taille de position ? Les frais BD
        # imposent un minimum par marché (≈ 130 € Paris, 930 € US, 1 500 €
        # Xetra, 1 630 € Londres…). L'IA ne valide que ce qu'on peut acheter ;
        # le reste est montré à part — repéré, pas ignoré.
        hors_budget, us_pleins = [], []
        try:
            import sizing as _sz
            _cfg = portfolio.get_autonomous_config()
            _type = ((_cfg.get("budget_total") or 0)
                     / max(1, _cfg.get("max_positions") or 4))
            _taille = max(min(_sz.get_budget_info()["available"], cash),
                          _type or float(POSITION_BUDGET_MAX))
            viables, hors_budget = _split_by_fee_viability(screened, _taille)
            if hors_budget:
                print(f"[scan] {len(hors_budget)} candidat(s) non rentables à "
                      f"{_taille:.0f} € de ligne (frais du marché)")
            # Places US pleines (MAX_US_POSITIONS) : le moteur refuserait tout
            # achat US. Les envoyer à l'IA, c'était 8 analyses pour rien — le
            # top du classement mondial est presque toujours américain.
            _us_bloc = _sz.us_slots_block()
            if _us_bloc:
                us_pleins = [c for c in viables if "." not in c["ticker"]]
                viables   = [c for c in viables if "." in c["ticker"]]
                print(f"[scan] {len(us_pleins)} candidat(s) US écartés — {_us_bloc}")
            screened = viables
        except Exception as _fe:
            print(f"[scan] tri par rentabilité indisponible : {_fe}")

        # En CRISIS : analyse positions uniquement, aucun nouveau trade
        if regime == "CRISIS":
            macro = research.market_context()
            macro_ctx = _macro_context()
            ctx_block = f"\n{ctx}\n" if ctx else ""
            portf_prompt = f"""{TRADER_SYSTEM}
{FORMAT_TELEGRAM}
{macro_ctx}
{ctx_block}
{snapshot}

CONTEXTE MARCHÉ
{macro}

RÉGIME : CRISE (VIX > 40). Aucun nouveau trade.
TÂCHE : Pour chaque position, évalue le risque de poursuite de la baisse.
Donner : MAINTENIR / RÉDUIRE EXPOSITION / VENDRE — raison en 5 mots."""
            import tg as _tg
            portf_summary = ("(mode silencieux)" if _tg.silencieux() else
                             _strip_markdown(ai.complete(portf_prompt, max_tokens=600)))
            send_fn(
                f"⛔ SCAN SUSPENDU — RÉGIME CRISE\n\n"
                f"Nouveau trade impossible en panique de marché (VIX > 40).\n"
                f"Priorité : préserver le capital.\n\n"
                f"POSITIONS\n{portf_summary}\n\n💰 Cash: {cash}€"
            )
            return

        if not screened:
            send_fn(
                f"{emoji} SCAN — {regime_summary}\n\n"
                f"Aucun titre ne passe les filtres ({scan_mode}).\n"
                f"→ /research TICKER pour une analyse ciblée sur un titre précis."
            )
            return

        rel_label = " · force relative vs indice" if regime == "CORRECTION" else ""
        _upd(
            f"✅ {len(screened)} titres passent les filtres.\n"
            f"Analyse IA des top {min(SCAN_FIRST_WAVE, len(screened))}"
            + (f" (jusqu'à {min(SCAN_MAX_AI, len(screened))} si aucun ne passe)"
               if len(screened) > SCAN_FIRST_WAVE else "")
            + f"{rel_label}..."
        )

        # ── Étape 1 : analyse IA des positions en portefeuille ───────────────
        macro = research.market_context()
        macro_ctx = _macro_context()
        ctx_block = f"\n{ctx}\n" if ctx else ""

        positions_news = []
        for name, cfg in portfolio.load().get("positions", {}).items():
            for n in prices.get_yf_news(cfg["ticker"], max_items=2):
                positions_news.append(f"- {name} : {n['title']}")
        news_block = ("\nNEWS POSITIONS\n" + "\n".join(positions_news)) if positions_news else ""

        portf_prompt = f"""{TRADER_SYSTEM}
{FORMAT_TELEGRAM}
{macro_ctx}
{ctx_block}
{snapshot}
{news_block}

CONTEXTE MARCHÉ
{macro}

TÂCHE : Pour chaque position en portefeuille, donne 1 ligne :
MAINTENIR / SURVEILLER / VENDRE + raison en 5 mots max."""
        # Modèle principal, pas le cheap (06/11/2026) : un avis VENDRE est une
        # décision. Haiku avait conseillé de vendre BTSG le jour même où Opus
        # en avait validé l'achat — un modèle plus léger ne doit pas contredire
        # le jugement du modèle qui a pris la position.
        # Mode silencieux : ce commentaire n'est qu'un message (aucune
        # décision n'en dépend) — on n'appelle pas l'IA pour le taire ensuite.
        import tg as _tg
        portfolio_summary = ("(mode silencieux)" if _tg.silencieux() else
                             _strip_markdown(ai.complete(portf_prompt, max_tokens=600)))

        # ── Étape 2 : validation IA des top candidats filtrés ────────────────
        # Par vagues : le top SCAN_FIRST_WAVE, puis — tant qu'aucun ACHAT —
        # la suite du classement, jusqu'à SCAN_MAX_AI analyses IA ou
        # SCAN_TIME_BUDGET_S secondes. Les refus connus d'avance (résultats
        # imminents, cours > objectif analystes) sont écartés sans IA.
        opportunities = []
        rejected = []
        pre_vetoed = []
        n_ai = 0
        arret = ""
        catalysts_global = research.market_catalysts()

        for _scan_idx, item in enumerate(screened):
            t = item["ticker"]
            if n_ai >= SCAN_FIRST_WAVE and opportunities:
                break
            if n_ai >= SCAN_MAX_AI:
                arret = f"plafond de {SCAN_MAX_AI} analyses IA"
                break
            if (datetime.now(PARIS) - t_start).total_seconds() > SCAN_TIME_BUDGET_S:
                arret = f"temps du scan écoulé ({SCAN_TIME_BUDGET_S // 60} min)"
                break
            try:
                _pv = _pre_veto(t)
            except Exception as _pe:
                print(f"[scan] pré-veto {t} indisponible : {_pe}")
                _pv = None
            if _pv:
                print(f"[scan] {t} écarté sans IA — {_pv}")
                pre_vetoed.append(f"{t} ({_pv})")
                continue
            n_ai += 1
            if n_ai == SCAN_FIRST_WAVE + 1:
                print(f"[scan] aucun ACHAT dans le top {SCAN_FIRST_WAVE} — on continue "
                      f"dans le classement")
            print(f"[scan] validation IA {n_ai} (rang {_scan_idx + 1}/{len(screened)}) : {t}")
            try:
                _upd(f"🔍 Analyse {t}... (rang {_scan_idx + 1}/{len(screened)}, "
                     f"analyse IA n°{n_ai})")
            except Exception:
                pass
            # SOURCE DE DÉCISION UNIQUE — même moteur que briefing/gate, mode standard
            # Une panne IA sur UN candidat ne doit pas faire tomber tout le scan
            # (plus de secours Opus sur les décisions — garde-fou budget).
            try:
                res = validate_candidate(t, mode="standard", regime=regime,
                                         regime_summary=regime_summary, index_mom=index_mom,
                                         item=item, cash=cash, ai=ai)
            except Exception as _ve:
                print(f"[scan] validation {t} impossible : {_ve}")
                rejected.append(f"- {t} : analyse IA indisponible ({str(_ve)[:60]})")
                continue
            current_price = res.get("price")
            if not current_price:
                continue
            q_cur, q_sym, q_fx = res["currency"], res["sym"], res["fx"]
            company_name = res.get("company_name", t)
            company_sector = res.get("company_sector", "")
            if res.get("verdict") != "ACHAT":
                label = f"{company_name} ({t})" if company_name != t else t
                rejected.append(f"- {label} : {res.get('reason', 'écarté')}")
                continue
            val = res["raw"]

            # Feature scan→ordre : sizing affiché + commande prête à l'emploi.
            # Budget configurable via .env : POSITION_BUDGET_PCT / POSITION_BUDGET_MAX
            try:
                price_eur = current_price * q_fx
                # Sizing : si le mode autonome est actif, on affiche EXACTEMENT
                # ce que le moteur ferait (compute_position_size, source unique).
                # Sinon seulement, on retombe sur le budget manuel .env.
                # Motif : le 28/07/2026 le scan proposait LLY à 89% du cash — une
                # taille que le moteur refusait. Suivre l'affichage à la main
                # revenait à contourner ses propres garde-fous.
                auto_qty = None
                auto_reason = ""
                try:
                    import sizing as _ae
                    if portfolio.get_autonomous_config().get("enabled"):
                        _sl_pre = re.search(r"\bSL\s*:?\s*[$€£]?\s*(\d+(?:[.,]\d+)?)", val)
                        if _sl_pre:
                            # MÊME enveloppe que le moteur : budget autonome
                            # libre plafonné au cash réel. Passer le cash total
                            # ferait diverger l'affichage du balayage de
                            # reliquat de celui réellement appliqué à l'ordre.
                            _avail = min(_ae.get_budget_info()["available"], cash)
                            _plan = _ae.compute_position_size(
                                t, current_price,
                                float(_sl_pre.group(1).replace(",", ".")),
                                _avail,
                            )
                            auto_qty = _plan["qty"]
                            auto_reason = _plan["veto"] or _plan["reason"]
                except Exception as _se:
                    print(f"[scan] sizing autonome {t}: {_se}")

                if auto_qty is not None and auto_qty < 1:
                    # Le moteur refuserait la position : ne PAS afficher de
                    # commande manuelle, ce serait inviter à passer outre.
                    val += f"\n🚫 Le moteur autonome refuserait cette entrée : {auto_reason}"
                    opportunities.append(val)
                    continue

                qty_sugg = auto_qty if auto_qty else (
                    max(1, int(min(cash * POSITION_BUDGET_PCT / 100,
                                   POSITION_BUDGET_MAX) / price_eur)) if price_eur else 1
                )
                cost_eur = qty_sugg * price_eur
                fx_note = (f" ({qty_sugg * current_price:.0f}{q_sym}, taux {q_fx:.3f})"
                           if q_cur != "EUR" else "")
                origin = "taille moteur autonome" if auto_qty else "budget manuel"
                val += (
                    f"\n→ Taille : {qty_sugg} titres ≈ {cost_eur:.0f}€{fx_note} "
                    f"({cost_eur / cash * 100:.0f}% du cash — {origin})"
                )
                blocked = None
                try:
                    import sizing as _ae2
                    blocked = _ae2.entry_blocked_reason()
                except Exception:
                    pass
                from config import auto_buy_allowed as _aba
                if auto_qty and not blocked and not _aba(t):
                    val += ("\n🌍 Marché sans achat automatique (pas encore vérifié "
                            f"sur BD) — à passer à la main :\n"
                            f"   /ordre acheter {t} {qty_sugg} limite {current_price}")
                elif auto_qty and not blocked:
                    val += "\n🤖 Le bot passera cet ordre automatiquement au prochain cycle."
                elif auto_qty and blocked:
                    val += (f"\n⏸️ Pas d'entrée auto : {blocked}\n"
                            f"→ Pour le faire à la main (mode Playwright) :\n"
                            f"   /ordre acheter {t} {qty_sugg} limite {current_price}")
                else:
                    val += (f"\n→ Passer l'ordre (mode Playwright) :\n"
                            f"   /ordre acheter {t} {qty_sugg} limite {current_price}")
                # Reprend le SL/TP conseillés par l'IA (TP stretch inclus) pour
                # que l'ordre de protection reflète exactement le conseil donné.
                sl_m = re.search(r"\bSL\s*:?\s*[$€£]?\s*(\d+(?:[.,]\d+)?)", val)
                tp_m = re.search(r"\bTP\s*:?\s*[$€£]?\s*(\d+(?:[.,]\d+)?)", val)
                if sl_m and tp_m:
                    sl_v = float(sl_m.group(1).replace(",", "."))
                    tp_v = float(tp_m.group(1).replace(",", "."))
                    if sl_v < current_price < tp_v:
                        # Plafond mécanique : un TP au-delà de 2x l'objectif
                        # minimum est hors horizon court terme (objectif 12 mois
                        # pris pour un TP) — on le ramène au plafond.
                        tp_cap = round(current_price * (1 + 2 * DEFAULT_TP_PCT / 100), 2)
                        capped = ""
                        if tp_v > tp_cap:
                            capped = f" — TP IA {tp_v}{q_sym} hors horizon, plafonné"
                            tp_v = tp_cap
                        tp_pct = (tp_v / current_price - 1) * 100
                        stretch = f" (TP +{tp_pct:.0f}%{capped})" if tp_pct >= 11 or capped else ""
                        val += (
                            f"\n   puis protection : /ordre vendre {t} {qty_sugg} "
                            f"expert {sl_v} {tp_v}{stretch}"
                        )

                        # ── Rentabilité nette de TOUS les frais, en EUR ───────
                        # Courtage (barème par tranches) + commission de change
                        # + TTF française à l'achat : sur une grande valeur
                        # française la TTF dépasse le courtage à elle seule.
                        roundtrip = roundtrip_fee(t, cost_eur)
                        gain_ratio = min_gain_fee_ratio(t)
                        gross_tp  = qty_sugg * (tp_v - current_price) * q_fx
                        net_tp    = gross_tp - roundtrip
                        loss_sl   = qty_sugg * (current_price - sl_v) * q_fx + roundtrip
                        fee_pct   = roundtrip / cost_eur * 100 if cost_eur else 0
                        parts = [f"courtage {2 * brokerage_fee(t, cost_eur):.2f}€"]
                        if is_foreign_currency(t):
                            parts.append(f"change {2 * cost_eur * FX_COMMISSION_RATE:.2f}€")
                        if _ttf_liable(t):
                            parts.append(f"TTF {cost_eur * TTF_RATE:.2f}€")
                        val += (
                            f"\n💸 Frais A/R ≈ {roundtrip:.2f}€ ({fee_pct:.1f}% de la position)"
                            f" — {' + '.join(parts)}"
                            f"\n   Gain net au TP ≈ +{net_tp:.0f}€ | Perte au SL ≈ -{loss_sl:.0f}€"
                        )
                        # Garde : si les frais mangent une part trop grande du gain
                        if gross_tp > 0 and gross_tp < roundtrip * gain_ratio:
                            val += (
                                f"\n⚠️ Frais élevés vs gain visé : position trop petite "
                                f"pour ce trade (gain {gross_tp:.0f}€ < {gain_ratio:.0f}× frais). "
                                f"Augmente la taille ou passe ton tour."
                            )
            except Exception:
                pass

            opportunities.append(val)
            # Stocke pour le moteur autonome (Option B)
            try:
                entry_m = re.search(r"Entr[ée]e?\s*:?\s*[$€£]?\s*(\d+(?:[.,]\d+)?)", val)
                sl_m    = re.search(r"\bSL\s*:?\s*[$€£]?\s*(\d+(?:[.,]\d+)?)", val)
                tp_m    = re.search(r"\bTP\s*:?\s*[$€£]?\s*(\d+(?:[.,]\d+)?)", val)
                if entry_m and sl_m and tp_m:
                    portfolio.add_pending_opportunity(
                        t,
                        float(entry_m.group(1).replace(",", ".")),
                        float(sl_m.group(1).replace(",", ".")),
                        float(tp_m.group(1).replace(",", ".")),
                        reason=res.get("thesis", "")[:150],
                        source="scan",
                        context=res.get("context"),
                        ai_served_by=res.get("ai_served_by"),
                    )
            except Exception as _pe:
                print(f"[scan] pending_opp store error {t}: {_pe}")

        # ── Passe GAIN RÉDUIT si rien ne passe à +TP% (opt-in SMALL_GAIN_MODE) ─
        small_opps, small_rejected = [], []
        if SMALL_GAIN_MODE and not opportunities and screened:
            print(f"[scan] 0 opportunité à +{_TP}% — passe gain réduit sur "
                  f"{[c['ticker'] for c in screened[:3]]}")
            _ctx = _trading_context()
            small_opps, small_rejected = _small_gain_pass(
                get_provider(), screened, cash, _ctx,
                datetime.now(PARIS).strftime("%d/%m/%Y"),
            )

        # ── Assemblage final ──────────────────────────────────────────────────
        result_parts = [f"POSITIONS\n{portfolio_summary}"]
        if opportunities:
            result_parts.append("OPPORTUNITÉS VALIDÉES\n" + "\n\n".join(opportunities))
        elif small_opps:
            result_parts.append(
                f"Aucun candidat à +{_TP}% — repli sur le court terme.\n\n"
                "⚡ OPPORTUNITÉS COURT TERME (gain réduit, 1-5 jours)\n"
                + "\n\n".join(small_opps)
            )
        else:
            no_opp = "Aucun candidat ne passe le filtre technique aujourd'hui."
            no_opp += "\n\n→ /research TICKER pour un avis ciblé sur un titre précis."
            result_parts.append(no_opp)
        if us_pleins:
            lignes_us = []
            for c in us_pleins[:5]:
                nom = world_names.get(c["ticker"], {}).get("name", c["ticker"])
                lignes_us.append(f"- {nom} ({c['ticker']}) — momentum 12 mois "
                                 f"{c.get('mom_12_1', 0):+.0f}%, RSI {c.get('rsi')}")
            result_parts.append(
                "🇺🇸 MEILLEURES US — non analysées : places US pleines "
                "(MAX_US_POSITIONS)\n" + "\n".join(lignes_us))
        if hors_budget:
            lignes_hb = []
            for c in hors_budget[:5]:
                info = world_names.get(c["ticker"], {})
                nom  = info.get("name", c["ticker"])
                lignes_hb.append(
                    f"- {nom} ({c['ticker']}) — momentum 12 mois {c.get('mom_12_1', 0):+.0f}%, "
                    f"RSI {c.get('rsi')} · rentable dès ~{c['min_ligne']:.0f} € de ligne")
            result_parts.append(
                "🌍 PÉPITES REPÉRÉES HORS BUDGET (frais du marché trop lourds "
                "pour la taille de ligne actuelle — non analysées par l'IA)\n"
                + "\n".join(lignes_hb))
        # Les exclusions sont toujours affichées (même quand il y a des opportunités)
        if rejected:
            result_parts.append("EXCLUS\n" + "\n".join(rejected))
        if pre_vetoed:
            result_parts.append("ÉCARTÉS SANS ANALYSE IA (refus connus d'avance)\n"
                                + "\n".join(f"- {x}" for x in pre_vetoed))
        vus = n_ai + len(pre_vetoed)
        if not opportunities and vus < len(screened):
            result_parts.append(
                f"ℹ️ {vus}/{len(screened)} candidats examinés ({n_ai} analyses IA)"
                + (f" — arrêt : {arret}" if arret else "") + ".")
        if small_rejected:
            result_parts.append("EXCLUS (gain réduit)\n" + "\n".join(small_rejected))

        elapsed = (datetime.now(PARIS) - t_start).total_seconds()
        print(f"[scan] terminé en {elapsed:.0f}s — {len(opportunities)} opportunité(s), "
              f"{len(rejected)} écartée(s). Envoi du résultat final…")

        send_fn(
            f"{scan_label}{emoji} SCAN OPPORTUNITÉS — {regime_summary}\n"
            f"{len(universe)} actions scannées · {len(screened)} passent les filtres\n\n"
            + "\n\n".join(result_parts)
            + f"\n\n💰 Cash: {cash}€"
        )
        print("[scan] résultat final envoyé ✅")

        # Mode autonome : si actif + Playwright connecté + opportunités trouvées
        # → entre immédiatement, sans attendre le prochain check planifié
        if opportunities or small_opps:
            _trigger_autonomous(send_fn)

    except Exception as e:
        import traceback
        print(f"[scan] ERREUR : {e}\n{traceback.format_exc()}")
        try:
            send_fn(f"⚠️ Erreur scan: {e}")
        except Exception as send_err:
            print(f"[scan] impossible d'envoyer l'erreur (réseau ?) : {send_err}")
    finally:
        _scan_lock.release()


US_UNIVERSE = [t for t in SCAN_UNIVERSE if "." not in t]


def us_scan_universe() -> tuple[list, dict]:
    """Univers du scan US : les valeurs en USD de l'univers MONDIAL (rafraîchi
    chaque matin, ~3 000 actions US), plus les 36 curatées. Le cache 'us' n'est
    plus rafraîchi depuis l'univers mondial : s'y fier laissait le scan US
    sur les 36 seules (27/10/2026). Repli : cache 'us', puis liste manuelle."""
    univ, ind = list(US_UNIVERSE), {}
    try:
        import market_universe as _mu
        usd = {e["ticker"] for e in _mu.load_cache("world", max_age_days=8)
               if e.get("currency") == "USD"}
        ind = {t: v for t, v in (_mu.load_indicators("world") or {}).items() if t in usd}
        if not ind:
            ind = _mu.load_indicators("us") or {}
        univ = sorted(set(univ) | set(ind))
    except Exception as e:
        print(f"[scan US] univers étendu indisponible : {e}")
    return univ, ind


import os as _os
MIN_ANALYSTES_OBJECTIF = int(_os.getenv("MIN_ANALYSTES_OBJECTIF", "3"))
_BASE_RATES: dict | None = None
_PROFIL_NOMS = {"ma200_dist": "écart au-dessus de la MM200",
                "mom_1m": "momentum 1 mois", "rsi": "RSI", "atr_pct": "volatilité (ATR)"}


def profil_historique(tech: dict, ma200_dist: float | None = None) -> str:
    """Bloc de prompt : comment ont fini, au backtest, les trades dont le profil
    d'entrée ressemblait à celui-ci (base_rates.json, `backtest.py --base-rates`).

    Demandé le 14/10/2026 : « le bot devrait penser comme toi » — juger un
    candidat avec la statistique de SON profil plutôt qu'avec une impression.
    Constat du même jour : les titres très au-dessus de leur MM200 (> +45 %)
    ont atteint le TP 45 % du temps contre 36 % en moyenne ; ceux à moins de
    +10 %, 30 %. Information, pas veto : aucun profil ne dépasse ~46 %.
    """
    global _BASE_RATES
    if _BASE_RATES is None:
        try:
            import json as _json
            from pathlib import Path as _P
            _BASE_RATES = _json.loads((_P(__file__).with_name("base_rates.json"))
                                      .read_text(encoding="utf-8"))
        except Exception:
            _BASE_RATES = {}
    br = _BASE_RATES
    if not br.get("profils"):
        return ""
    valeurs = {"ma200_dist": ma200_dist if ma200_dist is not None else tech.get("ma200_dist_pct"),
               "mom_1m": tech.get("momentum_1m"), "rsi": tech.get("rsi"),
               "atr_pct": tech.get("atr_pct")}
    lignes = []
    for champ, v in valeurs.items():
        if v is None:
            continue
        for t in br["profils"].get(champ, []):
            if t["de"] < v <= t["a"]:
                ecart = t["tp_pct"] - br["tp_pct"]
                lignes.append(f"- {_PROFIL_NOMS[champ]} {v:+.1f} : {t['tp_pct']:.0f} % des "
                              f"{t['n']} trades de ce profil ont atteint le TP "
                              f"({ecart:+.0f} pts vs moyenne), rendement moyen {t['ret_moy']:+.1f} %")
                break
    if not lignes:
        return ""
    return (f"\nSTATISTIQUE HISTORIQUE DU PROFIL (backtest {br.get('periode', '')}, "
            f"{br['n']} trades ; en moyenne {br['tp_pct']:.0f} % atteignent le TP)\n"
            + "\n".join(lignes) + "\n"
            "→ Ta conviction doit REFLÉTER ces taux : un profil sous la moyenne exige des "
            "preuves plus fortes ; une conviction 5 n'est pas crédible sur un profil faible.\n")


def profil_score(tech: dict) -> tuple[float, float] | None:
    """(taux moyen de TP des tranches du profil, taux moyen global), ou None.
    Sert de VETO depuis le 14/10/2026 : « éviter d'acheter une action dont les
    chances d'atteindre l'objectif sont faibles ». DGII avait été acheté avec
    un profil à ~34 % contre 36 % en moyenne."""
    profil_historique(tech)                       # charge _BASE_RATES
    br = _BASE_RATES or {}
    if not br.get("profils"):
        return None
    vals = {"ma200_dist": tech.get("ma200_dist_pct"), "mom_1m": tech.get("momentum_1m"),
            "rsi": tech.get("rsi"), "atr_pct": tech.get("atr_pct")}
    taux = []
    for champ, v in vals.items():
        if v is None:
            continue
        for t in br["profils"].get(champ, []):
            if t["de"] < v <= t["a"]:
                taux.append(t["tp_pct"])
                break
    if len(taux) < 2:
        return None
    return round(sum(taux) / len(taux), 1), br["tp_pct"]


_MIN_LIGNE_CACHE: dict = {}


def min_ligne_rentable(ticker: str) -> float:
    """Plus petite ligne (€) dont le gain au TP couvre les frais du MARCHÉ du
    titre. Calcul par suffixe, mis en cache : 4 000 tickers × un balayage
    chacun serait trop lent. TTF supposée due sur Paris (prudent)."""
    import market
    sfx = market.suffix(ticker) or "US"
    if sfx not in _MIN_LIGNE_CACHE:
        from config import min_viable_amount
        _MIN_LIGNE_CACHE[sfx] = min_viable_amount(
            ticker, ttf_liable=(sfx == ".PA")) or float("inf")
    return _MIN_LIGNE_CACHE[sfx]


def _split_by_fee_viability(screened: list[dict], taille_eur: float):
    """(achetables, hors budget) — l'ordre de classement est conservé."""
    ok, ko = [], []
    for c in screened:
        m = min_ligne_rentable(c["ticker"])
        if m <= taille_eur:
            ok.append(c)
        else:
            ko.append(dict(c, min_ligne=m))
    return ok, ko




# Le plancher de cash est de l'arithmétique de FRAIS : il vit dans config.py,
# avec le barème dont il découle. Le nom reste exposé ici pour ses appelants.
from config import min_viable_cash


# Anti-spam : un seul message « scan sauté » par jour et par scan planifié.
_scan_skip_notified: dict[str, str] = {}


def _notify_scan_skipped(send_fn, label: str, reason: str) -> None:
    """Explique UNE fois par jour qu'un scan planifié a été sauté. Sans ce
    message, l'absence de scan est indiscernable d'une panne du scheduler."""
    today = datetime.now(PARIS).strftime("%Y-%m-%d")
    if _scan_skip_notified.get(label) == today:
        return
    _scan_skip_notified[label] = today
    send_fn(
        f"⏭️ {label} sauté — {reason}\n\n"
        f"Aucune analyse IA lancée : elle ne pourrait déboucher sur aucun achat.\n"
        f"→ /scan pour forcer une analyse complète malgré tout."
    )


def scan_us_opportunities(send_fn) -> None:
    """Scan d'opportunités limité aux valeurs US, lancé pendant la séance de
    Wall Street (planifié à US_SCAN_TIME). Même moteur que /scan mais univers
    restreint aux tickers US → le bot cherche des entrées l'après-midi/soir,
    plus seulement au briefing de 9h05. Les opportunités validées alimentent le
    moteur autonome (entrées dès que la séance US est ouverte, 15:35-22:00).

    Sauté quand AUCUN achat n'est possible — cash sous le garde-fou frais, ou
    mode autonome sans emplacement libre ni budget : inutile de brûler 8
    validations IA pour des opportunités que rien ne pourra acheter. Le /scan
    MANUEL n'est jamais concerné (toujours complet, positions incluses)."""
    # Plancher au TARIF US RÉEL : 8.50€/ordre + 0.08% de commission de change,
    # soit ~18.50€ l'aller-retour sur une position de 900€.
    floor = min_viable_cash(us=True)
    cash = portfolio.get_cash()
    us_roundtrip = roundtrip_fee("NVDA", max(floor, POSITION_BUDGET_MAX))

    # Cas particulier à dire franchement : si le plancher dépasse le plafond de
    # taille de position, aucun achat US ne pourra JAMAIS passer, quel que soit
    # le cash. Mieux vaut l'annoncer que laisser le scan échouer en silence.
    if floor > POSITION_BUDGET_MAX:
        msg = (f"frais US {us_roundtrip:.0f}€ A/R : il faudrait une position de "
               f"{floor:.0f}€ pour respecter le seuil {min_gain_fee_ratio('NVDA'):.0f}×, "
               f"or POSITION_BUDGET_MAX={POSITION_BUDGET_MAX:.0f}€. "
               f"Aucun achat US ne peut passer — augmente POSITION_BUDGET_MAX "
               f"ou baisse MIN_NET_GAIN_FEE_RATIO_US.")
        print(f"[scan US] sauté — {msg}")
        _notify_scan_skipped(send_fn, "Scan US 🇺🇸", msg)
        return

    if cash < floor:
        print(f"[scan US] sauté — cash {cash:.0f}€ < plancher {floor:.0f}€ "
              f"(aucun achat ne passerait le garde-fou frais US)")
        _notify_scan_skipped(send_fn, "Scan US 🇺🇸",
                             f"cash {cash:.0f}€ sous le plancher de {floor:.0f}€ "
                             f"(frais US {us_roundtrip:.0f}€ A/R)")
        return
    try:
        import sizing as _ae
        blocked = _ae.entry_capacity_block(min_cash=floor, us=True)
    except Exception as _ce:
        print(f"[scan US] capacité autonome indisponible : {_ce}")
        blocked = None
    if blocked:
        print(f"[scan US] sauté — {blocked}")
        _notify_scan_skipped(send_fn, "Scan US 🇺🇸", blocked)
        return
    univ, ind = us_scan_universe()
    scan_opportunities(send_fn, universe=univ, precomputed=ind, scan_label="🇺🇸 ")


def _parse_vision_output(raw: str) -> list[dict]:
    """Parse la sortie pipe-delimitée de l'IA vision en liste de dicts."""
    positions = []
    for line in raw.strip().splitlines():
        line = line.strip()
        if not line or "|" not in line:
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 4:
            continue
        name_raw = parts[0]
        ticker_raw = parts[1]
        qty_raw = parts[2]
        pru_raw = parts[3]

        if name_raw in ("N/A", "") and ticker_raw in ("N/A", ""):
            continue

        try:
            qty = int(qty_raw.replace(" ", "").replace("\xa0", "").replace(",", ""))
            pru = float(pru_raw.replace(",", ".").replace(" ", "").replace("\xa0", ""))
        except ValueError:
            continue

        ticker = ticker_raw if ticker_raw not in ("N/A", "") else ""
        # Clé propre : base du ticker ou nom nettoyé
        if ticker:
            key = ticker.split(".")[0].upper()
        else:
            key = name_raw.upper().replace(" ", "_")[:20]

        positions.append({
            "key":    key,
            "name":   key,
            "ticker": ticker or key + ".PA",
            "qty":    qty,
            "pru":    pru,
        })
    return positions


def _deduplicate(all_positions: list[dict]) -> dict[str, dict]:
    """
    Fusionne les positions identiques vues sur plusieurs screenshots.
    Garde la version la plus complète (PRU non nul, ticker précis).
    """
    merged: dict[str, dict] = {}
    for pos in all_positions:
        key = pos["key"]
        if key not in merged:
            merged[key] = pos
        else:
            # Préfère la version avec ticker précis (.PA) ou PRU plus élevé (plus frais inclus)
            existing = merged[key]
            if pos["pru"] > 0 and (existing["pru"] == 0 or "." in pos["ticker"]):
                merged[key] = pos
    return merged


def import_screenshots(images: list) -> str:
    """
    Analyse un batch de screenshots, fusionne, déduplique,
    et importe automatiquement les nouvelles positions.
    """
    ai = get_provider()

    # 1 — Analyser chaque image
    all_raw: list[dict] = []
    for i, img_bytes in enumerate(images):
        try:
            raw = ai.complete_with_image(VISION_PROMPT, img_bytes)
            parsed = _parse_vision_output(raw)
            all_raw.extend(parsed)
            print(f"  Screenshot {i+1}: {len(parsed)} positions détectées")
        except NotImplementedError as e:
            return f"Vision non disponible avec ce provider : {e}"
        except Exception as e:
            print(f"  Screenshot {i+1} error: {e}")

    if not all_raw:
        return "Aucune position détectée dans les captures. Essaie avec des images plus nettes."

    # 2 — Fusionner les doublons inter-screenshots
    merged = _deduplicate(all_raw)
    print(f"  Après déduplication : {len(merged)} positions uniques")

    # 3 — Comparer avec le portfolio existant
    existing = portfolio.get_positions()
    existing_tickers = {cfg["ticker"].upper() for cfg in existing.values()}
    existing_keys = set(existing.keys())

    added, skipped, errors, breach_alerts = [], [], [], []

    for key, pos in merged.items():
        # Déjà présent ?
        if key in existing_keys or pos["ticker"].upper() in existing_tickers:
            skipped.append(pos)
            continue

        try:
            pru = float(pos["pru"])
            qty = int(pos["qty"])
            sl  = round(pru * (1 - DEFAULT_SL_PCT / 100), 2)
            tp  = round(pru * (1 + DEFAULT_TP_PCT / 100), 2)
            portfolio.add_position(pos["name"], pos["ticker"], qty, pru, sl, tp)
            added.append(pos)
            warning = _breach_warning(pos["ticker"], pru, sl)
            if warning:
                breach_alerts.append(f"  {pos['name']} — {warning}")
        except Exception as e:
            errors.append(f"{pos.get('name', '?')} ({e})")

    # 4 — Résumé
    lines = []

    if added:
        lines.append(f"Importé — {len(added)} nouvelle(s) position(s) :")
        for p in added:
            pru = p["pru"]
            sl  = round(pru * (1 - DEFAULT_SL_PCT / 100), 2)
            tp  = round(pru * (1 + DEFAULT_TP_PCT / 100), 2)
            lines.append(f"  + {p['name']} ({p['ticker']}) {p['qty']}t @ {pru}€ | SL {sl}€ | TP {tp}€")
        lines.append(f"SL -{DEFAULT_SL_PCT:.0f}% et TP +{DEFAULT_TP_PCT:.0f}% appliques. Ajuste avec /sl ou /tp si besoin.")
        if breach_alerts:
            lines.append("\nAlertes sur positions importées :")
            lines.extend(breach_alerts)

    if skipped:
        lines.append(f"\nDeja dans le portfolio ({len(skipped)} ignores) :")
        for p in skipped:
            lines.append(f"  = {p['name']} ({p['ticker']})")

    if errors:
        lines.append(f"\nErreurs (donnees incompletes) : {', '.join(errors)}")

    if not added and not skipped and not errors:
        lines.append("Aucune position exploitable detectee.")

    return "\n".join(lines)
