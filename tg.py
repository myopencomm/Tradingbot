"""
Transport Telegram — envoyer, éditer, supprimer, télécharger.

Module FEUILLE : il ne connaît que l'API HTTP de Telegram et la configuration.
Il ne sait rien du trading, des commandes ni du portefeuille.

C'est ce qui casse trois cycles d'import. `ai_provider`, `playwright_session`
et le moteur autonome avaient besoin d'UNE fonction — `send` — et importaient
pour cela `telegram_bot` tout entier, c'est-à-dire l'ensemble des handlers,
qui eux-mêmes réimportaient ces modules. Les imports devaient donc être faits
à l'intérieur des fonctions pour retarder la résolution ; le graphe de
dépendances en devenait illisible.
"""
import json
import re
import threading
import time

import requests

from config import TELEGRAM_TOKEN, CHAT_ID, BASE_DIR

API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"


def _sans_token(e) -> str:
    """Message d'erreur SANS le token du bot. requests met l'URL complète dans
    ses exceptions : le token s'écrivait en clair dans tradingbot.log à chaque
    échec réseau (12/10/2026, des milliers de lignes)."""
    m = str(e)
    return m.replace(TELEGRAM_TOKEN, "***") if TELEGRAM_TOKEN else m


def _post(methode: str, quoi: str = "", **kw):
    """Appel POST à l'API, échec journalisé et non propagé.

    Un envoi Telegram qui échoue ne doit jamais interrompre une décision de
    trading en cours — mais il doit se voir dans le log.
    """
    if not TELEGRAM_TOKEN:
        return None
    try:
        return requests.post(f"{API}/{methode}", timeout=kw.pop("timeout", 10), **kw)
    except Exception as e:
        print(f"Telegram {quoi or methode} error: {_sans_token(e)}")
        return None


# ─── Mode silencieux (03/12/2026) ────────────────────────────────────────────
# Demandé par l'utilisateur : « le bot travaille seul et me dit seulement s'il
# y a des erreurs, de façon très succincte ». Tout passe par ce filtre :
#   - pendant SILENCE_FENETRE_S après un message de l'utilisateur, tout passe
#     (réponse à /status, /scan, code TOTP de /connect…) ;
#   - sinon, seules les ERREURS passent, réduites à leur première ligne (+ la
#     commande à taper s'il y en a une), et une même erreur au plus une fois
#     toutes les SILENCE_REPETITION_S ;
#   - le reste est seulement écrit au log (« [TG silencieux] »).
_SILENCE_PATH = BASE_DIR / "silence.json"
SILENCE_FENETRE_S = 20 * 60          # un /scan dure ~13 min
SILENCE_REPETITION_S = 6 * 3600
_derniere_activite = 0.0
_erreurs_envoyees: dict[str, float] = {}
_MOTS_ERREUR = ("échec", "echec", "erreur", "error", "impossible", "sans stop",
                "non envoy", "non connect", "expiré", "expire", "code totp",
                "refusé par bd", "timeout")
# Étapes normales d'une connexion, pas des erreurs.
_PAS_ERREUR = ("formulaire totp détecté", "code totp envoyé", "pronostics")


def is_silent() -> bool:
    try:
        return bool(json.loads(_SILENCE_PATH.read_text(encoding="utf-8")).get("silent"))
    except Exception:
        return False


def set_silent(on: bool) -> None:
    _SILENCE_PATH.write_text(json.dumps({"silent": bool(on)}), encoding="utf-8")


def note_user_activity() -> None:
    """L'utilisateur vient d'écrire : ses réponses doivent lui parvenir."""
    global _derniere_activite
    _derniere_activite = time.time()


def _en_conversation() -> bool:
    return time.time() - _derniere_activite < SILENCE_FENETRE_S


def silencieux() -> bool:
    """Vrai quand un message non-erreur serait tu. Les tâches qui n'existent
    QUE pour produire un message (commentaires IA, bilans, alertes) s'en
    servent pour ne pas tourner du tout — économie de tokens, pas seulement
    de notifications (03/12/2026). Une commande tapée par l'utilisateur ouvre
    la fenêtre de conversation : elle reçoit alors tout, IA comprise."""
    return is_silent() and not _en_conversation()


def est_erreur(text: str) -> bool:
    # Seul le DÉBUT du message compte : un bilan qui cite un « échec » plus
    # bas (pronostics, réanalyse) n'est pas une erreur du bot.
    tete = "\n".join(text.strip().splitlines()[:2]).lower()
    if any(m in tete for m in _PAS_ERREUR):
        return False
    if "🚨" in tete or "❌" in tete:
        return True
    return any(m in tete for m in _MOTS_ERREUR)


def resume_erreur(text: str) -> str:
    """Première ligne utile (≤ 160 car.) + la commande à taper s'il y en a."""
    lignes = [l.strip() for l in text.splitlines() if l.strip()]
    if not lignes:
        return ""
    tete = lignes[0]
    if len(tete) < 40 and len(lignes) > 1:      # titre seul (« 🔀 FALLBACK IA ACTIF »)
        tete += " — " + lignes[1]
    tete = tete[:160]
    # Une ligne qui EST une commande est reprise telle quelle ; sinon la
    # commande citée dans le texte (« /connect pour relancer »).
    cmd = next((l for l in lignes[1:] if l.startswith("/")), "")
    if not cmd:
        m = re.search(r"(?:^|\s)(/[a-z_]+(?: (?:[A-Z0-9.]+|on|off))*)",
                      "\n".join(lignes[1:]))
        cmd = m.group(1) if m and m.group(1) not in tete else ""
    return tete + (f"\n{cmd[:80]}" if cmd else "")


