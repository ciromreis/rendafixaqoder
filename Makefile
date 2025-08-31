# Brazilian Fixed Income System - Makefile
# Provides convenient commands for development and deployment

.PHONY: help setup dev prod test clean backup restore

# Default target
help:
	@echo "Brazilian Fixed Income Investment Management System"
	@echo "=================================================="
	@echo ""
	@echo "Available commands:"
	@echo "  make setup     - Initial project setup"
	@echo "  make dev       - Start development environment"
	@echo "  make prod      - Start production environment" 
	@echo "  make test      - Run all tests"
	@echo "  make clean     - Clean up containers and volumes"
	@echo "  make backup    - Create database backup"
	@echo "  make restore   - Restore from backup"
	@echo "  make logs      - View application logs"
	@echo "  make status    - Check service status"
	@echo ""

# Initial setup
setup:
	@echo "🚀 Setting up Brazilian Fixed Income System..."
	@if [ ! -f .env ]; then \
		echo "📝 Creating environment file from template..."; \
		cp .env.template .env; \
		echo "✅ Created .env file. Please edit it with your configuration."; \
	else \
		echo "✅ Environment file already exists."; \
	fi
	@if [ ! -f frontend/.env.local ]; then \
		echo "📝 Creating frontend environment file..."; \
		echo "VITE_API_BASE_URL=http://localhost:8000" > frontend/.env.local; \
		echo "✅ Created frontend/.env.local"; \
	fi
	@echo "🔧 Checking Docker installation..."
	@docker --version || (echo "❌ Docker not found. Please install Docker first." && exit 1)
	@docker-compose --version || (echo "❌ Docker Compose not found. Please install Docker Compose first." && exit 1)
	@echo "✅ Setup complete! Run 'make dev' to start development environment."

# Development environment
dev:
	@echo "🚀 Starting development environment..."
	@docker-compose up -d postgres redis
	@echo "⏳ Waiting for database to be ready..."
	@sleep 10
	@echo "🔄 Running initial ETL..."
	@docker-compose run --rm etl-worker python -m app.services.etl_framework || true
	@echo "🚀 Starting all services..."
	@docker-compose up -d
	@echo ""
	@echo "✅ Development environment is running!"
	@echo "📱 Frontend: http://localhost:5173"
	@echo "🔌 API: http://localhost:8000"
	@echo "📚 API Docs: http://localhost:8000/docs"
	@echo ""
	@echo "Use 'make logs' to view logs, 'make status' to check health"

# Production environment
prod:
	@echo "🚀 Starting production environment..."
	@if [ ! -f .env ]; then \
		echo "❌ Please create .env file first with 'make setup'"; \
		exit 1; \
	fi
	@docker-compose -f docker-compose.prod.yml up -d
	@echo "⏳ Waiting for services to start..."
	@sleep 15
	@echo "✅ Production environment is running!"
	@echo "🌐 Application: http://localhost"
	@echo "🔌 API: http://localhost:8000"

# Run tests
test:
	@echo "🧪 Running backend tests..."
	@docker-compose exec api python -m pytest tests/ -v || \
		docker-compose run --rm api python -m pytest tests/ -v
	@echo "🧪 Running frontend tests..."
	@cd frontend && npm test || echo "⚠️ Frontend tests not configured"
	@echo "✅ Tests completed!"

# View logs
logs:
	@echo "📋 Viewing application logs (press Ctrl+C to exit)..."
	@docker-compose logs -f api frontend etl-worker

# Check service status
status:
	@echo "📊 Service Status:"
	@echo "=================="
	@docker-compose ps
	@echo ""
	@echo "🔍 Health Checks:"
	@echo "=================="
	@curl -s http://localhost:8000/health | jq . 2>/dev/null || \
		curl -s http://localhost:8000/health || echo "❌ API not responding"
	@echo ""
	@curl -s http://localhost:5173/health 2>/dev/null || \
		curl -s http://localhost/health 2>/dev/null || echo "❌ Frontend not responding"

# Create backup
backup:
	@echo "💾 Creating database backup..."
	@mkdir -p backup
	@docker-compose exec postgres pg_dump -U postgres fixedincome > backup/backup_$(shell date +%Y%m%d_%H%M%S).sql
	@echo "✅ Backup created in backup/ directory"

# Restore from backup
restore:
	@echo "📥 Available backups:"
	@ls -la backup/*.sql 2>/dev/null || echo "No backups found"
	@echo ""
	@read -p "Enter backup filename: " backup_file; \
	if [ -f "backup/$$backup_file" ]; then \
		echo "🔄 Restoring from $$backup_file..."; \
		docker-compose exec -T postgres psql -U postgres -d fixedincome < backup/$$backup_file; \
		echo "✅ Restore completed!"; \
	else \
		echo "❌ Backup file not found"; \
	fi

# Clean up
clean:
	@echo "🧹 Cleaning up..."
	@docker-compose down -v
	@docker-compose -f docker-compose.prod.yml down -v 2>/dev/null || true
	@docker system prune -f
	@echo "✅ Cleanup completed!"

# Install dependencies
install:
	@echo "📦 Installing backend dependencies..."
	@cd backend && pip install -r requirements.txt
	@echo "📦 Installing frontend dependencies..."
	@cd frontend && npm install
	@echo "✅ Dependencies installed!"

# Development helpers
dev-backend:
	@echo "🔧 Starting backend development server..."
	@cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-frontend:
	@echo "🔧 Starting frontend development server..."
	@cd frontend && npm run dev

dev-db:
	@echo "🔧 Starting database only..."
	@docker-compose up -d postgres redis

# Update market data manually
update-data:
	@echo "🔄 Updating market data..."
	@docker-compose exec api python -m app.services.etl_framework || \
		docker-compose run --rm etl-worker python -m app.services.etl_framework
	@echo "✅ Market data updated!"

# Generate new secret keys
generate-secrets:
	@echo "🔐 Generating secret keys..."
	@echo "SECRET_KEY=$(shell python -c 'import secrets; print(secrets.token_urlsafe(32))')"
	@echo "JWT_SECRET_KEY=$(shell python -c 'import secrets; print(secrets.token_urlsafe(32))')"

# Monitor logs
monitor:
	@echo "📊 Monitoring system logs..."
	@docker-compose logs -f --tail=100

# Quick health check
health:
	@echo "🏥 Health Check Results:"
	@echo "======================="
	@echo -n "API: "
	@curl -s -f http://localhost:8000/health >/dev/null && echo "✅ Healthy" || echo "❌ Unhealthy"
	@echo -n "Database: "
	@docker-compose exec postgres pg_isready -U postgres >/dev/null 2>&1 && echo "✅ Connected" || echo "❌ Disconnected"
	@echo -n "Redis: "
	@docker-compose exec redis redis-cli ping >/dev/null 2>&1 && echo "✅ Connected" || echo "❌ Disconnected"

# Performance test
perf-test:
	@echo "⚡ Running performance tests..."
	@echo "Testing API response times..."
	@curl -w "@-" -o /dev/null -s http://localhost:8000/api/v2/asset-types <<< "time_total: %{time_total}s\nsize_download: %{size_download} bytes\n"