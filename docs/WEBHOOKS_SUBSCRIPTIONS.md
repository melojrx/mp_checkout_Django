# Webhooks - Sistema de Assinaturas

## 📡 Endpoint

```
POST /subscriptions/webhook/
```

## 🔐 Segurança

**IMPORTANTE**: Por padrão, o endpoint está configurado com `@csrf_exempt` para aceitar requisições externas do Mercado Pago.

### Validação HMAC (Produção)

Para ambiente de produção, **recomenda-se implementar** a validação de assinatura HMAC conforme documentação oficial:

**Documentação MP**: https://www.mercadopago.com.br/developers/pt/docs/your-integrations/notifications/webhooks

Os headers recebidos são:
- `x-signature`: Assinatura HMAC-SHA256 do payload
- `x-request-id`: ID único da requisição

**Implementação futura**:
```python
def validate_mp_signature(request):
    signature = request.headers.get('x-signature')
    request_id = request.headers.get('x-request-id')
    
    # Extrair ts e hash da signature
    # Formato: ts=1234567890,v1=hash_value
    
    # Calcular HMAC com webhook_secret
    # Comparar com hash recebido
    
    return is_valid
```

## 📋 Eventos Suportados

### 1. Eventos de Assinatura (`subscription.*`)

#### `subscription.created`
Disparado quando uma nova assinatura é criada.

```json
{
    "action": "subscription.created",
    "data": {
        "id": "PREAPPROVAL_ID_123"
    },
    "date_created": "2024-01-15T10:00:00Z",
    "id": "webhook_id",
    "type": "subscription"
}
```

**Processamento**:
1. Busca assinatura local por `mercadopago_preapproval_id`
2. Consulta status atual no MP via `get_subscription()`
3. Sincroniza dados locais

#### `subscription.updated`
Disparado quando dados da assinatura são atualizados.

**Processamento**: Igual a `subscription.created`

#### `subscription.paused`
Disparado quando assinatura é pausada.

**Processamento**:
1. Busca assinatura local
2. Atualiza `status = 'paused'`
3. Registra `last_modified`

#### `subscription.cancelled`
Disparado quando assinatura é cancelada.

**Processamento**:
1. Busca assinatura local
2. Atualiza `status = 'cancelled'`
3. Registra `cancelled_at`

---

### 2. Eventos de Pagamento (`payment.*`)

Estes são pagamentos/cobranças relacionadas às assinaturas (invoices).

#### `payment.created`
Disparado quando uma nova cobrança é gerada.

```json
{
    "action": "payment.created",
    "data": {
        "id": "PAYMENT_ID_456"
    },
    "date_created": "2024-01-15T10:00:00Z",
    "id": "webhook_id",
    "type": "payment"
}
```

**Processamento**:
1. Busca invoice existente por `mercadopago_payment_id`
2. Se encontrada, atualiza dados
3. Se não encontrada, aguarda sincronização (invoice criada após aprovação)

#### `payment.updated`
Disparado quando status do pagamento muda (ex: pending → approved).

**Processamento**: Igual a `payment.created`

**Status possíveis**:
- `pending`: Pagamento pendente
- `approved`: Pagamento aprovado
- `rejected`: Pagamento rejeitado
- `cancelled`: Pagamento cancelado
- `refunded`: Pagamento estornado

## 🔄 Fluxo de Processamento

### 1. Recebimento
```
Mercado Pago → POST /subscriptions/webhook/ → webhook_view()
```

### 2. Validação
- ✅ Action válida (`subscription.*` ou `payment.*`)
- ✅ Resource ID presente (`data.id`)
- ⚠️ HMAC signature (não implementado)

### 3. Registro
```python
webhook = SubscriptionWebhook.objects.create(
    action=action,
    resource_id=resource_id,
    data=data,
    processed=False
)
```

### 4. Roteamento
- `subscription.*` → `process_subscription_event()`
- `payment.*` → `process_payment_event()`

### 5. Sincronização
- Consulta API do MP
- Atualiza modelos locais (`Subscription`, `Invoice`)
- Marca webhook como processado

### 6. Retry (em caso de erro)
```python
webhook.increment_retry(error_message)
# retry_count += 1
# max retries = 5 (configurável)
```

## 📊 Modelo de Dados

### SubscriptionWebhook

```python
class SubscriptionWebhook(models.Model):
    subscription = ForeignKey(Subscription, null=True)  # Pode ser null (webhook antes da criação local)
    action = CharField(max_length=50, choices=ACTION_CHOICES)
    resource_id = CharField(max_length=100)  # preapproval_id ou payment_id
    data = JSONField()  # Payload completo do webhook
    processed = BooleanField(default=False)
    processed_at = DateTimeField(null=True)
    error_message = TextField(blank=True)
    retry_count = IntegerField(default=0)
    received_at = DateTimeField(auto_now_add=True)
```

**Índices**:
- `(resource_id, action)`: Busca rápida por duplicatas
- `(processed, received_at)`: Filas de processamento

## 🧪 Testando Webhooks

### 1. Ambiente Local (ngrok)

**Instalar ngrok**:
```bash
# Instalar
brew install ngrok  # macOS
# ou baixar em: https://ngrok.com/download

# Autenticar
ngrok config add-authtoken SEU_TOKEN

# Expor porta 8000
ngrok http 8000
```

