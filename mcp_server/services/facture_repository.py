from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    desc,
    func,
    Integer,
    JSON,
    Numeric,
    String,
    UniqueConstraint,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from mcp_server.schemas.priorite_factures_schemas import FactureOCR
from mcp_server.services.database import Base


class FactureExisteError(ValueError):
    pass


class FactureEnregistree(Base):
    __tablename__ = "factures_agent"
    __table_args__ = (
        UniqueConstraint(
            "numero_facture",
            "fournisseur",
            name="uq_facture_fournisseur_numero",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    numero_facture: Mapped[str] = mapped_column(String(100), index=True)
    fournisseur: Mapped[str] = mapped_column(String(255), index=True)
    montant_ttc: Mapped[float] = mapped_column(Numeric(14, 3))
    devise: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )
    donnees_ocr: Mapped[dict] = mapped_column(JSON)
    resultat_priorite: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
    )


class FactureRepository:
    @staticmethod
    def _resume(facture: FactureEnregistree) -> dict:
        return {
            "facture_id": facture.id,
            "numero_facture": facture.numero_facture,
            "fournisseur": facture.fournisseur,
            "montant_ttc": float(facture.montant_ttc),
            "devise": facture.devise,
            "donnees_ocr": facture.donnees_ocr,
            "resultat_priorite": facture.resultat_priorite,
            "date_creation": facture.date_creation.isoformat()
            if facture.date_creation
            else None,
        }

    async def lister_recentes(
        self,
        db: AsyncSession,
        limite: int,
    ) -> list[dict]:
        requete = (
            select(FactureEnregistree)
            .order_by(desc(FactureEnregistree.date_creation))
            .limit(limite)
        )
        factures = (await db.execute(requete)).scalars().all()
        return [self._resume(facture) for facture in factures]

    async def historique_fournisseur(
        self,
        db: AsyncSession,
        fournisseur: str,
        limite: int,
    ) -> list[dict]:
        requete = (
            select(FactureEnregistree)
            .where(
                func.lower(FactureEnregistree.fournisseur)
                == fournisseur.casefold().lower()
            )
            .order_by(desc(FactureEnregistree.date_creation))
            .limit(limite)
        )
        factures = (await db.execute(requete)).scalars().all()
        return [self._resume(facture) for facture in factures]

    async def sauvegarder(
        self,
        db: AsyncSession,
        facture: FactureOCR,
    ) -> FactureEnregistree:
        requete = select(FactureEnregistree).where(
            FactureEnregistree.numero_facture == facture.numero_facture,
            FactureEnregistree.fournisseur == facture.fournisseur,
        )
        existante = (await db.execute(requete)).scalar_one_or_none()
        if existante:
            raise FactureExisteError(
                "Cette facture existe déjà pour ce fournisseur."
            )

        nouvelle = FactureEnregistree(
            numero_facture=facture.numero_facture,
            fournisseur=facture.fournisseur,
            montant_ttc=facture.montant_ttc,
            devise=facture.devise.upper() if facture.devise else None,
            donnees_ocr=facture.model_dump(mode="json"),
        )
        db.add(nouvelle)
        await db.commit()
        await db.refresh(nouvelle)
        return nouvelle

    async def obtenir(
        self,
        db: AsyncSession,
        facture_id: int,
    ) -> FactureEnregistree | None:
        return await db.get(FactureEnregistree, facture_id)

    async def obtenir_plusieurs(
        self,
        db: AsyncSession,
        facture_ids: list[int],
    ) -> dict[int, FactureEnregistree]:
        requete = select(FactureEnregistree).where(
            FactureEnregistree.id.in_(facture_ids)
        )
        factures = (await db.execute(requete)).scalars().all()
        return {facture.id: facture for facture in factures}

    async def sauvegarder_resultats(
        self,
        db: AsyncSession,
        resultats: list[dict],
    ) -> None:
        factures = await self.obtenir_plusieurs(
            db,
            [resultat["facture_id"] for resultat in resultats],
        )
        for resultat in resultats:
            facture = factures.get(resultat["facture_id"])
            if facture is None:
                raise ValueError(
                    f"Facture {resultat['facture_id']} introuvable."
                )
            facture.resultat_priorite = resultat

        await db.commit()


facture_repository = FactureRepository()
