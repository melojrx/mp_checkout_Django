# 📋 Plano Estratégico: Implementação de Planos e Assinaturas

**Projeto:** MP Checkout Django  
**Data:** 02/10/2025  
**Objetivo:** Adicionar funcionalidade de planos e assinaturas recorrentes mantendo compatibilidade com pagamentos únicos

---

## 🎯 Visão Geral

### Contexto Atual
O projeto possui uma estrutura sólida para **pagamentos únicos** (one-time payments):
- ✅ Cartão de Crédito
- ✅ PIX
- ✅ Boleto

### Objetivo
Adicionar funcionalidade de **assinaturas recorrentes** sem quebrar a estrutura existente, permitindo que ambos os modelos coexistam.

---

## 🏗️ Arquitetura Proposta

### Princípio: **Segregação de Responsabilidades**

```
payments/                          # App existente (pagamentos únicos)
├── models.py                      # Payment, PaymentWebhook
├── services/
│   └── mercadopago.py            # MercadoPago (pagamentos únicos)
├── views.py                       # Views de pagamentos únicos
├── serializers.py                 # Serializers de pagamentos únicos
└── urls.py                        # URLs de pagamentos únicos

subscriptions/                     # 🆕 Novo App (assinaturas)
├── __init__.py
├── models.py                      # SubscriptionPlan, Subscription, Invoice
├── services/
│   └── mercadopago_subscriptions.py  # MercadoPagoSubscriptions
├── views.py                       # Views de assinaturas
├── serializers.py                 # Serializers de assinaturas
├── urls.py                        # URLs de assinaturas
├── admin.py                       # Admin de assinaturas
└── templates/
    └── subscriptions/
        ├── plans.html             # Lista de planos
        ├── checkout.html          # Checkout de assinatura
        └── manage.html            # Gerenciar assinatura
```

---

## 📊 Modelagem de Dados

### 1. **SubscriptionPlan** (Plano de Assinatura)

```python
class SubscriptionPlan(models.Model):
    """
    Representa um plano de assinatura (template para criar assinaturas).
    
    Exemplos:
    - Plano Básico: R$ 29,90/mês
    - Plano Pro: R$ 99,90/mês com 7 dias grátis
    - Plano Anual: R$ 990,00/ano (economize 20%)
    """
    
    # Identificação
    mercadopago_plan_id = models.CharField(max_length=100, unique=True, null=True)
    name = models.CharField(max_length=200)  # "Plano Básico"
    description = models.TextField()
    
    # Valores e Frequência
    amount = models.DecimalField(max_digits=10, decimal_places=2)  # R$ 29.90
    frequency = models.IntegerField(default=1)  # 1, 2, 3...
    frequency_type = models.CharField(
        max_length=10,
        choices=[
            ('days', 'Dias'),
            ('months', 'Meses'),
            ('years', 'Anos'),
        ],
        default='months'
    )  # months
    
    # Ciclo de vida
    repetitions = models.IntegerField(
        null=True, 
        blank=True,
        help_text="Número de cobranças (null = infinito)"
    )  # 12 (cobrar por 12 meses) ou None (infinito)
    
    billing_day = models.IntegerField(
        default=1,
        help_text="Dia do mês para cobrança (1-28)"
    )  # Dia 10 de cada mês
    
    # Trial (Período de teste gratuito)
    has_trial = models.BooleanField(default=False)
    trial_frequency = models.IntegerField(null=True, blank=True)  # 7 dias grátis
    trial_frequency_type = models.CharField(
        max_length=10,
        choices=[('days', 'Dias'), ('months', 'Meses')],
        null=True,
        blank=True
    )
    
    # Métodos de pagamento permitidos
    allowed_payment_methods = models.JSONField(
        default=list,
        help_text="['credit_card', 'debit_card']"
    )
    
    # Status e controle
    is_active = models.BooleanField(default=True)
    is_visible = models.BooleanField(default=True)  # Visível no frontend
    
    # Features/Benefícios (JSON para flexibilidade)
    features = models.JSONField(
        default=list,
        help_text="['Feature 1', 'Feature 2', ...]"
    )
    
    # URLs
    back_url = models.URLField(null=True, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Plano de Assinatura"
        verbose_name_plural = "Planos de Assinatura"
        ordering = ['amount']
    
    def __str__(self):
        return f"{self.name} - R$ {self.amount}/{self.get_frequency_display()}"
```

