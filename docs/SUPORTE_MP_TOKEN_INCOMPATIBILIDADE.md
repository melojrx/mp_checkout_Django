# 🎫 Ticket de Suporte - MercadoPago API
## Incompatibilidade de Token em Subscriptions (Preapproval)

---

## 📋 Informações do Ticket

- **Data:** 03/10/2025
- **Integrador:** pycodebr/mp_checkout_django
- **Ambiente:** Sandbox (TEST credentials)
- **Tipo de Integração:** API Subscriptions (Preapproval)
- **Severidade:** Alta - Bloqueando implementação de subscriptions

---

## 🔴 Resumo do Problema

Estamos implementando subscriptions (assinaturas recorrentes) seguindo a documentação oficial do MercadoPago, porém o endpoint `/preapproval` está retornando **404 "Card token service not found"** ao tentarmos criar uma subscription com `card_token_id`, mesmo seguindo exatamente os exemplos da documentação.

### Erro Específico
```json
{
  "message": "Card token service not found",
  "status": 404
}
```

---

## 🧪 Testes Realizados

### ✅ 1. Tokenização Funciona Corretamente

Testamos a criação de tokens via **dois métodos diferentes** e ambos funcionam:

#### Método A: Backend API (`/v1/card_tokens`)
```bash
curl -X POST "https://api.mercadopago.com/v1/card_tokens" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer TEST-3362724319029527-100217-763c425760a8d10a3783a9fef7c494bb-29862764" \
  -d '{
    "card_number": "5031433215406351",
    "expiration_month": 11,
    "expiration_year": 2030,
    "security_code": "123",
    "cardholder": {
      "name": "APRO",
      "identification": {
        "type": "CPF",
        "number": "12345678909"
      }
    }
  }'
```

**Resultado:** ✅ **SUCESSO**
```json
{
  "id": "929924af605d5f0db5d0cb342de6db95",
  "status": "active",
  "first_six_digits": "503143",
  "last_four_digits": "6351",
  "cardholder": {
    "name": "APRO",
    "identification": {
      "type": "CPF",
      "number": "12345678909"
    }
  },
  "date_created": "2025-10-03T09:39:22.870-04:00",
  "luhn_validation": true,
  "live_mode": false
}
```

#### Método B: Frontend SDK (`mp.fields.createCardToken()`)
```javascript
const mp = new MercadoPago('TEST-3362724319029527-100217-763c425760a8d10a3783a9fef7c494bb-29862764');
const cardToken = await mp.fields.createCardToken({
  cardholderName: 'APRO',
  identificationType: 'CPF',
  identificationNumber: '12345678909'
});
```

**Resultado:** ✅ **SUCESSO** - Token gerado com ID válido

---

### ❌ 2. Subscription (Preapproval) Falha com Token

Após gerar o token com sucesso, tentamos criar a subscription:

```bash
curl -X POST "https://api.mercadopago.com/preapproval" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer TEST-3362724319029527-100217-763c425760a8d10a3783a9fef7c494bb-29862764" \
  -d '{
    "preapproval_plan_id": "ba391cfabc0846bfaecf1f4e87b3feeb",
    "payer_email": "test_user_123@testuser.com",
    "card_token_id": "929924af605d5f0db5d0cb342de6db95",
    "reason": "Plano Básico",
    "external_reference": "test-1727966362",
    "auto_recurring": {
      "frequency": 1,
      "frequency_type": "months",
      "start_date": "2025-10-03T13:39:22.000Z",
      "transaction_amount": 99.90,
      "currency_id": "BRL"
    },
    "status": "authorized"
  }'
```

**Resultado:** ❌ **FALHA**
```json
{
  "message": "Card token service not found",
  "status": 404
}
```

---

## 📚 Referências da Documentação Oficial

Seguimos **exatamente** os exemplos da documentação oficial:

### Exemplo 1: Subscription com Plano Associado
**Fonte:** https://github.com/mercadopago/devsite-docs/blob/development/guides/subscriptions/subscriptions-associated-plan.pt.md

```bash
curl -X POST \
  'https://api.mercadopago.com/preapproval' \
  -H 'Authorization: Bearer YOUR_ACCESS_TOKEN' \
  -H 'Content-Type: application/json' \
  -d '{
    "preapproval_plan_id": "2c938084726fca480172750000000000",
    "reason": "Yoga classes",
    "external_reference": "YG-1234",
    "payer_email": "test_user@testuser.com",
    "card_token_id": "e3ed6f098462036dd2cbabe314b9de2a",
    "auto_recurring": {
      "frequency": 1,
      "frequency_type": "months",
      "start_date": "2020-06-02T13:07:14.260Z",
      "end_date": "2022-07-20T15:59:52.581Z",
      "transaction_amount": 10,
      "currency_id": "ARS"
    },
    "back_url": "https://www.mercadopago.com.ar",
    "status": "authorized"
  }'
```

### Exemplo 2: Subscription Sem Plano (Authorized Payment)
**Fonte:** https://github.com/mercadopago/devsite-docs/blob/development/guides/subscriptions/subscription-no-associated-plan-authorized-payments.pt.md

