#!/bin/bash

# Script para parar serviços iniciados pelo start_dev_with_webhooks.sh
# Uso: ./stop_dev.sh

echo "🛑 Parando serviços de desenvolvimento..."
echo ""

if [ -f ".dev_pids" ]; then
    source .dev_pids
    
    if [ ! -z "$DJANGO_PID" ]; then
        if ps -p $DJANGO_PID > /dev/null; then
            kill $DJANGO_PID 2>/dev/null
            echo "✅ Django parado (PID: $DJANGO_PID)"
        else
            echo "⚠️  Django já estava parado"
        fi
    fi
    
    if [ ! -z "$NGROK_PID" ]; then
        if ps -p $NGROK_PID > /dev/null; then
            kill $NGROK_PID 2>/dev/null
            echo "✅ ngrok parado (PID: $NGROK_PID)"
        else
            echo "⚠️  ngrok já estava parado"
        fi
    fi
    
    rm -f .dev_pids ngrok.log
    echo ""
    echo "🎉 Todos os serviços foram parados!"
else
    echo "⚠️  Arquivo .dev_pids não encontrado"
    echo ""
    echo "Tentando parar processos manualmente..."
    
    # Parar Django
    DJANGO_PIDS=$(pgrep -f "manage.py runserver")
    if [ ! -z "$DJANGO_PIDS" ]; then
        kill $DJANGO_PIDS 2>/dev/null
        echo "✅ Django parado"
    fi
    
    # Parar ngrok
    NGROK_PIDS=$(pgrep -f "ngrok http")
    if [ ! -z "$NGROK_PIDS" ]; then
        kill $NGROK_PIDS 2>/dev/null
        echo "✅ ngrok parado"
    fi
    
    echo ""
    echo "🎉 Processos finalizados!"
fi
