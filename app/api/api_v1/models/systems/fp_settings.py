import json, os, time
from typing import Optional, Literal
from datetime import datetime
from pathlib import Path  # used in commented code, for logging locally

from pydantic import Field, PrivateAttr
from lxml import etree
from zeep import helpers, AsyncClient
from psycopg.rows import dict_row
from aws_lambda_powertools import Metrics, Tracer

from app.utils import db, logging
from .. import (
    base,
    agency as agcy,
)

# Set up logger
logger = logging.Logger(level=os.environ.get("ENV", "LOCAL"))
metrics = Metrics()


# see the full schema for the settings manager here:
# http://secure.financepro.net/financepro/webservices/settingsmanager.asmx?WSDL
class LoginDTO(base.XMLBase):
    FirstName: Optional[str]
    LastName: Optional[str]
    Email: Optional[str]
    Phone: Optional[str]
    LoginName: Optional[str]
    LoginPassword: Optional[str]
    UserID: Optional[int]

    @property
    def required(self):
        return ["UserID"]


class AuthHeaderDTO(base.XMLBase):
    Key: Optional[str]
    Login: Optional[LoginDTO]
    SiteID: Optional[int]

    @classmethod
    def from_short_name(cls, provider_short_name: str):
        """Initialize a AuthHeaderDTO object from a provider shortname (case-insensitive).

        This is really optimized for getting Agile out the door and that is it.

        At the moment, passwords and user IDs are not used in the main FP classes.
        So in the environment they are skipped,
        labeled as `PROVIDERS_{provider_name}_INITIAL_TEST_LOGIN_PASSWORD__SKIP`
        and `PROVIDERS_{provider_name}_INITIAL_TEST_USER_ID__SKIP`.
        We could likely refactor to make this neat and tidy,
        but that's not the name of the game the day before launch.
        """

        def get_credential(credential_name: str):
            # get_credential, and therefore AuthHeaderDTO.from_short_name,
            # does not need to be async because everything is pre-loaded in the environment
            return os.environ.get(
                f"PROVIDERS_{provider_short_name}_INITIAL_TEST_{credential_name}".upper()
            )

        credentials = {
            "Key": get_credential("Key"),
            "Login": {
                "LoginName": get_credential("Login_Name"),
                "LoginPassword": get_credential("Login_Password__Skip"),
                "UserID": get_credential("User_ID__Skip"),
            },
            "SiteID": 0,  # hard-coded for the moment
            "LogImport": True,
        }

        # Check the environment and provider_short_name to conditionally adjust LoginPassword
        if os.environ.get('ENV') == 'prod' and provider_short_name == 'stetson':
            credentials["Login"]["LoginPassword"] = ""

        return cls(**credentials)

    @property
    def required(self):
        return ["SiteID"]


class CompanyDTO(base.XMLBase):
    CompanyID: Optional[int]
    # NOTE if this does not work swap `Literal[...]` out for just `str`
    CompanyType: Optional[
        Literal[
            "Unspecified",
            "Agent",
            "GeneralAgent",
            "InsuranceCompany",
            "FinanceCompany",
            "SalesOrganization",
            "Other",
            "LienHolder",
        ]
    ] = Field(default="Agent")
    Name: str
    SearchCode: Optional[str]  # optional so it can be set afterward
    ContactName: str
    Phone: str
    Fax: Optional[str]
    Email: str
    Address1: str
    Address2: Optional[str]
    City: str
    State: str
    Zip: str
    Country: Optional[str]
    ExternalCompanyGuid: Optional[str] = Field(
        default="00000000-0000-0000-0000-000000000000"
    )


