"""
Serializers para os models de assinaturas.

Define validações, transformações e representações dos dados
para a API REST.
"""

from rest_framework import serializers
from .models import SubscriptionPlan, Subscription, Invoice
from django.utils import timezone


class SubscriptionPlanSerializer(serializers.ModelSerializer):
    """
    Serializer para SubscriptionPlan.

    Campos expostos:
    - Identificação: id, name, description
    - Valores: amount, currency, frequency, frequency_type
    - Trial: has_trial, trial_display (computed)
    - Status: is_active, is_visible, is_featured
    - Features: features (lista)
    - Metadata: created_at, updated_at

    Campos ocultos/protegidos:
    - mercadopago_plan_id (interno)
    - raw response (interno)
    """

    trial_display = serializers.SerializerMethodField()
    price_display = serializers.SerializerMethodField()
    frequency_display = serializers.SerializerMethodField()

    class Meta:
        model = SubscriptionPlan
        fields = [
            'id',
            'name',
            'description',
            'amount',
            'price_display',
            'currency',
            'frequency',
            'frequency_type',
            'frequency_display',
            'has_trial',
            'trial_frequency',
            'trial_frequency_type',
            'trial_display',
            'is_active',
            'is_visible',
            'is_featured',
            'features',
            'billing_day',
            'repetitions',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'created_at',
            'updated_at',
            'trial_display',
            'price_display',
            'frequency_display',
        ]

    def get_trial_display(self, obj):
        """Retorna string formatada do trial."""
        return obj.get_trial_display()

    def get_price_display(self, obj):
        """Retorna preço formatado."""
        return obj.get_price_display()

    def get_frequency_display(self, obj):
        """Retorna frequência formatada."""
        type_display = obj.get_frequency_type_display()
        return f'{obj.frequency} {type_display}'


class SubscriptionCreateSerializer(serializers.Serializer):
    """
    Serializer para criação de assinatura.

    Campos de entrada:
    - plan_id: ID do plano de assinatura
    - card_token: Token do cartão (obtido via MP SDK frontend)
    - payer_email: Email do pagador
    - payer_identification: CPF/CNPJ do pagador

    Validações:
    - Plano deve existir e estar ativo
    - Email deve ser válido
    - CPF/CNPJ deve ter formato correto
    - Token do cartão é obrigatório
    """

    plan_id = serializers.IntegerField(
        required=True,
        help_text='ID do plano de assinatura'
    )

    card_token = serializers.CharField(
        required=True,
        max_length=255,
        help_text='Token do cartão gerado pelo MP SDK'
    )

    payer_email = serializers.EmailField(
        required=True,
        help_text='Email do pagador'
    )

    payer_identification = serializers.CharField(
        required=True,
        max_length=20,
        help_text='CPF ou CNPJ do pagador (apenas números)'
    )

    use_customer_flow = serializers.BooleanField(
        required=False,
        default=False,
        help_text='Se true, cria customer + card e usa card_id em vez de card_token_id'
    )

    def validate_plan_id(self, value):
        """Valida se o plano existe e está ativo."""
        try:
            plan = SubscriptionPlan.objects.get(id=value)
        except SubscriptionPlan.DoesNotExist:
            raise serializers.ValidationError('Plano de assinatura não encontrado')

        if not plan.is_active:
            raise serializers.ValidationError('Este plano não está mais ativo')

        return value

    def validate_payer_identification(self, value):
        """Valida formato do CPF/CNPJ."""
        # Remove caracteres não numéricos
        cleaned = ''.join(filter(str.isdigit, value))

        if len(cleaned) not in [11, 14]:
            raise serializers.ValidationError(
                'CPF deve ter 11 dígitos ou CNPJ deve ter 14 dígitos'
            )

        return cleaned


class SubscriptionSerializer(serializers.ModelSerializer):
    """
    Serializer para Subscription.

    Exibe dados da assinatura para o cliente.
    """

    plan_name = serializers.CharField(
        source='plan.name',
        read_only=True
    )

    plan_amount = serializers.DecimalField(
        source='plan.amount',
        max_digits=10,
        decimal_places=2,
        read_only=True
    )

    status_display = serializers.CharField(
        source='get_status_display',
        read_only=True
    )

    is_active_subscription = serializers.SerializerMethodField()

    class Meta:
        model = Subscription
        fields = [
            'id',
            'external_reference',
            'plan',
            'plan_name',
            'plan_amount',
            'current_amount',
            'status',
            'status_display',
            'is_active_subscription',
            'payer_email',
            'card_last_four_digits',
            'start_date',
            'next_billing_date',
            'payment_count',
            'failed_payment_count',
            'created_at',
        ]
        read_only_fields = fields  # Todos são read-only na API

    def get_is_active_subscription(self, obj):
        """Verifica se está ativa."""
        return obj.is_active()


class InvoiceSerializer(serializers.ModelSerializer):
    """
    Serializer para Invoice (Faturas).

    Exibe histórico de cobranças de uma assinatura.
    """

    status_display = serializers.CharField(
        source='get_status_display',
        read_only=True
    )

    is_paid_invoice = serializers.SerializerMethodField()
    is_overdue_invoice = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = [
            'id',
            'subscription',
            'amount',
            'currency',
            'status',
            'status_display',
            'is_paid_invoice',
            'is_overdue_invoice',
            'due_date',
            'payment_date',
            'retry_count',
            'created_at',
        ]
        read_only_fields = fields

    def get_is_paid_invoice(self, obj):
        """Verifica se está paga."""
        return obj.is_paid()

    def get_is_overdue_invoice(self, obj):
        """Verifica se está vencida."""
        return obj.is_overdue()


class SubscriptionDetailSerializer(SubscriptionSerializer):
    """
    Serializer detalhado com faturas incluídas.
    """

    invoices = InvoiceSerializer(many=True, read_only=True)

    class Meta(SubscriptionSerializer.Meta):
        fields = SubscriptionSerializer.Meta.fields + ['invoices']
