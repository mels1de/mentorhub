from pydantic import BaseModel, ConfigDict


class PlaceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    label: str
    lat: float
    lng: float
    city: str
    country: str | None
