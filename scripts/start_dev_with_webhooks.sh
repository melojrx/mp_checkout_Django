#!/bin/bash

# Script helper para iniciar ambiente de desenvolvimento com webhooks
# Uso: ./start_dev_with_webhooks.sh

echo "🚀 Iniciando ambiente de desenvolvimento..."
echo ""

# Verificar se ngrok está instalado
if ! command -v ngrok &> /dev/null; then
    echo "❌ ngrok não está instalado!"
    echo ""
    echo "📥 Instale com:"
    echo "  Ubuntu/Debian: sudo snap install ngrok"
    echo "  MacOS: brew install ngrok"
    echo "  Ou baixe em: https://ngrok.com/download"
    echo ""
    exit 1
fi

echo "✅ ngrok encontrado"

# Verificar se venv existe
if [ ! -d "venv" ]; then
    echo "❌ Virtual environment não encontrado!"
    echo "Execute: python -m venv venv"
    exit 1
fi

echo "✅ Virtual environment encontrado"

# Ativar venv e iniciar Django em background
echo ""
echo "🐍 Iniciando Django server..."
source venv/bin/activate
python manage.py runserver > /dev/null 2>&1 &
DJANGO_PID=$!

# Aguardar Django iniciar
sleep 3

# Verificar se Django está rodando
if ps -p $DJANGO_PID > /dev/null; then
    echo "✅ Django rodando (PID: $DJANGO_PID)"
else
    echo "❌ Erro ao iniciar Django"
    exit 1
fi

# Iniciar ngrok
echo ""
echo "🌐 Iniciando ngrok..."
ngrok http 8000 --log=stdout > ngrok.log 2>&1 &
NGROK_PID=$!

# Aguardar ngrok iniciar
sleep 5

# Obter URL pública do ngrok
echo ""
echo "📡 Obtendo URL pública..."
NGROK_URL=$(curl -s http://localhost:4040/api/tunnels | grep -o '"public_url":"https://[^"]*' | head -1 | cut -d'"' -f4)

if [ -z "$NGROK_URL" ]; then
    echo "❌ Erro ao obter URL do ngrok"
    kill $DJANGO_PID $NGROK_PID
    exit 1
fi

echo "✅ URL pública: $NGROK_URL"

# Mostrar informações
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🎉 AMBIENTE PRONTO!"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "📍 URLs Importantes:"
echo "   🏠 Django Local:    http://127.0.0.1:8000"
echo "   🌍 ngrok Público:   $NGROK_URL"
echo "   📊 ngrok Dashboard: http://127.0.0.1:4040"
echo ""
echo "🔔 Configure webhook no Mercado Pago:"
echo "   $NGROK_URL/subscriptions/webhook/"
echo ""
echo "📝 PIDs dos processos:"
echo "   Django: $DJANGO_PID"
echo "   ngrok:  $NGROK_PID"
echo ""
echo "🛑 Para parar tudo:"
echo "   kill $DJANGO_PID $NGROK_PID"
echo "   ou pressione Ctrl+C"
echo ""
echo "📊 Monitorar logs:"
echo "   tail -f logs/mercadopago.log"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

# Salvar PIDs em arquivo
echo "DJANGO_PID=$DJANGO_PID" > .dev_pids
echo "NGROK_PID=$NGROK_PID" >> .dev_pids
echo "NGROK_URL=$NGROK_URL" >> .dev_pids

# Aguardar Ctrl+C
trap "echo ''; echo '🛑 Parando serviços...'; kill $DJANGO_PID $NGROK_PID 2>/dev/null; rm -f .dev_pids ngrok.log; echo '✅ Serviços parados'; exit 0" INT

# Manter script rodando
echo "⏳ Mantendo serviços ativos... (Ctrl+C para parar)"
wait
