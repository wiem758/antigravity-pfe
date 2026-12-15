from typing import Any, Protocol

from mcp_server.schemas.priorite_factures_schemas import (
    DocumentContratIndexation,
    PassageContrat,
)


class DocumentStore(Protocol):
    """Interface à implémenter par un adaptateur Chroma, Qdrant ou équivalent."""

    async def indexer_document(
        self,
        contenu: str,
        metadata: dict[str, Any],
    ) -> str: ...

    async def rechercher_semantique(
        self,
        requete: str,
        filtres: dict[str, Any],
        limite: int,
    ) -> list[str]: ...

    async def recuperer_passages(
        self,
        ids: list[str],
    ) -> list[PassageContrat]: ...


class ContratRAGService:
    def __init__(self, document_store: DocumentStore | None = None):
        self.document_store = document_store

    @property
    def est_configure(self) -> bool:
        return self.document_store is not None

    def connecter(self, document_store: DocumentStore) -> None:
        self.document_store = document_store

    async def indexer_contrat(
        self,
        document: DocumentContratIndexation,
    ) -> str:
        store = self._store_requis()
        metadata = {
            **document.metadata,
            "fournisseur": document.fournisseur,
            "source": document.source,
        }
        return await store.indexer_document(
            contenu=document.contenu,
            metadata=metadata,
        )

    async def rechercher_passages(
        self,
        fournisseur: str,
        question: str,
        limite: int = 5,
    ) -> list[PassageContrat]:
        store = self._store_requis()
        ids = await store.rechercher_semantique(
            requete=question,
            filtres={"fournisseur": fournisseur},
            limite=limite,
        )
        if not ids:
            return []

        passages = await store.recuperer_passages(ids)
        return [
            passage
            for passage in passages
            if passage.contenu.strip()
        ]

    async def rechercher_conditions(
        self,
        fournisseur: str,
    ) -> list[PassageContrat]:
        question = (
            "Pénalités de retard, escompte pour paiement anticipé, "
            "échéance et conditions de règlement."
        )
        return await self.rechercher_passages(
            fournisseur=fournisseur,
            question=question,
        )

    def _store_requis(self) -> DocumentStore:
        if self.document_store is None:
            raise RuntimeError(
                "Aucun adaptateur DocumentStore n'est connecté au service RAG."
            )
        return self.document_store


contrat_rag_service = ContratRAGService()
