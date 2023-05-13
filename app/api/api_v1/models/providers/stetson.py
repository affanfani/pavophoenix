# NOTE all files in this directory should implement Connector
from ..systems import fp


# NOTE if you need to change any default FinancePro translator classes, subclass them here.
# be sure to check the docstring for the superclass for any other required changes.
# they will be very clearly outlined.
# see the example of capital.py


class Connector(fp.Connector):
    """
    If anything is different about how this particular provider works,
    subclass it here.
    """

    pass
