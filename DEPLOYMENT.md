# 🚀 Deployment Guide - Brazilian Fixed Income System

## Quick Start Options

### Option 1: Docker Compose (Recommended for Development)

```bash
# 1. Clone and setup
git clone https://github.com/your-repo/github-fixedincome.git
cd github-fixedincome

# 2. Configure environment
cp .env.template .env
# Edit .env with your configuration

# 3. Start all services
docker-compose up -d

# 4. Initialize data (optional)
docker-compose exec api python -m app.services.etl_framework
```

Access the application:
- Frontend: http://localhost:5173
- API: http://localhost:8000
- API Docs: http://localhost:8000/docs

### Option 2: Supabase + Netlify (Recommended for Production)

#### Backend (Supabase)
1. Create a [Supabase](https://supabase.com) project
2. Run the schema: Copy `schema_enhanced.sql` content to Supabase SQL Editor
3. Configure Row Level Security (RLS) policies as needed

#### Frontend (Netlify)
1. Connect your GitHub repo to [Netlify](https://netlify.com)
2. Set build settings:
   - Build command: `cd frontend && npm run build`
   - Publish directory: `frontend/dist`
3. Add environment variables in Netlify dashboard

#### API (Railway/Heroku/DigitalOcean)
1. Deploy the `backend/` directory to your preferred platform
2. Add environment variables
3. Set startup command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`

---

## Production Deployment

### 1. Database Setup (PostgreSQL)

#### Option A: Supabase (Easiest)
```bash
# 1. Create Supabase project
# 2. Copy schema_enhanced.sql to SQL Editor
# 3. Note down connection details
```

#### Option B: Self-hosted PostgreSQL
```bash
# Install PostgreSQL
sudo apt-get update
sudo apt-get install postgresql postgresql-contrib

# Create database and user
sudo -u postgres psql
CREATE DATABASE fixedincome;
CREATE USER fixedincomeuser WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE fixedincome TO fixedincomeuser;
\q

# Run schema
psql -U fixedincomeuser -d fixedincome -f schema_enhanced.sql
```

### 2. Backend API Deployment

#### Option A: Railway (Recommended)
```bash
# Install Railway CLI
npm install -g @railway/cli

# Login and deploy
railway login
cd backend
railway deploy
```

#### Option B: Heroku
```bash
# Install Heroku CLI
# Login and create app
heroku login
heroku create your-app-name

# Add PostgreSQL addon
heroku addons:create heroku-postgresql:mini

# Deploy
git subtree push --prefix backend heroku main
```

#### Option C: DigitalOcean App Platform
1. Connect GitHub repository
2. Select `backend/` directory
3. Configure environment variables
4. Deploy

### 3. Frontend Deployment

#### Option A: Netlify (Recommended)
```bash
# Connect GitHub repo to Netlify
# Build settings:
# - Base directory: frontend
# - Build command: npm run build
# - Publish directory: frontend/dist

# Environment variables (add in Netlify dashboard):
VITE_API_BASE_URL=https://your-api-domain.com
VITE_SUPABASE_URL=https://your-project.supabase.co
VITE_SUPABASE_ANON_KEY=your-anon-key
```

#### Option B: Vercel
```bash
# Install Vercel CLI
npm install -g vercel

# Deploy
cd frontend
vercel --prod
```

---

## Environment Configuration

### Backend Environment Variables

```bash
# Database
SQLALCHEMY_DATABASE_URI=postgresql://user:pass@host:port/db
DATABASE_URL=postgresql://user:pass@host:port/db

# Security
SECRET_KEY=your-secret-key-minimum-32-chars
JWT_SECRET_KEY=your-jwt-secret

# External APIs
BACEN_API_URL=https://api.bcb.gov.br/dados/serie/bcdata.sgs.{series_id}/dados
IBGE_API_URL=https://servicodados.ibge.gov.br/api/v3/agregados

# Optional: Redis Cache
REDIS_URL=redis://localhost:6379

# Application
DEBUG=false
ENVIRONMENT=production
CORS_ORIGINS=https://your-frontend-domain.com
```

### Frontend Environment Variables

```bash
# API Configuration
VITE_API_BASE_URL=https://your-api-domain.com

# Supabase (if using)
VITE_SUPABASE_URL=https://your-project.supabase.co
VITE_SUPABASE_ANON_KEY=your-anon-key

# Optional: Analytics
VITE_GOOGLE_ANALYTICS_ID=GA-XXXXXXXXX
```

---

## Performance Optimization

### 1. Database Optimization
```sql
-- Add indexes for better performance
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_investments_user_dates 
ON investments(user_id, investment_date, maturity_date);

CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_rate_curves_date_type 
ON interest_rate_curves(date DESC, rate_type);

-- Enable query plan caching
ALTER SYSTEM SET shared_preload_libraries = 'pg_stat_statements';
```

### 2. API Optimization
```python
# Enable response caching
@app.middleware("http")
async def add_cache_headers(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "public, max-age=300"
    return response
```

### 3. Frontend Optimization
```typescript
// Enable code splitting
const AdvancedDashboard = lazy(() => import('./components/AdvancedDashboard'));

// Use React Query for caching
const { data: portfolio } = useQuery(
  ['portfolio', userId],
  () => fetchPortfolio(userId),
  { staleTime: 5 * 60 * 1000 } // 5 minutes
);
```

---

## Monitoring and Maintenance

### 1. Health Checks
```bash
# API Health
curl https://your-api-domain.com/health

# Database Health
curl https://your-api-domain.com/api/status
```

### 2. Log Monitoring
```bash
# View API logs (Docker)
docker-compose logs -f api

# View ETL logs
docker-compose logs -f etl-worker
```

### 3. Automated ETL Updates
```bash
# Setup cron job for data updates
# Add to crontab:
0 */6 * * * curl -X POST https://your-api-domain.com/api/v2/market-data/update
```

### 4. Database Backup
```bash
# Automated backup script
#!/bin/bash
DATE=$(date +%Y%m%d_%H%M%S)
pg_dump $DATABASE_URL > backup_$DATE.sql
aws s3 cp backup_$DATE.sql s3://your-backup-bucket/
```

---

## Security Considerations

### 1. API Security
- Enable HTTPS in production
- Use strong JWT secrets
- Implement rate limiting
- Validate all inputs
- Use CORS appropriately

### 2. Database Security
- Use connection pooling
- Enable SSL connections
- Regular security updates
- Backup encryption

### 3. Infrastructure Security
- Use secrets management (AWS Secrets Manager, etc.)
- Enable WAF if using cloud providers
- Regular dependency updates
- Monitor access logs

---

## Troubleshooting

### Common Issues

#### Database Connection Issues
```bash
# Check connectivity
psql $DATABASE_URL -c "SELECT 1;"

# Check logs
docker-compose logs postgres
```

#### API Not Starting
```bash
# Check dependencies
pip install -r requirements.txt

# Check environment
python -c "from app.core.config import settings; print(settings.SQLALCHEMY_DATABASE_URI)"
```

#### Frontend Build Issues
```bash
# Clear cache
rm -rf node_modules package-lock.json
npm install

# Check environment
cat .env.local
```

### Performance Issues
```bash
# Monitor database performance
SELECT query, calls, total_time, mean_time 
FROM pg_stat_statements 
ORDER BY total_time DESC LIMIT 10;

# Monitor API performance
curl -w "@curl-format.txt" -o /dev/null https://your-api-domain.com/api/v2/portfolio/summary
```

---

## Support

For deployment issues or questions:
1. Check the troubleshooting section above
2. Review logs for error messages
3. Ensure all environment variables are set correctly
4. Verify database schema is properly applied

For feature requests or bugs, please create an issue in the GitHub repository.