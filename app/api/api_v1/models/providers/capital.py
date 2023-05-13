# NOTE all files in this directory should implement Connector
from ..systems import fp


# NOTE if you need to change any default FinancePro translator classes, subclass them here.
# be sure to check the docstring for the superclass for any other required changes.
# they will be very clearly outlined.


class InsuredDTO(fp.InsuredDTO):
    @classmethod
    def always_use_risk_address(cls):
        return True


class QuoteDTO(fp.QuoteDTO):
    @classmethod
    def get_classes(cls):
        classes = super().get_classes()
        classes["Insured"] = InsuredDTO
        return classes


class Data(fp.Data):
    @classmethod
    def get_classes(cls):
        classes = super().get_classes()
        classes["Quote"] = QuoteDTO
        return classes


class Connector(fp.Connector):
    @classmethod
    def get_classes(cls):
        classes = super().get_classes()
        classes["Data"] = Data
        return classes