**URL gerada**:
```
https://abc123.ngrok.io
```

**Configurar no MP**:
```
Webhook URL: https://abc123.ngrok.io/subscriptions/webhook/
```

### 2. Simular Webhook Manual

**Criar arquivo `test_webhook.json`**:
```json
{
    "action": "subscription.created",
    "data": {
        "id": "SEU_PREAPPROVAL_ID"
    },
    "date_created": "2024-01-15T10:00:00Z",
    "id": "test_webhook_1",
    "type": "subscription"
}
```

**Enviar via curl**:
```bash
curl -X POST http://localhost:8000/subscriptions/webhook/ \
  -H "Content-Type: application/json" \
  -d @test_webhook.json
```

**Resposta esperada**:
```json
{
    "status": "ok",
    "webhook_id": 123
}
```

### 3. Verificar no Admin

Acesse: `http://localhost:8000/admin/subscriptions/subscriptionwebhook/`

Verifique:
- ✅ Webhook registrado
- ✅ `processed = True`
- ✅ `processed_at` preenchido
- ✅ `error_message` vazio

### 4. Logs

```bash
tail -f logs/mercadopago.log
```

**Logs esperados**:
```
[WEBHOOK] Recebido - Action: subscription.created
[WEBHOOK] Resource ID: PREAPPROVAL_ID_123
[WEBHOOK] Registro #123 criado
[WEBHOOK] Processando evento de assinatura: subscription.created - PREAPPROVAL_ID_123
[WEBHOOK] Assinatura encontrada: 45
[WEBHOOK] Assinatura 45 atualizada - Status: pending -> active
[WEBHOOK] Webhook #123 processado com sucesso
```

## 🚀 Configuração no Mercado Pago

### 1. Acessar Dashboard MP

https://www.mercadopago.com.br/developers/panel/app

### 2. Selecionar Aplicação

Escolha sua aplicação de produção ou sandbox.

### 3. Configurar Webhooks

**Menu**: Webhooks → Nova URL

**Campos**:
- **URL**: `https://seudominio.com/subscriptions/webhook/`
- **Eventos**:
  - ✅ Subscriptions (Assinaturas)
  - ✅ Payments (Pagamentos)

**Importante**:
- ⚠️ URL deve ser HTTPS (obrigatório)
- ⚠️ Domínio acessível publicamente
- ⚠️ Não usar localhost ou IPs privados

### 4. Testar Integração

MP envia webhook de teste automaticamente ao salvar.

**Verificar**:
1. Webhook recebido
2. Status code 200 retornado
3. Registro criado no banco

### 5. Monitorar

**Dashboard MP → Webhooks → Histórico**

Visualize:
- Webhooks enviados
- Status das respostas
- Retries automáticos do MP

## 🔧 Troubleshooting

### Webhook não recebido

**Causas comuns**:
1. URL não configurada no MP
2. Firewall bloqueando requisições
3. SSL inválido/expirado
4. Endpoint retornando erro

**Verificar**:
```bash
# Testar endpoint manualmente
curl -X POST http://localhost:8000/subscriptions/webhook/ \
  -H "Content-Type: application/json" \
  -d '{"action":"subscription.created","data":{"id":"test"}}'

# Verificar logs Django
tail -f logs/mercadopago.log

# Verificar Dashboard MP
# Webhooks → Histórico → Ver detalhes
```

### Webhook não processado

**Verificar**:
1. `SubscriptionWebhook.processed = False`
2. `error_message` preenchido
3. `retry_count > 0`

**Causas comuns**:
- Assinatura não existe localmente
- Erro ao consultar API MP
- Timeout na requisição

**Solução**:
```python
# Reprocessar webhook manualmente
from subscriptions.views import process_subscription_event
from subscriptions.models import SubscriptionWebhook

webhook = SubscriptionWebhook.objects.get(id=123)
process_subscription_event(webhook, webhook.resource_id, webhook.action)
```

### Duplicatas

MP pode enviar o mesmo webhook múltiplas vezes (retry).

**Proteção**:
- Índice único em `(resource_id, action)` (não implementado - permite duplicatas para auditoria)
- Verificar `processed = True` antes de reprocessar
- Usar `get_or_create` ao criar registros relacionados

## 📚 Referências

- **Documentação MP - Webhooks**: https://www.mercadopago.com.br/developers/pt/docs/your-integrations/notifications/webhooks
- **Documentação MP - Subscriptions**: https://www.mercadopago.com.br/developers/pt/docs/subscriptions/integration-configuration/notifications
- **API Reference**: https://www.mercadopago.com.br/developers/pt/reference

## ✅ Checklist de Produção

Antes de ir para produção, certifique-se:

- [ ] URL webhook configurada no Dashboard MP
- [ ] HTTPS habilitado (certificado válido)
- [ ] Validação HMAC implementada (recomendado)
- [ ] Logs configurados e funcionando
- [ ] Retry logic testada
- [ ] Admin configurado para monitorar webhooks
- [ ] Testes manuais realizados
- [ ] Webhook de teste do MP recebido com sucesso
- [ ] Documentação atualizada

---

**Última atualização**: 2024-01-15
**Versão**: 1.0
