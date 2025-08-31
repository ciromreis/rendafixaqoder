# Sistema Avançado de Gestão de Renda Fixa Brasileira

## 🎯 Visão Geral

Este sistema é uma solução completa e profissional para análise, comparação e gestão de investimentos em renda fixa no Brasil. Desenvolvido com foco nas especificidades do mercado brasileiro, incluindo cálculos precisos de impostos, indexadores econômicos e características únicas dos produtos de renda fixa nacionais.

### 🏆 Características Principais

- **Cálculo Avançado**: Engine de cálculo com composição segmentada por períodos, considerando mudanças nas taxas SELIC/CDI durante o investimento
- **Precisão Tributária**: Implementação completa da legislação brasileira (IR regressivo, IOF, isenções)
- **Integração de Mercado**: ETL automatizado para dados do BACEN, B3 e IBGE
- **Visualizações Sofisticadas**: Dashboards interativos com análises de risco-retorno, alocação de ativos e cenários
- **Arquitetura Moderna**: Backend FastAPI + Frontend React com componentes TypeScript tipados

## 🚀 Tecnologias Utilizadas

### Backend
- **FastAPI**: Framework web de alta performance
- **PostgreSQL**: Banco de dados relacional com suporte a JSONB
- **SQLAlchemy**: ORM com suporte a async/await
- **Pydantic**: Validação de dados e serialização
- **Decimal**: Precisão matemática para cálculos financeiros
- **Pandas**: Manipulação e análise de dados econômicos

### Frontend
- **React 18**: Biblioteca UI com hooks modernos
- **TypeScript**: Tipagem estática para JavaScript
- **Tailwind CSS**: Framework CSS utilitário
- **Recharts**: Biblioteca de gráficos para React
- **React Query**: Gerenciamento de estado do servidor
- **Zod**: Validação de esquemas TypeScript

### Infraestrutura
- **Supabase**: Backend-as-a-Service para PostgreSQL
- **Netlify**: Hospedagem frontend com Edge Functions
- **Redis**: Cache para otimização de performance

## 📊 Funcionalidades Implementadas

### 1. Tipos de Investimento Suportados
- **CDB**: Certificado de Depósito Bancário
- **LCI/LCA**: Letras de Crédito (Imobiliário/Agronegócio)
- **Tesouro Direto**: SELIC, IPCA+, Prefixado
- **Debêntures**: Comuns e Incentivadas
- **CRI/CRA**: Certificados de Recebíveis
- **Poupança**: Caderneta de Poupança
- **FIDC**: Fundos de Direitos Creditórios

### 2. Modalidades de Taxa
- **Pré-Fixado**: Taxa fixa definida na contratação
- **Pós-Fixado**: Percentual do CDI ou SELIC
- **IPCA+**: Inflação + taxa fixa adicional
- **IGP-M+**: IGP-M + taxa fixa adicional

### 3. Cálculos Financeiros Avançados
- Composição segmentada por mudanças de taxa
- IPCA com encadeamento mensal preciso
- IR regressivo (22,5% → 15%) por prazo
- IOF com decaimento diário (primeiros 29 dias)
- Projeções econômicas personalizadas

### 4. Análises e Visualizações
- Dashboard de performance do portfólio
- Matriz risco vs. retorno
- Distribuição de alocação de ativos
- Análise de cenários econômicos
- Comparação com benchmarks de mercado

## 🛠️ Instalação e Configuração

### Pré-requisitos
- Node.js 18+ e npm/yarn
- Python 3.11+
- PostgreSQL 14+ (ou conta Supabase)
- Git

### 1. Clone o Repositório
```bash
git clone https://github.com/seu-usuario/github-fixedincome.git
cd github-fixedincome
```

### 2. Configuração do Backend

#### Instalar Dependências
```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

#### Configurar Variáveis de Ambiente
Crie o arquivo `.env` no diretório `backend/`:
```env
# Database
SQLALCHEMY_DATABASE_URI=postgresql://user:password@localhost:5432/fixedincome
DATABASE_URL=postgresql://user:password@localhost:5432/fixedincome

