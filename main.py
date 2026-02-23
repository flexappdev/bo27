"""
BO27 - Automated Daily Content Pipeline
Main FastAPI Application
"""
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, HTMLResponse

from config.settings import settings
from core.database import get_database
from core.logging import setup_logging, get_logger
from models.requests import (
    GenerateContentRequest,
    ScheduleRequest,
    DeploymentRequest,
    KeywordInput,
)
from models.responses import (
    ContentResponse,
    JobResponse,
    ScheduleResponse,
    DeploymentResponse,
    PipelineStatusResponse,
)
from services.content_generator import ContentGeneratorService
from services.scheduler import SchedulerService
from services.deployment import DeploymentService

# Initialize logging
setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager

    BO27 was originally designed as API + DB + scheduler.
    For quick UI prototyping / demos we degrade gracefully if DB isn't available.
    """

    logger.info("Starting BO27", version=settings.app_version)

    db = None
    scheduler = None

    # Connect to database (best-effort)
    try:
        db = await get_database()
        if getattr(db, "is_connected", False):
            logger.info("Database connected")
        else:
            logger.warning("Database not connected (continuing in degraded mode)")
    except Exception as e:
        logger.warning("Database connection failed (continuing in degraded mode)", error=str(e))
        db = None

    # Start scheduler only if DB is available
    if db and getattr(db, "is_connected", False):
        try:
            scheduler = SchedulerService(db)
            await scheduler.start()
            app.state.scheduler = scheduler
            logger.info("Scheduler started")
        except Exception as e:
            logger.warning("Scheduler failed to start (continuing)", error=str(e))
            scheduler = None

    yield

    # Shutdown
    if scheduler:
        try:
            await scheduler.stop()
        except Exception:
            pass
    if db:
        try:
            await db.disconnect()
        except Exception:
            pass
    logger.info("BO27 shutdown complete")


app = FastAPI(
    title="BO27",
    description="Automated Daily Content Pipeline - Modular AI Content Generation System",
    version=settings.app_version,
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Health check
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    from datetime import datetime

    try:
        db = await get_database()
        db_status = "connected" if getattr(db, "is_connected", False) else "disconnected"
    except Exception:
        db_status = "disconnected"

    return {
        "status": "healthy",
        "version": settings.app_version,
        "database": db_status,
        "timestamp": datetime.utcnow().isoformat(),
    }


# ============================================================================
# UI (DASHBOARD OF DASHBOARDS) — quick prototype
# ============================================================================

@app.get("/ui", response_class=HTMLResponse, include_in_schema=False)
async def ui_dashboard():
    """Minimal UI prototype: dark mode, sticky header/footer, left nav, right details."""

    html = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>BO27 — Dashboard of Dashboards</title>
  <style>
    :root{ --bg:#0b1020; --panel:#0f172a; --text:#e5e7eb; --muted:#9ca3af; --line:#243042; --accent:#7c3aed; --good:#22c55e; --radius:14px; }
    *{box-sizing:border-box}
    body{margin:0;font-family:ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,Helvetica,Arial; background:radial-gradient(1200px 700px at 20% 0%, rgba(124,58,237,.18), transparent 60%), var(--bg); color:var(--text)}
    header, footer{position:sticky; left:0; right:0; z-index:10; background:rgba(15,23,42,.90); backdrop-filter: blur(10px); border-bottom:1px solid var(--line)}
    header{top:0} footer{bottom:0; border-top:1px solid var(--line); border-bottom:none}
    .bar{display:flex; align-items:center; justify-content:space-between; padding:12px 16px; gap:12px}
    .brand{display:flex; align-items:center; gap:10px; font-weight:800; letter-spacing:.02em}
    .dot{width:10px;height:10px;border-radius:50%; background:var(--good); box-shadow:0 0 18px rgba(34,197,94,.35)}
    .pill{display:inline-flex; align-items:center; gap:8px; padding:8px 10px; border:1px solid var(--line); border-radius:999px; background:rgba(17,24,39,.55); color:var(--muted); font-size:12px}
    .layout{display:grid; grid-template-columns: 280px 1fr; min-height: calc(100vh - 104px)}
    nav{border-right:1px solid var(--line); padding:14px; background:linear-gradient(180deg, rgba(17,28,54,.55), transparent)}
    main{padding:14px}
    .card{background:rgba(15,23,42,.72); border:1px solid var(--line); border-radius:var(--radius); padding:14px; box-shadow: 0 10px 30px rgba(0,0,0,.22)}
    .navitem{display:flex; justify-content:space-between; align-items:center; width:100%; padding:10px 10px; margin-top:8px; border-radius:12px; color:var(--text); text-decoration:none; border:1px solid transparent}
    .navitem:hover{background:rgba(124,58,237,.10); border-color:rgba(124,58,237,.40)}
    .navitem.active{background:rgba(124,58,237,.14); border-color:rgba(124,58,237,.55)}
    .badge{font-size:12px; padding:2px 8px; border-radius:999px; border:1px solid var(--line); color:var(--muted)}
    .grid{display:grid; grid-template-columns: 1.2fr .8fr; gap:14px}
    .h2{font-size:13px; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); margin:0 0 10px}
    .kpis{display:grid; grid-template-columns: repeat(3, 1fr); gap:10px}
    .kpi{padding:12px; border-radius:12px; border:1px solid var(--line); background:rgba(17,24,39,.55)}
    .kpi b{display:block; font-size:18px; margin-top:4px}
    .tabs{display:flex; gap:8px; flex-wrap:wrap}
    .tab{cursor:pointer; padding:8px 10px; border-radius:999px; border:1px solid var(--line); color:var(--muted); background:rgba(17,24,39,.55); font-size:12px}
    .tab.active{color:var(--text); border-color:rgba(124,58,237,.65); background:rgba(124,58,237,.16)}
    table{width:100%; border-collapse:separate; border-spacing:0; font-size:13px; overflow:hidden; border-radius:12px; border:1px solid var(--line)}
    thead th{background:rgba(17,24,39,.75)}
    th, td{padding:10px; border-bottom:1px solid var(--line); vertical-align:top}
    tbody tr:hover{background:rgba(124,58,237,.08)}
    tbody tr:last-child td{border-bottom:none}
    th{color:var(--muted); font-weight:700; text-align:left}
    .right{display:flex; flex-direction:column; gap:14px}
    .muted{color:var(--muted)} .small{font-size:12px}
    .cta{padding:10px 12px; border-radius:12px; border:1px solid rgba(124,58,237,.6); background:rgba(124,58,237,.12); color:var(--text)}
    @media (max-width: 900px){ .layout{grid-template-columns:1fr} nav{border-right:none; border-bottom:1px solid var(--line)} .grid{grid-template-columns:1fr} }
  </style>
</head>
<body>
  <header>
    <div class="bar">
      <div class="brand"><span class="dot"></span> BO27 <span class="muted">Dashboard of Dashboards</span></div>
      <div class="pill">Dark mode • sticky header/footer</div>
    </div>
  </header>

  <div class="layout">
    <nav>
      <div class="card" style="margin-bottom:12px">
        <div class="h2">Nav</div>
        <a id="nav-overview" class="navitem active" href="#" onclick="selectPage('overview'); return false;">Overview <span class="badge">BO27</span></a>
        <a id="nav-projects" class="navitem" href="#" onclick="selectPage('projects'); return false;">Projects <span class="badge">WS</span></a>
        <a id="nav-pipelines" class="navitem" href="#" onclick="selectPage('pipelines'); return false;">Pipelines <span class="badge">CF</span></a>
        <a id="nav-settings" class="navitem" href="#" onclick="selectPage('settings'); return false;">Settings <span class="badge">—</span></a>
      </div>
      <div class="card">
        <div class="h2">Quick actions</div>
        <div class="cta small">1) Pick a dashboard on the left<br/>2) Click a row to see details<br/>3) Add real data later via API</div>
      </div>
    </nav>

    <main>
      <div id="page-overview" class="grid">
        <div class="card">
          <div class="h2">Today</div>
          <div class="kpis">
            <div class="kpi"><span class="muted small">1G</span><b>VC26</b><div class="muted small">Ship repeatable persona + pipeline</div></div>
            <div class="kpi"><span class="muted small">Batches</span><b>Images</b><div class="muted small">mscore/mslists/mstravel</div></div>
            <div class="kpi"><span class="muted small">Status</span><b>Green</b><div class="muted small">Prototype running</div></div>
          </div>

          <div style="height:12px"></div>
          <div class="h2">Top list (views)</div>
          <div class="tabs">
            <div class="tab active" data-tab="list" onclick="setView('list')">List</div>
            <div class="tab" data-tab="kanban" onclick="setView('kanban')">Kanban</div>
            <div class="tab" data-tab="graph" onclick="setView('graph')">Graph</div>
          </div>

          <div id="view-list" style="margin-top:10px">
            <table>
              <thead><tr><th style="width:64px">#</th><th>Item</th><th style="width:90px">Score</th><th style="width:90px">Owner</th></tr></thead>
              <tbody id="list-body"></tbody>
            </table>
          </div>
          <div id="view-kanban" style="display:none; margin-top:10px" class="muted">Kanban view placeholder (next).</div>
          <div id="view-graph" style="display:none; margin-top:10px" class="muted">Graph view placeholder (next).</div>
        </div>

        <div class="right">
          <div class="card">
            <div class="h2">Details</div>
            <div id="detail" class="muted">Click a row in the list to see details here.</div>
          </div>
          <div class="card">
            <div class="h2">Notes</div>
            <div class="muted small">Next step: wire real data from workspace exports + BO25/BO26 context.</div>
          </div>
        </div>
      </div>

      <div id="page-projects" style="display:none" class="card"><div class="h2">Projects</div><div class="muted">Wire workspace project status here next (table + filters).</div></div>
      <div id="page-pipelines" style="display:none" class="card"><div class="h2">Pipelines</div><div class="muted">Wire PAD/LAD/IAD/AAD/VAD pipelines + batch status here next.</div></div>
      <div id="page-settings" style="display:none" class="card"><div class="h2">Settings</div><div class="muted">Auth / approvals / integrations go here.</div></div>
    </main>
  </div>

  <footer>
    <div class="bar">
      <div class="muted small">BO27 • /ui</div>
      <div class="pill">Next: real data + deploy link</div>
    </div>
  </footer>

  <script>
    const rows = Array.from({length: 20}).map((_,i)=>({
      n: i+1,
      item: ["Build CF PDF", "Run media batch", "PG mobile test", "Wikivoyage export", "VC26 book"][(i)%5] + " #" + (i+1),
      score: Math.round(60 + Math.random()*40),
      owner: ["Mat","Skai","CF"][i%3],
      note: "Placeholder item. Click shows details."
    }));

    function renderList(){
      const body = document.getElementById('list-body');
      body.innerHTML = rows.map(r=>
        `<tr onclick="showDetail(${r.n})" style="cursor:pointer">`+
        `<td class="muted">${r.n}</td>`+
        `<td>${r.item}</td>`+
        `<td class="muted">${r.score}</td>`+
        `<td class="muted">${r.owner}</td>`+
        `</tr>`
      ).join('');
    }

    function showDetail(n){
      const r = rows.find(x=>x.n===n);
      document.getElementById('detail').innerHTML =
        `<div><b>${r.item}</b></div>`+
        `<div class="muted small">Owner: ${r.owner} • Score: ${r.score}</div>`+
        `<div style="height:8px"></div>`+
        `<div class="muted">${r.note}</div>`+
        `<div style="height:8px"></div>`+
        `<div class="muted small">Next action: wire this to BO25/BO26 exports.</div>`;
    }

    function setView(v){
      for (const tab of document.querySelectorAll('.tab')) tab.classList.toggle('active', tab.dataset.tab===v);
      document.getElementById('view-list').style.display = (v==='list') ? 'block' : 'none';
      document.getElementById('view-kanban').style.display = (v==='kanban') ? 'block' : 'none';
      document.getElementById('view-graph').style.display = (v==='graph') ? 'block' : 'none';
    }

    function selectPage(p){
      document.getElementById('page-overview').style.display = (p==='overview') ? 'grid' : 'none';
      document.getElementById('page-projects').style.display = (p==='projects') ? 'block' : 'none';
      document.getElementById('page-pipelines').style.display = (p==='pipelines') ? 'block' : 'none';
      document.getElementById('page-settings').style.display = (p==='settings') ? 'block' : 'none';

      for (const id of ['overview','projects','pipelines','settings']){
        const el = document.getElementById('nav-'+id);
        if (el) el.classList.toggle('active', id===p);
      }
    }

    renderList();
  </script>
</body>
</html>"""


    return HTMLResponse(html)