```bash
curl -X POST \
  'https://api.mercadopago.com/preapproval'\
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer TEST-2151****' \
  -H 'X-scope: stage' \
  --data-raw '{ 
    "back_url": "https://www.google.com",
    "reason": "Test Subscription",
    "auto_recurring": {
      "frequency": 1,
      "frequency_type": "months",
      "start_date": "2020-06-02T13:07:14.260Z",
      "end_date": "2022-07-20T15:59:52.581Z",
      "transaction_amount": 10,
      "currency_id": "ARS"
    },
    "payer_email": "test_user+1020927396@testuser.com",
    "card_token_id": "{{CARD_TOKEN}}",
    "status": "authorized"
  }'
```

**Ambos os exemplos mostram uso de `card_token_id` com `/preapproval`**

---

## 🔍 Análise Técnica

### Tokens de Pagamento vs. Tokens de Subscription

Observamos que:

1. ✅ Tokens gerados por `/v1/card_tokens` funcionam perfeitamente com `/v1/payments` (pagamentos únicos)
2. ❌ Os mesmos tokens falham com `/preapproval` (subscriptions)
3. ❌ Tokens gerados por `mp.fields.createCardToken()` também falham com `/preapproval`

**Hipótese:** Pode haver tipos diferentes de tokens ou o endpoint `/preapproval` pode estar esperando um formato/fonte diferente de token?

### Validação do Token

O token gerado:
- ✅ Tem estrutura válida (32 caracteres hexadecimais)
- ✅ Retorna `status: "active"`
- ✅ Passa validação de Luhn
- ✅ Contém todos os dados do cartão (first_six_digits, last_four_digits, etc.)
- ✅ Foi criado com credenciais de TEST válidas
- ✅ O cartão usado é um cartão de teste oficial (5031433215406351 - APRO)

### Validação do Plano

O plano usado (`ba391cfabc0846bfaecf1f4e87b3feeb`):
- ✅ Existe e está ativo
- ✅ Retorna HTTP 200 quando consultado via `GET /preapproval_plan/{id}`
- ✅ Possui todos os campos obrigatórios configurados

### Validação do Payload

Nosso payload de subscription:
- ✅ Segue exatamente a estrutura da documentação
- ✅ Inclui `auto_recurring` (mesmo usando plano)
- ✅ Email está no formato correto (`@testuser.com`)
- ✅ CPF é válido (formato e dígitos verificadores)
- ✅ Todos os campos obrigatórios estão presentes

---

## 🧩 Testes Adicionais Realizados

### Teste 1: Com e Sem `auto_recurring`
❌ Ambas as variações falharam com mesmo erro 404

### Teste 2: Diferentes Métodos de Tokenização
❌ Backend (`/v1/card_tokens`) e Frontend (`mp.fields.createCardToken()`) - ambos falharam

### Teste 3: Diferentes Cartões de Teste
Testamos com:
- ✅ Mastercard 5031433215406351 (APRO)
- ✅ Visa 4509953566233704 (APRO)
- ✅ Amex 371449635398431 (APRO)

❌ Todos retornaram mesmo erro 404

### Teste 4: Com e Sem Plano Associado
❌ Ambos os cenários (com `preapproval_plan_id` e sem) falharam

### Teste 5: Validação de Pagamentos Únicos
Para confirmar que não é problema de credenciais, testamos pagamento único:

```bash
curl -X POST "https://api.mercadopago.com/v1/payments" \
  -H "Authorization: Bearer TEST-3362724319029527-100217-..." \
  -d '{
    "transaction_amount": 100,
    "token": "929924af605d5f0db5d0cb342de6db95",
    "installments": 1,
    "payment_method_id": "master",
    "payer": {"email": "test_user@testuser.com"}
  }'
```

✅ **SUCESSO** - Pagamento aprovado (ID: 1341495931)

**Isso confirma que:**
- ✅ Credenciais estão corretas
- ✅ Token é válido
- ✅ Problema é específico do endpoint `/preapproval`

---

## 💻 Ambiente de Testes

### Credenciais Utilizadas
```
Access Token: TEST-3362724319029527-100217-763c425760a8d10a3783a9fef7c494bb-29862764
Public Key: TEST-3362724319029527-100217-c7869ff3ebde9c1dc3a9c27cf52af00c-29862764
User ID: 29862764
Country: BR (Brasil)
```

### Dados de Teste
```
Payer Email: test_user_123@testuser.com
CPF: 12345678909
Card: 5031433215406351 (Mastercard - APRO)
CVV: 123
Expiry: 11/2030
Holder: APRO
```

### Stack Tecnológica
```
Backend: Python 3.12.3 + Django 5.1.1
Frontend: JavaScript + MercadoPago SDK v2
Testing: Playwright + pytest
Environment: Linux Ubuntu 22.04
```

---

## 📊 Evidências

### Log Completo do Teste
```bash
# 1. Criando card token...
POST https://api.mercadopago.com/v1/card_tokens
Response: 201 CREATED
Body: {"id":"929924af605d5f0db5d0cb342de6db95","status":"active",...}

# 2. Criando assinatura COM auto_recurring...
POST https://api.mercadopago.com/preapproval
Response: 404 NOT FOUND
Body: {"message":"Card token service not found","status":404}
```

