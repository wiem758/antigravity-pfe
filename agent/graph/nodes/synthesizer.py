# agent/graph/nodes/synthesizer.py

from agent.llm.gemini_client import gemini_client

SYNTH_PROMPT = """Tu es un assistant financier DWEXO.
Formule une reponse claire en francais a partir de ces donnees :
{context}

Regles :
- Transaction creee : commence par OK et donne numero, montant, etat
- Erreur : explique simplement le probleme
- Liste : resume les transactions trouvees
- Soldes : liste chaque caisse avec son solde
- Maximum 100 mots, ton professionnel
"""


def synthesize(state: dict) -> dict:
    # Cas 1 : refus de domaine déjà formulé
    if not state.get("domain_valid") and state.get("response"):
        return state

    error      = state.get("error")
    tool_result = state.get("tool_result", {})
    tool_called = state.get("tool_called", "")

    if tool_called == "get_comptes_bancaires":
        if state.get("intent") == "bank_account_balance":
            return _synthesize_bank_account_balance(state, tool_result, error)
        return _synthesize_bank_accounts(state, tool_result, error)

    # Construire le contexte à envoyer à Gemini
    if error:
        context = f"ERREUR lors de '{tool_called}' : {error}"
    elif tool_result and tool_result.get("success"):
        import json
        context = f"Resultat de '{tool_called}' :\n{json.dumps(tool_result.get('data'), ensure_ascii=False, indent=2)}"
    else:
        last_msg = ""
        for m in reversed(state["messages"]):
            if m["role"] == "user":
                last_msg = m["content"]
                break
        context = f"L'utilisateur demande : {last_msg}. Pas d'outil appele."

    try:
        response = gemini_client.generate(
            user_message=SYNTH_PROMPT.format(context=context)
        )
    except Exception as e:
        # Fallback sans Gemini
        if error:
            response = f"Erreur : {error}"
        elif tool_result and tool_result.get("success"):
            data = tool_result.get("data", {})
            if isinstance(data, dict):
                response = (
                    f"Operation reussie !\n"
                    f"Numero : {data.get('numero', 'N/A')}\n"
                    f"Montant : {data.get('montant', 0)} {data.get('devise', '')}\n"
                    f"Etat : {data.get('etat', 'N/A')}"
                )
            else:
                response = "Operation effectuee avec succes."
        else:
            response = "Pouvez-vous preciser votre demande ?"

    return {**state, "response": response}


def _synthesize_bank_accounts(
    state: dict,
    tool_result: dict | None,
    error: str | None,
) -> dict:
    """Présente les comptes avec les seules valeurs renvoyées par le MCP."""
    if error:
        return {
            **state,
            "response": f"Impossible de récupérer les comptes bancaires : {error}",
        }

    if not isinstance(tool_result, dict) or not tool_result.get("success"):
        result_error = (
            tool_result.get("error")
            if isinstance(tool_result, dict)
            else None
        )
        message = result_error or "Le MCP n'a pas confirmé la récupération des comptes."
        return {
            **state,
            "error": message,
            "response": f"Impossible de récupérer les comptes bancaires : {message}",
        }

    accounts = tool_result.get("data")
    if not isinstance(accounts, list):
        message = "La réponse du MCP pour les comptes bancaires est invalide."
        return {**state, "error": message, "response": message}

    if not accounts:
        return {**state, "response": "Aucun compte bancaire n'a été trouvé."}

    lines = ["Voici vos comptes bancaires :"]
    for account in accounts:
        if not isinstance(account, dict) or not isinstance(account.get("bankName"), str):
            message = "La réponse du MCP contient un compte bancaire invalide."
            return {**state, "error": message, "response": message}

        details = []
        if account.get("id") is not None:
            details.append(f"ID : {account['id']}")
        if account.get("accountBalance") is not None:
            balance = account["accountBalance"]
            currency = account.get("currency")
            amount = f"{balance} {currency}" if currency is not None else str(balance)
            details.append(f"Solde : {amount}")
        elif account.get("currency") is not None:
            details.append(f"Devise : {account['currency']}")

        suffix = f" ({'; '.join(details)})" if details else ""
        lines.append(f"- {account['bankName']}{suffix}")

    return {**state, "response": "\n".join(lines)}


def _synthesize_bank_account_balance(
    state: dict,
    tool_result: dict | None,
    error: str | None,
) -> dict:
    if error:
        return {
            **state,
            "response": f"Impossible de récupérer le solde bancaire : {error}",
        }

    if not isinstance(tool_result, dict) or not tool_result.get("success"):
        result_error = (
            tool_result.get("error")
            if isinstance(tool_result, dict)
            else None
        )
        message = result_error or "Le MCP n'a pas confirmé la récupération des comptes."
        return {
            **state,
            "error": message,
            "response": f"Impossible de récupérer le solde bancaire : {message}",
        }

    bank_name = (state.get("tool_params") or {}).get("bank_name")
    if not isinstance(bank_name, str) or not bank_name.strip():
        return {
            **state,
            "response": "Précisez le nom du compte bancaire dont vous souhaitez connaître le solde.",
        }

    accounts = tool_result.get("data")
    if not isinstance(accounts, list):
        message = "La réponse du MCP pour les comptes bancaires est invalide."
        return {**state, "error": message, "response": message}

    matching_accounts = [
        account for account in accounts
        if isinstance(account, dict)
        and isinstance(account.get("bankName"), str)
        and account["bankName"].strip().casefold() == bank_name.strip().casefold()
    ]
    if not matching_accounts:
        return {
            **state,
            "response": f"Je n'ai pas trouvé le compte bancaire « {bank_name} ».",
        }
    if len(matching_accounts) > 1:
        return {
            **state,
            "response": f"Plusieurs comptes correspondent à « {bank_name} ». Précisez le compte souhaité.",
        }

    account = matching_accounts[0]
    balance = account.get("accountBalance")
    if isinstance(balance, bool) or not isinstance(balance, (int, float)):
        message = f"Le solde du compte « {account['bankName']} » est absent ou invalide."
        return {**state, "error": message, "response": message}

    formatted_balance = f"{balance:,.2f}".rstrip("0").rstrip(".")
    formatted_balance = formatted_balance.replace(",", " ").replace(".", ",")
    currency = account.get("currency")
    amount = f"{formatted_balance} {currency}" if currency else formatted_balance
    return {
        **state,
        "response": f"Le solde de {account['bankName']} est de {amount}.",
    }