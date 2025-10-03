"""
Models para sistema de assinaturas recorrentes do Mercado Pago.

Este módulo define os models do Django para armazenar
informações de planos de assinatura, assinaturas ativas e faturas.

Arquitetura:
- SubscriptionPlan: Template/plano de assinatura
- Subscription: Assinatura ativa de um cliente
- Invoice: Cada cobrança mensal de uma assinatura
- SubscriptionWebhook: Webhooks recebidos do MP
"""

from django.db import models
from django.contrib.auth import get_user_model
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from django.core.validators import MinValueValidator, MaxValueValidator

User = get_user_model()


class SubscriptionPlan(models.Model):
    """
    Plano de Assinatura (Template).
    
    Representa um plano que pode ser oferecido aos clientes.
    Exemplos: 
    - Plano Básico: R$ 29,90/mês
    - Plano Pro: R$ 99,90/mês com 7 dias grátis
    - Plano Anual: R$ 990,00/ano (economize 20%)
    
    Um plano é criado no Mercado Pago e depois assinaturas
    são criadas baseadas neste plano.
    """
    
    FREQUENCY_TYPE_CHOICES = [
        ('days', _('Dias')),
        ('months', _('Meses')),
        ('years', _('Anos')),
    ]
    
    # ==================== IDENTIFICAÇÃO ====================
    
    mercadopago_plan_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        verbose_name=_('ID do Plano no MP'),
        help_text=_('ID retornado pelo Mercado Pago ao criar o plano')
    )
    
    name = models.CharField(
        max_length=200,
        verbose_name=_('Nome do Plano'),
        help_text=_('Ex: Plano Básico, Plano Premium, etc.')
    )
    
    description = models.TextField(
        verbose_name=_('Descrição'),
        help_text=_('Descrição detalhada do plano e seus benefícios')
    )
    
    # ==================== VALORES E FREQUÊNCIA ====================
    
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
        verbose_name=_('Valor'),
        help_text=_('Valor da assinatura (ex: 29.90)')
    )
    
    currency = models.CharField(
        max_length=3,
        default='BRL',
        verbose_name=_('Moeda'),
        help_text=_('Código da moeda (BRL, USD, etc.)')
    )
    
    frequency = models.IntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        verbose_name=_('Frequência'),
        help_text=_('Número de períodos (1, 2, 3...)')
    )
    
    frequency_type = models.CharField(
        max_length=10,
        choices=FREQUENCY_TYPE_CHOICES,
        default='months',
        verbose_name=_('Tipo de Frequência'),
        help_text=_('Tipo do período (dias, meses, anos)')
    )
    
    # ==================== CICLO DE VIDA ====================
    
    repetitions = models.IntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1)],
        verbose_name=_('Repetições'),
        help_text=_('Número de cobranças (null = infinito). Ex: 12 = cobra por 12 meses')
    )
    
    billing_day = models.IntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(28)],
        verbose_name=_('Dia de Cobrança'),
        help_text=_('Dia do mês para cobrança (1-28). Ex: 10 = todo dia 10')
    )
    
    billing_day_proportional = models.BooleanField(
        default=True,
        verbose_name=_('Cobrança Proporcional'),
        help_text=_('Se True, cobra proporcional na primeira cobrança')
    )
    
    # ==================== TRIAL (PERÍODO GRATUITO) ====================
    
    has_trial = models.BooleanField(
        default=False,
        verbose_name=_('Possui Período de Teste'),
        help_text=_('Se o plano oferece período gratuito')
    )
    
    trial_frequency = models.IntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1)],
        verbose_name=_('Duração do Trial'),
        help_text=_('Número de períodos gratuitos (ex: 7 dias)')
    )
    
    trial_frequency_type = models.CharField(
        max_length=10,
        choices=[('days', _('Dias')), ('months', _('Meses'))],
        null=True,
        blank=True,
        verbose_name=_('Tipo do Trial'),
        help_text=_('Tipo do período de teste')
    )
    
    # ==================== MÉTODOS DE PAGAMENTO ====================
    
    allowed_payment_methods = models.JSONField(
        default=list,
        blank=True,
        verbose_name=_('Métodos de Pagamento Permitidos'),
        help_text=_('Lista de payment_types permitidos: ["credit_card", "debit_card"]')
    )
    
    # ==================== STATUS E CONTROLE ====================
    
    is_active = models.BooleanField(
        default=True,
        verbose_name=_('Ativo'),
        help_text=_('Se o plano está ativo no sistema')
    )
    
    is_visible = models.BooleanField(
        default=True,
        verbose_name=_('Visível'),
        help_text=_('Se o plano aparece para os clientes no site')
    )
    
    is_featured = models.BooleanField(
        default=False,
        verbose_name=_('Em Destaque'),
        help_text=_('Se o plano deve ser destacado (ex: "Mais Popular")')
    )
    
    # ==================== FEATURES/BENEFÍCIOS ====================
    
    features = models.JSONField(
        default=list,
        blank=True,
        verbose_name=_('Recursos/Benefícios'),
        help_text=_('Lista de features: ["Acesso ilimitado", "Suporte 24/7", ...]')
    )
    
    # ==================== URLS ====================
    
    back_url = models.URLField(
        null=True,
        blank=True,
        verbose_name=_('URL de Retorno'),
        help_text=_('URL para redirecionar após checkout bem-sucedido')
    )
    
    # ==================== METADATA ====================
    
    metadata = models.JSONField(
        default=dict,
        blank=True,
        verbose_name=_('Metadados'),
        help_text=_('Dados adicionais em formato JSON')
    )
    
    # ==================== TIMESTAMPS ====================
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_('Criado em')
    )
    
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name=_('Atualizado em')
    )
    
    class Meta:
        verbose_name = _('Plano de Assinatura')
        verbose_name_plural = _('Planos de Assinatura')
        ordering = ['amount', 'name']
        indexes = [
            models.Index(fields=['is_active', 'is_visible']),
            models.Index(fields=['amount']),
        ]
    
    def __str__(self):
        frequency_display = self.get_frequency_type_display()
        return f'{self.name} - R$ {self.amount}/{frequency_display}'
    
    def get_trial_display(self):
        """Retorna string formatada do período de teste."""
        if not self.has_trial:
            return None
        
        type_display = dict([('days', 'dias'), ('months', 'meses')]).get(
            self.trial_frequency_type, self.trial_frequency_type
        )
        return f'{self.trial_frequency} {type_display} grátis'
    
    def get_price_display(self):
        """Retorna preço formatado."""
        return f'R$ {self.amount:.2f}'
    
    def is_unlimited(self):
        """Verifica se o plano tem cobranças ilimitadas."""
        return self.repetitions is None