# ============================================================================
# CONTENT GENERATION ENDPOINTS
# ============================================================================


@app.post("/api/v1/content/generate", response_model=ContentResponse)
async def generate_content(request: GenerateContentRequest):
    """Generate content (article, image, video, or audio)"""
    try:
        db = await get_database()
        service = ContentGeneratorService(db)
        content = await service.generate(request)

        return ContentResponse(
            success=True,
            content_id=content.id,
            content_type=content.content_type.value,
            status=content.status.value,
            title=content.title,
            job_id=content.job_id,
            message=f"{content.content_type.value.title()} generation started",
        )
    except Exception as e:
        logger.error("Content generation failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/content/bundle", response_model=dict)
async def generate_content_bundle(
    keywords: KeywordInput,
    generate_article: bool = True,
    generate_images: bool = True,
    image_count: int = 1,
    generate_video: bool = False,
    generate_audio: bool = False,
):
    """Generate a complete content bundle (article + images + optional video/audio)"""
    try:
        db = await get_database()
        service = ContentGeneratorService(db)
        result = await service.generate_content_bundle(
            keywords=keywords,
            generate_article=generate_article,
            generate_images=generate_images,
            image_count=image_count,
            generate_video=generate_video,
            generate_audio=generate_audio,
        )
        return {"success": True, "bundle": result}
    except Exception as e:
        logger.error("Content bundle generation failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/content/{content_id}", response_model=dict)
