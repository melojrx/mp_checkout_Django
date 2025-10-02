"""
Serializers para validação de dados de pagamento.

Este módulo implementa serializers do Django Rest Framework
para validar e serializar dados de entrada/saída da API.
"""

from rest_framework import serializers
from .models import Payment, PaymentWebhook


class CreatePaymentSerializer(serializers.Serializer):
    """
    Serializer para criação de pagamento.

    Valida os dados de entrada e garante que todos os campos
    obrigatórios estejam presentes de acordo com o método de pagamento.
    """

    # Campos comuns
    payment_method = serializers.ChoiceField(
        choices=['card', 'pix', 'boleto'],
        help_text="Método de pagamento: card, pix ou boleto"
    )

    amount = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=0.01,
        help_text="Valor do pagamento (mínimo 0.01)"
    )

    description = serializers.CharField(
        max_length=500,
        help_text="Descrição do pagamento"
    )

    # Dados do pagador
    email = serializers.EmailField(
        help_text="E-mail do pagador"
    )

    identification_number = serializers.CharField(
        max_length=20,
        help_text="CPF ou CNPJ do pagador"
    )

    # Campos de cartão (opcionais)
    installments = serializers.IntegerField(
        min_value=1,
        max_value=12,
        default=1,
        required=False,
        help_text="Número de parcelas (1-12)"
    )

    card_number = serializers.CharField(
        max_length=19,
        required=False,
        help_text="Número do cartão"
    )

    expiration_month = serializers.CharField(
        max_length=2,
        required=False,
        help_text="Mês de expiração (MM)"
    )

    expiration_year = serializers.CharField(
        max_length=4,
        required=False,
        help_text="Ano de expiração (YYYY)"
    )

    security_code = serializers.CharField(
        max_length=4,
        required=False,
        help_text="CVV do cartão"
    )

    cardholder_name = serializers.CharField(
        max_length=100,
        required=False,
        help_text="Nome no cartão"
    )

    # Campos de boleto (opcionais)
    first_name = serializers.CharField(
        max_length=100,
        required=False,
        help_text="Nome do pagador"
    )

    last_name = serializers.CharField(
        max_length=100,
        required=False,
        help_text="Sobrenome do pagador"
    )

    zip_code = serializers.CharField(
        max_length=10,
        required=False,
        help_text="CEP"
    )

    street_name = serializers.CharField(
        max_length=255,
        required=False,
        help_text="Logradouro"
    )

    street_number = serializers.CharField(
        max_length=10,
        required=False,
        help_text="Número"
    )

    neighborhood = serializers.CharField(
        max_length=100,
        required=False,
        help_text="Bairro"
    )

    city = serializers.CharField(
        max_length=100,
        required=False,
        help_text="Cidade"
    )

    federal_unit = serializers.CharField(
        max_length=2,
        required=False,
        help_text="UF (ex: SP, RJ)"
    )

    def validate(self, data):
        """
        Validações customizadas baseadas no método de pagamento.

        Args:
            data: Dados validados

        Returns:
            dict: Dados validados

        Raises:
            serializers.ValidationError: Se campos obrigatórios estiverem ausentes
        """
        payment_method = data.get('payment_method')

        # Validações para cartão
        if payment_method == 'card':
            required_fields = [
                'card_number',
                'expiration_month',
                'expiration_year',
                'security_code',
                'cardholder_name'
            ]
            missing_fields = [field for field in required_fields if not data.get(field)]
            if missing_fields:
                raise serializers.ValidationError({
                    'card': f"Campos obrigatórios para cartão: {', '.join(missing_fields)}"
                })

            # Validar mês
            month = data.get('expiration_month')
            if month and not (1 <= int(month) <= 12):
                raise serializers.ValidationError({
                    'expiration_month': 'Mês inválido (01-12)'
                })

            # Validar ano
            year = data.get('expiration_year')
            if year and len(year) != 4:
                raise serializers.ValidationError({
                    'expiration_year': 'Ano deve ter 4 dígitos (YYYY)'
                })

        # Validações para boleto
        elif payment_method == 'boleto':
            required_fields = [
                'first_name',
                'last_name',
                'zip_code',
                'street_name',
                'street_number',
                'neighborhood',
                'city',
                'federal_unit'
            ]
            missing_fields = [field for field in required_fields if not data.get(field)]
            if missing_fields:
                raise serializers.ValidationError({
                    'boleto': f"Campos obrigatórios para boleto: {', '.join(missing_fields)}"
                })

            # Validar UF
            uf = data.get('federal_unit', '').upper()
            valid_ufs = [
                'AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA',
                'MT', 'MS', 'MG', 'PA', 'PB', 'PR', 'PE', 'PI', 'RJ', 'RN',
                'RS', 'RO', 'RR', 'SC', 'SP', 'SE', 'TO'
            ]
            if uf not in valid_ufs:
                raise serializers.ValidationError({
                    'federal_unit': f'UF inválida. Valores válidos: {", ".join(valid_ufs)}'
                })

            data['federal_unit'] = uf

        # Limpar campos não utilizados baseado no método de pagamento
        if payment_method == 'pix':
            # PIX não precisa de campos de cartão nem de boleto
            card_fields = [
                'card_number', 'expiration_month', 'expiration_year',
                'security_code', 'cardholder_name', 'installments'
            ]
            boleto_fields = [
                'first_name', 'last_name', 'zip_code', 'street_name',
                'street_number', 'neighborhood', 'city', 'federal_unit'
            ]
            for field in card_fields + boleto_fields:
                data.pop(field, None)

        elif payment_method == 'boleto':
            # Boleto não precisa de campos de cartão
            card_fields = [
                'card_number', 'expiration_month', 'expiration_year',
                'security_code', 'cardholder_name', 'installments'
            ]
            for field in card_fields:
                data.pop(field, None)

        elif payment_method == 'card':
            # Cartão não precisa de campos de boleto
            boleto_fields = [
                'first_name', 'last_name', 'zip_code', 'street_name',
                'street_number', 'neighborhood', 'city', 'federal_unit'
            ]
            for field in boleto_fields:
                data.pop(field, None)

        return data

    def validate_identification_number(self, value):
        """
        Valida CPF/CNPJ removendo caracteres especiais.

        Args:
            value: CPF/CNPJ

        Returns:
            str: CPF/CNPJ sem formatação
        """
        # Remover pontos, traços e barras
        cleaned = ''.join(filter(str.isdigit, value))

        # Validar tamanho
        if len(cleaned) not in [11, 14]:
            raise serializers.ValidationError(
                'CPF deve ter 11 dígitos e CNPJ deve ter 14 dígitos'
            )

        return cleaned

    def validate_card_number(self, value):
        """
        Remove espaços do número do cartão.

        Args:
            value: Número do cartão

        Returns:
            str: Número sem espaços
        """
        if value:
            return value.replace(' ', '')
        return value

    def validate_zip_code(self, value):
        """
        Remove hífen do CEP.

        Args:
            value: CEP

        Returns:
            str: CEP sem hífen
        """
        if value:
            return value.replace('-', '')
        return value


