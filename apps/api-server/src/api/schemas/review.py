import uuid
from datetime import datetime
from typing import Annotated

from causality.effects import SYMPTOMS
from causality.signals import SignalKind
from feedback.reviews import Assessment, OtherCause, assess
from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints, computed_field


def _not_a_symptom(cause: SignalKind | OtherCause) -> SignalKind | OtherCause:
    if cause in SYMPTOMS:
        raise ValueError(f"{cause} is a symptom. Name what caused it")
    return cause


class ReviewWrite(BaseModel):
    cause: Annotated[SignalKind | OtherCause, AfterValidator(_not_a_symptom)]
    explanation: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)
    ]
    # Leave it out if no action was carried out or nobody knows.
    action_helped: bool | None = None


class ReviewRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    incident_id: uuid.UUID
    cause: str
    explanation: str
    verdict: str | None
    suspected_cause: str | None
    action: str | None
    action_helped: bool | None
    reviewed_by: uuid.UUID
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def assessment(self) -> Assessment:
        return assess(self.suspected_cause, self.cause)