### 2. **Subscription** (Assinatura do Cliente)

```python
class Subscription(models.Model):
    """
    Representa uma assinatura ativa de um cliente a um plano.
    """
    
    STATUS_CHOICES = [
        ('pending', 'Pendente'),           # Aguardando primeiro pagamento
        ('authorized', 'Autorizada'),      # Primeira cobrança autorizada
        ('paused', 'Pausada'),             # Temporariamente pausada
        ('cancelled', 'Cancelada'),        # Cancelada pelo usuário/sistema
    ]
    
    # Identificação
    mercadopago_subscription_id = models.CharField(
        max_length=100, 
        unique=True, 
        null=True,
        db_index=True
    )
    external_reference = models.CharField(
        max_length=255,
        unique=True,
        db_index=True
    )
    
    # Relacionamentos
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='subscriptions'
    )
    plan = models.ForeignKey(
        SubscriptionPlan,
        on_delete=models.PROTECT,  # Não permite deletar plano com assinaturas ativas
        related_name='subscriptions'
    )
    
    # Dados do assinante
    payer_email = models.EmailField()
    payer_identification = models.CharField(max_length=20)  # CPF/CNPJ
    
    # Cartão tokenizado (para cobranças recorrentes)
    card_token_id = models.CharField(max_length=100, null=True, blank=True)
    card_last_four_digits = models.CharField(max_length=4, null=True, blank=True)
    
    # Datas importantes
    start_date = models.DateTimeField()  # Início da assinatura
    end_date = models.DateTimeField(null=True, blank=True)  # Fim (se houver)
    next_billing_date = models.DateTimeField(null=True, blank=True)  # Próxima cobrança
    
    # Status e controle
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    status_detail = models.CharField(max_length=255, blank=True)
    
    # Valores (podem ser diferentes do plano por promoções)
    current_amount = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Contadores
    payment_count = models.IntegerField(default=0)  # Quantas cobranças foram feitas
    failed_payment_count = models.IntegerField(default=0)  # Quantas falharam
    
    # Resposta completa do MP
    raw_response = models.JSONField(null=True, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        verbose_name = "Assinatura"
        verbose_name_plural = "Assinaturas"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Assinatura #{self.id} - {self.plan.name} - {self.user.email}"
    
    def is_active(self):
        return self.status in ['authorized', 'pending']
    
    def cancel(self):
        """Cancela a assinatura"""
        self.status = 'cancelled'
        self.cancelled_at = timezone.now()
        self.save()
```

### 3. **Invoice** (Fatura/Cobrança)

```python
class Invoice(models.Model):
    """
    Representa cada cobrança individual de uma assinatura.
    Cada mês gera uma nova Invoice.
    """
    
    STATUS_CHOICES = [
        ('pending', 'Pendente'),
        ('processed', 'Processada'),
        ('approved', 'Aprovada'),
        ('rejected', 'Rejeitada'),
        ('refunded', 'Estornada'),
    ]
    
    # Identificação
    mercadopago_payment_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        db_index=True
    )
    
    # Relacionamento
    subscription = models.ForeignKey(
        Subscription,
        on_delete=models.CASCADE,
        related_name='invoices'
    )
    
    # Dados da cobrança
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default='BRL')
    
    # Datas
    due_date = models.DateTimeField()  # Data de vencimento
    payment_date = models.DateTimeField(null=True, blank=True)  # Data de pagamento
    
    # Status
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    status_detail = models.CharField(max_length=255, blank=True)
    
    # Tentativas
    retry_count = models.IntegerField(default=0)
    last_retry_at = models.DateTimeField(null=True, blank=True)
    
    # Resposta do MP
    raw_response = models.JSONField(null=True, blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Fatura"
        verbose_name_plural = "Faturas"
        ordering = ['-due_date']
    
    def __str__(self):
        return f"Fatura #{self.id} - {self.subscription} - R$ {self.amount}"
```

---

## 🔧 Service Layer

### MercadoPagoSubscriptions (Novo Service)

