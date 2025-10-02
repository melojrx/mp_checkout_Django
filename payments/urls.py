"""
URL Configuration para o app de pagamentos.

Este módulo define todas as rotas (URLs) do app:
- Views de template (checkout, success)
- API endpoints (criar pagamento, consultar status, webhook)
"""

from django.urls import path
from . import views

app_name = 'payments'

urlpatterns = [
    # ==================== TEMPLATE VIEWS ====================
    # GET /payments/
    path(
        '',
        views.checkout_view,
        name='checkout'
    ),

    # GET /payments/success/
    path(
        'success/',
        views.success_view,
        name='success'
    ),

    # ==================== API ENDPOINTS ====================
    # POST /payments/api/create/
    path(
        'api/create/',
        views.CreatePaymentAPIView.as_view(),
        name='api_create_payment'
    ),

    # GET /payments/api/<payment_id>/status/
    path(
        'api/<int:payment_id>/status/',
        views.PaymentStatusAPIView.as_view(),
        name='api_payment_status'
    ),

    # GET /payments/api/
    path(
        'api/',
        views.PaymentListAPIView.as_view(),
        name='api_payment_list'
    ),

    # POST /payments/api/webhook/
    path(
        'api/webhook/',
        views.webhook_view,
        name='webhook'
    ),
]
