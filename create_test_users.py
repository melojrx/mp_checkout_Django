#!/usr/bin/env python
"""
Script para criar usuários de teste no MercadoPago.

Endpoint oficial: POST https://api.mercadopago.com/users/test_user

Documentação:
https://www.mercadopago.com.br/developers/pt/docs/your-integrations/test/accounts
"""

import os
import sys
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

import requests
from decouple import config
import json


def create_test_user(site_id='MLB'):
    """
    Cria um usuário de teste no MercadoPago.

    Args:
        site_id: ID do site (MLB para Brasil)

    Returns:
        dict: Dados do usuário criado
    """
    access_token = config('MP_ACCESS_TOKEN')
    url = 'https://api.mercadopago.com/users/test_user'

    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {access_token}'
    }

    payload = {
        'site_id': site_id
    }

    print(f"\n🔄 Criando usuário de teste para site {site_id}...")

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)

        if response.ok:
            user_data = response.json()
            print(f"\n✅ Usuário de teste criado com sucesso!\n")
            print(f"📧 Email: {user_data.get('email')}")
            print(f"🔑 Password: {user_data.get('password')}")
            print(f"🆔 ID: {user_data.get('id')}")
            print(f"💳 Access Token: {user_data.get('access_token', 'N/A')[:50]}...")

            return user_data
        else:
            error_data = response.json()
            print(f"\n❌ Erro ao criar usuário de teste:")
            print(f"Status: {response.status_code}")
            print(f"Mensagem: {error_data.get('message', 'Erro desconhecido')}")

            if 'cause' in error_data:
                print(f"Causa: {error_data['cause']}")

            return None

    except requests.exceptions.RequestException as e:
        print(f"\n❌ Erro de conexão: {str(e)}")
        return None


def list_test_users():
    """Lista usuários de teste existentes."""
    access_token = config('MP_ACCESS_TOKEN')
    url = 'https://api.mercadopago.com/users/test_user/search'

    headers = {
        'Authorization': f'Bearer {access_token}'
    }

    print("\n🔍 Buscando usuários de teste existentes...")

    try:
        response = requests.get(url, headers=headers, timeout=30)

        if response.ok:
            users = response.json()

            if isinstance(users, list) and users:
                print(f"\n📋 Usuários de teste encontrados ({len(users)}):\n")
                for user in users:
                    print(f"  - Email: {user.get('email')}")
                    print(f"    ID: {user.get('id')}")
                    print(f"    Site: {user.get('site_id')}")
                    print()
            else:
                print("\n✨ Nenhum usuário de teste encontrado.")
        else:
            print(f"\n⚠️ Não foi possível listar usuários: {response.status_code}")

    except requests.exceptions.RequestException as e:
        print(f"\n❌ Erro ao listar usuários: {str(e)}")


def get_test_cards():
    """Retorna cartões de teste do MercadoPago."""
    cards = {
        'approved': {
            'name': 'APRO',
            'number': '5031433215406351',
            'cvv': '123',
            'expiration': '11/2025',
            'description': '✅ Pagamento aprovado'
        },
        'rejected_insufficient_amount': {
            'name': 'OTHE',
            'number': '5031433215406351',
            'cvv': '123',
            'expiration': '11/2025',
            'description': '❌ Rejeitado por saldo insuficiente'
        },
        'rejected_call_for_authorize': {
            'name': 'CALL',
            'number': '5031433215406351',
            'cvv': '123',
            'expiration': '11/2025',
            'description': '❌ Rejeitado - Ligar para autorizar'
        },
        'rejected_card_disabled': {
            'name': 'FUND',
            'number': '5031433215406351',
            'cvv': '123',
            'expiration': '11/2025',
            'description': '❌ Rejeitado - Cartão desabilitado'
        },
        'rejected_bad_filled_security_code': {
            'name': 'SECU',
            'number': '5031433215406351',
            'cvv': '123',
            'expiration': '11/2025',
            'description': '❌ Rejeitado - Código de segurança inválido'
        }
    }

    print("\n💳 Cartões de Teste do MercadoPago:\n")
    for key, card in cards.items():
        print(f"  {card['description']}")
        print(f"  Nome: {card['name']}")
        print(f"  Número: {card['number']}")
        print(f"  CVV: {card['cvv']}")
        print(f"  Validade: {card['expiration']}")
        print()

    return cards


def get_test_data():
    """Retorna dados de teste prontos para usar."""
    print("\n📝 Dados de Teste para PIX e Boleto:\n")

    test_data = {
        'payer': {
            'email': 'test_user_123@testuser.com',
            'first_name': 'Test',
            'last_name': 'User',
            'identification': {
                'type': 'CPF',
                'number': '12345678909'
            },
            'address': {
                'zip_code': '01310100',
                'street_name': 'Avenida Paulista',
                'street_number': '1000',
                'neighborhood': 'Bela Vista',
                'city': 'São Paulo',
                'federal_unit': 'SP'
            }
        }
    }

    print("  📧 Email: test_user_123@testuser.com")
    print("  🆔 CPF: 12345678909")
    print("  📍 Endereço: Av. Paulista, 1000 - São Paulo/SP")
    print("  📮 CEP: 01310-100")
    print()

    return test_data


if __name__ == '__main__':
    print("=" * 60)
    print("  🧪 MercadoPago - Criação de Usuários de Teste")
    print("=" * 60)

    # Listar usuários existentes
    list_test_users()

    # Mostrar cartões de teste
    get_test_cards()

    # Mostrar dados de teste
    get_test_data()

    # Perguntar se quer criar novo usuário
    print("\n" + "=" * 60)
    resposta = input("\n🤔 Deseja criar um novo usuário de teste? (s/n): ").strip().lower()

    if resposta == 's':
        create_test_user()
    else:
        print("\n✅ Ok! Use os dados acima para testar.")

    print("\n" + "=" * 60)
    print("  📚 Documentação:")
    print("  https://www.mercadopago.com.br/developers/pt/docs/your-integrations/test")
    print("=" * 60)
