"""
Views para processamento de pagamentos MercadoPago.

Este módulo implementa:
- Views de template (checkout, success)
- API Views (DRF) para criar e consultar pagamentos
- Webhook endpoint para receber notificações do MP
"""

import uuid
import logging
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.views import APIView

from .services import MercadoPago, MercadoPagoException
from .models import Payment, PaymentWebhook
from .serializers import (
    CreatePaymentSerializer,
    PaymentSerializer,
    PaymentDetailSerializer
)

logger = logging.getLogger('payments')


# ==================== TEMPLATE VIEWS ====================

def checkout_view(request):
    """
    View para renderizar a página de checkout.

    GET /payments/
    """
    return render(request, 'payments/checkout.html')


def success_view(request):
    """
    View para página de sucesso após pagamento.

    GET /payments/success/?payment_id=123
    """
    payment_id = request.GET.get('payment_id')

    context = {
        'payment_id': payment_id
    }

    # Buscar payment se ID foi fornecido
    if payment_id:
        try:
            payment = Payment.objects.get(id=payment_id)
            context['payment'] = payment
        except Payment.DoesNotExist:
            logger.warning(f"Payment {payment_id} não encontrado na página de sucesso")

    return render(request, 'payments/success.html', context)


# ==================== API VIEWS ====================

