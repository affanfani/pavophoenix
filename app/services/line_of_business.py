from app.models.line_of_business import LineOfBusiness
from app.schemas.line_of_business import LobDTO
from sqlalchemy.orm import Session


class LineOfBusinessService:

    def __init__(self, db: Session):
        # Initialize the service with database session
        self.db = db

    async def list(self):
        
        lobs = self.db.query(LineOfBusiness).all()

        return [
            LobDTO(
                lob_uid=lob.line_of_business_uid,
                lob_name=lob.name,
                minimum_earned_percent=lob.minimum_earned_percent
            )
            for lob in lobs
        ]