```python
# subscriptions/services/mercadopago_subscriptions.py

class MercadoPagoSubscriptions:
    """
    Service Layer para gerenciar assinaturas no Mercado Pago.
    Separado do MercadoPago original para manter responsabilidades claras.
    """
    
    BASE_URL = 'https://api.mercadopago.com'
    
    def __init__(self, access_token: Optional[str] = None):
        self.__access_token = access_token or config('MP_ACCESS_TOKEN')
        self.__headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {self.__access_token}',
        }
    
    # ==================== PLANOS ====================
    
    def create_plan(
        self,
        name: str,
        amount: float,
        frequency: int,
        frequency_type: str,
        **kwargs
    ) -> dict:
        """
        Cria um plano de assinatura no Mercado Pago.
        
        Args:
            name: Nome do plano
            amount: Valor da assinatura
            frequency: Frequência (1, 2, 3...)
            frequency_type: Tipo (days, months, years)
            **kwargs: Outros parâmetros (trial, billing_day, etc)
        
        Returns:
            dict: Resposta do MP com preapproval_plan_id
        """
        payload = {
            'reason': name,
            'auto_recurring': {
                'frequency': frequency,
                'frequency_type': frequency_type,
                'transaction_amount': amount,
                'currency_id': 'BRL',
            },
            'back_url': kwargs.get('back_url', ''),
        }
        
        # Adicionar trial se houver
        if kwargs.get('has_trial'):
            payload['auto_recurring']['free_trial'] = {
                'frequency': kwargs.get('trial_frequency', 1),
                'frequency_type': kwargs.get('trial_frequency_type', 'days'),
            }
        
        # Billing day
        if kwargs.get('billing_day'):
            payload['auto_recurring']['billing_day'] = kwargs['billing_day']
            payload['auto_recurring']['billing_day_proportional'] = True
        
        # Repetitions (número de cobranças)
        if kwargs.get('repetitions'):
            payload['auto_recurring']['repetitions'] = kwargs['repetitions']
        
        # Payment methods
        if kwargs.get('allowed_payment_methods'):
            payload['payment_methods_allowed'] = {
                'payment_types': [
                    {'id': pm} for pm in kwargs['allowed_payment_methods']
                ]
            }
        
        return self.__post('/preapproval_plan', payload)
    
    def get_plan(self, plan_id: str) -> dict:
        """Obtém detalhes de um plano."""
        return self.__get(f'/preapproval_plan/{plan_id}')
    
    def update_plan(self, plan_id: str, **kwargs) -> dict:
        """Atualiza um plano existente."""
        return self.__put(f'/preapproval_plan/{plan_id}', kwargs)
    
    # ==================== ASSINATURAS ====================
    
    def create_subscription(
        self,
        plan_id: str,
        payer_email: str,
        card_token_id: str,
        external_reference: str,
        **kwargs
    ) -> dict:
        """
        Cria uma assinatura baseada em um plano.
        
        Args:
            plan_id: ID do plano no MP
            payer_email: Email do assinante
            card_token_id: Token do cartão
            external_reference: Referência única do sistema
        
        Returns:
            dict: Resposta do MP com preapproval_id (subscription_id)
        """
        payload = {
            'preapproval_plan_id': plan_id,
            'reason': kwargs.get('reason', ''),
            'external_reference': external_reference,
            'payer_email': payer_email,
            'card_token_id': card_token_id,
            'status': 'authorized',  # Sempre 'authorized' para planos
        }
        
        # Auto recurring (pode sobrescrever valores do plano)
        if kwargs.get('auto_recurring'):
            payload['auto_recurring'] = kwargs['auto_recurring']
        
        if kwargs.get('back_url'):
            payload['back_url'] = kwargs['back_url']
        
        return self.__post('/preapproval', payload)
    
    def get_subscription(self, subscription_id: str) -> dict:
        """Obtém detalhes de uma assinatura."""
        return self.__get(f'/preapproval/{subscription_id}')
    
    def update_subscription(self, subscription_id: str, **kwargs) -> dict:
        """
        Atualiza uma assinatura.
        Pode alterar: status, card_token_id, back_url, etc.
        """
        return self.__put(f'/preapproval/{subscription_id}', kwargs)
    
    def cancel_subscription(self, subscription_id: str) -> dict:
        """
        Cancela uma assinatura.
        """
        return self.update_subscription(
            subscription_id,
            status='cancelled'
        )
    
    def pause_subscription(self, subscription_id: str) -> dict:
        """Pausa uma assinatura."""
        return self.update_subscription(
            subscription_id,
            status='paused'
        )
    
    # ==================== FATURAS ====================
    
    def get_invoice(self, invoice_id: str) -> dict:
        """Obtém detalhes de uma fatura (authorized_payment)."""
        return self.__get(f'/authorized_payments/{invoice_id}')
    
    def search_invoices(
        self,
        subscription_id: str,
        **filters
    ) -> dict:
        """
        Busca faturas de uma assinatura.
        """
        params = {
            'preapproval_id': subscription_id,
            **filters
        }
        return self.__get('/authorized_payments/search', params=params)
    
    # ==================== MÉTODOS PRIVADOS ====================
    
    def __post(self, path: str, payload: dict) -> dict:
        """Requisição POST."""
        url = f'{self.BASE_URL}{path}'
        headers = {
            **self.__headers,
            'X-Idempotency-Key': str(uuid.uuid4())
        }
        
        response = requests.post(
            url=url,
            json=payload,
            headers=headers,
            timeout=30
        )
        
        if not response.ok:
            raise MercadoPagoException(
                message=self._parse_error(response),
                status_code=response.status_code,
                response_data=response.json() if response.text else {}
            )
        
        return response.json()
    
    def __get(self, path: str, params: dict = None) -> dict:
        """Requisição GET."""
        url = f'{self.BASE_URL}{path}'
        response = requests.get(
            url=url,
            params=params,
            headers=self.__headers,
            timeout=30
        )
        
        if not response.ok:
            raise MercadoPagoException(
                message=self._parse_error(response),
                status_code=response.status_code,
                response_data=response.json() if response.text else {}
            )
        
        return response.json()
    
    def __put(self, path: str, payload: dict) -> dict:
        """Requisição PUT."""
        url = f'{self.BASE_URL}{path}'
        response = requests.put(
            url=url,
            json=payload,
            headers=self.__headers,
            timeout=30
        )
        
        if not response.ok:
            raise MercadoPagoException(
                message=self._parse_error(response),
                status_code=response.status_code,
                response_data=response.json() if response.text else {}
            )
        
        return response.json()
    
    @staticmethod
    def _parse_error(response) -> str:
        """Extrai mensagem de erro da resposta."""
        try:
            data = response.json()
            if 'message' in data:
                return data['message']
            if 'cause' in data and len(data['cause']) > 0:
                return data['cause'][0].get('description', 'Erro desconhecido')
        except:
            pass
        return f'Erro HTTP {response.status_code}'
```

