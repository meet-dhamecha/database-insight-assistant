# Docker Setup Guide for LocalDB AI

This guide explains how to run the LocalDB AI application using Docker instead of a virtual environment.

## 📋 Prerequisites

1. **Docker Desktop** installed and running
   - Download from: https://www.docker.com/products/docker-desktop
   
2. **Docker Compose** (included with Docker Desktop)

## 🚀 Quick Start

### 1. Configure Environment Variables

Copy the example environment file and add your API key:

```powershell
# Copy the example file
Copy-Item .env.example .env

# Edit .env and add your GEMINI_API_KEY
notepad .env
```

Make sure to set your `GEMINI_API_KEY` in the `.env` file.

### 2. Build the Docker Image

```powershell
docker compose build
```

This may take a few minutes as it downloads and installs all dependencies.

### 3. Start the Application

```powershell
# Start in foreground (see logs)
docker compose up

# Or start in background (detached mode)
docker compose up -d
```

### 4. Access the Application

Open your browser and navigate to:
- **Main Application**: http://localhost:8000
- **Health Check**: http://localhost:8000/api/health/

### 5. Stop the Application

```powershell
# If running in foreground, press Ctrl+C

# If running in background
docker compose down
```

## 🔧 Common Commands

### View Logs

```powershell
# View all logs
docker compose logs

# Follow logs in real-time
docker compose logs -f

# View logs for specific service
docker compose logs web
```

### Rebuild After Code Changes

```powershell
# Rebuild and restart
docker compose up --build

# Or rebuild without starting
docker compose build --no-cache
```

### Run Django Management Commands

```powershell
# Run migrations
docker compose exec web python manage.py migrate

# Create superuser
docker compose exec web python manage.py createsuperuser

# Collect static files
docker compose exec web python manage.py collectstatic --noinput

# Open Django shell
docker compose exec web python manage.py shell
```

### Access Container Shell

```powershell
docker compose exec web bash
```

## 📁 Data Persistence

The following directories are mounted as volumes to persist data:

| Local Path | Container Path | Purpose |
|------------|----------------|---------|
| `./db.sqlite3` | `/app/db.sqlite3` | Django database |
| `./storage/` | `/app/storage/` | ChromaDB embeddings |
| `./media/` | `/app/media/` | Uploaded files |
| `./staticfiles/` | `/app/staticfiles/` | Static files |

## 🏗️ Architecture

```
┌─────────────────────────────────────────────┐
│              Docker Container               │
│  ┌────────────────────────────────────────┐│
│  │           Python 3.11 + Django          ││
│  │                                        ││
│  │  ┌────────────┐    ┌─────────────────┐ ││
│  │  │  Gunicorn  │    │  Static Files   │ ││
│  │  │  (3 workers)│    │                 │ ││
│  │  └────────────┘    └─────────────────┘ ││
│  │                                        ││
│  │  ┌────────────┐    ┌─────────────────┐ ││
│  │  │  SQLite    │    │    ChromaDB     │ ││
│  │  │  Database  │    │   Embeddings    │ ││
│  │  └────────────┘    └─────────────────┘ ││
│  └────────────────────────────────────────┘│
│                                            │
│  Port 8000 ◄──────────────────────────────┤
└─────────────────────────────────────────────┘
```

## 🛠️ Development Mode

For development with hot-reload, create a `docker-compose.override.yml`:

```yaml
version: '3.8'

services:
  web:
    command: python manage.py runserver 0.0.0.0:8000
    volumes:
      - .:/app
    environment:
      - DEBUG=True
```

Then run:
```powershell
docker compose up
```

## ❓ Troubleshooting

### Port Already in Use

If port 8000 is already in use:

```powershell
# Check what's using the port
netstat -ano | findstr :8000

# Or change the port in docker-compose.yml
ports:
  - "8080:8000"  # Use port 8080 instead
```

### Container Won't Start

Check the logs for errors:
```powershell
docker compose logs web
```

### Database Issues

If you encounter database issues:
```powershell
# Run migrations
docker compose exec web python manage.py migrate

# If needed, reset the database
docker compose down
Remove-Item db.sqlite3
docker compose up
```

### Permission Issues

On Windows, ensure Docker Desktop has access to your project directory in Settings > Resources > File Sharing.

## 🔒 Production Considerations

For production deployment:

1. **Set `DEBUG=False`** in your `.env` file
2. **Generate a new `SECRET_KEY`**
3. **Configure proper `ALLOWED_HOSTS`**
4. **Use a production database** (PostgreSQL recommended)
5. **Add HTTPS/TLS** via a reverse proxy (nginx/Traefik)
6. **Enable proper logging**

## 📚 Additional Resources

- [Docker Documentation](https://docs.docker.com/)
- [Django Deployment Checklist](https://docs.djangoproject.com/en/4.2/howto/deployment/checklist/)
- [Gunicorn Documentation](https://docs.gunicorn.org/)