class Subscription(models.Model):
    """
    Assinatura de um Cliente a um Plano.
    
    Representa uma assinatura ativa/inativa de um cliente.
    Cada assinatura está vinculada a um plano e a um usuário.
    
    Lifecycle:
    - pending: Aguardando primeiro pagamento
    - authorized: Primeira cobrança autorizada, assinatura ativa
    - paused: Temporariamente pausada
    - cancelled: Cancelada pelo usuário ou sistema
    """
    
    STATUS_CHOICES = [
        ('pending', _('Pendente')),
        ('authorized', _('Autorizada')),
        ('paused', _('Pausada')),
        ('cancelled', _('Cancelada')),
    ]
    
    # ==================== IDENTIFICAÇÃO ====================
    
    mercadopago_subscription_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        verbose_name=_('ID da Assinatura no MP'),
        help_text=_('preapproval_id retornado pelo Mercado Pago')
    )
    
    external_reference = models.CharField(
        max_length=255,
        unique=True,
        db_index=True,
        verbose_name=_('Referência Externa'),
        help_text=_('Referência única do sistema (UUID)')
    )
    
    # ==================== RELACIONAMENTOS ====================
    
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='subscriptions',
        verbose_name=_('Usuário'),
        help_text=_('Usuário dono da assinatura')
    )
    
    plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.PROTECT,  # Não permite deletar plano com assinaturas
        related_name='subscriptions',
        verbose_name=_('Plano'),
        help_text=_('Plano de assinatura associado')
    )
    
    # ==================== DADOS DO ASSINANTE ====================
    
    payer_email = models.EmailField(
        verbose_name=_('Email do Pagador'),
        help_text=_('Email usado para notificações')
    )
    
    payer_identification = models.CharField(
        max_length=20,
        verbose_name=_('CPF/CNPJ'),
        help_text=_('Documento do pagador')
    )
    
    # ==================== CARTÃO TOKENIZADO ====================
    
    card_token_id = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        verbose_name=_('Token do Cartão'),
        help_text=_('Token do cartão para cobranças recorrentes')
    )
    
    card_last_four_digits = models.CharField(
        max_length=4,
        null=True,
        blank=True,
        verbose_name=_('Últimos 4 Dígitos'),
        help_text=_('Últimos 4 dígitos do cartão (para exibição)')
    )
    
    # ==================== DATAS IMPORTANTES ====================
    
    start_date = models.DateTimeField(
        verbose_name=_('Data de Início'),
        help_text=_('Quando a assinatura começou')
    )
    
    end_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_('Data de Término'),
        help_text=_('Quando a assinatura termina (se houver)')
    )
    
    next_billing_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_('Próxima Cobrança'),
        help_text=_('Data da próxima cobrança agendada')
    )
    
    # ==================== STATUS E CONTROLE ====================
    
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        db_index=True,
        verbose_name=_('Status'),
        help_text=_('Status atual da assinatura')
    )
    
    status_detail = models.CharField(
        max_length=255,
        blank=True,
        verbose_name=_('Detalhes do Status'),
        help_text=_('Informações adicionais sobre o status')
    )
    
    # ==================== VALORES ====================
    
    current_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name=_('Valor Atual'),
        help_text=_('Valor cobrado atualmente (pode diferir do plano por promoções)')
    )
    
    # ==================== CONTADORES ====================
    
    payment_count = models.IntegerField(
        default=0,
        verbose_name=_('Cobranças Realizadas'),
        help_text=_('Número de pagamentos aprovados')
    )
    
    failed_payment_count = models.IntegerField(
        default=0,
        verbose_name=_('Cobranças Falhadas'),
        help_text=_('Número de tentativas de pagamento que falharam')
    )
    
    # ==================== RESPOSTA COMPLETA DO MP ====================
    
    raw_response = models.JSONField(
        null=True,
        blank=True,
        verbose_name=_('Resposta do MP'),
        help_text=_('JSON completo retornado pelo Mercado Pago')
    )
    
    # ==================== TIMESTAMPS ====================
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_('Criado em')
    )
    
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name=_('Atualizado em')
    )
    
    cancelled_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_('Cancelado em'),
        help_text=_('Data e hora do cancelamento')
    )
    
    class Meta:
        verbose_name = _('Assinatura')
        verbose_name_plural = _('Assinaturas')
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['status', '-created_at']),
            models.Index(fields=['next_billing_date']),
        ]
    
    def __str__(self):
        return f'Assinatura #{self.id} - {self.plan.name} - {self.user.email if self.user else self.payer_email}'
    
    def is_active(self):
        """Verifica se a assinatura está ativa."""
        return self.status in ['authorized', 'pending']
    
    def cancel(self):
        """Cancela a assinatura."""
        self.status = 'cancelled'
        self.cancelled_at = timezone.now()
        self.save()
    
    def pause(self):
        """Pausa a assinatura."""
        self.status = 'paused'
        self.save()
    
    def resume(self):
        """Retoma uma assinatura pausada."""
        if self.status == 'paused':
            self.status = 'authorized'
            self.save()
    
    def get_status_display_color(self):
        """Retorna cor para exibição do status no frontend."""
        colors = {
            'pending': 'warning',
            'authorized': 'success',
            'paused': 'info',
            'cancelled': 'danger',
        }
        return colors.get(self.status, 'secondary')


