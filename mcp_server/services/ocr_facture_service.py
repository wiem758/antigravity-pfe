 
import os
import json
import re
from pathlib import Path

from google.genai import types
from pydantic import ValidationError

from mcp_server.schemas.priorite_factures_schemas import FactureOCR
from mcp_server.services.gemini_provider import obtenir_client_gemini


class OCRFactureService:
    def __init__(self):
        self.model = os.getenv("GEMINI_OCR_MODEL", "gemini-2.5-flash")

    async def extraire_facture(
        self,
        fichier: bytes,
        nom_fichier: str
    ) -> FactureOCR:
        if not fichier:
            raise ValueError("Le fichier de facture est vide.")

        extension = Path(nom_fichier).suffix.lower().lstrip(".")

        mime_types = {
            "pdf": "application/pdf",
            "png": "image/png",
            "jpg": "image/jpeg",
            "jpeg": "image/jpeg",
            "webp": "image/webp"
        }

        mime_type = mime_types.get(extension)

        if not mime_type:
            raise ValueError("Format de facture non supporté")

        prompt = """
        Tu es un système OCR spécialisé dans les factures fournisseurs
        tunisiennes.

        Analyse le document et extrais les informations suivantes :

        - numero_facture
        - fournisseur
        - date_facture (YYYY-MM-DD)
        - date_echeance (YYYY-MM-DD)
        - montant_ht
        - montant_tva
        - montant_ttc
        - devise (code ISO de trois lettres, null si absent)
        - remise_anticipee (montant dans la devise de la facture)
        - taux_penalite_retard (pourcentage, null si absent)

        Règles :
        1. Ne jamais inventer une valeur.
        2. Si un champ est absent, retourne null.
        3. Les montants doivent être numériques.
        4. La devise par défaut est TND uniquement si elle
           est confirmée par le document ou le contexte fourni.
        5. Ne confonds pas la date de facture avec la date
           d'échéance.
        6. Ne déduis jamais une pénalité qui n'est pas écrite.
        7. Si le document est illisible, signale les champs manquants.

        Réponds uniquement avec un JSON de cette structure :

        {
          "numero_facture": "FAC-001",
          "fournisseur": "Fournisseur A",
          "date_facture": "2026-12-01",
          "date_echeance": "2026-12-20",
          "montant_ht": 1000,
          "montant_tva": 190,
          "montant_ttc": 1190,
          "devise": "TND",
          "remise_anticipee": null,
          "taux_penalite_retard": null,
          "confiance_ocr": 0.95,
          "champs_a_verifier": []
        }

        Les valeurs de cet exemple ne doivent pas être reprises
        si elles ne figurent pas dans le document. Les champs obligatoires
        numero_facture, fournisseur et montant_ttc doivent être signalés
        comme introuvables dans champs_a_verifier si absents.
        """

        response = await obtenir_client_gemini().aio.models.generate_content(
            model=self.model,
            contents=[
                prompt,
                types.Part.from_bytes(
                    data=fichier,
                    mime_type=mime_type
                )
            ],
            config=types.GenerateContentConfig(
                temperature=0
            )
        )

        texte = response.text or ""
        if not texte.strip():
            raise ValueError("Gemini n'a retourné aucun contenu OCR.")

        texte = re.sub(
            r"```(?:json)?|```",
            "",
            texte
        ).strip()

        try:
            donnees = json.loads(texte)

            return FactureOCR.model_validate(donnees)
        except (json.JSONDecodeError, ValidationError, TypeError) as exc:
            raise ValueError(
                f"Erreur lors de l'extraction OCR : {exc}"
            ) from exc


ocr_facture_service = OCRFactureService()