---

## 🎨 Views e APIs

### Views de Planos

```python
# subscriptions/views.py

class SubscriptionPlanListView(ListView):
    """Lista de planos disponíveis para assinatura."""
    model = SubscriptionPlan
    template_name = 'subscriptions/plans.html'
    context_object_name = 'plans'
    
    def get_queryset(self):
        return SubscriptionPlan.objects.filter(
            is_active=True,
            is_visible=True
        )


class SubscriptionPlanDetailView(DetailView):
    """Detalhes de um plano."""
    model = SubscriptionPlan
    template_name = 'subscriptions/plan_detail.html'
    context_object_name = 'plan'


# API Views

class CreateSubscriptionAPIView(APIView):
    """
    Cria uma nova assinatura.
    
    POST /api/subscriptions/create/
    
    Body:
    {
        "plan_id": 123,
        "card_token_id": "abc123",
        "payer_email": "user@email.com",
        "payer_identification": "12345678909"
    }
    """
    
    def post(self, request):
        serializer = CreateSubscriptionSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(
                {'error': 'Dados inválidos', 'details': serializer.errors},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        data = serializer.validated_data
        
        try:
            # Buscar plano
            plan = SubscriptionPlan.objects.get(id=data['plan_id'])
            
            # Gerar referência única
            external_reference = str(uuid.uuid4())
            
            # Criar assinatura no MP
            mp_subs = MercadoPagoSubscriptions()
            mp_result = mp_subs.create_subscription(
                plan_id=plan.mercadopago_plan_id,
                payer_email=data['payer_email'],
                card_token_id=data['card_token_id'],
                external_reference=external_reference,
                reason=plan.name
            )
            
            # Criar registro local
            subscription = Subscription.objects.create(
                mercadopago_subscription_id=mp_result['id'],
                external_reference=external_reference,
                user=request.user if request.user.is_authenticated else None,
                plan=plan,
                payer_email=data['payer_email'],
                payer_identification=data['payer_identification'],
                card_token_id=data['card_token_id'],
                start_date=mp_result.get('start_date'),
                next_billing_date=mp_result.get('next_payment_date'),
                status=mp_result.get('status'),
                current_amount=plan.amount,
                raw_response=mp_result
            )
            
            return Response(
                {
                    'success': True,
                    'subscription_id': subscription.id,
                    'mercadopago_id': subscription.mercadopago_subscription_id,
                    'status': subscription.status,
                    'next_billing_date': subscription.next_billing_date,
                },
                status=status.HTTP_201_CREATED
            )
        
        except SubscriptionPlan.DoesNotExist:
            return Response(
                {'error': 'Plano não encontrado'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        except MercadoPagoException as e:
            return Response(
                {
                    'error': e.message,
                    'status_code': e.status_code,
                    'details': e.response_data
                },
                status=status.HTTP_502_BAD_GATEWAY
            )


class CancelSubscriptionAPIView(APIView):
    """
    Cancela uma assinatura.
    
    POST /api/subscriptions/<id>/cancel/
    """
    
    def post(self, request, subscription_id):
        try:
            subscription = Subscription.objects.get(id=subscription_id)
            
            # Verificar se pertence ao usuário
            if request.user.is_authenticated and subscription.user != request.user:
                return Response(
                    {'error': 'Sem permissão'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # Cancelar no MP
            mp_subs = MercadoPagoSubscriptions()
            mp_result = mp_subs.cancel_subscription(
                subscription.mercadopago_subscription_id
            )
            
            # Atualizar registro local
            subscription.cancel()
            
            return Response(
                {
                    'success': True,
                    'message': 'Assinatura cancelada com sucesso',
                    'status': subscription.status
                },
                status=status.HTTP_200_OK
            )
        
        except Subscription.DoesNotExist:
            return Response(
                {'error': 'Assinatura não encontrada'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        except MercadoPagoException as e:
            return Response(
                {'error': e.message},
                status=status.HTTP_502_BAD_GATEWAY
            )
```