def _filtrer(text: str) -> str | None:
    """Texte à envoyer en mode silencieux, ou None s'il doit être tu."""
    if not is_silent() or _en_conversation():
        return text
    if not est_erreur(text):
        print(f"[TG silencieux] {text.replace(chr(10), ' ⏎ ')[:200]}")
        return None
    court = resume_erreur(text)
    cle = re.sub(r"[\d.,]+", "#", court.splitlines()[0] if court else "")[:80]
    if time.time() - _erreurs_envoyees.get(cle, 0) < SILENCE_REPETITION_S:
        print(f"[TG silencieux — déjà signalé] {court[:200]}")
        return None
    _erreurs_envoyees[cle] = time.time()
    return court


def send(text: str, chat_id: str = None) -> bool:
    text = _filtrer(text)
    if text is None:
        return True
    # Trace compacte de TOUT message sortant : indispensable pour diagnostiquer
    # a posteriori pourquoi le bot a pris (ou pas) une décision.
    print(f"[TG] {text.replace(chr(10), ' ⏎ ')[:200]}")
    r = _post("sendMessage", "send",
              json={"chat_id": chat_id or CHAT_ID, "text": text})
    return bool(r and r.status_code == 200)


def send_editable(text: str, chat_id: str = None) -> int | None:
    """Envoie un message et retourne son message_id (pour édition/suppression)."""
    if is_silent() and not _en_conversation():
        print(f"[TG silencieux] {text.replace(chr(10), ' ⏎ ')[:200]}")
        return None
    r = _post("sendMessage", "send_editable",
              json={"chat_id": chat_id or CHAT_ID, "text": text})
    if r and r.status_code == 200:
        return r.json().get("result", {}).get("message_id")
    return None


def edit_message(msg_id: int, text: str, chat_id: str = None) -> bool:
    """Édite un message existant (max 4096 chars, Telegram ignore si identique)."""
    if not msg_id:
        return False
    r = _post("editMessageText", "edit",
              json={"chat_id": chat_id or CHAT_ID, "message_id": msg_id,
                    "text": text})
    return bool(r and r.status_code == 200)


def delete_message(msg_id: int, chat_id: str = None) -> bool:
    """Supprime un message Telegram (typiquement un message de progression)."""
    if not msg_id:
        return False
    r = _post("deleteMessage", "delete",
              json={"chat_id": chat_id or CHAT_ID, "message_id": msg_id})
    return bool(r and r.status_code == 200)


def send_photo(image_bytes: bytes, caption: str = "", chat_id: str = None) -> bool:
    """Envoie une image (PNG) sur Telegram."""
    if is_silent() and not _en_conversation():
        print(f"[TG silencieux] photo : {caption[:150]}")
        return True
    r = _post("sendPhoto", "send_photo", timeout=30,
              data={"chat_id": chat_id or CHAT_ID, "caption": caption[:1024]},
              files={"photo": ("dashboard.png", image_bytes, "image/png")})
    return bool(r and r.status_code == 200)


def download_photo(photos: list) -> bytes | None:
    """Télécharge la meilleure résolution d'une photo reçue."""
    if not TELEGRAM_TOKEN:
        return None
    try:
        path = requests.get(f"{API}/getFile",
                            params={"file_id": photos[-1]["file_id"]},
                            timeout=10).json()["result"]["file_path"]
        return requests.get(
            f"https://api.telegram.org/file/bot{TELEGRAM_TOKEN}/{path}",
            timeout=20).content
    except Exception as e:
        print(f"Photo download error: {_sans_token(e)}")
        return None


def get_updates(offset: int | None, timeout: int = 30,
                allowed: tuple = ("message",)):
    """Long polling. Retourne la liste des updates, ou None si l'appel échoue.

    `None` et `[]` sont distincts : le premier dit « l'appel a raté », le second
    « rien de nouveau ». L'appelant ne doit pas avancer son offset sur un échec.
    """
    if not TELEGRAM_TOKEN:
        return None
    params = {"timeout": timeout, "allowed_updates": list(allowed)}
    if offset:
        params["offset"] = offset
    try:
        r = requests.get(f"{API}/getUpdates", params=params, timeout=timeout + 5)
        if r.status_code == 200:
            return r.json().get("result", [])
        print(f"Polling HTTP {r.status_code}")
    except Exception as e:
        print(f"Polling error: {_sans_token(e)}")
    return None


class typing:
    """Affiche « écrit… » dans Telegram tant que le bloc `with` est actif.

    Telegram efface l'indicateur après ~5 s ou dès qu'un message est envoyé :
    on le renvoie donc toutes les 4 s jusqu'à la fin du traitement.
    """

    def __init__(self, chat_id: str = None):
        self.chat_id = chat_id or CHAT_ID
        self._stop = threading.Event()

    def __enter__(self):
        if not TELEGRAM_TOKEN:
            return self

        def loop():
            while not self._stop.is_set():
                _post("sendChatAction", "typing", timeout=5,
                      json={"chat_id": self.chat_id, "action": "typing"})
                self._stop.wait(4)

        threading.Thread(target=loop, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        return False


def run_long(cid, fn, *args, **kwargs):
    """Exécute `fn` dans un thread, « écrit… » affiché jusqu'à la fin."""
    def worker():
        with typing(cid):
            fn(*args, **kwargs)
    threading.Thread(target=worker, daemon=True).start()
