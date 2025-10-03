# 🔔 Webhooks Locais com ngrok

## 📋 Problema

O Mercado Pago precisa enviar notificações de webhooks para uma URL **pública**, mas estamos desenvolvendo em `http://127.0.0.1:8000` (localhost).

**Solução:** Usar **ngrok** para criar um túnel público para nosso servidor local.

---

## 🚀 Setup Rápido

### 1. Instalar ngrok

```bash
# Ubuntu/Debian
sudo snap install ngrok

# MacOS
brew install ngrok

# Ou baixar direto
# https://ngrok.com/download
```

### 2. Criar conta no ngrok (gratuita)

1. Acesse: https://ngrok.com/
2. Crie uma conta gratuita
3. Copie seu **authtoken** do dashboard

### 3. Configurar authtoken

```bash
ngrok config add-authtoken SEU_TOKEN_AQUI
```

---

## 🔧 Uso Durante Desenvolvimento

### Terminal 1: Django Server

```bash
cd /home/jrmelo/Projetos/mp_checkout_django
source venv/bin/activate
python manage.py runserver
```

**Servidor rodando em:** `http://127.0.0.1:8000`

---

### Terminal 2: ngrok

```bash
ngrok http 8000
```

**Saída esperada:**
```
ngrok                                                                           
                                                                                
Session Status                online
Account                       seu@email.com (Plan: Free)
Version                       3.x.x
Region                        South America (sa)
Latency                       45ms
Web Interface                 http://127.0.0.1:4040
Forwarding                    https://abc123def456.ngrok-free.app -> http://localhost:8000
                                                                                
Connections                   ttl     opn     rt1     rt5     p50     p90
                              0       0       0.00    0.00    0.00    0.00
```

**URL pública gerada:** `https://abc123def456.ngrok-free.app`

---

## 📝 Configurar Webhook no Mercado Pago

### Opção 1: Via Dashboard (Recomendado para testes)

1. Acesse: https://www.mercadopago.com.br/developers/panel
2. Vá em **Webhooks**
3. Clique em "**Adicionar notificação**"
4. Configure:
   - **URL:** `https://abc123def456.ngrok-free.app/subscriptions/webhook/`
   - **Eventos:**
     - ✅ `subscription.created`
     - ✅ `subscription.updated`
     - ✅ `subscription.paused`
     - ✅ `subscription.cancelled`
     - ✅ `payment.created`
     - ✅ `payment.updated`

### Opção 2: Via API (Programático)

```python
import requests

url = "https://api.mercadopago.com/v1/webhooks"
headers = {
    "Authorization": f"Bearer {MP_ACCESS_TOKEN}",
    "Content-Type": "application/json"
}
data = {
    "url": "https://abc123def456.ngrok-free.app/subscriptions/webhook/",
    "events": [
        "subscription.created",
        "subscription.updated", 
        "subscription.paused",
        "subscription.cancelled",
        "payment.created",
        "payment.updated"
    ]
}

response = requests.post(url, json=data, headers=headers)
print(response.json())
```

---

## 🧪 Testar Webhook

### 1. Criar uma assinatura

```bash
# Acesse pelo navegador
http://127.0.0.1:8000/subscriptions/
```

### 2. Monitorar webhooks

**Terminal 3: Logs do Django**
```bash
tail -f logs/mercadopago.log
```

**Terminal 4: ngrok Web Interface**
```bash
# Abra no navegador
http://127.0.0.1:4040
```

O ngrok mostra:
- ✅ Requisições recebidas
- ✅ Headers
- ✅ Body
- ✅ Response

### 3. Verificar no banco de dados

```bash
python manage.py shell

from subscriptions.models import SubscriptionWebhook
webhooks = SubscriptionWebhook.objects.all().order_by('-created_at')
for w in webhooks[:5]:
    print(f"{w.event_type} | {w.status} | {w.created_at}")
```

---

## 📊 Endpoints Disponíveis

| Endpoint | URL Completa | Método |
|----------|--------------|--------|
| Webhook Subscriptions | `https://SEU-NGROK.ngrok-free.app/subscriptions/webhook/` | POST |
| Webhook Payments | `https://SEU-NGROK.ngrok-free.app/payments/webhook/` | POST |
| Admin | `https://SEU-NGROK.ngrok-free.app/admin/` | GET |

---

