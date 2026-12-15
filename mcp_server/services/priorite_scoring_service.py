import re
import unicodedata
from datetime import date

from mcp_server.schemas.priorite_factures_schemas import (
    ConditionsFacture,
    ContexteFinancier,
    FactureOCR,
    HistoriqueFournisseur,
    NiveauPriorite,
    ObligationsFacture,
    PassageContrat,
    ProfilFournisseur,
    ResultatPriorite,
)


POIDS = {
    "urgence": 25,
    "criticite_fournisseur": 20,
    "relation": 10,
    "comportement_passe": 10,
    "interet_financier": 10,
    "obligations": 10,
    "tresorerie": 10,
    "relation_reciproque": 5,
}


def _normaliser(texte: str) -> str:
    sans_accents = unicodedata.normalize("NFKD", texte.lower())
    return "".join(
        caractere
        for caractere in sans_accents
        if not unicodedata.combining(caractere)
    )


class PrioriteScoringService:
    def classifier(
        self,
        facture_id: int,
        facture: FactureOCR,
        fournisseur: ProfilFournisseur,
        historique: HistoriqueFournisseur,
        tresorerie: ContexteFinancier,
        conditions: ConditionsFacture,
        obligations: ObligationsFacture,
        passages_contrat: list[PassageContrat] | None = None,
        date_reference: date | None = None,
    ) -> ResultatPriorite:
        aujourd_hui = date_reference or date.today()
        jours = (
            (facture.date_echeance - aujourd_hui).days
            if facture.date_echeance
            else None
        )
        retard = max(0, -jours) if jours is not None else 0

        scores = {
            "urgence": self._urgence(facture, conditions, jours),
            "criticite_fournisseur": self._criticite(fournisseur),
            "relation": self._relation(fournisseur),
            "comportement_passe": self._comportement(historique),
            "interet_financier": self._interet_financier(facture, conditions),
            "obligations": self._obligations(obligations),
            "tresorerie": self._tresorerie(
                facture,
                tresorerie,
                self._montant_net(facture, tresorerie),
            ),
            "relation_reciproque": self._relation_reciproque(
                facture,
                tresorerie,
            ),
        }
        score_total = round(
            sum(scores[critere] * POIDS[critere] / 100 for critere in POIDS),
            2,
        )

        if score_total >= 80:
            niveau = NiveauPriorite.CRITIQUE
        elif score_total >= 60:
            niveau = NiveauPriorite.ELEVEE
        elif score_total >= 40:
            niveau = NiveauPriorite.MOYENNE
        else:
            niveau = NiveauPriorite.FAIBLE

        montant_net = self._montant_net(facture, tresorerie)
        disponible = max(
            0,
            tresorerie.solde_disponible
            + tresorerie.encaissements_prevus
            - tresorerie.decaissements_prevus,
        )
        montant_recommande = min(montant_net, disponible)

        raisons = self._raisons(
            scores,
            fournisseur,
            historique,
            obligations,
            conditions,
            facture,
            retard,
            jours,
            montant_net,
            tresorerie,
        )
        avertissements = []
        if jours is None:
            avertissements.append(
                "Date d'échéance absente : le score d'urgence est neutre."
            )
        if facture.confiance_ocr is None or facture.confiance_ocr < 0.6:
            avertissements.append(
                "Confiance OCR faible ou non renseignée; vérification humaine requise."
            )
        if facture.champs_a_verifier:
            avertissements.append(
                "Des champs OCR doivent être vérifiés : "
                + ", ".join(facture.champs_a_verifier)
            )
        if fournisseur.categorie is None:
            avertissements.append(
                "Catégorie du fournisseur absente; criticité évaluée comme inconnue."
            )
        if (
            historique.retards_paiement_habituel is None
            and historique.nombre_retards_paiement is None
            and historique.retard_moyen_jours is None
            and historique.menace_suspension is None
            and not historique.note
            and not historique.emails_pertinents
        ):
            avertissements.append(
                "Historique fournisseur absent; comportement passé non confirmé."
            )
        if (
            obligations.categorie is None
            and not obligations.risque_legal
            and not obligations.risque_coupure
        ):
            avertissements.append(
                "Nature de l'obligation non renseignée."
            )
        if tresorerie.creances_fournisseur is None:
            avertissements.append(
                "Créances fournisseur non renseignées; compensation non évaluée."
            )
        if (
            facture.devise is None
            or facture.devise.upper() != tresorerie.devise.upper()
        ):
            avertissements.append(
                "La devise de la facture est inconnue ou différente de celle "
                "de la trésorerie; le montant recommandé n'est pas convertible."
            )
            montant_recommande = 0

        return ResultatPriorite(
            facture_id=facture_id,
            numero_facture=facture.numero_facture,
            fournisseur=facture.fournisseur,
            devise=facture.devise.upper() if facture.devise else "INCONNUE",
            montant_ttc=facture.montant_ttc,
            jours_avant_echeance=jours,
            jours_retard=retard,
            score_total=score_total,
            niveau=niveau,
            details_scores=scores,
            raisons=raisons,
            avertissements=avertissements,
            montant_apres_compensation=round(montant_net, 2),
            montant_recommande=round(montant_recommande, 2),
            paiement_fractionne=montant_recommande < montant_net,
            passages_contrat=passages_contrat or [],
        )

    @staticmethod
    def _urgence(
        facture: FactureOCR,
        conditions: ConditionsFacture,
        jours: int | None,
    ) -> float:
        if jours is None:
            score = 50
        elif jours < 0:
            score = min(75 + abs(jours) * 0.8, 100)
        elif jours == 0:
            score = 90
        elif jours <= 3:
            score = 80
        elif jours <= 7:
            score = 65
        elif jours <= 15:
            score = 45
        elif jours <= 30:
            score = 30
        else:
            score = 15

        penalite_pct = max(
            facture.taux_penalite_retard or 0,
            conditions.penalite_retard_pct or 0,
        )
        penalite_montant = conditions.penalite_retard_montant or 0
        if penalite_pct > 0 or penalite_montant > 0:
            score += min(penalite_pct * 2, 20)
            if penalite_montant > 0:
                score += min(
                    penalite_montant / max(facture.montant_ttc, 1) * 100,
                    20,
                )
        return round(min(score, 100), 2)

    @staticmethod
    def _criticite(fournisseur: ProfilFournisseur) -> float:
        if fournisseur.categorie is None:
            return 40
        categorie = _normaliser(fournisseur.categorie).replace(" ", "_")
        niveaux = {
            "matiere_premiere": 100,
            "production": 100,
            "energie": 100,
            "service_essentiel": 90,
            "transport": 75,
            "informatique": 60,
            "bureau": 20,
            "autre": 40,
        }
        score = niveaux.get(categorie, 40)
        note = _normaliser(fournisseur.note)
        mots_cles_strategiques = (
            "bloque la production",
            "arret de production",
            "fournisseur strategique",
            "indispensable a la production",
        )
        if any(mot in note for mot in mots_cles_strategiques):
            score = max(score, 90)
        return float(score)

    @staticmethod
    def _relation(fournisseur: ProfilFournisseur) -> float:
        note = _normaliser(fournisseur.note)
        if re.search(r"\b(tolerer|tolerance|peut attendre|flexible)\b", note):
            return 25
        if re.search(r"\b(proteger|prioritaire|partenaire strategique)\b", note):
            return 90

        if fournisseur.priorite_relation == "prioritaire":
            return 90
        if fournisseur.priorite_relation == "flexible":
            return 25
        if fournisseur.priorite_relation == "normale":
            return 50
        if fournisseur.anciennete_annees >= 8:
            score = 75
        elif fournisseur.anciennete_annees >= 5:
            score = 65
        elif fournisseur.anciennete_annees >= 2:
            score = 55
        else:
            score = 40

        if fournisseur.nombre_transactions >= 30:
            score += 10
        elif fournisseur.nombre_transactions >= 10:
            score += 5
        return float(min(score, 100))

    @staticmethod
    def _comportement(historique: HistoriqueFournisseur) -> float:
        textes = _normaliser(
            " ".join(
                [historique.note, *historique.emails_pertinents]
            )
        )
        historique_disponible = (
            historique.retards_paiement_habituel is not None
            or historique.nombre_retards_paiement is not None
            or historique.retard_moyen_jours is not None
            or historique.menace_suspension is not None
            or bool(textes)
        )
        score = 20 if historique_disponible else 40
        deja_en_retard = historique.retards_paiement_habituel is True or (
            (historique.nombre_retards_paiement or 0) > 0
        ) or bool(re.search(r"\bpaye en retard\b|\bretard de paiement\b", textes))

        menace = historique.menace_suspension is True or any(
            terme in textes
            for terme in (
                "menace de suspendre",
                "suspendre les livraisons",
                "arret des livraisons",
            )
        )

        if deja_en_retard:
            score += 25
        if (historique.nombre_retards_paiement or 0) >= 3:
            score += 15
        if (historique.retard_moyen_jours or 0) >= 30:
            score += 10
        if menace:
            score += 45
        return float(min(score, 100))

    @staticmethod
    def _interet_financier(
        facture: FactureOCR,
        conditions: ConditionsFacture,
    ) -> float:
        remise_montant = max(
            facture.remise_anticipee or 0,
            conditions.remise_anticipee_montant or 0,
        )
        remise_pct = conditions.remise_anticipee_pct or 0
        penalite_pct = max(
            facture.taux_penalite_retard or 0,
            conditions.penalite_retard_pct or 0,
        )
        penalite_montant = conditions.penalite_retard_montant or 0
        avantage = (
            remise_montant
            + facture.montant_ttc * (remise_pct + penalite_pct) / 100
            + penalite_montant
        )
        ratio = avantage / max(facture.montant_ttc, 1)
        return round(min(15 + ratio * 500, 100), 2)

    @staticmethod
    def _obligations(obligations: ObligationsFacture) -> float:
        niveaux = {
            "aucune": 0,
            "impots": 100,
            "cotisations_sociales": 100,
            "eau": 90,
            "electricite": 95,
            "autre_obligation_legale": 85,
        }
        score = niveaux.get(obligations.categorie, 30)
        if obligations.risque_legal:
            score = max(score, 95)
        if obligations.risque_coupure:
            score = max(score, 95)
        return float(score)

    @staticmethod
    def _montant_net(
        facture: FactureOCR,
        tresorerie: ContexteFinancier,
    ) -> float:
        if (
            facture.devise is None
            or facture.devise.upper() != tresorerie.devise.upper()
        ):
            return facture.montant_ttc
        if tresorerie.compensation_autorisee:
            return max(
                0,
                facture.montant_ttc
                - (tresorerie.creances_fournisseur or 0),
            )
        return facture.montant_ttc

    @staticmethod
    def _tresorerie(
        facture: FactureOCR,
        tresorerie: ContexteFinancier,
        montant_net: float,
    ) -> float:
        if (
            facture.devise is None
            or facture.devise.upper() != tresorerie.devise.upper()
        ):
            return 50
        disponible = (
            tresorerie.solde_disponible
            + tresorerie.encaissements_prevus
            - tresorerie.decaissements_prevus
        )
        if disponible <= 0 or montant_net <= 0:
            return 10

        ratio = montant_net / disponible
        if ratio <= 0.05:
            return 100
        if ratio <= 0.15:
            return 80
        if ratio <= 0.30:
            return 60
        if ratio <= 0.50:
            return 40
        if ratio <= 1:
            return 25
        return 10

    @staticmethod
    def _relation_reciproque(
        facture: FactureOCR,
        tresorerie: ContexteFinancier,
    ) -> float:
        if (
            facture.devise is None
            or facture.devise.upper() != tresorerie.devise.upper()
        ):
            return 0
        creances = tresorerie.creances_fournisseur or 0
        if creances <= 0:
            return 0
        exposition = max(
            facture.montant_ttc,
            tresorerie.dettes_fournisseur or 0,
        )
        couverture = creances / exposition
        if tresorerie.compensation_autorisee:
            return float(max(0, 40 - min(couverture, 1) * 40))
        return float(min(40 + couverture * 30, 70))

    def _raisons(
        self,
        scores: dict[str, float],
        fournisseur: ProfilFournisseur,
        historique: HistoriqueFournisseur,
        obligations: ObligationsFacture,
        conditions: ConditionsFacture,
        facture: FactureOCR,
        retard: int,
        jours: int | None,
        montant_net: float,
        tresorerie: ContexteFinancier,
    ) -> list[str]:
        raisons = []
        if retard:
            raisons.append(f"Facture échue depuis {retard} jour(s).")
        elif jours is not None and jours <= 3:
            raisons.append(
                f"Échéance proche : {jours} jour(s) restant(s)."
            )
        if scores["criticite_fournisseur"] >= 80:
            raisons.append(
                f"Fournisseur critique (catégorie : {fournisseur.categorie})."
            )
        if scores["relation"] >= 80:
            raisons.append("Relation fournisseur explicitement prioritaire.")
        if scores["comportement_passe"] >= 60:
            raisons.append(
                "Historique de retards ou risque de suspension identifié."
            )
        if (
            conditions.penalite_retard_pct
            or conditions.penalite_retard_montant
            or conditions.delai_paiement_jours is not None
            or facture.taux_penalite_retard
            or facture.remise_anticipee
        ):
            raisons.append(
                "Conditions contractuelles de paiement fournies."
            )
        if scores["interet_financier"] >= 50:
            raisons.append(
                "Un escompte ou un coût de retard rend le paiement financièrement intéressant."
            )
        if (
            obligations.categorie not in (None, "aucune")
            or obligations.risque_legal
        ):
            raisons.append(
                f"Obligation à risque : {obligations.categorie}."
            )
        if obligations.risque_coupure:
            raisons.append("Risque de coupure de service identifié.")
        if (tresorerie.creances_fournisseur or 0) > 0:
            if tresorerie.compensation_autorisee:
                raisons.append(
                    "Compensation autorisée prise en compte dans le net à payer."
                )
            else:
                raisons.append(
                    "Créance sur le fournisseur détectée; compensation à confirmer."
                )
        if montant_net > tresorerie.solde_disponible:
            raisons.append(
                "Le montant net dépasse le solde disponible; paiement fractionné à étudier."
            )
        if historique.note:
            raisons.append("Note d'historique fournisseur prise en compte.")
        return raisons or ["Aucun facteur exceptionnel n'a été identifié."]


priorite_scoring_service = PrioriteScoringService()