---

## 📡 Webhooks

### Atualização do Webhook Existente

```python
# payments/views.py (webhook existente - adicionar suporte a assinaturas)

@api_view(['POST'])
def webhook_view(request):
    """
    Webhook unificado para pagamentos E assinaturas.
    """
    data = request.data
    action = data.get('action')
    topic = data.get('topic')  # Novo: 'payment' ou 'subscription'
    
    logger.info(f"Webhook recebido - Action: {action}, Topic: {topic}")
    
    # ==================== PAGAMENTOS ÚNICOS ====================
    if topic == 'payment' or action in ['payment.created', 'payment.updated']:
        payment_id = data.get('data', {}).get('id')
        
        # ... lógica existente de pagamento único ...
        
        return Response({'status': 'ok'}, status=200)
    
    # ==================== ASSINATURAS ====================
    elif topic == 'subscription' or action in ['subscription.created', 'subscription.updated']:
        subscription_id = data.get('data', {}).get('id')
        
        try:
            from subscriptions.models import Subscription
            from subscriptions.services import MercadoPagoSubscriptions
            
            # Buscar assinatura local
            subscription = Subscription.objects.get(
                mercadopago_subscription_id=subscription_id
            )
            
            # Buscar dados atualizados no MP
            mp_subs = MercadoPagoSubscriptions()
            mp_data = mp_subs.get_subscription(subscription_id)
            
            # Atualizar registro local
            subscription.status = mp_data.get('status')
            subscription.status_detail = mp_data.get('status_detail', '')
            subscription.next_billing_date = mp_data.get('next_payment_date')
            subscription.raw_response = mp_data
            subscription.save()
            
            logger.info(
                f"Assinatura {subscription.id} atualizada - "
                f"Status: {subscription.status}"
            )
            
            return Response({'status': 'ok'}, status=200)
        
        except Subscription.DoesNotExist:
            logger.warning(f"Assinatura não encontrada: {subscription_id}")
            return Response({'status': 'not found'}, status=404)
    
    # ==================== FATURAS ====================
    elif topic == 'invoice' or 'authorized_payment' in action:
        invoice_id = data.get('data', {}).get('id')
        
        try:
            from subscriptions.models import Invoice
            from subscriptions.services import MercadoPagoSubscriptions
            
            mp_subs = MercadoPagoSubscriptions()
            mp_data = mp_subs.get_invoice(invoice_id)
            
            # Buscar ou criar Invoice
            invoice, created = Invoice.objects.get_or_create(
                mercadopago_payment_id=invoice_id,
                defaults={
                    'subscription_id': mp_data.get('preapproval_id'),
                    'amount': mp_data.get('transaction_amount'),
                    'status': mp_data.get('status'),
                    'raw_response': mp_data
                }
            )
            
            if not created:
                invoice.status = mp_data.get('status')
                invoice.payment_date = mp_data.get('date_approved')
                invoice.raw_response = mp_data
                invoice.save()
            
            # Atualizar contador na subscription
            if mp_data.get('status') == 'approved':
                subscription = invoice.subscription
                subscription.payment_count += 1
                subscription.save()
            
            return Response({'status': 'ok'}, status=200)
        
        except Exception as e:
            logger.error(f"Erro ao processar invoice webhook: {str(e)}")
            return Response({'error': str(e)}, status=500)
    
    return Response({'status': 'ignored'}, status=200)
```

