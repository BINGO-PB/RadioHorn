from pydantic import BaseModel, field_validator
from astropy.time import Time

class Observer(BaseModel): 
    """
    Representação do Observer com seus devido atributos
    """
    
    lat: float
    lon: float
    height: float
    timeFrame: Time

    @field_validator("timeFrame", mode="before") #Antes do pydantic persistir, o timeFrame é pego para validação
    @classmethod
    def _TimeRange(cls,TimeValue):
        return Time(TimeValue, format="mjd", scale="tai")

    class Config:
        arbitrary_types_allowed = True