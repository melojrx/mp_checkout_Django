# 🔔 Webhooks - Guia Rápido

## TL;DR

```bash
# 1. Iniciar ambiente com webhooks
./start_dev_with_webhooks.sh

# 2. Copiar a URL do ngrok que aparece no terminal
# Exemplo: https://abc123.ngrok-free.app

# 3. Configurar no Mercado Pago:
# https://www.mercadopago.com.br/developers/panel/webhooks
# 
# URLs para adicionar:
# - https://abc123.ngrok-free.app/subscriptions/webhook/
# - https://abc123.ngrok-free.app/payments/api/webhook/

# 4. Monitorar logs
tail -f logs/mercadopago.log | grep WEBHOOK

# 5. Parar tudo
./stop_dev.sh
```

## 📋 Checklist

- [ ] ngrok instalado (`snap install ngrok` ou `brew install ngrok`)
- [ ] Authtoken configurado (`ngrok config add-authtoken SEU_TOKEN`)
- [ ] Script executado (`./start_dev_with_webhooks.sh`)
- [ ] URL pública copiada
- [ ] Webhook configurado no MP Dashboard
- [ ] Testes realizados

## 📚 Documentação Completa

Ver: [WEBHOOKS_LOCAL_NGROK.md](WEBHOOKS_LOCAL_NGROK.md)

## 🆘 Problemas?

### ngrok não encontrado
```bash
# Ubuntu/Debian
sudo snap install ngrok

# MacOS  
brew install ngrok

# Ou baixe em: https://ngrok.com/download
```

### Webhook não chega
1. Verifique se ngrok está rodando: `http://127.0.0.1:4040`
2. Verifique se Django está rodando: `http://127.0.0.1:8000`
3. Teste manualmente:
```bash
curl -X POST https://SEU-NGROK.ngrok-free.app/subscriptions/webhook/ \
  -H "Content-Type: application/json" \
  -d '{"action":"subscription.created","data":{"id":"test"}}'
```

## 🎯 URLs Importantes

- **Django Local:** http://127.0.0.1:8000
- **ngrok Dashboard:** http://127.0.0.1:4040  
- **MP Webhooks:** https://www.mercadopago.com.br/developers/panel/webhooks
