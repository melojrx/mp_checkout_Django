# ⚡ SETUP RÁPIDO - ngrok para Webhooks

## 🔑 1. Configurar ngrok (Apenas na primeira vez)

```bash
# Obtenha seu authtoken em: https://dashboard.ngrok.com/get-started/your-authtoken
ngrok config add-authtoken SEU_TOKEN_AQUI
```

## 🚀 2. Iniciar ngrok

```bash
# Terminal 1: Django (se não estiver rodando)
cd /home/jrmelo/Projetos/mp_checkout_django
source venv/bin/activate
python manage.py runserver

# Terminal 2: ngrok
ngrok http 8000
```

## 📋 3. URLs para configurar no MP

Após iniciar o ngrok, você verá algo como:

```
Forwarding    https://abc123def456.ngrok-free.app -> http://localhost:8000
```

**Cole estas URLs no painel do MP:**

### URL 1: Webhook de Subscriptions
```
https://SEU-CODIGO-AQUI.ngrok-free.app/subscriptions/webhook/
```

### URL 2: Webhook de Payments  
```
https://SEU-CODIGO-AQUI.ngrok-free.app/payments/api/webhook/
```

## ✅ 4. Eventos para selecionar

**No painel do MP**, selecione estes eventos:

### Para Subscriptions:
- ✅ `subscription.created`
- ✅ `subscription.updated`
- ✅ `subscription.authorized`
- ✅ `subscription.paused`
- ✅ `subscription.cancelled`

### Para Payments:
- ✅ `payment.created`
- ✅ `payment.updated`

## 🧪 5. Testar

Após configurar, crie uma assinatura em:
```
http://127.0.0.1:8000/subscriptions/
```

E monitore os logs:
```bash
tail -f logs/mercadopago.log | grep WEBHOOK
```

---

**Painel MP:** https://www.mercadopago.com.br/developers/panel/app/3362724319029527/webhooks
