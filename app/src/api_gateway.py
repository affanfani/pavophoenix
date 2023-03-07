from aws_lambda_powertools import Logger
from aws_lambda_powertools.event_handler.api_gateway import ApiGatewayResolver, Response
from src.errors import BadRequestError, ConflictError, InternalServerError

logger = Logger()

app = ApiGatewayResolver(debug=True)


@app.get('/healthcheck')
def healthcheck():
    return Response(status_code=200, body={'status': 'ok'})


@app.handle_exception(BadRequestError, ConflictError, InternalServerError)
def handle_error(ex):
    logger.exception(ex)
    return Response(status_code=ex.status_code, body={'error': str(ex)})

