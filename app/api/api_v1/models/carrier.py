import os

from typing import Optional, Any, Union

from pydantic import PrivateAttr
from fastapi import HTTPException
from ksuid import KsuidMs
from psycopg.rows import dict_row
from aws_lambda_powertools import (
    Metrics,
    Logger,
)  # used in commented code for debugging

from app.utils import db
from . import base

# Set up logger
logger = Logger(level=os.environ.get("LOG_LEVEL", "INFO"))
metrics = Metrics()


class BaseCarrier(base.PavoBase):
    name: Optional[str]


class NewCarrierDTO(BaseCarrier, base.DTO):
    # name is required; still no UID
    name: str


class PatchCarrierDTO(NewCarrierDTO):
    # name required; UID included as path parameter
    pass


class CarrierRequestDTO(BaseCarrier, base.DTO):
    # UID is required; name is not
    uid: str


class CarrierResponseDTO(BaseCarrier, base.DTO):
    # UID and name are required
    uid: str
    name: str


class Carrier(BaseCarrier):
    # both UID and name; neither is required
    uid: Optional[str]
    _parent: Optional[Any] = PrivateAttr()
    _new: Optional[bool] = PrivateAttr()
    _synced_with_db: Optional[bool] = PrivateAttr()

    def __init__(self, **data):
        """
        This class is internal-only.
        So there is no harm in allowing its constructor to set private attributes.
        """
        super().__init__(**data)
        for private_attribute in ["parent", "new", "synced_with_db"]:
            if private_attribute in data:
                setattr(self, f"_{private_attribute}", data[private_attribute])
        return

    def to_dto(self) -> CarrierResponseDTO:
        """Create a response DTO out of this object."""
        return CarrierResponseDTO(**self.dict())

    @classmethod
    async def from_dto(
        cls,
        obj: Union[NewCarrierDTO, PatchCarrierDTO, CarrierRequestDTO, None],
        uid: str = None,
    ):
        """
        Create a Carrier object from a request DTO.
        Does not set `_parent`.
        """
        if obj is None:
            return None

        if isinstance(obj, NewCarrierDTO):
            # add a UID
            d = {"uid": f"carr_{KsuidMs()}", **dict(obj)}
            this = cls(**d)
            this._new = True
            this._synced_with_db = False
        elif isinstance(obj, PatchCarrierDTO):
            # require and use existing UID
            assert uid is not None
            d = {"uid": uid, **dict(obj)}
            this = cls(**d)
            this._new = False
            this._synced_with_db = False
        else:
            # just part of an incoming parent object
            # check against database, update from database, and continue
            d = dict(obj)
            this = cls(**d)
            record = await this.get_record()
            if not record:
                raise HTTPException(
                    status_code=404,
                    detail=f"carrier not found: {this.json(indent=4)}",
                )
            this.update_from_record(record)
            this._new = False
            this._synced_with_db = True
        return this

    @classmethod
    async def from_uid(cls, uid: str):
        # NOTE FYI for uniformity I wanted to be able to use `new` not `_new` here
        # see __init__ on how that is accomplished
        this = cls(uid=uid, new=False)
        this_record = await this.get_record()

        if not this_record:
            raise HTTPException(
                status_code=404,
                detail=f"carrier not found: {this.json(indent=4)}",
            )

        this.update_from_record(this_record)
        this._synced_with_db = True
        return this

    @classmethod
    def from_record(cls, record: dict):
        """
        If you have a dictionary shaped like a database record,
        use this to turn it into a Carrier object.
        Does not set `_parent`, `_new`, or `_synced_with_db`;
        technically we can't know any of these from a detached record.
        """
        translations = {f"carrier_{field}": field for field in ["uid", "name"]}
        d = {translations.get(k, k): v for k, v in record.items()}
        this = cls(**d)
        this._new = None
        this._synced_with_db = None
        return this

    def update_from_record(self, record: dict):
        """
        If you have a Carrier object, and a dictionary shaped like a database record,
        use this to udpate your Carrier object with the values in the dictionary.
        Unsets `_synced_with_db`; technically we can't know this from a detached record.
        """
        translations = {f"carrier_{field}": field for field in ["uid", "name"]}
        d = {translations.get(k, k): v for k, v in record.items()}
        for k, v in d.items():
            if hasattr(self, k):
                setattr(self, k, v)
        self._synced_with_db = None
        return

    async def get_record(self) -> Optional[dict]:
        """
        Get any existing database record for this object (as a dictionary).
        If there is none returns None.
        """
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    "select * from reference.carrier where carrier_uid = %(uid)s;",
                    {"uid": self.uid},
                )
                return await cursor.fetchone()

    def to_record(self) -> dict[str, Any]:
        """Create a dictionary shaped like a database record out of this object."""
        record = super().to_record()
        for k in ["uid", "name"]:
            record[f"carrier_{k}"] = record.pop(k)
        return record

    async def save_to_db(self):
        """
        Save a new record to the database from this object.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a new carrier.
        """
        record = self.to_record()
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.insert(record.keys(), "reference", "carrier")
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(f"query: {query.as_string(cursor)}")
                await cursor.execute(query, record)
                await connection.commit()
        self._new = False
        self._synced_with_db = True
        return

    async def update_db(self):
        """
        Update the database, based on this object and its UID.
        First calls self.to_record(); you don't need to call that separately.
        Generally for when this is a patch carrier.
        """
        record = self.to_record()
        dbUtil = await db.DatabaseUtil.create()
        query = dbUtil.update(record, "carrier_uid", "reference", "carrier")
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                # view the query: logger.info(f"query: {query.as_string(cursor)}")
                await cursor.execute(query, record)
                await connection.commit()
        self._new = False
        self._synced_with_db = True
        return

    @property
    def parent(self):
        if not hasattr(self, "_parent"):
            return None
        return self._parent

    @property
    def level(self):
        return type(self.parent).__name__

    @property
    def new(self):
        if not hasattr(self, "_new"):
            return None
        return self._new

    @property
    def synced_with_db(self):
        if not hasattr(self, "_synced_with_db"):
            return None
        return self._synced_with_db
