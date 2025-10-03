"""
URLs do app subscriptions.

Rotas disponíveis:
- Template Views (HTML):
  - GET /subscriptions/ - Página de planos
  - GET /subscriptions/checkout/<id>/ - Página de checkout
  - GET /subscriptions/my-subscriptions-page/ - Página de gerenciamento

- API Views (JSON):
  - GET /subscriptions/plans/ - Listar planos (API)
  - POST /subscriptions/subscribe/ - Criar assinatura (API)
  - GET /subscriptions/my-subscriptions/ - Minhas assinaturas (API)
  - GET /subscriptions/<id>/ - Detalhe da assinatura (API)
  - POST /subscriptions/<id>/pause/ - Pausar assinatura (API)
  - POST /subscriptions/<id>/cancel/ - Cancelar assinatura (API)
  - POST /subscriptions/<id>/resume/ - Retomar assinatura (API)
"""

from django.urls import path
from .views import (
    # Template Views
    plans_list_view,
    checkout_view,
    my_subscriptions_view,
    # API Views
    PlanListAPIView,
    CreateSubscriptionAPIView,
    MySubscriptionsAPIView,
    SubscriptionDetailAPIView,
    pause_subscription_view,
    cancel_subscription_view,
    resume_subscription_view,
  dev_card_token_view,
    # Webhooks
    webhook_view,
)

app_name = 'subscriptions'

urlpatterns = [
    # ==================== TEMPLATE VIEWS (HTML) ====================
    
    # Página de planos
    path('', plans_list_view, name='plans-page'),
    
    # Checkout
    path('checkout/<int:plan_id>/', checkout_view, name='checkout-page'),
    
    # Gerenciamento
    path('my-subscriptions-page/', my_subscriptions_view, name='my-subscriptions-page'),
    
    # ==================== API VIEWS (JSON) ====================
    
    # Planos (API)
    path('plans/', PlanListAPIView.as_view(), name='plan-list'),

    # Criar assinatura (API)
    path('subscribe/', CreateSubscriptionAPIView.as_view(), name='create-subscription'),

    # Gerenciar assinaturas (API)
    path('my-subscriptions/', MySubscriptionsAPIView.as_view(), name='my-subscriptions'),
    path('<int:pk>/', SubscriptionDetailAPIView.as_view(), name='subscription-detail'),

    # Ações sobre assinaturas (API)
    path('<int:subscription_id>/pause/', pause_subscription_view, name='pause-subscription'),
    path('<int:subscription_id>/cancel/', cancel_subscription_view, name='cancel-subscription'),
    path('<int:subscription_id>/resume/', resume_subscription_view, name='resume-subscription'),

    # ==================== WEBHOOKS ====================
    
    # Webhook do Mercado Pago
    path('webhook/', webhook_view, name='webhook'),

  # ==================== DEV/AIDS ====================
  path('dev-card-token/', dev_card_token_view, name='dev-card-token'),
]
