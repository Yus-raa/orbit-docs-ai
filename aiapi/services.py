"""Business logic. No FastAPI imports except UploadFile typing: services raise AppError, not HTTP errors."""
import pathlib
import time
import uuid
from sqlalchemy.exc import IntegrityError
from concurrent.futures import ThreadPoolExecutor

from .config import Settings
from .errors import AppError
from .providers import Provider
from .repo import Repo
from .retrieval import Passage, load_passages, search

_pool = ThreadPoolExecutor(max_workers=4)  # lets us put a time limit on provider calls


def find_passages(settings: Settings, question: str, top_k: int) -> list[Passage]:
    """Search the built-in documents and the uploaded ones."""
    return search(question, load_passages(settings.docs_dir, settings.upload_dir), top_k)


def call_provider(settings: Settings, provider: Provider, question: str, passages: list[Passage]) -> str:
    """Call the model with a timeout and a few retries. Failures become clean AppErrors."""
    for attempt in range(1, settings.provider_retries + 1):
        future = _pool.submit(provider.complete, question, passages)  # run the call in a worker thread
        # A timeout gets another try, but a provider crash is not something to retry.
        try:
            return future.result(timeout=settings.provider_timeout_seconds)
        except TimeoutError:
            future.cancel()
            if attempt < settings.provider_retries:
                time.sleep(0.1 * attempt)
        except Exception:
            raise AppError("PROVIDER_ERROR", "The model provider failed", 502)
    raise AppError("PROVIDER_TIMEOUT", "The model took too long", 504)  # all attempts timed out


def answer_question(settings: Settings, repo: Repo, provider: Provider, caller: str, text: str, top_k: int):
    """Search, ask the model, save the result."""
    passages = find_passages(settings, text, top_k)  # retrieval
    answer = call_provider(settings, provider, text, passages)  # model call (may raise AppError)
    sources = sorted({p.source for p in passages})  # unique file names
    return repo.add_question(caller, text, answer, sources, provider.name)  # persist


def save_upload(settings: Settings, repo: Repo, caller: str, filename: str, data: bytes):
    """Validate and store an uploaded file. `data` is already limited in size by the router."""
    # Validate before writing anything to disk.
    ext = pathlib.Path(filename).suffix.lower()
    if ext not in settings.allowed_extensions:
        raise AppError("BAD_FILE_TYPE", "Only .md and .txt files are allowed", 415)
    if len(data) > settings.max_upload_bytes:
        raise AppError("FILE_TOO_LARGE", "File is too large", 413)
    if not data.strip():
        raise AppError("EMPTY_FILE", "File is empty", 422)
    try:
        data.decode("utf-8")  # must be readable text
    except UnicodeDecodeError:
        raise AppError("NOT_TEXT", "File must be UTF-8 text", 422)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)  # make sure the folder exists
    stored = f"{uuid.uuid4().hex}{ext}"  # our own random name: never trust the client's file name
    (settings.upload_dir / stored).write_bytes(data)  # save inside the upload folder only
    return repo.add_document(caller, pathlib.Path(filename.replace("\\", "/")).name[:100], stored, len(data))  # record it


def create_report_job(repo: Repo, caller: str, topic: str, key):
    """Create a job. Returns (job, created). With an Idempotency-Key a repeat returns the old job."""
    # Repeated submissions with the same key reuse the original job.
    if key:
        if len(key) > 128 or not key.strip():
            raise AppError("BAD_IDEMPOTENCY_KEY", "Idempotency-Key must be 1 to 128 characters", 422)
        # Scope keys to the caller so another account cannot reuse or discover a job.
        scoped_key = f"{caller}:{key}"
        existing = repo.find_job_by_key(scoped_key)
        if existing is not None:
            if existing.topic != topic:
                raise AppError("IDEMPOTENCY_CONFLICT", "This key was already used for a different report", 409)
            return existing, False
    else:
        scoped_key = None
    try:
        job = repo.add_job("report", topic, caller, scoped_key)
        return job, True
    except IntegrityError:
        # If two identical requests arrive together, the database unique key picks one winner.
        repo.s.rollback()
        existing = repo.find_job_by_key(scoped_key) if scoped_key else None
        if existing is not None:
            if existing.topic != topic:
                raise AppError("IDEMPOTENCY_CONFLICT", "This key was already used for a different report", 409)
            return existing, False
        raise


def run_report(engine, settings: Settings, provider: Provider, job_id: int) -> None:
    """The background work. It opens its own database session because the request is already over."""
    from sqlalchemy.orm import sessionmaker

    with sessionmaker(bind=engine, expire_on_commit=False)() as session:
        repo = Repo(session)
        job = repo.get_job(job_id)
        if not job:
            return
        repo.set_job(job_id, "running")  # queued -> running
        try:
            time.sleep(settings.report_delay_seconds)  # simulated long work
            passages = find_passages(settings, job.topic, 5)  # gather evidence
            summary = call_provider(settings, provider, f"Summarise: {job.topic}", passages)  # model call
            repo.set_job(job_id, "complete", result=summary)  # running -> complete
        except AppError as error:
            repo.set_job(job_id, "failed", error=error.message)  # safe message only
        except Exception:
            repo.set_job(job_id, "failed", error="Unexpected error")  # never leak internals
