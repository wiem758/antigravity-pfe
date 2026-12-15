import asyncio
from types import SimpleNamespace

from mcp_server.schemas.priorite_factures_schemas import (
    ConditionsFacture,
    ContexteFactureClassification,
    ContexteFinancier,
    DemandeClassification,
    FactureOCR,
    PassageContrat,
    ProfilFournisseur,
)
from mcp_server.services.contrat_rag_service import ContratRAGService
from mcp_server.services.priorite_factures_service import (
    PrioriteFacturesService,
)


class FakeFactureRepository:
    def __init__(self, rows):
        self.rows = rows
        self.saved = None

    async def obtenir_plusieurs(self, db, facture_ids):
        return {
            facture_id: self.rows[facture_id]
            for facture_id in facture_ids
            if facture_id in self.rows
        }

    async def sauvegarder_resultats(self, db, resultats):
        self.saved = resultats


def stored_invoice(invoice_id, number, supplier, amount):
    facture = FactureOCR(
        numero_facture=number,
        fournisseur=supplier,
        montant_ttc=amount,
        devise="TND",
    )
    return SimpleNamespace(
        id=invoice_id,
        donnees_ocr=facture.model_dump(mode="json"),
    )


def test_batch_uses_saved_ocr_context_ranks_and_persists(monkeypatch):
    repository = FakeFactureRepository(
        {
            1: stored_invoice(1, "INV-001", "Fournisseur A", 100),
            2: stored_invoice(2, "INV-002", "Fournisseur B", 500),
        }
    )
    monkeypatch.setattr(
        "mcp_server.services.priorite_factures_service.facture_repository",
        repository,
    )
    service = PrioriteFacturesService(rag_service=ContratRAGService())
    demande = DemandeClassification(
        avec_explication_ia=False,
        factures=[
            ContexteFactureClassification(
                facture_id=1,
                fournisseur=ProfilFournisseur(categorie="bureau"),
                tresorerie=ContexteFinancier(
                    solde_disponible=10000,
                    encaissements_prevus=0,
                    decaissements_prevus=0,
                ),
                conditions=ConditionsFacture(),
            ),
            ContexteFactureClassification(
                facture_id=2,
                fournisseur=ProfilFournisseur(categorie="matiere_premiere"),
                tresorerie=ContexteFinancier(
                    solde_disponible=10000,
                    encaissements_prevus=0,
                    decaissements_prevus=0,
                ),
                conditions=ConditionsFacture(),
            ),
        ],
    )

    response = asyncio.run(
        service.analyser_factures(demande, db=object())
    )

    assert response.resultats[0].facture_id == 2
    assert response.resultats[0].rang == 1
    assert response.nombre_factures == 2
    assert repository.saved[0]["facture_id"] == 2
    assert response.totaux_par_devise == {"TND": 600}


def test_contract_clause_is_applied_only_when_its_quote_is_retrieved(monkeypatch):
    class FakeModels:
        async def generate_content(self, **kwargs):
            return SimpleNamespace(
                text=(
                    '{"preuves":[{"champ":"penalite_retard_pct",'
                    '"valeur":2,"extrait":"Pénalité de retard : 2 % par mois.",'
                    '"source":"contrat.pdf"}]}'
                )
            )

    fake_client = SimpleNamespace(
        aio=SimpleNamespace(models=FakeModels())
    )
    monkeypatch.setattr(
        "mcp_server.services.priorite_factures_service.gemini_est_configure",
        lambda: True,
    )
    monkeypatch.setattr(
        "mcp_server.services.priorite_factures_service.obtenir_client_gemini",
        lambda: fake_client,
    )
    service = PrioriteFacturesService(rag_service=ContratRAGService())
    passage = PassageContrat(
        id="clause-1",
        contenu="Pénalité de retard : 2 % par mois.",
        source="contrat.pdf",
    )

    conditions, warnings = asyncio.run(
        service._extraire_conditions_contrat(
            ConditionsFacture(),
            [passage],
            facture_id=1,
        )
    )

    assert conditions.penalite_retard_pct == 2
    assert conditions.source_contrat == "contrat.pdf"
    assert len(conditions.preuves_contrat) == 1
    assert not warnings
