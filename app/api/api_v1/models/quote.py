from typing import Optional, Any
from pydantic import PrivateAttr
from psycopg.rows import dict_row
from app.utils import db, io
from . import base, application, quote_parameters as qp


class Quote(base.PavoBase):
    uid: str
    application_uid: str
    parameters: qp.QuoteParameters
    # TODO add other fields here
    _dto: Optional[str] = PrivateAttr()

    def __init__(self, **data):
        super().__init__(**data)
        # ideally all this database stuff could be done asynchronously
        # but you can't make an `await` async call from the init method
        with db.pool.connection() as connection:
            with connection.cursor(row_factory=dict_row) as cursor:
                provider_record = cursor.execute(
                    """
                    select *
                    from reference.provider
                    where short_name = %(short_name)s
                    """,
                    {"short_name": self.parameters.provider_short_name},
                )
                if not provider_record:
                    raise ValueError(
                        f"something went wrong. no provider '{self.parameters.provider_short_name}'"
                    )
                self._dto = provider_record["dto"]
                return

    def to_provider_dto(self, app: Optional[application.InternalApplication]) -> Any:
        if not app:
            # TODO of course implement application.InternalApplication.from_uid()
            app = application.InternalApplication.from_uid(self.application_uid)
        QuoteRequest = io.get_class(f"{self.dto}.QuoteRequestDTO", parent_levels=1)
        return QuoteRequest.from_application(application, self.parameters)

    @property
    def dto(self):
        return self._dto


# # some stuff I wrote in Slack
# class Quote...
#     ...
#     @classmethod
#     def from_application(cls, obj, parameters: QuoteParameters):
#         uid = # make the UID
#         return cls(uid=uid, application_uid=obj.uid, parameters=parameters)
#
# application = # whatever, you have an application by now
# providers = # maybe read the providers from the DB, maybe whatever just have a list. again ATM you only have Stetson creds so you can just do a list of Stetson Stetson Stetson
# params_objs = [QuoteParameters(provider_short_name=provider) for provider in providers]
# application.quotes = [QuoteParameters.from_application(application, qp) for qp in params_objs]
# for quote in application.quotes:
#     request_dto = quote.to_provider_dto()
#     response_dto = request_dto.send()
#     # obvi every provider request DTO will need to implement a .send() method. with a blank stub built in to log the request and response to the data lake on the way in and out
#     # then maybe each should also implement an update_quote method so you can do something like this:
#     response_dto.update_quote(quote)
