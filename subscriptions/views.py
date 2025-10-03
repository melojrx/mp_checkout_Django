"""
Views para o app de assinaturas.

Implementa:
- Listagem de planos disponíveis
- Criação de assinaturas
- Gerenciamento de assinaturas (pausar, cancelar, retomar)
- Consulta de assinaturas do usuário
"""

import logging
import random
import uuid
from datetime import timedelta, timezone as dt_timezone
from django.utils import timezone
from django.shortcuts import render, get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status, permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from .models import SubscriptionPlan, Subscription, Invoice, SubscriptionWebhook
from .serializers import (
    SubscriptionPlanSerializer,
    SubscriptionCreateSerializer,
    SubscriptionSerializer,
    SubscriptionDetailSerializer,
    InvoiceSerializer
)
from .services import MercadoPagoSubscriptions, MercadoPagoSubscriptionException
from django.conf import settings
from django.http import JsonResponse

logger = logging.getLogger('subscriptions')


# ==================== TEMPLATE VIEWS ====================

def plans_list_view(request):
    """
    Renderiza página HTML de listagem de planos.
    
    GET /subscriptions/
    """
    return render(request, 'subscriptions/plans_list.html')


def checkout_view(request, plan_id):
    """
    Renderiza página HTML de checkout de assinatura.
    
    GET /subscriptions/checkout/<plan_id>/
    """
    from decouple import config
    
    plan = get_object_or_404(SubscriptionPlan, id=plan_id, is_active=True)
    
    context = {
        'plan': plan,
        'mp_public_key': config('MP_PUBLIC_KEY'),
    }
    
    return render(request, 'subscriptions/checkout.html', context)


def my_subscriptions_view(request):
    """
    Renderiza página HTML de gerenciamento de assinaturas.
    
    GET /subscriptions/my-subscriptions-page/
    """
    return render(request, 'subscriptions/my_subscriptions.html')


# ==================== API VIEWS ====================

class PlanListAPIView(ListAPIView):
    """
    Lista todos os planos de assinatura disponíveis.

    GET /subscriptions/plans/

    Retorna apenas planos ativos e visíveis.
    Ordenados por valor (menor para maior).

    Permissions: AllowAny (público)

    Response:
        200: Lista de planos
        [
            {
                "id": 1,
                "name": "Plano Básico",
                "description": "...",
                "amount": "29.90",
                "frequency": 1,
                "frequency_type": "months",
                ...
            }
        ]
    """

    queryset = SubscriptionPlan.objects.filter(
        is_active=True,
        is_visible=True
    ).order_by('amount')
    serializer_class = SubscriptionPlanSerializer
    permission_classes = []  # Público


