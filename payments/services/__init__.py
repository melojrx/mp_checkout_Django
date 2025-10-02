"""
Services package for MercadoPago integration.

Este pacote contém a camada de serviço (Service Layer) responsável
por toda a comunicação com a API do Mercado Pago.
"""

from .mercadopago import MercadoPago, MercadoPagoException

__all__ = ['MercadoPago', 'MercadoPagoException']
