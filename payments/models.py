"""
Models para sistema de pagamentos MercadoPago.

Este módulo define os models do Django para armazenar
informações de pagamentos e webhooks.
"""

from django.db import models
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _

User = get_user_model()


class Payment(models.Model):
    """
    Model para armazenar informações de pagamentos.

    Este model registra todos os pagamentos processados via MercadoPago,
    independente do método de pagamento utilizado.

    Attributes:
        mercadopago_id: ID do pagamento no MercadoPago
        external_reference: Referência única do sistema
        user: Usuário que realizou o pagamento (opcional)
        payment_method: Método de pagamento utilizado
        amount: Valor do pagamento
        installments: Número de parcelas
        description: Descrição do pagamento
        status: Status atual do pagamento
        status_detail: Detalhes do status
        payer_email: E-mail do pagador
        payer_identification: CPF/CNPJ do pagador
        raw_response: Resposta completa do MP (JSON)
        created_at: Data de criação
        updated_at: Data de atualização
        approved_at: Data de aprovação
    """

    PAYMENT_METHOD_CHOICES = [
        ('card', _('Cartão de Crédito')),
        ('pix', _('PIX')),
        ('boleto', _('Boleto')),
    ]

    STATUS_CHOICES = [
        ('pending', _('Pendente')),
        ('approved', _('Aprovado')),
        ('authorized', _('Autorizado')),
        ('in_process', _('Em Processamento')),
        ('in_mediation', _('Em Mediação')),
        ('rejected', _('Rejeitado')),
        ('cancelled', _('Cancelado')),
        ('refunded', _('Estornado')),
        ('charged_back', _('Chargeback')),
    ]

    # Identificação
    mercadopago_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        verbose_name=_('ID MercadoPago'),
        help_text=_('ID do pagamento retornado pelo MercadoPago')
    )

    external_reference = models.CharField(
        max_length=255,
        unique=True,
        db_index=True,
        verbose_name=_('Referência Externa'),
        help_text=_('Referência única do sistema (ex: order_id)')
    )

    # Usuário (opcional, caso tenha autenticação)
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='payments',
        verbose_name=_('Usuário')
    )

    # Dados do pagamento
    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHOD_CHOICES,
        verbose_name=_('Método de Pagamento')
    )

    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name=_('Valor')
    )

    installments = models.IntegerField(
        default=1,
        verbose_name=_('Parcelas')
    )

    description = models.TextField(
        verbose_name=_('Descrição')
    )

    # Status
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        db_index=True,
        verbose_name=_('Status')
    )

    status_detail = models.CharField(
        max_length=255,
        blank=True,
        verbose_name=_('Detalhe do Status')
    )

    # Dados do pagador
    payer_email = models.EmailField(
        verbose_name=_('E-mail do Pagador')
    )

    payer_identification = models.CharField(
        max_length=20,
        verbose_name=_('CPF/CNPJ do Pagador')
    )

    # Metadados
    raw_response = models.JSONField(
        null=True,
        blank=True,
        verbose_name=_('Resposta Completa do MP'),
        help_text=_('JSON completo retornado pelo MercadoPago')
    )

    # Timestamps
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_('Criado em')
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name=_('Atualizado em')
    )

    approved_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_('Aprovado em')
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = _('Pagamento')
        verbose_name_plural = _('Pagamentos')
        indexes = [
            models.Index(fields=['mercadopago_id']),
            models.Index(fields=['external_reference']),
            models.Index(fields=['status']),
            models.Index(fields=['-created_at']),
            models.Index(fields=['payer_email']),
        ]

    def __str__(self):
        return f"{self.get_payment_method_display()} - R$ {self.amount} - {self.get_status_display()}"

    @property
    def is_approved(self) -> bool:
        """Verifica se o pagamento foi aprovado."""
        return self.status == 'approved'

    @property
    def is_pending(self) -> bool:
        """Verifica se o pagamento está pendente."""
        return self.status in ['pending', 'in_process', 'authorized']

    @property
    def is_rejected(self) -> bool:
        """Verifica se o pagamento foi rejeitado."""
        return self.status in ['rejected', 'cancelled']

    @property
    def is_refunded(self) -> bool:
        """Verifica se o pagamento foi estornado."""
        return self.status == 'refunded'

    def get_pix_qr_code(self) -> str:
        """
        Retorna o QR Code PIX se disponível.

        Returns:
            str: QR Code ou string vazia
        """
        if self.payment_method == 'pix' and self.raw_response:
            return self.raw_response.get('point_of_interaction', {}) \
                .get('transaction_data', {}) \
                .get('qr_code', '')
        return ''

    def get_pix_url(self) -> str:
        """
        Retorna a URL do PIX se disponível.

        Returns:
            str: URL ou string vazia
        """
        if self.payment_method == 'pix' and self.raw_response:
            return self.raw_response.get('point_of_interaction', {}) \
                .get('transaction_data', {}) \
                .get('ticket_url', '')
        return ''

    def get_boleto_url(self) -> str:
        """
        Retorna a URL do boleto se disponível.

        Returns:
            str: URL ou string vazia
        """
        if self.payment_method == 'boleto' and self.raw_response:
            return self.raw_response.get('transaction_details', {}) \
                .get('external_resource_url', '')
        return ''


class PaymentWebhook(models.Model):
    """
    Model para armazenar webhooks recebidos do MercadoPago.

    O MercadoPago envia notificações via webhook quando o status
    de um pagamento é alterado. Este model registra essas notificações.

    Attributes:
        payment: Pagamento relacionado
        action: Ação do webhook (payment.created, payment.updated, etc)
        data: Dados completos do webhook (JSON)
        processed: Se o webhook foi processado
        created_at: Data de recebimento
    """

    payment = models.ForeignKey(
        Payment,
        on_delete=models.CASCADE,
        related_name='webhooks',
        verbose_name=_('Pagamento')
    )

    action = models.CharField(
        max_length=50,
        verbose_name=_('Ação'),
        help_text=_('Ex: payment.created, payment.updated')
    )

    data = models.JSONField(
        verbose_name=_('Dados do Webhook'),
        help_text=_('Payload completo recebido do MP')
    )

    processed = models.BooleanField(
        default=False,
        verbose_name=_('Processado'),
        help_text=_('Se o webhook foi processado com sucesso')
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_('Recebido em')
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = _('Webhook')
        verbose_name_plural = _('Webhooks')
        indexes = [
            models.Index(fields=['action']),
            models.Index(fields=['processed']),
            models.Index(fields=['-created_at']),
        ]

    def __str__(self):
        return f"Webhook {self.action} - Payment {self.payment_id}"

    def mark_as_processed(self):
        """Marca o webhook como processado."""
        self.processed = True
        self.save(update_fields=['processed'])