### Script de Reprodução
Criamos um script bash completo que reproduz o problema:

```bash
#!/bin/bash
# Disponível em: /tmp/test_mp_subscription.sh

ACCESS_TOKEN="TEST-3362724319029527-100217-763c425760a8d10a3783a9fef7c494bb-29862764"
PLAN_ID="ba391cfabc0846bfaecf1f4e87b3feeb"

# 1. Gerar token
TOKEN_RESPONSE=$(curl -s -X POST "https://api.mercadopago.com/v1/card_tokens" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -d '{
    "card_number": "5031433215406351",
    "expiration_month": 11,
    "expiration_year": 2030,
    "security_code": "123",
    "cardholder": {
      "name": "APRO",
      "identification": {"type": "CPF", "number": "12345678909"}
    }
  }')

CARD_TOKEN=$(echo $TOKEN_RESPONSE | jq -r '.id')

# 2. Criar subscription (FALHA AQUI)
curl -X POST "https://api.mercadopago.com/preapproval" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -d "{
    \"preapproval_plan_id\": \"$PLAN_ID\",
    \"payer_email\": \"test_user_123@testuser.com\",
    \"card_token_id\": \"$CARD_TOKEN\",
    \"reason\": \"Plano Básico\",
    \"auto_recurring\": {
      \"frequency\": 1,
      \"frequency_type\": \"months\",
      \"start_date\": \"$(date -u +%Y-%m-%dT%H:%M:%S.000Z)\",
      \"transaction_amount\": 99.90,
      \"currency_id\": \"BRL\"
    },
    \"status\": \"authorized\"
  }"
```

---

## ❓ Perguntas ao Suporte

1. **O endpoint `/preapproval` aceita tokens gerados por `/v1/card_tokens`?**
   - Se não, qual é o endpoint correto para gerar tokens para subscriptions?

2. **Existe diferença entre tokens para pagamentos únicos vs. subscriptions?**
   - A documentação não menciona isso explicitamente

3. **O ambiente sandbox suporta `card_token_id` em `/preapproval`?**
   - Seria uma limitação do ambiente de testes?

4. **Qual é a forma correta de implementar subscriptions com cartão no sandbox?**
   - Devemos usar o fluxo customer/card ao invés de token direto?
   - Existe documentação específica para o ambiente de testes?

5. **Os exemplos da documentação estão atualizados?**
   - Os snippets de código que encontramos mostram uso de `card_token_id`, mas não funcionam na prática

---

## 🎯 Impacto no Negócio

Este bloqueio está impedindo:
- ✅ Implementação completa de sistema de assinaturas recorrentes
- ✅ Testes E2E automatizados (87,5% de sucesso, falha apenas na criação da subscription)
- ✅ Validação do fluxo completo antes de ir para produção
- ✅ Integração com sistema de billing

Já investimos ~20 horas de desenvolvimento seguindo a documentação oficial e realizando testes extensivos, mas continuamos bloqueados neste ponto específico.

---

## 🙏 Solicitação

Solicitamos orientação sobre:

1. **Método correto para tokenização de cartões em subscriptions**
2. **Se há limitações no sandbox que não estão documentadas**
3. **Exemplos de código atualizados que funcionem no ambiente atual**
4. **Alternativa válida caso `card_token_id` não seja suportado no sandbox**

---

## 📎 Anexos

- ✅ Script bash completo de reprodução: `/tmp/test_mp_subscription.sh`
- ✅ Logs completos do teste E2E: `docs/RESULTADO_TESTE_E2E_PLAYWRIGHT.md`
- ✅ Implementação Django: `subscriptions/services/mercadopago_subscriptions.py`
- ✅ Pesquisa na documentação via Context7 MCP: 87 snippets analisados
- ✅ Teste manual documentado: `docs/TESTE_MANUAL_TOKEN.md`

---

## 📧 Contato

- **Repository:** https://github.com/pycodebr/mp_checkout
- **Email:** [Inserir email de contato]
- **Disponibilidade:** Segunda a Sexta, 9h-18h BRT
- **Urgência:** Alta - Bloqueando lançamento

---

## 🔄 Atualizações

### 03/10/2025 - 10:00 BRT
- ✅ Testes iniciais com `/v1/card_tokens` e `/preapproval`
- ✅ Validação com curl (sem Django, para isolar problema)
- ✅ Pesquisa na documentação oficial via Context7
- ✅ Confirmação de que o problema não é na implementação Django

### 03/10/2025 - 13:30 BRT
- ✅ Adicionado teste com `auto_recurring` no payload
- ✅ Testados múltiplos cartões de teste
- ✅ Validação de pagamentos únicos (sucesso) vs subscriptions (falha)
- ✅ Criação deste documento para suporte

---

**Aguardamos retorno e agradecemos a atenção!**

*Este documento foi gerado automaticamente a partir de testes extensivos e pesquisa na documentação oficial do MercadoPago.*