---

## 🚀 Roadmap de Implementação

### **Fase 1: Setup Inicial** (2-3 dias)

1. ✅ Criar novo app `subscriptions`
2. ✅ Criar models (SubscriptionPlan, Subscription, Invoice)
3. ✅ Criar migrations
4. ✅ Registrar no admin
5. ✅ Adicionar URLs ao projeto

```bash
python manage.py startapp subscriptions
python manage.py makemigrations subscriptions
python manage.py migrate
```

### **Fase 2: Service Layer** (2-3 dias)

1. ✅ Criar `MercadoPagoSubscriptions` service
2. ✅ Implementar métodos de planos
3. ✅ Implementar métodos de assinaturas
4. ✅ Testes unitários do service
5. ✅ Documentação

### **Fase 3: APIs e Views** (3-4 dias)

1. ✅ Criar serializers de assinaturas
2. ✅ Implementar API de criação de plano
3. ✅ Implementar API de criação de assinatura
4. ✅ Implementar API de cancelamento
5. ✅ Implementar API de pausa/retomada
6. ✅ Views de template (lista de planos, checkout)

### **Fase 4: Frontend** (3-4 dias)

1. ✅ Página de planos disponíveis
2. ✅ Checkout de assinatura (similar ao existente)
3. ✅ Painel de gerenciamento de assinatura
4. ✅ Histórico de faturas
5. ✅ Integração com card tokenization

### **Fase 5: Webhooks e Sincronização** (2-3 dias)

1. ✅ Atualizar webhook para suportar assinaturas
2. ✅ Processar notificações de assinaturas
3. ✅ Processar notificações de faturas
4. ✅ Sincronização periódica (Celery task)
5. ✅ Tratamento de falhas de pagamento

### **Fase 6: Admin e Gerenciamento** (2 dias)

1. ✅ Admin completo de planos
2. ✅ Admin completo de assinaturas
3. ✅ Filtros e buscas
4. ✅ Ações em massa
5. ✅ Relatórios básicos

### **Fase 7: Testes e Documentação** (3 dias)

1. ✅ Testes de integração
2. ✅ Testes E2E
3. ✅ Documentação da API
4. ✅ Guia de uso
5. ✅ Exemplos de código

---

## 📝 URLs Propostas

```python
# config/urls.py
urlpatterns = [
    # Pagamentos únicos (existente)
    path('payments/', include('payments.urls')),
    
    # Assinaturas (novo)
    path('subscriptions/', include('subscriptions.urls')),
]

# subscriptions/urls.py
urlpatterns = [
    # Frontend
    path('plans/', SubscriptionPlanListView.as_view(), name='plans_list'),
    path('plans/<int:pk>/', SubscriptionPlanDetailView.as_view(), name='plan_detail'),
    path('checkout/<int:plan_id>/', SubscriptionCheckoutView.as_view(), name='checkout'),
    path('manage/', SubscriptionManageView.as_view(), name='manage'),
    
    # API
    path('api/plans/', PlanListAPIView.as_view(), name='api_plans_list'),
    path('api/subscriptions/create/', CreateSubscriptionAPIView.as_view(), name='api_create_subscription'),
    path('api/subscriptions/<int:id>/', SubscriptionDetailAPIView.as_view(), name='api_subscription_detail'),
    path('api/subscriptions/<int:id>/cancel/', CancelSubscriptionAPIView.as_view(), name='api_cancel_subscription'),
    path('api/subscriptions/<int:id>/pause/', PauseSubscriptionAPIView.as_view(), name='api_pause_subscription'),
    path('api/subscriptions/<int:id>/invoices/', InvoiceListAPIView.as_view(), name='api_invoices'),
]
```

---

## 🔄 Compatibilidade e Coexistência

