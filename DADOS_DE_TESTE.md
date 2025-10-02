# 🧪 Dados de Teste - MercadoPago

## 💳 Cartões de Teste

### ✅ Pagamento Aprovado
- **Nome no Cartão**: APRO
- **Número**: 5031 4332 1540 6351
- **CVV**: 123
- **Validade**: 11/2025
- **CPF**: 12345678909
- **Resultado**: Pagamento aprovado

### ❌ Rejeitado - Saldo Insuficiente
- **Nome no Cartão**: OTHE
- **Número**: 5031 4332 1540 6351
- **CVV**: 123
- **Validade**: 11/2025
- **Resultado**: Rejeitado por saldo insuficiente

### ❌ Rejeitado - Ligar para Autorizar
- **Nome no Cartão**: CALL
- **Número**: 5031 4332 1540 6351
- **CVV**: 123
- **Validade**: 11/2025
- **Resultado**: Rejeitado - necessário ligar para autorizar

### ❌ Rejeitado - Cartão Desabilitado
- **Nome no Cartão**: FUND
- **Número**: 5031 4332 1540 6351
- **CVV**: 123
- **Validade**: 11/2025
- **Resultado**: Rejeitado - cartão desabilitado

### ❌ Rejeitado - Código de Segurança Inválido
- **Nome no Cartão**: SECU
- **Número**: 5031 4332 1540 6351
- **CVV**: 123
- **Validade**: 11/2025
- **Resultado**: Rejeitado - código de segurança inválido

---

## 📧 Dados do Pagador (PIX e Boleto)

### Para PIX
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

### 1. Pagamento com Cartão (Aprovado)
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
    "expiration_year": "2025",
    "security_code": "123",
    "cardholder_name": "APRO",
    "installments": 1
  }'
```

### 2. Pagamento PIX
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

### 3. Pagamento Boleto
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

## 🌐 Testar via Interface Web

1. **Acesse**: http://localhost:8000/
2. **Selecione o método de pagamento** (Cartão, PIX ou Boleto)
3. **Preencha os campos** com os dados acima
4. **Clique em "Finalizar Pagamento"**

---

## 📚 Documentação Oficial

- **Cartões de Teste**: https://www.mercadopago.com.br/developers/pt/docs/your-integrations/test/cards
- **API Reference**: https://www.mercadopago.com.br/developers/pt/reference
- **Postman Collection**: https://documenter.getpostman.com/view/15366798/2sAXjKasp4

---

## ⚠️ Observações Importantes

1. **Modo Sandbox**: Certifique-se de que está usando o Access Token de **TESTE** no .env
2. **PIX em Teste**: O QR Code gerado é válido apenas em ambiente de teste
3. **Boleto em Teste**: O boleto gerado não pode ser pago em banco real
4. **Valores**: Qualquer valor pode ser usado em ambiente de teste
5. **CPF de Teste**: Use CPFs fictícios (como 12345678909) em testes

---

## 🎯 Checklist de Testes

- [ ] Pagamento com Cartão Aprovado (APRO)
- [ ] Pagamento com Cartão Rejeitado (OTHE)
- [ ] Pagamento PIX (Gerar QR Code)
- [ ] Pagamento Boleto (Gerar URL)
- [ ] Consultar Status de Pagamento
- [ ] Listar Pagamentos
- [ ] Verificar Logs em `logs/mercadopago.log`
- [ ] Verificar Pagamentos no Admin Django
