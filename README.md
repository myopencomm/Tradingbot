# TradingBot

**Assistant de trading personnel pour Bourse Direct, piloté par Telegram.**

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)
![Platform](https://img.shields.io/badge/Platform-Telegram-26A5E4?logo=telegram&logoColor=white)
![AI](https://img.shields.io/badge/IA-Groq%20%7C%20Gemini%20%7C%20Anthropic%20%7C%20OpenAI%20%7C%20Mistral-orange)
![Broker](https://img.shields.io/badge/Courtier-Bourse%20Direct-navy)
![Mode](https://img.shields.io/badge/Mode-Classic%20%7C%20Playwright%20%7C%20Autonome-purple)

Bourse Direct ne dispose pas d'API publique. TradingBot comble ce manque : il analyse votre portefeuille chaque matin, surveille vos positions, passe vos ordres réels depuis Telegram, et peut même opérer en totale autonomie sur un budget isolé — le tout piloté depuis votre iPhone.

**Trois modes de fonctionnement :**
- **Mode Classic** (défaut) : données via Yahoo Finance + import par captures d'écran — aucun accès à votre compte BD requis.
- **Mode Playwright** (optionnel) : le bot se connecte à Bourse Direct via un navigateur headless, lit vos données en temps réel et **passe des ordres Expert réels depuis Telegram** (achat + SL + TP en un seul ordre, avec confirmation).
- **Mode Autonome** (optionnel, nécessite Playwright) : le bot gère un **budget isolé en totale autonomie** — il scanne le marché, entre en position, relève le SL au PRU à +6%, et vous notifie pour chaque action.

---

## Démo rapide — 30 secondes pour comprendre le flux

```
/start          → message de bienvenue : nb de positions, cash disponible

/cash 1500      → enregistre votre cash disponible

/add GNFT.PA 100 8.51 7.66 9.79
                → ajoute une position (ticker, qté, PRU, SL, TP)

/setup LBIRD 48 24.46
                → génère les 2 instructions d'ordres à saisir sur Bourse Direct
                   (stop-loss à 22.01€ + take-profit à 28.13€)

/status         → portefeuille complet avec P&L en temps réel

📸 photo        → envoyez une capture d'écran de votre app Bourse Direct
                   → le bot lit les positions et les importe automatiquement

/morning        → briefing IA : état du portefeuille + macro + opportunités
```

**Avec le mode Playwright activé :**

```
/connect                                    → connexion à Bourse Direct (code TOTP)
/ordre acheter TTE.PA 3 expert 54.2 49.0 61.0  → ordre Expert achat (entrée+SL+TP)
/oui                                        → envoie l'ordre au marché
/auto on 500                                → active le trading autonome sur 500€
```

---

## Prérequis

| | |
|---|---|
| **Python** | 3.10 ou supérieur (`python3 --version`) |
| **Git** | Pour cloner le projet (`git --version`) |
| **OS testé** | macOS, Linux. Windows fonctionne mais non testé en prod |
| **Compte Telegram** | Pour créer votre bot via @BotFather |
| **Clé API IA** | Groq ou Gemini sont gratuits (voir étape 3) |
| **Bourse Direct** | Compte actif |
| **Dépendances système** | Aucune — tout est installé via `pip` |

**Stabilité en production :** le bot tourne en arrière-plan (polling Telegram, scheduler). Il est stable sur un Mac allumé en permanence ou un serveur Linux. Pour un usage continu, `./bot.sh autostart` installe un service `launchd`/`systemd` qui le relance au boot et après un crash.

### Installer Python et Git (macOS)

Sur Mac, la façon la plus simple est d'utiliser **Homebrew** — le gestionnaire de paquets de référence pour macOS.

**1. Installer Homebrew** (si pas déjà installé) :

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

> Homebrew permet d'installer et mettre à jour des outils en ligne de commande en une seule commande `brew install ...`. C'est l'équivalent de `apt` sur Ubuntu ou `pip` pour Python — indispensable sur Mac pour tout développement.

**⚠️ Étape critique — À la fin de l'installation, Homebrew affiche 3 commandes à exécuter pour s'ajouter au PATH.** Exécutez-les avant de continuer, sinon `brew` restera introuvable :

```bash
echo >> ~/.zprofile
echo 'eval "$(/opt/homebrew/bin/brew shellenv zsh)"' >> ~/.zprofile
eval "$(/opt/homebrew/bin/brew shellenv zsh)"
```

**2. Installer Python et Git via Homebrew :**

```bash
brew install python git
```

> **Note :** macOS inclut Python 3.9 par défaut — trop ancien pour ce bot (3.10 minimum requis). `brew install python` installe la version récente (3.12+). Si après l'installation `python3 --version` affiche encore 3.9, ouvrez un **nouveau terminal** avant de continuer.

Vérifiez l'installation :

```bash
python3 --version   # doit afficher Python 3.10 ou + (ex: 3.13.x)
git --version       # doit afficher git version 2.x
```

### Installer Python et Git (Linux)

```bash
# Ubuntu / Debian
sudo apt update && sudo apt install python3 python3-pip python3-venv git

# Fedora / RHEL
sudo dnf install python3 python3-pip git
```

### Installer Python et Git (Windows)

Téléchargez Python depuis [python.org](https://www.python.org/downloads/) (cochez "Add to PATH" à l'installation) et Git depuis [git-scm.com](https://git-scm.com/download/win).

---

## 🚀 Installation — 5 étapes

> **Lisez cette section en entier avant de lancer le bot.** Vous aurez besoin d'un bot Telegram fonctionnel pour utiliser les commandes — configurez tout ici d'abord.

---

### Étape 1 — Créez votre bot Telegram

1. Ouvrez Telegram et cherchez **@BotFather**
2. Envoyez `/newbot`
3. Choisissez un nom (ex : `Mon Trading Bot`)
4. Choisissez un username (ex : `montrading_bot`) — doit se terminer par `bot`
5. BotFather vous envoie un **token** : `***REMOVED***:ABCDefGhIJKlmNoPQRsTUVwXYZ`

⚠️ **Copiez ce token — vous en aurez besoin à l'étape 4.**

---

### Étape 2 — Obtenez votre Chat ID

Votre Chat ID limite le bot à vous seul — il refuse tous les autres utilisateurs.

1. Cherchez **@userinfobot** sur Telegram
2. Envoyez n'importe quel message
3. Il vous répond avec votre **Id** numérique (ex : `***REMOVED***`)

⚠️ **Copiez cet ID — vous en aurez besoin à l'étape 4.**

---

### Étape 3 — Choisissez votre provider IA

| Provider | Gratuit ? | Modèle par défaut | Inscription |
|---|---|---|---|
| **groq** | ✅ **Oui — recommandé** | llama-3.3-70b-versatile | [console.groq.com](https://console.groq.com) |
| **gemini** | ✅ Tier gratuit limité | gemini-pro-latest (dernier Pro — 3.1 Pro au 01/10/2026), Flash en repli | [aistudio.google.com](https://aistudio.google.com) |
| `claude_cli` | Abonnement claude.ai (CLI `claude` connectée) | claude-opus-5-5 via `claude -p` — **défaut** | [claude.ai](https://claude.ai) |
| `anthropic` | Payant | claude-opus-5-5 (effort medium) — secours du contrôle pré-achat si la CLI échoue | [console.anthropic.com](https://console.anthropic.com) | [console.anthropic.com](https://console.anthropic.com) |
| `openai` | Payant | gpt-4o-mini | [platform.openai.com](https://platform.openai.com) |
| `mistral` | Payant | mistral-small-latest | [console.mistral.ai](https://console.mistral.ai) |

**Conseil pour débuter :** utilisez **Groq** — tier gratuit généreux, aucune carte bancaire requise.

---

### Étape 4 — Clonez et configurez

```bash
git clone https://github.com/myopencomm/Tradingbot.git
cd Tradingbot
```

Créez un environnement virtuel et installez les dépendances :

```bash
python3 -m venv venv
venv/bin/pip install -r requirements.txt
```

```bash
cp .env.example .env
cp positions.example.json positions.json
```

Éditez `.env` avec vos vraies valeurs :

```env
AI_PROVIDER=groq
GROQ_API_KEY=gsk_...

TELEGRAM_TOKEN=***REMOVED***
CHAT_ID=***REMOVED***
```

> 💡 **Clés partagées avec d'autres outils** : si une clé (par exemple `TYPESAFE_API_KEY`) vit déjà dans un fichier `.env` commun à plusieurs projets, ne la recopiez pas. Indiquez ce fichier avec `SHARED_ENV_FILE=~/chemin/vers/.env.local` et la liste des clés à y lire avec `SHARED_ENV_KEYS=TYPESAFE_API_KEY`. Seules ces clés sont lues, et une valeur présente dans le `.env` du bot reste prioritaire.

Éditez `positions.json` pour définir votre cash de départ :

```json
{
  "cash_available": 500,
  "positions": {},
  "pending_orders": {}
}
```

> 💡 **Ce cash de départ est aussi la mise initiale du fonds** : c'est à partir de lui que se calcule la [valeur de la part](#valeur-de-la-part--la-croissance-de-linvestissement), donc la croissance de votre investissement en %. Ensuite, **chaque fois que vous virez ou retirez de l'argent, déclarez-le** avec `/nav depot 1000` ou `/nav retrait 500` — sinon le versement serait compté comme une performance du bot.

---

### Étape 5 — Lancez le bot

```bash
venv/bin/python3 main.py
```

Envoyez `/start` à votre bot sur Telegram — vous devez recevoir un message de bienvenue.

✅ **Le bot est opérationnel.**

> ⚠️ **Lancé ainsi, le bot s'arrête si vous fermez la fenêtre de terminal.** Pour un usage durable, utilisez plutôt `./bot.sh start` (arrière-plan) et `./bot.sh autostart` (relance auto au boot et après crash) — voir [Lancer en tâche de fond](#lancer-en-tâche-de-fond).

---

## Fonctionnalités

| | |
|---|---|
| **Briefing matinal 9h05** | **Une ligne par position** : ✅ sur la bonne lancée / 👀 à surveiller / ⚠️ alléger / 🔴 vendre, suivie de ce qui CHANGE la décision (14 mots max), puis l'arbitrage du jour s'il y en a un. Rien d'autre — le snapshot du portefeuille reste la source de vérité du *prompt*, pas du message (ces chiffres sont déjà dans `/status` et le dashboard), et le bloc HOLD, le « risque global » et le mode d'emploi du `/scan` ont été retirés : 35 lignes → 7. L'icône et la longueur sont posées par le code (`briefing_lines`), jamais par l'IA — un message quotidien ne change pas de forme parce que le modèle a été bavard |
| **Surveillance 4×/jour + sync horaire** | Checks 9h / 12h / 15h / 17h (alertes SL/TP) + sync BD silencieux chaque heure : détection automatique des exécutions |
| **Séance US prolongée** | Wall Street tournant jusqu'à 22h Paris, le bot prolonge la surveillance des positions US (checks 18h / 20h / 21h40, alertes seules) et lance un **scan US** à 16h — plus seulement au briefing de 9h05 (`US_EXTENDED_HOURS`) |
| **Passe de robustesse de l'achat (14/10/2026)** | Après KRT et DGII, achetés le même jour sur des analyses discutables : **(1) recherche web sourcée** — `research.deep_research` fait chercher Claude lui-même (CLI, outil WebSearch seul, abonnement) : actualités datées, événements à venir, analystes, **qualité de la croissance (récurrent / exceptionnel)**, risques, raisons des mouvements ; caché pour la journée. **Sans ce dossier, pas d'achat** (la recherche DuckDuckGo ne ramenait que des titres de pages, bridée à chaque scan). **(2)** le sentiment des réseaux sociaux ne sert plus à l'achat, et une preuve StockTwits/forum/« non confirmée » ne compte pas. **(3)** pas d'achat **au-dessus de l'objectif moyen des analystes** (≥ `MIN_ANALYSTES_OBJECTIF` = 3) — règle de prudence. **(4)** pas d'achat sur **profil historique sous la moyenne**. **(5)** le balayage de reliquat ne dépasse plus le plafond de taille ni +25 % du risque prévu. **(6)** au plus `AUTO_MAX_ENTRIES_PER_DAY` (1) achat autonome par jour. Rejoués avec ces règles, KRT (« hausse portée par remboursement exceptionnel ») et DGII (« résistances 75/79 bloquantes ») sont refusés |
| **Pas d'achat sans analyse forte** | **Analyse complète exigée (13/10/2026)** : l'IA reçoit aussi le **contexte 10 ans** (plus haut / plus bas historiques, distance, résistance la plus proche au-dessus du cours — `prices.get_long_term_context`) et le **bilan** (dette/EBITDA, dette/capitaux propres), et doit écrire un « Contexte long terme » (résistance entre le cours et le TP, et pourquoi elle serait franchie) et des « Autres risques » (bilan, valorisation, événement daté). Sans eux : EXCLUS. Origine : TEVA proposé à 41 $, à 3 % de son plus haut de 10 ans (42,30 $, 2016) avec un TP à 45,50 $ au-delà — rejeté « sous résistance 42 $ » une fois ce contexte fourni. La charge de la preuve est sur l'ACHAT. L'IA doit écrire `VERDICT : ACHAT`, une thèse spécifique à la société, le « pourquoi maintenant », **deux preuves** chiffrées ou datées, le risque principal, un niveau d'invalidation et une conviction de 1 à 5. `thesis_gate.py` vérifie dans le code : verdict explicite (une réponse sans verdict n'est plus un achat), thèse non creuse, au moins une preuve **retrouvée dans les données de recherche** (news, web, catalyseurs, analystes — une preuve absente des données peut être inventée), conviction ≥ `MIN_CONVICTION` (4). Sinon : EXCLUS, motif affiché. Faute d'information sur la société, l'IA répond `EXCLUS — information insuffisante`. S'applique au scan, au briefing et au contrôle pré-achat ; la réponse IA complète est écrite au log (`[validate]`) et la vraie thèse est mémorisée (avant : l'en-tête « Société — Secteur »). Origine : KBC.BR, 01/10/2026, achat validé sans aucune raison, 8 candidats sur 8 validés ce matin-là |
| **Recherche sourcée fiable : chaîne de secours (24/10/2026)** | Du 12 au 23/10, **toutes** les validations ont été refusées pour « recherche web fiable indisponible » : la session OAuth de la CLI `claude` avait expiré sous launchd, et rien ne le signalait. Désormais `research.deep_research` enchaîne : **(1)** CLI `claude` + WebSearch (abonnement) ; **(2)** au **contrôle pré-achat seulement**, la **clé API Anthropic** (Opus 5.5 + recherche web serveur, ≈ 0,25 $, au plus 1 achat/jour) ; **(3)** **Gemini Pro + ancrage Google Search**. Une réponse sans recherche réellement effectuée (aucune requête ni source renvoyée par l'API) est **rejetée** — ce serait la mémoire du modèle, pas un dossier du jour. Un dossier Gemini mis en cache par le scan n'empêche pas le pré-achat de retenter Claude. Si la CLI est déconnectée : **alerte Telegram** (au plus toutes les 6 h). Correctif durable : `claude setup-token` (jeton d'un an) → `CLAUDE_CODE_OAUTH_TOKEN` dans `.env`, puis `./bot.sh restart`. Réglages : `DEEP_RESEARCH_API` (1), `DEEP_RESEARCH_GEMINI` (1), `DEEP_RESEARCH_GEMINI_MODEL` |
| **Pas d'achat autonome en mode dégradé (20/11/2026)** | Le 19/11, la CLI `claude` avait atteint sa limite de 5 h : le scan SWK a été jugé par **Gemini**, la thèse reposait sur un « +10 % » faux, l'achat est parti, et dès le lendemain matin la réanalyse (Claude, recherche sourcée) a cassé la thèse (+4 % en réalité, bénéfice gonflé par un remboursement de droits de douane). Désormais chaque validation note **quels modèles ont réellement répondu** (`ai_served_by`, vision du graphique comprise). Le moteur autonome **n'achète que si Claude (CLI ou clé API) a jugé** l'opportunité **et** le contrôle pré-achat. Si Gemini (ou un autre modèle de secours) a servi l'un des deux, l'opportunité est **seulement signalée sur Telegram** (⏸️), sans achat. Les scans, briefings et revues continuent sur Gemini en secours, mais **le secours ne sert plus à engager de l'argent**. |
| **Claude via l'abonnement d'abord (CLI)** | Par défaut, **chaque appel IA passe par la CLI `claude -p`** (Opus 5.5, effort `AI_CLI_EFFORT`=high ; Haiku seulement pour les résumés sans jugement — depuis le 06/11/2026, l'avis MAINTENIR/VENDRE sur les positions du scan et la lecture de graphique utilisent le même modèle que la validation d'achat) sur l'abonnement claude.ai — **aucun crédit API**. Appel dépouillé (sans outils, sans MCP, sans réglages, ~400 tokens de contexte au lieu de 17-80k), `ANTHROPIC_API_KEY` retirée de son environnement. **Si la CLI échoue** (limite d'usage de l'abonnement → quarantaine 1 h, session expirée, délai) : le **contrôle pré-achat** passe à la clé API Anthropic (Opus 5.5 `medium`, ≈ 0,07 $) puis Gemini Pro ; **toutes les autres décisions** passent à **Gemini Pro**, jamais à la clé API Anthropic (garde-fou budget ≈ 10 $/an). Les images (graphiques) sont lues par la CLI elle-même depuis le 06/11/2026 : le PNG est écrit dans un dossier temporaire et Claude l'ouvre avec le seul outil `Read` (avant : Gemini, la CLI étant appelée sans outil). Réglages : `AI_USE_CLAUDE_CLI` (1), `AI_CLI_EFFORT`, `CLAUDE_CLI_PATH`, `AI_FINAL_PROVIDER`, `AI_DECISION_PROVIDER`, `AI_EFFORT_DECISION` |
| **Jev, second juge** | `jev.py` (TypeSafe, clé `TYPESAFE_API_KEY`) : jugements typés sur du texte, son point fort. **Contre-avis sur chaque thèse ACHAT** passée par la porte du code — les preuves figurent-elles dans les données de recherche ? la thèse est-elle propre à la société ? Veto si l'une des deux probabilités ≤ `JEV_THESIS_VETO` (0,2) ; jamais il ne transforme un EXCLUS en ACHAT ; Jev absent → la porte du code suffit. Aussi : **score de sentiment des forums** (avant : modèle de langage) et tri des news des positions détenues |
| **Cycle d'entrée silencieux quand rien n'est achetable** | Le message « 🤖 Cycle d'entrée auto — opportunités en attente » ne liste plus que ce qui peut réellement être acheté. Une opportunité bloquée d'avance (places US pleines, cash sous le prix d'une action ou sous la ligne rentable du marché) reste en attente sans être annoncée — elle redevient visible dès qu'une vente ou une place US libérée la rend possible |
| **Alerte « SL proche » utile** | Jugée sur le **cours actuel** (plus sur le plus bas des 4 dernières heures : le 12/10/2026, CBLL avait touché 23,27 $ le matin puis rebondi à 24,68 $ quand l'alerte est partie), et **jamais pour un stop au-dessus du PRU** — un stop qui verrouille un gain (`/securiser`, trailing) n'est pas un danger. Le message donne la distance au stop et le P&L en euros, et ne dit d'agir que si aucune protection n'est active sur BD (commande fournie) |
| **Reprise après coupure réseau** | Si Telegram reste injoignable 15 min d'affilée, le bot se termine et launchd le relance. Le 12/10/2026, après une coupure DNS (résolveur Tailscale), le processus était resté sourd alors que le réseau était revenu : briefing et STATUS générés sans être envoyés. Les nouvelles tentatives s'espacent (5 s → 60 s) au lieu de remplir le log ; le token du bot n'apparaît plus dans les erreurs |
| **Statistique du profil dans chaque analyse** | Pour chaque candidat, l'IA reçoit le taux historique d'atteinte du TP des trades au **même profil d'entrée** (écart à la MM200, momentum 1 mois, RSI, volatilité), tiré de `base_rates.json` (`backtest.py --base-rates --wide`, recalculé le 1er du mois à 6h45), et doit y aligner sa conviction. Au 14/10/2026, sur 481 trades simulés : 36 % atteignent le TP en moyenne, **45 % quand le cours est > +45 % au-dessus de sa MM200**, 30 % quand il est à moins de +10 %. **Veto depuis le 14/10/2026** : si le taux moyen des tranches du profil est **sous la moyenne historique**, l'achat est refusé (« profil historique sous la moyenne ») — DGII avait été acheté à ~34,6 % contre 35,6 %. Et une **preuve tirée d'un réseau social ou de forum, ou dite « non confirmée »**, ne compte plus parmi les deux preuves exigées (DGII : preuve n°1 « StockTwits, non confirmé ») |
| **Apprendre sans sur-apprendre** | ~150 décisions mesurées par mois au lieu de ~5 trades : le bot apprend de ses rejets autant que de ses achats, et ne propose un changement que sur preuve statistique (voir `/apprentissage`). **Critère d'arrêt fixé à froid le 13/10/2026** : au `EVAL_DEADLINE` (13/04/2027), avec au moins `EVAL_MIN_TRADES` (50) trades clôturés depuis `EVAL_START`, le bot doit battre le même capital placé dans le S&P 500 (`benchmark.compare`) — sinon passage à un ETF recommandé |
| **Briefing actionnable et mesuré** | Sous chaque 👀/⚠️/🔴 : distance au SL et au TP ; sous ⚠️/🔴 : `/sortir NOM`. Chaque verdict est noté (`verdicts_history.json`, local) et mesuré par `/verdicts` |
| **Univers mondial** | Le scan (et le briefing de 9h05, et le scan US de 16h restreint aux actions en USD) balaie chaque jour (07:30, `market_universe.refresh_world`) toutes les actions liquides des bourses que BD traite en ligne — Paris, Amsterdam, Bruxelles, Lisbonne, Xetra, Londres, Madrid, Suisse, NYSE/Nasdaq (~3 850 sociétés, doubles cotations écartées) — au lieu de 149 valeurs. L'IA ne valide que ce qui est rentable à la taille de ligne (frais BD par marché) ; le reste est listé en « pépites hors budget ». Achat automatique limité à `AUTO_BUY_MARKETS` (Euronext + US), ailleurs commande manuelle proposée. Places US pleines (`MAX_US_POSITIONS`) : les candidats US sont listés à part (« 🇺🇸 meilleures US ») au lieu d'occuper le top 8 envoyé à l'IA. Cours londoniens (pence) convertis en livres. Le volume du screen groupé se lit sur le **dernier jour complet**, comme le calcul unitaire : la séance du jour, partielle, faisait écarter 3 634 valeurs sur 3 737 (01/10/2026 : 18 candidats → 420 après correction) |
| **Scan par vagues** | **03/11/2026** : le scan analysait le top 8 du filtre et s'arrêtait là — 45 titres passaient, 8 refusés, « aucune opportunité » sans regarder les 37 autres. Désormais, tant qu'aucun ACHAT n'est trouvé, il **descend dans le classement**, jusqu'à `SCAN_MAX_AI` analyses IA (48) ou `SCAN_TIME_BUDGET_S` (26 min ; doublé le 04/11 depuis 24 analyses et 13 min) ; un ACHAT trouvé dans le top `SCAN_FIRST_WAVE` (8) l'arrête comme avant. Les refus **connus d'avance** sont écartés **sans IA ni recherche web** (`analysis._pre_veto`) : résultats dans moins de `EARNINGS_VETO_DAYS` jours, cours au-dessus de l'objectif moyen d'au moins `MIN_ANALYSTES_OBJECTIF` analystes — listés à part (« écartés sans analyse IA »). Le message final dit combien de candidats ont été examinés et pourquoi le scan s'est arrêté. **23/11/2026 — économie de la limite 5 h de la CLI** : un scan prenait ≈ 40 % de cette limite (27 analyses Opus, chacune = recherche web + graphique + verdict). Les **garde-fous quantitatifs** (RSI > `RSI_HARD_MAX`, cours sous la MM200, 2×ATR > `MAX_SL_PCT`), qui excluaient déjà le titre quel que soit l'avis de l'IA, passent **avant** l'IA dans `_pre_veto` (19 des 27 analyses du 20/11 évitées), et le plafond passe à **6 analyses IA par scan** (`SCAN_FIRST_WAVE`=6, `SCAN_MAX_AI`=6), soit ≈ 10 % de la limite |
| **Recherche réparée** | Les news Yahoo n'arrivaient plus à l'IA (nouveau format yfinance : **zéro** titre lu sur tous les titres) — lues à nouveau, avec date et résumé. La recherche DuckDuckGo, bridée par les rafales d'un scan (HTTP 202), espace ses requêtes et réessaie au lieu de rendre une recherche vide. Elle cherche sur le nom complet de la société, pas le seul ticker |
| **Analyses IA non gaspillées** | Scan US planifié et recherche de candidats du briefing **sautés quand aucun achat n'est possible** — cash sous le plancher de viabilité, ou mode autonome sans emplacement libre. Une ligne Telegram par jour explique pourquoi. `/scan` et `/research` restent toujours complets |
| **Frais BD au barème réel** | Courtage par tranches Euronext, forfait US, **TTF française 0,4 % à l'achat** et commission de change 0,08 % — vérifié au centime sur nos ordres exécutés. Conditionne le sizing, le veto de rentabilité et le plancher de scan |
| **Dashboard filtrable par période** | Menu ☰ : Global / ce mois / mois dernier / cette année / année dernière. Cartes, graphiques et tableau recalculés sur la période ; P&L latent et cash restent des instantanés globaux, signalés comme tels |
| **Stop suiveur (autonome, 11/11/2026)** | Positions **autonomes** : plus d'objectif de vente plafonnant. Le stop suit le **plus haut des clôtures depuis l'achat moins `TRAIL_ATR_MULT` (4) × ATR 14 j** et ne fait que monter ; le TP de l'ordre Expert BD est posé loin (`TRAIL_FAR_TP_PCT`, +50 % ; repli sur l'objectif de l'analyse si BD le refuse) ; durée maximale optionnelle (`TRAIL_MAX_HOLD_DAYS`, **0 = off par défaut**, effet contradictoire au backtest). Le breakeven à +6 % reste. Backtest `--trail` joué comme en réel : -87 à -292 € contre -782 € (137 titres, 2 positions), -2 297 € contre -6 919 € (univers mondial, 8 positions). Attendu : ~80 % de trades perdants (petites pertes au stop initial), gagnants 2 à 3 fois plus gros. `EXIT_MODE=tp` revient à l'ancien comportement. Les positions manuelles gardent leur TP |
| **Trailing en 2 paliers** | **1.** À +5% (manuel) / +6% (autonome), le SL monte au PRU — perte impossible. **2.** *(désactivé depuis le 10/11/2026, `TRAIL_LOCK=off` : il perd au backtest `--exits`)* Passé 60% du chemin vers le TP, le SL monte **au-dessus du PRU** et verrouille une part croissante du gain (50% → 80% au contact du TP). L'ordre Expert est remplacé sur BD à chaque palier |
| **Contrôle de protection** | À chaque sync, toute position gérée est comparée au carnet BD. Sans ordre SL/TP actif → alerte (même en sync silencieux), marquage `🚨 non protégé` dans `/status` et le dashboard, commande de replacement fournie. Un stop calculé mais non posé sur BD est affiché comme tel, jamais comme actif. **L'alerte exige deux lectures abouties et concordantes** : un onglet ordres illisible suspend le contrôle au lieu de conclure « aucune protection » (fausse alerte du 11/08/2026) |
| **Repose automatique des protections** | Un stop se perd de deux façons. **(1) Échéance** : BD borne toute validité — fin du mois courant hors Euronext (US compris), 31/12 dessus, **toujours ramenée au dernier jour ouvré** (BD refuse une révocation un samedi : le 31/10/2026 a laissé JNJ, CBLL et PFE sans stop le 01/10, refus « date de révocation … mode de règlement »). Un refus BD portant sur un champ de l'ordre est désormais signalé avec son motif, et non plus classé « hors séance ». Le bot mémorise l'échéance lue au carnet et repose le SL/TP **dès la bascule du mois** — au cycle horaire de **:35** comme immédiatement après un `/sync` manuel (impossible avant : « max » rendrait la même date ; et l'échéance tombant à la clôture, le trou est hors séance). **(2) Disparition avant l'heure** : BD annule les ordres à seuil sur événement du titre — JNJ a perdu la sienne à son détachement de dividende, 6 jours avant échéance. Le bot ne cherche pas la cause, il mesure la durée (`naked_since`) et repose dès que le trou tient **45 min**. Dans les deux cas, **deux preuves avant d'agir** — persistance locale *et* deux lectures du carnet sans ordre à seuil — sinon on reposerait un doublon de vente sur des titres déjà engagés |
| **Ordres Expert réels** | `/ordre acheter TTE.PA 3 expert 54.2 49.0 61.0` — achat+SL+TP en un seul ordre, envoyé à BD (Euronext + marchés US) |
| **Validité des ordres** | Par séance, max (fin d'année Euronext / fin de mois US), ou date précise JJ/MM/AAAA. L'échéance tombe à la **clôture** du marché (22h Paris pour le NYSE, 17h35 sur Euronext) — le trou de protection qui suit est donc hors séance, et refermé au cycle suivant |
| **Reconnexion BD propre** | À l'expiration de la session, le bot **ferme le navigateur** au lieu de poser un simple drapeau. Chromium restait ouvert sur la page de redirection BD avec ses cookies périmés ; le `/connect` suivant réutilisait cette page, où le formulaire n'est pas rendu, et échouait sur `Locator.click: Timeout 30000ms` — un échec systématique sur deux. Second filet dans `login()` : si le champ Identifiant manque quand même (session morte entre deux pings), les cookies sont purgés et la page rechargée une fois, avec un message lisible au lieu de l'erreur Playwright brute |
| **Réinvestissement immédiat après une vente** | Une vente libère un emplacement → le bot enchaîne aussitôt : cycle d'entrée (consomme les opportunités déjà validées), puis **vrai scan du marché OUVERT** s'il reste de la place — US en soirée, Euronext en journée. Sans ça le capital dormait jusqu'au briefing du lendemain : emplacements pleins ⇒ briefing et scan US sautés ⇒ file d'opportunités vide ⇒ la vente rouvrait une place que rien n'allait remplir (constaté le 14/09/2026, 919€ libérés en séance US pour « Aucune opportunité exploitable »). Un seul scan par 30 min |
| **Valeurs refusées par BD mémorisées** | Un refus d'ordre dont le motif dit que la valeur n'est **plus négociable** (DSGN, 14/09/2026 : `HTTP 403 — Cette valeur n'est plus négociable sur les US et CANADA`) retire le titre des scans suivants pendant 180 jours, au lieu de le laisser remonter et repayer une validation IA complète à chaque tour. C'est le **motif** qui bloque, jamais le code HTTP : un 403 peut aussi être une session expirée, et bannir sur le statut mettrait au ban des titres sains. Le blocage expire — une valeur réadmise par le courtier doit pouvoir revenir. Le motif de BD est désormais affiché sur Telegram (il ne partait que dans le log) |
| **Alerte news et résultats (alerte seule)** | Lundi et jeudi à 8h50 (`NEWS_ALERT_DAYS`, `NEWS_ALERT_TIME`), le bot lit les articles récents de chaque position gérée (hors HOLD et titres sans valeur) et envoie une alerte Telegram si l'un d'eux est une **mauvaise nouvelle pour le cours** : dégradation, avertissement, procès, rappel de produit, départ de dirigeant. Chaque titre d'article est jugé par **Jev (TypeSafe)**, qui donne deux probabilités : l'article parle-t-il bien de cette société, et est-il négatif pour son cours. L'alerte part si les deux dépassent 80 % (`NEWS_ALERT_THRESHOLD`). Seuls les articles jamais vus sont envoyés, un appel par position. Il prévient aussi **7 jours avant des résultats** (`EARNINGS_ALERT_DAYS`), une fois par date, parce qu'un stop-loss ne protège pas d'un écart à l'ouverture. **Aucune vente automatique** : le backtest du 23/09/2026 (`backtest.py --review`, section Backtest) montre que les sorties anticipées sur le prix font baisser le P&L, et les nouvelles sont la seule chose qu'il ne peut pas rejouer. Jev est fiable sur du texte mais pas sur des chiffres : il ne reçoit que des titres et résumés d'articles publics. Sans `TYPESAFE_API_KEY`, seule l'alerte résultats fonctionne. `/news` lance un tri immédiat |
| **News : Google News en secours** | L'API news de Yahoo répond « YAHOO! FINANCE IS CURRENTLY DOWN » depuis le 03/11/2026 (prix et fondamentaux yfinance marchent toujours) : l'IA d'achat, l'avis sur positions et l'alerte news (`news_alert`) ne lisaient plus aucun article. Si Yahoo ne rend rien, `prices.google_news` lit le flux RSS public de Google News (sans clé, 14 derniers jours) sur « nom de la société + stock » |
| **Relevé BD sans cotation ignoré** | Une ligne du portefeuille BD dont la variation du jour est « - » (aucune cotation vivante) ne remplace plus le dernier relevé coté. Le 22/09/2026 à 22:35, BD a servi toutes les valeurs US avec un cours converti en EUR mais libellé USD : JNJ à « 234.53 USD » pour 269.19 réels, soit toutes les lignes US à environ -12 %. Le dashboard, qui préfère un relevé BD plus récent qu'une barre yfinance, affichait des pertes latentes qui n'existaient pas. Exception : les titres actés sans valeur (GVN, MCPHY), pour qui « - » est l'état permanent |
| **Mode Autonome** | Budget isolé géré en totale autonomie : scan → entrée → SL au PRU à +6% → sortie détectée → réinvestissement. Ordres d'entrée non exécutés à la clôture : annulés auto (anti-sélection) |
| **Vitesse des positions (observation)** | Le KPI n'est pas le gain, c'est le gain **par jour** — sur les trades clos, les 3 gagnants les plus rapides rendent 70,6 / 13,3 / 12,6 €/jour quand tout ce qui dépasse 17 jours tombe sous 5 €/jour. Le bot mesure cette vitesse pour chaque position (`/stagnation` : âge en jours de bourse, part du chemin PRU→TP parcourue, et pour une ligne bloquée le cours qu'il lui faudrait pour sortir sans perte). ⚠️ **La vente automatique est DÉSACTIVÉE** (`STALE_EXIT=off`, rollback du 27/08/2026) : backtestée sur 149 puis 608 titres, elle monte le taux de réussite et **baisse le P&L** — elle coupe les lentes qui finissaient par payer, et le capital libéré se réinvestit dans de moins bons trades. Le constat de vitesse reste, l'action non |
| **Positions HOLD long terme** | `/hold TICKER` : sortie du périmètre bot (pas d'alertes, hors P&L trading, jamais proposée à la vente) |
| **Sélection momentum validée** | Momentum 12 mois (hors dernier mois) + cours > MM200 + entrée sur repli sain (RSI 35-65) + **momentum 1 mois ≥ -5 %** (`ENTRY_MIN_MOM_1M` — on n'achète plus ce qui s'effrite : Carrefour est entré à -2,5 % et n'a fait que dériver). Seuil **backtesté** : -5 bat -12 (la règle d'origine) sur le P&L comme sur le drawdown, tandis qu'exiger ≥ 0 dégrade tout — filtrer l'effritement aide, exiger une hausse déjà installée fait rater les replis qui paient — voir [Stratégie](#stratégie-de-sélection--validée-par-la-recherche-académique) |
| **Sizing par le risque** | Perte au SL = 1% du budget autonome, SL ≈ 2×ATR, taille réduite si volatilité élevée, série de pertes, ou corrélation forte avec une position déjà détenue (entrée bloquée au-delà de 0.85). **Depuis le 02/12/2026, série de pertes et volatilité ne se multiplient plus : si les deux s'appliquent, seule la plus faible des deux réductions est retenue** (cumulées, elles ramenaient le risque à ~38 € et le gain visé sous 5× les frais US — DLTR, validé le 26/11, annulé pour cette raison ; la plus forte seule le bloquait encore) |
| **Mode gain réduit** (opt-in) | Si rien ne passe à +10%, trades courts (TP +3-8%, 1-5 jours) — désactivé par défaut (`SMALL_GAIN_MODE=on` pour l'activer) |
| **Valeur de la part** | Croissance de l'investissement en %, base 100, insensible aux versements et retraits (`/nav` + graphique du dashboard). Le fonds compte le **cash réservé par un achat en attente** au carnet (limite × quantité restante + frais, relevé à chaque sync) : BD le retire du disponible dès la pose, avant que l'action ne devienne une position — sans ce poste, la part tombait de ~113 à 89 le 01/10/2026 pendant l'attente de l'achat SU.PA. Symétrique côté vente : le produit d'une vente exécutée que BD n'a pas encore crédité (« cash_pending », estimé net de frais) est compté jusqu'au crédit (soldé dès que le cash BD monte d'au moins la moitié du montant, ou après 5 jours) — la part était tombée à 91,75 après la sortie de CBLL le 13/10/2026 |
| **Dashboard visuel** | http://localhost:8642 (accès Tailscale possible) + `/dashboard` Telegram : P&L cumulé, cash engagé, ROI, trades filtrables |
| **Comparaison S&P 500** | `/stats` confronte le P&L du bot à ce qu'aurait fait le S&P 500 converti en euros avec le même capital et les mêmes dates (`benchmark.py`). Le chiffre qui dit si le bot vaut mieux qu'un ETF ; en dessous de 50 trades, il est signalé comme trop peu pour conclure |
| **Rotation US / Euronext** | Au plus `MAX_US_POSITIONS` (défaut 2) positions autonomes US à la fois, ordres en attente compris : au-delà, l'achat US est refusé et le scan US sauté. Après une vente, quand les deux séances sont ouvertes, le remplaçant est cherché sur le marché le moins représenté (Euronext à égalité : ~0,4 % d'aller-retour contre ~2 % sur une ligne US, et pas de change) |
| **Coûts API dans le bilan** | Chaque appel IA enregistre ses tokens réels ET **le modèle qui a réellement répondu** (`api_costs.json`) ; `/stats` et le dashboard affichent le coût cumulé, le modèle servi et le **P&L net après coûts IA** — bilan honnête de l'efficacité du bot |
| **Instructions d'ordres** | Format Bourse Direct step-by-step, prêt à saisir sur mobile ou web |
| **Import screenshot** | Envoyez vos captures d'écran — le bot lit et importe automatiquement |
| **Import CSV** | Envoyez l'export Bourse Direct — importe avec SL/TP par défaut |
| **IA pluggable** | 5 providers : Groq, Gemini (gratuits), Anthropic, OpenAI, Mistral |
| **Indicateurs techniques** | RSI 14j, momentum 1 mois et 12-1, MM200, ATR 14j, volatilité réalisée, ratio volume — filtre avant analyse IA |
| **Catalyseurs imminents** | Recherche résultats, contrats, OPA, rachats — signaux +10% et plus |
| **Sentiment marché temps réel** | VIX + CNN Fear & Greed injectés dans chaque briefing |
| **Sync Gmail Bourse Direct** | Détecte auto les emails "Finalisation de votre stratégie" et clôture les positions |
| **Menu de commandes Telegram** | Les commandes dans le menu natif (bouton bas-gauche) |
| **Contexte personnel** | Fichier de contexte IA pour des conseils adaptés à votre situation |

---

## Architecture — pour les devs

```
TradingBot/
├── main.py                  Point d'entrée : lance le scheduler + le polling Telegram
├── config.py                Variables d'env centralisées (lues depuis .env)
├── market.py                Places de marché : suffixe, devise, horaires, MIC BD → ticker Yahoo
├── position_view.py         Valorisation d'une position : UN calcul, lu par les 5 rendus
├── commands.py              Table unique des commandes : dispatch + menu + /help en derivent
├── tg.py                    Transport Telegram (feuille) : envoyer, editer, telecharger
├── ttf.py                   Assujettissement a la TTF francaise + cache (feuille)
├── ticks.py                 Pas de cotation : la regle d'arrondi, partagee analyse <-> envoi (feuille)
├── bd_blocklist.py          Valeurs que BD refuse de negocier (cache local, expire a 180 j)
├── nav.py                   Valeur liquidative par part : la croissance de l'investissement
├── history.py               Persistance des trades clotures, ecriture atomique (feuille)
├── sizing.py                Budget, capacite d'entree, taille de position
├── trailing.py              Trailing stop : les deux paliers
├── stale_exit.py            Vitesse des positions : verdict et mesures (vente coupee)
├── protection_renewal.py    Repose les protections perdues (echeance BD, ou trou qui dure)
├── prompt_context.py        Briques de contexte injectees dans les prompts IA
├── docs/tuto/               Guide interactif /tuto (texte, hors code)
├── tests/                   389 tests de caracterisation — ./bot.sh test
├── telegram_bot.py          Polling Telegram, routing des commandes, buffer photo
├── analysis.py              Prompts IA : briefing, scan, indicateurs techniques, catalyseurs
├── monitor.py               Vérification SL/TP 4×/jour, envoi des alertes, cycle autonome
├── autonomous_engine.py     Mode Autonome : scan → entrée Expert → breakeven → sortie
├── orders.py                Génère les instructions texte format Bourse Direct
├── portfolio.py             CRUD positions.json + import CSV + config autonome
├── prices.py                Prix temps réel + indicateurs techniques (RSI, momentum, volume)
├── ai_provider.py           Abstraction multi-providers avec vision (5 providers)
├── research.py              Recherche web DuckDuckGo : marché, actions, catalyseurs imminents
├── thesis_gate.py           Porte d'achat : thèse + 2 preuves retrouvées dans les données, sinon EXCLUS ; contre-avis Jev
├── jev.py                   Client Jev (TypeSafe) : jugements typés — veto thèse, sentiment, tri des news
├── gmail_sync.py            Sync IMAP Gmail : détecte les ordres BD finalisés et clôture auto
├── stats.py                 Historique des trades, P&L, win rate, profit factor
│
├── bot_mode.py              [Playwright] Gestion Classic/Playwright + persistance bot_state.json
├── playwright_session.py    [Playwright] Singleton Chromium headless — lifecycle start/stop
├── bourse_direct_auth.py    [Playwright] Login BD + relay code TOTP 6 digits via Telegram
├── bourse_direct_reader.py  [Playwright] Lecture portefeuille CTO, cash, cours depuis BD
├── bourse_direct_orders.py  [Playwright] Passage d'ordres via API hub/trading (create + send)
├── sync_engine.py           [Playwright] Synchronisation BD → positions.json
│
├── .env.example                      Template de configuration
├── positions.example.json            Exemple de portefeuille
├── CLAUDE_TRADING_CONTEXT.example.md Template de contexte IA personnel
│
├── positions.json             Votre portefeuille — ignoré par git ✅
├── bot_state.json             Mode actif (classic/playwright) — ignoré par git ✅
├── nav_history.json           Historique de la valeur de la part — ignoré par git ✅
├── CLAUDE_TRADING_CONTEXT.md  Votre contexte personnel — ignoré par git ✅
└── .env                       Vos secrets — ignoré par git ✅
```

> 📐 **[`REFACTORING.md`](REFACTORING.md)** — audit complet de la codebase (11/08/2026) et plan de refactoring en 6 phases : sources de vérité uniques, filet de tests, verrou sur l'état. À lire avant toute réorganisation de modules.

**Flux de données :**
`positions.json` est la source de vérité en mode Classic. En mode Playwright, `bourse_direct_reader.py` synchronise les données réelles de BD dans ce même fichier — les deux modes sont compatibles. Les positions autonomes sont taguées `"autonomous": true` dans ce même fichier.

**Scheduler :** `schedule` (Python) — 4 checks SL/TP/jour + briefing 9h05. À chaque check, `autonomous_engine` est invoqué pour surveiller les positions autonomes et tenter de nouvelles entrées si Playwright est connecté. **Séance US** (`US_EXTENDED_HOURS=on`, défaut) : checks positions/ordres **US uniquement** à `US_CHECK_TIMES` (18h/20h/21h40, alertes seules — silencieux sans position US) + scan US à `US_SCAN_TIME` (16h). Les entrées/trailing autonomes, eux, tournent déjà chaque heure jusqu'à 22h via le sync horaire. **Garde-fou de capacité** : avant toute analyse IA planifiée (scan US, candidats du briefing), `autonomous_engine.entry_capacity_block()` vérifie qu'une entrée est structurellement possible — place libre et budget suffisant — sinon le travail coûteux est sauté.

**IA :** chaque provider expose `complete(prompt)` et `complete_with_image(prompt, bytes)`. Ajouter un provider = hériter de `AIProvider` dans `ai_provider.py`.

**Dépendances clés :**
- `yfinance` — prix et historiques (Yahoo Finance, gratuit, sans clé)
- Google News RSS — actualités de secours quand l'API news de Yahoo est en panne (gratuit, sans clé)
- `duckduckgo-search` — recherche web (gratuit, sans clé)
- `schedule` — scheduler léger (cron-like en Python pur)
- `playwright` *(optionnel)* — navigateur Chromium headless pour le mode Playwright

---

## Commandes Telegram

### Portefeuille

| Commande | Description |
|---|---|
| `/status` | Portefeuille complet avec P&L temps réel, alertes SL/TP |
| `/cash [montant]` | Voir ou mettre à jour le cash disponible |
| `/stats` | Bilan des trades : win rate, P&L réalisé, profit factor, **coûts API IA et P&L net**, et **VS S&P 500** : ce qu'aurait rapporté le même capital placé dans le S&P 500 (en €, hors dividendes) aux mêmes dates, trade par trade, positions ouvertes comprises |
| `/verdicts` | Les verdicts du briefing (✅ maintenir / 👀 surveiller / ⚠️ alléger / 🔴 vendre) sont **notés chaque matin avec le cours**, puis mesurés 10 et 20 séances plus tard : rendement moyen et part de cas négatifs par verdict. Ils ne déclenchent rien seuls — les sorties anticipées sur signal de prix ont toutes perdu au backtest du 23/09 ; si les ⚠️/🔴 font nettement pire que les ✅ sur assez de cas, on aura la preuve pour automatiser |
| `/apprentissage` | **Boucle d'apprentissage** (`decisions.py`) : chaque décision de `validate_candidate` — scan, briefing, contrôle pré-achat, **achats comme rejets** — est notée (verdict, motif, conviction, avis Jev, indicateurs, cours), puis mesurée 10 et 20 séances plus tard **en excès de son indice** (S&P 500 ou Euro Stoxx 50). Le bilan compare ACHAT vs EXCLUS, chaque motif de rejet, conviction 5 vs 4 et les tiers d'indicateurs ; une **piste** n'est signalée qu'avec ≥ `LEARN_MIN_CAS` (30) cas par groupe et un IC95 % hors de zéro. **Rien ne change seul** : une piste passe par un backtest puis par ta validation. Envoyé aussi le 1er du mois à 9h30, avec le **critère d'arrêt** (point 4) |
| *Ordres « au marché » sur actions US* | BD refuse le type marché sur les actions US : le bot envoie à la place une **limite marchande** (vente à cours −1 %, achat à cours +1 %), exécutée immédiatement au meilleur prix du carnet (20/11/2026) |
| `/fallback [provider] [clé]` | IA de secours : `/fallback gemini CLE_API` teste la clé, l'enregistre dans `.env`, **supprime le message du chat** et active la bascule auto si le provider principal échoue. `/fallback` = état, `/fallback off` = désactiver |
| `/silence [on\|off]` | **Mode silencieux** (03/12/2026) : le bot continue tout son travail (achats, ventes, scans, protections) mais n'envoie plus que les **erreurs**, réduites à une ligne (+ la commande à taper s'il y en a une), une même erreur au plus toutes les 6 h. Pendant 20 min après un message de l'utilisateur, tout passe (réponses aux commandes, code TOTP de `/connect`). Le reste est écrit au log (`[TG silencieux]`). **Économie de tokens** : les tâches qui ne servent qu'à écrire un message ne tournent pas du tout (`tg.silencieux()`) — commentaire IA des positions dans le scan, analyse swap du lundi, revue mensuelle des SL dépassés, résumé « en bref » d'un achat, alertes news (Jev), **verdicts par position du briefing** (le briefing ne fait plus que chercher des achats ; sans achat possible il ne tourne pas), **nouveaux pronostics de résultats** (les pronostics en cours sont encore vérifiés, sans IA). Tout ce qui décide (scans, validations, contrôle pré-achat, réanalyse, stops) tourne comme avant. Une commande tapée à la main reçoit tout, IA comprise. **Session BD perdue** (expiration, redémarrage du bot) : `🔌 Session Bourse Direct non connectée … /connect` part à chaque tentative d'achat ou sync horaire sans session, au plus toutes les 4 h (`playwright_session.alerter_si_deconnecte`), et passe le mode silencieux. État dans `silence.json` (non commité) |
| `/dashboard` | Graphique P&L cumulé + résumé visuel (image) — voir section [Dashboard](#dashboard-visuel) |
| `/nav` | Croissance de l'investissement en % (valeur de la part, base 100) — voir [Valeur de la part](#valeur-de-la-part--la-croissance-de-linvestissement) |
| `/nav depot 1000` | Déclare un versement — il achète des parts au lieu d'être compté comme une performance |
| `/nav retrait 500` | Déclare un retrait — il rend des parts, la valeur de la part ne bouge pas |
| `/news` | News négatives et résultats imminents sur les positions détenues — **alerte seule, jamais de vente**. Rend compte de chaque position (le passage planifié ne parle que s'il trouve quelque chose) — voir *Alerte news* dans les fonctionnalités |
| `/lessons` | Ce que le bot a appris de ses trades passés + garde-fous actifs — voir section [Apprentissage](#boucle-dapprentissage) |
| `/fantome` | Bilan des **entrées précoces** suivies en mode fantôme (repli sur MM20, cassure de base, gap post-résultats) contre le momentum de production : cas clos, % gagnants, gain net moyen et IC 95 %. Rien n'est acheté — voir [Entrées précoces](#entrées-précoces--mode-fantôme) |
| `/pronostics` | Bilan des **pronostics de résultats** : avant chaque publication d'un titre du screen ou d'une position, l'IA lit les news et annonce hausse ou baisse ; vérifié le lendemain. Rien n'est acheté — voir [Pronostics de résultats](#pronostics-de-résultats--essai-fantôme) |

### Positions

| Commande | Description |
|---|---|
| `/add TICKER QTY PRU SL TP` | Ajouter une position manuellement |
| `/remove TICKER` | Supprimer une position |
| `/reticker POSITION TICKER` | **Corriger le ticker Yahoo** d'une position sans la recréer (garde flag autonome, PRU brut BD, contexte d'entrée). Le nouveau ticker est refusé s'il ne cote pas |
| `/hold TICKER [off]` | Marquer HOLD long terme : **hors gestion bot** — plus d'alertes SL/TP ni trailing, exclu du P&L trading (`/stats`), jamais proposé à la vente/swap par l'IA. Le sync BD continue de suivre qté/PRU. Sans argument : liste les HOLD |
| `/sl TICKER PRIX` | Mettre à jour le stop-loss |
| `/tp TICKER PRIX` | Mettre à jour le take-profit. **Depuis le 11/11/2026**, sur une position protégée et la session BD ouverte, l'objectif est **remplacé sur BD** (annulation vérifiée puis nouvel Expert, stop actuel conservé) ; TP refusé s'il est sous le cours ou le stop. Session fermée : fiche locale seulement, avec avertissement |

### Ordres Bourse Direct (texte — Mode Classic)

| Commande | Description |
|---|---|
| `/setup TICKER QTY PRU` | Générer les instructions SL+TP à saisir après un achat |
| `/buy TICKER QTY PRU` | Générer un ordre Expert complet (achat + SL + TP groupés) |
| `/order buy\|sell TICKER QTY PRIX` | Générer une instruction d'ordre simple |
| `/attente NOM TICKER QTY PRIX [SL TP]` | Ordre en attente : réserve le cash, alerte quand le cours est atteint |
| `/annuler NOM` | Annuler un ordre en attente (côté bot) |

### Analyse IA

| Commande | Description |
|---|---|
| `/morning` | Déclencher manuellement le briefing matinal |
| `/scan` | Scanner des opportunités — catalyseurs + indicateurs techniques |
| `/scan us` | Scan limité aux **actions US** (~2 900 valeurs en USD de l'univers mondial du matin, repli sur les 36 curatées si le cache est périmé) — même univers que le scan US automatique de 16h ; seuls les meilleurs candidats passent à l'IA. Utile pendant la séance de Wall Street (15h35-22h), le scan US automatique ne tournant qu'à `US_SCAN_TIME` (16h). Contrairement au scan planifié, il n'applique **pas** le plancher de cash : une demande explicite répond toujours |
| `/research TICKER` | Analyse approfondie : RSI, momentum, catalyseurs imminents |

### Clôture de trades

| Commande | Description |
|---|---|
| `/vendu NOM [PRIX]` | Clôturer une position — prix TP automatique si omis |
| `/close TICKER QTY PRIX [FRAIS]` | Clôturer avec frais de courtage |
| `/syncmail` | Vérifier Gmail pour les ordres Bourse Direct finalisés |

### Mode Playwright — Connexion

| Commande | Description |
|---|---|
| `/mode` | Afficher le mode actuel (Classic ou Playwright) et l'état de la session |
| `/connect` | Activer le mode Playwright — connexion à Bourse Direct avec relay TOTP. Une seule connexion à la fois : un second `/connect` pendant qu'une connexion attend le code est refusé (deux logins simultanés se marchaient dessus) |
| `/disconnect` | Fermer la session Playwright et revenir en mode Classic |
| `/sync` | Synchroniser le portefeuille depuis Bourse Direct — détecte et clôture automatiquement les ventes exécutées (TP/SL touchés), ajoute les positions issues d'achats exécutés. Les messages d'étape sont **éphémères** (supprimés dès que le résultat s'affiche) ; ils ne restent que si le sync échoue. Si le contrôle de protection trouve une position à nu, **la repose est tentée dans la foulée** — constater sans réparer n'a pas de sens quand la réparation existe (01/09/2026 : `/sync` annonçait deux positions sans protection et attendait le cycle de 9h35) |
| `/trailing` | Forcer une vérification du trailing stop (SL au PRU) **maintenant**, avec le détail de chaque position et la raison d'un non-déclenchement. Pour un titre en devise, ajoute le % en euros vu par BD et la part due au change Le cycle automatique tourne chaque heure à **:35** (jours de marché, 9h-22h, session BD connectée) et dès qu'une position franchit son seuil aux checks 9h/12h/15h/17h — mais il reste silencieux s'il n'a rien à faire, contrairement à `/trailing` qui répond toujours |
| `/securiser NOM [GAIN€]` | **Garantir un gain minimum** (1 € par défaut) : remonte le stop sur BD au cours qui assure au moins ce gain **net de frais de vente** — en euros, change compris, pour un titre en devise (PRU brut BD + marge de 0,5 % sur le change). Même mécanique que `/sortir` : annulation de la protection **vérifiée au carnet**, puis nouvel Expert (nouveau stop, objectif inchangé). Refusé si le cours est déjà sous ce niveau (le stop vendrait à perte) ou si le stop actuel garantit déjà plus. Pensé pour une position dont le potentiel s'est épuisé. `/trailing` l'affiche ensuite comme « 🔐 stop déjà au-dessus du PRU, ≈ X € net verrouillés » au lieu de « seuil +6 % non atteint ». Double confirmation sous 120 s. Un écart d'ouverture sous le stop reste possible |
| `/sortie_mini NOM [GAIN€]` | **Vendre dès le premier gain** (1 € par défaut) : l'**objectif (TP) est abaissé** sur BD au cours qui rapporte au moins ce gain net de frais de vente — en euros, change compris pour un titre en devise — et le **stop reste en place**. Pour une position en perte qu'on veut quitter dès qu'elle repasse au-dessus de zéro (KRT, 14/10/2026). Inverse de `/securiser` (qui remonte le stop d'une position déjà en gain). Même mécanique sûre : annulation vérifiée au carnet (relu jusqu'à 3 fois), puis nouvel Expert. Si BD a **accepté** l'annulation mais que le carnet reste illisible, rien n'est reposé (risque de doublon) et le bot alerte 🚨 « probablement SANS PROTECTION » avec la commande `/ordre` pour reprotéger — il n'annonce plus à tort « la protection reste en place ». Refusé si le cours est déjà au-dessus de ce niveau (→ `/sortir` ou `/securiser`). On renonce au gain au-delà du niveau. Double confirmation sous 120 s |
| `/reanalyse` | **Réanalyse des positions détenues** (`reanalyse.py`, aussi chaque jour ouvré à 10h15) : recherche web sourcée du jour, puis Claude confronte la **thèse d'achat d'origine** aux faits — `MAINTENIR` ou `THESE_CASSEE`, seulement sur un **fait daté** (croissance en réalité exceptionnelle, guidance abaissée, catalyseur raté…), jamais sur une simple baisse. **Thèse cassée, cours à moins de `REVIEW_EXIT_PCT` % (3 %) au-dessus du PRU ou sous le PRU → vente au marché** (protection annulée et vérifiée d'abord ; marché fermé ou session coupée → vente à la sync horaire suivante, annoncée une fois) : il n'y a pas de gain à protéger, le stop vendrait plus bas — cette vente peut donc être à perte. **Thèse cassée avec un vrai gain → protection sans couper le potentiel** : objectif ramené juste sous le **plus haut des 3 derniers mois** (jamais sous le niveau +1 € net, jamais un objectif posé avec `/tp`), et **stop remonté à +1 € net dès que le cours a assez de marge** (max(ATR, 2 %)) — vérifié à chaque sync horaire, sans IA. `REVIEW_AUTO=0` désactive, `REVIEW_GAIN_MINI_EUR` règle le gain garanti, `REVIEW_EXIT_PCT=0` coupe la vente |
| `/sortir NOM` | **Vendre une ligne proprement** : annule les protections SL/TP sur BD, **vérifie au carnet** qu'elles ont disparu (BD annule en asynchrone), puis vend au marché et lance le sync. Si l'annulation n'est pas confirmée, rien n'est vendu — `/ordre vendre … marche` sur une position protégée vendrait par-dessus l'ordre Expert (doublon). Double confirmation : `/sortir NOM oui` sous 120 s. Proposée par le briefing sous chaque ⚠️/🔴, avec la distance au SL et au TP |
| `/stagnation` | Verdict de **vitesse** sur chaque position : âge en jours de bourse, part du chemin PRU→TP parcourue, jalon applicable, et pour une position bloquée le cours qu'il lui faudrait pour sortir sans perte. **Constat seul** — la vente automatique sur stagnation est désactivée (`STALE_EXIT`) |
| `/testordre TICKER` | Diagnostic : teste 5 variantes de payload d'ordre contre l'API BD (validation seule, rien n'est envoyé au marché) |
| `/capture` | Diagnostic générique : trace dans le log toutes les requêtes API que le site BD envoie. Lancer `/capture`, **puis refaire à la main l'action que le bot rate** (passer un ordre, annuler, modifier un SL/TP…) **dans la fenêtre Chromium du bot**. Une action faite sur téléphone ou dans un autre navigateur n'est pas capturée |

> **Sync automatique** : en plus du `/sync` manuel, un sync silencieux tourne **toutes les heures** (à :35, 9h-22h les jours de marché) — il ne vous notifie que si une exécution (achat ou vente) est détectée. Un sync est aussi déclenché 8 s après chaque passage d'ordre pour capter les exécutions immédiates.

### Ordres réels (Mode Playwright uniquement)

| Commande | Description |
|---|---|
| `/ordre acheter TICKER QTE marche [validite]` | Achat au marché |
| `/ordre acheter TICKER QTE limite PRIX [validite]` | Achat à cours limité |
| `/ordre acheter TICKER QTE expert ENTREE SL TP [validite]` | Achat Expert — entrée + stop-loss + take-profit en un seul ordre |
| `/ordre vendre TICKER QTE marche [validite]` | Vente au marché |
| `/ordre vendre TICKER QTE limite PRIX [validite]` | Vente à cours limité |
| `/ordre vendre TICKER QTE expert SL TP [validite]` | Vente Expert — stop-loss + take-profit en un seul ordre ; la position enregistre les ids et seuils de cette protection, pour que `/securiser`, `/sortir` et le trailing puissent l'annuler ensuite |
| `/oui` | Confirmer et envoyer l'ordre affiché (irréversible) |
| `/non` | Annuler l'ordre affiché |
| `/annuler_bd TICKER` | Annuler un ordre en cours sur Bourse Direct |

> **Validité (paramètre optionnel en dernier) :** `seance` (expire fin de séance) | `max` (défaut — fin d'année sur Euronext, révocation fin de mois sur les marchés US) | `JJ/MM/AAAA` (date précise)
>
> **Format des tickers :** utilisez le format Yahoo Finance — `TTE.PA`, `ASML.AS`, `AAPL`, `BP.L`, `SAP.DE`. La conversion vers le format interne Bourse Direct est automatique, y compris la résolution du code marché des titres US (NASDAQ=XNGS, NYSE=XNYS, détectée dynamiquement).
>
> **Pas de cotation :** le prix est arrondi **dès l'analyse**, au pas du marché (`ticks.py`) — le chiffre annoncé sur Telegram, celui mémorisé et celui envoyé à BD sont donc le même. L'arrondi est conservateur : entrée et TP vers le bas, SL vers le haut. Si BD rejette malgré tout un prix hors pas (tranches MiFID II, non déductibles d'un cours seul), le bot ré-arrondit et retente.
>
> **Flow :** `/ordre ...` → le bot affiche recap + montant prévisionnel → `/oui` pour envoyer, `/non` pour annuler (timeout 120s).

### Mode Autonome (Playwright requis)

| Commande | Description |
|---|---|
| `/auto on 500` | Activer avec un budget fixe de 500€ |
| `/auto on 20%` | Activer avec 20% du cash disponible |
| `/auto off` | Désactiver (les positions autonomes existantes restent surveillées) |
| `/auto pause` | Suspendre les nouvelles entrées sans changer le budget |
| `/auto positions 3` | Nombre max de positions autonomes **simultanées** (défaut 2). Le budget total ne change pas : plus de places = positions plus petites, mais risque cumulé plus élevé (chaque ligne peut perdre `RISK_PER_TRADE_PCT` % au SL) |
| `/auto status` | État complet + P&L en temps réel des positions autonomes |

> Le bot opère entièrement seul sur ce budget : il exploite les opportunités validées par le briefing/`/scan` (cycle d'entrée **toutes les heures** + à chaque check), entre en position via un ordre Expert (SL+TP garantis sur BD), et vous notifie pour chaque action. Maximum 2 positions simultanées ; les **ordres en attente comptent dans le budget** (fonds réservés). La position n'est créée qu'à l'**exécution réelle** de l'ordre, détectée par le sync.
>
> **Horaires par marché** : un titre US n'est acheté qu'entre 15h35 et 21h55 Paris (Euronext : 9h05-17h25) — les opportunités US validées le matin attendent l'ouverture de Wall Street. Depuis la **séance US prolongée**, le bot ne se contente plus des opportunités du matin : il **scanne les valeurs US à 16h** et **surveille les positions US jusqu'à 21h40** (alertes SL/TP), pendant les heures les plus actives de Wall Street (`US_EXTENDED_HOURS`, `US_CHECK_TIMES`, `US_SCAN_TIME`).
>
> **Mode gain réduit** (désactivé par défaut — `SMALL_GAIN_MODE=on` pour l'activer) : quand aucune opportunité à +10% ne passe la validation, le bot re-teste les meilleurs candidats en trade court (TP +3 à +8%, horizon 1-5 jours). Désactivé car forcer un trade quand rien ne passe est le schéma « overtrading » documenté (Barber & Odean 2000) — zéro trade est un résultat acceptable.
>
> **Trailing stop réel** : dès **+6%** (autonome, `AUTO_BREAKEVEN_PCT` — le backtest montre qu'à +3% le trail scratchait les futurs gagnants) ou **+BREAKEVEN_THRESHOLD%** (manuel), le bot **remplace l'ordre Expert sur BD** avec le SL remonté au PRU — automatique, TP inchangé, uniquement pour les positions protégées par un ordre Expert actif (les positions historiques sans ordre ne sont jamais touchées).

### Import & Aide

| Commande | Description |
|---|---|
| 📸 Photo | Captures d'écran du portefeuille Bourse Direct — import automatique |
| `/import` | Guide import CSV Bourse Direct |
| `/help` | Liste complète des commandes |
| `/tuto` | Guide interactif de configuration |
| `/update` | Afficher le commit en cours et la date de mise à jour |

---

## Mode Playwright — Connexion Bourse Direct

Le mode Playwright est **entièrement optionnel**. Le mode Classic (défaut) reste pleinement fonctionnel sans rien configurer.

### Ce que ça apporte

| | Mode Classic | Mode Playwright |
|---|---|---|
| Source des données marché | Yahoo Finance (différé 15 min) | Yahoo Finance + cours BD live |
| Source du portefeuille | Captures d'écran + saisie manuelle | Lecture automatique depuis BD |
| Cash disponible | Mis à jour manuellement | Synchronisé depuis BD |
| Passage d'ordres | Instructions texte à saisir vous-même | Ordres réels envoyés depuis Telegram |
| Expert (achat+SL+TP) | Texte d'instructions | Ordre réel posé sur BD en un seul appel |
| Mode Autonome | Non disponible | Disponible |

### Prérequis

```bash
venv/bin/pip install playwright
venv/bin/playwright install chromium
```

> **Dépannage — `/connect` répond « Impossible de lancer Playwright »**
> Le navigateur Chromium est manquant ou corrompu (ça arrive si un téléchargement précédent a été interrompu). Réinstallez-le depuis le dossier du bot :
> ```bash
> venv/bin/python3 -m playwright install chromium
> ```
> puis relancez `/connect`. N'utilisez jamais `pip install ...` seul : le bot tourne dans son propre `venv/`, pas dans le Python du système (et sur macOS la commande s'appelle `pip3`, pas `pip`).

### Configuration

Ajoutez dans votre `.env` :

```env
BD_LOGIN=votre_identifiant_bourse_direct
BD_PASSWORD=votre_mot_de_passe
BD_ACCOUNT=               # n° de compte BD (lecture du carnet d'ordres ; vide = trailing stop inactif)
```

### Utilisation

**Activer le mode Playwright :**
```
/connect
```
Bourse Direct utilise une authentification **TOTP** (application d'authentification à 6 chiffres — Google Authenticator, Authy...).

```
Bot : "Code 2FA Bourse Direct reçu par ton app ? Envoie-le ici (90 secondes) :"
Vous : 847291
Bot : "Mode Playwright actif ✅ Connecté à Bourse Direct"
```

**Passer un ordre Expert achat (entrée + SL + TP) :**
```
/ordre acheter TTE.PA 3 expert 54.20 49.00 61.00
```
→ Le bot crée l'ordre Expert sur BD, affiche le récapitulatif + montant prévisionnel
```
/oui   → envoie l'ordre au marché (irréversible)
/non   → annule
```

**Types d'ordres disponibles :**
- `marche` — au marché, exécution immédiate
- `limite PRIX` — ordre à cours limité
- `expert ENTREE SL TP` (achat) / `expert SL TP` (vente) — ordre Expert Bourse Direct : stop-loss + take-profit en un seul ordre

**Validité (optionnelle, en dernier argument) :**
- `seance` — expire en fin de séance
- `max` (défaut) — le plus loin que BD accepte : dernier jour ouvré de l'année sur Euronext, **dernier jour ouvré du mois en cours** sur les autres marchés (US compris)
- `revocation` — à révocation, échéance fin du mois en cours (comme `max` hors Euronext)
- `JJ/MM/AAAA` — date précise. ⚠️ **Refusée par BD pour l'instant** (HTTP 400 « Le format de la date retournée est incorrect », constaté le 05/11/2026) : utilisez `max`

### Comportement au redémarrage

Le bot démarre **toujours en mode Classic**, même si le mode Playwright était actif avant. La session Playwright ne survit pas à un redémarrage — relancez `/connect` manuellement.

### État du développement

| Fonctionnalité | Statut |
|---|---|
| Connexion BD + TOTP | ✅ Testé et fonctionnel |
| Lecture portefeuille CTO (`/sync`) | ✅ Testé et fonctionnel |
| Ordre au marché / limite | ✅ Testé et fonctionnel |
| Ordre Expert vente (SL + TP) | ✅ Testé et fonctionnel |
| Ordre Expert achat (entrée + SL + TP) | ✅ Testé et fonctionnel |
| Annulation d'ordre (`/annuler_bd`) | ✅ Testé et fonctionnel |
| Mode Autonome (`/auto`) | ✅ Fonctionnel — en cours d'affinage |

### Note sur les CGU

L'automatisation d'un site web via navigateur headless est techniquement en zone grise dans les CGU de la plupart des courtiers. Ce mode est conçu pour un usage personnel, sur votre propre compte. Utilisez-le en connaissance de cause.

---

## Mode Autonome — Trading géré par le bot

Le mode Autonome permet au bot de gérer un **budget isolé** en totale indépendance, sans aucune intervention de votre part.

### Ce que le bot fait seul

1. **Recherche** — À chaque check planifié (9h, 12h, 15h, 17h), il filtre ~150 actions selon la stratégie validée par la recherche (momentum 12 mois hors dernier mois, cours > MM200, zone d'entrée RSI 35-65), puis valide les meilleurs candidats avec l'IA (contrôle qualitatif : news, OPA, événements binaires)
2. **Entrée** — Place un ordre Expert achat (entrée + SL + TP) sur Bourse Direct — le SL et le TP sont garantis côté BD
3. **Trailing stop** — Quand la position atteint **+6%** du PRU (`AUTO_BREAKEVEN_PCT`), relève le SL au PRU (P&L ≥ 0 garanti)
4. **Sortie** — Les ordres Expert sur BD gèrent les sorties automatiquement (SL ou TP atteint). Le bot détecte la sortie et vous notifie

### Limites de sécurité

- **Maximum 2 positions simultanées** — jamais plus, même si le budget le permet
- **SL/TP obligatoires** — aucune entrée sans protection Expert BD
- **Playwright requis pour les entrées** — si la session expire, le bot ne peut plus entrer mais les positions existantes restent protégées par leurs ordres Expert sur BD
- **Marché ouvert uniquement** — aucune entrée en dehors des heures 9h05–17h35
- **Couverture BD** — la taille est plafonnée pour que **montant + frais** reste sous le cash moins `BD_COVERAGE_MARGIN_PCT` (1,5 %) : BD exige une couverture un peu supérieure au coût réel et refusait sinon l'ordre « Couverture insuffisante » (ABBV le 24/09, KBC.BR le 01/10/2026). Le balayage du reliquat respecte le même plafond. Si BD refuse malgré tout, le message Telegram donne son motif réel (le second endpoint de confirmation n'est plus tenté sur un refus 403, il masquait le motif sous « une erreur est intervenue ») et propose la commande avec un titre de moins
- **Balayage du reliquat de cash** — si le cash restant après l'achat tombe sous `CASH_SWEEP_MIN_LEFTOVER` (500 €), la position est agrandie pour l'absorber : ce fond ne pouvait financer aucun autre trade. ⚠️ Ce mécanisme **prime sur le plafond de taille** et augmente donc la perte au SL dans la même proportion — c'est un arbitrage assumé entre capital déployé et respect strict du sizing par le risque. La nouvelle perte au SL est annoncée dans le message d'achat ; `CASH_SWEEP_MIN_LEFTOVER=0` désactive
- **Aucune analyse IA quand toutes les places sont prises** — dès que les emplacements autonomes sont occupés (positions + ordres d'achat en attente), les analyses IA *planifiées* sont sautées : scan US de 16h et recherche de candidats du briefing. Elles ne pourraient produire que des opportunités inachetables. Le bot le dit une fois par jour dans Telegram, plutôt que de rester silencieux
- **Annulation auto des ordres d'entrée périmés** — un ordre d'achat limite non exécuté à la clôture du marché du titre est **annulé sur BD** (vérifié à chaque cycle d'entrée + sync horaire). Un limite qui traîne ne se remplit que quand le cours retombe à travers — c'est-à-dire quand la thèse momentum est déjà morte (anti-sélection). Idem si une validation ultérieure rend EXCLUS sur le même titre : l'ordre en attente est annulé immédiatement

### Exemple d'utilisation

```
/connect                  → connexion à BD
/auto on 500              → active avec 500€ de budget

[Au prochain check planifié]
Bot : "🤖 MODE AUTONOME — Entrée en cours
       ASML.AS | 1 titre @ 720€
       SL : 664€ (-7.8%) | TP : 800€ (+11.1%)
       Coût : 720€ | Setup technique momentum"

Bot : "✅ ORDRE AUTONOME PLACÉ SUR BD
       ASML.AS | 1 titre @ 720€
       SL : 664€ | TP : 800€
       Coût : 720€ | Budget restant : 0€

       💡 EN BREF
       ASML fabrique les machines qui gravent les puces les plus avancées.
       Quasi-monopole mondial : personne d'autre ne sait faire ces machines EUV.
       Momentum 12 mois solide, au-dessus de sa MM200, demande IA en forte hausse."

[Quelques jours plus tard, à +6%]
Bot : "🤖 AUTO BREAKEVEN — ASML
       Position à +3.4% | SL relevé au PRU (720€)
       P&L garanti ≥ 0"

/auto status              → voir P&L en temps réel
/auto off                 → désactiver les nouvelles entrées
```

---

## Trailing stop — deux paliers

> **Depuis le 11/11/2026, les positions autonomes sortent par stop suiveur** (`EXIT_MODE=trail`) : stop = plus haut des clôtures depuis l'achat − 4 × ATR 14 j (`TRAIL_ATR_MULT`), jamais en baisse, TP BD posé à +50 % (`TRAIL_FAR_TP_PCT`), sans durée maximale par défaut (`TRAIL_MAX_HOLD_DAYS=0`). Le palier 1 (breakeven) reste ; le stop retenu est le plus haut des deux. Les remontées passent par la même mécanique que ci-dessous (annulation vérifiée puis nouvel Expert, seuils `TRAIL_MIN_STEP_*`). Pourquoi : voir [Backtest](#backtest-backtestpy), campagnes `--exits` et `--trail`.

Le trailing ne fait pas que protéger le capital : il sécurise aussi le gain
déjà acquis à mesure que le cours approche du TP.

**Palier 1 — BREAKEVEN.** Le cours dépasse +5% (manuel) / +6% (`AUTO_BREAKEVEN_PCT`,
autonome) → le SL monte **au PRU**. La position ne peut plus perdre.

> ⚠️ **Palier 2 désactivé depuis le 10/11/2026** (`TRAIL_LOCK=off`) : simulé pour la première fois (`backtest.py --exits`), il perd sur les trois univers testés — il coupe les gagnants sans sauver les perdants. Seul le palier 1 joue. Description conservée ci-dessous pour `TRAIL_LOCK=on`.

**Palier 2 — SÉCURISATION DU GAIN.** Le cours a parcouru au moins
`TRAIL_LOCK_TRIGGER_PCT` (60%) du chemin PRU→TP → le SL monte **au-dessus du
PRU**, à une fraction du gain acquis. Cette fraction **grandit avec la
progression** : `TRAIL_LOCK_MIN_RATIO` (50%) au déclenchement,
`TRAIL_LOCK_MAX_RATIO` (80%) au contact du TP. Plus le TP est proche, moins il
reste de raisons de laisser filer ce qui est déjà gagné.

Le palier le plus haut l'emporte. Sur un TP étroit, le palier 2 se déclenche
**avant** le palier 1 : une position à +3% d'un TP à +5% a déjà fait 60% du
chemin et mérite un stop au-dessus du PRU, alors que le breakeven à +6% ne
serait jamais atteint.

Exemple — PRU 100 €, TP 110 €, ATR 1,5% :

| Cours | Gain | Chemin vers le TP | Palier | SL posé | Marge sous le cours |
|---|---|---|---|---|---|
| 104 € | +4% | 40% | — | — | — |
| 106 € | +6% | 60% | sécurisation | 103,00 € (**+3,0%**) | 2,8% |
| 108 € | +8% | 80% | sécurisation | 105,20 € (**+5,2%**) | 2,6% |
| 109,5 € | +9,5% | 95% | sécurisation | 107,24 € (**+7,2%**) | 2,1% |

Deux garde-fous, tous deux appris d'incidents réels :

- **Marge de respiration** — le SL sécurisé reste toujours à au moins
  `TRAIL_MIN_BUFFER_PCT` (2%) **ou 1×ATR** sous le cours, le plus large des
  deux. Un stop collé au cours se ferait sortir par le bruit ordinaire juste
  avant le TP — exactement ce que ce palier cherche à éviter. Sur un titre à
  ATR 5%, la marge s'élargit automatiquement.
- **Pas minimal** — chaque remontée **annule les 2 ordres BD et en repose un**,
  fenêtre pendant laquelle la position est à nu (incident UNA du 28/07/2026).
  Le SL ne bouge donc que s'il gagne au moins `TRAIL_MIN_STEP_PCT` (1% du PRU) :
  ratcheter pour 0,2% n'en vaut pas le risque.

⚠️ **Le trailing ne peut remonter qu'un stop posé en ordre de VENTE** (visible au carnet legacy, avec une référence annulable). Une protection portée par un Expert d'**achat** reste active sur BD mais hors de portée du bot : il n'a rien à annuler, donc rien à replacer. `/trailing` le signale au lieu de la croire absente.

💶 **Titres en devise : deux % différents, tous deux justes.** Les seuils se jugent sur le cours en **devise** contre le PRU en devise : le stop est un ordre en dollars, déclenché par le cours de l'action. Le « var / PRU » de BD est en **euros** et inclut le change (JNJ le 24/09/2026 : +3,4 % en dollars, +5,6 % chez BD, le dollar ayant pris ~1,6 % depuis l'achat). `/trailing` affiche les deux, avec la part due au change (`position_view.eur_perf`, PRU BD brut frais inclus) ; `/status`, le STATUS planifié et le dashboard affichent la valorisation, le % et le P&L **en euros change compris**, comme la ligne BD (`position_view.perf_bd`), suivis du % en devise pour les titres US — celui que jugent SL et TP : `XYZ: $110.0 | 968.00 € (+4.65%) | P&L +43 € — en USD +3.77%` (exemple fictif). Les lignes HOLD portent aussi leur valorisation. Écart résiduel possible de quelques centièmes de point : le taux yfinance du moment contre celui de BD à l'instant de sa cotation.

`trailing_target()` est la **source unique** des deux paliers — même calcul que
la session BD soit connectée (l'ordre est remplacé automatiquement) ou non
(alerte Telegram avec la commande `/ordre` prête à coller).

## Sync automatique des ordres Bourse Direct

Bourse Direct envoie un email "Finalisation de votre stratégie" dès qu'un ordre expert est exécuté. Le bot peut détecter ces emails via IMAP et clôturer automatiquement les positions concernées.

### Configuration (une seule fois)

**1. Activez l'accès IMAP dans Gmail :**
> Paramètres Gmail → Voir tous les paramètres → Transfert et POP/IMAP → Activer IMAP

**2. Créez un mot de passe d'application :**
> Lien direct : [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)

**3. Ajoutez dans votre `.env` :**
```env
GMAIL_USER=votre@gmail.com
GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx
```

### Utilisation

| | |
|---|---|
| **Automatique** | Le bot vérifie Gmail à chaque check (9h, 12h, 15h, 17h) |
| **À la demande** | `/syncmail` — vérifie immédiatement |
| **Manuel** | `/vendu NOM [PRIX]` — si Gmail n'est pas configuré |

---

## Boucle d'apprentissage

Un LLM n'apprend pas par entraînement ici, mais le bot **accumule et réutilise** l'expérience de ses trades en trois temps :

1. **Capture** — à chaque décision d'achat (scan, briefing, gain réduit, ordre manuel) **et à chaque position découverte par le sync**, le *pourquoi* est mémorisé : thèse, régime de marché, RSI/momentum/volume à l'entrée, distances SL/TP réellement posées, source. Le contrôle pré-achat autonome rafraîchit ce contexte au moment réel de l'achat, et un **filet de sécurité** dans le passage d'ordre capture a minima les indicateurs techniques si aucun chemin amont ne l'a fait — aucun trade ne se clôture plus avec un contexte vide.
2. **Post-mortem** — à la clôture, le bot croise le contexte d'entrée avec le résultat et tague automatiquement le défaut (ex. « entrée en surchauffe RSI ≥ 70 », « gap sous le SL — titre peu liquide »). Le tag « gap » se mesure par rapport au **SL réellement posé** (`sl_pct` mémorisé à l'entrée), pas à un seuil fixe : sur un titre volatil, un stop touché normalement sort à -9,6 % et se faisait taguer « gap » à tort. Un contexte manquant est tagué comme **bug de capture**, jamais comme « perte sans signal d'alerte » — une leçon fausse est pire que pas de leçon.
3. **Leçons réinjectées** — les schémas perdants sont agrégés et rappelés à l'IA dans **tous** les prompts de validation, pour éviter de répéter les mêmes erreurs.
4. **Leçons APPLIQUÉES** — un rappel dans un prompt reste un rappel : les deux défauts d'entrée que le post-mortem sait nommer sont désormais des **règles dures**, vérifiées sur les chiffres avant l'ordre (`lessons.entry_quality_veto`). Voir le garde-fou « qualité d'entrée » ci-dessous.

**Garde-fous pilotés par les données** (indépendants de l'IA) :
- **Qualité d'entrée** (`ENTRY_QUALITY_VETO`, défaut on) : entrée refusée si le **volume** du jour est sous `ENTRY_MIN_VOL_RATIO` × sa moyenne 20 j (hausse non confirmée par les échanges) ou si le **momentum 1 mois** dépasse `ENTRY_MAX_MOM_1M` (achat après l'envolée). Appliqué à deux endroits : dans le screen quantitatif (le candidat n'est ni classé ni proposé) et dans le passage d'ordre (dernier point commun aux deux chemins d'entrée). Donnée manquante = **pas** de veto : on ne refuse jamais une entrée sur une absence d'information.
- **Cooldown 10 jours** : pas de re-entrée sur un titre qui vient de perdre.
- **Réduction de taille en série de pertes** : 2 pertes → 75 %, 3 → 50 %, 4+ → 35 % du budget.
- **Corrélation avec le portefeuille détenu** : corrélation des rendements quotidiens (90j) contre chaque position déjà gérée par le bot — au-delà de 0.85, entrée bloquée (même pari, aucune diversification) ; entre 0.6 et 0.85, taille réduite de moitié. Un score quant indépendant sur deux titres du même thème (ex. AIR + SAF, aéro) ne protège pas de la corrélation réelle des cours.

`/lessons` affiche à tout moment ce que le bot a retenu et les garde-fous actifs.

> **Source de décision unique** : le jugement ACHAT/EXCLUS est produit par **une seule fonction** (`validate_candidate`) que tous les chemins appellent (scan, briefing, gain réduit, contrôle pré-achat autonome). Même stratégie d'analyse, mêmes règles, mêmes leçons partout — seul l'objectif de TP varie selon le mode.

---

## Dashboard visuel

Un tableau de bord local est servi en permanence par le bot : **http://localhost:8642**

- **Filtre de période (menu ☰)** : **Global**, **Ce mois-ci**, **Le mois dernier**, **Cette année**, **L'année dernière**. Cartes, les deux graphiques et le tableau sont recalculés sur la période choisie — y compris les coûts API, jour par jour.
  - Le **P&L cumulé est recalculé** sur la période (il repart de 0), pas simplement tronqué
  - Le **€/jour** se base sur la durée réellement écoulée, bornée à aujourd'hui
  - **P&L latent et cash restent globaux** : ce sont des instantanés, pas des flux — le libellé le précise, et le « P&L total » ne les ajoute qu'en vue Global
- **Cartes de synthèse** : P&L réalisé / latent / total, win rate, profit factor, cash, performance en €/jour, ROI sur cash engagé, **croissance de l'investissement en %** et **valeur du fonds**
- **Croissance de l'investissement** : la valeur d'une part (base 100), en tête de page — la réponse à « de combien mon investissement a-t-il grossi ? ». Trait **pointillé** pour la partie reconstituée, **plein** pour la partie mesurée, ligne du **100** appuyée (la mise de départ). Sous le graphique, la **composition du fonds** : cash + positions gérées, nommées. Le bout de la courbe suit la valeur du fonds **en direct**, sans attendre le relevé du soir — la tuile et le graphique ne peuvent donc pas afficher deux chiffres différents
- **Courbe du P&L cumulé** sur axe temporel réel — la taille de chaque point est proportionnelle au cash engagé sur le deal
- **P&L par trade** : une barre par trade avec nom, date, cash engagé et résultat annoté
- **Tableau des trades filtrable** (texte, WIN/LOSS) avec colonnes Investi et ROI
- **Positions ouvertes** : **PRU en devise de cotation ET PRU en euros**, cours, variation, P&L latent, SL/TP, badge `auto` (mode autonome) ou `hors bot` (position `hold`). Le marqueur `ᴮᴰ` signale un chiffre relevé sur Bourse Direct au dernier sync plutôt qu'un cours live — c'est ce qui donne un **P&L aux titres que yfinance ne cote plus** (GVN, MCPHY : faillite, cotation suspendue). Les positions hors gestion affichent **⛔ en SL et TP** : ces seuils ne sont surveillés par personne

La page se régénère à chaque visite — les données sont toujours fraîches. Sur Telegram, `/dashboard` envoie la même vue en image avec le résumé chiffré.

### Valeur de la part — la croissance de l'investissement

Le P&L en euros ne dit pas si le bot est bon : verser 1 000 € fait grimper le total sans qu'aucune décision n'ait été prise. Les fonds règlent ça avec des **parts** :

- au lancement, la part vaut **100 €** et le capital de départ achète des parts ;
- un **versement achète** des parts au cours du jour, un **retrait en rend** — le nombre de parts bouge, la valeur de la part non ;
- seule la **performance** fait bouger la valeur de la part.

« Ma part valait 100, elle vaut 117,52 » répond donc exactement à *combien mon investissement a-t-il grossi*, qu'on ait versé de l'argent en route ou pas. C'est la mesure qu'utilisent les fonds d'investissement (*time-weighted return*).

**Périmètre — ce que le bot pilote.** Le fonds, c'est le **cash + les positions gérées**. Les positions `hold` (long terme) en sont exclues : leur sort ne mesure pas le bot. Décision du 19/08/2026 — la plus grosse ligne `hold` pèse à elle seule plus que tout le reste du périmètre et porte une lourde moins-value latente issue d'une décision *antérieure* au bot ; l'inclure noierait la performance du bot dans un pari qu'il n'a jamais pris.

**Deux régimes, jamais mélangés en silence :**

| Régime | Période | Comment | Trait |
|---|---|---|---|
| **Reconstitué** | du 1er trade au 19/08/2026 | bâti sur les seuls trades clôturés — juste aux dates de sortie, interpolé entre, **aveugle aux plus-values latentes de l'époque** | pointillé |
| **Mesuré** | depuis le 19/08/2026 | relevé de la valeur réelle chaque soir à 22h15, après la clôture US | plein |

Chaque point porte sa provenance, et le graphique la montre par la **forme du trait** — pas par la couleur, pour que la distinction survive au daltonisme et à l'impression.

**Après un virement, déclarez-le :**

```
/nav depot 1000       (ou : /nav retrait 500)
```

Sans cette déclaration, l'argent versé serait compté comme une performance — exactement ce que la valeur de part existe pour empêcher. Le bot ne peut pas le deviner : un virement et un gros gain se ressemblent sur le solde. Il **prévient** en revanche dès qu'un relevé bouge de plus de 15 % en un jour, cas où un mouvement d'espèces non déclaré est plus probable qu'une performance réelle.

La série vit dans `nav_history.json` (non commité — données personnelles).

### Accès à distance (Tailscale)

Le dashboard n'a **pas d'authentification** — ne l'exposez jamais à Internet. Deux options sûres :

**Option recommandée — `tailscale serve`** (tailnet uniquement, HTTPS automatique, aucun changement de config) :

```bash
tailscale serve --bg 8642
# → https://votre-mac.votre-tailnet.ts.net accessible depuis vos appareils Tailscale
tailscale serve --https=443 off   # pour désactiver
```

**Alternative — bind réseau** (tailnet + réseau local) : dans `.env`, ajoutez `DASHBOARD_BIND=0.0.0.0` puis `./bot.sh restart`. Le dashboard devient accessible via l'IP Tailscale du Mac (`http://100.x.y.z:8642`). À réserver à un réseau de confiance.

> 💡 **Ne notez jamais le lien.** Tailscale renomme (`yok` → `yok-2` → `yok-3`) et ré-adresse la machine à chaque réinstallation ou mise à jour. `/dashboard` recalcule l'URL à chaque appel, et le bot vous prévient sur Telegram au démarrage si elle a changé.

---

## Personnaliser les conseils IA

Par défaut l'IA ne connaît que votre portefeuille temps réel et le contexte macro du jour. Pour des conseils adaptés à votre situation réelle :

```bash
cp CLAUDE_TRADING_CONTEXT.example.md CLAUDE_TRADING_CONTEXT.md
# Éditez avec votre situation — objectif, positions hors-bot, règles, historique récent
```

Ce fichier est injecté automatiquement dans chaque prompt IA (`/morning`, `/scan`, `/research`). Il est dans `.gitignore` — jamais publié.

---

## Mettre à jour le bot

```bash
./bot.sh update
```

Une seule commande : `git pull` + installation des nouvelles dépendances + redémarrage. Vérifiez ensuite les nouveautés via `/update` dans Telegram.

---

## Changelog

### 2026-11-19 — Réanalyse : un veto de volatilité (ATR) ne casse plus une thèse

- **Cause** : le refus « 2×ATR (10,1 %) dépasse 10 % » (titre trop volatil pour le SL maxi) tombait dans la catégorie « défaut cité par l'IA ». Pour la réanalyse, c'est un « achat nul » : BTSG marqué « thèse cassée » le matin même où le jugement de fond disait MAINTENIR, et, à +2 % du PRU, vente au marché programmée à l'ouverture
- **Correctif** : `decisions.categorie_motif` classe toute mention de l'ATR en « veto quantitatif », comme le RSI ou la MM200. Un veto technique dit « pas maintenant », pas « mauvais achat »

### 2026-11-18 — Réanalyse : une thèse cassée près du PRU est vendue, plus seulement protégée
- **Pourquoi** : HUM, thèse cassée le 18/11 au matin par un fait daté (règle CRUSH du 16/11 : audits Medicare Advantage durcis, récupérations jusqu'à 2018 — Humana est l'assureur le plus exposé). Le cours était à +0,7 % du PRU : la « protection » ne pouvait rien verrouiller (stop +1 € net trop près du cours), le stop initial est resté à −7 % et a été touché l'après-midi même (−9 % en séance)
- **Règle** : thèse cassée ET cours sous PRU × (1 + `REVIEW_EXIT_PCT` %) (3 % par défaut, sous le PRU compris) → vente au marché, via le même chemin que les autres sorties (`stale_exit._annuler_protections` qui vérifie le carnet, puis `_vendre_au_marche`). Au-dessus, rien ne change : objectif sous le plus haut récent et stop à +1 € net
- **Quand** : la réanalyse tourne à 10h15 ; marché fermé (US) ou session coupée → la vente part à la première sync horaire où le marché est ouvert et la session connectée. Un seul message d'attente et une seule tentative de vente par position et par jour ; annulation non confirmée → pas de vente (jamais de doublon)
- **Ce que ça change** : cette vente peut matérialiser une petite perte — c'est voulu, la thèse ne tient plus et le stop vendrait plus bas. Seul un jugement de fond du modèle principal déclenche une thèse cassée (pas un refus de timing, pas un veto Jev). `REVIEW_EXIT_PCT=0` revient au comportement précédent

### 2026-11-16 — Carnet d'ordres : jeton legacy renouvelé, message du trailing clarifié
- Cause de l'échec « intermittent » du carnet enfin lue dans le diagnostic : BD redirige vers `/fr/legacy-token-expired`. Le jeton des pages legacy expire quelques heures après le login alors que la session reste vivante ; `read_order_book` le fait renouveler en ouvrant la page carnet du site dans un onglet à part, puis relit
- `/trailing` n'affiche plus « pas une remontée » : il dit où est le stop, où tomberait le stop suiveur et à partir de quel cours il prendra le relais (`trailing.explication_stop_en_place`)

### 2026-11-13 (2) — Réanalyse : un refus de timing ne casse plus une thèse, un TP manuel n'est plus rabaissé
- `reanalyse.achat_nul_aujourdhui` ignore désormais les refus qui portent sur le **moment** d'achat (surchauffe, résistance, repli, RSI…) : BTSG était marqué « thèse cassée » le 11/11 pour « surchauffe sous résistance » alors que le jugement de fond disait MAINTENIR
- Un **veto Jev** ne marque plus non plus la thèse cassée : il juge si nos données de recherche contiennent les preuves (vide quand Yahoo est en panne), pas la société ; seul le jugement de fond du modèle principal peut casser une thèse
- Un objectif posé avec `/tp` est marqué `tp_manuel` : la réanalyse ne le rabaisse plus (BTSG : 100.48 → 73.16 le 12/11)

### 2026-11-13 — Achats Expert manuels : protection remontable
- Un achat `/ordre acheter … expert` ne gardait pas les ids de ses jambes SL/TP (la position n'existe qu'à l'exécution) : ni le trailing, ni `/securiser`, ni `/tp` ne pouvaient toucher sa protection. Les ids sont mis de côté à la confirmation (`manual_buy_protections`) et le sync les rattache à la position créée

### 2026-11-11 (3) — `/tp` remplace l'objectif sur Bourse Direct
- Jusqu'ici `/tp` ne changeait que la fiche locale : l'ordre BD gardait l'ancien TP. Désormais, position protégée + session ouverte → remplacement sur BD via `protection_ops.remplacer_protection`, stop conservé

### 2026-11-11 (2) — Sortie par stop suiveur pour les positions autonomes
- **`EXIT_MODE=trail`** (défaut) : le stop suit le plus haut des clôtures depuis l'achat − 4 ATR (`TRAIL_ATR_MULT`), sans redescendre ; palier `suiveur` dans `trailing.trailing_target`, plus haut tenu par `trailing.update_peak` (`peak_close` en base)
- **TP BD lointain** : les nouveaux achats autonomes posent leur TP à +50 % (`TRAIL_FAR_TP_PCT`) ; l'objectif de l'analyse reste le critère d'entrée (gain visé vs frais, R/R). Si BD refuse la limite, l'ordre repart avec l'objectif de l'analyse
- **Durée maximale optionnelle** (`TRAIL_MAX_HOLD_DAYS`, `stale_exit.time_stop_cycle`) : vente au marché au-delà de N jours de bourse, gain ou perte. **Désactivée par défaut** : elle aide sur 137 titres mais nuit sur l'univers mondial du scan
- **`backtest.py --trail`** : rejoue la règle telle que le bot l'exécute (stop en séance), voir [Backtest](#backtest-backtestpy)

### 2026-11-11 — Trailing : deux défauts qui empêchaient de remonter les stops d'ordre d'achat
- **Carnet illisible = trailing abandonné.** Quand le carnet legacy BD ne trouve pas le compte CTO (échec intermittent depuis le 12/10, sans changement de `.env`), `trailing_stop_cycle` s'arrêtait net. BTSG (+8 %, seuil +6 %) n'a donc pas été remonté les 10 et 11/11. Désormais le cycle continue : les protections dont le bot connaît les `protection_ids` sont remontées sans le carnet ; les autres sont sautées, jamais annoncées « à nu » sur une lecture ratée
- **La branche `protection_ids` plantait** (`UnboundLocalError` sur `tp`, calculé plus bas dans la boucle depuis le découpage du 11/08) : aucune protection portée par un ordre d'achat Expert n'était remontée par le trailing. TP et ATR sont maintenant calculés dans la branche
- **Carnet : relecture après 3 s** si le compte n'est pas trouvé, puis un diagnostic sans donnée personnelle dans le log (statut HTTP, taille, présence du sélecteur, URL finale) pour trouver la cause de l'échec intermittent

### 2026-11-10 — Palier 2 du trailing désactivé, gestion des gagnants backtestée
- **`backtest.py --exits`** : simule enfin le palier 2 de production (actif depuis le 03/08, jamais backtesté) et compare TP 2 / 2,5 / 3 R et une sortie sans TP au chandelier 3 / 4 ATR — voir [Backtest](#backtest-backtestpy)
- **Palier 2 désactivé** (`TRAIL_LOCK=off`, nouveau réglage) : perdant sur les trois univers ; le palier 1 (breakeven) reste. `/trailing` l'indique
- **Seuil breakeven manuel** : la doc rappelle que `BREAKEVEN_THRESHOLD=4` est le pire réglage mesuré le 15/09 ; le test des deux seuils ne dépend plus des valeurs du `.env`

### 2026-08-19 (2) — Un seul prix, de l'annonce au carnet d'ordres
Suite du rejet RTX. L'arrondi au pas de cotation n'existait qu'**à l'envoi** :
le message Telegram annonçait « Entrée 224.4312 », le contexte mémorisé gardait
la même valeur, et l'ordre partait à 224.43. Trois chiffres pour un seul achat.

Rien n'était cassé — mais un bot qui annonce un prix et en envoie un autre
n'inspire pas confiance, et l'écart aurait fini par fausser un calcul de PRU.

- **Le prix est arrondi à la SOURCE**, dans `validate_candidate` : le prix
  *décidé* est désormais le prix *traitable*, et tout ce qui suit en hérite.
  L'arrondi de l'envoi ne fait plus que confirmer.
- **`ticks.py`, module feuille** : la règle vit à UN endroit, partagé par
  l'analyse (qui décide le prix) et l'envoi (qui le transmet). Deux
  implémentations de l'arrondi, c'est la garantie qu'elles divergeront un jour
  — un test vérifie qu'elles rendent le même résultat.
- **Le pas européen se resserre avec le cours** (0,0001 sous 1 €, 0,001 sous
  10 €, 0,01 au-delà). MiFID II fait dépendre le pas du cours *et* de la
  liquidité : il n'est pas déductible d'un cours seul, donc on le devine —
  volontairement trop **fin** plutôt que trop **grossier**. Trop fin coûte un
  aller-retour avec BD, qui le signale par un 400 et que le code retente ; trop
  grossier déplace le prix pour de bon. Arrondir au centime un titre à 0,15 €
  le bougerait de plus de 3 % : un SL déplacé de 3 %, ce sont des euros réels.

Trouvé en écrivant les tests, sans rapport avec l'arrondi : `{'N/A':+}` lève
`ValueError: Sign not allowed in string format specifier`. La ligne « Momentum
1 mois » du bloc technique combinait un défaut textuel et un format signé —
elle faisait planter `validate_candidate` **en entier** pour tout titre sans
assez d'historique. Les lignes voisines testaient `is not None` ; celle-là
l'avait oublié. Corrigée, avec son test de non-régression.

### 2026-08-18 (5) — RTX : le NYSE a refusé un prix à trois décimales
Le motif du rejet, que ni l'app ni l'API ne donnent, est écrit dans le carnet
légal : **« Achat rejeté marché »**. Ce n'est pas Bourse Direct qui a refusé,
c'est le NYSE.

La limite envoyée était **224.431 $**. Les actions américaines se traitent au
cent (SEC Rule 612) : trois décimales est un prix intraitable.

Le bot comptait sur la validation de BD, qui renvoie bien un
`400 — Le pas de cotation pour cette limite est 0.01` et déclenche un retry
arrondi. **Mais cette validation est inconstante** : JNJ l'avait eue la veille
et s'était exécuté après arrondi ; RTX ne l'a jamais eue — `create_order` a
répondu 200, et l'ordre est mort à la bourse. Une garantie qui ne se déclenche
qu'une fois sur deux n'en est pas une.

- **Les prix US sont arrondis au cent AVANT l'envoi**, sans attendre que BD
  s'en aperçoive. Achat vers le bas, vente vers le haut, SL vers le haut, TP
  vers le bas — on ne paie jamais plus cher ni ne protège moins que voulu.
  *(Depuis le 19/08/2026 l'arrondi remonte encore plus haut : à l'analyse.)*
- **Le retry sur 400 reste** pour les autres places, dont le pas dépend du cours
  (AIR : 0,05) et que BD signale de façon fiable.

Bonne nouvelle au passage, lisible dans le même carnet : les deux jambes de
protection de RTX **n'y figurent pas**. Le « Ordre en cours » affiché par l'app
est un artefact — rien n'est réellement actif côté marché.

### 2026-08-18 (4) — Un ordre rejeté par BD était invisible de bout en bout
`/order/create` a répondu 200 pour RTX, avec un id et ses deux jambes de
protection. Le bot a annoncé **« ✅ ORDRE AUTONOME PLACÉ SUR BD »**, crédité
l'engagement au budget… puis Bourse Direct a **rejeté** l'ordre. Personne n'est
revenu vérifier : le rejet a été découvert sur le téléphone, plusieurs heures
après.

Deux défauts se cumulaient :

- **Le parseur ne connaissait pas « Rejeté ».** Aucune de ses branches (`en
  cours`, `exécuté`, `annulé`) ne correspondait : le statut restait à `None`.
  L'ordre n'était donc ni actif, ni annulé, ni rien — invisible du sync, du
  trailing et de l'utilisateur.
- **Rien ne revenait sur l'annonce.** Le sync post-ordre tourne 8 s plus tard,
  mais il ne regarde que les positions ; un ordre refusé lui échappe. C'est la
  même faute que l'alerte du watchdog qui ne revenait jamais sur son verdict —
  annoncer un succès sans en contrôler l'issue.

- **`schedule_order_verification`** relit le carnet 45 s après le placement (le
  rejet n'est pas instantané) et alerte : *« ORDRE REJETÉ PAR BOURSE DIRECT —
  aucun titre acheté, aucun euro engagé »*. Le budget est rendu, sinon
  l'engagement gèlerait une place jusqu'à l'expiration.
- **Le message prévient des jambes orphelines** : les deux protections peuvent
  rester affichées « en cours » côté BD alors qu'elles n'ont aucun titre à
  vendre — c'est précisément ce qui a dérouté.
- **Aucune conclusion sur une lecture ratée** : onglet ordres illisible ou ordre
  introuvable → on se tait, le sync tranchera. Même règle que le contrôle de
  protection du 11/08.

### 2026-08-18 — Le bot disait sa plomberie au lieu de dire l'essentiel
Trois lignes de STATUS sur six portaient *« ⚠️ cours Bourse Direct du 17/08
22:35 — yfinance périmé (2026-08-14) »* — sur des cours qui étaient la dernière
clôture, donc parfaitement bons. Le bot avait déjà retenu la bonne valeur ; il
exposait le détail de son approvisionnement à la place de répondre à la seule
question du lecteur : **ce chiffre est-il à jour ?**

Trois avertissements sur un status de six lignes n'inspirent pas confiance,
surtout quand rien ne va mal.

- **Le critère devient l'ÂGE du cours retenu**, plus la source qui a échoué.
  Une séance d'écart, c'est la dernière clôture — normal avant l'ouverture,
  normal le week-end, rien à signaler. Au-delà de deux séances, le titre n'a pas
  coté et le lecteur doit le savoir : *« cours du 12/08 — pas de cotation depuis
  4 séances, ce chiffre peut avoir bougé »*.
- **Aucune note ne nomme plus yfinance, Yahoo ou Bourse Direct.** La provenance
  reste dans `source`, pour le diagnostic ; l'utilisateur voit `stale` et une
  phrase qui parle de son argent. Un test refuse le retour de ces mots.
- **L'IA garde l'information** : elle raisonne sur les cours, elle doit savoir
  qu'un chiffre est vieux — mais avec le même critère, l'âge réel.

Au passage, deux tests sont tombés non parce que le code avait changé mais
parce que leurs **dates écrites en dur avaient vieilli** : « 2026-08-11 » était
devenu vieux de cinq séances. Ils sont désormais relatifs à aujourd'hui — un
test de caractérisation dont le verdict dépend du calendrier ne caractérise
plus rien.

### 2026-08-18 (3) — Séquelle de la restauration : `bd_name` manquait
Le `/sync` suivant a produit deux avertissements contradictoires sur GVN : « sur
BD, impossible d'auto-ajouter » ET « absent des positions BD, clôture refusée ».
La même ligne, vue à la fois comme nouvelle et comme disparue.

L'état reconstitué à la main omettait `bd_name`. Or la ligne BD de GVN n'a
**aucun ticker** — titre suspendu, plus de lien marché — et son nom
« GENOMIC VISION » n'a aucun rapport avec la clé locale `GVN` ni avec son ticker
`FR0011799907.PA`, qui est un ISIN. `bd_name` est précisément le champ qui sert
à rapprocher ce cas ; sans lui, rien ne relie les deux. MCPHY s'en sortait par
chance (« MCPHY » est contenu dans « MCPHY ENERGY »).

Corrigé au niveau de la donnée. Et un défaut du code, introduit le matin même
avec le nouveau calcul d'âge : **un cours sans date était traité comme frais**.
GVN, privé de `bd_price_at`, se serait affiché comme à jour indéfiniment. Un
cours dont on ignore l'âge se dit désormais tel quel — c'est exactement l'erreur
que ce module existe pour empêcher.

### 2026-08-18 (2) — Un test a écrasé `positions.json`
En écrivant le test de bout en bout ci-dessus, `portfolio.load()` a été simulé…
**mais pas `portfolio.save()`**. Or `monitor.check_positions` écrit — il réarme
les drapeaux d'alerte. Il a donc sauvegardé le portefeuille fictif par-dessus le
vrai : `positions.json` réduit à une position, avec les seuils du test.

Rien n'est parti chez le courtier — les ordres SL/TP réels étaient intacts sur
BD, seul le fichier local a été touché. L'état a été reconstitué depuis le log
du bot (lignes BD horodatées : quantités, PRU, cours) et les ordres actifs
relevés au même moment.

C'est le frère de l'incident du 13/08, où la suite de tests envoyait de vrais
messages Telegram : une règle qui repose sur la vigilance finit par céder.

- **Les chemins des fichiers d'état sont redirigés vers un dossier temporaire**
  pour TOUS les tests (`autouse`). Même un `save()` non simulé n'atteint plus
  rien de réel.
- **Vérifié en désactivant le garde-fou** : les trois tests tombent et
  `positions.json` est modifié. Réactivé, ils passent et le fichier est intact.

### 2026-08-14 (2) — Le seuil de remontée du SL devient proportionnel à l'enjeu
Le trailing refusait de remonter le SL d'AIR de 209,7 à 210,7 : « moins de 1 %
de gain ». Objection légitime — **ça ne coûte ni token ni euro**, annuler et
reposer un ordre non exécuté est gratuit chez BD.

Le coût est ailleurs : chaque remontée annule **le SL *et* le TP** (BD ne sait
pas modifier un Expert), vérifie chaque annulation jusqu'à trois fois, puis
repose. Entre les deux, la position n'a **aucune protection** — la fenêtre qui a
laissé UNA à nu le 28/07.

Mesuré sur AIR, cours de 213 à 217 : seuil à 1 % → **1** remontée (+10,35 €
verrouillés) ; seuil à 0 % → **9** remontées (+14,80 €). Soit 4,45 € de plus
pour neuf fenêtres sans protection au lieu d'une. Et ces euros ne se
matérialisent **que si le stop est touché** : si le titre va au TP, toutes ces
remontées étaient du risque pur.

Le seuil unique en pourcentage avait pourtant un vrai défaut : sur une ligne de
5 000 €, 1 % du PRU représente 50 € — on refusait des remontées qui valaient
40 €. Deux seuils remplacent donc l'unique, et une remontée doit franchir **les
deux** :

| | rôle | commande |
|---|---|---|
| `TRAIL_MIN_STEP_EUR` (5 €) | coût **fixe** — l'avarie possible | les petites lignes |
| `TRAIL_MIN_STEP_PCT` (0,2 %) | coût **proportionnel** — ce qui est exposé | les grosses lignes |

Le gain est ramené en euros avant comparaison : le SL d'une position US est en
dollars, le comparer tel quel surestimerait l'enjeu d'environ 15 %.

Effet sur AIR : la barre passe de 9,85 € à 5,00 €, et la même montée de 213 à
217 déclenche 2 remontées au lieu d'une (+12,22 € au lieu de +10,35 €).

### 2026-08-14 — `/trailing` cassé depuis la découpe, et le test qui manquait
*« Erreur trailing : module 'autonomous_engine' has no attribute
'_trailing_cancel_failed' »* — et la commande n'allait même pas jusqu'au cycle :
elle échouait sur sa **première ligne**.

`telegram_bot` réarmait un compteur d'échecs en atteignant l'état **privé**
d'`autonomous_engine`. La découpe du 13/08 a déplacé cet état dans
`trailing.py` ; le bloc d'alias laissé derrière ne ré-exportait que les
**fonctions**, pas l'état.

**Le trailing automatique n'a jamais cessé** : `main` et `monitor` appellent
`trailing_stop_cycle`, un nom bien ré-exporté. Seule la commande manuelle était
morte, du 13/08 au 14/08.

Pourquoi rien ne l'a vu : un accès `module.attribut` se résout à l'exécution —
`py_compile` n'y voit rien — et le `except Exception` du handler transformait
l'`AttributeError` en message Telegram au lieu d'un plantage.

- **`trailing.rearm_notifications()`** remplace l'accès à l'état privé. Une
  fonction publique est importée, donc vérifiable ; un attribut atteint de
  l'extérieur ne l'est pas.
- **Un test parcourt le code et vérifie que chaque `module.attribut` écrit en
  dur existe réellement** — exactement la classe d'erreur qu'un déplacement
  produit. Il distingue les vrais modules des variables locales homonymes
  (`orders.append` sur une liste nommée `orders`) et suit les alias
  (`import sizing as _ae`). Vérifié en réintroduisant le bug : il désigne la
  ligne fautive.
- Plus un test qui exerce `/trailing` de bout en bout, puisqu'il n'y en avait
  aucun.

### 2026-08-13 (6) — Les coûts API affichaient 5,12 € pour 12,63 € dépensés
Plus de la moitié de la facture manquait. Deux causes qui se cumulaient :

- **L'amorce ne couvrait qu'Anthropic du 1er au 17/07** (5,66 $ relevés sur la
  console), en disant elle-même « usage mai-juin inconnu, non estimé ». La
  dépense Anthropic réelle est de **10 €**, jusqu'à l'épuisement du prépaiement
  le 20/07.
- **Gemini n'était compté que par le suivi interne**, aveugle du 04 au 13/08.
  La console dit **2,63 €** (10 € crédités le 09/07, solde 7,37 €).
- **Le dashboard ne sommait que le suivi quotidien** et ignorait l'amorce : il
  affichait **-0,21 €** en vue Global.

Le modèle change : ce sont désormais des **relevés de console par fournisseur**
qui font foi (`RELEVES`), chacun avec sa période et sa note. Le suivi interne ne
compte qu'**après** la dernière date couverte — additionner les deux facturerait
deux fois la même dépense.

- **Global** : 12,63 € — `anthropic 10.00€ + gemini 2.63€`, détaillé sur la carte.
- **Vue mensuelle** : mesuré seulement, et libellé comme tel. Un relevé couvre
  plusieurs mois (Gemini du 09/07 au 13/08) et rien ne permet de le découper ;
  l'attribuer en entier à un mois serait faux.
- **Mise à jour** : relever le solde sur chaque console, ajuster `eur` et `au`
  dans `api_costs.RELEVES`. Le bot ne recalcule jamais un relevé.

### 2026-08-13 (5) — Combien de temps un trade prend-il ?
Nouveau KPI : la **durée de détention**. Un gain de 100 € en trois jours et le
même en trois mois n'ont pas la même valeur — entre les deux, le capital n'a pas
travaillé. Sert à repérer les trades rapides, et à terme à voir ce qui fait un
bon candidat.

Le bot connaissait la date de **sortie** de chaque trade et jamais celle
d'entrée : les positions naissaient à quatre endroits, chacun écrivant son
propre dictionnaire, et aucun ne datait l'ouverture.

- **`portfolio.new_position()`** — une seule forme pour une position qui
  s'ouvre, `opened_at` compris. Les quatre points de création y passent, et un
  test refuse le retour d'un cinquième qui construirait son dict à la main.
- **Chaque clôture enregistre** `opened_at`, `closed_at`, `held_days` (décimal —
  un aller-retour intraday est le trade le plus rapide qui soit, l'arrondir à
  « 0 j » le confondrait avec une donnée manquante) et `held_source`.
- **`/stats`** : médiane, plus court, plus long, gagnants contre perdants, et le
  classement des **gains les plus rapides en € par jour de détention** — c'est
  lui qui répond vraiment à la question : +8 % en 2 jours passe devant +25 % en
  40 jours.
- **Dashboard** : deux tuiles (durée médiane, meilleur gain par jour), les
  colonnes *Durée* et *€/jour* dans le tableau, et un **nuage gain (%) × durée**
  — en haut à gauche, les trades rapides et rentables.
- **Ce qui n'est pas mesuré est dit tel quel.** 11 des 14 trades clôturés sont
  antérieurs au suivi : ils affichent « — » et sont comptés à part, la médiane ne
  porte jamais sur un échantillon dont on ignorerait la taille.
- **Rattrapage** limité à ce que deux sources indépendantes confirment (le log du
  cycle d'achat et `entry_contexts`) : 3 trades clôturés et 2 positions ouvertes.
  AIR n'a pas de date d'entrée fiable — elle reste vide plutôt qu'inventée.

**Le vert et le rouge du dashboard ne sont séparés que de ΔE 4.8 en
deutéranopie** (mesuré, pas estimé) : indistinguables pour un daltonien
rouge-vert. Le nuage encode donc gagnants et perdants **par la forme** — rond
plein contre triangle — en plus de la couleur, avec légende et infobulle. La
ligne du zéro est appuyée : c'est elle qui sépare gain et perte.

### 2026-08-13 (4) — Deux défauts révélés par l'achat de JNJ
**1. Le sync annonçait « non remontable » une protection que le bot sait remonter.**
JNJ affichait *« soudé à l'ordre d'ACHAT exécuté — annulation depuis l'interface
BD requise »* alors que ses **deux `protection_ids` étaient bien en base**,
capturés à la création de l'Expert comme prévu depuis le 05/08.

`trailable` ne répond qu'à une question — « le carnet expose-t-il une jambe de
vente annulable ? » — et ce n'est pas la même que « le bot peut-il remonter ce
stop ? ». `trailing.py` traite le cas `protection_ids` **avant** le cas soudé et
sait annuler les deux jambes une par une ; c'est le compte rendu du sync qui
n'avait pas suivi le correctif. Il distingue désormais les deux, et le cas
remontable s'annonce comme tel : *« ses 2 jambes sont connues — le trailing les
annulera et reposera plus haut tout seul. Rien à faire. »*

**2. « Onglet Mes ordres introuvable », cycle après cycle, jusqu'à afficher la fenêtre.**
Le navigateur tourne en mode **fenêtré** (`headless=False`). Fenêtre masquée,
minimisée ou sur un autre bureau, Chromium met le rendu en pause : lire le DOM
continue de marcher — d'où des positions parfaitement lues — mais `click()`
exige un élément visible **à l'écran** et rend la main sur timeout. Le seul
geste qui demandait un vrai clic était aussi le seul à échouer.

`_click_tab` insiste maintenant en trois temps de moins en moins dépendants du
rendu : clic normal, puis `force=True` (qui saute les contrôles
d'actionnabilité), puis `dispatch_event("click")` — l'application est une SPA
React, son gestionnaire se déclenche sans qu'un pixel soit peint. La fenêtre
n'est jamais remontée au premier plan : le bot ne doit pas voler le focus de la
machine pour lire un onglet. L'échec, lui, dit désormais *pourquoi*.

À noter : le garde-fou du 11/08 a parfaitement joué son rôle entre-temps — le
sync a suspendu ses conclusions au lieu d'annoncer trois positions à nu.

### 2026-08-13 (3) — La suite de tests envoyait de VRAIS messages Telegram
Alerte reçue sur le téléphone : *« 🔀 FALLBACK IA ACTIF — mort en échec →
bascule sur vivant »*. Ni « mort » ni « vivant » n'existent : ce sont les
doublures de `tests/test_fallback_ia.py`.

Ces tests exercent la bascule de provider IA, laquelle notifie par Telegram —
et `tg.send` fait un **vrai POST HTTP**. Chaque exécution de la suite envoyait
donc une fausse alerte parfaitement crédible **sur le canal qui sert aux vraies**.
Environ cinq messages avant que ce soit repéré.

La règle « aucun test ne touche le réseau, Telegram, Playwright » existait
depuis le premier jour… **en commentaire** dans `conftest.py`. Une règle
déclarée n'est pas une règle appliquée.

- **Coupe-circuit `autouse`** : `requests.get/post/put/patch/delete/head/request`
  et `Session.request` lèvent `SortieReseauInterdite` dans tous les tests, sans
  que ceux-ci aient à y penser — c'est le seul niveau qui tienne, puisque
  l'oubli vient précisément de ce qu'on n'y pense pas.
- **Sorties Telegram neutralisées à la source** et capturées, pour que les
  tests puissent encore vérifier ce qui *aurait* été envoyé.
- **Doublures renommées** `FAUX-PROVIDER-KO` / `FAUX-PROVIDER-OK` : si une fuite
  survenait malgré tout, le message ne pourrait plus passer pour une vraie alerte.
- **10 tests** verrouillent le coupe-circuit lui-même, dont un qui rejoue
  l'incident.

Effet de bord révélateur : la suite passe de **11,8 s à 2,7 s**. D'autres tests
faisaient des appels yfinance réels sans que personne l'ait voulu.

### 2026-08-13 (2) — Le watchdog criait au blocage sur un job simplement lent
Ce matin : *« Job planifié « briefing » bloqué depuis plus de 240s »*. **Rien
n'était bloqué** — le briefing a terminé deux minutes plus tard.

La cause est la sortie de NVDA au TP la veille : une place s'est libérée, donc le
briefing a repris le chemin **complet** (screen quant sur tout l'univers, puis
pour chacun des 6 finalistes : recherche web, graphique chandeliers, analyse
vision, validation) au lieu du chemin court qu'il suivait depuis des jours faute
de place. **24 appels IA au lieu d'un.** Le seuil de 240 s était calibré sur le
chemin court ; sur les 6 briefings ayant fait le chemin complet, 2 l'avaient
déjà dépassé.

- **Budget par job** (`JOB_TIMEOUTS`) : 900 s pour `briefing`, `us_scan` et
  `weekly_swap` — les trois qui appellent l'IA en boucle et les trois qui ont
  déjà déclenché l'alerte. 240 s reste le défaut pour les checks SL/TP et le
  sync BD, où quatre minutes *seraient* une anomalie.
- **Le watchdog revient sur son alerte.** Dépasser un délai n'est pas une preuve
  de blocage : le scheduler est libéré, mais le thread est suivi et l'issue
  annoncée — *« finalement terminé en Xs, lent pas bloqué »* ou, au-delà du
  délai de grâce, *« toujours en cours »*. L'ancienne alerte affirmait « celui-ci
  n'a pas terminé » sans jamais revenir vérifier : c'était faux et ça le restait.

**Et le fond du problème : Anthropic n'est plus sollicité pour rien.** Les 159
échecs « credit balance too low » du log venaient d'un provider à sec retenté à
*chaque* appel. Un échec **définitif** (solde, clé, permission) met désormais le
provider en quarantaine 1 h ; un échec **passager** (rate limit, timeout, 5xx)
reste retenté immédiatement. Si toute la chaîne est écartée, la quarantaine est
levée et on retente — mieux vaut un aller-retour perdu qu'un bot aveugle parce
qu'un solde a été rechargé sans qu'on s'en aperçoive.

Mesuré sur l'équivalent d'un briefing : **24 appels au provider mort → 1**, et
**48 lignes de log → 4**.

### 2026-08-13 — Le suivi des coûts API était mort depuis 9 jours, en silence
`api_costs.json` n'avait pas été écrit depuis le **4 août 09:05**. Les deux
appelants passaient **cinq** arguments à `record()` qui n'en acceptait que
**trois** : le `TypeError` partait avant d'entrer dans la fonction — donc son
propre `except` ne pouvait rien rattraper — et les appelants l'avalaient par un
`except: pass`.

Neuf jours d'appels IA facturés nulle part. `/stats` et le dashboard affichaient
des coûts figés au 04/08 (donc un `net_pnl` faux), et `top_model` restait vide
**alors que c'est exactement l'indicateur construit pour révéler que le bot
tourne sur Gemini depuis le 20/07**. Le défaut a caché ce qu'il devait montrer.

- **Signature alignée** sur les appelants, jetons de cache compris.
- **Le cache est facturé à son vrai tarif** : écriture ×1.25, relecture ×0.10 du
  tarif d'entrée. Gemini les inclut dans `prompt_token_count`, Anthropic les
  compte à part — l'appelant Gemini les retranche donc pour ne pas payer deux
  fois. Le contrat est désormais explicite : *entrée = tarif plein, hors cache*.
- **La ventilation par modèle est persistée** (`daily[jour]["models"]`) : sans
  elle, `top_model` serait resté vide même sans l'erreur d'arité. Deux défauts,
  pas un.
- **Écriture atomique** du fichier de coûts, comme `positions.json`.
- **Plus aucun `except: pass`** sur ce chemin — un échec de suivi se voit dans
  le log. 13 tests, dont un qui compare la signature réelle aux appels réels.

Vérifié en conditions réelles : un appel IA est de nouveau enregistré, et
`top_model` répond `gemini-3.6-flash`.

### 2026-08-11 (7) — Phase 5 : découpe des gros modules, **plus aucun cycle d'import**
Six cycles d'import étaient contournés par **164 imports différés** au fond des
fonctions — chacun retardant la résolution juste assez pour que Python ne
proteste pas. Le graphe de dépendances en devenait illisible.

**Il n'en reste zéro**, et un test le vérifie à chaque exécution.

Cinq modules feuilles extraits (ils n'importent aucun module métier, donc
peuvent être appelés de partout) :

| Module | Ce qu'il porte | Cycle cassé |
|---|---|---|
| `tg.py` | transport Telegram : envoyer, éditer, télécharger | `ai_provider` ⇄ `telegram_bot`, `playwright_session` ⇄ `telegram_bot` |
| `ttf.py` | assujettissement à la TTF + son cache | `config` ⇄ `prices` |
| `history.py` | persistance des trades clôturés (écriture **atomique**) | `lessons` ⇄ `stats` |
| `sizing.py` | budget, capacité d'entrée, taille de position | `analysis` ⇄ `autonomous_engine` |
| `trailing.py` | les deux paliers du trailing stop | — |
| `prompt_context.py` | briques de contexte injectées dans les prompts | — |

Le dernier cycle demandait plus qu'un déplacement : `analysis` et le moteur
autonome ont **besoin l'un de l'autre**. La dépendance a été inversée — le
moteur vient **s'enregistrer** auprès d'`analysis` à son import
(`register_autonomous`), au lieu qu'`analysis` aille le chercher. Sans moteur
chargé, les points d'ancrage restent vides et le comportement est inchangé.

Autres déplacements vers leur vraie place : `schedule_post_order_sync` de
`telegram_bot` vers `sync_engine` (c'est un sync, pas une commande), et
`min_viable_cash` d'`analysis` vers `config` (c'est de l'arithmétique de frais).

`autonomous_engine` : 1 506 → 827 lignes. `telegram_bot` : 2 833 → 2 140.
130 tests, dont l'acyclicité du graphe et l'étanchéité des modules feuilles.

**Ce qui n'a PAS été fait** : la découpe des handlers Telegram par domaine
(`telegram_bot` reste à 2 140 lignes) et celle des flux IA de `analysis`
(2 052). Ces deux modules sont désormais *cohérents* — un fichier de handlers,
un fichier d'orchestration IA — et les séparer davantage relève du confort de
lecture, pas de la correction. Le gain ne justifiait pas le risque le même jour
que six autres changements.

### 2026-08-11 (6) — Phase 4 : la surface des commandes devient des données
La même liste vivait à **cinq endroits** : le dispatch `COMMANDS`, le menu
`BOT_COMMANDS`, le texte de `/help`, le guide `/tuto` et les tableaux de ce
README. Tenir cinq listes à la main n'a pas tenu : au 11/08, **5 commandes
manquaient au menu et 9 à `/help`** — dont `/dashboard`, `/lessons`,
`/reticker`, `/fallback` et `/scan_us`, toutes utilisables et documentées
nulle part.

- **`commands.py`** déclare chaque commande UNE fois (nom, handler, description
  de menu, section d'aide, arguments, exemples). Le dispatch, le menu Telegram
  et `/help` en sont **dérivés**.
- **Un handler mal nommé fait échouer l'import** — donc au démarrage du bot, pas
  au premier appel de la commande par l'utilisateur.
- **21 tests anti-dérive** : toute commande routée est au menu et dans l'aide,
  aucune route hors table, aucune section orpheline, l'aide tient dans la
  limite Telegram, et **le README ne peut plus oublier une commande**. La
  dérive devient impossible, plus seulement corrigée.
- **Les 457 lignes de `/tuto` sortent du code** vers `docs/tuto/*.txt`, lus à
  l'exécution — la doc s'édite sans toucher au code. Extraction vérifiée
  **identique au caractère près** (comparaison de hachages page par page).

`telegram_bot.py` passe de 2 833 à 2 287 lignes (−19 %).

### 2026-08-11 (5) — Phase 3 : `position_view.py`, et l'IA cesse d'être mal informée
« Combien vaut cette position » était recalculé dans **cinq** endroits :
`/status`, le STATUS planifié, le snapshot envoyé à l'IA, le dashboard et
`/stats`. Ils avaient déjà divergé — et pas seulement sur la forme.

**Le trou** : `grep -n protected analysis.py` → aucune occurrence. Le bloc
annoncé à l'IA comme « SOURCE DE VÉRITÉ » présentait les SL/TP comme des faits,
**sans jamais dire qu'aucun ordre ne les portait sur BD**. Du 31/07 au 05/08,
pendant que BAC était réellement à nu, le briefing matinal a raisonné chaque
jour comme s'il était protégé. Le drapeau existait ; il n'était pas dans ce
rendu-là.

- **`position_view.view()`** calcule tout une fois : cours retenu et sa
  provenance, variation, P&L en devise **et** en euros, PRU brut BD, perf
  aberrante, diagnostic d'absence de cours, et les drapeaux `protected`,
  `trailable`, `pending_sl`, `hold`, `autonomous`.
- **Les cinq vues ne font plus que mettre en forme.** Chacune garde son style
  (Telegram, prompt, web, texte) ; aucune ne peut plus afficher un chiffre
  différent d'une autre pour la même position.
- **Le snapshot IA hérite des drapeaux manquants** : un seuil non protecteur y
  est désormais annoncé `🚨 SL/TP NON PROTECTEURS`, un stop calculé mais non
  posé `⏳ … PAS posé sur BD`.
- **Défaut trouvé au passage** : `prices.currency_symbol` renvoyait « € » pour
  le franc suisse. Aucune position SIX détenue, donc jamais vu — corrigé par la
  délégation à `market.symbol`.

Équivalence vérifiée **sur les six positions réelles**, cours figés pour que la
comparaison soit déterministe : ancien et nouveau calcul donnent exactement les
mêmes chiffres. 14 tests ajoutés (107 au total).

### 2026-08-11 (4) — Phase 2 : `market.py`, une seule vérité sur un ticker
« Où se traite ce ticker » avait **cinq réponses indépendantes** :
`config._suffix` + `CURRENCY_BY_SUFFIX`, `monitor._is_us`,
`autonomous_engine.market_open_for`, `portfolio.market_close_expiry` et
`sync_engine.MIC_MARKETS`. C'est leur divergence qui a produit **NVDA.PA** —
`XNGS` présent dans une table, absent de l'autre, défaut « Paris », position de
1 233 € invisible du suivi SL/TP (03/08/2026).

`market.py` est un module **feuille** (il n'importe aucun module du projet, donc
il ne crée aucun cycle) : suffixe, base, devise, symbole, place US/Euronext,
marché ouvert, clôture du jour, MIC BD → ticker Yahoo. Les cinq définitions y
délèguent, code déplacé à l'identique.

**La centralisation a révélé un désaccord réel** : `market_open_for` fermait
Euronext à 17h25, `market_close_expiry` à 17h30. Ce sont deux questions
distinctes — « puis-je encore poster un ordre ? » (avec sa marge) et « quand
finit la séance ? » — donc la table porte **les deux chiffres**. Les fondre
aurait changé un comportement sans le vouloir.

20 tests figent l'équivalence avec les définitions d'avant.

### 2026-08-11 (3) — Phase 1 : `positions.json` ne peut plus être perdu ni tronqué
`positions.json` porte **tout** l'état du bot et il était lu-modifié-écrit
depuis une dizaine de threads (scheduler, polling Telegram, worker Playwright,
serveur du dashboard, timers) **sans aucun verrou, par écriture en place**.

Mesuré sur 4 threads × 200 incréments : **597 des 800 écritures perdues**, et
les lecteurs concurrents tombaient sur un JSON tronqué — que `load()` rattrapait
par un `except` muet en renvoyant… **un portefeuille vide**.

- **Écriture atomique** : fichier temporaire + `os.replace`. Un lecteur voit
  l'ancien fichier ou le nouveau, jamais un fichier à moitié écrit.
- **`portfolio.mutate()`** : lecture-modification-écriture sous verrou réentrant
  en une seule opération, sans sauvegarde si le bloc lève.
- **Les lectures BD sortent de la fenêtre critique.** Le sync tenait l'état
  chargé pendant ~30 s (deux chargements de page BD entre le `load()` et le
  `save()`) : la décision de relire est désormais prise sur la seule lecture BD,
  **avant** de charger l'état. Même traitement pour le suivi des positions
  autonomes, dont les appels de cours sont maintenant groupés en amont.
- **`/add` débite le cash et crée la position dans UNE transaction** — en deux
  écritures, un lecteur tombant entre les deux voyait le cash déjà déduit et la
  position pas encore là.

### 2026-08-11 (2) — Phase 0 : un filet de tests avant tout refactoring
14 640 lignes qui passent des ordres réels, **zéro test**. Toute factorisation
était un pari. `tests/` contient désormais **66 tests de caractérisation** :
ils figent le comportement **actuel**, pas un comportement idéal — c'est ce qui
permet de refactoriser en prouvant que rien n'a bougé.

- **`./bot.sh test`** — compilation de tous les modules + pytest, sans réseau,
  sans Playwright, sans Telegram. Exécutable bot en marche.
- **Couverture** : modèle de frais BD (les 3 ordres réels vérifiés au centime),
  parseurs de la page portefeuille (lignes réelles tirées du log), validité des
  ordres et pas de cotation, choix du cours retenu (`best_price`) et diagnostic
  d'absence de cours (`quote_problem`), les deux paliers du trailing, et le
  scénario complet du contrôle de protection (non-régression de la fausse
  alerte du matin même).
- **Dette corrigée** : `playwright` **ajouté à `requirements.txt`** (il en était
  absent alors que toute l'intégration BD en dépend — une installation neuve
  suivant le README échouait), 7 variables `.env` documentées, et suppression du
  code mort confirmé (`read_portfolio_screenshot`, `scan_sector`, `sl_from_pru`,
  `tp_from_pru`, `prices.get_price`, `_closed_with_context`, `cache_info`,
  `_needs_otp`) dont **`portfolio.update_sl` défini deux fois**, la seconde
  définition masquant silencieusement la première.

Les tests raisonnent sur les seuils **effectifs** lus dans la configuration, pas
sur des littéraux : ajuster `BREAKEVEN_THRESHOLD` dans `.env` ne casse rien.

### 2026-08-11 — Fausse alerte « SANS PROTECTION » : une liste vide n'est pas une preuve
Le sync auto de 8h a annoncé les **trois** positions à nu (AIR, BAC, NVDA). Un `/sync` lancé dans la foulée les a toutes retrouvées protégées, ordres intacts. Le log tranche : sur ce cycle, **aucune ligne `[order raw]`** — l'onglet « Mes ordres » n'avait rien rendu, alors que le cycle suivant relit les trois ordres à l'identique.

**La cause n'est pas la détection, c'est l'ambiguïté de son entrée.** `orders = []` voulait dire deux choses opposées : « aucun ordre en cours » et « je n'ai pas réussi à lire l'onglet ». Trois chemins produisaient la liste vide **en silence** : onglet non cliqué (timeout 3 s), aucun bloc trouvé (le contenu est rendu en JS, il était lu sans attente), exception en cours de lecture. Le contrôle de protection, qui conclut d'une **absence**, prenait cet échec de lecture pour un carnet vide.

- **`orders_read` distingue les deux cas** (`bourse_direct_reader`) : la liste ne vaut preuve que si des blocs ont été lus, ou si un **état vide est positivement constaté** dans la page. Sinon, échec de lecture annoncé dans le log
- **Attente du rendu** (`wait_for_selector`, 8 s) avant de lire les blocs — la course qui produisait 0 bloc est fermée
- **Le sync suspend tout raisonnement fondé sur une absence** quand `orders_read` est faux : pas d'alerte, **pas d'écrasement des drapeaux `protected`/`trailable`**, et pas de libération du budget des ordres autonomes en attente (même piège, autre conséquence : un ordre bien vivant réputé disparu)
- **Relecture de confirmation avant toute alerte** : une position vue sans protection déclenche une seconde lecture de la page ordres ; une protection vue dans **l'une** des deux lectures compte comme réelle. Il faut deux lectures abouties et concordantes pour crier 🚨
- **Le trailing ne repose plus d'ordre sur une lecture ratée** : la vérification « l'ancienne protection a bien disparu » exige désormais `orders_read` — sans elle, une lecture vide aurait validé une annulation non aboutie et créé un **doublon de vente**
- **`/annuler_bd` ne dit plus « aucun ordre trouvé »** quand l'onglet est illisible : il dit qu'il ne sait pas

Le principe, valable au-delà de ce bug : **une conclusion tirée d'une absence exige la preuve que la lecture a eu lieu.**

### 2026-08-05 (5) — Le lien du dashboard se recalcule au lieu d'être recopié
Tailscale crée un **nœud dupliqué** à chaque réinstallation ou mise à jour : la machine `yok` devient `yok-2`, puis `yok-3`, et **l'IP du tailnet change avec elle**. Tout lien noté quelque part devient donc faux sans prévenir — constaté ce jour : le lien mémorisé pointait encore sur `100.65.97.62` alors que la machine était passée à `100.108.53.48`.

Le bot est le seul à savoir où il est joignable : c'est désormais lui qui le dit.
- **`dashboard.access_urls()`** interroge `tailscale status --json` et construit les URLs (nom tailnet, IP tailnet, local) **avec le jeton**, à chaque appel — rien n'est mémorisé
- **`/dashboard` affiche le lien courant** sous le graphique
- **Au démarrage, le bot compare et prévient sur Telegram si l'adresse a changé** — plus besoin de la demander : elle arrive toute seule quand elle bouge
- **`dashboard-link.local.txt` est régénéré** à chaque lancement au lieu d'être un fichier écrit à la main
- **Piège corrigé au passage** : le bot tourne sous launchd, dont le `PATH` ne contient pas `/usr/local/bin`. Un simple `shutil.which("tailscale")` échouait et le lien tailnet disparaissait du démarrage sans un mot ; les emplacements connus sont maintenant essayés dans l'ordre

### 2026-08-05 (4) — La protection d'un Expert d'achat est annulable : il manquait l'id
Capture réseau d'une annulation manuelle (`/capture` élargi à toute requête modifiante) :

```
POST /hub/trading/order/cancel   {"order_id":"0a7d399c-fd78-49b6-8fe9-8b3ba0f6aedd"}
→ 200  "ordre 0a7d399c… en cours d'annulation"
```

**C'est exactement l'endpoint que le bot utilisait déjà.** Le blocage n'était pas l'API mais l'identifiant : `0a7d399c` n'est pas `d57ffcb4`, l'id du parent affiché dans la modal et le seul que le lecteur capturait. La conclusion « protection non annulable » était donc fausse — il manquait un id, pas une capacité.

**D'où vient le bon id** : la réponse de `/order/create` d'un Expert renvoie `children` — les ids des deux jambes SL et TP. C'est la **seule** occasion de les obtenir : une fois l'achat exécuté, ni la page portefeuille (qui n'expose que le parent) ni le carnet legacy (qui ignore les protections d'achat) ne les montrent.

- **`children` est désormais capturé et persisté** à la création de l'ordre, transporté par le sync jusqu'à la position (`protection_ids`)
- **Le trailing sait s'en servir** : plus de jambe au carnet mais des ids connus → il annule chaque jambe via `/order/cancel`, **attend et vérifie** que la protection a disparu (BD répond « en cours d'annulation » — c'est asynchrone), et ne repose qu'ensuite. Annulation non confirmée → aucun ordre posé, l'ancienne protection reste active
- **Conséquence** : une position achetée en Expert autonome devient remontable comme les autres. Le cas NVDA — stop figé à −8,6 % du PRU pendant que le palier 2 en visait +4,1 % — ne peut plus se reproduire

Les trois positions actuelles n'ont pas d'`protection_ids` (elles précèdent ce correctif) ; NVDA a été réparé en remplaçant sa protection par un ordre de vente, désormais visible au carnet et trailé normalement.

### 2026-08-05 (3) — Pourquoi le trailing ne peut pas remonter NVDA : la preuve
Question posée : « si le sync voit les SL/TP, le trailing doit pouvoir les annuler par le même chemin, non ? » L'intuition était juste — la page portefeuille **expose bien des ids annulables**, contrairement à ce qu'affirmait une note interne. C'est exactement ainsi que le trailing a annulé AIR. Le log des sous-ordres, rendu systématique pour trancher, donne le verdict :

```
AIR  4b07d823-… | Vente(CPT) 0/5  … Seuil 209.70 € En cours     → annulable
BAC  00e7bd95-… | Vente(CPT) 0/12 … Seuil 58.93 $ En cours      → annulable
NVDA d57ffcb4-… | Achat(CPT) Ordre exécuté 7/7 … Seuil 187.40 $ → PARENT
```

**NVDA n'expose qu'un seul id : celui de l'ordre d'ACHAT exécuté.** Sa protection est rendue dans le même nœud DOM, sans identifiant propre, et BD refuse d'annuler un ordre exécuté (403 légitime). La limite est côté Bourse Direct, pas côté bot.

- **Discriminant encodé** : une protection est *remontable* si l'un de ses sous-ordres porte un texte `Vente` + `En cours` **sans** `Ordre exécuté`. Le sync pose le drapeau `trailable` à chaque passage, et liste les protections non remontables dans son compte rendu
- **`/trailing` donne le palier visé et le gain qu'il verrouillerait**, avec la commande exacte à passer après annulation manuelle — au lieu de constater l'impasse
- **Origine du cas** : une position achetée en **Expert d'achat** (entrée + SL + TP atomiques) hérite d'une protection soudée au parent. C'est plus sûr à l'entrée — aucune fenêtre sans protection — mais non remontable ensuite. Les protections posées séparément en **ordre de vente** (trailing, `/ordre vendre`) restent gérables

### 2026-08-05 (2) — « Absent du carnet » ≠ « sans protection » (fausse alerte NVDA)
Le sync voyait NVDA protégé (`Achat Take Profit SL 187.40$ | TP 225.00$ · En cours`) pendant que `/trailing` annonçait « toujours aucune protection au carnet ». Fausse alerte, introduite le jour même.

**Les deux pages BD sont complémentaires, pas redondantes** — le log du carnet legacy le prouve : il ne contient *que* les deux jambes de vente d'AIR.

| Source | Voit | Identifiant annulable |
|---|---|---|
| Page portefeuille (sync) | **toutes** les protections actives, y compris celles portées par un Expert d'**achat** exécuté | ❌ |
| Carnet legacy (trailing) | uniquement les ordres de **vente** autonomes | ✅ |

NVDA est protégé par son Expert d'achat : il n'apparaît donc pas au carnet. En déduire « position à nu » était faux. Le trailing **corrobore désormais avec le drapeau `protected` du sync** avant toute alerte :
- absent du carnet **mais** protégé selon le sync → *protection active, hors de portée du bot* (rien à annuler, donc rien à remonter) — dit tel quel, avec la marche à suivre manuelle
- absent des **deux** sources → la position est vraiment à nu, alerte

⚠️ **Limite réelle, désormais annoncée dans l'en-tête de `/trailing`** : le bot ne peut remonter que les protections posées en **ordre de vente**. Une position achetée en Expert autonome garde ses SL/TP d'origine jusqu'à ce qu'ils soient remplacés à la main sur BD.

### 2026-08-05 — Le bot affichait des SL/TP qui ne protégeaient rien
Signalé par l'utilisateur : le `/status` montrait `SL $58.93 — TP $67.53` pour BAC alors que le carnet BD ne contenait **aucun ordre** pour cette valeur. Trois défauts distincts, tous du même genre — présenter une valeur mémorisée comme un fait vérifié.

**1. Aucun contrôle de protection.** Le sync mettait à jour les SL/TP *depuis* les ordres actifs, mais ne regardait jamais l'inverse : une position gérée **sans aucun ordre de protection** ne déclenchait rien. BAC est resté à nu du **31/07 au 05/08** sans un mot. Cause : l'Expert d'ACHAT qui portait ses protections avait une validité au 31/07 22h ; en expirant il les a emportées. Le sync compare désormais chaque position gérée au carnet, pose un drapeau `protected`, et **rompt le silence du sync horaire** quand une position perd sa protection.

**2. Le trailing ne reconnaissait plus ses propres ordres — et se taisait.** `find_stop_loss_order` identifiait le stop comme « la vente sous le PRU ». Le palier 2 du trailing (livré le 03/08) remonte précisément le stop **au-dessus du PRU** : dès le premier palier, les deux jambes se retrouvent au-dessus, plus rien n'est identifiable, et la position est sautée **en silence**. AIR et NVDA étaient figés depuis leur premier palier.
- Le discriminant est maintenant la position **relative** des deux jambes — la plus basse est le stop, la plus haute la cible — quel que soit le PRU
- Le cas « ni SL ni TP au carnet » n'est plus un `continue` muet : il alerte une fois par position, avec la commande de replacement prête

**3. Un SL calculé n'est plus écrit comme un SL actif.** En session BD déconnectée, le trailing écrivait le nouveau stop dans `target_low` et affichait un ordre à passer à la main — donc `/status` annonçait un stop que BD n'avait jamais reçu (AIR affiché à 209.68 quand BD tenait 205.25). Le stop souhaité part désormais dans `pending_sl` ; **`target_low` ne dit que ce que BD exécutera vraiment**, et l'écart est affiché : `⏳ SL 209.68 calculé mais PAS posé sur BD — le stop actif reste 205.25`.

**Affichage** : `/status`, le STATUS planifié et le dashboard marquent une position sans protection (`🚨 AUCUN ordre SL/TP actif sur BD`, badge `non protégé`) au lieu d'imprimer ses seuils comme s'ils étaient actifs.

⚠️ **Aucun ordre n'est replacé automatiquement.** Deux sources BD décrivent les protections différemment (page portefeuille vs carnet legacy) ; poster un Expert de vente sur une lecture erronée créerait un **doublon de vente**. Le bot détecte, alerte et fournit la commande — le placement reste un geste explicite.

### 2026-08-04 — Dashboard : filtre de période + audit des coûts API
**Filtre de période** — menu ☰ en haut à droite : **Global / Ce mois-ci / Le mois dernier / Cette année / L'année dernière**. Cartes, courbe du P&L cumulé, P&L par trade et tableau sont **tous recalculés côté client** sur la période choisie — laisser une seule valeur figée côté serveur l'aurait rendue fausse dès la première sélection.
- **Le cumul est recalculé, pas tronqué** : réutiliser le cumul global ferait démarrer la courbe au niveau hérité des trades précédents. Sur juillet elle part bien de 0
- **€/jour borné à aujourd'hui** : diviser une période en cours par sa durée nominale gonflerait le rythme
- **P&L latent et cash restent globaux** — ce sont des instantanés, ils n'appartiennent à aucune période ; le libellé le dit, et le « P&L total » ne les additionne qu'en vue Global
- **Bug corrigé pendant la mise au point** : les bornes passaient par `toISOString()`, qui convertit en UTC — minuit à Paris devient 22h la veille. Juillet perdait le 31 et récupérait le 30 juin (coûts API affichés 0,08 € au lieu de 0,10 €). Les bornes sont désormais construites en heure locale

**Audit des coûts API — le bot tourne sur le fallback Gemini depuis le 20/07.** En recoupant les tokens enregistrés avec les tarifs, **chaque appel depuis le 20/07/2026 correspond exactement au tarif Gemini** : le crédit Anthropic s'est épuisé le lendemain du démarrage du suivi, et **aucun appel Anthropic n'a été servi depuis**. Toutes les décisions de trading depuis cette date viennent du modèle de secours, pas de Sonnet — et rien, ni dans `/stats` ni dans le dashboard, ne le disait.
- **Le modèle réellement servi est désormais enregistré** (`msg.model` côté Anthropic, `model_version` côté Gemini) et non l'alias demandé : `gemini-flash-latest` est un alias evergreen, le facturer sur son nom revient à parier sur ce qu'il désigne. Ventilation par modèle conservée jour par jour, affichée dans `/stats` et sur la carte du dashboard
- **Tarif Gemini Flash corrigé** : la table facturait `flash` à 0,30/2,50 $/M — c'est le tarif Flash-**Lite**. Le Flash courant est à 1,50/7,50 $/M, soit une **sous-estimation d'un facteur 5 en entrée** sur toute la période concernée
- **Tarif Opus corrigé** : 15/75 $/M était l'ancien tarif Opus 3/4 ; les Opus actuels sont à **5/25 $/M** (surestimation de 3× si le bot y repasse)
- **Modèle inconnu → tarif haut** (10/50 $/M) et trace dans les logs, au lieu du tarif Sonnet : sous-estimer une facture qu'on ne sait pas lire donne un bilan flatteur et faux
- **Tokens de cache comptés** (écriture 1,25×, lecture 0,1×) : nuls aujourd'hui, mais les ignorer ferait disparaître l'essentiel de la facture le jour où le prompt caching serait activé
- **L'historique n'a PAS été réécrit** : la provenance d'avant le 04/08 est inférée, pas mesurée. Réécrire le journal avec une déduction la transformerait en fait. Les totaux antérieurs restent donc sous-estimés — c'est signalé plutôt que corrigé en silence

### 2026-08-04 — yfinance servait des cours vieux de 2 à 3 séances, sans le dire
- **Symptôme** : le `/status` de 9h annonçait AIR à 208,00 € et NVDA à 200,75 $ quand Bourse Direct affichait **211,40 €** et **206,64 $**. P&L faux sur les trois positions actives (NVDA donné perdant à -2,13 % alors qu'il était gagnant à +0,92 %)
- **Cause** : yfinance a renvoyé **toute la séance du 03/08 en NaN**. `get_quote` supprimait les lignes vides et servait la dernière barre valide — celle du **31/07** — en `status: ok` avec `change_pct: 0.0 %`. Rien, nulle part, ne signalait que la donnée avait deux séances de retard. Sur AIR.PA le retard atteignait **trois séances**
- **Conséquence silencieuse la plus grave** : les alertes SL/TP, le trailing et le briefing IA raisonnaient tous sur ces cours morts. Le palier 2 du trailing ne s'est pas déclenché sur AIR alors que le vrai cours (211,40 €) plaçait la position à **72 % du chemin vers le TP** — largement au-dessus du seuil de 60 %. Avec le cours périmé, le bot calculait 55 % et ne faisait rien
- **`get_quote` date désormais ce qu'il renvoie** : `as_of` (date de la barre), `stale_days` (séances de retard) et `status: "stale"` au-delà d'une séance. Une donnée périmée reste utilisable, mais elle est **annoncée comme telle**
- **`portfolio.best_price()`** — cascade unique pour toute position détenue : yfinance frais → **relevé Bourse Direct** → yfinance périmé faute de mieux. BD passe avant un yfinance périmé parce que le sync horaire le rafraîchit et que c'est le cours du courtier chez qui la position est réellement détenue — celui qui déclenchera le SL. Un relevé BD plus vieux que la barre yfinance (session Playwright déconnectée depuis des jours) ne le remplace pas
- **La provenance est affichée quand ce n'est pas yfinance** : `⚠️ cours Bourse Direct — yfinance périmé (2026-07-31)`. Un chiffre de repli qui ne se présente pas comme tel est exactement ce qui a produit ce bug
- **Le relevé BD est horodaté** (`bd_price_at`) : sans date, impossible de savoir s'il vient du sync de l'heure passée ou d'une semaine sans connexion
- **Le range intraday intègre le cours retenu** (`max`/`min`) : un range issu d'une séance périmée pouvait ignorer le cours réel et laisser passer un franchissement de SL
- Branché sur le `/status`, les alertes SL/TP, le trailing (les deux paliers) et le snapshot envoyé à l'IA

### 2026-08-03 — Bug : NVDA enregistré en `NVDA.PA`, position invisible du suivi
- **Symptôme** : `NVDA: COURS SUSPENDU — non vendable` dans le `/status`, sur une position de 1 233 € achetée et exécutée normalement une heure plus tôt
- **Cause** : `sync_engine` reconstruit le ticker Yahoo depuis le code place (MIC) renvoyé par BD. **`XNGS`** — NASDAQ Global Select, la place que BD renvoie réellement pour NVDA — **manquait dans la table des suffixes**, et le défaut de cette table est « Paris ». D'où `NVDA` + `.PA`. Yahoo ne connaît pas `NVDA.PA` → aucun cours → aucune alerte SL/TP, aucun trailing : **la position n'était plus surveillée du tout**, et le seul signal envoyé était faux
- **Le vrai défaut est structurel** : il y avait DEUX tables de places, une pour les suffixes et une pour les devises, et elles avaient dérivé — `XNGS` figurait bien dans la table des devises (le PRU en USD a été lu correctement). Elles sont désormais **fusionnées en une seule** (`MIC_MARKETS`), une ligne portant les deux informations : elles ne peuvent plus se contredire. Les compartiments US manquants sont ajoutés (`XNGS`, `XNMS`, `XNCM`, `ARCX`, `XASE`, `BATS`), ainsi que Milan, Madrid, Lisbonne et la Suisse
- **Plus de repli silencieux sur « .PA »** : une place inconnue est tranchée par la devise cotée par BD (USD ⇒ US ⇒ aucun suffixe) et **tracée dans les logs** pour être ajoutée, plutôt que subie une seconde fois
- **Le ticker de l'ordre autonome prime désormais** sur la reconstruction : quand le bot a lui-même passé l'ordre, il connaît déjà le bon ticker — validé chez yfinance avant l'achat. Le reconstruire depuis le MIC ne pouvait que faire pire
- **« COURS SUSPENDU » n'était pas un diagnostic mais une supposition.** Le discriminant existe pourtant déjà dans les données : **si BD cote le titre, il n'est pas suspendu**. `portfolio.quote_problem()` distingue maintenant trois cas — ticker faux (BD cote, Yahoo non) / vraie suspension / Yahoo indisponible — et le message dit ce qui compte vraiment : *« Position NON SUIVIE (ni SL, ni TP) tant que le ticker n'est pas corrigé »*. Appliqué au `/status`, au `/positions` et au snapshot envoyé à l'IA
- **Nouvelle commande `/reticker POSITION TICKER`** : corrige un ticker sans recréer la position. `/remove` + `/add` aurait perdu le flag autonome, le PRU brut BD, le contexte d'entrée et les compteurs de notification. Le nouveau ticker est **vérifié chez Yahoo avant écriture** — remplacer un ticker faux par un autre laisserait la position tout aussi aveugle
- Position NVDA réparée (`NVDA.PA` → `NVDA`), suivi SL/TP rétabli

### 2026-08-03 — Trailing : second palier qui sécurise le gain
- **Le breakeven ne protégeait que le capital.** Une position montée à +9% sur un TP à +10% pouvait redescendre au PRU et sortir **à zéro, tout le gain rendu** — le SL restait collé au PRU quelle que soit la distance parcourue vers le TP
- **Nouveau palier 2 — SÉCURISATION** : passé `TRAIL_LOCK_TRIGGER_PCT` (60%) du chemin PRU→TP, le SL monte **au-dessus du PRU**, à une fraction du gain acquis qui **grandit avec la progression** (`TRAIL_LOCK_MIN_RATIO` 50% au déclenchement → `TRAIL_LOCK_MAX_RATIO` 80% au contact du TP). Sur un PRU de 100 € et un TP de 110 € : SL à 103 € au cours de 106, à 105,20 € au cours de 108, à 107,24 € au cours de 109,50
- **Sur un TP étroit le palier 2 passe AVANT le palier 1** : à +3% d'un TP à +5%, 60% du chemin est fait et le stop monte au-dessus du PRU — alors que le breakeven à +6% ne serait jamais atteint sur ce trade. Ces positions n'avaient jusqu'ici **aucun** trailing
- **Marge de respiration obligatoire** : le SL sécurisé reste à au moins 2% **ou 1×ATR** sous le cours (le plus large). Un stop collé au cours se ferait sortir par le bruit juste avant le TP — sur un titre à ATR 5%, la marge s'élargit d'elle-même
- **Anti-churn** : chaque remontée annule les 2 ordres BD et en repose un, fenêtre pendant laquelle la position est à nu (incident UNA du 28/07). Le SL ne bouge que s'il gagne au moins 1% du PRU (`TRAIL_MIN_STEP_PCT`)
- **`trailing_target()` = source unique** des deux paliers, partagée par le trailing réel sur BD et par l'alerte en mode déconnecté — qui, elle, ne connaissait que le breakeven

### 2026-08-02 — Balayage du reliquat de cash + plafond de position à 1 000 €
- **`POSITION_BUDGET_MAX` passe de 800 € à 1 000 €.** Effet de bord voulu : le plancher de viabilité US étant à 930 €, le scan US n'est plus bloqué par construction (voir l'entrée frais ci-dessous)
- **Nouveau : `CASH_SWEEP_MIN_LEFTOVER` (défaut 500 €).** Si le cash restant APRÈS l'achat prévu tombe sous ce seuil, la position est agrandie pour l'absorber, frais inclus. Motif : un fond de portefeuille trop petit pour financer un second trade ne travaille pas, il attend. Exemple mesuré (GLE à 81 €) : à 900 € disponibles le moteur achetait 11 titres et laissait 9 € dormir ; à 1 200 € il achetait 5 titres d'Airbus et laissait **218 €** — désormais porté à 6 titres, 21 € de reliquat
- **Le balayage prime volontairement sur `MAX_POSITION_PCT`** — sans ça il serait sans effet dès que le plafond de taille est la contrainte active. **La contrepartie est réelle** : la perte au SL grandit dans la même proportion, et le sizing par le risque (`RISK_PER_TRADE_PCT`) n'est plus respecté sur un trade balayé. Le message d'achat annonce la nouvelle perte au SL en clair (`risque au SL 78 € au lieu de 65 €`), et `0` désactive le mécanisme
- **Pas de balayage quand le reliquat reste utile** : à 1 800 € disponibles, 577 € restent après l'achat — au-dessus du seuil, donc intacts, ils peuvent financer un autre trade
- **Le scan dimensionne sur la même enveloppe que le moteur** (budget autonome libre plafonné au cash réel, plus le cash total) : sinon l'affichage annonçait un balayage différent de celui réellement appliqué à l'ordre

### 2026-08-02 — Frais BD : barème réel, vérifié au centime sur nos ordres
Le forfait unique de 1,98 €/ordre a été remplacé le matin même par 1,98 € Euronext / 8,50 € « US et étranger ». Le tarif US était juste ; le reste ne l'était pas. Contrôle sur les tarifs publics BD **et** sur le PRU de nos propres positions (le PRU BD inclut tous les frais — la différence avec le montant exécuté les donne exactement) :

| Ordre | Montant | Frais réels | Ancien modèle | Nouveau |
|---|---|---|---|---|
| AIR 5 × 196,52 € | 982,60 € | 1,90 € | 1,98 € | **1,90 €** |
| GLE 12 × 75,55 € | 906,60 € | 5,53 € | 1,98 € | **5,53 €** |
| BAC 12 × 61,43 $ | 647,76 € | 9,03 € | 8,50 € | **9,02 €** |

- **La TTF française manquait — et c'est le plus gros poste sur une valeur française.** 0,4 % du montant (0,3 % avant le 01/04/2025), **à l'achat uniquement**, sociétés au siège en France capitalisant plus de 1 Md€. Sur GLE elle coûte **3,63 €, soit presque le double du courtage**. Ni la place ni le suffixe ne la déterminent : Airbus cote à Paris mais son siège est néerlandais (exonérée — nos 1,90 € de frais réels le prouvent), Genfit est française mais sous le milliard (exonérée aussi). Classement par `country` + `marketCap` yfinance, cache disque 30 j ; donnée manquante = **considéré assujetti** (surestimer les frais fait renoncer à un trade marginal, les sous-estimer fait entrer dans un trade qui ne se rembourse pas)
- **Le courtage Euronext est par tranches**, pas forfaitaire : 0,99 € < 500 € · 1,90 € < 1 000 € · 2,90 € < 2 000 € · 3,80 € < 4 400 € · 0,09 % au-delà. Les frais enregistrés dans l'historique le confirment un par un (AL2SI 1 130 € → 2,90 € · GNFT 851 € → 1,90 € · LBIRD 1 174 € → 2,90 €)
- **La commission de change (0,08 % par opération) manquait** : c'est elle qui complète les 8,50 € de courtage US pour retomber sur les 9,03 € réellement payés sur BAC
- **Les places non-US étaient tarifées comme les US** (8,50 €) alors que Londres et Xetra coûtent **0,15 % avec un minimum de 15 €**, Madrid/Suisse/Lisbonne 0,20 % min 18 €, et les autres marchés (dont Milan) **0,48 % min 41,90 €** — soit 5× le tarif annoncé. Latent aujourd'hui (l'univers de scan est Euronext + US), faux dès qu'on l'élargit
- **Conséquence directe sur le plancher de scan** : `min_viable_cash()` passe de 198 € partout à **130 € sur Euronext** (100 € hors TTF) et **930 € aux US**. Le forfait de 1,98 € avait fait sauter 5 scans Euronext entre le 17 et le 29/07 à 154 € de cash — alors que 154 € suffisait. À l'inverse, aucun achat US ne peut passer le seuil 5× tant que `POSITION_BUDGET_MAX` reste sous 930 € : le scan US le dit maintenant explicitement (voir « Frais Bourse Direct — barème réel »)
- `config.order_fees()` / `roundtrip_fee()` / `min_viable_amount()` prennent le **montant** de l'ordre, plus seulement le ticker ; scan, gain réduit, achat autonome et backtest y sont branchés, et le détail des frais est affiché (`courtage 3,80€ + TTF 3,63€`)

### 2026-07-31 — Analyses IA automatiques sautées quand aucun achat n'est possible
- **Le scan US planifié (16h) ne regardait que le cash, jamais les emplacements libres.** Constaté le 31/07 : 3 positions autonomes sur 3 places, cash 495 € — le scan a quand même lancé **8 validations IA** (~4 min), dont une opportunité (`GOOGL`) que le moteur ne pouvait pas acheter et qui est restée en attente. Le log dit tout : `[Auto] Max positions atteint (3 + 0 / 3)` puis, ligne suivante, `[scan] validation 1/8`
- **Nouveau garde-fou commun : `autonomous_engine.entry_capacity_block()`** — blocage *structurel* d'une entrée autonome (plus d'emplacement libre, ou budget/cash sous le plancher de viabilité). **Aucun appel réseau, aucun état transitoire** : ni session BD (elle se reconnecte) ni cours. Il répond `None` si le mode autonome est désactivé — c'est alors à l'utilisateur de décider quoi faire d'une opportunité, et rien n'est sauté
- **Scan US 16h** : sauté aussi quand toutes les places sont prises (en plus du plancher de cash existant). **Le briefing 9h05** : la recherche de candidats (passe 1 « ===CANDIDATS=== » + jusqu'à 10 validations) est sautée de la même façon — **l'analyse portefeuille, elle, reste faite** : c'est le rapport quotidien, il ne dépend pas d'une capacité d'achat
- **Le silence devient un message** : un scan sauté envoie désormais **une** ligne Telegram par jour (`⏭️ Scan US 🇺🇸 sauté — 3/3 emplacements occupés (AIR, GLE, BAC)`), le briefing affiche la raison à la place des opportunités. Sans ça, l'absence de scan est indiscernable d'une panne du scheduler (incident du 21-23/07)
- **`/scan`, `/scan us` et `/research` ne sont jamais concernés** : une demande explicite répond toujours, complète

### 2026-07-30 — Veto d'extension : testé, **réfuté**, non livré
Après la sortie au SL de JNJ (acheté au 5ᵉ jour d'une hausse de +4,3 %, au plus haut historique), hypothèse à tester : refuser un candidat dont le mouvement des 5 dernières séances est déjà tendu. Mesuré en **ATR quotidiens** (`ext_5d_atr`), seuils 1,0 à 3,0, sur 2023-2026, bootstrap 3000× et walk-forward 4 fenêtres.

| Seuil | Euronext (137 valeurs) | US (36 valeurs) |
|---|---|---|
| sans veto (référence) | -285 € · P(gagnante) **10 %** | -53 € · P(gagnante) **40 %** |
| ≤ 1,0 ATR | **-134 € · 28 %** (meilleur) | **-273 € · 12 %** (pire) |
| ≤ 2,0 ATR | -403 € · 4 % (pire) | -19 € · 47 % (meilleur) |

- **Le meilleur seuil sur un marché est le pire sur l'autre** : le signe s'inverse d'un univers à l'autre, c'est du bruit ajusté a posteriori. **Le filtre n'est pas activé.** Le code de mesure reste dans `backtest.py` (`--ext`, désactivé par défaut) pour que la conclusion soit rejouable
- JNJ était à **1,98 ATR** : aucun seuil défendable ne l'aurait bloqué. L'intuition était plausible, les données ne la soutiennent pas
- **Piège rencontré en route** : `backtest.py` figeait le trailing breakeven à **+3 %** alors que la production tourne à **+6 %** depuis juillet. Le premier verdict — « le trailing détruit la performance » — n'était qu'un artefact de ce réglage périmé ; au bon seuil, le trailing **améliore** le résultat (-285 € contre -338 € sans). Le backtest lit désormais `AUTO_BREAKEVEN_PCT` depuis `config.py`
- **Ce que le backtest dit vraiment** : le moteur quantitatif SEUL reste perdant sur les deux univers (P(gagnante) 10-40 %), ce qui confirme l'audit de juillet — l'étage de validation IA, non simulable, est ce qui doit porter l'edge
- `backtest.py` gagne `--ext` (comparaison des seuils), `--us` (univers US) et valide désormais **toutes** les variantes, plus seulement B et C

### 2026-07-30 — Alerte « SL proche » : ne part plus à l'ouverture de la position
- La zone d'alerte était `SL + 5 %`. Avec un SL à 2×ATR, toute valeur dont l'ATR est sous ~2,5 % ouvrait sa position **déjà dans la zone** : l'alerte partait immédiatement, à chaque fois (JNJ : SL à -4,6 %, zone d'alerte 0,2 % **au-dessus** du PRU)
- Nouvelle règle : le plus bas de `SL + 5 %` et des **deux tiers du chemin du PRU vers le SL** — l'alerte ne peut plus se déclencher au-dessus du PRU, quelle que soit la largeur du SL. Réarmement à +2 % au-dessus de la zone (au lieu de +8 % au-dessus du SL, inatteignable sur un SL serré)

### 2026-07-30 — P&L réalisé : conversion de devise à la clôture
- **Le P&L d'un trade en dollars était additionné tel quel à un total en euros.** Le correctif du 29/07 ne portait que sur le P&L **latent** ; la clôture, elle, enregistrait `pnl` dans la devise du trade. Première victime : JNJ, clôturé au SL le 30/07 à **-48,82 $** comptés comme -48,82 € — soit **6,4 € d'erreur** sur un seul trade
- `record_close` enregistre désormais `currency` et `pnl_eur` (converti au taux de la clôture) ; `/stats` et le dashboard raisonnent sur `pnl_eur`. Les trades antérieurs, tous en euros, ont été complétés avec les deux champs

### 2026-07-29 — Ordres et PRU des valeurs US : lecture BD corrigée
- **Un ordre US était illisible** : `/sync` affichait `? : Achat Take Profit ⚠️ SL/TP non lus` alors que l'ordre JNJ était bien présent sur BD. Deux causes, toutes deux dans `bourse_direct_reader.py` :
  - **les montants US ne sont pas libellés en euros** — BD écrit `Seuil255.60 $US`, `Lim. 268.65 $US`, cours `267.430 USD`. Les regex n'acceptaient que `€` → seuil, profit **et prix d'exécution** revenaient vides. Les montants sont désormais reconnus dans toutes les devises BD (`€`, `$US`, `USD`, `£`, `CHF`) et l'ordre porte sa devise (`currency`), affichée dans le message de sync (`SL 255.6$`)
  - **le nom tombait sur `?`** — la classe de caractères du nom n'acceptait ni `&` ni parenthèses : `Johnson & Johnson(XNYS)` ne matchait pas. Corrigée, avec suppression du code marché accolé (`(XNYS)`, ` XNYS`)
- **Conséquence silencieuse la plus grave : le prix d'exécution non lu** — c'est lui qui donne le prix de sortie réel lors d'une clôture automatique. Une vente US déclenchée serait tombée sur un fallback de prix
- **PRU : BD convertit en euros ce que le bot stocke en devise de cotation.** L'onglet « Mes positions » affiche `PRU : 238,65 €` pour JNJ et `PRU : 317,1087 €` pour ILMN (cotée 192,52 USD) — écrit tel quel dans `positions.json`, à côté d'un SL/TP en dollars, il faussait le P&L latent et les distances au SL/TP. Preuve que BD raisonne bien en EUR : son `-46,74 %` sur ILMN ne tombe juste que si cours **et** PRU sont convertis
  - Le PRU n'est plus ignoré : il est **converti** dans la devise de cotation (`fx_to_eur`) puis écrit normalement. C'est la meilleure source de prix d'entrée (frais inclus)
  - **Pas de dérive du fx** : la valeur brute de BD est mémorisée (`bd_pru_raw`) et la conversion n'est refaite que si **BD** change son PRU (renfort, correction). Sans ce garde-fou, `entry_price` aurait bougé à chaque sync au rythme du taux de change, et le P&L avec lui
  - Si le taux est indisponible, `fx_to_eur` renvoie `1.0` en repli : la conversion est alors **refusée** (elle donnerait un PRU faux de ~14 % sur l'USD) et le sync le signale. Repli : prix d'exécution de l'ordre BD, puis prix de l'ordre autonome
- **Pourquoi convertir plutôt que garder le PRU en euros** : tout le suivi compare `entry_price` au cours yfinance, qui est en **devise de cotation** (`stats`, `monitor`, trailing, breakeven, dashboard). Un PRU en euros face à un cours en dollars donnait, sur ILMN, **-39,30 % / -3 610 €** au lieu de **-46,7 % / -4 892 €** (chiffres BD) — 1 280 € d'erreur. La valeur euro n'est pas perdue pour autant : elle est conservée telle quelle dans `bd_pru_raw` et **affichée dans le dashboard**. La conversion inverse (euro → devise) reste faite au moment de poser un ordre SL/TP, où les bornes doivent être dans la devise du marché
- **Dashboard : colonnes `PRU` et `PRU €`** côte à côte, la seconde marquée `ᴮᴰ` quand elle vient directement de Bourse Direct. Visibles aussi sur mobile (le tableau défile horizontalement)
- **Dashboard : les titres en faillite ont enfin un P&L.** GVN et MCPHY sont suspendus — yfinance ne les cote plus, leur ligne restait vide. Trois sources en cascade, dans cet ordre :
  1. cours live yfinance ;
  2. dernier relevé de **Bourse Direct** — le sync mémorise cours, valorisation et ±value tels que BD les affiche (`bd_price`, `bd_value_eur`, `bd_pnl_eur`), marqués `ᴮᴰ` ;
  3. **le PRU seul** (`worthless: true`) : pour un titre acté sans valeur, la perte, c'est tout le capital engagé — aucun cours n'est nécessaire. GVN **-133 €**, MCPHY **-768 €**, marqués `≈` car c'est un calcul et non un relevé (il ignore le résidu, 0,26 € sur GVN). Le drapeau est posé automatiquement par le sync dès que BD valorise la ligne à moins de 1 % de son coût — et retiré si la valeur revient
- Les relevés BD sont sauvegardés sans jamais être annoncés comme une « modification » (ils bougent à chaque cotation, ce n'est pas un événement)
- **Dashboard : ⛔ sur les SL et TP des positions `hold`** (GVN, MCPHY, ILMN) et badge `hors bot` — afficher des seuils que le bot ne surveille pas laissait croire à une protection active
- **Messages de `/sync` éphémères** : « Synchronisation en cours » et les traces de lecture sont supprimés dès que le résultat s'affiche (`progress_fn`). Ils ne subsistent qu'en cas d'échec — c'est alors le seul message qui explique pourquoi
- **Les lignes de position brutes ne partent plus dans Telegram** : la trace ajoutée pour ce diagnostic passait par `log()`, qui envoie AUSSI au chat — le résultat du sync était noyé sous les lignes brutes. Elle va désormais dans le fichier de log uniquement (`trace()`), comme celle des ordres

### 2026-07-29 — Univers découvert automatiquement : 36 → ~550 valeurs US
- **`market_universe.py`** : l'univers US n'est plus écrit à la main. Source officielle **Nasdaq Trader** (fichiers publiés quotidiennement, libres, sans clé) → 5 149 actions ordinaires → filtre de liquidité → indicateurs calculés **par lot**. Pipeline complet mesuré : **3,8 min** pour 2 558 valeurs
- **`compute_indicators_bulk()`** produit exactement les mêmes indicateurs que `get_technicals` (contrôle d'équivalence : 0 écart sur AIR.PA, GLE.PA, UNA.AS, OR.PA, ASML.AS). Indispensable : en unitaire, un an d'historique par ticker fait rate-limiter yfinance dès quelques centaines d'appels
- **`SCAN_US_MIN_DOLLAR_VOLUME` (défaut 200 M$/jour)** — le réglage qui compte. Mesuré : à 5 M$/j le top 8 se remplit de micro-caps biotech à +230 %/+785 % qui évincent tout le reste ; à 200 M$/j on obtient JBHT, SCCO, CVS, HUM, TD… liquides et sûrement traitables chez BD. `0` désactive et revient à la liste manuelle
- **Veto ATR déplacé dans le screen** : `validate_candidate` rejetait déjà les titres trop volatils (SL technique > `MAX_SL_PCT`) — les filtrer dès le classement évite de leur brûler une validation IA et empêche les « billets de loterie » de saturer le top 8
- **Rafraîchissement planifié le dimanche 08h00**, marchés fermés. **Jamais à la demande** : un passage complet fait rate-limiter yfinance, ce qui dégraderait les cours du scan et du suivi de positions
- Repli automatique et silencieux sur la liste manuelle si le cache est absent ou périmé (> 3 jours) — jamais de scan sur données mortes

### 2026-07-29 — `/stats` : P&L latent faux, corrigé
- **Une position dont le cours était indisponible disparaissait du total, sans aucun signal.** Constaté en réel : latent affiché **+7,91 €** au lieu de **+74,91 €**, AIR étant muette à cet instant (rate-limit yfinance). `/stats` liste désormais les positions non valorisées et annonce le total comme **INCOMPLET**
- **Aucune conversion de devise** : le P&L latent d'une position en USD était additionné tel quel à un total en euros. Corrigé via `fx_to_eur` (invisible aujourd'hui — AIR et GLE sont en EUR — mais faux dès la première position US)

### 2026-07-29 — Univers de scan élargi : 115 → 149 valeurs Euronext
- **+34 valeurs** (Paris, Amsterdam, Bruxelles). L'univers était incomplet **même sur le CAC 40** : `OR.PA` (L'Oréal, un des premiers poids de l'indice), `AKE.PA`, `BVI.PA`, `SW.PA`, `VIV.PA`, `URW.PA`, `FGR.PA` en étaient absents
- **Chaque ajout validé sur données réelles**, pas ajouté de mémoire : technicals yfinance exploitables (RSI, momentum 12-1, MM200) **et** liquidité médiane ≥ **2 M€ échangés/jour** sur 3 mois. 23 candidats ont été écartés pour illiquidité (de 0,01 à 1,97 M€/jour) — avec ~4 € de frais aller-retour et un seuil de rentabilité à 5×, une valeur au spread large coûte plus cher que les frais eux-mêmes
- Effet mesuré immédiatement : le filtre quantitatif passe de **7 à 12 candidats** (régime NEUTRAL), dont 3 nouveaux dans le top 8 envoyé à l'IA (`KBC.BR`, `AGS.BR`, `GNFT.PA`). Durée du screen inchangée (~5 s, 10 threads)
- Les garde-fous restent souverains : `GNFT.PA` (+195 % sur 12 mois) et `SOI.PA` arrivent haut au score mais sont **vetoés sur l'ATR** (5,6 % et 10,5 % → SL requis au-delà du plafond `MAX_SL_PCT`). Le momentum les remonte, le risque les écarte
- ⚠️ **Ne jamais ajouter un ticker sans repasser les deux tests** (données yfinance + liquidité) — la liste fixe existe précisément parce que l'IA inventait des tickers (commit `5a7dc2f`)
- `/scan us` et `US_UNIVERSE` inchangés (36 valeurs)

### 2026-07-28 — `/scan us` : scan US à la demande
- **`/scan us`** (ou `/scan_us` en un tap depuis le menu) : relance le scan sur les **36 valeurs US** seulement. Jusqu'ici le scan US n'existait qu'en automatique à `US_SCAN_TIME` (16h) — impossible de le relancer pendant la séance de Wall Street sans lancer le scan complet (~100 tickers), bien plus lent et coûteux en appels IA
- **Pas de plancher de cash** contrairement au scan planifié : une demande explicite doit toujours répondre, même si aucun achat ne passerait le garde-fou frais
- Prévient si la séance US est fermée (ouverture 15h35 Paris) : les opportunités validées attendront l'ouverture au lieu de laisser croire à une entrée imminente
- `/scan` sans argument reste l'univers complet, inchangé

### 2026-07-28 — Scan : taille réelle du moteur + explication de l'inaction
- **Fin de l'écart entre le scan et le moteur** : le scan dimensionnait avec `POSITION_BUDGET_PCT` (budget manuel) alors que le moteur autonome dimensionne **par le risque**. Le 28/07 il proposait LLY à **89% du cash** — une taille que le moteur refusait. Suivre l'affichage à la main revenait à contourner ses propres garde-fous. `compute_position_size()` est désormais la **source unique** utilisée par le passage d'ordre réel ET par l'affichage
- Si le moteur refuserait l'entrée (titre trop cher pour le budget de risque, veto de corrélation), le scan l'écrit et **n'affiche plus de commande manuelle**
- **Le scan explique pourquoi il n'entre pas** : `entry_blocked_reason()` (places occupées, mode désactivé, session BD non connectée, budget insuffisant). Avant, il affichait « Passer l'ordre (mode Playwright) » sans contexte, ce qui laissait croire que le mode autonome était inopérant alors qu'il était simplement à sa limite de positions
- **`/auto positions N`** : nombre max de positions autonomes simultanées (1-10). L'avertissement rappelle que N lignes exposent jusqu'à N × `RISK_PER_TRADE_PCT` % du budget
- **Bug corrigé** : `set_config()` remettait `max_positions` à sa valeur par défaut à **chaque** `/auto on` — un réglage manuel était silencieusement perdu au premier changement de budget

### 2026-07-28 — Commande `/trailing`
- **`/trailing`** : force une vérification du trailing stop à la demande, avec le détail de **chaque** position évaluée (écart au seuil, SL actuel, raison du non-déclenchement). Le cycle automatique reste volontairement silencieux quand il n'a rien à faire — utile en fonctionnement normal, frustrant quand on veut juste savoir où on en est
- Rappel du rythme automatique, désormais documenté dans `/tuto` et le README : **chaque heure à :35** (jours de marché, 9h-22h, session BD connectée) + déclenchement immédiat dès qu'une position franchit son seuil lors des checks 9h/12h/15h/17h
- La commande réarme les notifications d'échec : une demande explicite obtient toujours une réponse, même si le même échec a déjà été signalé par un cycle automatique

### 2026-07-28 — Trailing : bon ordre ciblé, plus de churn inutile
- **Cause du 403 « une erreur est intervenue »** (trailing AIR bloqué depuis le 27/07) : un bloc consolidé BD mélange l'ordre d'**achat parent exécuté** et la **protection active**. Le bot annulait toujours le premier id du bloc — celui du parent, non annulable. Textes réels relevés : `Achat(CPT) Ordre exécuté … Annulé` vs `Vente(CPT) … En cours`
- **Sélection explicite** : le trailing ne vise plus qu'un sous-ordre **actif ET non exécuté**, et seulement s'il est identifié **sans ambiguïté**. Sinon il **s'abstient** (aucune annulation à l'aveugle : sur compte réel, viser le mauvais id laisserait la position à nu) et explique la situation
- **`/order/cancel` : payload corrigé** — le site n'envoie que `{"order_id"}`, le bot ajoutait `login` + `csrf` (confirmé par capture réseau, HTTP 200 vs 403)
- **`BREAKEVEN_TOLERANCE_PCT` (défaut 0.3)** : BD arrondit au pas de cotation, donc un SL « au PRU » retombe quelques centimes dessous (196.84 pour un PRU de 196.90). Sans tolérance le bot annulait/reposait la protection en boucle pour un gain nul, en exposant la position à une fenêtre **sans protection** à chaque passage
- **Limite connue** : quand la protection est rattachée à l'ordre d'achat exécuté (cas des positions dont le SL/TP vient de l'ordre Expert d'achat initial), BD n'expose pas d'id annulable sur la page portefeuille — le bot s'abstient et le SL doit être remonté à la main. Les ids existent sur la page carnet d'ordres : `read_order_book()` journalise les appels API de cette page pour construire le correctif

### 2026-07-25 — Corrélation au portefeuille + garde-fou « thèse falsifiable »
- **`correlation_risk.py`** : avant une entrée autonome, corrélation des rendements quotidiens (90j, `CORR_LOOKBACK_DAYS`) contre chaque position déjà gérée par le bot (`portfolio.get_managed_positions()`, HOLD long terme exclues). Au-delà de `CORR_VETO_THRESHOLD` (défaut 0.85) : **entrée bloquée** — même pari qu'une position détenue, aucune diversification réelle même si les scores quant sont indépendants (ex. AIR + SAF, même thème aéro). Entre `CORR_DAMPEN_THRESHOLD` (0.6) et le seuil de veto : taille réduite de moitié, comme les autres réducteurs (série de pertes, volatilité)
- **`validate_candidate`** : le format de sortie exige désormais un champ **« Risque principal »** — un scénario concret et falsifiable qui invaliderait la thèse, pas une généralité. Objectif : forcer un raisonnement à double sens (thèse haussière + risque concret) avant le verdict ACHAT, plutôt qu'une étiquette LOW/MEDIUM/HIGH sans substance. Inspiré du mécanisme de débat haussier/baissier du framework open-source TradingAgents (TauricResearch) — le reste de son architecture multi-agents n'a pas été repris (déjà couvert ici par les garde-fous quantitatifs durs de `validate_candidate` : RSI, MM200, ATR, ratio R/R)
- Nouveaux paramètres `.env` : `CORR_LOOKBACK_DAYS`, `CORR_DAMPEN_THRESHOLD`, `CORR_VETO_THRESHOLD`

### 2026-07-18 — IA de secours (fallback multi-providers)
- **`FallbackProvider`** : si le provider IA principal échoue (crédits épuisés — incident du 17/07, panne, rate limit), le bot bascule automatiquement sur le(s) provider(s) de secours listés dans `AI_FALLBACK_PROVIDERS` (ex: `gemini,groq`), essayés dans l'ordre. Le bot reste opérationnel au lieu de devenir aveugle. Notification Telegram à la première bascule (throttlée 1×/6h)
- **`/fallback gemini CLE_API`** : configuration **depuis Telegram** pensée pour les non-techniciens — la clé est **testée en réel** avant activation, écrite uniquement dans `.env` local (gitignoré), et **le message contenant la clé est supprimé du chat** immédiatement (elle ne reste pas dans l'historique Telegram). `/fallback` = état de la chaîne (clés masquées), `/fallback off` = désactivation
- Clés lues à chaud (`os.environ` d'abord) : la bascule fonctionne **sans redémarrage**. Les appels Gemini sont désormais comptés dans les coûts API (tarifs flash/pro) — le bilan reste honnête quel que soit le provider

### 2026-07-18 — Coûts API intégrés au bilan (P&L net honnête)
- **`api_costs.py`** : chaque appel Anthropic enregistre ses tokens réels (renvoyés par l'API) dans `api_costs.json` (gitignoré), valorisés au tarif du modèle (Haiku/Sonnet/Opus). Amorce : 5,66$ constatés sur la console Anthropic du 01-17/07 (CSV) ; l'usage mai-juin, inconnu, n'est **pas estimé** — on ne comptabilise que le mesuré
- **`/stats`** : lignes « Coûts API IA » (total + mois en cours) et « NET après IA » ; **dashboard** : cartes « Coûts API IA » et « P&L net après coûts IA » + résumé Telegram
- Motif : les frais de courtage sont déduits par trade, mais les coûts IA (2e charge réelle) étaient invisibles → le bilan surestimait l'efficacité du bot. Conversion USD→EUR au fx live

### 2026-07-17 — Coûts API réduits (~60-70%) sans toucher à la décision
- **Résumé macro automatique** : `macro_analysis.md` (47 Ko ≈ 12k tokens) était injecté ENTIER dans chaque revue de positions (scan + briefing) — 60-70% de la facture API. Au-delà de 6 000 caractères, il est désormais **condensé (~2 500 chars) par le modèle cheap**, avec cache sur date de modification (regénéré uniquement quand le fichier change). Un dump de 47 Ko dilue l'attention du modèle : le condensé sert *mieux* la décision. En cas d'échec IA → texte intégral (jamais dégradé)
- ~~**Lecture de graphique sur le modèle cheap**~~ (remplacé le 06/11/2026 : `complete_with_image`, modèle principal — les supports/résistances lus pèsent sur le verdict) (`complete_cheap_with_image`, Haiku côté Anthropic) : décrire chandeliers/supports/résistances est une tâche descriptive, pas un jugement — le verdict ACHAT/EXCLUS reste intégralement sur le modèle principal (Opus 5.5 depuis le 01/10/2026)
- Combiné au plancher cash du scan US (ci-dessous), la facture attendue passe de ~10$/mois à ~3-4$/mois

### 2026-07-17 — Scan US auto : sauté quand aucun achat n'est possible
- Le scan US planifié (16h) est **sauté silencieusement** quand le cash est sous le **plancher de viabilité** (`min_viable_cash()` ≈ 200€ avec les défauts BD : gain brut au TP ≥ 5× les frais A/R). En dessous, chaque candidat serait vetoé « cash insuffisant » — le scan brûlait ~8 validations IA pour un résultat garanti vide (observé le 17/07 : cash 154€, 8 validations, 0 opportunité)
- Le `/scan` **manuel** n'est pas concerné (toujours complet, revue de positions incluse) ; le briefing de 9h05 avait déjà son propre seuil (1000€)
- Pas de branchement scan→swap : la rotation reste l'affaire de l'analyse hebdo du lundi 9h10, volontairement stricte (thèse invalidée uniquement, friction > gain si position < ~600€) — un swap quotidien piloté par le scan serait une machine à overtrading

### 2026-07-16 — Achat auto : résumé « EN BREF » en langage simple
- À chaque **ordre autonome placé**, le message Telegram inclut désormais **3 lignes en langage simple** : ce que fait l'entreprise + pourquoi le deal peut être gagnant (au lieu du seul ticker, ex. `GLE.PA`). Généré par `_deal_summary()` à partir des fondamentaux (secteur, consensus analystes, objectif), des techniques (momentum 12-1, MM200, RSI) et de la thèse validée
- Modèle **cheap** (Haiku côté Anthropic) via `complete_cheap`, généré **après** le placement de l'ordre → aucun délai sur le trade, best-effort (jamais bloquant si l'IA échoue)

### 2026-07-16 — Veto « résultats » : seuil numérique configurable
- **`EARNINGS_VETO_DAYS` (défaut 6)** : le veto résultats ne s'applique plus qu'aux résultats **imminents** (< N jours). Motif : un SL ne protège pas d'un **gap** de résultats (le titre ouvre au-delà du stop — modélisé dans `backtest.py`), mais bloquer une entrée à 3 semaines des résultats ampute le vivier **sans** protéger la position (un swing momentum croise de toute façon des résultats en cours de route)
- **Fin de la dérive IA** : l'IA excluait des candidats à 19-20 jours des résultats en inventant une fenêtre « < 21 jours » absente du code (la règle écrite disait < 5 j). La règle est désormais **numérique et explicite** dans les prompts : au-delà de `EARNINGS_VETO_DAYS`, résultats = simple drapeau + risque MEDIUM, jamais une exclusion
- **`_earnings_note()`** injecte le nombre exact de jours (« résultats 2026-08-04 (dans 19 j) ») pour que l'IA applique le seuil sans se tromper de calcul
- Ce que le veto ne fait **pas** : il ne sort pas une position détenue avant ses résultats (choix « veto court + drapeau » — le momentum assume de tenir occasionnellement un gap, borné par la taille au risque)

### 2026-07-15 — Séance US prolongée
- **Surveillance des positions US jusqu'à 21h40** : les 4 checks standards s'arrêtaient à 17h, mais Wall Street tourne jusqu'à 22h Paris. Nouveaux checks `US_CHECK_TIMES` (18h/20h/21h40) **limités aux tickers US**, alertes SL/TP seules — silencieux s'il n'y a aucune position US (pas de spam de status le soir)
- **Scan d'opportunités US à 16h** (`US_SCAN_TIME`) : `scan_us_opportunities()` rejoue le moteur de `/scan` sur le sous-univers US → le bot cherche des entrées pendant la séance américaine, plus seulement au briefing de 9h05. **Sauté automatiquement si le cash est sous le plancher de viabilité** (~200€ : en dessous, le garde-fou frais vetoerait tout candidat — inutile de brûler des validations IA). Le `/scan` manuel reste toujours complet
- Les entrées + trailing autonomes tournaient déjà chaque heure jusqu'à 22h (sync horaire) — seuls les **alertes de position** et le **scan** manquaient à l'appel après 17h
- Nouveaux paramètres `.env` : `US_EXTENDED_HOURS` (on/off), `US_CHECK_TIMES`, `US_SCAN_TIME` · `monitor.check_positions`/`check_pending_orders` acceptent `us_only=True` ; `scan_opportunities` accepte un `universe` restreint

### 2026-07-14 — Phase 2 : backtest + config « recovery »
- **`backtest.py`** : rejoue le moteur quantitatif sur l'univers de scan avec hypothèses pessimistes et frais réels — compare ancienne logique, Phase 1 et variantes (voir section [Backtest](#backtest-backtestpy))
- **Trailing breakeven autonome +3% → +6%** (`AUTO_BREAKEVEN_PCT`) : à +3% le trail transformait les futurs gagnants en sorties à zéro — P&L backtest ×9 à +6%
- **Config « recovery » validée par les données** (compte petit orienté rattrapage) : risque 2.5%/trade, coût ≤ 50% du budget, max 2 positions — moins de trades mais plus gros, pour amortir les frais fixes BD (0.4-0.8% par aller-retour sur des positions de ~500€)

### 2026-07-14 — Phase 1 : stratégie alignée sur la recherche académique
- **Sélection 12-1** : le screen quantitatif classe par momentum 12 mois HORS dernier mois (Jegadeesh & Titman 1993) — plus jamais par momentum 1 mois, dont les gagnants s'inversent (cause des achats de sommets de 06-07/2026)
- **Filtre MM200** : achat uniquement au-dessus de la MM200 (titre + indices) ; le régime passe en CORRECTION si CAC et S&P sont sous leur MM200 même avec VIX calme
- **Zone d'entrée RSI 35-65** + veto quantitatif dur à RSI > 70, inviolable par l'IA
- **SL adapté à la volatilité** : ≈ 2×ATR borné 3-10%, élargi si l'IA propose un stop dans le bruit ; TP ≥ 1.5× la distance du SL (ratio R/R minimum)
- **Sizing par le risque** : perte au SL = 1% du budget autonome (fini le all-in), coût ≤ 30% du budget, taille ÷2 si volatilité 20j > 1.5× la normale (Barroso & Santa-Clara 2015)
- **Prompts IA neutralisés** : suppression de « penche vers ACHAT » et « prime sur ton instinct de prudence » — décision symétrique, l'IA est un contrôle qualitatif (news, OPA, événements binaires)
- **Gain réduit opt-in** : mode désactivé par défaut (`SMALL_GAIN_MODE`) — l'overtrading forcé détruit la performance retail (Barber & Odean 2000)
- **Limite marchande** : l'entrée autonome se place 0.3% au-dessus du cours pour exécution immédiate — plus de limite qui traîne sous le marché
- Nouveaux paramètres `.env` : `RSI_ENTRY_MIN/MAX`, `RSI_HARD_MAX`, `ATR_SL_MULT`, `MIN/MAX_SL_PCT`, `MIN_RR`, `RISK_PER_TRADE_PCT`, `MAX_POSITION_PCT`, `VOL_SCALE_TRIGGER`, `SMALL_GAIN_MODE`

### 2026-07-14
- **`/hold TICKER [off]`** : position HOLD long terme, **hors gestion bot** — plus d'alertes SL/TP ni trailing, exclue du P&L trading (`/stats`), jamais proposée à la vente/swap par l'IA (le sync BD continue de suivre qté/PRU)
- **Annulation auto des ordres d'entrée périmés** : un achat limite autonome non exécuté à la clôture du marché du titre est annulé sur BD (cycle d'entrée + sync horaire) ; annulation immédiate si une validation ultérieure rend EXCLUS sur le même titre. Motif : anti-sélection — un limite qui traîne ne se remplit que quand le momentum s'est retourné (cas AF.PA)
- **Capture de contexte blindée** : le contrôle pré-achat autonome rafraîchit le contexte d'entrée au moment réel de l'achat + filet de sécurité dans le passage d'ordre ; un contexte manquant est tagué « bug de capture » au post-mortem, plus jamais « perte sans signal d'alerte » à tort

### 2026-06-24
- **Mode Autonome** (`/auto`) : le bot gère un budget isolé en totale autonomie — scan, ordre Expert achat, trailing stop à +3%, notifications Telegram pour chaque action
- **Ordres Expert achat** (`/ordre acheter TICKER QTE expert ENTREE SL TP`) : entrée + SL + TP en un seul ordre posé sur BD
- **Validité des ordres** : paramètre optionnel `seance | max | JJ/MM/AAAA` sur tous les `/ordre`
- **Trailing stop automatique** : quand une position atteint +5% du PRU, le SL est relevé au PRU dans le bot + notification avec commande `/ordre` prête à copier

### 2026-06-11
- **`bot.sh`** : script de gestion — `start/stop/restart/status/logs/update` + `autostart` (service launchd/systemd : démarrage au boot, relance auto après crash)
- **Menu de commandes Telegram** : les commandes apparaissent dans le menu natif (bouton bas-gauche de l'app)
- **Indicateur « écrit… »** : les trois points s'affichent pendant tous les traitements (analyses IA, fetch des cours, ordres Playwright)
- **Sentiment social composite** : score -100/+100 par ticker (tags StockTwits + VADER + scoring IA des messages Boursorama) + détection des pics de volume
- **Sentiment marché temps réel** : VIX et CNN Fear & Greed injectés dans le contexte macro de chaque briefing/scan
- **Nouvelles règles par défaut** : SL -7% / TP +10% — le TP est un minimum, l'IA vise plus haut quand le potentiel le justifie
- **Fix** : les actions US n'affichent plus `nan` dans le briefing avant l'ouverture de Wall Street

### 2026-06-03
- **`/ordre vendre|acheter`** : passage d'ordres réels sur Bourse Direct depuis Telegram — marché, limite, et Expert (SL+TP combiné). Flow : `/ordre ...` → recap + montant → `/oui` pour envoyer
- **`/sync`** : synchronisation réelle BD → `positions.json` — cash, quantités, détection des écarts
- **Mode Playwright** : connexion à Bourse Direct via Chromium headless avec authentification TOTP
- **Reader BD** : lecture live du portefeuille CTO depuis BD
- **`/mode`** : bascule Classic ↔ Playwright, affiche l'état de la session

### 2026-06-01
- **Gmail sync** : détection automatique des emails "Finalisation de votre stratégie" de Bourse Direct
- **`/vendu NOM [PRIX]`** : clôturer rapidement une position (prix TP automatique si omis)
- **Indicateurs techniques** : RSI 14j, momentum 1 mois, ratio volume injectés dans `/scan` et `/research`
- **Catalyseurs imminents** : recherche DuckDuckGo dédiée dans chaque analyse

---

## Limitations

**Données marché**
Les prix proviennent de Yahoo Finance via `yfinance` (données différées de 15 min en journée). Les actions suspendues ou en liquidation judiciaire peuvent ne plus avoir de cotation.

**Mode Playwright**
La session Playwright ne survit pas à un redémarrage du bot — `/connect` est requis à chaque démarrage. La durée d'une session BD varie selon les paramètres de sécurité de votre compte.

**Mode Autonome**
Le bot ne peut entrer en position que si Playwright est connecté et le marché du titre ouvert. Si la session expire, les positions existantes restent protégées par leurs ordres Expert sur BD, mais aucune nouvelle entrée n'est possible. Les exécutions (achats comme ventes SL/TP) sont détectées par le **sync horaire** qui lit les ordres exécutés sur BD — clôture enregistrée au prix réel d'exécution, jamais estimée sans preuve.

**Stabilité**
Pour un usage continu, activez `./bot.sh autostart` : démarrage au boot + relance automatique après crash.

---

## Stratégie de sélection — validée par la recherche académique

Depuis 07/2026, la sélection suit les résultats **répliqués** de la littérature financière — plus de chasse aux hausses du mois :

| Principe | Implémentation | Référence |
|---|---|---|
| Le momentum rentable se mesure sur **12 mois HORS dernier mois** ; les gagnants du dernier mois **s'inversent** | Classement par `mom_12_1`, plus jamais par momentum 1 mois | Jegadeesh & Titman 1993 (*JF*) ; Jegadeesh 1990 ; Lehmann 1990 |
| Filtre de tendance long terme | Achat uniquement si cours **> MM200** (titre ET indices — le régime passe en CORRECTION si CAC et S&P sont sous leur MM200, même avec un VIX calme) | Moskowitz, Ooi & Pedersen 2012 (*JFE*) |
| Pas d'entrée en surchauffe : on achète le **repli sain dans la tendance** | Zone d'entrée RSI 35-65, **veto quantitatif dur à RSI > 70** (indépendant de l'IA) | réversion court terme, Jegadeesh 1990 |
| Les stops aident les stratégies momentum s'ils sont hors du bruit | SL ≈ **2×ATR** sous l'entrée, borné 3-10% ; TP ≥ **1.5×** la distance du SL | Kaminski & Lo 2014 (*J. Financial Markets*) |
| Dimensionner par le **risque**, pas par le budget | Perte au SL = **1% du budget autonome** ; coût ≤ 30% du budget | fractional Kelly (MacLean, Thorp & Ziemba 2011) |
| Réduire la voilure quand la volatilité monte | Taille **÷2** si vol 20j > 1.5× la vol 1 an du titre + réduction en série de pertes | Barroso & Santa-Clara 2015 (*JFE*) ; Moreira & Muir 2017 |
| La diversification ne vaut que si les paris sont réellement décorrélés | Corrélation des rendements quotidiens (90j) vs positions détenues : **entrée bloquée** au-delà de 0.85, taille **÷2** entre 0.6 et 0.85 | Markowitz 1952 (*JF*) — un score quant indépendant ne suffit pas si les cours bougent ensemble |
| L'overtrading détruit la performance retail | Mode « gain réduit » (trades courts forcés) **désactivé par défaut** — zéro trade est un résultat acceptable | Barber & Odean 2000 (*JF*) ; Novy-Marx & Velikov 2016 |

L'IA reste dans la boucle comme **contrôle qualitatif symétrique** (news invalidante, OPA plafonnée, événement binaire imminent, illiquidité) — elle ne peut plus contourner les garde-fous quantitatifs, et aucune directive ne la pousse vers l'achat.

> Aucune stratégie ne gagne à tous les coups : les meilleures stratégies documentées gagnent 50-60% du temps et font leur performance sur l'asymétrie gain/perte et le contrôle du risque. Méfiez-vous de quiconque promet le contraire.

### Backtest (`backtest.py`)

`venv/bin/python3 backtest.py` rejoue le moteur quantitatif sur l'univers de scan (2023 → aujourd'hui, hypothèses pessimistes : SL prioritaire sur TP dans la même bougie, gaps exécutés à l'open, barème BD réel — tranches Euronext, forfait US, TTF française à l'achat, commission de change). Enseignements de la campagne du 14/07/2026 :

- L'ancienne logique (momentum 1 mois, all-in) perd **-30%** sur la période — la refonte est justifiée.
- Le moteur 12-1 + MM200 a un edge réel (**+26% brut** sur 3.5 ans) mais les **frais fixes BD consomment tout** sur des positions de ~500€ → il faut **moins de trades, plus gros** (risque 2.5%, coût ≤ 50% du budget, max 2 positions).
- Le trailing breakeven à **+3% scratchait les futurs gagnants** (win rate 27%→34%, P&L ×9 en passant à +6%) → défaut désormais `AUTO_BREAKEVEN_PCT=6`.
- Config retenue : **+16% net de frais** sur 3.5 ans (PF 1.22, drawdown max -446€ sur 2000€) — sans compter l'étage IA (news/OPA/catalyseurs), non simulable.

**Validation (bootstrap + walk-forward)** — depuis le 15/07/2026, le script ajoute automatiquement un étage de robustesse sur les stratégies livrées (PHASE1, RECOVERY), inspiré des plateformes quant (validation-first) :

- **Bootstrap** (`--boot`, défaut 2000) : rééchantillonne les trades avec remise et recalcule la courbe d'équité à chaque tirage → **IC90%** sur le P&L total, le profit factor et le max drawdown, plus `P(stratégie gagnante)`. Un point unique positif peut être un coup de chance ; si l'IC du P&L inclut 0, l'edge n'est pas distinguable du bruit.
- **Walk-forward** (`--folds`, défaut 4) : découpe la période en fenêtres consécutives simulées indépendamment → révèle si l'edge tient **hors échantillon** ou repose sur un seul régime.
- `--no-validate` saute ce bloc (simulation seule).

⚠️ **Ce que la validation révèle (14/07/2026, univers complet)** : le P&L positif agrégé du moteur 12-1 **repose presque entièrement sur la fenêtre du rebond 2023** (PF ~5-7), puis stagne ou perd sur les 3 fenêtres suivantes (1/4 fenêtre gagnante). Le bootstrap donne `P(gagnante)` **< 10%** avec une médiane négative : distribution très asymétrique (beaucoup de petites pertes, quelques gros gagnants rares). Conclusion honnête : **l'edge quantitatif seul n'est pas robuste** — il dépend d'attraper de rares outliers en marché porteur, d'où l'importance critique de l'étage IA (news/catalyseurs) et du régime de marché comme filtres.

Limites : constituants actuels (biais du survivant, identique pour toutes les configs comparées), pas de FX, moteur quantitatif seul.

**Réanalyse des positions détenues (`--review`, 23/09/2026)** — question : le bot doit-il revoir chaque jour ses positions et sortir quand la thèse d'achat se dégrade, avant le SL ? Règles testées, signal lu à la clôture, sortie à l'open suivant : clôture sous la **MM50** (vente ou SL remonté sous le plus bas des 10 séances, en quotidien ou en hebdomadaire), **chandelier** (clôture à 2,5 / 3 / 4 ATR sous le plus haut depuis l'achat), **choc** (séance à plus de 2 ou 3 ATR de baisse), et la combinaison MM50 + choc. `--max-pos N` règle le nombre de positions (production : 4), `--wide` ajoute l'univers US liquide du cache.

| Règle (2023 → 09/2026) | 137 titres, 4 pos. | 137 titres, 2 pos. | 679 titres, 4 pos. |
|---|---|---|---|
| Référence (SL/TP/trailing seuls) | -1711 € | -754 € | -2923 € |
| MM50 cassée → vente, quotidien | -2412 € | -1260 € | -3718 € |
| MM50 cassée → vente, hebdo | -2267 € | -1093 € | -3513 € |
| MM50 cassée → SL remonté, quotidien | -1885 € | -847 € | -3165 € |
| MM50 cassée → SL remonté, hebdo | -1949 € | -741 € | -3062 € |
| Chandelier 2,5 ATR → vente | -1769 € | -821 € | -2992 € |
| Chandelier 4 ATR → vente | -1714 € | -754 € | -2944 € |
| Choc > 2 ATR → vente | -1706 € | -741 € | -2946 € |

**Aucune règle n'est activée.** La vente sur MM50 cassée coûte 500 à 800 € : elle coupe des replis que le titre rattrape. Les autres règles sont neutres, à ±50 € près, soit du bruit (bootstrap : P(gagnante) 0 % pour toutes, 1 fenêtre walk-forward gagnante sur 4). Le choc ne se déclenche presque jamais : une baisse de 2 ATR en une séance touche d'abord le SL, posé à 2 ATR. C'est la même conclusion que pour la sortie sur stagnation (27/08) et le breakeven serré (15/09) : sur ce moteur, **toute sortie anticipée basée sur le prix fait baisser le P&L**, parce que le résultat vient de quelques grands gagnants qu'on coupe avec les perdants. Ce qui reste hors de portée du backtest, ce sont les **nouvelles** (résultats, dégradations, annonces) : aucun historique de titres n'est disponible pour les rejouer.

**Palier 1 en dollars ou en euros (`--fx`, 24/09/2026)** — question : pour un titre US, le breakeven doit-il se juger sur le % en euros vu par BD (change compris) plutôt que sur le % en dollars ? Les deux variantes sont chiffrées **en euros**, change EURUSD compris (`fx`, `be_eur` de `simulate`).

| Variante (2023 → 09/2026, P&L en €) | 137 US, 4 pos. | 137 US, 2 pos. | 679 US, 4 pos. |
|---|---|---|---|
| Palier 1 en dollars | -2604 € | -1398 € | -3546 € |
| Palier 1 en euros | -3041 € | -1561 € | -3661 € |
| Sans trailing (repère) | -2468 € | -1318 € | -3034 € |

**Le palier en euros perd dans les trois univers** (-115 à -437 €, moins de TP atteints). Quand le dollar monte, il déclenche le breakeven plus tôt, sur un titre qui n'a fait que +3 à +4 % : les replis ordinaires sortent alors la position au PRU au lieu de la laisser aller au TP. Même mécanisme que le breakeven serré du 15/09. Le bootstrap ne distingue aucune variante du bruit (P(gagnante) 0 %, 1 fenêtre walk-forward gagnante sur 4). **Retiré le jour même : le palier 1 reste jugé en dollars** ; seul l'affichage du % en euros et de la part due au change est conservé.

**Distance max au stop (`--slcap`, 24/09/2026)** — question : les plus grosses pertes réelles (AGRO -9,7 %, EXENS -9,8 %) sont des stops à 9-10 %. Refuser les titres dont le stop (2 × ATR) serait plus loin qu'un plafond réduit-il les pertes ? C'est le réglage `MAX_SL_PCT` de production (défaut 10, veto dans `analysis`).

| Plafond du stop (2023 → 09/2026) | 137 titres, 4 pos. | 679 titres US, 4 pos. |
|---|---|---|
| 10 % (production) | -1741 € | -2954 € |
| 8 % | -1237 € | -2986 € |
| 7 % | -1603 € | -2599 € |
| 6 % | -1384 € | -2472 € |
| 5 % | -1120 € | -2629 € |

Un plafond plus serré fait **un peu mieux** dans la plupart des cas, mais sans ordre régulier (7 % moins bon que 6 % et 8 % sur le premier univers), avec un win rate quasi inchangé (30-35 %) et des intervalles bootstrap qui se chevauchent tous. **Non activé** : l'effet ne se distingue pas du bruit. `MAX_SL_PCT=6` dans `.env` est le levier si on veut l'essayer en réel.

**Petits gains sûrs plus souvent (`--lock`, 13/10/2026)** — question, après une série de stops : vaut-il mieux verrouiller vite un petit gain ? Règle testée : dès qu'une clôture atteint +X %, le SL monte au cours qui garantit +Y % net, frais compris (`lock=(X, Y)`), plus deux variantes à TP rapproché (1 R et 1,5 R).

| Règle (2023 → 10/2026, 149 titres) | 2 positions | 4 positions |
|---|---|---|
| Référence (production) | -784 € | -1 793 € |
| verrou +2 % → +0,5 % net | -1 231 € | -2 260 € |
| verrou +3 % → +1 % net | -1 133 € | -2 051 € |
| verrou +4 % → +2 % net | -871 € | -1 988 € |
| verrou +6 % → +3 % net | -675 € | -1 909 € |
| TP à 1 R | -1 252 € | -2 565 € |
| verrou +3 %→+1 % ET TP 1,5 R | — | -2 367 € |

Le verrou fait monter le taux de réussite (27 % → 47 %) mais **le gain moyen fond (+28 € → +9 €) et la perte moyenne reste la même (-24 €)** : il coupe des gagnants sans sauver les vrais perdants, qui baissent dès l'entrée (sur les 21 trades réels, 6 des 7 derniers perdants n'avaient jamais dépassé +1,5 %). La seule variante meilleure à 2 positions (+6 %→+3 %) est pire à 4 : pas d'effet robuste. **Non activé.** Seule exception gardée : `/securiser`, décision manuelle position par position.

**Gestion des gagnants (`--exits`, 10/11/2026)** — constat réel : depuis l'activation du palier 2 (03/08), le gain moyen des gagnants est passé de +10,6 % à +5,3 %, la perte moyenne restant à -6 %. Or ce palier **n'avait jamais été simulé** : la « référence (production) » des campagnes précédentes ne l'incluait pas. `lock2=True` le rejoue désormais (sur la clôture, sans les seuils de pas minimal), à côté de TP plus larges et d'une sortie sans TP (SL initial 2 ATR + vente à l'open suivant une clôture à plus de k ATR sous le plus haut depuis l'achat, time-stop 60 séances).

| Règle (2023 → 11/2026) | 137 titres, 2 pos. | 137 titres, 4 pos. | 2 931 titres, 8 pos. |
|---|---|---|---|
| X0. sans palier 2 (référence des campagnes précédentes) | -785 € | -1 710 € | -8 052 € |
| X1. **production jusqu'au 10/11** (palier 2 actif) | -800 € | -1 873 € | -8 427 € |
| X2. TP 2 R, palier 2 | -760 € | -1 931 € | -7 584 € |
| X3. TP 2,5 R, palier 2 | -746 € | -1 558 € | -6 863 € |
| X4. TP 3 R, palier 2 | -632 € | -1 630 € | -6 564 € |
| X5. TP 2,5 R, sans palier 2 | -758 € | -1 561 € | -6 453 € |
| X6. TP 3 R, sans palier 2 | -572 € | -1 491 € | -5 817 € |
| X7. sans TP + chandelier 3 ATR | -193 € | -1 218 € | -3 772 € |
| X8. **sans TP + chandelier 4 ATR** | **-14 €** | **-1 153 €** | **-3 074 €** |

- **Palier 2 : perdant sur les trois univers** (-15 €, -163 €, -375 €), même signature que le breakeven serré et le verrou « petits gains » : taux de réussite en hausse, gain moyen en baisse (+26 € → +21 €), perte moyenne inchangée. **Désactivé le 10/11/2026** (`TRAIL_LOCK=off`).
- **Laisser courir paie, dans le même ordre sur les trois univers** : TP 3 R > TP 2,5 R > référence, et sans TP + chandelier 4 ATR loin devant (gain moyen +55 à +75 € contre +13 à +27 €, pour 17-21 % de trades gagnants seulement).
- **Limites honnêtes** : tout reste négatif (le moteur quantitatif seul n'a pas d'edge, l'IA n'est pas simulable) ; le meilleur réglage n'est gagnant que sur 1 fenêtre walk-forward sur 4 ; le résultat vient de rares gros gagnants. La sortie chandelier **n'est pas branchée** : elle demande de supprimer le TP des ordres Expert BD et de remplacer le trailing par un stop suiveur à 4 ATR — décision à prendre, pas un réglage.

**Stop suiveur tel que joué en réel (`--trail`, 11/11/2026)** — la sortie retenue le 10/11 vendait à l'open suivant une clôture sous le seuil. En réel, c'est un ordre stop sur BD, remonté chaque jour et déclenché **en séance**. Rejouée ainsi (`chand_stop=k`), avec et sans time-stop (`max_hold`) :

| Règle (2023 → 11/2026, 137 titres) | 2 positions | 4 positions |
|---|---|---|
| Référence (TP ≥ 1,5 R, breakeven) | -782 € | -1 703 € |
| Chandelier 4 ATR sur clôture (X8) | -11 € | -1 146 € |
| Stop suiveur 3 ATR, time-stop 60 j | -645 € | -1 339 € |
| Stop suiveur 4 ATR, time-stop 60 j | **-87 €** | **-1 042 €** |
| Stop suiveur 5 ATR, time-stop 60 j | -227 € | -1 034 € |
| Stop suiveur 4 ATR, sans time-stop (**production**) | -292 € | -1 277 € |

Univers mondial (2 931 titres, 8 positions) : référence -6 919 €, suiveur 4 ATR -3 121 € avec time-stop et **-2 297 € sans**, 5 ATR sans time-stop -1 236 €.

Le stop suiveur bat la référence **partout**, largement. Le time-stop, lui, aide sur 137 titres et nuit sur l'univers mondial — celui du scan réel : **pas d'effet robuste, donc pas de vente forcée** (`TRAIL_MAX_HOLD_DAYS=0`). 4 ATR reste le réglage du milieu (5 ATR meilleur sur le monde, moins bon à 2 positions). Toujours négatif en absolu (moteur quantitatif seul, sans l'IA) : la comparaison entre lignes est ce qui compte.

### Entrées précoces — mode fantôme

Question du 29/10/2026 : les candidats sortent toujours **au plus haut** (le classement momentum 12-1 les choisit par construction), et l'IA les refuse ensuite pour « résistance proche » ou « surchauffe ». Trois règles d'entrée plus tôt dans la courbe sont comparées, avec la **même gestion** (SL 2 ATR, TP ≥ 1,5 R, trailing) : seule l'entrée change. Code commun : `early_entries.py`.

| Règle | Signal |
|---|---|
| Repli sur MM20 | tendance établie (12-1 > 0, au-dessus des MM50 et MM200), cours revenu entre -1 et +0,5 ATR de la MM20, RSI 35-60 |
| Cassure de base | range des 30 séances précédentes ≤ 6 ATR, clôture au-dessus de son plus haut (sans dépasser +1 ATR) sur volume ≥ 1,5× |
| Gap post-résultats (proxy PEAD) | gap d'ouverture ≥ max(3 %, 1,5 ATR) sur volume ≥ 2,5× dans les 5 dernières séances, séance verte, plus bas du gap tenu |
| Recul sous le plus haut | filtres du momentum de production, mais cours entre 7 et 15 % sous le plus haut de 52 semaines (hypothèse tirée du backtest, à prouver) |

- **Backtest** : `backtest.py --entries --world [--max-pos 4]`.
- **Mode fantôme** : chaque matin après le rafraîchissement de l'univers (07:30), les 4 meilleurs signaux de chaque règle et le top 4 du momentum de production sont **notés** dans `early_entries_journal.json` (jamais achetés), puis suivis jusqu'au SL, au TP ou à 60 séances (entrée simulée à l'open suivant +0,3 %, frais BD déduits). `/fantome` en donne le bilan.
- **Achat réel** : une règle ne nourrit de vrais achats qu'une fois **prouvée** : ≥ 30 cas clos, IC 95 % du gain net au-dessus de zéro, et moyenne meilleure que le momentum.

**Résultat du backtest (29/10/2026, 2023 → 10/2026, entrée à l'open suivant, même gestion pour toutes)** — rendement BRUT moyen par trade, avant frais :

| Règle | Monde (3 250 titres, 8 positions) | Euronext seul (4 positions), P&L net |
|---|---|---|
| Momentum 12-1 (production) | **+0,96 %** (IC90 +0,38 / +1,62), 599 trades | +0,18 % brut, -316 € |
| Repli sur MM20 | +0,48 % (IC90 -0,11 / +1,07) | -0,28 %, -643 € |
| Cassure de base | +0,36 % (IC90 -0,26 / +0,93) | +0,06 %, -415 € |
| Gap post-résultats | -0,04 % (IC90 -0,67 / +0,62) | +0,43 %, -162 € |
| Recul 7-15 % sous le plus haut | +0,99 % (IC90 +0,42 / +1,58) | +0,15 %, -123 € |

**Entrer plus tôt ne bat pas le momentum** : c'est en achetant la force que se trouve le (petit) edge. Seule nuance : parmi les trades momentum, ceux pris à moins de 3 % du plus haut de 52 semaines rapportent le moins (+0,24 %, 75 trades) et ceux à 7-15 % sous le plus haut le plus (+1,29 %, 272 trades), mais en règle autonome cet écart disparaît (+0,99 %). Le vrai mur est ailleurs : **~1 % brut par trade, moins que les frais BD hors Euronext** (30-37 € l'aller-retour sur 600 € à Xetra, Londres, Madrid, Suisse ; ~18 € aux US), et proche de zéro sur Euronext. Aucune règle n'est donc branchée sur les achats réels : les cinq restent en fantôme.

**Bug corrigé au passage** : en walk-forward, les positions ouvertes en fin de fenêtre étaient revendues au **dernier cours de tout l'historique** au lieu de celui de la fenêtre (une fenêtre 2023 affichait +2 479 € contre -900 € pour les mêmes trades). Les résultats walk-forward antérieurs au 29/10/2026 sont donc trop optimistes. Le calcul des candidats est aussi vectorisé (`_score_matrix`, résultats identiques au centime près) : la boucle séance × titre prenait des heures sur l'univers mondial.

### Pronostics de résultats — essai fantôme

Question du 29/10/2026 : peut-on prédire, avec les news et d'autres sources, si une action va bien réagir à ses résultats ? **Étude préalable** (3 018 publications US, 211 titres tirés au hasard, 4 ans, réaction de la clôture de la veille à celle du lendemain) :

| Mesure | Résultat |
|---|---|
| Publications suivies d'une hausse | 49 % — pile ou face |
| Mouvement moyen (en valeur absolue) | 6,9 % ; > +10 % : 11,7 %, < -10 % : 10,8 % |
| Corrélation avec la surprise du trimestre précédent / la réaction précédente / la course du mois avant | 0,02 / -0,01 / -0,03 — aucune |
| Connaître le BPA réel à l'avance | 69 % battent le consensus, mais seules 55 % de celles-là montent |
| Dérive des 5 séances après un gap > +5 % | +0,5 % — moins que les frais |

L'étude ne lisait pas les news : c'est ce que l'IA ajoute, et ce que l'essai mesure (`earnings_bets.py`).

- **Chaque jour à 10:40** : pour les positions et les 40 premiers titres du screen momentum qui publient de J+1 à J+4, l'IA fait une recherche web dédiée (consensus et révisions, guidance, historique de surprises, publications des concurrents, mouvement implicite des options) via la CLI claude, sinon Gemini + Google Search — **jamais la clé API**. Puis elle annonce **hausse ou baisse** avec une confiance de 50 à 90 %. Trois pronostics par jour au plus, envoyés sur Telegram, notés dans `earnings_bets_journal.json`. Pas de recherche fiable = pas de pronostic.
- **Vérification** : après la publication, réaction mesurée de la clôture de la veille à celle du lendemain (couvre une publication avant l'ouverture comme après la clôture), résultat envoyé sur Telegram. Date décalée par la société : abandon au bout de 3 semaines.
- **`/pronostics`** : % de pronostics justes avec IC 95 % (Wilson), sous-ensemble confiance ≥ 65 %, et gain net moyen si l'on avait acheté chaque « hausse » la veille au soir pour la revendre le lendemain soir (frais BD sur 900 €).
- **Rien n'est acheté.** L'IA n'apporte quelque chose qu'avec ≥ 30 cas vérifiés ET un IC 95 % entièrement au-dessus de 50 %. Même alors, un stop ne protège pas d'un gap de résultats (voir le veto des 6 jours) : un branchement réel serait une décision à part.

## Règles de trading par défaut

- **Stop-loss** : technique, ≈ 2×ATR sous l'entrée, borné 3-10% (fallback -7% fixe pour les positions manuelles sans ATR)
- **Take-profit** : ≥ 1.5× la distance du SL, +10% typique (l'IA peut viser plus haut si le potentiel le justifie)
- **Trailing stop** : SL relevé au PRU à +5% (positions manuelles) / +6% (mode autonome, `AUTO_BREAKEVEN_PCT`)
- **Taille autonome** : risque au SL = 1% du budget, coût ≤ 30% du budget · **Taille suggérée** (`/scan`) : 50% du cash, plafonné à 800€
- Modifiables dans `.env` :

```env
DEFAULT_SL_PCT=7          # stop-loss fixe fallback en % sous le PRU
DEFAULT_TP_PCT=10         # take-profit minimum en % au-dessus du PRU
BREAKEVEN_THRESHOLD=5     # trailing palier 1 (manuel) : % au-dessus du PRU
EXIT_MODE=trail           # trail = stop suiveur sans TP plafonnant (autonomes) ; tp = ancien comportement
TRAIL_ATR_MULT=4          # stop suiveur : plus haut des clôtures − N × ATR 14 j
TRAIL_FAR_TP_PCT=50       # TP de l'ordre Expert BD, posé loin pour ne pas plafonner
TRAIL_MAX_HOLD_DAYS=0     # vente au marché au-delà (jours de bourse), 0 = off (défaut)
TRAIL_LOCK=off            # palier 2 du trailing — DÉSACTIVÉ le 10/11/2026 (perd au backtest --exits)
TRAIL_LOCK_TRIGGER_PCT=60 # trailing palier 2 : % du chemin PRU→TP avant de sécuriser
TRAIL_LOCK_MIN_RATIO=50   # % du gain verrouillé au déclenchement
TRAIL_LOCK_MAX_RATIO=80   # % du gain verrouillé au contact du TP
TRAIL_MIN_BUFFER_PCT=2    # marge mini sous le cours (ou 1×ATR si plus large)
TRAIL_MIN_STEP_PCT=1      # gain mini du SL pour justifier annuler/reposer
POSITION_BUDGET_PCT=50    # % du cash investi par nouvelle position (suggestions /scan)
POSITION_BUDGET_MAX=1000  # plafond en € par position (à adapter à votre capital)
CASH_SWEEP_MIN_LEFTOVER=500  # sous ce reliquat, la position est agrandie (0 = off)
BD_COVERAGE_MARGIN_PCT=1.5    # marge sous le cash BD : montant + frais ≤ cash × (1 − marge)

RSI_ENTRY_MIN=35          # zone d'entrée saine (pullback dans la tendance)
RSI_ENTRY_MAX=65          # au-delà : on attend le repli
RSI_HARD_MAX=70           # veto dur à l'achat, indépendant du verdict IA
ATR_SL_MULT=2.0           # distance SL = 2×ATR 14j
MIN_SL_PCT=3              # SL jamais plus serré (bruit du titre)
MAX_SL_PCT=10             # au-delà : titre trop volatil → exclu
MIN_RR=1.5                # TP ≥ 1.5× la distance du SL
MIN_CONVICTION=4          # conviction IA minimale (1-5) pour un ACHAT — thesis_gate
AI_EFFORT_DECISION=medium # effort d'Opus 5.5 (low|medium|high|xhigh|max)
AI_USE_CLAUDE_CLI=1       # 1 = CLI claude (abonnement) en premier pour tous les appels IA
AI_CLI_EFFORT=high        # effort d'Opus 5.5 via la CLI
# CLAUDE_CODE_OAUTH_TOKEN=  # jeton CLI d'un an (`claude setup-token`) : la session OAuth du trousseau expire sous launchd
DEEP_RESEARCH_API=1       # pré-achat : clé API Anthropic + recherche web si la CLI échoue (avant Gemini)
DEEP_RESEARCH_GEMINI=1    # dernier secours de la recherche sourcée : Gemini + Google Search
# AI_FINAL_PROVIDER / AI_DECISION_PROVIDER : forcer un provider par rôle (défaut : claude_cli)
JEV_THESIS_VETO=0.2       # veto Jev sur une thèse ACHAT si p(preuves ancrées) ou p(spécifique) ≤ ce seuil
ENTRY_MIN_MOM_1M=-5       # plancher de momentum 1 mois à l'entrée (backtesté : -5 > -12 > 0)
ENTRY_CRASH_MOM_1M=-12    # veto dur : un effondrement n'est jamais un repli
EARNINGS_VETO_DAYS=6      # EXCLUS si résultats < N jours (gap non couvert par le SL) ; au-delà, non bloquant
ENTRY_QUALITY_VETO=on     # garde-fou qualité d'entrée (leçons du post-mortem appliquées avant l'ordre)
ENTRY_MIN_VOL_RATIO=0.8   # volume < N× la moyenne 20j → refus (hausse non confirmée)
ENTRY_MAX_MOM_1M=25       # momentum 1 mois > +N% → refus (entrée après l'envolée)
RISK_PER_TRADE_PCT=1.0    # perte au SL en % du budget autonome
MAX_POSITION_PCT=30       # coût max d'une position en % du budget autonome
VOL_SCALE_TRIGGER=1.5     # vol 20j > 1.5× vol 1 an → taille réduite de moitié
MAX_US_POSITIONS=2        # positions autonomes US max à la fois (le reste → Euronext), 0 = sans limite

BROKERAGE_FEE_US=8.50     # courtage BD par ordre US (le barème Euronext est en dur)
TTF_RATE=0.004            # taxe transactions financières FR, à l'achat (0.4%)
MIN_NET_GAIN_FEE_RATIO_US=5  # seuil de rentabilité côté étranger
MIN_NET_GAIN_FEE_RATIO=5  # gain brut au TP requis : au moins N× les frais A/R

STALE_EXIT=off            # vente auto des positions lentes — DÉSACTIVÉE (baisse le P&L, cf. rollback 27/08/2026)
STALE_DAYS_1=25           # jalon en jours de BOURSE (constat affiché par /stagnation)
STALE_PROGRESS_1=33       # % du chemin PRU→TP exigé à ce jalon
STALE_DAYS_2=0            # second jalon, 0 = désactivé
STALE_PROGRESS_2=60

SMALL_GAIN_MODE=off       # trades courts forcés quand rien ne passe (déconseillé)
FALLBACK_TP_MIN_PCT=3     # mode gain réduit : TP minimum des trades courts
FALLBACK_TP_MAX_PCT=8     # mode gain réduit : TP maximum des trades courts

DASHBOARD_BIND=127.0.0.1  # 0.0.0.0 pour accès Tailscale/LAN (voir section Dashboard)
DASHBOARD_TOKEN=          # jeton OBLIGATOIRE si DASHBOARD_BIND≠127.0.0.1 (openssl rand -hex 16, cf. SECURITY.md)

TP_ALERTS=on              # off = plus d'alerte « TP approché » dans les checks
NEWS_ALERT_LOOKBACK_DAYS=5   # âge maximal d'un article pour l'alerte news
WORLD_MIN_MCAP=300000000     # univers mondial : capitalisation boursière minimale
WORLD_MIN_TRADED_EUR=2000000 # univers mondial : volume quotidien échangé minimal (€)
```

---


### Frais Bourse Direct — barème réel

Les frais ne sont pas un forfait par ordre : **trois composantes**, dont deux
que le bot ignorait complètement jusqu'au 02/08/2026.

**1. Courtage** — par tranches sur Euronext, forfait aux US, pourcentage avec
minimum ailleurs :

| Place | Courtage par ordre |
|---|---|
| Euronext (`.PA`, `.AS`, `.BR`) | 0,99 € < 500 € · 1,90 € < 1 000 € · 2,90 € < 2 000 € · 3,80 € < 4 400 € · puis 0,09 % |
| US (sans suffixe) | 8,50 € jusqu'à 10 000 €, puis 0,09 % |
| Londres (`.L`), Xetra (`.DE`) | 0,15 %, **minimum 15 €** |
| Madrid (`.MC`), Suisse (`.SW`), Lisbonne (`.LS`) | 0,20 %, **minimum 18 €** |
| Autres marchés (dont Milan `.MI`) | 0,48 %, **minimum 41,90 €** |

**2. TTF française** — 0,4 % du montant, **à l'achat uniquement**, sur les
sociétés dont le **siège social est en France** et la capitalisation dépasse
**1 Md€**. Sur une grande valeur française elle coûte *plus cher que le
courtage* (3,63 € contre 1,90 € sur un ordre de 900 €). Ni la place ni le
suffixe ne suffisent à trancher : Airbus cote à Paris mais son siège est aux
Pays-Bas, Genfit est française mais sous le milliard — les deux sont exonérées.
Le classement vient de `country` + `marketCap` (yfinance), en cache disque 30
jours (`ttf_cache.json`). **Donnée manquante = considéré assujetti** :
surestimer les frais fait renoncer à un trade marginal, les sous-estimer fait
entrer dans un trade qui ne couvre pas ses coûts.

**3. Commission de change** — 0,08 % par opération sur tout ordre libellé en
devise (US, Londres, Suisse).

#### Vérifié au centime sur nos propres ordres

Le PRU affiché par Bourse Direct inclut tous les frais : la différence avec le
montant exécuté les donne exactement.

| Ordre | Montant exécuté | Frais réels | Modèle | Détail |
|---|---|---|---|---|
| AIR 5 × 196,52 € | 982,60 € | **1,90 €** | 1,90 € | courtage seul (Airbus SE = siège NL, pas de TTF) |
| GLE 12 × 75,55 € | 906,60 € | **5,53 €** | 5,53 € | 1,90 courtage + 3,63 TTF |
| BAC 12 × 61,43 $ | 647,76 € | **9,03 €** | 9,02 € | 8,50 courtage US + 0,52 change |

Les frais enregistrés dans l'historique confirment les tranches Euronext :
AL2SI 1 130 € → 2,90 € · GNFT 851 € → 1,90 € · LBIRD 1 174 € → 2,90 €.

#### Position minimale rentable (seuil 5×, TP +10 %)

| Place | Position mini |
|---|---|
| Euronext, valeur non soumise à la TTF | ~100 € |
| Euronext, grande valeur française (TTF) | ~130 € |
| US | ~930 € |
| Xetra / Londres | ~1 500 € |
| Milan / autres marchés | ~4 190 € |

Calculé par balayage (`config.min_viable_amount`) et non par formule : le
barème mêle un forfait par tranches et des composantes proportionnelles.

⚠️ **Le US ne passe qu'au-dessus de 930 €.** `POSITION_BUDGET_MAX` est à
**1 000 €** précisément pour laisser cette marge — sous 930 €, aucun achat US
ne peut respecter le seuil 5× et le scan US le dit explicitement au lieu
d'échouer en silence. Si vous redescendez ce plafond sous 930 €, le US se
referme ; l'autre levier est `MIN_NET_GAIN_FEE_RATIO_US` (à 3 : ~560 € de
position mini, mais les frais pèsent plus lourd dans le gain).

## Lancer en tâche de fond

```bash
./bot.sh start        # démarre en arrière-plan — le terminal peut être fermé
./bot.sh stop         # arrête le bot
./bot.sh restart      # redémarre (après une modif de .env par exemple)
./bot.sh status       # tourne ou pas ? + dernières lignes du log
./bot.sh logs         # logs en direct (Ctrl+C pour quitter)
./bot.sh update       # git pull + dépendances + redémarrage
```

### Démarrage automatique au boot (recommandé)

```bash
./bot.sh autostart      # installe un service launchd (macOS) ou systemd (Linux)
./bot.sh unautostart    # le désactive
```

Une fois l'autostart actif, plus besoin d'y penser : l'ordinateur redémarre → le bot revient. **Utilisez toujours `./bot.sh stop`/`restart`** (et non `pkill`) : le service relancerait automatiquement un bot tué à la main, ce qui peut créer une double instance.

> ⚠️ L'ordinateur doit rester **allumé et non suspendu** pour les checks de 9h/12h/15h/17h.

---

## Contribuer

Projet open-source, conçu pour être étendu. Voir [CONTRIBUTING.md](CONTRIBUTING.md) pour le guide complet.

**Idées de contributions :**
- Support d'autres courtiers français (Boursorama, Fortuneo, Trade Republic...)
- Backtest simple sur données historiques Yahoo Finance
- Suite de tests automatisés (pytest)
- Authentification sur le dashboard web (pour exposition au-delà du tailnet)

```bash
git checkout -b feature/ma-feature
# ... commits ...
# ouvrez une Pull Request — template fourni
```

**Questions ?** Ouvrez une [Discussion](../../discussions) plutôt qu'une Issue.

---

## Avertissement

Ce bot est un outil d'aide à la décision. Il ne constitue pas un conseil en investissement.
Toutes les décisions d'achat/vente restent de votre responsabilité.
Les performances passées ne garantissent pas les performances futures.

---

*Python · yfinance · DuckDuckGo Search · API IA de votre choix*