### Como os dois sistemas coexistem:

#### 1. **Apps Separados**
```
payments/           → Pagamentos únicos (cartão, PIX, boleto)
subscriptions/      → Assinaturas recorrentes (planos mensais/anuais)
```

#### 2. **Services Separados**
```python
# Para pagamento único
from payments.services import MercadoPago
mp = MercadoPago()
mp.pay_with_card(...)

# Para assinaturas
from subscriptions.services import MercadoPagoSubscriptions
mp_subs = MercadoPagoSubscriptions()
mp_subs.create_subscription(...)
```

#### 3. **Models Separados**
- `Payment` → Pagamento único
- `Subscription` → Assinatura recorrente
- `Invoice` → Cobrança de assinatura

#### 4. **Webhooks Unificados** ✅
- Um único endpoint `/api/payments/webhook/`
- Identifica o tipo pelo `topic` ou `action`
- Roteia para o handler correto

#### 5. **Reutilização de Código**
```python
# Reutilizar tokenização de cartão
from payments.services.mercadopago import MercadoPago

mp = MercadoPago()
card_token = mp._MercadoPago__get_card_token(card_data)  # Reutilizar método privado

# Ou tornar público:
class MercadoPago:
    def tokenize_card(self, card_data: dict) -> str:
        """Tokeniza cartão (método público para reutilização)."""
        return self.__get_card_token(card_data)
```

---

## 🎯 Benefícios da Arquitetura

### ✅ **Separação de Responsabilidades**
- Cada app tem uma responsabilidade clara
- Fácil manutenção e evolução
- Testes isolados

### ✅ **Reutilização**
- Ambos os projetos podem usar o mesmo código base
- Podem ser instalados separadamente
- Plug-and-play em diferentes projetos SaaS

### ✅ **Escalabilidade**
- Adicionar novos tipos de pagamento sem afetar assinaturas
- Adicionar novos tipos de planos sem afetar pagamentos únicos
- Microsserviços-ready (podem virar serviços separados no futuro)

### ✅ **Flexibilidade**
- Projeto A: Apenas pagamentos únicos (`INSTALLED_APPS = ['payments']`)
- Projeto B: Apenas assinaturas (`INSTALLED_APPS = ['subscriptions']`)
- Projeto C: Ambos (`INSTALLED_APPS = ['payments', 'subscriptions']`)

---

## 📚 Exemplo de Uso em Projeto SaaS

### Cenário: Plataforma de Cursos Online

```python
# Pagamento único: Compra de curso avulso
from payments.services import MercadoPago

mp = MercadoPago()
result = mp.pay_with_card(
    amount=199.90,
    description="Curso Python Avançado",
    card_data=card_data,
    payer=payer_data,
    installments=3
)
# Cliente paga R$ 199,90 em 3x e tem acesso ao curso

# Assinatura: Plano mensal com acesso a todos os cursos
from subscriptions.services import MercadoPagoSubscriptions

mp_subs = MercadoPagoSubscriptions()

# 1. Criar plano
plan_result = mp_subs.create_plan(
    name="Plano Premium",
    amount=49.90,
    frequency=1,
    frequency_type='months',
    has_trial=True,
    trial_frequency=7,
    trial_frequency_type='days'
)

# 2. Cliente assina o plano
subscription_result = mp_subs.create_subscription(
    plan_id=plan_result['id'],
    payer_email='cliente@email.com',
    card_token_id=card_token,
    external_reference='sub-123'
)
# Cliente paga R$ 49,90/mês e tem acesso a TODOS os cursos
# Primeiro mês com 7 dias grátis
```

---

## 🔐 Segurança e Boas Práticas

### 1. **Validação de Ownership**
```python
def get_queryset(self):
    # Usuário só vê suas próprias assinaturas
    if self.request.user.is_authenticated:
        return Subscription.objects.filter(user=self.request.user)
    return Subscription.objects.none()
```

### 2. **Webhook Signature Validation**
```python
@api_view(['POST'])
def webhook_view(request):
    # Validar assinatura do MP (x-signature header)
    signature = request.headers.get('x-signature')
    if not validate_mp_signature(signature, request.body):
        return Response({'error': 'Invalid signature'}, status=403)
    
    # Processar webhook...
```

### 3. **Rate Limiting**
```python
from rest_framework.throttling import UserRateThrottle

class CreateSubscriptionAPIView(APIView):
    throttle_classes = [UserRateThrottle]  # Limitar criação de assinaturas
```