## 🔍 Monitoramento

### Logs do Django

```bash
# Ver logs em tempo real
tail -f logs/mercadopago.log

# Filtrar apenas webhooks
grep WEBHOOK logs/mercadopago.log | tail -20
```

### ngrok Dashboard

Acesse `http://127.0.0.1:4040` para ver:

- **Status:** Requisições recebidas
- **Inspect:** Detalhes de cada requisição
- **Replay:** Re-enviar requisições para testes

---

## 🐛 Troubleshooting

### Erro: "Tunnel not found"

**Causa:** ngrok não está rodando ou expirou.

**Solução:**
```bash
# Reiniciar ngrok
ngrok http 8000
```

### Erro: "403 Forbidden"

**Causa:** ngrok free tem limitações.

**Solução:**
- Criar conta no ngrok (gratuita)
- Configurar authtoken
- Usar URL com `ngrok-free.app`

### Webhook não chega

**Checklist:**
1. ✅ ngrok está rodando?
2. ✅ Django está rodando?
3. ✅ URL do webhook no MP está correta?
4. ✅ URL termina com `/subscriptions/webhook/`?
5. ✅ Endpoint retorna 200?

**Testar manualmente:**
```bash
curl -X POST https://SEU-NGROK.ngrok-free.app/subscriptions/webhook/ \
  -H "Content-Type: application/json" \
  -d '{
    "action": "subscription.created",
    "data": {"id": "test123"}
  }'
```

### Webhook recebe mas não processa

**Verificar logs:**
```bash
tail -f logs/mercadopago.log | grep ERROR
```

**Verificar banco:**
```python
from subscriptions.models import SubscriptionWebhook
erros = SubscriptionWebhook.objects.filter(status='error')
for e in erros:
    print(f"{e.event_type}: {e.error_message}")
```

---

## 💡 Dicas

### 1. URL estável (ngrok pago)

Com plano pago, você pode ter URL fixa:
```bash
ngrok http 8000 --domain=seu-app.ngrok.app
```

### 2. Múltiplos túneis

```bash
# Terminal 1: Django
ngrok http 8000 --region sa

# Terminal 2: Outro serviço
ngrok http 3000 --region sa
```

### 3. Configuração persistente

Criar `ngrok.yml`:
```yaml
version: "2"
authtoken: SEU_TOKEN
tunnels:
  django:
    proto: http
    addr: 8000
    region: sa
```

Iniciar:
```bash
ngrok start django
```

---

## 📦 Alternativas ao ngrok

### 1. **localtunnel**
```bash
npm install -g localtunnel
lt --port 8000
```

### 2. **serveo**
```bash
ssh -R 80:localhost:8000 serveo.net
```

### 3. **VS Code Port Forwarding**
- Abra porta 8000 no VS Code
- Clique em "Make Public"
- Copie URL gerada

---

## ✅ Checklist de Setup

- [ ] ngrok instalado
- [ ] Authtoken configurado
- [ ] Django rodando (`python manage.py runserver`)
- [ ] ngrok rodando (`ngrok http 8000`)
- [ ] URL pública copiada
- [ ] Webhook configurado no MP Dashboard
- [ ] Teste manual realizado
- [ ] Logs monitorados

---

## 🎯 Resumo

**Fluxo completo:**

```
MP envia webhook
    ↓
https://abc123.ngrok-free.app/subscriptions/webhook/
    ↓
ngrok encaminha para
    ↓
http://127.0.0.1:8000/subscriptions/webhook/
    ↓
Django processa
    ↓
Salva em SubscriptionWebhook
    ↓
Atualiza status da Subscription
```

**URLs importantes:**
- **Django:** http://127.0.0.1:8000
- **ngrok:** https://abc123.ngrok-free.app
- **ngrok Dashboard:** http://127.0.0.1:4040
- **Webhook Endpoint:** https://abc123.ngrok-free.app/subscriptions/webhook/

---

## 📚 Referências

- **ngrok:** https://ngrok.com/docs
- **MP Webhooks:** https://www.mercadopago.com.br/developers/pt/docs/subscriptions/additional-content/notifications/webhooks
- **Nosso Endpoint:** `/subscriptions/webhook/` (view em `subscriptions/views.py`)

---

**Última atualização:** 03/10/2025  
**Status:** ✅ Funcional para desenvolvimento local
