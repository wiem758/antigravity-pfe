import json

from langchain_core.tools import tool

from mcp_server.schemas.priorite_factures_schemas import DemandeClassification
from mcp_server.services.database import AsyncSessionLocal
from mcp_server.services.facture_repository import facture_repository
from mcp_server.services.priorite_factures_service import (
    priorite_factures_service,
)


@tool
async def recuperer_factures(limite: int = 20) -> str:
    """Lit jusqu'à 50 factures OCR enregistrées, avec leurs identifiants."""
    if not 1 <= limite <= 50:
        raise ValueError("La limite doit être comprise entre 1 et 50.")

    async with AsyncSessionLocal() as db:
        factures = await facture_repository.lister_recentes(db, limite)

    return json.dumps(factures, ensure_ascii=False, default=str)


@tool
async def recuperer_historique_fournisseur(
    fournisseur: str,
    limite: int = 20,
) -> str:
    """Lit les anciennes factures enregistrées pour un fournisseur."""
    nom = fournisseur.strip()
    if not nom:
        raise ValueError("Le nom du fournisseur est obligatoire.")
    if not 1 <= limite <= 50:
        raise ValueError("La limite doit être comprise entre 1 et 50.")

    async with AsyncSessionLocal() as db:
        historique = await facture_repository.historique_fournisseur(
            db,
            fournisseur=nom,
            limite=limite,
        )

    return json.dumps(historique, ensure_ascii=False, default=str)


@tool
async def classer_factures(demande_json: str) -> str:
    """Classe les factures enregistrées avec un JSON DemandeClassification.

    Chaque facture doit contenir facture_id, fournisseur et tresorerie.
    La trésorerie doit fournir devise, solde_disponible,
    encaissements_prevus et decaissements_prevus. Les sections historique,
    conditions et obligations peuvent être ajoutées si elles sont connues.
    Ne fabrique aucune donnée manquante.
    """
    demande = DemandeClassification.model_validate_json(demande_json)
    demande = demande.model_copy(update={"avec_explication_ia": False})

    async with AsyncSessionLocal() as db:
        resultat = await priorite_factures_service.analyser_factures(
            demande=demande,
            db=db,
        )

    return resultat.model_dump_json()
