# BO27 - Troubleshooting Guide

## Common Issues

### Application Won't Start

**Symptom:** Application fails to start or crashes immediately.

**Possible Causes & Solutions:**

1. **Missing Environment Variables**
   ```bash
   # Check required variables
   python -c "from config.settings import settings; print(settings)"
   ```
   - Ensure `.env` file exists
   - Check all required variables are set

2. **MongoDB Connection Failed**
   ```bash
   # Test MongoDB connection
   mongosh "mongodb://localhost:27017" --eval "db.runCommand({ping:1})"
   ```
   - Verify MongoDB is running
   - Check connection string
   - Verify network access

3. **Redis Connection Failed**
   ```bash
   # Test Redis connection
   redis-cli ping
   ```
   - Verify Redis is running
   - Check Redis URL

4. **Port Already in Use**
   ```bash
   # Find process using port 2727
   lsof -i :2727
   ```
   - Kill existing process or change port

---

### Content Generation Fails

**Symptom:** Article/image/video/audio generation returns error.

**Possible Causes & Solutions:**

1. **OpenRouter API Error (Articles)**
   ```bash
   # Test API key
   curl https://openrouter.ai/api/v1/models \
     -H "Authorization: Bearer $OPENROUTER_API_KEY"
   ```
   - Verify API key is valid
   - Check API credit balance
   - Check rate limits

2. **Runware API Error (Media)**
   ```bash
   # Check Runware status
   curl https://api.runware.ai/v1/status
   ```
   - Verify API key
   - Check account status
   - Review content policy violations

3. **Invalid Request Parameters**
   - Check request format
   - Verify content_type is valid
   - Check keyword structure

---

### Jobs Stuck in Processing

**Symptom:** Jobs remain in `queued` or `processing` status.

**Possible Causes & Solutions:**

1. **Webhook Not Received**
   ```bash
   # Check if webhook URL is accessible
   curl -X POST http://your-server/api/v1/webhooks/runware \
     -d '{"test": true}'
   ```
   - Verify server is publicly accessible
   - Check firewall rules
   - Verify webhook URL in Runware settings

2. **Job Timeout**
   ```javascript
   // Find stale jobs in MongoDB
   db.jobs.find({
     status: {$in: ["queued", "processing"]},
     started_at: {$lt: new Date(Date.now() - 30*60*1000)}
   })
   ```
   - Manually update job status
   - Retry or mark as failed

3. **Runware Processing Delay**
   - Check Runware status page
   - Wait for completion
   - Contact support if persistent

---

### Schedule Not Running

**Symptom:** Scheduled pipelines don't execute at expected times.

**Possible Causes & Solutions:**

1. **Schedule Disabled**
   ```bash
   curl http://localhost:2727/api/v1/schedules | jq '.schedules[] | {name, enabled}'
   ```
   - Re-enable schedule

2. **APScheduler Not Running**
   ```bash
   curl http://localhost:2727/api/v1/scheduler/status
   ```
   - Restart application
   - Check scheduler logs

3. **Timezone Mismatch**
   - Verify schedule timezone
   - Check server timezone
   - Use UTC for consistency

4. **Redis Job Store Issue**
   ```bash
   redis-cli keys "apscheduler*"
   ```
   - Clear stale jobs
   - Restart scheduler

---

### Deployment Fails

**Symptom:** Content deployment to S3 or EC2 fails.

**Possible Causes & Solutions:**

1. **S3 Access Denied**
   ```bash
   # Test S3 access
   aws s3 ls s3://$S3_BUCKET_NAME
   ```
   - Verify AWS credentials
   - Check IAM permissions
   - Verify bucket exists

2. **EC2 SSH Connection Failed**
   ```bash
   # Test SSH
   ssh -i $EC2_SSH_KEY_PATH $EC2_DEPLOY_USER@<instance-ip>
   ```
   - Verify key permissions (`chmod 400`)
   - Check security group rules
   - Verify instance is running

