"""
Model para armazenar webhooks de assinaturas.

Armazena todas as notificações recebidas do Mercado Pago
para auditoria e processamento assíncrono.
"""

from django.db import models
from django.utils.translation import gettext_lazy as _
from .models import Subscription


class SubscriptionWebhook(models.Model):
    """
    Webhook de Assinatura.
    
    Armazena notificações enviadas pelo Mercado Pago sobre:
    - Mudanças de status de assinaturas
    - Novos pagamentos/faturas
    - Atualizações
    """
    
    ACTION_CHOICES = [
        ('subscription.created', _('Assinatura Criada')),
        ('subscription.updated', _('Assinatura Atualizada')),
        ('subscription.paused', _('Assinatura Pausada')),
        ('subscription.cancelled', _('Assinatura Cancelada')),
        ('payment.created', _('Pagamento Criado')),
        ('payment.updated', _('Pagamento Atualizado')),
    ]
    
    # Relacionamento (pode ser None se assinatura ainda não existe localmente)
    subscription = models.ForeignKey(
        Subscription,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='webhooks',
        verbose_name=_('Assinatura')
    )
    
    # Dados do webhook
    action = models.CharField(
        max_length=50,
        choices=ACTION_CHOICES,
        verbose_name=_('Ação')
    )
    
    resource_id = models.CharField(
        max_length=100,
        verbose_name=_('ID do Recurso'),
        help_text=_('preapproval_id ou payment_id do MP')
    )
    
    data = models.JSONField(
        verbose_name=_('Dados Completos'),
        help_text=_('JSON completo enviado pelo webhook')
    )
    
    # Processamento
    processed = models.BooleanField(
        default=False,
        verbose_name=_('Processado')
    )
    
    processed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_('Processado em')
    )
    
    error_message = models.TextField(
        blank=True,
        verbose_name=_('Mensagem de Erro'),
        help_text=_('Se houve erro no processamento')
    )
    
    retry_count = models.IntegerField(
        default=0,
        verbose_name=_('Tentativas'),
        help_text=_('Número de tentativas de processamento')
    )
    
    # Timestamps
    received_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_('Recebido em')
    )
    
    class Meta:
        verbose_name = _('Webhook de Assinatura')
        verbose_name_plural = _('Webhooks de Assinaturas')
        ordering = ['-received_at']
        indexes = [
            models.Index(fields=['resource_id', 'action']),
            models.Index(fields=['processed', '-received_at']),
        ]
    
    def __str__(self):
        return f'Webhook #{self.id} - {self.action} - {self.resource_id}'
    
    def mark_as_processed(self, error_message=None):
        """Marca webhook como processado."""
        from django.utils import timezone
        
        self.processed = True
        self.processed_at = timezone.now()
        
        if error_message:
            self.error_message = error_message
        
        self.save()
    
    def increment_retry(self, error_message):
        """Incrementa contador de tentativas."""
        self.retry_count += 1
        self.error_message = error_message
        self.save()
