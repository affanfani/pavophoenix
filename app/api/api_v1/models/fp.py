# TODO this file should actually be moved inside a `providers` directory
# for some reason I couldn't get the imports to work
from typing import Optional, Any, Union
from zeep import xsd
from pydantic import validator, PrivateAttr, PyObject, BaseModel
from ksuid import KsuidMs
from psycopg.rows import dict_row
from app.utils import db
from . import base, application, quote_parameters as qp


class Base(base.PavoBase):
    def to_xml(self):
        # loosely inspired by base.PavoBase.to_record() and pydantic.BaseModel.dict()
        # meant to be used recursively over a sprawling nested object
        # NOTE to use it, all you need to do is populate the list under def required(self)
        # with the keys that zeep says cannot be skipped
        d = dict(self)
        for r in self.required:
            if not d.get(r, None):
                d[r] = xsd.SkipValue

    @property
    def required(self):
        return []


class HeadersDTO(Base):
    # TODO add the structure of what goes in a header
    # I think it's slightly hierarchical, so this might actually be a couple layers ¯\_(ツ)_/¯
    @classmethod
    def from_quote_parameters(cls, quote_params: qp.QuoteParameters):
        # TODO!! here you would fill the headers using your parameter store wizardry
        # TODO let's use the provider short name in the actual parameter store location
        # by name concatenation, or folders, or whatever.
        # for reference here are the names we're looking at:
        #     {
        #         "Stetson Insurance Funding": {
        #             "short_name": "stetson",
        #             "provider_uid": "prov_2NhNBJHqi9JVYBQirwpTFc0iTNw",
        #             "dto": "fp"
        #         },
        #         "Capital Premium Financing": {
        #             "short_name": "capital",
        #             "provider_uid": "prov_2NhNBJKyZoHXfagPg3wfQk1Iev3",
        #             "dto": "fp"
        #         },
        #         "Agile Premium Finance": {
        #             "short_name": "agile",
        #             "provider_uid": "prov_2NhNBJJPlcstqE1K0KCcd0Ysixf",
        #             "dto": "fp"
        #         }
        #     }
        pass


class WhateverOtherDTOs(Base):
    # TODO here put any other DTOs are going to be needed
    # to build up QuoteRequestDTO below
    pass


class QuoteResponseDTO(Base):
    """
    *Incoming* quote response from FinancePro.
    """

    # TODO add a bunch of fields of course
    # NOTE brain dying, not actually sure what the signature of this method should look like
    # TODO yeah fix this duh
    def to_quote(self, quote_request: QuoteRequestDTO):
        # NOTE!! *apparently* you can avoid circular imports by tucking the imports inside functions
        # we'll see if that's true
        # see https://levelup.gitconnected.com/escaping-the-python-import-maze-tips-for-avoiding-circular-imports-in-python-9046b0be5cb
        from . import quote

        # TODO!! with this method, turn the QuoteResponseDTO back into a Quote
        d = {"hello": "world"}
        return quote.Quote(**d)


class QuoteRequestDTO(Base):
    """
    *Outgoing* quote request to FinancePro.
    """

    @classmethod
    # TODO rename InternalApplication to Application
    # TODO make sure the Application class works here ¯\_(ツ)_/¯
    def from_application(
        cls, app: application.InternalApplication, quote_params: qp.QuoteParameters
    ):
        # TODO!! with this class method, take an application and quote parameters
        # and convert them into the pydantic version of an XML request
        # PLEASE REMEMBER that you don't have to build it brick by brick.
        # you can just make one giant-ass dictionary, and pass that dictionary to the constructor
        giant_ass_nested_dictionary = {"hello": "world"}
        return cls(**giant_ass_nested_dictionary)

    def get_quote(self) -> QuoteResponseDTO:
        # TODO!! send off to FinancePro
        d = whatever_get_quote_blah_blah_blah()
        return QuoteResponseDTO(**d)
