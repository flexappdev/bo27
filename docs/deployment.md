# BO27 - Deployment Guide

## Development Environment

### Prerequisites

- Python 3.11+
- MongoDB 7.0+
- Redis 7+
- Docker (optional)

### Local Setup

```bash
# Clone repository
cd /home/matsiems/BO/bo27

# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install dependencies
pip install -e .

# Configure environment
cp .env.example .env
# Edit .env with your configuration

# Start MongoDB (if not running)
mongod --dbpath /data/db

# Start Redis (if not running)
redis-server

# Run application
python main.py
```

### Docker Setup

```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

---

## Environment Configuration

### Required Variables

```bash
# Application
APP_HOST=0.0.0.0
APP_PORT=2727
APP_DEBUG=false
LOG_LEVEL=INFO

# Database
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB_NAME=BO27DB

# External APIs
RUNWARE_API_KEY=your_runware_key
OPENROUTER_API_KEY=your_openrouter_key

# AWS (for deployment)
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
AWS_REGION=us-east-1
S3_BUCKET_NAME=your-bucket-name
```

### Optional Variables

```bash
# EC2 Deployment
EC2_INSTANCE_ID=i-xxx
EC2_SSH_KEY_PATH=/path/to/key.pem
EC2_DEPLOY_USER=ubuntu
EC2_DEPLOY_PATH=/var/www/content

# Scheduler
SCHEDULER_TIMEZONE=UTC
SCHEDULER_MAX_INSTANCES=3
REDIS_URL=redis://localhost:6379

# Runware
RUNWARE_API_BASE=https://api.runware.ai/v1
RUNWARE_DEFAULT_IMAGE_MODEL=runware/sdxl

# OpenRouter
OPENROUTER_API_BASE=https://openrouter.ai/api/v1
OPENROUTER_DEFAULT_MODEL=anthropic/claude-3-haiku
```

---

## Production Deployment

### AWS EC2

1. **Launch Instance**
   - Amazon Linux 2 or Ubuntu 22.04
   - t3.medium or larger
   - Open ports: 22 (SSH), 2727 (API)

2. **Install Dependencies**
   ```bash
   # Update system
   sudo yum update -y  # or apt update

   # Install Python 3.11
   sudo yum install python3.11 python3.11-pip

   # Install MongoDB
   # Follow MongoDB installation guide

   # Install Redis
   sudo yum install redis
   sudo systemctl start redis
   ```

3. **Deploy Application**
   ```bash
   # Clone code
   git clone <repo> /opt/bo27
   cd /opt/bo27

   # Create venv
   python3.11 -m venv venv
   source venv/bin/activate
   pip install -e .

   # Configure
   cp .env.example .env
   # Edit .env
   ```

4. **Configure Systemd**
   ```ini
   # /etc/systemd/system/bo27.service
   [Unit]
   Description=BO27 Content Pipeline
   After=network.target mongodb.service redis.service

   [Service]
   User=bo27
   Group=bo27
   WorkingDirectory=/opt/bo27
   Environment="PATH=/opt/bo27/venv/bin"
   ExecStart=/opt/bo27/venv/bin/python main.py
   Restart=always
   RestartSec=10

   [Install]
   WantedBy=multi-user.target
   ```

5. **Start Service**
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable bo27
   sudo systemctl start bo27
   ```

### AWS ECS

1. **Build Docker Image**
   ```bash
   docker build -t bo27:latest .
   docker tag bo27:latest <account>.dkr.ecr.<region>.amazonaws.com/bo27:latest
   docker push <account>.dkr.ecr.<region>.amazonaws.com/bo27:latest
   ```

2. **Create Task Definition**
   ```json
   {
     "family": "bo27",
     "containerDefinitions": [{
       "name": "bo27",
       "image": "<account>.dkr.ecr.<region>.amazonaws.com/bo27:latest",
       "portMappings": [{
         "containerPort": 2727,
         "hostPort": 2727
       }],
       "environment": [
         {"name": "MONGODB_URI", "value": "mongodb://..."},
         {"name": "RUNWARE_API_KEY", "value": "..."}
       ],
       "logConfiguration": {
         "logDriver": "awslogs",
         "options": {
           "awslogs-group": "/ecs/bo27",
           "awslogs-region": "us-east-1"
         }
       }
     }],
     "cpu": "512",
     "memory": "1024"
   }
   ```

3. **Create Service**
   - Use Application Load Balancer
   - Configure auto-scaling
   - Set health check: `/health`

---

## Database Setup

### MongoDB Atlas

1. Create cluster
2. Configure network access
3. Create database user
4. Get connection string

```bash
MONGODB_URI=mongodb+srv://user:pass@cluster.mongodb.net/BO27DB?retryWrites=true
```

### Self-Hosted MongoDB

```bash
# Install MongoDB
sudo apt install mongodb-org

# Configure replica set (recommended)
mongod --replSet rs0

# Initialize
mongosh
rs.initiate()
```

---

## Load Balancer

### NGINX

```nginx
upstream bo27 {
    server 127.0.0.1:2727;
}

server {
    listen 80;
    server_name api.example.com;

    location / {
        proxy_pass http://bo27;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_cache_bypass $http_upgrade;
    }
}
```

### AWS ALB

- Target group: port 2727
- Health check path: `/health`
- Health check interval: 30s
- Unhealthy threshold: 2

---

## SSL/TLS

### Let's Encrypt

```bash
# Install certbot
sudo apt install certbot python3-certbot-nginx

# Get certificate
sudo certbot --nginx -d api.example.com

# Auto-renewal
sudo systemctl enable certbot.timer
```

---

## Scaling

### Horizontal Scaling

1. **Stateless Design**
   - Application is stateless
   - State stored in MongoDB/Redis

2. **Multiple Instances**
   - Run multiple containers
   - Use load balancer

3. **Redis Cluster**
   - For scheduler job store
   - Prevents duplicate executions

### Vertical Scaling

| Load | Recommended |
|------|-------------|
| Light | t3.small (1 CPU, 2GB) |
| Medium | t3.medium (2 CPU, 4GB) |
| Heavy | t3.large (2 CPU, 8GB) |
| Burst | t3.xlarge (4 CPU, 16GB) |

---

## Backup Strategy

### MongoDB

```bash
# Daily backup
0 0 * * * mongodump --uri="$MONGODB_URI" --out=/backup/mongo/$(date +\%Y\%m\%d)

# Upload to S3
aws s3 sync /backup/mongo/ s3://backup-bucket/mongo/
```

### Configuration

```bash
# Backup .env
aws s3 cp /opt/bo27/.env s3://backup-bucket/config/bo27.env
```

---

## Health Checks

### Endpoint

```bash
curl http://localhost:2727/health
```

### Response

```json
{
  "status": "healthy",
  "version": "1.0.0"
}
```

### Docker Health Check

```dockerfile
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:2727/health || exit 1
```

---

## Rollback

### Application Rollback

```bash
# Tag current version before deploy
git tag pre-deploy-$(date +%Y%m%d)

# Rollback to previous version
git checkout <previous-tag>
sudo systemctl restart bo27
```

### Docker Rollback

```bash
# Keep previous image tagged
docker tag bo27:latest bo27:previous

# Rollback
docker tag bo27:previous bo27:latest
docker-compose up -d
```
