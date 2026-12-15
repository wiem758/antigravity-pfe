import asyncio

from langgraph.graph import StateGraph, START
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_core.messages import HumanMessage, SystemMessage

from agent.graph.state import AgentState
from agent.llm.gemini import llm

from agent.tools.priorite_tools import (
    recuperer_factures,
    recuperer_historique_fournisseur,
    classer_factures,
)

# 1. Déclarer les outils disponibles
tools = [
    recuperer_factures,
    recuperer_historique_fournisseur,
    classer_factures,
]

# 2. Donner les outils à Gemini
llm_with_tools = llm.bind_tools(tools)


# 3. Nœud qui communique avec Gemini
SYSTEM_PROMPT = """Tu es l'agent DWEXO de consultation et de priorisation des factures.
Utilise les outils pour consulter les factures enregistrées et l'historique
disponible d'un fournisseur. Pour classer une facture, tu dois avoir son
facture_id ainsi que le contexte fournisseur, trésorerie, conditions et
obligations. Si une donnée manque, demande-la à l'utilisateur; ne l'invente
jamais. Passe les données connues à classer_factures sous forme d'un objet JSON
DemandeClassification valide. Tu peux lire et classer les factures, mais tu ne
peux ni modifier une facture ni effectuer un paiement."""


async def assistant_node(state: AgentState):

    messages = state.get("messages", [])

    if not messages:
        messages = [
            HumanMessage(content=state["user_message"])
        ]

    response = await llm_with_tools.ainvoke(messages)

    return {
        "messages": [response]
    }


# 4. Nœud d'exécution des outils
tool_node = ToolNode(tools)


# 5. Construire le graphe
builder = StateGraph(AgentState)

builder.add_node("assistant", assistant_node)
builder.add_node("tools", tool_node)

builder.add_edge(START, "assistant")

# Gemini décide s'il doit appeler un outil ou terminer
builder.add_conditional_edges(
    "assistant",
    tools_condition,
)

builder.add_edge("tools", "assistant")

# 6. Compiler le graphe
graph = builder.compile()


async def arun_agent(user_message: str):
    """Exécute le graphe avec ses outils asynchrones d'accès aux factures."""
    messages = [SystemMessage(content=SYSTEM_PROMPT)]
    messages.append(HumanMessage(content=user_message))

    result = await graph.ainvoke({
        "user_message": user_message,
        "messages": messages,
        "tool_results": [],
        "final_response": None,
    })

    last_message = result["messages"][-1]

    return {
        "response": last_message.content
    }


def run_agent(user_message: str):
    """Point d'entrée synchrone pour les scripts locaux."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(arun_agent(user_message))
    raise RuntimeError(
        "run_agent ne peut pas être appelé depuis une boucle asyncio active; "
        "utilisez await arun_agent(...)."
    )