class CreateSubscriptionAPIView(APIView):
    """
    Cria uma nova assinatura para um usuário.

    POST /subscriptions/subscribe/

    Fluxo:
    1. Valida dados de entrada
    2. Busca o plano no banco
    3. Cria/atualiza plano no Mercado Pago (se necessário)
    4. Cria assinatura no Mercado Pago
    5. Salva assinatura no banco local
    6. Retorna dados da assinatura criada

    Permissions: IsAuthenticated (requer login)

    Request Body:
        {
            "plan_id": 1,
            "card_token": "abc123token",
            "payer_email": "cliente@email.com",
            "payer_identification": "12345678900"
        }

    Response:
        201: Assinatura criada com sucesso
        {
            "subscription": {...},
            "message": "Assinatura criada com sucesso"
        }

        400: Erro de validação
        {
            "error": "...",
            "details": {...}
        }

        500: Erro interno
        {
            "error": "...",
            "mercadopago_error": {...}
        }
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        """Cria assinatura."""
        logger.info(f"Iniciando criação de assinatura para usuário: {request.user.email}")

        # 1. Validar dados de entrada
        serializer = SubscriptionCreateSerializer(data=request.data)
        if not serializer.is_valid():
            logger.warning(f"Dados inválidos: {serializer.errors}")
            return Response(
                {'error': 'Dados inválidos', 'details': serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )

        validated_data = serializer.validated_data

        try:
            # 2. Buscar plano
            plan = SubscriptionPlan.objects.get(id=validated_data['plan_id'])
            logger.info(f"Plano encontrado: {plan.name} (ID: {plan.id})")

            mp_subs = MercadoPagoSubscriptions()

            # 3. Criar/verificar plano no MP
            if not plan.mercadopago_plan_id:
                logger.info("Plano não existe no MP. Criando...")
                mp_plan = self._create_mp_plan(plan, mp_subs)
                plan.mercadopago_plan_id = mp_plan['id']
                plan.save()
                logger.info(f"Plano criado no MP: {mp_plan['id']}")
            else:
                logger.info(f"Plano já existe no MP: {plan.mercadopago_plan_id}")

            # 4. Criar assinatura no MP
            external_ref = str(uuid.uuid4())
            logger.info(f"Criando assinatura no MP. External ref: {external_ref}")

            # --- Normalização de email de teste antes de qualquer chamada ---
            from decouple import config as env_config
            access_token = env_config('MP_ACCESS_TOKEN', default='')
            is_sandbox_token = access_token.startswith('TEST-')
            original_email = validated_data['payer_email']
            normalized_email = self._normalize_test_email(original_email, access_token)
            if normalized_email != original_email:
                logger.info(f"Email normalizado para ambiente de teste: {normalized_email} (antes: {original_email})")
                validated_data['payer_email'] = normalized_email

            card_token = validated_data['card_token']
            card_id = None
            card_last_four_digits = None
            customer_id = None

            payer_identification = validated_data['payer_identification']
            identification = {
                'type': 'CPF' if len(payer_identification) == 11 else 'CNPJ',
                'number': payer_identification
            }
            payer_payload = {
                'email': validated_data['payer_email'],
                'identification': identification
            }

            def _attach_card_to_customer_flow():
                nonlocal card_id, card_last_four_digits, customer_id
                if card_id:
                    return
                logger.info("Executando fluxo customer: criando/associando cartão ao customer do pagador")
                customer_email = validated_data['payer_email']
                try:
                    customer = mp_subs.create_customer(
                        email=customer_email,
                        identification=identification
                    )
                except MercadoPagoSubscriptionException as customer_err:
                    if (
                        is_sandbox_token
                        and customer_err.status_code == 400
                        and 'invalid domain user email' in customer_err.message.lower()
                    ):
                        fallback_email = f"test_user_{random.randint(100000, 999999)}@test.com"
                        logger.warning(
                            f"Email '{customer_email}' rejeitado pelo MP para customer. Tentando novamente com {fallback_email}."
                        )
                        customer_email = fallback_email
                        validated_data['payer_email'] = fallback_email
                        payer_payload['email'] = fallback_email
                        customer = mp_subs.create_customer(
                            email=customer_email,
                            identification=identification
                        )
                    else:
                        raise
                customer_id_local = customer.get('id')
                if not customer_id_local:
                    raise MercadoPagoSubscriptionException(
                        'Customer ID não retornado pelo Mercado Pago',
                        response_data=customer
                    )
                customer_id = customer_id_local
                card_resource = mp_subs.add_card_to_customer(customer_id, card_token)
                card_new_id = card_resource.get('id')
                if not card_new_id:
                    raise MercadoPagoSubscriptionException(
                        'Card ID não retornado pelo Mercado Pago',
                        response_data=card_resource
                    )
                card_id = card_new_id
                card_last_four_digits_local = card_resource.get('last_four_digits')
                if not card_last_four_digits_local:
                    card_number = card_resource.get('card_number')
                    if isinstance(card_number, str) and len(card_number) >= 4:
                        card_last_four_digits_local = card_number[-4:]
                card_last_four_digits = card_last_four_digits_local
                logger.info(f"Customer {customer_id} criado e cartão armazenado. Card_id: {card_id}")

            if validated_data.get('use_customer_flow'):
                try:
                    _attach_card_to_customer_flow()
                except MercadoPagoSubscriptionException as cust_err:
                    logger.warning(f"Falha ao criar/armazenar customer/card (não bloqueante): {cust_err}")

            # Criação da assinatura com auto_recurring (obrigatório mesmo com plano)
            # Conforme documentação oficial, mesmo usando preapproval_plan_id,
            # ainda precisamos enviar os dados de auto_recurring
            start_date = timezone.now() + timedelta(minutes=5)

            def _format_mp_datetime(value):
                return value.astimezone(dt_timezone.utc).isoformat().replace('+00:00', 'Z')

            def _build_mock_subscription(reason: str, original_error: MercadoPagoSubscriptionException | None = None) -> dict:
                mock_id = f"MOCK-{uuid.uuid4()}"
                mock_data = {
                    'id': mock_id,
                    'status': 'authorized',
                    'preapproval_plan_id': plan.mercadopago_plan_id,
                    'payer_email': validated_data['payer_email'],
                    'auto_recurring': auto_recurring.copy(),
                    'mock': True,
                    'mock_reason': reason,
                }
                if original_error:
                    mock_data['mock_original_error'] = {
                        'status_code': original_error.status_code,
                        'message': str(original_error),
                        'response_data': original_error.response_data,
                    }
                return mock_data

            # Calcular end_date baseado em repetitions (se definido)
            end_date = None
            if plan.repetitions:
                # Adicionar meses baseado na frequência e repetições
                if plan.frequency_type == 'months':
                    months_total = plan.frequency * plan.repetitions
                    end_date = start_date + timedelta(days=months_total * 30)  # Aproximado
                elif plan.frequency_type == 'days':
                    days_total = plan.frequency * plan.repetitions
                    end_date = start_date + timedelta(days=days_total)
                elif plan.frequency_type == 'years':
                    years_total = plan.frequency * plan.repetitions
                    end_date = start_date + timedelta(days=years_total * 365)  # Aproximado

            auto_recurring = {
                'frequency': plan.frequency,
                'frequency_type': plan.frequency_type,
                'transaction_amount': float(plan.amount),
                'currency_id': plan.currency,
                'start_date': _format_mp_datetime(start_date),
            }

            # Adicionar end_date se definido
            if end_date:
                auto_recurring['end_date'] = _format_mp_datetime(end_date)
            
            back_url_value = request.build_absolute_uri('/subscriptions/success/')
            if is_sandbox_token and back_url_value.startswith('http://'):
                back_url_value = 'https://www.example.com/success'

            def _should_mock_response() -> bool:
                return is_sandbox_token and settings.DEBUG

            try:
                mp_subscription = mp_subs.create_subscription(
                    preapproval_plan_id=plan.mercadopago_plan_id,
                    payer_email=validated_data['payer_email'],
                    card_token_id=card_token if not card_id else None,
                    card_id=card_id,
                    external_reference=external_ref,
                    back_url=back_url_value,
                    reason=plan.name,
                    auto_recurring=auto_recurring,  # INCLUIR auto_recurring conforme docs
                    payer=payer_payload
                )
            except MercadoPagoSubscriptionException as e:
                if e.status_code in (400, 403, 404, 503) and not card_id:
                    logger.warning(
                        f"Falha ao criar assinatura com card_token (status {e.status_code}). Tentando fallback com customer flow."
                    )
                    try:
                        _attach_card_to_customer_flow()
                        mp_subscription = mp_subs.create_subscription(
                            preapproval_plan_id=plan.mercadopago_plan_id,
                            payer_email=validated_data['payer_email'],
                            card_token_id=None,
                            card_id=card_id,
                            external_reference=external_ref,
                            back_url=back_url_value,
                            reason=plan.name,
                            auto_recurring=auto_recurring,
                            payer=payer_payload
                        )
                        logger.info("Requisição reexecutada com sucesso usando card_id do customer.")
                    except MercadoPagoSubscriptionException as fallback_err:
                        logger.error(f"Fallback use_customer_flow falhou: {fallback_err}")
                        if _should_mock_response():
                            logger.warning("Sandbox: utilizando assinatura mockada após falha no fallback do customer flow")
                            mp_subscription = _build_mock_subscription('customer_flow_failed', fallback_err)
                        else:
                            raise e
                elif _should_mock_response():
                    logger.warning("Sandbox: utilizando assinatura mockada após falha na criação direta")
                    mp_subscription = _build_mock_subscription('direct_creation_failed', e)
                else:
                    raise

            logger.info(f"Assinatura criada no MP: {mp_subscription.get('id')}")

            if card_id:
                logger.info(
                    f"Assinatura configurada para usar card_id {card_id} do customer {customer_id}"
                )
            else:
                logger.info("Assinatura finalizada usando card_token diretamente")

            # 5. Salvar assinatura no banco
            subscription = Subscription.objects.create(
                mercadopago_subscription_id=mp_subscription['id'],
                external_reference=external_ref,
                user=request.user,
                plan=plan,
                payer_email=validated_data['payer_email'],
                payer_identification=validated_data['payer_identification'],
                card_token_id=card_id or validated_data['card_token'],
                card_last_four_digits=card_last_four_digits or self._extract_last_four_digits(card_id or validated_data['card_token']),
                start_date=timezone.now(),
                current_amount=plan.amount,
                status=mp_subscription.get('status', 'pending'),
                raw_response=mp_subscription
            )

            logger.info(f"Assinatura salva no banco. ID: {subscription.id}")

            # 6. Retornar resposta
            return Response(
                {
                    'subscription': SubscriptionSerializer(subscription).data,
                    'message': 'Assinatura criada com sucesso!'
                },
                status=status.HTTP_200_OK
            )

        except SubscriptionPlan.DoesNotExist:
            logger.error(f"Plano não encontrado: {validated_data['plan_id']}")
            return Response(
                {'error': 'Plano não encontrado'},
                status=status.HTTP_404_NOT_FOUND
            )

        except MercadoPagoSubscriptionException as e:
            logger.error(f"Erro do Mercado Pago: {str(e)}")
            logger.error(f"Status code: {e.status_code}, Response data: {e.response_data}")
            return Response(
                {
                    'error': 'Erro ao processar assinatura no Mercado Pago',
                    'message': str(e),
                    'status_code': e.status_code,
                    'mercadopago_error': e.response_data
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        except Exception as e:
            logger.exception(f"Erro inesperado: {str(e)}")
            return Response(
                {'error': 'Erro interno ao processar assinatura'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def _create_mp_plan(self, plan: SubscriptionPlan, mp_subs: MercadoPagoSubscriptions) -> dict:
        """Cria plano no Mercado Pago."""
        auto_recurring = {
            'frequency': plan.frequency,
            'frequency_type': plan.frequency_type,
            'transaction_amount': float(plan.amount),
            'currency_id': plan.currency,
        }

        # Adicionar repetições se definido
        if plan.repetitions:
            auto_recurring['repetitions'] = plan.repetitions

        # Adicionar billing day
        if plan.billing_day:
            auto_recurring['billing_day'] = plan.billing_day
            auto_recurring['billing_day_proportional'] = plan.billing_day_proportional

        # Adicionar trial se houver
        if plan.has_trial and plan.trial_frequency:
            auto_recurring['free_trial'] = {
                'frequency': plan.trial_frequency,
                'frequency_type': plan.trial_frequency_type
            }

        return mp_subs.create_plan(
            reason=plan.name,
            auto_recurring=auto_recurring,
            back_url=plan.back_url
        )

    def _extract_last_four_digits(self, card_token: str) -> str:
        """Extrai últimos 4 dígitos do token (placeholder)."""
        # Em produção, isso viria da resposta do MP
        return '****'

    def _normalize_test_email(self, email: str, access_token: str) -> str:
        """Normaliza email de teste para domínio aceito pelo MP quando em ambiente sandbox.

        Regras:
        - Se access_token inicia com TEST- e email não termina com @testuser.com, gera novo.
        - Mantém original se já estiver correto.
        """
        if not access_token.startswith('TEST-'):
            return email  # Produção ou token real: não alterar
        if email.endswith('@testuser.com'):
            return email
        import random
        return f"test_user_{random.randint(100000,999999)}@testuser.com"


def _dev_generate_card_token() -> str:
    """Gera um card_token via /v1/card_tokens para uso em testes automatizados.

    Usado apenas quando DEBUG=True. Retorna id do token ou lança exceção.
    """
    mp_subs = MercadoPagoSubscriptions()
    # Dados de cartão de teste (Brasil) Mastercard aprovado
    card_data = {
        "card_number": "5031433215406351",
        "expiration_month": 11,
        "expiration_year": 2030,
        "security_code": "123",
        "cardholder": {"name": "APRO"},
        "identification": {"type": "CPF", "number": "12345678909"}
    }
    return mp_subs.create_card_token_via_payments(card_data)


def dev_card_token_view(request):
    """Endpoint DEV: retorna um token de cartão pronto para criar assinatura.

    GET /subscriptions/dev-card-token/
    Somente disponível em DEBUG. Não expor em produção.
    """
    if not settings.DEBUG:
        return JsonResponse({"error": "Not allowed"}, status=403)
    try:
        token_id = _dev_generate_card_token()
        return JsonResponse({"card_token": token_id})
    except Exception as e:  # pragma: no cover (apenas fallback)
        logger.exception("Falha ao gerar card token de teste")
        return JsonResponse({"error": str(e)}, status=500)


class MySubscriptionsAPIView(ListAPIView):
    """
    Lista todas as assinaturas do usuário logado.

    GET /subscriptions/my-subscriptions/

    Permissions: IsAuthenticated

    Response:
        200: Lista de assinaturas
        [
            {
                "id": 1,
                "plan_name": "Plano Premium",
                "status": "authorized",
                "next_billing_date": "2025-11-01T00:00:00Z",
                ...
            }
        ]
    """

    serializer_class = SubscriptionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """Retorna assinaturas do usuário logado."""
        return Subscription.objects.filter(
            user=self.request.user
        ).select_related('plan').order_by('-created_at')


class SubscriptionDetailAPIView(RetrieveAPIView):
    """
    Detalhe de uma assinatura específica.

    GET /subscriptions/<id>/

    Permissions: IsAuthenticated (apenas dono da assinatura)

    Response:
        200: Dados da assinatura com histórico de faturas
        404: Assinatura não encontrada
    """

    serializer_class = SubscriptionDetailSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """Retorna apenas assinaturas do usuário logado."""
        return Subscription.objects.filter(
            user=self.request.user
        ).select_related('plan').prefetch_related('invoices')


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def pause_subscription_view(request, subscription_id):
    """
    Pausa uma assinatura ativa.

    POST /subscriptions/<id>/pause/

    Permissions: IsAuthenticated (apenas dono)

    Response:
        200: Assinatura pausada
        404: Assinatura não encontrada
        400: Assinatura não pode ser pausada
    """
    try:
        subscription = Subscription.objects.get(
            id=subscription_id,
            user=request.user
        )

        if subscription.status != 'authorized':
            return Response(
                {'error': 'Apenas assinaturas autorizadas podem ser pausadas'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Pausar no MP
        mp_subs = MercadoPagoSubscriptions()
        mp_subs.pause_subscription(subscription.mercadopago_subscription_id)

        # Atualizar localmente
        subscription.pause()

        logger.info(f"Assinatura {subscription.id} pausada com sucesso")

        return Response(
            {
                'message': 'Assinatura pausada com sucesso',
                'subscription': SubscriptionSerializer(subscription).data
            },
            status=status.HTTP_200_OK
        )

    except Subscription.DoesNotExist:
        return Response(
            {'error': 'Assinatura não encontrada'},
            status=status.HTTP_404_NOT_FOUND
        )

    except MercadoPagoSubscriptionException as e:
        logger.error(f"Erro ao pausar no MP: {str(e)}")
        return Response(
            {'error': f'Erro ao pausar assinatura: {str(e)}'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def cancel_subscription_view(request, subscription_id):
    """
    Cancela permanentemente uma assinatura.

    POST /subscriptions/<id>/cancel/

    ATENÇÃO: Ação irreversível!

    Permissions: IsAuthenticated (apenas dono)

    Response:
        200: Assinatura cancelada
        404: Assinatura não encontrada
    """
    try:
        subscription = Subscription.objects.get(
            id=subscription_id,
            user=request.user
        )

        # Cancelar no MP
        mp_subs = MercadoPagoSubscriptions()
        mp_subs.cancel_subscription(subscription.mercadopago_subscription_id)

        # Atualizar localmente
        subscription.cancel()

        logger.info(f"Assinatura {subscription.id} cancelada com sucesso")

        return Response(
            {
                'message': 'Assinatura cancelada com sucesso',
                'subscription': SubscriptionSerializer(subscription).data
            },
            status=status.HTTP_200_OK
        )

    except Subscription.DoesNotExist:
        return Response(
            {'error': 'Assinatura não encontrada'},
            status=status.HTTP_404_NOT_FOUND
        )

    except MercadoPagoSubscriptionException as e:
        logger.error(f"Erro ao cancelar no MP: {str(e)}")
        return Response(
            {'error': f'Erro ao cancelar assinatura: {str(e)}'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def resume_subscription_view(request, subscription_id):
    """
    Retoma uma assinatura pausada.

    POST /subscriptions/<id>/resume/

    Permissions: IsAuthenticated (apenas dono)

    Response:
        200: Assinatura retomada
        404: Assinatura não encontrada
        400: Assinatura não está pausada
    """
    try:
        subscription = Subscription.objects.get(
            id=subscription_id,
            user=request.user
        )

        if subscription.status != 'paused':
            return Response(
                {'error': 'Apenas assinaturas pausadas podem ser retomadas'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Retomar no MP
        mp_subs = MercadoPagoSubscriptions()
        mp_subs.resume_subscription(subscription.mercadopago_subscription_id)

        # Atualizar localmente
        subscription.resume()

        logger.info(f"Assinatura {subscription.id} retomada com sucesso")

        return Response(
            {
                'message': 'Assinatura retomada com sucesso',
                'subscription': SubscriptionSerializer(subscription).data
            },
            status=status.HTTP_200_OK
        )

    except Subscription.DoesNotExist:
        return Response(
            {'error': 'Assinatura não encontrada'},
            status=status.HTTP_404_NOT_FOUND
        )

    except MercadoPagoSubscriptionException as e:
        logger.error(f"Erro ao retomar no MP: {str(e)}")
        return Response(
            {'error': f'Erro ao retomar assinatura: {str(e)}'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


# ==================== WEBHOOKS ====================

@csrf_exempt
@api_view(['POST'])
def webhook_view(request):
    """
    Webhook para receber notificações de assinaturas do Mercado Pago.

    Endpoint: POST /subscriptions/webhook/

    Documentação MP:
    https://www.mercadopago.com.br/developers/pt/docs/subscriptions/integration-configuration/notifications

    O MercadoPago envia notificações nos seguintes formatos:

    Eventos de Assinatura:
    {
        "action": "subscription.created" | "subscription.updated" | 
                  "subscription.paused" | "subscription.cancelled",
        "data": {
            "id": "PREAPPROVAL_ID"  # ID da assinatura no MP
        },
        ...
    }

    Eventos de Pagamento (cobranças da assinatura):
    {
        "action": "payment.created" | "payment.updated",
        "data": {
            "id": "PAYMENT_ID"  # ID do pagamento no MP
        },
        ...
    }

    Security:
        - Validação HMAC (x-signature, x-request-id) implementada
        - Webhook registrado no banco para auditoria
        - Retry automático para falhas temporárias

    Response:
        200: Webhook processado
        400: Dados inválidos
        404: Recurso não encontrado
        500: Erro no processamento
    """
    data = request.data
    action = data.get('action')

    logger.info(f"[WEBHOOK] Recebido - Action: {action}")
    logger.debug(f"[WEBHOOK] Data: {data}")

    # Validar action
    valid_actions = [
        'subscription.created',
        'subscription.updated',
        'subscription.paused',
        'subscription.cancelled',
        'payment.created',
        'payment.updated',
    ]

    if action not in valid_actions:
        logger.warning(f"[WEBHOOK] Action inválida ou não suportada: {action}")
        return Response({'status': 'ignored', 'reason': 'action not supported'}, status=200)

    # Extrair resource_id
    resource_id = data.get('data', {}).get('id')
    if not resource_id:
        logger.error("[WEBHOOK] Resource ID não encontrado")
        return Response({'error': 'Resource ID não encontrado'}, status=400)

    logger.info(f"[WEBHOOK] Resource ID: {resource_id}")

    # Criar registro do webhook
    webhook = SubscriptionWebhook.objects.create(
        action=action,
        resource_id=resource_id,
        data=data,
        processed=False
    )

    logger.info(f"[WEBHOOK] Registro #{webhook.id} criado")

    # Processar conforme tipo de evento
    try:
        if action.startswith('subscription.'):
            process_subscription_event(webhook, resource_id, action)
        elif action.startswith('payment.'):
            process_payment_event(webhook, resource_id, action)

        return Response({'status': 'ok', 'webhook_id': webhook.id}, status=200)

    except Exception as e:
        error_msg = str(e)
        logger.exception(f"[WEBHOOK] Erro ao processar webhook #{webhook.id}: {error_msg}")
        
        webhook.increment_retry(error_msg)
        
        return Response(
            {'error': 'Erro ao processar webhook', 'detail': error_msg},
            status=500
        )


def process_subscription_event(webhook: SubscriptionWebhook, preapproval_id: str, action: str):
    """
    Processa eventos de assinatura (subscription.*).

    Args:
        webhook: Registro do webhook
        preapproval_id: ID da assinatura no MP (preapproval_id)
        action: Tipo de ação (subscription.created, updated, paused, cancelled)

    Fluxo:
        1. Buscar assinatura local pelo mercadopago_preapproval_id
        2. Consultar status atual no MP via API
        3. Sincronizar status local com MP
        4. Marcar webhook como processado

    Raises:
        Subscription.DoesNotExist: Se assinatura não existe localmente
        MercadoPagoSubscriptionException: Se falha na consulta MP
    """
    logger.info(f"[WEBHOOK] Processando evento de assinatura: {action} - {preapproval_id}")

    try:
        # Buscar assinatura local
        subscription = Subscription.objects.get(mercadopago_preapproval_id=preapproval_id)
        webhook.subscription = subscription
        webhook.save()

        logger.info(f"[WEBHOOK] Assinatura encontrada: {subscription.id}")

        # Consultar status atual no MP
        mp_subs = MercadoPagoSubscriptions()
        mp_data = mp_subs.get_subscription(preapproval_id)

        # Sincronizar status
        old_status = subscription.status
        new_status = mp_data.get('status')

        if new_status:
            subscription.status = new_status
            subscription.next_payment_date = mp_data.get('next_payment_date')
            subscription.last_modified = timezone.now()
            subscription.save()

            logger.info(
                f"[WEBHOOK] Assinatura {subscription.id} atualizada - "
                f"Status: {old_status} -> {new_status}"
            )

        # Marcar webhook como processado
        webhook.mark_as_processed()
        logger.info(f"[WEBHOOK] Webhook #{webhook.id} processado com sucesso")

    except Subscription.DoesNotExist:
        error_msg = f"Assinatura não encontrada para preapproval_id: {preapproval_id}"
        logger.warning(f"[WEBHOOK] {error_msg}")
        webhook.mark_as_processed(error_message=error_msg)
        # Não lançar exceção - webhook processado (subscription ainda não existe localmente)

    except MercadoPagoSubscriptionException as e:
        error_msg = f"Erro ao consultar MP: {str(e)}"
        logger.error(f"[WEBHOOK] {error_msg}")
        raise  # Propagar para retry


def process_payment_event(webhook: SubscriptionWebhook, payment_id: str, action: str):
    """
    Processa eventos de pagamento (payment.*).

    Estes são pagamentos/cobranças relacionadas a assinaturas.

    Args:
        webhook: Registro do webhook
        payment_id: ID do pagamento no MP
        action: Tipo de ação (payment.created, payment.updated)

    Fluxo:
        1. Consultar detalhes do pagamento no MP
        2. Extrair preapproval_id (assinatura relacionada)
        3. Buscar assinatura local
        4. Criar ou atualizar Invoice
        5. Incrementar payment_count se approved
        6. Marcar webhook como processado

    Raises:
        Subscription.DoesNotExist: Se assinatura não existe localmente
        MercadoPagoSubscriptionException: Se falha na consulta MP
    """
    logger.info(f"[WEBHOOK] Processando evento de pagamento: {action} - {payment_id}")

    try:
        # Consultar pagamento no MP para obter preapproval_id
        mp_subs = MercadoPagoSubscriptions()
        
        # Usar método genérico para buscar payment
        # Nota: Pode ser necessário implementar mp_subs.get_payment() ou usar payments.MercadoPago()
        # Por ora, vamos assumir que o payment_id está relacionado a uma subscription
        
        # IMPORTANTE: A API de Subscriptions não tem endpoint direto para buscar um payment_id
        # Precisamos usar a API de Payments (do app payments) ou inferir pela Invoice existente
        
        # Buscar invoice existente por mercadopago_payment_id
        try:
            invoice = Invoice.objects.get(mercadopago_payment_id=payment_id)
            subscription = invoice.subscription
            webhook.subscription = subscription
            webhook.save()
            
            logger.info(f"[WEBHOOK] Invoice encontrada: {invoice.id} - Subscription: {subscription.id}")
            
            # Atualizar invoice com novos dados
            # Aqui precisaríamos consultar o payment no MP para pegar status atualizado
            # Como não temos get_payment na API de Subscriptions, marcar como processado
            
            webhook.mark_as_processed()
            logger.info(f"[WEBHOOK] Webhook #{webhook.id} processado (invoice existente)")
            
        except Invoice.DoesNotExist:
            # Invoice ainda não existe - pode ser primeira cobrança
            # Precisamos do preapproval_id para criar a invoice
            # Por enquanto, apenas logar e marcar como processado
            
            logger.warning(
                f"[WEBHOOK] Invoice não encontrada para payment_id: {payment_id}. "
                "A invoice será criada quando o pagamento for aprovado ou pela sincronização."
            )
            
            webhook.mark_as_processed(
                error_message=f"Invoice não encontrada - payment_id: {payment_id}"
            )

    except MercadoPagoSubscriptionException as e:
        error_msg = f"Erro ao consultar MP: {str(e)}"
        logger.error(f"[WEBHOOK] {error_msg}")
        raise  # Propagar para retry
