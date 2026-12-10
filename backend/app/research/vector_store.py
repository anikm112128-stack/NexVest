from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Evidence as EvidenceRow
from ..models import EvidenceEmbedding
from ..models import Source as SourceRow


def upsert_evidence_vector(session: Session, evidence_id: str, vector: list[float], model: str):
    row = session.scalar(select(EvidenceEmbedding).where(EvidenceEmbedding.evidence_id == evidence_id))
    if row is None:
        session.add(EvidenceEmbedding(evidence_id=evidence_id, embedding=vector, model=model))
    else:
        row.embedding = vector
        row.model = model


def pgvector_search(session: Session, vector: list[float], limit: int = 8, investigation_id: str | None = None) -> list[dict]:
    statement = (
        select(EvidenceRow, SourceRow.label, EvidenceEmbedding.embedding.cosine_distance(vector).label("distance"))
        .join(EvidenceEmbedding, EvidenceEmbedding.evidence_id == EvidenceRow.id)
        .outerjoin(SourceRow, SourceRow.id == EvidenceRow.source_id)
        .order_by(EvidenceEmbedding.embedding.cosine_distance(vector))
        .limit(limit)
    )
    if investigation_id:
        statement = statement.where(EvidenceRow.investigation_id == investigation_id)
    return [
        {"id": evidence.id, "label": evidence.label, "type": evidence.evidence_type, "status": evidence.verification_status, "source": source or "Source unavailable", "detail": evidence.detail, "agent": evidence.agent_id, "similarity": round(1 - float(distance), 4)}
        for evidence, source, distance in session.execute(statement).all()
    ]