### 4. **Idempotência**
- Sempre usar `X-Idempotency-Key` nas requisições ao MP
- Armazenar `external_reference` único para cada assinatura
- Evitar duplicações

---

## 📊 Monitoramento e Métricas

### Métricas Importantes

```python
# subscriptions/metrics.py

class SubscriptionMetrics:
    @staticmethod
    def get_active_subscriptions_count():
        return Subscription.objects.filter(
            status__in=['authorized', 'pending']
        ).count()
    
    @staticmethod
    def get_mrr():  # Monthly Recurring Revenue
        """Receita Recorrente Mensal."""
        active_subs = Subscription.objects.filter(status='authorized')
        return sum(sub.current_amount for sub in active_subs)
    
    @staticmethod
    def get_churn_rate(period_days=30):
        """Taxa de cancelamento."""
        start_date = timezone.now() - timedelta(days=period_days)
        
        active_at_start = Subscription.objects.filter(
            created_at__lt=start_date,
            status='authorized'
        ).count()
        
        cancelled_in_period = Subscription.objects.filter(
            cancelled_at__gte=start_date,
            cancelled_at__lte=timezone.now()
        ).count()
        
        return (cancelled_in_period / active_at_start * 100) if active_at_start > 0 else 0
    
    @staticmethod
    def get_failed_payments_count():
        """Pagamentos falhados no último mês."""
        last_month = timezone.now() - timedelta(days=30)
        return Invoice.objects.filter(
            created_at__gte=last_month,
            status='rejected'
        ).count()
```

---

## 🧪 Testes

### Estrutura de Testes

```
subscriptions/
└── tests/
    ├── __init__.py
    ├── test_models.py           # Testes dos models
    ├── test_services.py         # Testes do MercadoPagoSubscriptions
    ├── test_views.py            # Testes das views e APIs
    ├── test_webhooks.py         # Testes dos webhooks
    └── test_integration.py      # Testes de integração E2E
```

### Exemplo de Teste

```python
# subscriptions/tests/test_services.py

class TestMercadoPagoSubscriptions(TestCase):
    def setUp(self):
        self.mp_subs = MercadoPagoSubscriptions()
    
    @mock.patch('requests.post')
    def test_create_plan(self, mock_post):
        mock_post.return_value.ok = True
        mock_post.return_value.json.return_value = {
            'id': 'plan-123',
            'status': 'active'
        }
        
        result = self.mp_subs.create_plan(
            name='Plano Teste',
            amount=29.90,
            frequency=1,
            frequency_type='months'
        )
        
        self.assertEqual(result['id'], 'plan-123')
        self.assertEqual(result['status'], 'active')
```

---

## 📖 Documentação API

### Swagger/OpenAPI

```python
# config/settings.py
INSTALLED_APPS = [
    ...
    'drf_yasg',  # Swagger
]

# config/urls.py
from drf_yasg.views import get_schema_view
from drf_yasg import openapi

schema_view = get_schema_view(
   openapi.Info(
      title="MP Checkout API",
      default_version='v1',
      description="API para pagamentos únicos e assinaturas",
   ),
   public=True,
)

urlpatterns = [
    path('swagger/', schema_view.with_ui('swagger'), name='schema-swagger-ui'),
    path('redoc/', schema_view.with_ui('redoc'), name='schema-redoc'),
]
```

---

## 🎓 Conclusão

### Resumo da Estratégia

1. **✅ Não quebra nada existente** - Apps completamente separados
2. **✅ Reutilizável** - Pode ser usado em múltiplos projetos
3. **✅ Escalável** - Fácil adicionar novos recursos
4. **✅ Testável** - Testes isolados por responsabilidade
5. **✅ Documentado** - Código autodocumentado e APIs documentadas
6. **✅ Profissional** - Segue best practices do Django e DRF

### Próximos Passos

1. **Revisar e aprovar** este plano
2. **Criar branch** `feature/subscriptions`
3. **Implementar Fase 1** (Setup)
4. **Code Review** incremental
5. **Deploy em staging**
6. **Testes com usuários reais**
7. **Deploy em produção**

### Estimativa Total de Tempo

- **15-20 dias úteis** para implementação completa
- **5 dias** de testes e ajustes
- **2 dias** de documentação final

---

**Autor:** GitHub Copilot  
**Data:** 02/10/2025  
**Versão:** 1.0
