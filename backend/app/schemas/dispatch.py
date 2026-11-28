from pydantic import BaseModel


class DispatchAssign(BaseModel):
    load_id: str
    driver_id: str
    truck_id: str | None = None
    trailer_id: str | None = None