class AgencyDTO(CompanyDTO):
    # NOTE split out from CompanyDTO in case we ever do something more than agents via API
    # and to avoid confusion, since they are actually split out in the WSDL schema anyway
    _searchcode_int: Optional[int] = PrivateAttr()
    OwnerSearchCode: Optional[str]

    @classmethod
    async def from_agency(
        cls,
        agency: agcy.Agency,
        provider_shortname: Optional[str] = "agile",
    ):
        # some values may not be populated:
        # - agency.ga_intermediary_uid
        # - agency.contact.fax
        # - agency.addresses.business.address2
        # but the object properties should still exist and all this code should therefore work.
        # it looks like it's currently adding a null fax in the database, which is annoying,
        # but I'm not going to bother trying to address that; it's picayune and unnecessary.
        last_searchcode = await cls.get_last_searchcode(provider_shortname)
        owner_search_code = await cls.get_owner_searchcode_from_ga_intermediary_uid(
            agency.ga_intermediary_uid,
            provider_shortname,
        )
        d = {
            "Name": agency.name,
            "ContactName": agency.contact.name,
            "Phone": agency.contact.phone,
            "Fax": agency.contact.fax,
            "Email": agency.contact.email,
            "Address1": agency.addresses.business.address1,
            "Address2": agency.addresses.business.address2,
            "City": agency.addresses.business.city,
            "State": agency.addresses.business.state,
            "Zip": agency.addresses.business.zip,
            "OwnerSearchCode": owner_search_code,
        }
        obj = cls(**d)
        # NOTE captures _searchcode_int as an integer to easily update the DB later
        obj._searchcode_int = (last_searchcode or 0) + 1
        obj.SearchCode = f"PV-{obj._searchcode_int:04}"
        return obj

    @classmethod
    async def get_last_searchcode(
        cls,
        provider_shortname: Optional[str] = "agile",
    ) -> Optional[str]:
        """
        Return the last used searchcode for the given provider.
        If there is none returns None.
        """
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    select srch.last_searchcode
                    from reference.provider prov
                        join mapping.provider_last_agency_searchcode srch
                            on prov.provider_uid = srch.provider_uid
                    where prov.short_name = %(provider_shortname)s;
                    """,
                    {"provider_shortname": provider_shortname.lower()},
                )
                record = await cursor.fetchone()
        if record is None:
            return
        return record["last_searchcode"]

    @classmethod
    async def get_owner_searchcode_from_ga_intermediary_uid(
        cls,
        ga_intermediary_uid: Optional[str],
        provider_shortname: Optional[str] = "agile",
    ) -> Optional[str]:
        if not ga_intermediary_uid:
            return

        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    select pi.intermediary_creds ->> 'SearchCode' as search_code
                    from mapping.provider_intermediary pi
                        join reference.provider prov
                            on pi.provider_uid = prov.provider_uid
                    where prov.short_name = %(provider_shortname)s
                        and pi.intermediary_uid = %(ga_intermediary_uid)s;
                    """,
                    {
                        "provider_shortname": provider_shortname.lower(),
                        "ga_intermediary_uid": ga_intermediary_uid,
                    },
                )
                record = await cursor.fetchone()
        if record is None:
            return
        return record["search_code"]

    @classmethod
    async def set_last_searchcode(
        cls,
        search_code: int,
        provider_shortname: Optional[str] = "agile",
    ) -> Optional[str]:
        """
        Set the last used searchcode for the given provider.
        """
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    update mapping.provider_last_agency_searchcode
                    set last_searchcode = %(search_code)s
                    where provider_uid = (
                        select provider_uid
                        from reference.provider
                        where short_name = %(provider_shortname)s
                    );
                    """,
                    {
                        "search_code": search_code,
                        "provider_shortname": provider_shortname.lower(),
                    },
                )
        return

    @property
    def required(self):
        return ["CompanyID", "CompanyType", "ExternalCompanyGuid"]


class SaveAgencyDTO(base.XMLBase):
    # NOTE definition is way at the top of the WSDL schema, if you need it
    company: AgencyDTO
    addCompanyIfNotFound: Optional[bool] = Field(default=True)
    updateCompanyIfFound: Optional[bool] = Field(default=True)

    @classmethod
    async def from_agency(
        cls,
        agency: agcy.Agency,
        provider_shortname: Optional[str] = "agile",
        addCompanyIfNotFound: Optional[bool] = True,
        updateCompanyIfFound: Optional[bool] = True,
    ):
        company = await AgencyDTO.from_agency(agency, provider_shortname)
        d = {
            "company": company,
            "addCompanyIfNotFound": addCompanyIfNotFound,
            "updateCompanyIfFound": updateCompanyIfFound,
        }
        return cls(**d)

    @property
    def required(self):
        return ["addCompanyIfNotFound", "updateCompanyIfFound"]


class ErrorDTO(base.ImporterErrorDTO):
    # NOTE this is literally how it's coded in the schema, so I've kept it
    pass


class ArrayOfErrorDTO(base.XMLBase):
    Error: list[ErrorDTO]


class ResultsDTO(base.XMLBase):
    # required according to the schema
    CompanyID: int
    UserID: int
    ImportID: int
    # not required according to the schema
    Errors: Optional[ArrayOfErrorDTO]
    LogonURL: Optional[str]
    ImporterKey: Optional[str]


class SaveAgencyResponseDTO(base.XMLBase):
    SaveAgencyResult: Optional[ResultsDTO]


class Data(base.XMLBase):
    agency: agcy.Agency
    provider_short_name: str
    agency_request: Optional[SaveAgencyDTO]
    agency_response: Optional[SaveAgencyResponseDTO]
    headers: Optional[AuthHeaderDTO]

    @classmethod
    async def from_agency(
        cls,
        agency: agcy.Agency,
        provider_short_name: Optional[str] = "agile",
    ):
        logger.info(agency)
        d = {}
        d["agency"] = agency
        d["provider_short_name"] = provider_short_name
        d["agency_request"] = await SaveAgencyDTO.from_agency(agency)
        d["headers"] = AuthHeaderDTO.from_short_name(provider_short_name)
        return cls(**d)

    def for_lake(self):
        result = self.dict()
        result.pop("headers", None)
        return result

    @property
    def agency_request_params(self) -> dict:
        return {
            **self.agency_request.for_xml(),
            "_soapheaders": {"AuthHeader": self.headers.for_xml()},
        }


class Connector:
    data: Optional[Data]

    def __init__(self, data: Data = None):
        self.data = data
        self.url = "http://secure.financepro.net/financepro/webservices/settingsmanager.asmx?WSDL"
        self.patch = base.PatchXml()
        self.client = AsyncClient(wsdl=self.url, plugins=[self.patch])
        # NOTE trying to guess where to find these values?
        # try self.client.wsdl.dump() to print the schema to the console.
        # this *is* a print statement; you don't use it *in* a print statement.
        # then look for `Service: SettingsManager` and under it, `Port: SettingsManagerSoap12`.
        self.service_values = {"bind": "SettingsManager", "to": "SettingsManagerSoap12"}
        self.service = self.client.bind(
            self.service_values["bind"],
            self.service_values["to"],
        )
        return

    @classmethod
    async def from_agency(
        cls,
        agency: agcy.Agency,
        provider_short_name: Optional[str] = "agile",
    ):
        data = await Data.from_agency(agency, provider_short_name)
        return cls.from_data_object(data)

    @classmethod
    def from_data_object(cls, obj: Data):
        return cls(data=obj)

    def get_agency_request_xml(self) -> str:
        """
        View the content of the agency request XML message going out.
        For debugging.
        """
        logger.info(self.data.agency_request_params)
        request_message = self.client.create_message(
            self.service,
            "SaveAgency",
            **self.data.agency_request_params,
        )
        request_string = etree.tostring(
            etree.ElementTree(request_message),
            pretty_print=True,
            encoding=str,
        )
        return request_string

    async def create_agency(self):
        """
        Grab the agency, and update this object with the result!
        """
        await self.to_lake("SaveAgency", "request")
        # with open(
        #     Path(__file__).parents[5]
        #     / "logs"
        #     / f"agency_{self.data.agency.uid}_request.xml",
        #     "w+",
        # ) as f:
        #     f.write(self.get_agency_request_xml())
        start_time = time.time()
        try:
            response_message = await self.service.SaveAgency(
                **self.data.agency_request_params
            )
        except Exception as e:
            # Specifically log which provider we are dealing with and then pass the exception up the chain
            logger.error(f"Error with provider `{self.data.provider_short_name}`")
            raise e
        end_time = time.time()
        logger.info(
            f"🕰️ Time to retrieve agency request from FinancePro {end_time - start_time} seconds"
        )
        response_dict = helpers.serialize_object(response_message)
        # with open(
        #     Path(__file__).parents[5]
        #     / "logs"
        #     / f"agency_{self.data.agency.uid}_response.json",
        #     "w+",
        # ) as f:
        #     json.dump(response_dict, f, cls=base.FixJSON, indent=4)
        self.data.agency_response = SaveAgencyResponseDTO(**response_dict)
        await self.to_lake("SaveAgency", "response")
        return

    async def update_database(self):
        # add the agency mapping to the database
        dbUtil = await db.DatabaseUtil.create()
        async with dbUtil.pool.connection() as connection:
            async with connection.cursor(row_factory=dict_row) as cursor:
                await cursor.execute(
                    """
                    insert into mapping.provider_agency (
                          provider_uid
                        , agency_uid
                        , agency_creds
                    )
                    select provider_uid
                        , %(agency_uid)s as agency_uid
                        , %(agency_creds)s as agency_creds
                    from reference.provider
                    where short_name = %(provider_short_name)s;
                    """,
                    {
                        "agency_uid": self.data.agency.uid,
                        "provider_short_name": self.data.provider_short_name,
                        "agency_creds": json.dumps(
                            {"SearchCode": self.data.agency_request.company.SearchCode}
                        ),
                    },
                )
        # note that the last agency search code for this provider is this one
        await AgencyDTO.set_last_searchcode(
            self.data.agency_request.company._searchcode_int,
            self.data.provider_short_name,
        )
        return

    async def to_lake(
        self,
        method: Literal["SaveAgency"],
        type: Literal["request", "response"],
    ):
        # TODO PSEUDOCODE this will not work we need to code it
        # but it will pass for now without sending anything to the data lake
        # SOMETHING LIKE THIS
        d = {
            "url": self.url,
            "service": {self.service_values["bind"]: self.service_values["to"]},
            "method": method,
            "type": type,
            "timestamp": datetime.now().isoformat(),
            "data": self.data.for_lake(),
        }
        # AND THEN DON'T JUST RETURN d; SEND IT TO THE DATA LAKE (!)
        # TODO **decide the best filenames and paths to use**
        # this is critical so that everything is easy to find
        # TODO maybe there's a better word than "type"?
        # that word is so overused.
        return d


def __test_case(n: int) -> dict:
    """Create a test case for POST requests to the /agency endpoint."""
    ### SQL to pull generalAgencyUID:
    # select ga_uid
    # from reference.general_agency
    # where intermediary_uid = (
    #     select intermediary_uid
    #     from mapping.provider_intermediary
    #     where intermediary_name ilike '%test%'
    #         and provider_uid = (
    #             select provider_uid
    #             from reference.provider
    #             where short_name = 'agile'
    #         )
    # );
    return {
        "name": f"DELETE - Test Agent {n:02}",
        "partnerAgencyID": "part_2PqRa0DknN0FoKITNUlZS45ARon",
        "addresses": {
            "business": {
                "address1": f"{n} Test Drive",
                "address2": "Second Line to Test",
                "city": "Ladera Ranch",
                "state": "CA",
                "zip": f"92{n:03}",
            }
        },
        "contact": {
            "name": f"Katie Wexler Test {n:02}",
            "phone": f"(949) 683-{n:04}",
            "email": f"test-agent-{n:04}@pavoinsure.com",
        },
        "generalAgencyUID": "ga_2P4IFyVF3B8nUnj6tmQEDuHZzOW",
    }