class Invoice(models.Model):
    """
    Fatura/Cobrança de uma Assinatura.
    
    Representa cada cobrança individual de uma assinatura.
    Cada período de cobrança gera uma nova Invoice.
    
    Exemplo:
    - Assinatura mensal cria 1 invoice por mês
    - Invoice #1: Janeiro - R$ 29,90 (aprovada)
    - Invoice #2: Fevereiro - R$ 29,90 (aprovada)
    - Invoice #3: Março - R$ 29,90 (pendente)
    """
    
    STATUS_CHOICES = [
        ('pending', _('Pendente')),
        ('processed', _('Processada')),
        ('approved', _('Aprovada')),
        ('rejected', _('Rejeitada')),
        ('refunded', _('Estornada')),
    ]
    
    # ==================== IDENTIFICAÇÃO ====================
    
    mercadopago_payment_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        verbose_name=_('ID do Pagamento no MP'),
        help_text=_('authorized_payment_id retornado pelo Mercado Pago')
    )
    
    # ==================== RELACIONAMENTO ====================
    
    subscription = models.ForeignKey(
        Subscription,
        on_delete=models.CASCADE,
        related_name='invoices',
        verbose_name=_('Assinatura'),
        help_text=_('Assinatura a qual esta fatura pertence')
    )
    
    # ==================== DADOS DA COBRANÇA ====================
    
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name=_('Valor'),
        help_text=_('Valor cobrado nesta fatura')
    )
    
    currency = models.CharField(
        max_length=3,
        default='BRL',
        verbose_name=_('Moeda')
    )
    
    # ==================== DATAS ====================
    
    due_date = models.DateTimeField(
        verbose_name=_('Data de Vencimento'),
        help_text=_('Quando esta fatura deveria ser paga')
    )
    
    payment_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_('Data de Pagamento'),
        help_text=_('Quando a fatura foi efetivamente paga')
    )
    
    # ==================== STATUS ====================
    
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
        verbose_name=_('Detalhes do Status')
    )
    
    # ==================== TENTATIVAS ====================
    
    retry_count = models.IntegerField(
        default=0,
        verbose_name=_('Tentativas de Cobrança'),
        help_text=_('Quantas vezes tentou cobrar esta fatura')
    )
    
    last_retry_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name=_('Última Tentativa'),
        help_text=_('Data da última tentativa de cobrança')
    )
    
    # ==================== RESPOSTA DO MP ====================
    
    raw_response = models.JSONField(
        null=True,
        blank=True,
        verbose_name=_('Resposta do MP')
    )
    
    # ==================== TIMESTAMPS ====================
    
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name=_('Criado em')
    )
    
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name=_('Atualizado em')
    )
    
    class Meta:
        verbose_name = _('Fatura')
        verbose_name_plural = _('Faturas')
        ordering = ['-due_date']
        indexes = [
            models.Index(fields=['subscription', 'status']),
            models.Index(fields=['due_date']),
            models.Index(fields=['status', '-due_date']),
        ]
    
    def __str__(self):
        return f'Fatura #{self.id} - {self.subscription} - R$ {self.amount}'
    
    def is_paid(self):
        """Verifica se a fatura foi paga."""
        return self.status == 'approved'
    
    def is_overdue(self):
        """Verifica se a fatura está vencida."""
        if self.status in ['approved', 'refunded']:
            return False
        return self.due_date < timezone.now()
    
    def get_status_display_color(self):
        """Retorna cor para exibição do status no frontend."""
        colors = {
            'pending': 'warning',
            'processed': 'info',
            'approved': 'success',
            'rejected': 'danger',
            'refunded': 'secondary',
        }
        return colors.get(self.status, 'secondary')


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
        db_index=True,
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
        db_index=True,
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
