from datetime import date
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class NiveauPriorite(str, Enum):
    CRITIQUE = "critique"
    ELEVEE = "elevee"
    MOYENNE = "moyenne"
    FAIBLE = "faible"


class FactureOCR(BaseModel):
    numero_facture: str = Field(min_length=1, max_length=100)
    fournisseur: str = Field(min_length=1, max_length=255)
    date_facture: date | None = None
    date_echeance: date | None = None

    montant_ht: float | None = Field(default=None, ge=0)
    montant_tva: float | None = Field(default=None, ge=0)
    montant_ttc: float = Field(gt=0)

    devise: str | None = Field(default=None, min_length=3, max_length=3)
    remise_anticipee: float | None = Field(
        default=None,
        ge=0,
        description="Montant de la remise anticipée, dans la devise de la facture.",
    )
    taux_penalite_retard: float | None = Field(
        default=None,
        ge=0,
        le=100,
        description="Taux de pénalité de retard exprimé en pourcentage.",
    )

    confiance_ocr: float | None = Field(default=None, ge=0, le=1)
    champs_a_verifier: list[str] = Field(default_factory=list)


class ProfilFournisseur(BaseModel):
    categorie: str | None = Field(default=None, min_length=1, max_length=80)
    note: str = Field(default="", max_length=2000)
    anciennete_annees: float = Field(default=0, ge=0)
    priorite_relation: Literal["prioritaire", "normale", "flexible"] | None = None
    nombre_transactions: int = Field(default=0, ge=0)


class HistoriqueFournisseur(BaseModel):
    retards_paiement_habituel: bool | None = None
    nombre_retards_paiement: int | None = Field(default=None, ge=0)
    retard_moyen_jours: float | None = Field(default=None, ge=0)
    menace_suspension: bool | None = None
    note: str = Field(default="", max_length=2000)
    emails_pertinents: list[str] = Field(default_factory=list, max_length=20)


class ContexteFinancier(BaseModel):
    devise: str = Field(default="TND", min_length=3, max_length=3)
    solde_disponible: float = Field(ge=0)
    encaissements_prevus: float = Field(ge=0)
    decaissements_prevus: float = Field(ge=0)

    creances_fournisseur: float | None = Field(
        default=None,
        ge=0,
        description="Somme que ce fournisseur nous doit; compensation à confirmer.",
    )
    dettes_fournisseur: float | None = Field(default=None, ge=0)
    compensation_autorisee: bool = False


class PreuveClause(BaseModel):
    champ: Literal[
        "penalite_retard_pct",
        "penalite_retard_montant",
        "remise_anticipee_pct",
        "remise_anticipee_montant",
        "delai_paiement_jours",
    ]
    valeur: float = Field(ge=0)
    extrait: str = Field(min_length=1, max_length=1000)
    source: str | None = Field(default=None, max_length=500)


class ExtractionConditionsContractuelles(BaseModel):
    preuves: list[PreuveClause] = Field(default_factory=list, max_length=20)


class ConditionsFacture(BaseModel):
    penalite_retard_pct: float | None = Field(default=None, ge=0, le=100)
    penalite_retard_montant: float | None = Field(default=None, ge=0)
    remise_anticipee_pct: float | None = Field(default=None, ge=0, le=100)
    remise_anticipee_montant: float | None = Field(default=None, ge=0)
    delai_paiement_jours: int | None = Field(default=None, ge=0)
    extrait_contrat: str = Field(default="", max_length=4000)
    source_contrat: str | None = Field(default=None, max_length=500)
    preuves_contrat: list[PreuveClause] = Field(
        default_factory=list,
        max_length=20,
    )


class ObligationsFacture(BaseModel):
    categorie: Literal[
        "aucune",
        "impots",
        "cotisations_sociales",
        "eau",
        "electricite",
        "autre_obligation_legale",
    ] | None = None
    risque_legal: bool = False
    risque_coupure: bool = False
    note: str = Field(default="", max_length=1000)


class ContexteFactureClassification(BaseModel):
    facture_id: int = Field(gt=0)
    fournisseur: ProfilFournisseur
    historique: HistoriqueFournisseur = Field(
        default_factory=HistoriqueFournisseur
    )
    tresorerie: ContexteFinancier
    conditions: ConditionsFacture = Field(default_factory=ConditionsFacture)
    obligations: ObligationsFacture = Field(default_factory=ObligationsFacture)


class DemandeClassification(BaseModel):
    factures: list[ContexteFactureClassification] = Field(
        min_length=1,
        max_length=100,
    )
    avec_explication_ia: bool = True


class PassageContrat(BaseModel):
    id: str
    contenu: str
    source: str | None = None
    page: int | None = None
    metadata: dict = Field(default_factory=dict)


class DocumentContratIndexation(BaseModel):
    fournisseur: str = Field(min_length=1, max_length=255)
    source: str = Field(min_length=1, max_length=500)
    contenu: str = Field(min_length=1, max_length=200000)
    metadata: dict = Field(default_factory=dict)


class RechercheContrat(BaseModel):
    fournisseur: str = Field(min_length=1, max_length=255)
    question: str = Field(min_length=3, max_length=1000)
    nombre_passages: int = Field(default=5, ge=1, le=20)


class ResultatPriorite(BaseModel):
    facture_id: int
    numero_facture: str
    fournisseur: str
    devise: str
    montant_ttc: float
    jours_avant_echeance: int | None = None
    jours_retard: int = 0

    rang: int = 0
    score_total: float = Field(ge=0, le=100)
    niveau: NiveauPriorite
    details_scores: dict[str, float]
    raisons: list[str]
    avertissements: list[str] = Field(default_factory=list)

    montant_apres_compensation: float
    montant_recommande: float
    paiement_fractionne: bool
    passages_contrat: list[PassageContrat] = Field(default_factory=list)
    preuves_contrat: list[PreuveClause] = Field(default_factory=list)
    explication: str = ""


class ReponseClassification(BaseModel):
    resultats: list[ResultatPriorite]
    nombre_factures: int
    totaux_par_devise: dict[str, float]
    total_critique: int


class DemandeAgentFactures(BaseModel):
    message: str = Field(min_length=1, max_length=4000)


class ReponseAgentFactures(BaseModel):
    response: str
