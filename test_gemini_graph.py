from agent.graph.graph import run_agent

if __name__ == "__main__":
    question = (
        "Liste les dernières factures fournisseurs enregistrées "
        "dans la base DWEXO."
    )

    result = run_agent(question)

    print("\nRéponse de l'agent :")
    print(result["response"])