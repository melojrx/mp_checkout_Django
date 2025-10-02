"""
Service Layer para integração com API do Mercado Pago.

Este módulo implementa a camada de serviço seguindo os princípios SOLID:
- Single Responsibility: Cada método tem uma responsabilidade única
- Open/Closed: Facilmente extensível para novos métodos de pagamento
- Liskov Substitution: Pode ser substituído por subclasses
- Interface Segregation: Interface clara e coesa
- Dependency Inversion: Depende de abstrações (config)

Autor: Template para projetos Django
Versão: 2.0
"""

import uuid
import logging
import requests
from typing import Dict, Optional
from decouple import config
from django.core.cache import cache

logger = logging.getLogger('payments')


class MercadoPagoException(Exception):
    """
    Exceção base para erros do Mercado Pago.

    Attributes:
        message (str): Mensagem de erro legível
        status_code (int): Código HTTP do erro
        response_data (dict): Dados completos da resposta de erro
    """

    def __init__(self, message: str, status_code: int = None, response_data: dict = None):
        self.message = message
        self.status_code = status_code
        self.response_data = response_data or {}
        super().__init__(self.message)

    def __str__(self):
        return f"MercadoPago Error [{self.status_code}]: {self.message}"


class MercadoPago:
    """
    Service Layer para integração com API do Mercado Pago.

    Esta classe implementa todos os métodos necessários para processar
    pagamentos via Mercado Pago, incluindo:
    - Pagamento com Cartão de Crédito (com tokenização)
    - Pagamento via PIX
    - Pagamento via Boleto
    - Consulta de status
    - Estornos (refunds)

    Recursos implementados:
    - Idempotência (X-Idempotency-Key)
    - Logging detalhado
    - Cache para consultas
    - Tratamento robusto de erros
    - Sanitização de dados sensíveis

    Example:
        >>> mp = MercadoPago()
        >>> result = mp.pay_with_pix(
        ...     amount=100.00,
        ...     description="Produto X",
        ...     payer={'email': 'user@email.com', 'identification': {...}}
        ... )
        >>> print(result['status'])  # 'pending'
    """

    BASE_URL = config('MP_BASE_API_URL', default='https://api.mercadopago.com')
    CACHE_TIMEOUT = 300  # 5 minutos

    def __init__(self, access_token: Optional[str] = None):
        """
        Inicializa o service do Mercado Pago.

        Args:
            access_token: Token de acesso (opcional, usa .env se não fornecido)

        Raises:
            ValueError: Se o token não for configurado
        """
        self.__access_token = access_token or config('MP_ACCESS_TOKEN')

        if not self.__access_token:
            raise ValueError("MP_ACCESS_TOKEN não configurado no .env")

        self.__headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {self.__access_token}',
        }

        logger.info("MercadoPago service inicializado")

    def __post(self, path: str, payload: dict) -> dict:
        """
        Método privado para fazer requisições POST à API do Mercado Pago.

        Implementa:
        - Idempotência via X-Idempotency-Key
        - Timeout de 30 segundos
        - Tratamento robusto de erros HTTP
        - Logging detalhado
        - Sanitização de dados sensíveis

        Args:
            path: Endpoint da API (ex: '/v1/payments')
            payload: Dados a serem enviados

        Returns:
            dict: Resposta da API parseada como JSON

        Raises:
            MercadoPagoException: Em caso de erro na requisição
        """
        url = f'{self.BASE_URL}{path}'
        idempotency_key = str(uuid.uuid4())

        headers = {
            **self.__headers,
            'X-Idempotency-Key': idempotency_key
        }

        logger.info(f"POST {path} - Idempotency: {idempotency_key[:8]}...")
        logger.debug(f"Payload: {self._sanitize_payload(payload)}")

        try:
            response = requests.post(
                url=url,
                json=payload,
                headers=headers,
                timeout=30
            )

            logger.info(f"Response: {response.status_code}")

            # Tentar parsear JSON mesmo em caso de erro
            try:
                response_data = response.json()
            except ValueError:
                response_data = {'raw_response': response.text}

            # Verificar erros HTTP
            if not response.ok:
                error_message = self._parse_error_message(response_data)
                logger.error(f"Erro MP {response.status_code}: {error_message}")

                raise MercadoPagoException(
                    message=error_message,
                    status_code=response.status_code,
                    response_data=response_data
                )

            logger.info("Requisição concluída com sucesso")
            return response_data

        except requests.Timeout:
            logger.error("Timeout na requisição ao Mercado Pago")
            raise MercadoPagoException(
                message="Timeout ao conectar com Mercado Pago",
                status_code=504
            )
        except requests.ConnectionError as e:
            logger.error(f"Erro de conexão: {str(e)}")
            raise MercadoPagoException(
                message="Erro de conexão com Mercado Pago",
                status_code=503
            )
        except MercadoPagoException:
            raise
        except Exception as e:
            logger.exception(f"Erro inesperado: {str(e)}")
            raise MercadoPagoException(
                message=f"Erro inesperado: {str(e)}",
                status_code=500
            )

    def __get(self, path: str) -> dict:
        """
        Método privado para fazer requisições GET à API do Mercado Pago.

        Args:
            path: Endpoint da API

        Returns:
            dict: Resposta da API

        Raises:
            MercadoPagoException: Em caso de erro
        """
        url = f'{self.BASE_URL}{path}'

        logger.info(f"GET {path}")

        try:
            response = requests.get(
                url=url,
                headers=self.__headers,
                timeout=30
            )

            response_data = response.json()

            if not response.ok:
                error_message = self._parse_error_message(response_data)
                raise MercadoPagoException(
                    message=error_message,
                    status_code=response.status_code,
                    response_data=response_data
                )

            return response_data

        except requests.RequestException as e:
            logger.exception(f"Erro na requisição GET: {str(e)}")
            raise MercadoPagoException(
                message=f"Erro ao consultar Mercado Pago: {str(e)}",
                status_code=500
            )

    def __get_card_token(self, card_data: dict) -> str:
        """
        Tokeniza os dados do cartão de crédito.

        O Mercado Pago requer tokenização para PCI compliance.
        Nunca armazene dados de cartão no servidor.

        Args:
            card_data: Dados do cartão (número, CVV, etc)

        Returns:
            str: Token do cartão

        Raises:
            MercadoPagoException: Se falhar a tokenização
        """
        logger.info("Tokenizando cartão de crédito")
        response = self.__post('/v1/card_tokens', card_data)
        token = response.get('id')

        if not token:
            raise MercadoPagoException(
                message="Falha ao tokenizar cartão",
                response_data=response
            )

        logger.info(f"Cartão tokenizado: {token[:10]}...")
        return token

    def __create_payment(self, payment_payload: dict) -> dict:
        """
        Cria um pagamento no Mercado Pago.

        Args:
            payment_payload: Dados do pagamento

        Returns:
            dict: Resposta completa da criação do pagamento
        """
        logger.info("Criando pagamento no Mercado Pago")
        return self.__post('/v1/payments', payment_payload)

    @staticmethod
    def _sanitize_payload(payload: dict) -> dict:
        """
        Remove informações sensíveis do payload para logging seguro.

        Args:
            payload: Payload original

        Returns:
            dict: Payload sanitizado
        """
        import copy
        sanitized = copy.deepcopy(payload)

        # Campos sensíveis que devem ser redatados
        sensitive_fields = ['card_number', 'security_code', 'token']

        def redact_recursive(obj):
            if isinstance(obj, dict):
                for key, value in obj.items():
                    if key in sensitive_fields:
                        obj[key] = '***REDACTED***'
                    else:
                        redact_recursive(value)
            elif isinstance(obj, list):
                for item in obj:
                    redact_recursive(item)

        redact_recursive(sanitized)
        return sanitized

    @staticmethod
    def _parse_error_message(response_data: dict) -> str:
        """
        Extrai mensagem de erro da resposta do Mercado Pago.

        A API do MP retorna erros em formatos variados.
        Este método normaliza para uma mensagem legível.

        Args:
            response_data: Dados da resposta de erro

        Returns:
            str: Mensagem de erro formatada
        """
        if isinstance(response_data, dict):
            # Formato padrão de erro
            if 'message' in response_data:
                return response_data['message']

            # Erros detalhados
            if 'cause' in response_data:
                causes = response_data['cause']
                if isinstance(causes, list) and causes:
                    return causes[0].get('description', 'Erro no pagamento')

            # Status de pagamento rejeitado
            if 'status_detail' in response_data:
                return response_data['status_detail']

        return 'Erro ao processar pagamento'

    # ==================== MÉTODOS PÚBLICOS ====================

    def pay_with_card(
        self,
        amount: float,
        installments: int,
        description: str,
        card_data: dict,
        payer: dict,
        statement_descriptor: Optional[str] = None,
        capture: bool = True,
        payment_method_id: Optional[str] = None
    ) -> dict:
        """
        Processa pagamento com cartão de crédito.

        Args:
            amount: Valor do pagamento
            installments: Número de parcelas (1-12)
            description: Descrição do pagamento
            card_data: Dados do cartão {
                'card_number': str,
                'expiration_month': str,
                'expiration_year': str,
                'security_code': str,
                'cardholder': {
                    'name': str,
                    'identification': {'type': 'CPF', 'number': str}
                }
            }
            payer: Dados do pagador {
                'email': str,
                'identification': {'type': 'CPF', 'number': str}
            }
            statement_descriptor: Texto na fatura (opcional, máx 22 chars)
            capture: Se True, captura automaticamente (default: True)
            payment_method_id: ID do método (opcional, detectado automaticamente)

        Returns:
            dict: Resposta completa do Mercado Pago {
                'id': payment_id,
                'status': 'approved|pending|rejected',
                'status_detail': str,
                ...
            }

        Raises:
            ValueError: Se os parâmetros forem inválidos
            MercadoPagoException: Se o pagamento falhar

        Example:
            >>> mp = MercadoPago()
            >>> result = mp.pay_with_card(
            ...     amount=100.00,
            ...     installments=3,
            ...     description="Produto X",
            ...     card_data={...},
            ...     payer={...}
            ... )
        """
        logger.info(f"Pagamento cartão - R$ {amount:.2f} em {installments}x")

        # Validações
        if amount <= 0:
            raise ValueError("Valor deve ser maior que zero")

        if not 1 <= installments <= 12:
            raise ValueError("Parcelas deve estar entre 1 e 12")

        # Tokenizar cartão
        token = self.__get_card_token(card_data)

        # Montar payload
        payload = {
            'transaction_amount': float(amount),
            'token': token,
            'description': description,
            'installments': int(installments),
            'payment_method_id': payment_method_id or 'visa',  # Será detectado pelo MP
            'payer': payer,
            'capture': capture,
        }

        if statement_descriptor:
            payload['statement_descriptor'] = statement_descriptor[:22]

        # Criar pagamento
        result = self.__create_payment(payload)

        # Log do resultado
        status = result.get('status')
        payment_id = result.get('id')
        logger.info(f"Pagamento criado - ID: {payment_id}, Status: {status}")

        return result

    def pay_with_pix(
        self,
        amount: float,
        description: str,
        payer: dict,
        external_reference: Optional[str] = None
    ) -> dict:
        """
        Gera pagamento PIX.

        Args:
            amount: Valor do pagamento
            description: Descrição do pagamento
            payer: Dados do pagador {
                'email': str,
                'first_name': str (opcional),
                'last_name': str (opcional),
                'identification': {'type': 'CPF', 'number': str}
            }
            external_reference: Referência externa (opcional)

        Returns:
            dict: Resposta com QR Code {
                'id': payment_id,
                'status': 'pending',
                'point_of_interaction': {
                    'transaction_data': {
                        'qr_code': str,
                        'qr_code_base64': str,
                        'ticket_url': str
                    }
                }
            }

        Raises:
            ValueError: Se o valor for inválido
            MercadoPagoException: Se falhar ao gerar PIX
        """
        logger.info(f"Gerando PIX - R$ {amount:.2f}")

        if amount <= 0:
            raise ValueError("Valor deve ser maior que zero")

        payload = {
            'transaction_amount': float(amount),
            'description': description,
            'payment_method_id': 'pix',
            'payer': payer,
        }

        if external_reference:
            payload['external_reference'] = external_reference

        result = self.__create_payment(payload)

        payment_id = result.get('id')
        qr_code = result.get('point_of_interaction', {}).get('transaction_data', {}).get('qr_code')

        logger.info(f"PIX gerado - ID: {payment_id}, QR Code: {'Sim' if qr_code else 'Não'}")

        return result

    def pay_with_boleto(
        self,
        amount: float,
        description: str,
        payer: dict,
        external_reference: Optional[str] = None
    ) -> dict:
        """
        Gera boleto bancário.

        Args:
            amount: Valor do pagamento
            description: Descrição do pagamento
            payer: Dados completos do pagador {
                'email': str,
                'first_name': str,
                'last_name': str,
                'identification': {'type': 'CPF', 'number': str},
                'address': {
                    'zip_code': str,
                    'street_name': str,
                    'street_number': str,
                    'neighborhood': str,
                    'city': str,
                    'federal_unit': str (UF)
                }
            }
            external_reference: Referência externa (opcional)

        Returns:
            dict: Resposta com dados do boleto {
                'id': payment_id,
                'status': 'pending',
                'transaction_details': {
                    'external_resource_url': str (URL do boleto)
                }
            }

        Raises:
            ValueError: Se dados obrigatórios estiverem ausentes
            MercadoPagoException: Se falhar ao gerar boleto
        """
        logger.info(f"Gerando Boleto - R$ {amount:.2f}")

        if amount <= 0:
            raise ValueError("Valor deve ser maior que zero")

        # Validar dados obrigatórios
        required_fields = ['email', 'first_name', 'last_name', 'identification', 'address']
        for field in required_fields:
            if field not in payer:
                raise ValueError(f"Campo obrigatório ausente: payer.{field}")

        payload = {
            'transaction_amount': float(amount),
            'description': description,
            'payment_method_id': 'bolbradesco',
            'payer': payer,
        }

        if external_reference:
            payload['external_reference'] = external_reference

        result = self.__create_payment(payload)

        payment_id = result.get('id')
        boleto_url = result.get('transaction_details', {}).get('external_resource_url')

        logger.info(f"Boleto gerado - ID: {payment_id}, URL: {boleto_url}")

        return result

    def get_payment_status(self, payment_id: str) -> dict:
        """
        Consulta o status de um pagamento.

        Implementa cache para reduzir chamadas à API (5 minutos).

        Args:
            payment_id: ID do pagamento no Mercado Pago

        Returns:
            dict: Informações completas do pagamento

        Raises:
            MercadoPagoException: Se falhar a consulta
        """
        cache_key = f'mp_payment_{payment_id}'

        # Tentar pegar do cache
        cached = cache.get(cache_key)
        if cached:
            logger.info(f"Status do pagamento {payment_id} recuperado do cache")
            return cached

        # Consultar API
        logger.info(f"Consultando status do pagamento {payment_id}")
        result = self.__get(f'/v1/payments/{payment_id}')

        # Cachear resultado
        cache.set(cache_key, result, self.CACHE_TIMEOUT)

        return result

    def refund_payment(self, payment_id: str, amount: Optional[float] = None) -> dict:
        """
        Estorna um pagamento (total ou parcial).

        Args:
            payment_id: ID do pagamento
            amount: Valor a estornar (None = estorno total)

        Returns:
            dict: Informações do estorno {
                'id': refund_id,
                'payment_id': payment_id,
                'amount': float,
                'status': 'approved',
                ...
            }

        Raises:
            MercadoPagoException: Se falhar o estorno
        """
        logger.info(f"Estorno - Payment ID: {payment_id}, Valor: {amount or 'Total'}")

        payload = {}
        if amount:
            payload['amount'] = float(amount)

        result = self.__post(f'/v1/payments/{payment_id}/refunds', payload)

        logger.info(f"Estorno criado - ID: {result.get('id')}")
        return result
