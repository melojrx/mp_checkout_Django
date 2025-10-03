"""
Testes unitários para MercadoPagoSubscriptions Service.

Testa todas as funcionalidades do service usando mocks
para não fazer chamadas reais à API do Mercado Pago.
"""

import unittest
from unittest.mock import patch, MagicMock
from subscriptions.services import (
    MercadoPagoSubscriptions,
    MercadoPagoSubscriptionException
)


class TestMercadoPagoSubscriptions(unittest.TestCase):
    """Testes para o service de assinaturas."""

    def setUp(self):
        """Configuração antes de cada teste."""
        self.mp_subs = MercadoPagoSubscriptions(access_token='TEST_TOKEN')

    @patch('subscriptions.services.mercadopago_subscriptions.requests.post')
    def test_create_plan_success(self, mock_post):
        """Testa criação bem-sucedida de plano."""
        # Mock da resposta da API
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.status_code = 201
        mock_response.json.return_value = {
            'id': '2c938084726fca480172750000000000',
            'status': 'active',
            'reason': 'Plano Premium',
            'auto_recurring': {
                'frequency': 1,
                'frequency_type': 'months',
                'transaction_amount': 99.90,
                'currency_id': 'BRL'
            }
        }
        mock_post.return_value = mock_response

        # Executar
        result = self.mp_subs.create_plan(
            reason='Plano Premium',
            auto_recurring={
                'frequency': 1,
                'frequency_type': 'months',
                'transaction_amount': 99.90,
                'currency_id': 'BRL'
            }
        )

        # Verificar
        self.assertEqual(result['id'], '2c938084726fca480172750000000000')
        self.assertEqual(result['status'], 'active')
        mock_post.assert_called_once()

    @patch('subscriptions.services.mercadopago_subscriptions.requests.post')
    def test_create_subscription_success(self, mock_post):
        """Testa criação bem-sucedida de assinatura."""
        # Mock da resposta
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.status_code = 201
        mock_response.json.return_value = {
            'id': '2c938084726fca480172750000000001',
            'status': 'authorized',
            'payer_email': 'teste@email.com',
            'preapproval_plan_id': '2c938084726fca480172750000000000'
        }
        mock_post.return_value = mock_response

        # Executar
        result = self.mp_subs.create_subscription(
            preapproval_plan_id='2c938084726fca480172750000000000',
            payer_email='teste@email.com',
            card_token_id='abc123token'
        )

        # Verificar
        self.assertEqual(result['status'], 'authorized')
        self.assertEqual(result['payer_email'], 'teste@email.com')
        mock_post.assert_called_once()

    @patch('subscriptions.services.mercadopago_subscriptions.requests.get')
    def test_get_subscription_success(self, mock_get):
        """Testa busca de assinatura."""
        # Mock da resposta
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'id': '2c938084726fca480172750000000001',
            'status': 'authorized',
            'payer_email': 'teste@email.com'
        }
        mock_get.return_value = mock_response

        # Executar
        result = self.mp_subs.get_subscription('2c938084726fca480172750000000001')

        # Verificar
        self.assertEqual(result['id'], '2c938084726fca480172750000000001')
        mock_get.assert_called_once()

    @patch('subscriptions.services.mercadopago_subscriptions.requests.put')
    def test_pause_subscription_success(self, mock_put):
        """Testa pausar assinatura."""
        # Mock da resposta
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'id': '2c938084726fca480172750000000001',
            'status': 'paused'
        }
        mock_put.return_value = mock_response

        # Executar
        result = self.mp_subs.pause_subscription('2c938084726fca480172750000000001')

        # Verificar
        self.assertEqual(result['status'], 'paused')
        mock_put.assert_called_once()

    @patch('subscriptions.services.mercadopago_subscriptions.requests.put')
    def test_cancel_subscription_success(self, mock_put):
        """Testa cancelar assinatura."""
        # Mock da resposta
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'id': '2c938084726fca480172750000000001',
            'status': 'cancelled'
        }
        mock_put.return_value = mock_response

        # Executar
        result = self.mp_subs.cancel_subscription('2c938084726fca480172750000000001')

        # Verificar
        self.assertEqual(result['status'], 'cancelled')
        mock_put.assert_called_once()

    @patch('subscriptions.services.mercadopago_subscriptions.requests.post')
    def test_create_plan_error(self, mock_post):
        """Testa erro ao criar plano."""
        # Mock de resposta com erro
        mock_response = MagicMock()
        mock_response.ok = False
        mock_response.status_code = 400
        mock_response.json.return_value = {
            'message': 'Invalid transaction_amount',
            'error': 'bad_request',
            'status': 400
        }
        mock_post.return_value = mock_response

        # Verificar que levanta exceção
        with self.assertRaises(MercadoPagoSubscriptionException) as context:
            self.mp_subs.create_plan(
                reason='Plano Inválido',
                auto_recurring={'frequency': 1}  # Faltando campos obrigatórios
            )

        self.assertIn('Invalid transaction_amount', str(context.exception))

    def test_sanitize_payload(self):
        """Testa sanitização de dados sensíveis."""
        payload = {
            'payer_email': 'teste@email.com',
            'card_token_id': 'abc123token',
            'card_number': '4111111111111111'
        }

        sanitized = self.mp_subs._sanitize_payload(payload)

        self.assertEqual(sanitized['payer_email'], 'teste@email.com')
        self.assertEqual(sanitized['card_token_id'], '***REDACTED***')
        self.assertEqual(sanitized['card_number'], '***REDACTED***')


if __name__ == '__main__':
    unittest.main()
