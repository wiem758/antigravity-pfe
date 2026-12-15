import asyncio

from mcp_server.schemas.priorite_factures_schemas import (
    DocumentContratIndexation,
    PassageContrat,
)
from mcp_server.services.contrat_rag_service import ContratRAGService


class FakeDocumentStore:
    def __init__(self):
        self.indexed = None
        self.query = None
        self.filters = None
        self.limit = None

    async def indexer_document(self, contenu, metadata):
        self.indexed = (contenu, metadata)
        return "chunk-1"

    async def rechercher_semantique(self, requete, filtres, limite):
        self.query = requete
        self.filters = filtres
        self.limit = limite
        return ["chunk-1"]

    async def recuperer_passages(self, ids):
        return [
            PassageContrat(
                id=ids[0],
                contenu="Pénalité de retard : 2 % par mois.",
                source="contrat.pdf",
                page=4,
            )
        ]


def test_contract_adapter_indexes_searches_and_returns_passages():
    store = FakeDocumentStore()
    rag = ContratRAGService(store)

    async def run():
        document_id = await rag.indexer_contrat(
            DocumentContratIndexation(
                fournisseur="Fournisseur A",
                source="contrat.pdf",
                contenu="Conditions de règlement...",
            )
        )
        passages = await rag.rechercher_conditions("Fournisseur A")
        return document_id, passages

    document_id, passages = asyncio.run(run())

    assert document_id == "chunk-1"
    assert store.indexed[1]["fournisseur"] == "Fournisseur A"
    assert store.filters == {"fournisseur": "Fournisseur A"}
    assert store.limit == 5
    assert passages[0].page == 4
    assert "Pénalité" in passages[0].contenu