3. **Content Not Found**
   - Verify content_id exists
   - Check content has asset_url

---

### High Memory Usage

**Symptom:** Application consumes excessive memory.

**Possible Causes & Solutions:**

1. **Large Response Buffering**
   - Check for memory leaks in async handlers
   - Implement streaming for large responses

2. **MongoDB Connection Pool**
   ```python
   # Adjust pool size
   AsyncIOMotorClient(uri, maxPoolSize=10)
   ```
   - Reduce max pool size

3. **APScheduler Job Accumulation**
   - Check for missed jobs
   - Clear completed job history

---

### Slow API Responses

**Symptom:** API latency is higher than expected.

**Possible Causes & Solutions:**

1. **Database Queries**
   ```javascript
   // Check query performance
   db.content.find({keywords.primary: "test"}).explain("executionStats")
   ```
   - Add missing indexes
   - Optimize queries

2. **External API Latency**
   - Check OpenRouter/Runware status
   - Implement caching where possible

3. **Connection Pool Exhaustion**
   - Increase pool sizes
   - Check for connection leaks

---

## Diagnostic Commands

### Application Status

```bash
# Health check
curl http://localhost:2727/health

# Scheduler status
curl http://localhost:2727/api/v1/scheduler/status

# List schedules
curl http://localhost:2727/api/v1/schedules
```

### Database Status

```javascript
// MongoDB status
db.serverStatus()

// Collection stats
db.content.stats()
db.jobs.stats()
db.schedules.stats()

// Connection count
db.serverStatus().connections
```

### Redis Status

```bash
# Redis info
redis-cli info

# Check APScheduler keys
redis-cli keys "apscheduler*"

# Memory usage
redis-cli info memory
```

### Process Status

```bash
# Check process
ps aux | grep python

# Check memory
top -p $(pgrep -f "python main.py")

# Check open files
lsof -p $(pgrep -f "python main.py") | wc -l
```

---

## Log Analysis

### Find Errors

```bash
# Recent errors
journalctl -u bo27 --since "1 hour ago" | grep -i error

# Docker logs
docker-compose logs --tail=100 bo27 | grep -i error
```

### Trace Request

```bash
# Find by correlation ID
journalctl -u bo27 | grep "correlation_id=req_abc123"
```

### Job History

```javascript
// Recent failed jobs
db.jobs.find({status: "failed"}).sort({updated_at: -1}).limit(10)

// Job failure reasons
db.jobs.aggregate([
  {$match: {status: "failed"}},
  {$group: {_id: "$last_error", count: {$sum: 1}}}
])
```

---

## Recovery Procedures

### Restart Services

```bash
# Systemd
sudo systemctl restart bo27
sudo systemctl restart mongod
sudo systemctl restart redis

# Docker
docker-compose restart bo27
```

### Clear Stuck Jobs

```javascript
// Mark old processing jobs as failed
db.jobs.updateMany(
  {
    status: {$in: ["queued", "processing"]},
    started_at: {$lt: new Date(Date.now() - 60*60*1000)}
  },
  {$set: {status: "failed", last_error: "Timeout - manual cleanup"}}
)
```

### Rebuild APScheduler Jobs

```bash
# Clear Redis APScheduler data
redis-cli keys "apscheduler*" | xargs redis-cli del

# Restart application (will reload schedules from MongoDB)
sudo systemctl restart bo27
```

### Database Repair

```bash
# MongoDB repair
mongod --repair --dbpath /data/db

# Reindex collections
mongosh BO27DB --eval "db.content.reIndex()"
```

---

## Support

### Gathering Information

When reporting issues, collect:

1. Application logs (last 100 lines)
2. Health check response
3. Environment (redacted)
4. Steps to reproduce
5. Expected vs actual behavior

### Contact

- GitHub Issues: [repo]/issues
- Documentation: [repo]/docs
