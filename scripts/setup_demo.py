#!/usr/bin/env python
"""
Script para configurar dados de demonstração:
- Criar superusuário admin/admin
- Criar planos de assinatura de exemplo
"""

import os
import sys
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.contrib.auth import get_user_model
from subscriptions.models import SubscriptionPlan

User = get_user_model()


def create_superuser():
    """Cria superusuário admin/admin se não existir."""
    if not User.objects.filter(username='admin').exists():
        User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='admin'
        )
        print("✅ Superusuário criado: admin/admin")
    else:
        print("ℹ️  Superusuário 'admin' já existe")


def create_demo_plans():
    """Cria planos de demonstração."""
    
    plans_data = [
        {
            'name': 'Plano Básico',
            'description': 'Perfeito para começar. Acesso a recursos essenciais.',
            'amount': 29.90,
            'frequency': 1,
            'frequency_type': 'months',
            'has_trial': False,
            'is_active': True,
            'is_visible': True,
            'is_featured': False,
            'features': [
                '✓ 100 transações/mês',
                '✓ Suporte por email',
                '✓ Dashboard básico',
                '✓ API access',
            ],
            'allowed_payment_methods': ['credit_card'],
        },
        {
            'name': 'Plano Profissional',
            'description': 'Para negócios em crescimento. Recursos avançados incluídos.',
            'amount': 79.90,
            'frequency': 1,
            'frequency_type': 'months',
            'has_trial': True,
            'trial_frequency': 7,
            'trial_frequency_type': 'days',
            'is_active': True,
            'is_visible': True,
            'is_featured': True,
            'features': [
                '✓ 1.000 transações/mês',
                '✓ Suporte prioritário',
                '✓ Dashboard avançado',
                '✓ API access',
                '✓ Webhooks',
                '✓ Relatórios personalizados',
            ],
            'allowed_payment_methods': ['credit_card', 'debit_card'],
        },
        {
            'name': 'Plano Enterprise',
            'description': 'Solução completa para grandes empresas. Sem limites.',
            'amount': 199.90,
            'frequency': 1,
            'frequency_type': 'months',
            'has_trial': True,
            'trial_frequency': 14,
            'trial_frequency_type': 'days',
            'is_active': True,
            'is_visible': True,
            'is_featured': False,
            'features': [
                '✓ Transações ilimitadas',
                '✓ Suporte 24/7',
                '✓ Dashboard customizado',
                '✓ API access ilimitado',
                '✓ Webhooks',
                '✓ Relatórios avançados',
                '✓ Gerente de conta dedicado',
                '✓ SLA garantido',
            ],
            'allowed_payment_methods': ['credit_card', 'debit_card'],
        },
        {
            'name': 'Plano Anual Básico',
            'description': 'Plano anual com 20% de desconto. Economize R$ 71,76/ano!',
            'amount': 287.04,  # 29.90 * 12 * 0.8
            'frequency': 1,
            'frequency_type': 'years',
            'has_trial': False,
            'is_active': True,
            'is_visible': True,
            'is_featured': False,
            'features': [
                '✓ 100 transações/mês',
                '✓ Suporte por email',
                '✓ Dashboard básico',
                '✓ API access',
                '✓ 20% de desconto',
                '✓ Pagamento único anual',
            ],
            'allowed_payment_methods': ['credit_card'],
        },
    ]
    
    created_count = 0
    
    for plan_data in plans_data:
        plan_name = plan_data['name']
        
        if not SubscriptionPlan.objects.filter(name=plan_name).exists():
            SubscriptionPlan.objects.create(**plan_data)
            print(f"✅ Plano criado: {plan_name} - R$ {plan_data['amount']:.2f}")
            created_count += 1
        else:
            print(f"ℹ️  Plano '{plan_name}' já existe")
    
    if created_count > 0:
        print(f"\n🎉 {created_count} plano(s) criado(s) com sucesso!")
    else:
        print("\nℹ️  Todos os planos já existem")


def main():
    """Executa configuração de demonstração."""
    print("\n" + "="*50)
    print("🚀 Configurando ambiente de demonstração")
    print("="*50 + "\n")
    
    print("1️⃣  Criando superusuário...")
    create_superuser()
    
    print("\n2️⃣  Criando planos de demonstração...")
    create_demo_plans()
    
    print("\n" + "="*50)
    print("✅ Configuração concluída!")
    print("="*50)
    print("\n📝 Credenciais de acesso:")
    print("   URL: http://127.0.0.1:8000/admin/")
    print("   Usuário: admin")
    print("   Senha: admin")
    print("\n📋 Páginas disponíveis:")
    print("   Planos: http://127.0.0.1:8000/subscriptions/")
    print("   Admin: http://127.0.0.1:8000/admin/")
    print()


if __name__ == '__main__':
    main()
