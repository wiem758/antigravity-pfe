import asyncio
import json
from types import SimpleNamespace

import pytest

from agent.tools import priorite_tools


class FakeDatabaseSession:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False


def test_recuperer_factures_uses_persisted_invoice_repository(monkeypatch):
    async def lister_recentes(db, limite):
        assert limite == 5
        return [{"facture_id": 12, "numero_facture": "FAC-12"}]

    monkeypatch.setattr(
        priorite_tools,
        "AsyncSessionLocal",
        FakeDatabaseSession,
    )
    monkeypatch.setattr(
        priorite_tools.facture_repository,
        "lister_recentes",
        lister_recentes,
    )

    resultat = asyncio.run(
        priorite_tools.recuperer_factures.ainvoke({"limite": 5})
    )

    assert '"facture_id": 12' in resultat
    assert "FAC-12" in resultat


def test_recuperer_factures_rejects_unbounded_limit():
    with pytest.raises(ValueError, match="entre 1 et 50"):
        asyncio.run(
            priorite_tools.recuperer_factures.ainvoke({"limite": 1000})
        )


def test_classer_factures_validates_context_and_uses_deterministic_explanation(
    monkeypatch,
):
    received = {}

    async def analyser_factures(demande, db):
        received["demande"] = demande
        return SimpleNamespace(model_dump_json=lambda: '{"nombre_factures":1}')

    monkeypatch.setattr(
        priorite_tools,
        "AsyncSessionLocal",
        FakeDatabaseSession,
    )
    monkeypatch.setattr(
        priorite_tools.priorite_factures_service,
        "analyser_factures",
        analyser_factures,
    )

    demande = {
        "factures": [
            {
                "facture_id": 12,
                "fournisseur": {"categorie": "bureau"},
                "tresorerie": {
                    "solde_disponible": 1000,
                    "encaissements_prevus": 0,
                    "decaissements_prevus": 0,
                },
            }
        ],
        "avec_explication_ia": True,
    }
    resultat = asyncio.run(
        priorite_tools.classer_factures.ainvoke(
            {"demande_json": json.dumps(demande)}
        )
    )

    assert resultat == '{"nombre_factures":1}'
    assert received["demande"].avec_explication_ia is False
    assert received["demande"].factures[0].facture_id == 12