class PaymentSerializer(serializers.ModelSerializer):
    """
    Serializer para o model Payment.

    Usado para retornar informações de pagamentos já criados.
    """

    payment_method_display = serializers.CharField(
        source='get_payment_method_display',
        read_only=True
    )

    status_display = serializers.CharField(
        source='get_status_display',
        read_only=True
    )

    is_approved = serializers.BooleanField(read_only=True)
    is_pending = serializers.BooleanField(read_only=True)
    is_rejected = serializers.BooleanField(read_only=True)

    class Meta:
        model = Payment
        fields = [
            'id',
            'mercadopago_id',
            'external_reference',
            'payment_method',
            'payment_method_display',
            'amount',
            'installments',
            'description',
            'status',
            'status_display',
            'status_detail',
            'payer_email',
            'payer_identification',
            'is_approved',
            'is_pending',
            'is_rejected',
            'created_at',
            'updated_at',
            'approved_at',
        ]
        read_only_fields = [
            'id',
            'mercadopago_id',
            'external_reference',
            'status',
            'status_detail',
            'created_at',
            'updated_at',
            'approved_at',
        ]


class PaymentDetailSerializer(PaymentSerializer):
    """
    Serializer detalhado de Payment incluindo raw_response.

    Usado para retornar todas as informações do pagamento,
    incluindo a resposta completa do MercadoPago.
    """

    pix_qr_code = serializers.CharField(
        source='get_pix_qr_code',
        read_only=True
    )

    pix_url = serializers.CharField(
        source='get_pix_url',
        read_only=True
    )

    boleto_url = serializers.CharField(
        source='get_boleto_url',
        read_only=True
    )

    class Meta(PaymentSerializer.Meta):
        fields = PaymentSerializer.Meta.fields + [
            'raw_response',
            'pix_qr_code',
            'pix_url',
            'boleto_url',
        ]


class PaymentWebhookSerializer(serializers.ModelSerializer):
    """
    Serializer para PaymentWebhook.

    Usado para listar webhooks recebidos.
    """

    class Meta:
        model = PaymentWebhook
        fields = [
            'id',
            'payment',
            'action',
            'data',
            'processed',
            'created_at',
        ]
        read_only_fields = ['id', 'created_at']


class CardDataSerializer(serializers.Serializer):
    """
    Serializer auxiliar para dados do cartão.

    Não é usado diretamente na API, mas pode ser útil
    para validações separadas.
    """

    card_number = serializers.CharField(max_length=19)
    expiration_month = serializers.CharField(max_length=2)
    expiration_year = serializers.CharField(max_length=4)
    security_code = serializers.CharField(max_length=4)
    cardholder_name = serializers.CharField(max_length=100)
    identification_number = serializers.CharField(max_length=20)


class PayerSerializer(serializers.Serializer):
    """
    Serializer auxiliar para dados do pagador.

    Não é usado diretamente na API, mas pode ser útil
    para validações separadas.
    """

    email = serializers.EmailField()
    first_name = serializers.CharField(max_length=100, required=False)
    last_name = serializers.CharField(max_length=100, required=False)
    identification_type = serializers.CharField(default='CPF')
    identification_number = serializers.CharField(max_length=20)

    # Endereço (obrigatório para boleto)
    zip_code = serializers.CharField(max_length=10, required=False)
    street_name = serializers.CharField(max_length=255, required=False)
    street_number = serializers.CharField(max_length=10, required=False)
    neighborhood = serializers.CharField(max_length=100, required=False)
    city = serializers.CharField(max_length=100, required=False)
    federal_unit = serializers.CharField(max_length=2, required=False)