# APIs Externas
BACEN_API_URL=https://api.bcb.gov.br/dados/serie/bcdata.sgs.{series_id}/dados
IBGE_API_URL=https://servicodados.ibge.gov.br/api/v3/agregados

# Cache (opcional)
REDIS_URL=redis://localhost:6379

# Segurança
SECRET_KEY=sua-chave-secreta-aqui
```

#### Executar Migrações
```bash
# Criar o banco de dados
psql -U postgres -c "CREATE DATABASE fixedincome;"

# Executar schema
psql -U user -d fixedincome -f ../schema_enhanced.sql
```

#### Iniciar Servidor de Desenvolvimento
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Configuração do Frontend

#### Instalar Dependências
```bash
cd ../frontend
npm install
```

#### Configurar Variáveis de Ambiente
Crie o arquivo `.env.local`:
```env
VITE_API_BASE_URL=http://localhost:8000
VITE_SUPABASE_URL=your-supabase-url
VITE_SUPABASE_ANON_KEY=your-supabase-anon-key
```

#### Iniciar Servidor de Desenvolvimento
```bash
npm run dev
```

O frontend estará disponível em `http://localhost:5173`

### 4. Configuração da Base de Dados (Supabase)

#### Alternativa Simplificada com Supabase
1. Crie uma conta no [Supabase](https://supabase.com)
2. Crie um novo projeto
3. Execute o script `schema_enhanced.sql` no editor SQL
4. Configure as variáveis de ambiente com as credenciais do Supabase

## 📈 Uso do Sistema

### 1. Adicionando um Investimento

```typescript
// Exemplo de requisição para criar investimento
const investment = {
  asset_type_name: "CDB",
  rate_type_name: "Pós-Fixado (CDI)",
  invested_amount: 10000,
  investment_date: "2024-01-01",
  maturity_date: "2024-12-31",
  reference_rate: 105, // 105% do CDI
  issuer_name: "Banco XYZ"
};

const response = await fetch('/api/investments', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(investment)
});
```

### 2. Calculando Retornos

O sistema calcula automaticamente:
- **Retorno Bruto**: Baseado na modalidade de taxa
- **IOF**: Para investimentos < 30 dias
- **Imposto de Renda**: Tabela regressiva
- **Retorno Líquido**: Valor final após impostos
- **Taxa Anualizada**: Para comparação entre investimentos

### 3. Análise de Portfólio

```typescript
// Obter resumo do portfólio
const portfolio = await fetch('/api/portfolio/summary?user_id=123')
  .then(res => res.json());

console.log(portfolio);
// {
//   total_invested: 100000,
//   total_net_return: 108750,
//   weighted_avg_return: 0.0875,
//   asset_allocation: { "CDB": 40, "LCI": 30, "Tesouro IPCA+": 30 }
// }
```

### 4. Análise de Cenários

```typescript
// Executar análise de cenários
const scenarios = {
  optimistic: { selic_adjustment: 0.02 },
  pessimistic: { selic_adjustment: -0.02 }
};

const analysis = await fetch('/api/portfolio/scenario-analysis', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    investment_ids: ['inv1', 'inv2'],
    scenarios
  })
});
```

## 🧪 Testes

### Backend
```bash
cd backend
pytest tests/ -v
pytest tests/test_advanced_financial_calculator.py -v
```

### Frontend
```bash
cd frontend
npm test
npm run test:coverage
```

### Testes de Integração
```bash
# Teste completo do sistema
python backend/tests/test_integration.py
```

## 🚀 Deploy em Produção

### 1. Deploy do Backend (Railway/Heroku)

#### Usando Railway
```bash
# Instalar Railway CLI
npm install -g @railway/cli

# Login e deploy
railway login
railway init
railway add postgresql
railway up
```

#### Usando Heroku
```bash
# Instalar Heroku CLI
heroku create seu-app-fixedincome
heroku addons:create heroku-postgresql:hobby-dev
git push heroku main
```

### 2. Deploy do Frontend (Netlify)

#### Configuração do `netlify.toml`
```toml
[build]
  command = "npm run build"
  publish = "dist"

[context.production.environment]
  VITE_API_BASE_URL = "https://seu-backend.railway.app"

[[redirects]]
  from = "/*"
  to = "/index.html"
  status = 200
```

#### Deploy Automático
1. Conecte seu repositório ao Netlify
2. Configure as variáveis de ambiente
3. Deploy automático a cada push

### 3. Configuração do ETL (Cron Jobs)

#### Usando GitHub Actions
```yaml
# .github/workflows/etl.yml
name: ETL Market Data
on:
  schedule:
    - cron: '0 6 * * *'  # Diário às 6h
jobs:
  etl:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Run ETL
        run: python backend/app/services/etl_framework.py
```

## 📊 Monitoramento e Observabilidade

### 1. Logs Estruturados
```python
import logging
import structlog

# Configuração de logs estruturados
logging.basicConfig(
    format="%(message)s",
    stream=sys.stdout,
    level=logging.INFO,
)

logger = structlog.get_logger()

# Uso nos cálculos
logger.info("calculation_completed", 
    investment_id=investment.id,
    gross_return=float(result.gross_return),
    net_return=float(result.net_return)
)
```

### 2. Métricas de Performance
- Tempo de resposta das APIs
- Taxa de sucesso dos cálculos
- Performance do ETL
- Uso de cache Redis

### 3. Alertas
- Falhas no ETL de dados de mercado
- Erro de cálculos financeiros
- Latência alta nas APIs

## 🔧 Troubleshooting

### Problemas Comuns

#### 1. Erro de Conexão com Banco
```bash
# Verificar status do PostgreSQL
pg_isready -h localhost -p 5432

# Testar conexão manual
psql postgresql://user:password@localhost:5432/fixedincome
```

#### 2. Falha no ETL de Dados
```python
# Executar manualmente para debug
python -c "
from backend.app.services.etl_framework import update_market_data
import asyncio
result = asyncio.run(update_market_data('postgresql://...'))
print(result)
"
```

#### 3. Erro de Cálculo Financeiro
```python
# Verificar dados de entrada
from backend.app.services.advanced_financial_calculator import BrazilianFixedIncomeCalculator
calc = BrazilianFixedIncomeCalculator()
# Debug com logs detalhados
```

### Logs de Debug
```bash
# Backend
export LOG_LEVEL=DEBUG
uvicorn app.main:app --log-level debug

# Frontend
npm run dev -- --debug
```

## 🤝 Contribuindo

### Guidelines de Desenvolvimento

1. **Código**: Seguir padrões PEP 8 (Python) e Prettier (TypeScript)
2. **Testes**: Cobertura mínima de 80%
3. **Documentação**: Atualizar README e docstrings
4. **Types**: Usar tipagem estática (Python typing, TypeScript)

### Processo de Contribuição

1. Fork do repositório
2. Criar branch feature (`git checkout -b feature/nova-funcionalidade`)
3. Commits com mensagens descritivas
4. Testes para nova funcionalidade
5. Pull request com descrição detalhada

## 📚 Recursos Adicionais

### Documentação das APIs
- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`

### Referências Técnicas
- [Lei 8.894/1994](http://www.planalto.gov.br/ccivil_03/leis/l8894.htm) - IOF
- [RIR/2018 Art. 768](http://normas.receita.fazenda.gov.br/sijut2consulta/link.action?visao=anotado&idAto=92278) - IR Regressivo
- [BACEN SGS API](https://dadosabertos.bcb.gov.br/dataset/20542-selic-taxa-de-juros) - Dados SELIC
- [IBGE SIDRA API](https://servicodados.ibge.gov.br/api/docs/agregados) - Dados IPCA

### Suporte
- **Issues**: [GitHub Issues](https://github.com/seu-usuario/github-fixedincome/issues)
- **Discussões**: [GitHub Discussions](https://github.com/seu-usuario/github-fixedincome/discussions)
- **Email**: suporte@fixedincome.app

## 📄 Licença

MIT License - veja o arquivo `LICENSE` para detalhes.

## 🎉 Reconhecimentos

Sistema desenvolvido com foco na precisão e conformidade com a legislação brasileira, seguindo as melhores práticas de engenharia de software e experiência do usuário.

---

**Versão**: 2.0.0  
**Última Atualização**: Dezembro 2024  
**Autor**: Equipe Fixed Income Brasil