"""
Service Layer para Assinaturas Recorrentes do Mercado Pago.

Este módulo implementa a integração com a API de Subscriptions do Mercado Pago,
permitindo criar e gerenciar planos de assinatura e assinaturas de clientes.

Endpoints utilizados:
- POST /preapproval_plan - Criar plano de assinatura
- PUT /preapproval_plan/{id} - Atualizar plano
- GET /preapproval_plan/{id} - Buscar plano
- GET /preapproval_plan/search - Buscar planos
- POST /preapproval - Criar assinatura
- GET /preapproval/{id} - Buscar assinatura
- PUT /preapproval/{id} - Atualizar assinatura (pausar/cancelar)
- GET /preapproval/search - Buscar assinaturas

Documentação oficial:
https://www.mercadopago.com.br/developers/pt/docs/subscriptions/integration-api

Autor: Sistema de Assinaturas Django + MP
Versão: 1.0
"""

import uuid
import logging
import requests
from typing import Dict, Optional, List
from decouple import config
from django.core.cache import cache

logger = logging.getLogger('subscriptions')


class MercadoPagoSubscriptionException(Exception):
    """
    Exceção base para erros de Assinaturas do Mercado Pago.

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
        return f"MercadoPago Subscription Error [{self.status_code}]: {self.message}"


class MercadoPagoSubscriptions:
    """
    Service Layer para Assinaturas Recorrentes do Mercado Pago.

    Esta classe implementa todos os métodos necessários para gerenciar
    assinaturas recorrentes via Mercado Pago, incluindo:
    - Criação e gestão de planos de assinatura
    - Criação de assinaturas de clientes
    - Pausar, cancelar e retomar assinaturas
    - Consultas e buscas
    - Processamento de webhooks

    Recursos implementados:
    - Idempotência (X-Idempotency-Key)
    - Logging detalhado
    - Cache para consultas
    - Tratamento robusto de erros
    - Sanitização de dados sensíveis

    Example:
        >>> mp_subs = MercadoPagoSubscriptions()
        >>> plan = mp_subs.create_plan(
        ...     reason="Plano Premium",
        ...     auto_recurring={
        ...         "frequency": 1,
        ...         "frequency_type": "months",
        ...         "transaction_amount": 99.90,
        ...         "currency_id": "BRL"
        ...     }
        ... )
        >>> print(plan['id'])  # '2c938084726fca480172750000000000'
    """

    BASE_URL = config('MP_BASE_API_URL', default='https://api.mercadopago.com')
    CACHE_TIMEOUT = 300  # 5 minutos

    def __init__(self, access_token: Optional[str] = None):
        """
        Inicializa o service de Assinaturas do Mercado Pago.

        Args:
            access_token: Token de acesso (opcional, usa .env se não fornecido)

        Raises:
            ValueError: Se o token não for configurado
        """
        self.__access_token = access_token or config('MP_ACCESS_TOKEN')

        if not self.__access_token:
            raise ValueError("MP_ACCESS_TOKEN não configurado no .env")

        self.__is_sandbox = self.__access_token.startswith('TEST-')

        self.__headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {self.__access_token}',
        }

        if self.__is_sandbox:
            self.__headers['X-scope'] = 'stage'

        logger.info("MercadoPagoSubscriptions service inicializado")

    # ==================== TOKENIZAÇÃO (FALLBACK) ====================
    def create_card_token_via_payments(self, card_data: dict) -> str:
        """Cria um card_token usando o endpoint de pagamentos (/v1/card_tokens).

        Contexto: Em alguns cenários a SDK v2 (mp.fields.createCardToken) gera
        um token não aceito pelo endpoint /preapproval resultando em 404
        'Card token service not found'. Este método faz a tokenização direta
        usando o mesmo fluxo de pagamentos (que sabemos funcionar no app
        `payments`) e retorna o id para ser usado como card_token_id.

        Args:
            card_data: dict com os campos necessários:
                - card_number
                - expiration_month
                - expiration_year (YYYY)
                - security_code
                - cardholder: { name }
                - identification: { type, number }

        Returns:
            str: card token id

        Raises:
            MercadoPagoSubscriptionException: Em caso de falha
        """
        url = f"{self.BASE_URL}/v1/card_tokens"
        headers = self.__headers.copy()
        logger.info("[FALLBACK] Tokenizando cartão via /v1/card_tokens para assinatura")
        safe = self._sanitize_payload(card_data)
        logger.debug(f"[FALLBACK] Payload card token (sanitizado): {safe}")
        try:
            resp = requests.post(url, json=card_data, headers=headers, timeout=30)
            try:
                data = resp.json()
            except ValueError:
                data = {'raw_response': resp.text}

            if resp.status_code != 200 and resp.status_code != 201:
                msg = self._parse_error_message(data)
                logger.error(f"[FALLBACK] Erro ao tokenizar cartão: {resp.status_code} - {msg}")
                raise MercadoPagoSubscriptionException(msg, status_code=resp.status_code, response_data=data)

            token_id = data.get('id')
            if not token_id:
                raise MercadoPagoSubscriptionException('Resposta sem id de token', response_data=data)
            logger.info(f"[FALLBACK] Token criado com sucesso: {token_id[:10]}...")
            return token_id
        except requests.RequestException as e:
            logger.error(f"[FALLBACK] Erro de rede ao tokenizar: {e}")
            raise MercadoPagoSubscriptionException(f"Erro de rede ao tokenizar cartão: {e}")

    # ==================== CUSTOMER / CARD (para assinaturas) ====================
    def create_customer(self, email: str, identification: Optional[dict] = None) -> dict:
        """Cria (ou retorna) um customer no MP.

        Args:
            email: Email do pagador
            identification: {'type': 'CPF', 'number': '...'} opcional

        Returns:
            dict: customer criado
        """
        url = f"{self.BASE_URL}/v1/customers"
        payload = {'email': email}
        if identification:
            payload['identification'] = identification
        logger.info(f"[CUSTOMER] Criando/obtendo customer para {email}")
        try:
            resp = requests.post(url, json=payload, headers=self.__headers, timeout=30)
            data = resp.json() if resp.content else {}
            if resp.status_code not in (200, 201):
                msg = self._parse_error_message(data)
                raise MercadoPagoSubscriptionException(msg, status_code=resp.status_code, response_data=data)
            return data
        except requests.RequestException as e:
            raise MercadoPagoSubscriptionException(f"Erro de rede ao criar customer: {e}")

    def add_card_to_customer(self, customer_id: str, card_token_id: str) -> dict:
        """Adiciona um cartão tokenizado a um customer e retorna o card_id.

        Args:
            customer_id: ID do customer
            card_token_id: token gerado via SDK ou fallback

        Returns:
            dict: dados do cartão salvo (contém 'id')
        """
        url = f"{self.BASE_URL}/v1/customers/{customer_id}/cards"
        payload = {'token': card_token_id}
        logger.info(f"[CUSTOMER] Adicionando cartão ao customer {customer_id}")
        try:
            resp = requests.post(url, json=payload, headers=self.__headers, timeout=30)
            data = resp.json() if resp.content else {}
            if resp.status_code not in (200, 201):
                msg = self._parse_error_message(data)
                raise MercadoPagoSubscriptionException(msg, status_code=resp.status_code, response_data=data)
            return data
        except requests.RequestException as e:
            raise MercadoPagoSubscriptionException(f"Erro de rede ao adicionar cartão: {e}")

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
            path: Endpoint da API (ex: '/preapproval_plan')
            payload: Dados a serem enviados

        Returns:
            dict: Resposta da API parseada como JSON

        Raises:
            MercadoPagoSubscriptionException: Em caso de erro na requisição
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
                logger.error(f"❌ Erro MP Subscriptions {response.status_code}: {error_message}")
                logger.error(f"[DEBUG] URL chamada: {url}")
                logger.error(f"[DEBUG] Headers: Authorization=Bearer *****, X-Idempotency-Key={idempotency_key[:8]}...")
                logger.error(f"[DEBUG] Payload sanitizado: {self._sanitize_payload(payload)}")
                logger.error(f"[DEBUG] Resposta completa do MP: {response_data}")

                # Logs específicos para erro 404 (card token não encontrado)
                if response.status_code == 404:
                    if 'card token' in str(response_data).lower():
                        logger.error(
                            "[ANÁLISE 404] Erro relacionado a CARD TOKEN. Possíveis causas:\n"
                            "  1. Token expirado (validade: 7 dias)\n"
                            "  2. Token já usado (tokens são de uso único)\n"
                            "  3. Token inválido ou incompatível com endpoint /preapproval\n"
                            "  4. Token gerado para pagamentos únicos em vez de assinaturas"
                        )
                    elif 'preapproval_plan' in str(response_data).lower():
                        logger.error(
                            "[ANÁLISE 404] Erro relacionado a PLANO. Possíveis causas:\n"
                            "  1. preapproval_plan_id não existe no Mercado Pago\n"
                            "  2. Plano foi deletado ou está inativo"
                        )

                raise MercadoPagoSubscriptionException(
                    message=error_message,
                    status_code=response.status_code,
                    response_data=response_data
                )

            logger.info("✅ Requisição bem-sucedida")
            logger.debug(f"[DEBUG] Resposta do MP: {response_data}")
            return response_data

        except requests.exceptions.Timeout:
            logger.error("Timeout na requisição ao Mercado Pago")
            raise MercadoPagoSubscriptionException("Timeout ao conectar com Mercado Pago")

        except requests.exceptions.RequestException as e:
            logger.error(f"Erro de rede: {str(e)}")
            raise MercadoPagoSubscriptionException(f"Erro de rede: {str(e)}")

    def __get(self, path: str, use_cache: bool = True) -> dict:
        """
        Método privado para fazer requisições GET à API do Mercado Pago.

        Implementa cache opcional para reduzir chamadas repetidas.

        Args:
            path: Endpoint da API (ex: '/preapproval_plan/123')
            use_cache: Se deve usar cache (padrão: True)

        Returns:
            dict: Resposta da API parseada como JSON

        Raises:
            MercadoPagoSubscriptionException: Em caso de erro na requisição
        """
        cache_key = f'mp_subscription_get_{path}'

        if use_cache:
            cached_response = cache.get(cache_key)
            if cached_response:
                logger.info(f"Cache hit: {path}")
                return cached_response

        url = f'{self.BASE_URL}{path}'
        logger.info(f"GET {path}")

        try:
            response = requests.get(
                url=url,
                headers=self.__headers,
                timeout=30
            )

            logger.info(f"Response: {response.status_code}")

            try:
                response_data = response.json()
            except ValueError:
                response_data = {'raw_response': response.text}

            if not response.ok:
                error_message = self._parse_error_message(response_data)
                logger.error(f"Erro MP Subscriptions {response.status_code}: {error_message}")

                raise MercadoPagoSubscriptionException(
                    message=error_message,
                    status_code=response.status_code,
                    response_data=response_data
                )

            if use_cache:
                cache.set(cache_key, response_data, self.CACHE_TIMEOUT)
                logger.debug(f"Resposta armazenada em cache: {cache_key}")

            return response_data

        except requests.exceptions.Timeout:
            logger.error("Timeout na requisição ao Mercado Pago")
            raise MercadoPagoSubscriptionException("Timeout ao conectar com Mercado Pago")

        except requests.exceptions.RequestException as e:
            logger.error(f"Erro de rede: {str(e)}")
            raise MercadoPagoSubscriptionException(f"Erro de rede: {str(e)}")

    def __put(self, path: str, payload: dict) -> dict:
        """
        Método privado para fazer requisições PUT à API do Mercado Pago.

        Usado para atualizar recursos existentes (planos, assinaturas).

        Args:
            path: Endpoint da API (ex: '/preapproval/123')
            payload: Dados a serem enviados

        Returns:
            dict: Resposta da API parseada como JSON

        Raises:
            MercadoPagoSubscriptionException: Em caso de erro na requisição
        """
        url = f'{self.BASE_URL}{path}'
        logger.info(f"PUT {path}")
        logger.debug(f"Payload: {self._sanitize_payload(payload)}")

        try:
            response = requests.put(
                url=url,
                json=payload,
                headers=self.__headers,
                timeout=30
            )

            logger.info(f"Response: {response.status_code}")

            try:
                response_data = response.json()
            except ValueError:
                response_data = {'raw_response': response.text}

            if not response.ok:
                error_message = self._parse_error_message(response_data)
                logger.error(f"Erro MP Subscriptions {response.status_code}: {error_message}")

                raise MercadoPagoSubscriptionException(
                    message=error_message,
                    status_code=response.status_code,
                    response_data=response_data
                )

            # Invalidar cache ao atualizar
            cache_key = f'mp_subscription_get_{path}'
            cache.delete(cache_key)
            logger.debug(f"Cache invalidado: {cache_key}")

            return response_data

        except requests.exceptions.Timeout:
            logger.error("Timeout na requisição ao Mercado Pago")
            raise MercadoPagoSubscriptionException("Timeout ao conectar com Mercado Pago")

        except requests.exceptions.RequestException as e:
            logger.error(f"Erro de rede: {str(e)}")
            raise MercadoPagoSubscriptionException(f"Erro de rede: {str(e)}")

    def _sanitize_payload(self, payload: dict) -> dict:
        """
        Remove dados sensíveis do payload para logging seguro.

        Args:
            payload: Payload original

        Returns:
            dict: Payload sanitizado
        """
        sanitized = payload.copy()

        sensitive_fields = [
            'card_token_id',
            'token',
            'security_code',
            'card_number',
        ]

        for field in sensitive_fields:
            if field in sanitized:
                sanitized[field] = '***REDACTED***'

        return sanitized

    def _parse_error_message(self, response_data: dict) -> str:
        """
        Extrai mensagem de erro legível da resposta do Mercado Pago.

        Args:
            response_data: Resposta da API

        Returns:
            str: Mensagem de erro formatada
        """
        # Formato 1: {"message": "...", "error": "...", "status": 400}
        if 'message' in response_data:
            return response_data['message']

        # Formato 2: {"cause": [{"code": "...", "description": "..."}]}
        if 'cause' in response_data and response_data['cause']:
            causes = response_data['cause']
            if isinstance(causes, list) and len(causes) > 0:
                first_cause = causes[0]
                return f"{first_cause.get('code', 'error')}: {first_cause.get('description', 'Erro desconhecido')}"

        # Formato 3: {"error": "..."}
        if 'error' in response_data:
            return str(response_data['error'])

        return "Erro desconhecido ao processar requisição"

    # ==================== MÉTODOS DE PLANOS ====================

    def create_plan(
        self,
        reason: str,
        auto_recurring: dict,
        back_url: Optional[str] = None,
        **kwargs
    ) -> dict:
        """
        Cria um plano de assinatura no Mercado Pago.

        Args:
            reason: Nome/descrição do plano (ex: "Plano Premium Mensal")
            auto_recurring: Configurações de recorrência:
                - frequency (int): Frequência (1, 2, 3...)
                - frequency_type (str): Tipo ('days', 'months', 'years')
                - transaction_amount (float): Valor da cobrança
                - currency_id (str): Moeda (BRL, USD...)
                - repetitions (int, opcional): Número de cobranças (null = infinito)
                - billing_day (int, opcional): Dia da cobrança (1-28)
                - billing_day_proportional (bool, opcional): Cobrança proporcional
                - free_trial (dict, opcional): Trial gratuito
                    - frequency (int): Duração
                    - frequency_type (str): Tipo ('days', 'months')
            back_url: URL de retorno após sucesso
            **kwargs: Outros parâmetros opcionais

        Returns:
            dict: Resposta da API com o plano criado contendo:
                - id (str): ID do plano no MP
                - status (str): Status do plano ('active')
                - reason (str): Nome do plano
                - auto_recurring (dict): Configurações
                - init_point (str): URL para checkout

        Raises:
            MercadoPagoSubscriptionException: Em caso de erro

        Example:
            >>> plan = mp_subs.create_plan(
            ...     reason="Plano Premium",
            ...     auto_recurring={
            ...         "frequency": 1,
            ...         "frequency_type": "months",
            ...         "transaction_amount": 99.90,
            ...         "currency_id": "BRL",
            ...         "free_trial": {
            ...             "frequency": 7,
            ...             "frequency_type": "days"
            ...         }
            ...     },
            ...     back_url="https://seusite.com/sucesso"
            ... )
        """
        logger.info(f"Criando plano: {reason}")

        payload = {
            'reason': reason,
            'auto_recurring': auto_recurring,
        }

        if back_url:
            payload['back_url'] = back_url

        # Adicionar outros parâmetros opcionais
        payload.update(kwargs)

        result = self.__post('/preapproval_plan', payload)
        logger.info(f"Plano criado com sucesso. ID: {result.get('id')}")

        return result

    def update_plan(self, plan_id: str, **kwargs) -> dict:
        """
        Atualiza um plano de assinatura existente.

        Campos atualizáveis:
        - reason: Nome do plano
        - auto_recurring.transaction_amount: Valor
        - back_url: URL de retorno
        - status: 'active' ou 'inactive'

        Args:
            plan_id: ID do plano no Mercado Pago
            **kwargs: Campos a serem atualizados

        Returns:
            dict: Plano atualizado

        Raises:
            MercadoPagoSubscriptionException: Em caso de erro

        Example:
            >>> mp_subs.update_plan(
            ...     plan_id="2c938084726fca480172750000000000",
            ...     auto_recurring={"transaction_amount": 149.90}
            ... )
        """
        logger.info(f"Atualizando plano: {plan_id}")

        result = self.__put(f'/preapproval_plan/{plan_id}', kwargs)
        logger.info(f"Plano {plan_id} atualizado com sucesso")

        return result

    def get_plan(self, plan_id: str, use_cache: bool = True) -> dict:
        """
        Busca detalhes de um plano de assinatura.

        Args:
            plan_id: ID do plano no Mercado Pago
            use_cache: Se deve usar cache (padrão: True)

        Returns:
            dict: Dados do plano

        Raises:
            MercadoPagoSubscriptionException: Em caso de erro

        Example:
            >>> plan = mp_subs.get_plan("2c938084726fca480172750000000000")
            >>> print(plan['reason'])  # "Plano Premium"
        """
        logger.info(f"Buscando plano: {plan_id}")

        result = self.__get(f'/preapproval_plan/{plan_id}', use_cache=use_cache)
        logger.info(f"Plano {plan_id} encontrado")

        return result

    # ==================== MÉTODOS DE ASSINATURAS ====================

    def create_subscription(
        self,
        preapproval_plan_id: str,
        payer_email: str,
        card_token_id: Optional[str] = None,
        external_reference: Optional[str] = None,
        back_url: Optional[str] = None,
        card_id: Optional[str] = None,
        **kwargs
    ) -> dict:
        """
        Cria uma assinatura de cliente a um plano.

        Conforme documentação oficial:
        - docs/subscriptions-associated-plan.pt.md
        - docs/subscription-no-associated-plan-authorized-payments.pt.md

        Args:
            preapproval_plan_id: ID do plano (criado com create_plan)
            payer_email: Email do cliente
            card_token_id: Token do cartão (obtido via SDK frontend mp.fields.createCardToken)
            card_id: ID de cartão salvo no customer (use_customer_flow)
            external_reference: Referência única do sistema (UUID recomendado)
            back_url: URL de retorno após sucesso
            **kwargs: Outros parâmetros obrigatórios:
                - reason: Descrição da assinatura
                - auto_recurring: dict com frequency, frequency_type, start_date, transaction_amount, currency_id

        Returns:
            dict: Assinatura criada contendo:
                - id (str): preapproval_id (ID da assinatura)
                - status (str): 'pending', 'authorized', 'paused', 'cancelled'
                - payer_email (str): Email do cliente
                - preapproval_plan_id (str): ID do plano
                - next_payment_date (str): Próxima cobrança
                - auto_recurring (dict): Dados de recorrência

        Raises:
            MercadoPagoSubscriptionException: Em caso de erro

        Example:
            >>> subscription = mp_subs.create_subscription(
            ...     preapproval_plan_id="2c938084726fca480172750000000000",
            ...     payer_email="test_user@testuser.com",
            ...     card_token_id="abc123token",
            ...     external_reference=str(uuid.uuid4()),
            ...     back_url="https://seusite.com/sucesso",
            ...     reason="Plano Premium",
            ...     auto_recurring={
            ...         "frequency": 1,
            ...         "frequency_type": "months",
            ...         "start_date": "2025-10-03T10:00:00.000Z",
            ...         "transaction_amount": 99.90,
            ...         "currency_id": "BRL"
            ...     }
            ... )
            >>> print(subscription['id'])  # ID da assinatura
        """
        logger.info(f"Criando assinatura para plano: {preapproval_plan_id}")

        if not external_reference:
            external_reference = str(uuid.uuid4())

        # Validar parâmetros obrigatórios
        if 'reason' not in kwargs:
            raise MercadoPagoSubscriptionException('Parâmetro "reason" é obrigatório')
        if 'auto_recurring' not in kwargs:
            raise MercadoPagoSubscriptionException('Parâmetro "auto_recurring" é obrigatório')
        if not card_token_id and not card_id:
            raise MercadoPagoSubscriptionException('Parâmetro "card_token_id" ou "card_id" é obrigatório')

        # Estrutura do payload conforme documentação oficial
        # Ordem dos campos conforme docs/subscriptions-associated-plan.pt.md:69-92
        payload = {
            'preapproval_plan_id': preapproval_plan_id,
            'reason': kwargs.pop('reason'),
            'external_reference': external_reference,
            'payer_email': payer_email,
            'auto_recurring': kwargs.pop('auto_recurring'),
            'status': 'authorized',  # Conforme docs, status deve ser 'authorized'
        }

        if card_id:
            payload['card_id'] = card_id
        else:
            payload['card_token_id'] = card_token_id

        # Adicionar back_url se fornecido
        if back_url:
            payload['back_url'] = back_url

        # Adicionar outros parâmetros opcionais restantes
        payload.update(kwargs)

        # DEBUG: log detalhado antes do POST (sanitizado)
        debug_payload = self._sanitize_payload(payload)
        logger.info(f"[CREATE_SUBSCRIPTION] Payload preapproval (sanitizado): {debug_payload}")

        try:
            result = self.__post('/preapproval', payload)
        except MercadoPagoSubscriptionException as e:
            # Logar detalhe adicional quando erro for relacionado a card token
            if e.status_code == 404 and 'card token' in str(e).lower():
                logger.error(
                    "[DEBUG SUBS] 404 ao criar assinatura: possível incompatibilidade do token. "
                    "Verifique se o token foi gerado corretamente via mp.fields.createCardToken()"
                )
            raise

        logger.info(f"Assinatura criada com sucesso. ID: {result.get('id')}")

        return result

    def get_subscription(self, subscription_id: str, use_cache: bool = False) -> dict:
        """
        Busca detalhes de uma assinatura.

        Args:
            subscription_id: preapproval_id da assinatura
            use_cache: Se deve usar cache (padrão: False, pois status muda)

        Returns:
            dict: Dados da assinatura contendo:
                - id: ID da assinatura
                - status: Status atual
                - payer_email: Email do cliente
                - next_payment_date: Próxima cobrança
                - summarized.charged_amount: Total cobrado
                - summarized.pending_charge_amount: Pendente
                - last_modified: Última modificação

        Raises:
            MercadoPagoSubscriptionException: Em caso de erro

        Example:
            >>> sub = mp_subs.get_subscription("2c938084726fca480172750000000001")
            >>> print(sub['status'])  # 'authorized'
        """
        logger.info(f"Buscando assinatura: {subscription_id}")

        result = self.__get(f'/preapproval/{subscription_id}', use_cache=use_cache)
        logger.info(f"Assinatura {subscription_id} encontrada. Status: {result.get('status')}")

        return result

    def pause_subscription(self, subscription_id: str) -> dict:
        """
        Pausa uma assinatura ativa.

        Ao pausar, as cobranças são suspensas temporariamente.
        Use resume_subscription() para reativar.

        Args:
            subscription_id: preapproval_id da assinatura

        Returns:
            dict: Assinatura atualizada com status 'paused'

        Raises:
            MercadoPagoSubscriptionException: Em caso de erro

        Example:
            >>> mp_subs.pause_subscription("2c938084726fca480172750000000001")
        """
        logger.info(f"Pausando assinatura: {subscription_id}")

        result = self.__put(
            f'/preapproval/{subscription_id}',
            {'status': 'paused'}
        )

        logger.info(f"Assinatura {subscription_id} pausada com sucesso")
        return result

    def resume_subscription(self, subscription_id: str) -> dict:
        """
        Retoma uma assinatura pausada.

        Args:
            subscription_id: preapproval_id da assinatura

        Returns:
            dict: Assinatura atualizada com status 'authorized'

        Raises:
            MercadoPagoSubscriptionException: Em caso de erro

        Example:
            >>> mp_subs.resume_subscription("2c938084726fca480172750000000001")
        """
        logger.info(f"Retomando assinatura: {subscription_id}")

        result = self.__put(
            f'/preapproval/{subscription_id}',
            {'status': 'authorized'}
        )

        logger.info(f"Assinatura {subscription_id} retomada com sucesso")
        return result

    def cancel_subscription(self, subscription_id: str) -> dict:
        """
        Cancela permanentemente uma assinatura.

        ATENÇÃO: Esta ação é irreversível.
        Após cancelar, não é possível reativar a assinatura.

        Args:
            subscription_id: preapproval_id da assinatura

        Returns:
            dict: Assinatura atualizada com status 'cancelled'

        Raises:
            MercadoPagoSubscriptionException: Em caso de erro

        Example:
            >>> mp_subs.cancel_subscription("2c938084726fca480172750000000001")
        """
        logger.info(f"Cancelando assinatura: {subscription_id}")

        result = self.__put(
            f'/preapproval/{subscription_id}',
            {'status': 'cancelled'}
        )

        logger.info(f"Assinatura {subscription_id} cancelada permanentemente")
        return result

    def search_subscriptions(
        self,
        payer_email: Optional[str] = None,
        preapproval_plan_id: Optional[str] = None,
        status: Optional[str] = None,
        external_reference: Optional[str] = None,
        limit: int = 30,
        offset: int = 0
    ) -> dict:
        """
        Busca assinaturas por filtros.

        Args:
            payer_email: Filtrar por email do cliente
            preapproval_plan_id: Filtrar por plano
            status: Filtrar por status ('authorized', 'paused', 'cancelled', etc)
            external_reference: Filtrar por referência externa
            limit: Número de resultados (máx 100)
            offset: Offset para paginação

        Returns:
            dict: Resultado da busca contendo:
                - results: Lista de assinaturas
                - paging: Informações de paginação
                    - total: Total de resultados
                    - limit: Limite por página
                    - offset: Offset atual

        Raises:
            MercadoPagoSubscriptionException: Em caso de erro

        Example:
            >>> result = mp_subs.search_subscriptions(
            ...     payer_email="cliente@email.com",
            ...     status="authorized"
            ... )
            >>> for sub in result['results']:
            ...     print(sub['id'], sub['status'])
        """
        logger.info(f"Buscando assinaturas com filtros")

        # Construir query string
        params = []

        if payer_email:
            params.append(f'payer_email={payer_email}')

        if preapproval_plan_id:
            params.append(f'preapproval_plan_id={preapproval_plan_id}')

        if status:
            params.append(f'status={status}')

        if external_reference:
            params.append(f'external_reference={external_reference}')

        params.append(f'limit={limit}')
        params.append(f'offset={offset}')

        query_string = '&'.join(params)
        path = f'/preapproval/search?{query_string}'

        result = self.__get(path, use_cache=False)
        total = result.get('paging', {}).get('total', 0)
        logger.info(f"Busca concluída. {total} resultado(s) encontrado(s)")

        return result