@method_decorator(csrf_exempt, name='dispatch')
class CreatePaymentAPIView(APIView):
    """
    API View para criar pagamentos.

    Endpoint: POST /api/payments/create/

    Request Body:
        {
            "payment_method": "card|pix|boleto",
            "amount": 100.00,
            "description": "Produto X",
            "email": "user@email.com",
            "identification_number": "12345678909",
            ... (outros campos dependem do método)
        }

    Response (Success):
        {
            "success": true,
            "payment_id": 123,
            "mercadopago_id": "1234567890",
            "status": "approved|pending|rejected",
            "data": { ... resposta completa do MP ... }
        }

    Response (Error):
        {
            "error": "Mensagem de erro",
            "status_code": 400,
            "details": { ... detalhes do erro ... }
        }
    """

    def post(self, request):
        """Processa criação de pagamento."""
        logger.info(f"=== Recebendo requisição de pagamento ===")
        logger.info(f"Data recebida: {request.data}")

        serializer = CreatePaymentSerializer(data=request.data)

        if not serializer.is_valid():
            logger.error(f"Erro de validação: {serializer.errors}")
            return Response(
                {
                    'error': 'Dados inválidos',
                    'details': serializer.errors
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        data = serializer.validated_data
        payment_method = data['payment_method']

        # Gerar referência única
        external_reference = str(uuid.uuid4())

        # Inicializar Mercado Pago
        mp = MercadoPago()

        try:
            # Criar registro no banco (status pending)
            payment = Payment.objects.create(
                external_reference=external_reference,
                payment_method=payment_method,
                amount=data['amount'],
                installments=data.get('installments', 1),
                description=data['description'],
                payer_email=data['email'],
                payer_identification=data['identification_number'],
                status='pending',
                user=request.user if request.user.is_authenticated else None
            )

            logger.info(f"Payment {payment.id} criado - Método: {payment_method}")

            # Processar baseado no método
            if payment_method == 'card':
                result = self._process_card_payment(mp, data, external_reference)
            elif payment_method == 'pix':
                result = self._process_pix_payment(mp, data, external_reference)
            elif payment_method == 'boleto':
                result = self._process_boleto_payment(mp, data, external_reference)
            else:
                return Response(
                    {'error': 'Método de pagamento inválido'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Atualizar payment com resposta do MP
            payment.mercadopago_id = result.get('id')
            payment.status = result.get('status', 'pending')
            payment.status_detail = result.get('status_detail', '')
            payment.raw_response = result

            if result.get('status') == 'approved':
                payment.approved_at = timezone.now()

            payment.save()

            logger.info(
                f"Payment {payment.id} processado - "
                f"MP ID: {payment.mercadopago_id}, Status: {payment.status}"
            )

            # Retornar resposta
            return Response(
                {
                    'success': True,
                    'payment_id': payment.id,
                    'mercadopago_id': payment.mercadopago_id,
                    'status': payment.status,
                    'status_detail': payment.status_detail,
                    'data': result
                },
                status=status.HTTP_201_CREATED
            )

        except MercadoPagoException as e:
            logger.error(f"Erro do Mercado Pago: {e.message}")

            # Atualizar payment com erro
            if 'payment' in locals():
                payment.status = 'rejected'
                payment.status_detail = e.message
                payment.raw_response = e.response_data
                payment.save()

            return Response(
                {
                    'error': e.message,
                    'status_code': e.status_code,
                    'details': e.response_data
                },
                status=status.HTTP_502_BAD_GATEWAY
            )

        except Exception as e:
            logger.exception(f"Erro inesperado: {str(e)}")
            return Response(
                {
                    'error': 'Erro interno do servidor',
                    'message': str(e)
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def _detect_card_type(self, card_number: str) -> str:
        """
        Detecta o tipo de cartão pelo BIN (primeiros dígitos).

        Args:
            card_number: Número do cartão

        Returns:
            str: payment_method_id do MercadoPago
        """
        # Remover espaços e pegar apenas números
        clean_number = ''.join(filter(str.isdigit, card_number))

        if not clean_number:
            return 'visa'  # Default

        first_digit = clean_number[0]
        first_two = clean_number[:2] if len(clean_number) >= 2 else clean_number

        # Visa: começa com 4
        if first_digit == '4':
            return 'visa'

        # Mastercard: começa com 5 (51-55) ou 2 (2221-2720)
        if first_digit == '5' or (first_two >= '22' and first_two <= '27'):
            return 'master'

        # Amex: começa com 34 ou 37
        if first_two in ['34', '37']:
            return 'amex'

        # Elo: vários BINs
        if first_two in ['50', '63', '65', '66']:
            return 'elo'

        # Hipercard: começa com 38 ou 60
        if first_two in ['38', '60']:
            return 'hipercard'

        # Default para visa se não identificar
        logger.warning(f"Tipo de cartão não identificado para BIN: {first_two}. Usando 'master' como padrão.")
        return 'master'

    def _process_card_payment(self, mp: MercadoPago, data: dict, external_ref: str) -> dict:
        """
        Processa pagamento com cartão.

        Args:
            mp: Instância do MercadoPago service
            data: Dados validados
            external_ref: Referência externa

        Returns:
            dict: Resposta do Mercado Pago
        """
        # Detectar tipo de cartão
        card_type = self._detect_card_type(data['card_number'])
        logger.info(f"Tipo de cartão detectado: {card_type}")

        card_data = {
            'card_number': data['card_number'],
            'expiration_month': data['expiration_month'],
            'expiration_year': data['expiration_year'],
            'security_code': data['security_code'],
            'cardholder': {
                'name': data['cardholder_name'],
                'identification': {
                    'type': 'CPF',
                    'number': data['identification_number']
                }
            }
        }

        payer = {
            'email': data['email'],
            'identification': {
                'type': 'CPF',
                'number': data['identification_number']
            }
        }

        return mp.pay_with_card(
            amount=float(data['amount']),
            installments=data.get('installments', 1),
            description=data['description'],
            card_data=card_data,
            payer=payer,
            payment_method_id=card_type  # Usar tipo detectado
        )

    def _process_pix_payment(self, mp: MercadoPago, data: dict, external_ref: str) -> dict:
        """
        Processa pagamento PIX.

        Args:
            mp: Instância do MercadoPago service
            data: Dados validados
            external_ref: Referência externa

        Returns:
            dict: Resposta do Mercado Pago
        """
        payer = {
            'email': data['email'],
            'identification': {
                'type': 'CPF',
                'number': data['identification_number']
            }
        }

        return mp.pay_with_pix(
            amount=float(data['amount']),
            description=data['description'],
            payer=payer,
            external_reference=external_ref
        )

    def _process_boleto_payment(self, mp: MercadoPago, data: dict, external_ref: str) -> dict:
        """
        Processa pagamento Boleto.

        Args:
            mp: Instância do MercadoPago service
            data: Dados validados
            external_ref: Referência externa

        Returns:
            dict: Resposta do Mercado Pago
        """
        payer = {
            'email': data['email'],
            'first_name': data['first_name'],
            'last_name': data['last_name'],
            'identification': {
                'type': 'CPF',
                'number': data['identification_number']
            },
            'address': {
                'zip_code': data['zip_code'],
                'street_name': data['street_name'],
                'street_number': data['street_number'],
                'neighborhood': data['neighborhood'],
                'city': data['city'],
                'federal_unit': data['federal_unit']
            }
        }

        return mp.pay_with_boleto(
            amount=float(data['amount']),
            description=data['description'],
            payer=payer,
            external_reference=external_ref
        )


class PaymentStatusAPIView(APIView):
    """
    API View para consultar status de pagamento.

    Endpoint: GET /api/payments/<payment_id>/status/

    Response:
        {
            "id": 123,
            "mercadopago_id": "1234567890",
            "status": "approved",
            "status_display": "Aprovado",
            ...
        }
    """

    def get(self, request, payment_id):
        """Consulta status de um pagamento."""
        try:
            payment = Payment.objects.get(id=payment_id)
        except Payment.DoesNotExist:
            return Response(
                {'error': 'Pagamento não encontrado'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Atualizar status do MP
        if payment.mercadopago_id:
            try:
                mp = MercadoPago()
                mp_data = mp.get_payment_status(payment.mercadopago_id)

                # Atualizar registro
                old_status = payment.status
                payment.status = mp_data.get('status', payment.status)
                payment.status_detail = mp_data.get('status_detail', '')
                payment.raw_response = mp_data

                # Atualizar approved_at se mudou para approved
                if payment.status == 'approved' and old_status != 'approved':
                    payment.approved_at = timezone.now()

                payment.save()

                logger.info(f"Status do payment {payment.id} atualizado: {payment.status}")

            except MercadoPagoException as e:
                logger.error(f"Erro ao consultar status: {e.message}")

        serializer = PaymentDetailSerializer(payment)
        return Response(serializer.data)


class PaymentListAPIView(APIView):
    """
    API View para listar pagamentos.

    Endpoint: GET /api/payments/

    Query Params:
        - status: Filtrar por status
        - payment_method: Filtrar por método
        - email: Filtrar por email do pagador

    Response:
        [
            {
                "id": 123,
                "status": "approved",
                ...
            },
            ...
        ]
    """

    def get(self, request):
        """Lista pagamentos com filtros opcionais."""
        queryset = Payment.objects.all()

        # Filtros
        status_filter = request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        method_filter = request.query_params.get('payment_method')
        if method_filter:
            queryset = queryset.filter(payment_method=method_filter)

        email_filter = request.query_params.get('email')
        if email_filter:
            queryset = queryset.filter(payer_email__icontains=email_filter)

        # Se usuário autenticado, filtrar por user
        if request.user.is_authenticated and not request.user.is_staff:
            queryset = queryset.filter(user=request.user)

        # Paginação (opcional)
        queryset = queryset[:100]  # Limitar a 100 resultados

        serializer = PaymentSerializer(queryset, many=True)
        return Response(serializer.data)


@api_view(['POST'])
def webhook_view(request):
    """
    Webhook para receber notificações do Mercado Pago.

    Endpoint: POST /api/payments/webhook/

    Documentação:
    https://www.mercadopago.com.br/developers/pt/docs/your-integrations/notifications/webhooks

    O MercadoPago envia notificações nos seguintes formatos:
    {
        "action": "payment.created" | "payment.updated",
        "data": {
            "id": "1234567890"  # ID do payment no MP
        },
        ...
    }
    """
    data = request.data
    action = data.get('action')

    logger.info(f"Webhook recebido - Action: {action}")
    logger.debug(f"Webhook data: {data}")

    # Validar se é notificação de pagamento
    if action in ['payment.updated', 'payment.created']:
        payment_id = data.get('data', {}).get('id')

        if not payment_id:
            logger.warning("Webhook sem payment ID")
            return Response({'error': 'Payment ID não encontrado'}, status=400)

        try:
            # Buscar payment pelo mercadopago_id
            payment = Payment.objects.get(mercadopago_id=payment_id)

            # Criar registro do webhook
            webhook = PaymentWebhook.objects.create(
                payment=payment,
                action=action,
                data=data,
                processed=False
            )

            logger.info(f"Webhook {webhook.id} registrado para payment {payment.id}")

            # Atualizar status consultando o MP
            try:
                mp = MercadoPago()
                mp_data = mp.get_payment_status(payment_id)

                old_status = payment.status
                payment.status = mp_data.get('status')
                payment.status_detail = mp_data.get('status_detail', '')
                payment.raw_response = mp_data

                if mp_data.get('status') == 'approved' and not payment.approved_at:
                    payment.approved_at = timezone.now()

                payment.save()

                # Marcar webhook como processado
                webhook.mark_as_processed()

                logger.info(
                    f"Payment {payment.id} atualizado via webhook - "
                    f"Status: {old_status} -> {payment.status}"
                )

            except MercadoPagoException as e:
                logger.error(f"Erro ao processar webhook: {e.message}")
                return Response({'error': str(e)}, status=500)

            return Response({'status': 'ok'}, status=200)

        except Payment.DoesNotExist:
            logger.warning(f"Payment não encontrado para MP ID: {payment_id}")
            return Response({'status': 'payment not found'}, status=404)

        except Exception as e:
            logger.exception(f"Erro ao processar webhook: {str(e)}")
            return Response({'error': str(e)}, status=500)

    # Ignorar outros tipos de webhook
    logger.info(f"Webhook ignorado - Action: {action}")
    return Response({'status': 'ignored'}, status=200)
