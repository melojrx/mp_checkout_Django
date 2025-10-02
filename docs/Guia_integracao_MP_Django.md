# Guia Completo: Integração Mercado Pago com Django Rest Framework

## 📋 Índice

1. [Visão Geral](#visão-geral)
2. [Estrutura do Projeto](#estrutura-do-projeto)
3. [Configuração Inicial](#configuração-inicial)
4. [Service Layer - MercadoPago](#service-layer)
5. [Models e Serializers](#models-e-serializers)
6. [Views e URLs](#views-e-urls)
7. [Frontend - Templates e JavaScript](#frontend)
8. [Tratamento de Erros](#tratamento-de-erros)
9. [Testes](#testes)
10. [Deploy e Produção](#deploy-e-produção)
11. [Troubleshooting](#troubleshooting)

---

## 🎯 Visão Geral

Este guia demonstra como integrar o Mercado Pago em um sistema Django utilizando Django Rest Framework (DRF) para o backend e Django Templates com Bootstrap para o frontend.

### Recursos Implementados

- ✅ Pagamento com Cartão de Crédito (com parcelamento)
- ✅ Pagamento via PIX (QR Code)
- ✅ Pagamento via Boleto Bancário
- ✅ Tratamento robusto de erros
- ✅ Idempotência nas requisições
- ✅ Logs detalhados
- ✅ Interface responsiva

### Referências Importantes

- **Documentação API**: https://www.mercadopago.com.br/developers/pt/reference
- **SDK Python**: https://github.com/mercadopago/sdk-python
- **Cartões de Teste**: https://www.mercadopago.com.br/developers/pt/docs/your-integrations/test/cards
- **Postman Collection**: https://documenter.getpostman.com/view/15366798/2sAXjKasp4

---

## 📁 Estrutura do Projeto

```
seu_projeto/
├── manage.py
├── config/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
│
├── payments/                    # App principal de pagamentos
│   ├── __init__.py
│   ├── admin.py
│   ├── apps.py
│   ├── models.py               # Models de Payment, Transaction
│   ├── serializers.py          # Serializers do DRF
│   ├── views.py                # Views do DRF
│   ├── urls.py                 # URLs do app
│   ├── services/               # Service Layer
│   │   ├── __init__.py
│   │   └── mercadopago.py     # Classe MercadoPago
│   ├── exceptions.py           # Exceções customizadas
│   └── tests/
│       ├── __init__.py
│       ├── test_services.py
│       └── test_views.py
│
├── templates/
│   ├── base.html
│   └── payments/
│       ├── checkout.html
│       └── success.html
│
├── static/
│   ├── css/
│   │   └── checkout.css
│   └── js/
│       └── checkout.js
│
└── requirements.txt
```

---

## ⚙️ Configuração Inicial

### 1. Instalar Dependências

```bash
# requirements.txt
Django==5.0.1
djangorestframework==3.14.0
python-decouple==3.8
requests==2.31.0
django-cors-headers==4.3.1
```

```bash
pip install -r requirements.txt
```

### 2. Configurar Variáveis de Ambiente

Crie um arquivo `.env` na raiz do projeto:

```env
# .env
SECRET_KEY=sua-secret-key-aqui
DEBUG=True

# Mercado Pago
MP_ACCESS_TOKEN=seu-access-token-aqui
MP_BASE_API_URL=https://api.mercadopago.com

# Para produção, use False
MP_SANDBOX_MODE=True
```

### 3. Configurar settings.py

```python
# config/settings.py
from decouple import config
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = config('SECRET_KEY')
DEBUG = config('DEBUG', default=False, cast=bool)

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Third party
    'rest_framework',
    'corsheaders',
    
    # Local apps
    'payments',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

# REST Framework
REST_FRAMEWORK = {
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'DEFAULT_PARSER_CLASSES': [
        'rest_framework.parsers.JSONParser',
    ],
    'EXCEPTION_HANDLER': 'payments.exceptions.custom_exception_handler',
}

# Templates
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

# Static files
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']

# Logging
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.FileHandler',
            'filename': BASE_DIR / 'logs' / 'mercadopago.log',
            'formatter': 'verbose',
        },
        'console': {
            'level': 'DEBUG',
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'loggers': {
        'payments': {
            'handlers': ['file', 'console'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}
```

---

## 🔧 Service Layer - MercadoPago

### payments/services/mercadopago.py

```python
import uuid
import logging
import requests
from typing import Dict, Optional
from decouple import config
from django.core.cache import cache

logger = logging.getLogger('payments')


class MercadoPagoException(Exception):
    """Exceção base para erros do Mercado Pago"""
    def __init__(self, message: str, status_code: int = None, response_data: dict = None):
        self.message = message
        self.status_code = status_code
        self.response_data = response_data
        super().__init__(self.message)


class MercadoPago:
    """
    Service Layer para integração com API do Mercado Pago.
    
    Métodos públicos:
        - pay_with_card: Processa pagamento com cartão de crédito
        - pay_with_pix: Gera QR Code PIX para pagamento
        - pay_with_boleto: Gera boleto bancário
        - get_payment_status: Consulta status de um pagamento
    """
    
    BASE_URL = config('MP_BASE_API_URL', default='https://api.mercadopago.com')
    CACHE_TIMEOUT = 300  # 5 minutos

    def __init__(self, access_token: Optional[str] = None):
        """
        Inicializa o service do Mercado Pago.
        
        Args:
            access_token: Token de acesso (opcional, pega do .env se não fornecido)
        """
        self.__access_token = access_token or config('MP_ACCESS_TOKEN')
        self.__headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {self.__access_token}',
        }
        
        # Validar token no init
        if not self.__access_token:
            raise ValueError("MP_ACCESS_TOKEN não configurado")

    def __post(self, path: str, payload: dict) -> dict:
        """
        Método privado para fazer requisições POST à API do Mercado Pago.
        Implementa idempotência e tratamento de erros robusto.
        
        Args:
            path: Endpoint da API (ex: '/v1/payments')
            payload: Dados a serem enviados
            
        Returns:
            dict: Resposta da API
            
        Raises:
            MercadoPagoException: Em caso de erro na requisição
        """
        url = f'{self.BASE_URL}{path}'
        idempotency_key = str(uuid.uuid4())
        
        headers = {
            **self.__headers,
            'X-Idempotency-Key': idempotency_key
        }
        
        logger.info(f"Iniciando requisição POST para {path}")
        logger.debug(f"Payload: {self._sanitize_payload(payload)}")
        
        try:
            response = requests.post(
                url=url,
                json=payload,
                headers=headers,
                timeout=30
            )
            
            # Log da resposta
            logger.info(f"Status Code: {response.status_code}")
            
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
        except requests.ConnectionError:
            logger.error("Erro de conexão com Mercado Pago")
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
        """
        url = f'{self.BASE_URL}{path}'
        
        logger.info(f"Iniciando requisição GET para {path}")
        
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
        
        Args:
            card_data: Dados do cartão
            
        Returns:
            str: Token do cartão
        """
        logger.info("Tokenizando cartão de crédito")
        response = self.__post('/v1/card_tokens', card_data)
        token = response.get('id')
        
        if not token:
            raise MercadoPagoException(
                message="Falha ao tokenizar cartão",
                response_data=response
            )
        
        logger.info(f"Cartão tokenizado com sucesso: {token[:10]}...")
        return token

    def __create_payment(self, payment_payload: dict) -> dict:
        """
        Cria um pagamento no Mercado Pago.
        
        Args:
            payment_payload: Dados do pagamento
            
        Returns:
            dict: Resposta da criação do pagamento
        """
        logger.info("Criando pagamento no Mercado Pago")
        return self.__post('/v1/payments', payment_payload)

    @staticmethod
    def _sanitize_payload(payload: dict) -> dict:
        """Remove informações sensíveis do payload para logging"""
        sanitized = payload.copy()
        
        # Remover dados sensíveis
        sensitive_fields = ['card_number', 'security_code', 'token']
        for field in sensitive_fields:
            if field in sanitized:
                sanitized[field] = '***REDACTED***'
        
        return sanitized

    @staticmethod
    def _parse_error_message(response_data: dict) -> str:
        """
        Extrai mensagem de erro da resposta do Mercado Pago.
        
        Args:
            response_data: Dados da resposta
            
        Returns:
            str: Mensagem de erro formatada
        """
        if isinstance(response_data, dict):
            # Formato padrão de erro do MP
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

    # MÉTODOS PÚBLICOS

    def pay_with_card(
        self,
        amount: float,
        installments: int,
        description: str,
        card_data: dict,
        payer: dict,
        statement_descriptor: Optional[str] = None,
        capture: bool = True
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
            
        Returns:
            dict: Resposta completa do Mercado Pago
            
        Raises:
            MercadoPagoException: Em caso de erro no pagamento
        """
        logger.info(f"Iniciando pagamento com cartão - Valor: R$ {amount}, Parcelas: {installments}")
        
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
            'payment_method_id': 'visa',  # Será detectado automaticamente pelo MP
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
            dict: Resposta com QR Code e informações do PIX {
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
        """
        logger.info(f"Gerando PIX - Valor: R$ {amount}")
        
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
        """
        logger.info(f"Gerando Boleto - Valor: R$ {amount}")
        
        if amount <= 0:
            raise ValueError("Valor deve ser maior que zero")
        
        # Validar dados obrigatórios do pagador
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
        Implementa cache para reduzir chamadas à API.
        
        Args:
            payment_id: ID do pagamento no Mercado Pago
            
        Returns:
            dict: Informações do pagamento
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
        
        # Cachear resultado por 5 minutos
        cache.set(cache_key, result, self.CACHE_TIMEOUT)
        
        return result

    def refund_payment(self, payment_id: str, amount: Optional[float] = None) -> dict:
        """
        Estorna um pagamento (total ou parcial).
        
        Args:
            payment_id: ID do pagamento
            amount: Valor a estornar (None = estorno total)
            
        Returns:
            dict: Informações do estorno
        """
        logger.info(f"Iniciando estorno - Payment ID: {payment_id}, Valor: {amount or 'Total'}")
        
        payload = {}
        if amount:
            payload['amount'] = float(amount)
        
        result = self.__post(f'/v1/payments/{payment_id}/refunds', payload)
        
        logger.info(f"Estorno criado - ID: {result.get('id')}")
        return result
```

### payments/services/__init__.py

```python
from .mercadopago import MercadoPago, MercadoPagoException

__all__ = ['MercadoPago', 'MercadoPagoException']
```

---

## 🗄️ Models e Serializers

### payments/models.py

```python
from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()


class Payment(models.Model):
    """Model para armazenar pagamentos"""
    
    PAYMENT_METHOD_CHOICES = [
        ('card', 'Cartão de Crédito'),
        ('pix', 'PIX'),
        ('boleto', 'Boleto'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Pendente'),
        ('approved', 'Aprovado'),
        ('rejected', 'Rejeitado'),
        ('cancelled', 'Cancelado'),
        ('refunded', 'Estornado'),
    ]
    
    # Identificação
    mercadopago_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    external_reference = models.CharField(max_length=255, unique=True)
    
    # Usuário (opcional)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    
    # Dados do pagamento
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    installments = models.IntegerField(default=1)
    description = models.TextField()
    
    # Status
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    status_detail = models.CharField(max_length=255, blank=True)
    
    # Dados do pagador
    payer_email = models.EmailField()
    payer_identification = models.CharField(max_length=20)
    
    # Metadados
    raw_response = models.JSONField(null=True, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['mercadopago_id']),
            models.Index(fields=['external_reference']),
            models.Index(fields=['status']),
            models.Index(fields=['-created_at']),
        ]
    
    def __str__(self):
        return f"{self.payment_method.upper()} - R$ {self.amount} - {self.status}"
    
    @property
    def is_approved(self):
        return self.status == 'approved'
    
    @property
    def is_pending(self):
        return self.status == 'pending'


class PaymentWebhook(models.Model):
    """Model para armazenar webhooks recebidos"""
    
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name='webhooks')
    action = models.CharField(max_length=50)
    data = models.JSONField()
    processed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Webhook {self.action} - Payment {self.payment_id}"
```

### payments/serializers.py

```python
from rest_framework import serializers
from .models import Payment


class CardDataSerializer(serializers.Serializer):
    """Serializer para dados do cartão"""
    card_number = serializers.CharField(max_length=19)
    expiration_month = serializers.CharField(max_length=2)
    expiration_year = serializers.CharField(max_length=4)
    security_code = serializers.CharField(max_length=4)
    cardholder_name = serializers.CharField(max_length=100)
    identification_number = serializers.CharField(max_length=20)


class PayerSerializer(serializers.Serializer):
    """Serializer para dados do pagador"""
    email = serializers.EmailField()
    first_name = serializers.CharField(max_length=100, required=False)
    last_name = serializers.CharField(max_length=100, required=False)
    identification_type = serializers.CharField(default='CPF')
    identification_number = serializers.CharField(max_length=20)
    
    # Endereço (obrigatório para boleto)
    zip_code = serializers.CharField(max_length=10, required=False)
    street_name = serializers.CharField(max_length=255, required=False)
    street_number = serializers.CharField(max_length=10, required=False)
    neighborhood = serializers.CharField(max_length=100, required=False)
    city = serializers.CharField(max_length=100, required=False)
    federal_unit = serializers.CharField(max_length=2, required=False)


class CreatePaymentSerializer(serializers.Serializer):
    """Serializer para criação de pagamento"""
    payment_method = serializers.ChoiceField(choices=['card', 'pix', 'boleto'])
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0.01)
    description = serializers.CharField(max_length=500)
    installments = serializers.IntegerField(min_value=1, max_value=12, default=1)
    
    # Dados do pagador
    email = serializers.EmailField()
    identification_number = serializers.CharField(max_length=20)
    
    # Cartão (opcional)
    card_number = serializers.CharField(max_length=19, required=False)
    expiration_month = serializers.CharField(max_length=2, required=False)
    expiration_year = serializers.CharField(max_length=4, required=False)
    security_code = serializers.CharField(max_length=4, required=False)
    cardholder_name = serializers.CharField(max_length=100, required=False)
    
    # Boleto (opcional)
    first_name = serializers.CharField(max_length=100, required=False)
    last_name = serializers.CharField(max_length=100, required=False)
    zip_code = serializers.CharField(max_length=10, required=False)
    street_name = serializers.CharField(max_length=255, required=False)
    street_number = serializers.CharField(max_length=10, required=False)
    neighborhood = serializers.CharField(max_length=100, required=False)
    city = serializers.CharField(max_length=100, required=False)
    federal_unit = serializers.CharField(max_length=2, required=False)
    
    def validate(self, data):
        """Validações customizadas baseadas no método de pagamento"""
        payment_method = data.get('payment_method')
        
        if payment_method == 'card':
            required_fields = [
                'card_number', 'expiration_month', 'expiration_year',
                'security_code', 'cardholder_name'
            ]
            for field in required_fields:
                if not data.get(field):
                    raise serializers.ValidationError(
                        f"Campo {field} é obrigatório para pagamento com cartão"
                    )
        
        elif payment_method == 'boleto':
            required_fields = [
                'first_name', 'last_name', 'zip_code', 'street_name',
                'street_number', 'neighborhood', 'city', 'federal_unit'
            ]
            for field in required_fields:
                if not data.get(field):
                    raise serializers.ValidationError(
                        f"Campo {field} é obrigatório para pagamento com boleto"
                    )
        
        return data


class PaymentSerializer(serializers.ModelSerializer):
    """Serializer para o model Payment"""
    
    class Meta:
        model = Payment
        fields = [
            'id', 'mercadopago_id', 'external_reference', 'payment_method',
            'amount', 'installments', 'description', 'status', 'status_detail',
            'payer_email', 'created_at', 'updated_at', 'approved_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
```

---

## 🎮 Views e URLs

### payments/views.py

```python
import uuid
import logging
from django.shortcuts import render
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework.views import APIView

from .services import MercadoPago, MercadoPagoException
from .models import Payment, PaymentWebhook
from .serializers import CreatePaymentSerializer, PaymentSerializer

logger = logging.getLogger('payments')


def checkout_view(request):
    """View para renderizar a página de checkout"""
    return render(request, 'payments/checkout.html')


def success_view(request):
    """View para página de sucesso"""
    payment_id = request.GET.get('payment_id')
    return render(request, 'payments/success.html', {'payment_id': payment_id})


class CreatePaymentAPIView(APIView):
    """
    API View para criar pagamentos.
    
    POST /api/payments/create/
    """
    
    def post(self, request):
        serializer = CreatePaymentSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(
                {'error': 'Dados inválidos', 'details': serializer.errors},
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
                status='pending'
            )
            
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
            
            # Retornar resposta
            return Response({
                'success': True,
                'payment_id': payment.id,
                'mercadopago_id': payment.mercadopago_id,
                'status': payment.status,
                'data': result
            }, status=status.HTTP_201_CREATED)
            
        except MercadoPagoException as e:
            logger.error(f"Erro do Mercado Pago: {e.message}")
            
            # Atualizar payment com erro
            if 'payment' in locals():
                payment.status = 'rejected'
                payment.status_detail = e.message
                payment.save()
            
            return Response({
                'error': e.message,
                'status_code': e.status_code,
                'details': e.response_data
            }, status=status.HTTP_502_BAD_GATEWAY)
            
        except Exception as e:
            logger.exception(f"Erro inesperado: {str(e)}")
            return Response({
                'error': 'Erro interno do servidor',
                'message': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def _process_card_payment(self, mp: MercadoPago, data: dict, external_ref: str):
        """Processa pagamento com cartão"""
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
            payer=payer
        )
    
    def _process_pix_payment(self, mp: MercadoPago, data: dict, external_ref: str):
        """Processa pagamento PIX"""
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
    
    def _process_boleto_payment(self, mp: MercadoPago, data: dict, external_ref: str):
        """Processa pagamento Boleto"""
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
    
    GET /api/payments/<payment_id>/status/
    """
    
    def get(self, request, payment_id):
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
                payment.status = mp_data.get('status', payment.status)
                payment.status_detail = mp_data.get('status_detail', '')
                payment.raw_response = mp_data
                payment.save()
                
            except MercadoPagoException as e:
                logger.error(f"Erro ao consultar status: {e.message}")
        
        serializer = PaymentSerializer(payment)
        return Response(serializer.data)


@api_view(['POST'])
def webhook_view(request):
    """
    Webhook para receber notificações do Mercado Pago.
    
    POST /api/payments/webhook/
    
    Documentação: https://www.mercadopago.com.br/developers/pt/docs/your-integrations/notifications/webhooks
    """
    data = request.data
    action = data.get('action')
    
    logger.info(f"Webhook recebido - Action: {action}, Data: {data}")
    
    # Validar se é notificação de pagamento
    if action == 'payment.updated' or action == 'payment.created':
        payment_id = data.get('data', {}).get('id')
        
        if not payment_id:
            return Response({'error': 'Payment ID não encontrado'}, status=400)
        
        try:
            # Buscar payment pelo mercadopago_id
            payment = Payment.objects.get(mercadopago_id=payment_id)
            
            # Criar registro do webhook
            PaymentWebhook.objects.create(
                payment=payment,
                action=action,
                data=data
            )
            
            # Atualizar status
            mp = MercadoPago()
            mp_data = mp.get_payment_status(payment_id)
            
            payment.status = mp_data.get('status')
            payment.status_detail = mp_data.get('status_detail', '')
            payment.raw_response = mp_data
            
            if mp_data.get('status') == 'approved' and not payment.approved_at:
                payment.approved_at = timezone.now()
            
            payment.save()
            
            logger.info(f"Payment {payment.id} atualizado via webhook - Status: {payment.status}")
            
            return Response({'status': 'ok'}, status=200)
            
        except Payment.DoesNotExist:
            logger.warning(f"Payment não encontrado para MP ID: {payment_id}")
            return Response({'status': 'payment not found'}, status=404)
        except Exception as e:
            logger.exception(f"Erro ao processar webhook: {str(e)}")
            return Response({'error': str(e)}, status=500)
    
    return Response({'status': 'ignored'}, status=200)
```

### payments/urls.py

```python
from django.urls import path
from . import views

app_name = 'payments'

urlpatterns = [
    # Frontend
    path('', views.checkout_view, name='checkout'),
    path('success/', views.success_view, name='success'),
    
    # API
    path('api/create/', views.CreatePaymentAPIView.as_view(), name='api_create_payment'),
    path('api/<int:payment_id>/status/', views.PaymentStatusAPIView.as_view(), name='api_payment_status'),
    path('api/webhook/', views.webhook_view, name='webhook'),
]
```

### config/urls.py

```python
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('payments/', include('payments.urls')),
]
```

---

## 🎨 Frontend - Templates e JavaScript

### templates/base.html

```html
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{% block title %}Checkout{% endblock %}</title>
    
    <!-- Bootstrap 5 -->
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    
    <!-- Font Awesome -->
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
    
    {% block extra_css %}{% endblock %}
</head>
<body class="bg-light">
    {% block content %}{% endblock %}
    
    <!-- Bootstrap JS -->
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
    
    {% block extra_js %}{% endblock %}
</body>
</html>
```

### templates/payments/checkout.html

```html
{% extends 'base.html' %}
{% load static %}

{% block title %}Checkout - Mercado Pago{% endblock %}

{% block extra_css %}
<style>
    .checkout-container {
        max-width: 600px;
        margin: 50px auto;
    }
    
    .payment-method-card {
        cursor: pointer;
        transition: all 0.3s;
        border: 2px solid transparent;
    }
    
    .payment-method-card:hover {
        transform: translateY(-5px);
        box-shadow: 0 10px 20px rgba(0,0,0,0.1);
    }
    
    .payment-method-card.active {
        border-color: #0d6efd;
        background-color: #e7f1ff;
    }
    
    .payment-icon {
        font-size: 3rem;
        margin-bottom: 10px;
    }
    
    .spinner-overlay {
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: rgba(0,0,0,0.7);
        display: none;
        justify-content: center;
        align-items: center;
        z-index: 9999;
    }
    
    .spinner-overlay.active {
        display: flex;
    }
</style>
{% endblock %}

{% block content %}
<div class="checkout-container">
    <div class="card shadow">
        <div class="card-body p-4">
            <h2 class="text-center mb-4">
                <i class="fas fa-shopping-cart text-primary"></i>
                Checkout
            </h2>
            
            <!-- Mensagens de erro/sucesso -->
            <div id="alert-container"></div>
            
            <form id="payment-form">
                {% csrf_token %}
                
                <!-- Seleção do Método de Pagamento -->
                <div class="mb-4">
                    <h5 class="mb-3">Escolha o método de pagamento</h5>
                    <div class="row g-3">
                        <div class="col-4">
                            <div class="payment-method-card card text-center p-3 active" data-method="card">
                                <div class="payment-icon">
                                    <i class="fas fa-credit-card text-primary"></i>
                                </div>
                                <small class="fw-bold">Cartão</small>
                            </div>
                        </div>
                        <div class="col-4">
                            <div class="payment-method-card card text-center p-3" data-method="pix">
                                <div class="payment-icon">
                                    <i class="fas fa-qrcode text-success"></i>
                                </div>
                                <small class="fw-bold">PIX</small>
                            </div>
                        </div>
                        <div class="col-4">
                            <div class="payment-method-card card text-center p-3" data-method="boleto">
                                <div class="payment-icon">
                                    <i class="fas fa-barcode text-warning"></i>
                                </div>
                                <small class="fw-bold">Boleto</small>
                            </div>
                        </div>
                    </div>
                    <input type="hidden" name="payment_method" id="payment_method" value="card">
                </div>
                
                <!-- Campos Comuns -->
                <div class="mb-3">
                    <label class="form-label">E-mail</label>
                    <input type="email" name="email" class="form-control" required>
                </div>
                
                <div class="mb-3">
                    <label class="form-label">CPF</label>
                    <input type="text" name="identification_number" class="form-control" 
                           placeholder="000.000.000-00" maxlength="14" required>
                </div>
                
                <div class="mb-3">
                    <label class="form-label">Valor (R$)</label>
                    <input type="number" name="amount" class="form-control" 
                           value="100.00" step="0.01" min="0.01" required>
                </div>
                
                <div class="mb-3">
                    <label class="form-label">Descrição</label>
                    <input type="text" name="description" class="form-control" 
                           value="Pagamento de teste" required>
                </div>
                
                <!-- Campos Específicos de Cartão -->
                <div id="card-fields">
                    <hr class="my-4">
                    <h5 class="mb-3">Dados do Cartão</h5>
                    
                    <div class="mb-3">
                        <label class="form-label">Número do Cartão</label>
                        <input type="text" name="card_number" class="form-control" 
                               placeholder="0000 0000 0000 0000" maxlength="19">
                    </div>
                    
                    <div class="row">
                        <div class="col-6 mb-3">
                            <label class="form-label">Validade (MM/AAAA)</label>
                            <div class="row g-2">
                                <div class="col-6">
                                    <input type="text" name="expiration_month" class="form-control" 
                                           placeholder="MM" maxlength="2">
                                </div>
                                <div class="col-6">
                                    <input type="text" name="expiration_year" class="form-control" 
                                           placeholder="AAAA" maxlength="4">
                                </div>
                            </div>
                        </div>
                        <div class="col-6 mb-3">
                            <label class="form-label">CVV</label>
                            <input type="text" name="security_code" class="form-control" 
                                   placeholder="123" maxlength="4">
                        </div>
                    </div>
                    
                    <div class="mb-3">
                        <label class="form-label">Nome no Cartão</label>
                        <input type="text" name="cardholder_name" class="form-control" 
                               placeholder="Nome completo">
                    </div>
                    
                    <div class="mb-3">
                        <label class="form-label">Parcelas</label>
                        <select name="installments" class="form-select">
                            <option value="1">1x sem juros</option>
                            <option value="2">2x sem juros</option>
                            <option value="3">3x sem juros</option>
                            <option value="6">6x sem juros</option>
                            <option value="12">12x sem juros</option>
                        </select>
                    </div>
                </div>
                
                <!-- Campos Específicos de PIX -->
                <div id="pix-fields" style="display:none;">
                    <hr class="my-4">
                    <div class="alert alert-info">
                        <i class="fas fa-info-circle"></i>
                        Você será redirecionado para a página com o QR Code PIX após confirmar.
                    </div>
                </div>
                
                <!-- Campos Específicos de Boleto -->
                <div id="boleto-fields" style="display:none;">
                    <hr class="my-4">
                    <h5 class="mb-3">Dados Pessoais</h5>
                    
                    <div class="row">
                        <div class="col-6 mb-3">
                            <label class="form-label">Nome</label>
                            <input type="text" name="first_name" class="form-control">
                        </div>
                        <div class="col-6 mb-3">
                            <label class="form-label">Sobrenome</label>
                            <input type="text" name="last_name" class="form-control">
                        </div>
                    </div>
                    
                    <h5 class="mb-3 mt-4">Endereço</h5>
                    
                    <div class="mb-3">
                        <label class="form-label">CEP</label>
                        <input type="text" name="zip_code" class="form-control" 
                               placeholder="00000-000" maxlength="9">
                    </div>
                    
                    <div class="row">
                        <div class="col-8 mb-3">
                            <label class="form-label">Logradouro</label>
                            <input type="text" name="street_name" class="form-control">
                        </div>
                        <div class="col-4 mb-3">
                            <label class="form-label">Número</label>
                            <input type="text" name="street_number" class="form-control">
                        </div>
                    </div>
                    
                    <div class="mb-3">
                        <label class="form-label">Bairro</label>
                        <input type="text" name="neighborhood" class="form-control">
                    </div>
                    
                    <div class="row">
                        <div class="col-8 mb-3">
                            <label class="form-label">Cidade</label>
                            <input type="text" name="city" class="form-control">
                        </div>
                        <div class="col-4 mb-3">
                            <label class="form-label">UF</label>
                            <input type="text" name="federal_unit" class="form-control" 
                                   placeholder="SP" maxlength="2">
                        </div>
                    </div>
                </div>
                
                <!-- Botão de Submit -->
                <button type="submit" class="btn btn-primary btn-lg w-100 mt-4">
                    <i class="fas fa-lock me-2"></i>
                    Finalizar Pagamento
                </button>
            </form>
        </div>
    </div>
</div>

<!-- Spinner Overlay -->
<div class="spinner-overlay" id="spinner-overlay">
    <div class="text-center text-white">
        <div class="spinner-border mb-3" style="width: 4rem; height: 4rem;" role="status">
            <span class="visually-hidden">Processando...</span>
        </div>
        <h4>Processando pagamento...</h4>
        <p>Aguarde alguns instantes</p>
    </div>
</div>
{% endblock %}

{% block extra_js %}
<script>
document.addEventListener('DOMContentLoaded', function() {
    // Elementos
    const form = document.getElementById('payment-form');
    const paymentMethodInput = document.getElementById('payment_method');
    const paymentMethodCards = document.querySelectorAll('.payment-method-card');
    const cardFields = document.getElementById('card-fields');
    const pixFields = document.getElementById('pix-fields');
    const boletoFields = document.getElementById('boleto-fields');
    const spinnerOverlay = document.getElementById('spinner-overlay');
    const alertContainer = document.getElementById('alert-container');
    
    // Alternar método de pagamento
    paymentMethodCards.forEach(card => {
        card.addEventListener('click', function() {
            const method = this.dataset.method;
            
            // Remover active de todos
            paymentMethodCards.forEach(c => c.classList.remove('active'));
            
            // Adicionar active no clicado
            this.classList.add('active');
            
            // Atualizar input hidden
            paymentMethodInput.value = method;
            
            // Mostrar/ocultar campos específicos
            cardFields.style.display = method === 'card' ? 'block' : 'none';
            pixFields.style.display = method === 'pix' ? 'block' : 'none';
            boletoFields.style.display = method === 'boleto' ? 'block' : 'none';
            
            // Atualizar required nos campos
            updateRequiredFields(method);
        });
    });
    
    // Atualizar campos obrigatórios baseado no método
    function updateRequiredFields(method) {
        // Remover required de todos os campos específicos
        document.querySelectorAll('#card-fields input, #boleto-fields input').forEach(input => {
            input.removeAttribute('required');
        });
        
        // Adicionar required nos campos do método selecionado
        if (method === 'card') {
            document.querySelectorAll('#card-fields input[name^="card"], #card-fields input[name^="expiration"], #card-fields input[name="security_code"], #card-fields input[name="cardholder_name"]').forEach(input => {
                input.setAttribute('required', 'required');
            });
        } else if (method === 'boleto') {
            document.querySelectorAll('#boleto-fields input').forEach(input => {
                input.setAttribute('required', 'required');
            });
        }
    }
    
    // Máscaras
    document.querySelector('input[name="identification_number"]').addEventListener('input', function(e) {
        let value = e.target.value.replace(/\D/g, '');
        if (value.length <= 11) {
            value = value.replace(/(\d{3})(\d)/, '$1.$2');
            value = value.replace(/(\d{3})(\d)/, '$1.$2');
            value = value.replace(/(\d{3})(\d{1,2})$/, '$1-$2');
        }
        e.target.value = value;
    });
    
    document.querySelector('input[name="card_number"]')?.addEventListener('input', function(e) {
        let value = e.target.value.replace(/\D/g, '');
        value = value.replace(/(\d{4})/g, '$1 ').trim();
        e.target.value = value;
    });
    
    document.querySelector('input[name="zip_code"]')?.addEventListener('input', function(e) {
        let value = e.target.value.replace(/\D/g, '');
        value = value.replace(/(\d{5})(\d)/, '$1-$2');
        e.target.value = value;
    });
    
    // Submeter formulário
    form.addEventListener('submit', async function(e) {
        e.preventDefault();
        
        // Mostrar spinner
        spinnerOverlay.classList.add('active');
        
        // Limpar alertas anteriores
        alertContainer.innerHTML = '';
        
        // Coletar dados do formulário
        const formData = new FormData(form);
        const data = Object.fromEntries(formData.entries());
        
        try {
            const response = await fetch('/payments/api/create/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': data.csrfmiddlewaretoken
                },
                body: JSON.stringify(data)
            });
            
            const result = await response.json();
            
            spinnerOverlay.classList.remove('active');
            
            if (response.ok && result.success) {
                // Tratamento por método de pagamento
                const paymentMethod = data.payment_method;
                const mpData = result.data;
                
                if (paymentMethod === 'pix') {
                    // Redirecionar para página do PIX
                    const pixUrl = mpData.point_of_interaction?.transaction_data?.ticket_url;
                    if (pixUrl) {
                        window.location.href = pixUrl;
                    } else {
                        showAlert('Erro ao gerar PIX', 'danger');
                    }
                } else if (paymentMethod === 'boleto') {
                    // Redirecionar para boleto
                    const boletoUrl = mpData.transaction_details?.external_resource_url;
                    if (boletoUrl) {
                        window.location.href = boletoUrl;
                    } else {
                        showAlert('Erro ao gerar Boleto', 'danger');
                    }
                } else if (paymentMethod === 'card') {
                    // Cartão - mostrar resultado
                    if (result.status === 'approved') {
                        showAlert('Pagamento aprovado com sucesso!', 'success');
                        setTimeout(() => {
                            window.location.href = `/payments/success/?payment_id=${result.payment_id}`;
                        }, 2000);
                    } else {
                        showAlert(`Pagamento ${result.status}: ${mpData.status_detail || 'Verifique os dados'}`, 'warning');
                    }
                }
            } else {
                // Erro
                const errorMsg = result.error || result.message || 'Erro ao processar pagamento';
                showAlert(errorMsg, 'danger');
            }
            
        } catch (error) {
            spinnerOverlay.classList.remove('active');
            showAlert('Erro de conexão. Tente novamente.', 'danger');
            console.error('Erro:', error);
        }
    });
    
    // Função para mostrar alertas
    function showAlert(message, type) {
        const alert = document.createElement('div');
        alert.className = `alert alert-${type} alert-dismissible fade show`;
        alert.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;
        alertContainer.appendChild(alert);
        
        // Auto-remover após 5 segundos
        setTimeout(() => {
            alert.remove();
        }, 5000);
    }
});
</script>
{% endblock %}
```

### templates/payments/success.html

```html
{% extends 'base.html' %}

{% block title %}Pagamento Realizado{% endblock %}

{% block content %}
<div class="container">
    <div class="row justify-content-center mt-5">
        <div class="col-md-6">
            <div class="card shadow text-center">
                <div class="card-body p-5">
                    <div class="mb-4">
                        <i class="fas fa-check-circle text-success" style="font-size: 5rem;"></i>
                    </div>
                    <h2 class="text-success mb-3">Pagamento Aprovado!</h2>
                    <p class="text-muted">Seu pagamento foi processado com sucesso.</p>
                    
                    {% if payment_id %}
                    <div class="alert alert-info mt-4">
                        <strong>ID do Pagamento:</strong> {{ payment_id }}
                    </div>
                    {% endif %}
                    
                    <a href="{% url 'payments:checkout' %}" class="btn btn-primary mt-4">
                        Fazer Novo Pagamento
                    </a>
                </div>
            </div>
        </div>
    </div>
</div>
{% endblock %}
```

---

## 🚨 Tratamento de Erros

### payments/exceptions.py

```python
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status
import logging

logger = logging.getLogger('payments')


def custom_exception_handler(exc, context):
    """
    Handler customizado para exceções do DRF.
    Loga erros e retorna respostas padronizadas.
    """
    # Chamar handler padrão primeiro
    response = exception_handler(exc, context)
    
    # Logar exceção
    logger.error(f"Exception: {type(exc).__name__} - {str(exc)}", exc_info=True)
    
    # Se o handler padrão não tratou, criar resposta customizada
    if response is None:
        return Response({
            'error': 'Erro interno do servidor',
            'detail': str(exc)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    # Personalizar resposta
    custom_response_data = {
        'error': True,
        'status_code': response.status_code,
    }
    
    if isinstance(response.data, dict):
        custom_response_data.update(response.data)
    else:
        custom_response_data['detail'] = response.data
    
    response.data = custom_response_data
    
    return response
```

---

## 🧪 Testes

### payments/tests/test_services.py

```python
from django.test import TestCase
from unittest.mock import patch, MagicMock
from payments.services import MercadoPago, MercadoPagoException


class MercadoPagoServiceTestCase(TestCase):
    
    def setUp(self):
        self.mp = MercadoPago()
    
    @patch('payments.services.mercadopago.requests.post')
    def test_pay_with_card_success(self, mock_post):
        # Mock da resposta
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {
            'id': '123456789',
            'status': 'approved',
            'status_detail': 'accredited'
        }
        mock_post.return_value = mock_response
        
        # Dados de teste
        card_data = {
            'card_number': '5031433215406351',
            'expiration_month': '12',
            'expiration_year': '2025',
            'security_code': '123',
            'cardholder': {
                'name': 'APRO',
                'identification': {
                    'type': 'CPF',
                    'number': '12345678909'
                }
            }
        }
        
        payer = {
            'email': 'test@test.com',
            'identification': {
                'type': 'CPF',
                'number': '12345678909'
            }
        }
        
        # Executar
        result = self.mp.pay_with_card(
            amount=100.0,
            installments=1,
            description='Test',
            card_data=card_data,
            payer=payer
        )
        
        # Verificar
        self.assertEqual(result['status'], 'approved')
        self.assertEqual(result['id'], '123456789')
    
    @patch('payments.services.mercadopago.requests.post')
    def test_pay_with_pix_success(self, mock_post):
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {
            'id': '987654321',
            'status': 'pending',
            'point_of_interaction': {
                'transaction_data': {
                    'qr_code': 'qr_code_string',
                    'ticket_url': 'https://mp.com/pix/123'
                }
            }
        }
        mock_post.return_value = mock_response
        
        payer = {
            'email': 'test@test.com',
            'identification': {
                'type': 'CPF',
                'number': '12345678909'
            }
        }
        
        result = self.mp.pay_with_pix(
            amount=50.0,
            description='PIX Test',
            payer=payer
        )
        
        self.assertEqual(result['status'], 'pending')
        self.assertIn('qr_code', result['point_of_interaction']['transaction_data'])
    
    @patch('payments.services.mercadopago.requests.post')
    def test_payment_error_handling(self, mock_post):
        # Simular erro
        mock_response = MagicMock()
        mock_response.ok = False
        mock_response.status_code = 400
        mock_response.json.return_value = {
            'message': 'Invalid card'
        }
        mock_post.return_value = mock_response
        
        card_data = {
            'card_number': '0000000000000000',
            'expiration_month': '12',
            'expiration_year': '2025',
            'security_code': '123',
            'cardholder': {
                'name': 'TEST',
                'identification': {'type': 'CPF', 'number': '12345678909'}
            }
        }
        
        payer = {
            'email': 'test@test.com',
            'identification': {'type': 'CPF', 'number': '12345678909'}
        }
        
        # Verificar se lança exceção
        with self.assertRaises(MercadoPagoException) as context:
            self.mp.pay_with_card(
                amount=100.0,
                installments=1,
                description='Test',
                card_data=card_data,
                payer=payer
            )
        
        self.assertEqual(context.exception.status_code, 400)
```

### Rodar testes

```bash
python manage.py test payments
```

---

## 🚀 Deploy e Produção

### 1. Configurações de Produção

```python
# config/settings.py (adicionar no final)

if not DEBUG:
    # Security
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'
    
    # CORS (ajustar conforme necessário)
    CORS_ALLOWED_ORIGINS = [
        'https://seudominio.com',
    ]
    
    # Allowed Hosts
    ALLOWED_HOSTS = ['seudominio.com', 'www.seudominio.com']
    
    # Logging em produção
    LOGGING['handlers']['file']['filename'] = '/var/log/django/mercadopago.log'
```

### 2. Variáveis de Ambiente de Produção

```env
# .env.production
DEBUG=False
SECRET_KEY=sua-chave-secreta-forte-aqui

# Mercado Pago PRODUÇÃO
MP_ACCESS_TOKEN=seu-token-de-producao
MP_BASE_API_URL=https://api.mercadopago.com
MP_SANDBOX_MODE=False

# Database
DATABASE_URL=postgresql://user:pass@host:5432/dbname

# Sentry (opcional)
SENTRY_DSN=sua-dsn-do-sentry
```

### 3. Configurar Webhook no Mercado Pago

1. Acesse: https://www.mercadopago.com.br/developers/panel/webhooks
2. Adicione URL: `https://seudominio.com/payments/api/webhook/`
3. Selecione eventos: `payment.created` e `payment.updated`

### 4. Checklist de Deploy

- [ ] Variáveis de ambiente configuradas
- [ ] Migrations rodadas: `python manage.py migrate`
- [ ] Static files coletados: `python manage.py collectstatic`
- [ ] HTTPS configurado
- [ ] Webhook configurado no painel do MP
- [ ] Testes em produção com cartões de teste
- [ ] Monitoramento de logs ativado
- [ ] Backup do banco de dados configurado

---

## 🔍 Troubleshooting

### Problema: Erro de token inválido

**Solução:**
1. Verificar se o `MP_ACCESS_TOKEN` está correto no `.env`
2. Confirmar se está usando o token correto (teste vs produção)
3. Verificar se o token não expirou

### Problema: Pagamento com cartão sempre rejeitado

**Solução:**
1. Usar cartões de teste oficiais: https://www.mercadopago.com.br/developers/pt/docs/your-integrations/test/cards
2. Verificar se está em modo sandbox
3. Conferir se os dados do cartão estão corretos (nome, CPF, etc)

### Problema: PIX/Boleto não redireciona

**Solução:**
1. Verificar se a resposta contém os campos esperados (`ticket_url`, `external_resource_url`)
2. Adicionar logs para debugar a resposta completa
3. Verificar se o JavaScript está tratando o redirecionamento corretamente

### Problema: Webhook não está sendo chamado

**Solução:**
1. Verificar se a URL está acessível publicamente (não localhost)
2. Confirmar que a URL está configurada no painel do MP
3. Verificar logs do servidor
4. Testar manualmente com ferramentas como ngrok (desenvolvimento)

### Logs Úteis

```python
# Adicionar em views.py para debug
import logging
logger = logging.getLogger('payments')

logger.debug(f"Request data: {request.data}")
logger.info(f"Payment created: {payment.id}")
logger.error(f"Error: {str(e)}", exc_info=True)
```

---

## 📚 Próximos Passos

1. **Implementar assinaturas recorrentes**
2. **Adicionar suporte para múltiplas contas MP**
3. **Dashboard de analytics**
4. **Notificações por e-mail/SMS**
5. **Integração com outros gateways**

---

## 🎓 Conclusão

Este guia fornece uma base sólida para integração do Mercado Pago com Django. A estrutura é modular, escalável e segue as melhores práticas de desenvolvimento.

**Pontos-chave:**
- Service Layer isolado e reutilizável
- Tratamento robusto de erros
- Logging completo
- Frontend responsivo
- Código testável
- Pronto para produção

Use este template como base para todas as suas futuras integrações de pagamento!