"""
Exception handlers customizados para o app de pagamentos.

Este módulo implementa handlers de exceção para fornecer
respostas de erro padronizadas e logging adequado.
"""

from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status
import logging

logger = logging.getLogger('payments')


def custom_exception_handler(exc, context):
    """
    Handler customizado para exceções do DRF.

    Responsabilidades:
    - Logar todas as exceções
    - Padronizar formato de resposta de erro
    - Adicionar informações úteis para debugging
    - Tratar exceções não capturadas pelo handler padrão

    Args:
        exc: Exceção levantada
        context: Contexto da request

    Returns:
        Response: Resposta HTTP com erro formatado
    """
    # Chamar handler padrão primeiro
    response = exception_handler(exc, context)

    # Extrair informações do contexto
    request = context.get('request')
    view = context.get('view')

    # Informações para logging
    log_data = {
        'exception_type': type(exc).__name__,
        'exception_message': str(exc),
        'path': request.path if request else 'N/A',
        'method': request.method if request else 'N/A',
        'view': view.__class__.__name__ if view else 'N/A',
    }

    # Logar exceção
    logger.error(
        f"Exception: {log_data['exception_type']} - {log_data['exception_message']}",
        extra=log_data,
        exc_info=True
    )

    # Se o handler padrão não tratou, criar resposta customizada
    if response is None:
        return Response(
            {
                'error': True,
                'error_type': 'internal_server_error',
                'message': 'Erro interno do servidor',
                'detail': str(exc) if logger.level == logging.DEBUG else None,
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    # Personalizar resposta do handler padrão
    custom_response_data = {
        'error': True,
        'error_type': type(exc).__name__,
        'status_code': response.status_code,
    }

    # Adicionar dados da resposta original
    if isinstance(response.data, dict):
        # Adicionar mensagem se houver
        if 'detail' in response.data:
            custom_response_data['message'] = response.data['detail']
            custom_response_data['detail'] = response.data
        else:
            custom_response_data['detail'] = response.data
    elif isinstance(response.data, list):
        custom_response_data['detail'] = response.data
        custom_response_data['message'] = 'Erro de validação'
    else:
        custom_response_data['message'] = str(response.data)

    response.data = custom_response_data

    return response


class PaymentError(Exception):
    """
    Exceção base para erros relacionados a pagamentos.

    Use esta classe para erros de negócio específicos do app.
    """

    def __init__(self, message: str, code: str = None):
        self.message = message
        self.code = code or 'payment_error'
        super().__init__(self.message)


class PaymentNotFoundError(PaymentError):
    """Exceção levantada quando um pagamento não é encontrado."""

    def __init__(self, payment_id: str):
        super().__init__(
            message=f"Pagamento {payment_id} não encontrado",
            code='payment_not_found'
        )
        self.payment_id = payment_id


class PaymentAlreadyProcessedError(PaymentError):
    """Exceção levantada quando tenta processar um pagamento já processado."""

    def __init__(self, payment_id: str):
        super().__init__(
            message=f"Pagamento {payment_id} já foi processado",
            code='payment_already_processed'
        )
        self.payment_id = payment_id


class InvalidPaymentMethodError(PaymentError):
    """Exceção levantada quando o método de pagamento é inválido."""

    def __init__(self, method: str):
        super().__init__(
            message=f"Método de pagamento inválido: {method}",
            code='invalid_payment_method'
        )
        self.method = method


class InsufficientDataError(PaymentError):
    """Exceção levantada quando faltam dados obrigatórios."""

    def __init__(self, missing_fields: list):
        fields_str = ', '.join(missing_fields)
        super().__init__(
            message=f"Campos obrigatórios ausentes: {fields_str}",
            code='insufficient_data'
        )
        self.missing_fields = missing_fields
