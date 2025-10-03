# 🚀 Setup - Django MercadoPago Payments & Subscriptions

Este repositório entrega um **framework completo para cobrança recorrente (assinaturas) e pagamentos avulsos** via Mercado Pago, pronto para ser plugado em qualquer SaaS construído com Django. Ele inclui experiências web prontas, serviços REST, webhooks e utilidades para rodar o fluxo ponta a ponta em desenvolvimento, homologação e produção.

## 📋 Índice

- [Visao Geral](#visao-geral)
- [Execucao local rapida](#execucao-local-rapida)
- [Integracao em outro projeto Django](#integracao-em-outro-projeto-django)
- [Recursos](#recursos)
- [Instalacao](#instalacao)
- [Configuracao](#configuracao)
- [Uso](#uso)
- [API Endpoints](#api-endpoints)
- [Webhooks](#webhooks)
- [Testes](#testes)
- [Deploy](#deploy)

## 🧪 Documentação de Testes

**📚 [Dados Completos para Testes](docs/DADOS_TESTE_COMPLETOS.md)** - Guia completo com:

- Contas de teste do MercadoPago
- Cartões de teste (Mastercard, Visa, Amex, Elo)
- CPFs de teste e simulação de resultados
- Fluxos de teste passo a passo
- Exemplos práticos e troubleshooting


## Visao Geral

O projeto está dividido em dois apps Django reutilizáveis:

- `payments/`: pagamentos únicos com cartão, PIX ou boleto.
- `subscriptions/`: criação, cobrança e gestão de assinaturas Mercado Pago (incluindo customer flow, cartão salvo, mock seguro para ambiente de sandbox e testes E2E com Playwright).

Além dos apps, o repositório inclui script de automação (`scripts/test_subscription_e2e.py`), documentação completa dos fluxos, templates prontos e configuração de logs padronizada.

## Execucao local rapida

1. **Pré-requisitos**
    - Python 3.12+
    - Node 18+ (apenas se quiser executar o Playwright E2E)
    - `xvfb` (opcional para rodar Playwright em ambientes headless)

2. **Instale dependências Python**

    ```bash
    python -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    ```

3. **Configure variáveis de ambiente**

    ```bash
    cp .env.example .env  # se existir
    # Edite .env com suas credenciais Mercado Pago (test token em DEV)
    ```

4. **Aplique migrações e crie usuários de teste**

    ```bash
    python manage.py migrate
    python manage.py createsuperuser  # opcional
    python create_test_users.py       # popula credenciais demo utilizadas pelo Playwright
    ```

5. **Suba o servidor local**

    ```bash
    python manage.py runserver
    ```

6. **(Opcional) Execute o fluxo E2E com Playwright**

    ```bash
    # Requer playwright instalado (npm install && npx playwright install) ou pip install playwright
    xvfb-run -a python scripts/test_subscription_e2e.py
    ```

> Dica: use `./start_dev_with_webhooks.sh` para subir Django + ngrok automaticamente e ter webhooks ativos em sandbox.

## Integracao em outro projeto Django

Se quiser usar apenas os apps sem todo o projeto de demonstração, siga este checklist:

1. **Copie os apps reutilizáveis**
    - `payments/`
    - `subscriptions/`
    - `payments/services` e `subscriptions/services`
    - `templates/payments/` e `templates/subscriptions/` (opcionais)

2. **Atualize `INSTALLED_APPS`**

    ```python
    INSTALLED_APPS += [
         'rest_framework',
         'corsheaders',
         'payments',
         'subscriptions',
    ]
    ```

3. **Inclua URLs**

    ```python
    urlpatterns += [
         path('payments/', include('payments.urls')),
         path('subscriptions/', include('subscriptions.urls')),
    ]
    ```

4. **Variáveis de ambiente obrigatórias**

    ```env
    MP_ACCESS_TOKEN=TEST-XXXXXXXXXXXXXXXXXX
    MP_BASE_API_URL=https://api.mercadopago.com
    MP_PUBLIC_KEY=SEU_PUBLIC_KEY  # usado em templates JS
    ```

5. **Logging recomendado**

    ```python
    LOGGING['loggers']['payments'] = LOGGING['loggers']['subscriptions'] = {
         'handlers': ['file', 'console'],
         'level': 'INFO',
         'propagate': False,
    }
    ```

6. **Migrações**

    ```bash
    python manage.py migrate payments
    python manage.py migrate subscriptions
    ```

7. **Webhooks**
    - Configure os endpoints no painel do Mercado Pago conforme seção [Webhooks](#webhooks).
    - Em sandbox/DEBUG, o app oferece fallback mock para assinaturas quando a API retorna 4xx/5xx por política.

8. **Teste o fluxo completo**
    - Utilize os cartões de teste listados abaixo.
    - Rode o script Playwright para validar o fluxo com customer flow + cartão salvo.

---

## Recursos

- ✅ **Pagamento com Cartão de Crédito** (com parcelamento)
- ✅ **Pagamento via PIX** (QR Code)
- ✅ **Pagamento via Boleto Bancário**
- ✅ **Tratamento robusto de erros**
- ✅ **Idempotência nas requisições**
- ✅ **Logs detalhados**
- ✅ **Interface Admin do Django**
- ✅ **API REST (DRF)**
- ✅ **Webhooks para notificações**
- ✅ **Templates responsivos**
- ✅ **Cache para consultas**
- ✅ **Fluxo de Assinaturas com customer/card salvo e fallback inteligente em sandbox**
- ✅ **Teste E2E automatizado com Playwright**

---

## Instalacao

### 1. Copiar o app para seu projeto

```bash
# Copiar a pasta payments para o diretório do seu projeto Django
cp -r payments /caminho/do/seu/projeto/
```

### 2. Instalar dependências

```bash
pip install -r requirements_django.txt
```

**Dependências principais:**

- Django 5.0.1
- djangorestframework 3.14.0
- python-decouple 3.8
- requests 2.32.3
- django-cors-headers 4.3.1

### 3. Adicionar o app ao projeto

Edite `settings.py` do seu projeto:

```python
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third party apps
    'rest_framework',
    'corsheaders',

    # Local apps
    'payments',  # <-- Adicionar aqui

    # Seus outros apps
]
```

### 4. Configurar Middleware

```python
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',  # <-- Adicionar se usar CORS
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
```

---

## Configuracao

### 1. Variáveis de Ambiente

Crie um arquivo `.env` na raiz do projeto:

```env
# Django
SECRET_KEY=sua-secret-key-aqui
DEBUG=True

# Mercado Pago
MP_ACCESS_TOKEN=seu-access-token-do-mercadopago
MP_BASE_API_URL=https://api.mercadopago.com

# Database (exemplo com PostgreSQL)
DATABASE_URL=postgresql://user:password@localhost:5432/dbname
```

**Como obter o Access Token do Mercado Pago:**

1. Acesse o [Mercado Pago Developers Panel](https://www.mercadopago.com.br/developers/panel)
2. Vá em "Credenciais"
3. Copie o **Access Token de Teste** (para desenvolvimento)
4. Em produção, use o **Access Token de Produção**

### 2. Configurar settings.py

```python
from decouple import config
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = config('SECRET_KEY')
DEBUG = config('DEBUG', default=False, cast=bool)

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
STATIC_ROOT = BASE_DIR / 'staticfiles'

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

# Cache (opcional, mas recomendado)
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'unique-snowflake',
    }
}
```

### 3. Criar diretório de logs

```bash
mkdir logs
```

### 4. Configurar URLs

Edite `urls.py` principal do projeto:

```python
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('payments/', include('payments.urls')),  # <-- Adicionar
]
```

### 5. Rodar Migrations

```bash
python manage.py makemigrations payments
python manage.py migrate
```

### 6. Criar Superuser

```bash
python manage.py createsuperuser
```

### 7. Rodar o servidor

```bash
python manage.py runserver
```

---

## Uso

### Interface Web

Acesse: `http://localhost:8000/payments/`

Você verá a página de checkout com três opções de pagamento.

### Admin Django

Acesse: `http://localhost:8000/admin/`

Visualize e gerencie pagamentos e webhooks.

---

## API Endpoints

### 1. Criar Pagamento

**POST** `/payments/api/create/`

**Request Body (Cartão):**

```json
{
  "payment_method": "card",
  "amount": 100.00,
  "description": "Produto X",
  "email": "user@email.com",
  "identification_number": "12345678909",
  "card_number": "5031433215406351",
  "expiration_month": "12",
  "expiration_year": "2025",
  "security_code": "123",
  "cardholder_name": "APRO",
  "installments": 3
}
```

**Request Body (PIX):**

```json
{
  "payment_method": "pix",
  "amount": 50.00,
  "description": "Produto Y",
  "email": "user@email.com",
  "identification_number": "12345678909"
}
```

**Response:**

```json
{
  "success": true,
  "payment_id": 123,
  "mercadopago_id": "1234567890",
  "status": "approved",
  "data": { ... }
}
```

### 2. Consultar Status

**GET** `/payments/api/<payment_id>/status/`

**Response:**

```json
{
  "id": 123,
  "mercadopago_id": "1234567890",
  "status": "approved",
  "status_display": "Aprovado",
  "amount": "100.00",
  ...
}
```

### 3. Listar Pagamentos

**GET** `/payments/api/`

**Query Params:**

- `status`: Filtrar por status
- `payment_method`: Filtrar por método
- `email`: Filtrar por email

**Response:**

```json
[
  {
    "id": 123,
    "status": "approved",
    ...
  },
  ...
]
```

---

## Webhooks

O MercadoPago envia notificações quando o status de um pagamento ou assinatura muda.

### 📍 Endpoints de Webhook

- **Payments:** `https://seudominio.com/payments/api/webhook/`
- **Subscriptions:** `https://seudominio.com/subscriptions/webhook/`

### 🏠 Desenvolvimento Local (ngrok)

Para testar webhooks localmente, use **ngrok**:

```bash
# Iniciar tudo de uma vez
./start_dev_with_webhooks.sh

# Ou manualmente:
# Terminal 1: Django
python manage.py runserver

# Terminal 2: ngrok
ngrok http 8000
```

**Documentação completa:** [docs/WEBHOOKS_LOCAL_NGROK.md](docs/WEBHOOKS_LOCAL_NGROK.md)

### 🌐 Configurar no Mercado Pago

1. Acesse a [configuração de Webhooks do Mercado Pago](https://www.mercadopago.com.br/developers/panel/webhooks)
2. Adicione as URLs:
   - Payments: `https://SEU-NGROK.ngrok-free.app/payments/api/webhook/`
   - Subscriptions: `https://SEU-NGROK.ngrok-free.app/subscriptions/webhook/`
3. Selecione eventos:
   - **Payments:** `payment.created`, `payment.updated`
   - **Subscriptions:** `subscription.*` (todos)

### 🔍 Monitorar Webhooks

```bash
# Ver logs em tempo real
tail -f logs/mercadopago.log | grep WEBHOOK

# Ver no banco de dados
python manage.py shell
>>> from subscriptions.models import SubscriptionWebhook
>>> SubscriptionWebhook.objects.all().order_by('-created_at')[:5]
```

---

## Testes

### Cartões de Teste

Use os cartões de teste oficiais do MercadoPago:

| Status | Nome | Número | CVV | Validade |
|--------|------|--------|-----|----------|
| Aprovado | APRO | 5031 4332 1540 6351 | 123 | 11/2025 |
| Rejeitado | OTHE | 5031 4332 1540 6351 | 123 | 11/2025 |

**Documentação completa:** [Cartões de teste do Mercado Pago](https://www.mercadopago.com.br/developers/pt/docs/your-integrations/test/cards)

---

## Deploy

### 1. Variáveis de Ambiente (Produção)

```env
DEBUG=False
SECRET_KEY=sua-chave-forte-aqui
MP_ACCESS_TOKEN=seu-token-de-producao
ALLOWED_HOSTS=seudominio.com,www.seudominio.com
```

### 2. Configurações de Segurança

```python
if not DEBUG:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_BROWSER_XSS_FILTER = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = 'DENY'
```

### 3. Coletar Static Files

```bash
python manage.py collectstatic --noinput
```

### 4. Rodar com Gunicorn

```bash
gunicorn seu_projeto.wsgi:application --bind 0.0.0.0:8000
```

---

## 📝 Customização

### Alterar Templates

Copie os templates de `payments/templates/payments/` para `templates/payments/` no seu projeto e customize.

### Estender Models

```python
from payments.models import Payment

class MyPayment(Payment):
    custom_field = models.CharField(max_length=100)

    class Meta:
        proxy = True
```

### Adicionar Métodos de Pagamento

Edite `payments/services/mercadopago.py` e adicione novos métodos.

---

## 🆘 Troubleshooting

### Erro: "MP_ACCESS_TOKEN não configurado"

Verifique se o arquivo `.env` está na raiz e se contém `MP_ACCESS_TOKEN`.

### Pagamento sempre rejeitado

Use cartões de teste oficiais: [Cartões de teste do Mercado Pago](https://www.mercadopago.com.br/developers/pt/docs/your-integrations/test/cards)

### Webhook não funciona

- Verifique se a URL é pública (não localhost)
- Confirme que está configurada no painel MP
- Use ngrok para testes locais

---

## 📚 Referências

- **API MercadoPago**: [Documentação oficial](https://www.mercadopago.com.br/developers/pt/reference)
- **Cartões de Teste**: [Catálogo completo de cartões](https://www.mercadopago.com.br/developers/pt/docs/your-integrations/test/cards)
- **Webhooks**: [Guia de notificações](https://www.mercadopago.com.br/developers/pt/docs/your-integrations/notifications/webhooks)
- **Guia Completo**: `docs/Guia_integracao_MP_Django.md`

---

## 📄 Licença

Distribuído sob a licença MIT. Consulte o arquivo [`LICENSE`](LICENSE) para detalhes e crédito ao desenvolvedor Júnior Melo (`jrmeloafrf@gmail.com`).

---

## 🤝 Contribuindo

Sinta-se à vontade para adaptar este app às suas necessidades!

Para dúvidas ou melhorias, consulte a documentação oficial do MercadoPago.
