from datetime import date

from mcp_server.schemas.priorite_factures_schemas import (
    ConditionsFacture,
    ContexteFinancier,
    FactureOCR,
    HistoriqueFournisseur,
    ObligationsFacture,
    ProfilFournisseur,
)
from mcp_server.services.priorite_scoring_service import (
    PrioriteScoringService,
)


def make_invoice(echeance: date | None, amount: float = 1000) -> FactureOCR:
    return FactureOCR(
        numero_facture="INV-001",
        fournisseur="Fournisseur A",
        date_echeance=echeance,
        montant_ttc=amount,
        devise="TND",
    )


def test_score_is_bounded_and_exposes_each_priority_factor():
    service = PrioriteScoringService()
    result = service.classifier(
        facture_id=1,
        facture=make_invoice(date(2026, 12, 1)),
        fournisseur=ProfilFournisseur(
            categorie="matiere_premiere",
            note="Fournisseur stratégique",
        ),
        historique=HistoriqueFournisseur(
            menace_suspension=True,
            nombre_retards_paiement=3,
        ),
        tresorerie=ContexteFinancier(
            solde_disponible=500,
            encaissements_prevus=0,
            decaissements_prevus=0,
        ),
        conditions=ConditionsFacture(penalite_retard_pct=5),
        obligations=ObligationsFacture(categorie="impots"),
        date_reference=date(2026, 12, 14),
    )

    assert 0 <= result.score_total <= 100
    assert result.details_scores["urgence"] == 95.4
    assert result.details_scores["criticite_fournisseur"] == 100
    assert result.jours_retard == 13
    assert result.niveau.value == "elevee"


def test_supplier_note_can_mark_relationship_as_flexible():
    service = PrioriteScoringService()
    result = service.classifier(
        facture_id=1,
        facture=make_invoice(date(2026, 12, 30)),
        fournisseur=ProfilFournisseur(
            note="Partenaire ancien, tolérer un léger retard",
            anciennete_annees=10,
        ),
        historique=HistoriqueFournisseur(),
        tresorerie=ContexteFinancier(
            solde_disponible=10000,
            encaissements_prevus=0,
            decaissements_prevus=0,
        ),
        conditions=ConditionsFacture(),
        obligations=ObligationsFacture(),
        date_reference=date(2026, 12, 14),
    )

    assert result.details_scores["relation"] == 25


def test_authorized_receivable_offsets_net_amount_but_never_exceeds_cash():
    service = PrioriteScoringService()
    result = service.classifier(
        facture_id=1,
        facture=make_invoice(date(2026, 12, 30), amount=100),
        fournisseur=ProfilFournisseur(),
        historique=HistoriqueFournisseur(),
        tresorerie=ContexteFinancier(
            solde_disponible=40,
            encaissements_prevus=0,
            decaissements_prevus=0,
            creances_fournisseur=60,
            compensation_autorisee=True,
        ),
        conditions=ConditionsFacture(),
        obligations=ObligationsFacture(),
        date_reference=date(2026, 12, 14),
    )

    assert result.montant_apres_compensation == 40
    assert result.montant_recommande == 40
    assert not result.paiement_fractionne


def test_missing_due_date_is_neutral_and_reported():
    service = PrioriteScoringService()
    result = service.classifier(
        facture_id=1,
        facture=make_invoice(None),
        fournisseur=ProfilFournisseur(),
        historique=HistoriqueFournisseur(),
        tresorerie=ContexteFinancier(
            solde_disponible=10000,
            encaissements_prevus=0,
            decaissements_prevus=0,
        ),
        conditions=ConditionsFacture(),
        obligations=ObligationsFacture(),
    )

    assert result.details_scores["urgence"] == 50
    assert any("échéance absente" in item for item in result.avertissements)


def test_unknown_currency_never_produces_a_payment_recommendation():
    facture = FactureOCR(
        numero_facture="INV-002",
        fournisseur="Fournisseur B",
        montant_ttc=100,
        devise=None,
    )
    result = PrioriteScoringService().classifier(
        facture_id=2,
        facture=facture,
        fournisseur=ProfilFournisseur(categorie="bureau"),
        historique=HistoriqueFournisseur(),
        tresorerie=ContexteFinancier(
            solde_disponible=1000,
            encaissements_prevus=0,
            decaissements_prevus=0,
        ),
        conditions=ConditionsFacture(),
        obligations=ObligationsFacture(categorie="aucune"),
    )

    assert result.devise == "INCONNUE"
    assert result.montant_recommande == 0
    assert any("devise" in warning for warning in result.avertissements)