async def get_content(content_id: str):
    """Get content by ID"""
    db = await get_database()
    content = await db.get_content(content_id)
    if not content:
        raise HTTPException(status_code=404, detail="Content not found")
    return {"success": True, "content": content}


@app.get("/api/v1/content", response_model=dict)
async def list_content(
    content_type: str | None = None,
    status: str | None = None,
    limit: int = 100,
    skip: int = 0,
):
    """List content with optional filters"""
    db = await get_database()
    contents = await db.list_content(
        content_type=content_type,
        status=status,
        limit=limit,
        skip=skip,
    )
    return {"success": True, "count": len(contents), "content": contents}


# ============================================================================
# WEBHOOK ENDPOINTS
# ============================================================================


@app.post("/api/v1/webhooks/runware")
async def runware_webhook(request: Request):
    """Handle Runware webhook callbacks"""
    try:
        payload = await request.json()
        task_uuid = payload.get("taskUUID")
        status = payload.get("status", "success")
        task_type = payload.get("taskType", "").replace("Inference", "").lower()

        asset_url = (
            payload.get("imageURL")
            or payload.get("videoURL")
            or payload.get("audioURL")
        )

        db = await get_database()
        service = ContentGeneratorService(db)
        processed = await service.handle_webhook(
            task_uuid=task_uuid,
            task_type=task_type,
            status=status,
            asset_url=asset_url,
            error_message=payload.get("error"),
            cost=payload.get("cost"),
        )

        return {"success": processed, "task_uuid": task_uuid}
    except Exception as e:
        logger.error("Webhook processing failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# SCHEDULE ENDPOINTS
# ============================================================================


@app.post("/api/v1/schedules", response_model=ScheduleResponse)
async def create_schedule(request: ScheduleRequest):
    """Create a new content schedule"""
    try:
        scheduler: SchedulerService = app.state.scheduler
        schedule = await scheduler.create_schedule(request)

        return ScheduleResponse(
            success=True,
            schedule_id=schedule.id,
            name=schedule.name,
            enabled=schedule.enabled,
            frequency=schedule.frequency.value,
            next_run_at=schedule.next_run_at,
            message="Schedule created successfully",
        )
    except Exception as e:
        logger.error("Schedule creation failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/schedules", response_model=dict)
async def list_schedules(enabled_only: bool = False):
    """List all schedules"""
    scheduler: SchedulerService = app.state.scheduler
    schedules = await scheduler.list_schedules(enabled_only=enabled_only)
    return {
        "success": True,
        "count": len(schedules),
        "schedules": [s.model_dump() for s in schedules],
    }


@app.get("/api/v1/schedules/{schedule_id}", response_model=dict)
async def get_schedule(schedule_id: str):
    """Get schedule by ID"""
    scheduler: SchedulerService = app.state.scheduler
    schedule = await scheduler.get_schedule(schedule_id)
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return {"success": True, "schedule": schedule.model_dump()}


@app.post("/api/v1/schedules/{schedule_id}/run")
async def run_schedule_now(schedule_id: str):
    """Trigger immediate execution of a schedule"""
    try:
        scheduler: SchedulerService = app.state.scheduler
        result = await scheduler.run_now(schedule_id)
        return {"success": True, "result": result}
    except Exception as e:
        logger.error("Manual schedule run failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/schedules/{schedule_id}/pause")
async def pause_schedule(schedule_id: str):
    """Pause a schedule"""
    scheduler: SchedulerService = app.state.scheduler
    paused = await scheduler.pause_schedule(schedule_id)
    if not paused:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return {"success": True, "message": "Schedule paused"}


@app.post("/api/v1/schedules/{schedule_id}/resume")
async def resume_schedule(schedule_id: str):
    """Resume a paused schedule"""
    scheduler: SchedulerService = app.state.scheduler
    resumed = await scheduler.resume_schedule(schedule_id)
    if not resumed:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return {"success": True, "message": "Schedule resumed"}


@app.delete("/api/v1/schedules/{schedule_id}")
async def delete_schedule(schedule_id: str):
    """Delete a schedule"""
    scheduler: SchedulerService = app.state.scheduler
    deleted = await scheduler.delete_schedule(schedule_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return {"success": True, "message": "Schedule deleted"}


@app.get("/api/v1/scheduler/status", response_model=dict)
async def get_scheduler_status():
    """Get overall scheduler status"""
    scheduler: SchedulerService = app.state.scheduler
    status = await scheduler.get_scheduler_status()
    return {"success": True, "status": status}


# ============================================================================
# DEPLOYMENT ENDPOINTS
# ============================================================================


@app.post("/api/v1/deploy", response_model=DeploymentResponse)
async def deploy_content(request: DeploymentRequest):
    """Deploy content to S3/EC2"""
    try:
        db = await get_database()
        service = DeploymentService(db)
        response = await service.deploy(request)
        return response
    except Exception as e:
        logger.error("Deployment failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/deploy/status/{content_id}", response_model=dict)
async def get_deployment_status(content_id: str):
    """Get deployment status for a content item"""
    db = await get_database()
    service = DeploymentService(db)
    status = await service.get_deployment_status(content_id)
    return {"success": True, "status": status}


@app.post("/api/v1/deploy/rollback/{content_id}")
async def rollback_deployment(content_id: str, target: str = "s3"):
    """Rollback a deployment"""
    try:
        db = await get_database()
        service = DeploymentService(db)
        success = await service.rollback(content_id, target)
        return {"success": success, "message": "Rollback completed" if success else "Rollback failed"}
    except Exception as e:
        logger.error("Rollback failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# JOB TRACKING ENDPOINTS
# ============================================================================


@app.get("/api/v1/jobs/{job_id}", response_model=JobResponse)
async def get_job(job_id: str):
    """Get job status by ID"""
    db = await get_database()
    job = await db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return JobResponse(
        success=True,
        job_id=job_id,
        task_uuid=job.get("task_uuid"),
        status=job.get("status"),
        result_url=job.get("result", {}).get("output_url") if job.get("result") else None,
        error_message=job.get("result", {}).get("error_message") if job.get("result") else None,
    )


@app.get("/api/v1/jobs/task/{task_uuid}", response_model=JobResponse)
async def get_job_by_task(task_uuid: str):
    """Get job status by external task UUID"""
    db = await get_database()
    job = await db.get_job_by_task_uuid(task_uuid)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return JobResponse(
        success=True,
        job_id=str(job.get("_id")),
        task_uuid=task_uuid,
        status=job.get("status"),
        result_url=job.get("result", {}).get("output_url") if job.get("result") else None,
        error_message=job.get("result", {}).get("error_message") if job.get("result") else None,
    )


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
