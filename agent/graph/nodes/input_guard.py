from agent.guardrails.input_guard import InputGuard


_GUARD = InputGuard()


def validate_input(state: dict) -> dict:
    """Bloque les entrées dangereuses ou manifestement hors périmètre avant le LLM."""
    last_message = ""
    for message in reversed(state.get("messages", [])):
        if message.get("role") == "user":
            last_message = message.get("content", "")
            break

    result = _GUARD.check(last_message)
    if result["is_valid"]:
        return {**state, "input_valid": True, "input_rejection": None}

    rejection = result["rejection_message"]
    return {
        **state,
        "input_valid": False,
        "input_rejection": rejection,
        "response": rejection,
        "domain_valid": False,
    }
