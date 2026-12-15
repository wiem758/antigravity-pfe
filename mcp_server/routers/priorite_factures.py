from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Security,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from mcp_server.schemas.priorite_factures_schemas import (
    DemandeAgentFactures,
    DemandeClassification,
    DocumentContratIndexation,
    PassageContrat,
    RechercheContrat,
    ReponseAgentFactures,
    ReponseClassification,
)
from mcp_server.security import verify_api_key
from mcp_server.services.contrat_rag_service import contrat_rag_service
from mcp_server.services.database import get_db
from mcp_server.services.facture_repository import (
    FactureExisteError,
    facture_repository,
)
from mcp_server.services.ocr_facture_service import ocr_facture_service
from mcp_server.services.priorite_factures_service import (
    priorite_factures_service,
)


router = APIRouter(
    prefix="/tools/priorite-factures",
    tags=["Priorisation des factures"],
    dependencies=[Security(verify_api_key)],
)


@router.post("/agent", response_model=ReponseAgentFactures)
async def interroger_agent_factures(
    demande: DemandeAgentFactures,
):
    from agent.graph.graph import arun_agent

    return await arun_agent(demande.message)


@router.post("/ocr", status_code=status.HTTP_201_CREATED)
async def extraire_facture(
    fichier: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    contenu = await fichier.read()
    if not contenu:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le fichier est vide.",
        )

    try:
        facture = await ocr_facture_service.extraire_facture(
            fichier=contenu,
            nom_fichier=fichier.filename or "",
        )
        facture_db = await facture_repository.sauvegarder(
            db=db,
            facture=facture,
        )
    except FactureExisteError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    return {
        "message": "Facture extraite et enregistrée.",
        "facture_id": facture_db.id,
        "facture": facture,
    }


@router.post("/classer", response_model=ReponseClassification)
async def classer_factures(
    demande: DemandeClassification,
    db: AsyncSession = Depends(get_db),
):
    try:
        return await priorite_factures_service.analyser_factures(
            demande=demande,
            db=db,
        )
    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.post("/contrats/indexer", status_code=status.HTTP_201_CREATED)
async def indexer_contrat(document: DocumentContratIndexation):
    try:
        document_id = await contrat_rag_service.indexer_contrat(document)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    return {
        "message": "Contrat indexé.",
        "document_id": document_id,
    }


@router.post("/contrats/rechercher", response_model=list[PassageContrat])
async def rechercher_contrat(demande: RechercheContrat):
    try:
        return await contrat_rag_service.rechercher_passages(
            fournisseur=demande.fournisseur,
            question=demande.question,
            limite=demande.nombre_passages,
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
