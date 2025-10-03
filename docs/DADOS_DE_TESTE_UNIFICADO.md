# 🧪 Dados Completos para Testes - MercadoPago

## 📋 Índice

1. [Usuários de Teste](#-usuários-de-teste-mercado-pago)
2. [Cartões de Teste](#-cartões-de-teste-brasil)
3. [Cenários por Nome do Titular](#-cenários-de-teste-por-nome-do-titular)
4. [CPFs de Teste](#-cpfs-de-teste)
5. [Dados do Pagador](#-dados-do-pagador)
6. [Exemplos de API](#-exemplos-de-teste-para-api)
7. [Fluxo de Teste Completo](#-fluxo-de-teste-completo)
8. [Verificação de Resultados](#-verificação-de-resultados)
9. [Troubleshooting](#-troubleshooting)
10. [Checklist](#-checklist-de-testes)

---

## 👥 Usuários de Teste Mercado Pago

### 🏪 Vendedor 1

- **Tipo**: Vendedor
- **País**: Brasil 🇧🇷
- **User ID**: 2902298258
- **Usuário**: TESTUSER2367...
- **Senha**: DnA4EWyFbf
- **Uso**: Credenciais para receber pagamentos (seller)

### 🛒 Comprador 1

- **Tipo**: Comprador
- **País**: Brasil 🇧🇷
- **User ID**: 2902306280
- **Usuário**: TESTUSER2500...
- **Senha**: PaFeYrosyX
- **Email**: test_user_123@testuser.com
- **Uso**: Testar fluxo de compra/assinatura (buyer)

### 🔧 Integrador 1

- **Tipo**: Integrador
- **País**: Brasil 🇧🇷
- **User ID**: 2902298260
- **Usuário**: TESTUSER4985...
- **Senha**: 4XZO1O3mSH
- **Uso**: Integrações marketplace

---

## 💳 Cartões de Teste (Brasil)

### ✅ Mastercard - Aprovado

```text
Número: 5031 4332 1540 6351
CVV: 123
Validade: 11/30
CPF: 12345678909
Nome: APRO
```

### ✅ Visa - Aprovado

```text
Número: 4235 6477 2802 5682
CVV: 123
Validade: 11/30
CPF: 12345678909
Nome: APRO
```

### ✅ American Express - Aprovado

```text
Número: 3753 651535 56885
CVV: 1234 (4 dígitos)
Validade: 11/30
CPF: 12345678909
Nome: APRO
```

### ✅ Elo Débito - Aprovado

```text
Número: 5067 7667 8388 8311
CVV: 123
Validade: 11/30
CPF: 12345678909
Nome: APRO
```

---

## 🎭 Cenários de Teste por Nome do Titular

Use o **mesmo número de cartão** e altere apenas o **nome do titular** para simular diferentes cenários:

| Nome do Titular | Status | Código | Descrição | CPF Obrigatório |
|----------------|---------|--------|-----------|-----------------|
| **APRO** | Aprovado | `approved` | ✅ Pagamento aprovado | 12345678909 |
| **OTHE** | Recusado | `rejected` | ❌ Erro geral | 12345678909 |
| **CONT** | Pendente | `pending` | ⏳ Pagamento pendente | - |
| **CALL** | Recusado | `rejected` | 📞 Validação necessária | - |
| **FUND** | Recusado | `rejected` | 💰 Saldo insuficiente | - |
| **SECU** | Recusado | `rejected` | 🔒 CVV inválido | - |
| **EXPI** | Recusado | `rejected` | 📅 Cartão vencido | - |
| **FORM** | Recusado | `rejected` | 📋 Erro no formulário | - |

---

## 📝 CPFs de Teste

### CPF para Testes Aprovados

```text
CPF: 123.456.789-09
Formato numérico: 12345678909
```

**Uso**: Usar este CPF com qualquer cartão para simular **aprovações**.

⚠️ **Importante**: Para testes com nome **APRO** ou **OTHE**, o CPF **12345678909** é **obrigatório**.

---

## 📧 Dados do Pagador

### Email para Testes de Assinaturas

```text
test_user_123@testuser.com
```

**Importante**: Para assinaturas (preapproval), o Mercado Pago exige emails no domínio `@testuser.com` em ambiente de teste.

### Para PIX e Pagamentos Únicos

```json
{
  "email": "test_user_123@testuser.com",
  "identification_number": "12345678909"
}
```

### Para Boleto (Dados Completos)

```json
{
  "email": "test_user_123@testuser.com",
  "first_name": "Test",
  "last_name": "User",
  "identification_number": "12345678909",
  "zip_code": "01310100",
  "street_name": "Avenida Paulista",
  "street_number": "1000",
  "neighborhood": "Bela Vista",
  "city": "São Paulo",
  "federal_unit": "SP"
}
```

---

## 🧪 Exemplos de Teste para API

### 1. Teste de Assinatura (Subscription)

```bash
# 1. Login no sistema Django
curl -X POST http://localhost:8000/login/ \
  -d "username=testuser&password=test123"

# 2. Criar assinatura no Plano Básico (ID 1)
curl -X POST http://localhost:8000/subscriptions/subscribe/ \
  -H "Content-Type: application/json" \
  -H "X-CSRFToken: YOUR_CSRF_TOKEN" \
  -d '{
    "plan_id": 1,
    "card_token": "TOKEN_GERADO_MP_SDK",
    "payer_email": "test_user_123@testuser.com",
    "payer_identification": "12345678909",
    "use_customer_flow": false
  }'
```

### 2. Pagamento com Cartão (Aprovado)

```bash
curl -X POST http://localhost:8000/api/create/ \
  -H "Content-Type: application/json" \
  -d '{
    "payment_method": "card",
    "amount": 100.00,
    "description": "Teste de Pagamento",
    "email": "test_user_123@testuser.com",
    "identification_number": "12345678909",
    "card_number": "5031433215406351",
    "expiration_month": "11",
    "expiration_year": "2030",
    "security_code": "123",
    "cardholder_name": "APRO",
    "installments": 1
  }'
```

### 3. Pagamento PIX

```bash
curl -X POST http://localhost:8000/api/create/ \
  -H "Content-Type: application/json" \
  -d '{
    "payment_method": "pix",
    "amount": 50.00,
    "description": "Teste PIX",
    "email": "test_user_123@testuser.com",
    "identification_number": "12345678909"
  }'
```

### 4. Pagamento Boleto

```bash
curl -X POST http://localhost:8000/api/create/ \
  -H "Content-Type: application/json" \
  -d '{
    "payment_method": "boleto",
    "amount": 75.00,
    "description": "Teste Boleto",
    "email": "test_user_123@testuser.com",
    "identification_number": "12345678909",
    "first_name": "Test",
    "last_name": "User",
    "zip_code": "01310100",
    "street_name": "Avenida Paulista",
    "street_number": "1000",
    "neighborhood": "Bela Vista",
    "city": "São Paulo",
    "federal_unit": "SP"
  }'
```

---

## 🧪 Fluxo de Teste Completo

### 1️⃣ Teste de Aprovação (Happy Path)

```javascript
// Dados do formulário
Email: test_user_123@testuser.com
CPF: 123.456.789-09

// Cartão
Número: 5031 4332 1540 6351
Mês: 11
Ano: 30
CVV: 123
Nome: APRO  // ← Nome especial para aprovação

// Resultado esperado
✅ Token gerado com sucesso
✅ Assinatura criada
✅ Status: authorized
✅ Redirecionamento para /subscriptions/my-subscriptions-page/
```

### 2️⃣ Teste de Recusa por Saldo

```javascript
// Dados do formulário
Email: test_user_123@testuser.com
CPF: 123.456.789-09

// Cartão
Número: 4235 6477 2802 5682  // Visa
Mês: 11
Ano: 30
CVV: 123
Nome: FUND  // ← Simula saldo insuficiente

// Resultado esperado
✅ Token gerado
❌ Assinatura recusada
❌ Mensagem: "Saldo insuficiente"
```

### 3️⃣ Teste de Recusa por CVV Inválido

```javascript
// Dados do formulário
Email: test_user_123@testuser.com
CPF: 123.456.789-09

// Cartão
Número: 5031 4332 1540 6351
Mês: 11
Ano: 30
CVV: 123
Nome: SECU  // ← Simula CVV inválido

// Resultado esperado
✅ Token gerado
❌ Assinatura recusada
❌ Mensagem: "Código de segurança inválido"
```

### 4️⃣ Teste de Pagamento Pendente

```javascript
// Dados do formulário
Email: test_user_123@testuser.com
CPF: 123.456.789-09

// Cartão
Número: 3753 651535 56885  // Amex
Mês: 11
Ano: 30
CVV: 1234  // 4 dígitos
Nome: CONT  // ← Simula pagamento pendente

// Resultado esperado
✅ Token gerado
⏳ Assinatura pendente
⏳ Status: pending
```

### 5️⃣ Teste de Trial Gratuito

```javascript
// Plano: Profissional com 7 dias grátis

// Formulário
Email: test_user_123@testuser.com
CPF: 123.456.789-09
Cartão: 4235 6477 2802 5682  // Visa
Validade: 11/30
CVV: 123
Nome: APRO

// Comportamento esperado:
✅ Assinatura criada
🎁 7 dias de trial gratuito ativado
📅 Primeira cobrança em 7 dias
📧 Email de confirmação
```

---

## 🔍 Verificação de Resultados

### 1. Verificar no Admin Django

```text
URL: http://127.0.0.1:8000/admin/

Verificar:
- Subscription model
  - ID da assinatura MP
  - Status (authorized, pending, cancelled)
  - Data de criação
  - Próxima cobrança
```

### 2. Verificar Logs

```bash
# Logs do Django
tail -f logs/mercadopago.log

# Procurar por:
✅ "Assinatura criada com sucesso"
✅ "Token gerado: abc123..."
❌ "Erro MP Subscriptions 400: ..."
```

### 3. Verificar no Painel do MercadoPago

```text
URL: https://www.mercadopago.com.br/developers/panel/app/3362724319029527

Seções:
- Assinaturas → Ver todas as assinaturas criadas
- Webhooks → Ver notificações recebidas
- Logs → Ver requisições da API
```

### 4. Verificar Webhooks (com ngrok rodando)

```bash
# Ver requisições recebidas
http://127.0.0.1:4040/inspect/http

# Endpoint esperado
POST https://xxxxx.ngrok-free.app/subscriptions/webhook/

# Eventos:
- subscription.created
- subscription.updated
- subscription.cancelled
- payment.created
```

---

## 🌐 Testar via Interface Web

1. **Acesse**: <http://localhost:8000/subscriptions/>
2. **Selecione o plano** desejado
3. **Preencha os campos** com os dados de teste
4. **Clique em "Assinar Agora"**

---

## 🔧 Troubleshooting

### Erro: "Card token service not found" (404)

**Causa**: Token criado via `/v1/card_tokens` não é compatível com `/preapproval`.  
**Solução**: Use `mp.fields.createCardToken()` do SDK JavaScript v2 no frontend.

### Erro: "invalid domain user email" (400)

**Causa**: Email não termina com `@testuser.com` em ambiente de teste.  
**Solução**: Use sempre emails como `test_user_xxx@testuser.com` para assinaturas.

### Erro: "Unauthorized" (401)

**Causa**: Access Token inválido ou expirado.  
**Solução**: Verifique se o token no `.env` começa com `TEST-` para ambiente de teste.

### Erro: "Invalid card number"

**Causa**: Cartão não é de teste válido.  
**Solução**: Usar cartões da tabela acima.

### Erro: "Invalid CPF"

**Causa**: CPF de teste incorreto.  
**Solução**: Usar **12345678909** (sem pontos/traços).

### Erro: "Preapproval plan not found"

**Causa**: Plan ID não existe ou está incorreto.  
**Solução**: Criar plano primeiro ou verificar ID no database.

### Assinatura não aparece no Admin

**Causa**: Webhook não foi recebido ou processado.  
**Solução**: Verifique se o ngrok está rodando e a URL está configurada no MP.

### Webhook não recebe notificações

**Causa**: ngrok não está rodando ou URL não configurada.  
**Solução**:

1. Verificar `ngrok http 8000` está ativo
2. Configurar URL no painel do MP
3. Verificar logs em `http://127.0.0.1:4040`

---

## 📚 Documentação Oficial

- **Documentação MP**: <https://www.mercadopago.com.br/developers/pt>
- **Subscriptions**: <https://www.mercadopago.com.br/developers/pt/docs/subscriptions>
- **API Reference**: <https://www.mercadopago.com.br/developers/pt/reference>
- **Cartões de Teste**: <https://www.mercadopago.com.br/developers/pt/docs/your-integrations/test/cards>
- **Status MP**: <https://status.mercadopago.com>
- **Postman Collection**: <https://documenter.getpostman.com/view/15366798/2sAXjKasp4>

---

## ⚠️ Observações Importantes

1. **Modo Sandbox**: Certifique-se de que está usando o Access Token de **TESTE** no `.env`
2. **PIX em Teste**: O QR Code gerado é válido apenas em ambiente de teste
3. **Boleto em Teste**: O boleto gerado não pode ser pago em banco real
4. **Valores**: Qualquer valor pode ser usado em ambiente de teste
5. **CPF de Teste**: Use CPFs fictícios (como 12345678909) em testes
6. **Email para Assinaturas**: Sempre use domínio `@testuser.com`

---

## 🎯 Checklist de Testes

### Preparação

- [ ] Servidor Django rodando (`python manage.py runserver`)
- [ ] ngrok rodando (`ngrok http 8000`)
- [ ] Webhook configurado no painel do MP
- [ ] Planos criados no database (4 planos)
- [ ] Usuário de teste criado (testuser/test123)

### Pagamentos Únicos

- [ ] Pagamento com Cartão Aprovado (APRO)
- [ ] Pagamento com Cartão Rejeitado - Erro Geral (OTHE)
- [ ] Pagamento com Cartão Rejeitado - Saldo Insuficiente (FUND)
- [ ] Pagamento com Cartão Rejeitado - CVV Inválido (SECU)
- [ ] Pagamento com Cartão Pendente (CONT)
- [ ] Pagamento PIX (Gerar QR Code)
- [ ] Pagamento Boleto (Gerar URL)
- [ ] Consultar Status de Pagamento
- [ ] Listar Pagamentos

### Assinaturas (Subscriptions)

- [ ] Criar assinatura - Plano Básico (aprovado com APRO)
- [ ] Criar assinatura - Plano Profissional (com trial 7 dias)
- [ ] Criar assinatura - Plano Enterprise (com trial 14 dias)
- [ ] Criar assinatura - Plano Anual
- [ ] Criar assinatura com FUND (saldo insuficiente)
- [ ] Criar assinatura com SECU (CVV inválido)
- [ ] Criar assinatura com CONT (pendente)
- [ ] Pausar assinatura ativa
- [ ] Retomar assinatura pausada
- [ ] Cancelar assinatura
- [ ] Listar minhas assinaturas
- [ ] Webhook subscription.created
- [ ] Webhook payment.created (primeira cobrança)

### Sistema

- [ ] Verificar Logs em `logs/mercadopago.log`
- [ ] Verificar Pagamentos no Admin Django
- [ ] Verificar Assinaturas no Admin Django
- [ ] Validar dados salvos no banco (SQLite)

---

## 📞 Suporte

- **Documentação MP**: <https://www.mercadopago.com.br/developers/pt>
- **Status MP**: <https://status.mercadopago.com>
- **Comunidade**: <https://www.mercadopago.com.br/developers/pt/support>

---

**Última atualização**: 03/10/2025  
**Versão do Doc**: 2.0  
**Status**: ✅ Pronto para testes
