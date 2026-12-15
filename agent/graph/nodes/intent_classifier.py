# agent/graph/nodes/intent_classifier.py

import json
import re
from agent.llm.gemini_client import gemini_client

CLASSIFY_PROMPT = """Analyse cette demande financière et retourne UN JSON.

RÈGLES :
DÉBIT si : payer, régler, fournisseur, dépense, acheter
           pay, supplier, purchase, expense, buy
           خلّص، دفع، ادفع، مورد، مصروف، شري
CRÉDIT si : encaisser, recevoir, client paie, entrée
            receive, collect, customer paid, cash in
            حصّل، استقبل، عميل خلّص، دخل فلوس
TRANSFERT si : transférer, virer, de...vers, déplacer
               transfer, move, from...to
               حوّل، نقل، من صندوق لصندوق
SOLDE D'UN COMPTE BANCAIRE si : l'utilisateur demande le solde d'une banque
                                ou demande « le solde de <nom> » sans mentionner
                                une caisse.
                                Exemples : « Quel est le solde de Banque X ? »
                                « Quel est le solde de Wiem Hamed ? »
                                → bank_account_balance
LISTE DES COMPTES BANCAIRES si : l'utilisateur demande ses comptes ou banques,
                                 sans demander le solde d'un compte précis.
                                 → bank_accounts
                                 bank accounts, bank account, banks
LISTE si : liste, voir, afficher, transactions, historique
           list, show, display, history
           اعرض، شوف، معاملات
INFO si : solde, caisse, combien, balance
          balance, how much, available
          شحال عندنا، قداه، الرصيد

Retourne UNIQUEMENT ce JSON :
{{"intent":"debit|credit|transfert|bank_account_balance|bank_accounts|list|info|hors-scope","langue":"fr|ar|tn|en","montant":null,"devise":"TND|EUR|USD","entite":"nom de la banque pour bank_account_balance, sinon null"}}

Demande : "{message}"
"""

DEBIT_KW    = ["payer","régler","fournisseur","dépense","acheter","débiter","pay","supplier","purchase","buy","expense","ادفع","دفع","مورد","مصروف","خلّص","خلص","بائع"]
CREDIT_KW   = ["encaisser","recevoir","client","entrée","encaissement","receive","collect","customer","cash in","حصّل","استقبل","عميل","قبض","دخل","عميل خلّص","عميل دفع"]
TRANSFER_KW = ["transférer","virer","transfert","de caisse","vers caisse","transfer","move","حوّل","تحويل","نقل","من صندوق","حوّل فلوس"]
BANK_ACCOUNTS_KW = [
    "comptes bancaires", "compte bancaire", "comptes en banque",
    "compte en banque", "banques", "banque", "bank accounts",
    "bank account", "banks",
]
BANK_BALANCE_KW = ["solde", "balance", "account balance", "bank balance"]
LIST_KW     = ["liste","lister","voir","afficher","transactions","historique","list","show","display","اعرض","شوف","معاملات","وريني"]
INFO_KW     = ["solde","caisse","combien","disponible","balance","how much","شحال عندنا","قداه","الرصيد","كم عندنا"]


def classify_intent(state: dict) -> dict:
    last_msg = ""
    for m in reversed(state["messages"]):
        if m["role"] == "user":
            last_msg = m["content"]
            break

    intent = "hors-scope"
    langue = "fr"
    montant = None
    devise  = "TND"
    entite  = None
    msg_lower = last_msg.lower()
    has_bank_reference = any(kw in msg_lower for kw in BANK_ACCOUNTS_KW)
    asks_for_balance = any(kw in msg_lower for kw in BANK_BALANCE_KW)
    has_named_balance_target = bool(re.search(
        r"\b(?:solde|balance)\s+(?:de|du|de la|de l['’])\s+"
        r"(?!la\s+caisse\b|caisse\b|mes\s+caisses?\b)"
        r"(?:le\s+)?(?:compte\s+bancaire\s+|compte\s+)?\S",
        msg_lower,
    ))
    asks_bank_balance = asks_for_balance and (
        has_bank_reference or has_named_balance_target
    )

    # ── Appel Gemini ──────────────────────────────────────────────────
    try:
        prompt = CLASSIFY_PROMPT.format(
            message=last_msg.replace('"', "'").replace('\n', ' ')
        )
        raw = gemini_client.generate_json(prompt)
        raw = raw.strip()
        raw = re.sub(r'^```json\s*', '', raw)
        raw = re.sub(r'\s*```$', '', raw)
        raw = raw.strip()

        result  = json.loads(raw)
        intent  = result.get("intent",  "hors-scope")
        langue  = result.get("langue",  "fr")
        montant = result.get("montant", None)
        devise  = result.get("devise",  "TND")
        entite  = result.get("entite",  None)

    except Exception:
        # ── Fallback mots-clés si Gemini échoue ──────────────────────

        if asks_bank_balance:
            intent = "bank_account_balance"
        elif any(kw in msg_lower for kw in BANK_ACCOUNTS_KW):
            intent = "bank_accounts"
        elif any(kw in msg_lower for kw in DEBIT_KW):
            intent = "debit"
        elif any(kw in msg_lower for kw in CREDIT_KW):
            intent = "credit"
        elif any(kw in msg_lower for kw in TRANSFER_KW):
            intent = "transfert"
        elif any(kw in msg_lower for kw in LIST_KW):
            intent = "list"
        elif any(kw in msg_lower for kw in INFO_KW):
            intent = "info"

        # Devise
        if any(w in msg_lower for w in ["eur","euro","يورو"]):
            devise = "EUR"
        elif any(w in msg_lower for w in ["usd","dollar","دولار"]):
            devise = "USD"

        # Montant
        m_match = re.search(r"(\d+(?:[.,]\d+)?)", last_msg)
        if m_match:
            montant = float(m_match.group(1).replace(",", "."))

        # Langue
        arabic = set("ابتثجحخدذرزسشصضطظعغفقكلمنهوي")
        if any(c in last_msg for c in arabic):
            tunisian = ["شحال","خلّص","خلص","وريني","شوفلي","قداه","بقالنا","فالصندوق"]
            langue = "tn" if any(w in last_msg for w in tunisian) else "ar"
        elif re.search(r'\b[a-zA-Z]{3,}\b', last_msg):
            langue = "en"
        else:
            langue = "fr"

    # Priorité déterministe au solde d'un compte nommé, même si Gemini choisit
    # l'intention plus générale de liste des comptes.
    if asks_bank_balance:
        intent = "bank_account_balance"

    return {
        **state,
        "intent":          intent,
        "langue_detectee": langue,
        "montant_detecte": montant,
        "devise_detectee": devise,
        "entite_detectee": entite,
    }