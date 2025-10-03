"""
Services do app subscriptions.

Exporta o service principal de integração com Mercado Pago Subscriptions.
"""

from .mercadopago_subscriptions import (
    MercadoPagoSubscriptions,
    MercadoPagoSubscriptionException
)

__all__ = [
    'MercadoPagoSubscriptions',
    'MercadoPagoSubscriptionException',
]
