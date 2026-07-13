"""Local HTTP entrypoint for the STU dashboard."""

from __future__ import annotations

import argparse
import json
import threading
import webbrowser
from datetime import datetime, timezone
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlencode, urlparse

from app.adapters.local_uploads import (
    list_recent_uploads,
    store_exam_paper_upload_bytes,
    store_textbook_upload_bytes,
    store_wrong_photo_upload_bytes,
)
from app.adapters.textbook_splitter import (
    get_manifest,
    revalidate_textbook_manifest,
    resolve_lesson_pdf,
    split_textbook_pdf,
)
from app.adapters.pdf_page_renderer import render_pdf_page
from app.config import load_config, save_local_llm_settings, save_local_openai_api_key
from app.errors import ProviderError, ValidationError
from app.repositories.learning_repository import LearningRepository
from app.services.task_service import recover_background_jobs, submit_exam_job, submit_wrong_photo_job
from app.services.exam_service import compute_textbook_weights, detect_exam_metadata
from app.services.textbook_service import (
    resolve_textbook_manifest_metadata,
    resolve_textbook_manifest_structure,
    sync_textbook_manifests,
)
from app.services.tutor_service import answer_tutor_turn
from app.services.reading_service import (
    record_browser_reading_attempt,
    record_precise_reading_attempt,
)
from app.services.llm_provider import check_provider_connection
from app.services.prompt_settings import save_subject_prompt
from app.ui.home_page import render_page

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_JSON_BYTES = 40 * 1024
MAX_SETTINGS_BYTES = 16 * 1024
MAX_PROMPT_SETTINGS_BYTES = 40 * 1024
MAX_READING_AUDIO_BYTES = 8 * 1024 * 1024


class StuRequestHandler(BaseHTTPRequestHandler):
    server_version = "STULocalHTTP/0.1"

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        route = parsed.path
        query = parse_qs(parsed.query)

        if route in {"/", "/index.html"}:
            self._redirect("/dashboard")
            return
        if route == "/preview":
            preview_query: dict[str, list[str]] = {}
            for name in ("book", "lesson", "session"):
                values = query.get(name)
                if values:
                    preview_query[name] = values
            preview_query["stage"] = ["preview_guide"]
            self._redirect("/classroom?" + urlencode(preview_query, doseq=True))
            return
        if route in {
            "/dashboard",
            "/learning",
            "/textbooks",
            "/courses",
            "/exam-analysis",
            "/exam-papers",
            "/exam-paper",
            "/exam-weights",
            "/classroom",
            "/assessment",
            "/wrong-book",
            "/mistakes",
            "/mistake",
            "/review",
            "/reports",
            "/settings",
        }:
            self._send_html(render_page(route, query))
            return
        if route.startswith("/lesson-pdf/"):
            self._send_lesson_pdf(route)
            return
        if route.startswith("/lesson-page/"):
            self._send_lesson_page(route)
            return
        if route == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if route == "/api/status":
            config = load_config()
            self._send_json(
                {
                    "app": "stu",
                    "status": "online",
                    "db_path": config.db_path,
                    "llm_provider": config.llm_provider,
                    "llm_model": config.llm_model,
                    "openai_api_key_configured": config.openai_api_key_configured,
                    "google_ai_api_key_configured": config.google_ai_api_key_configured,
                    "tts_provider": config.tts_provider,
                }
            )
            return
        if route.startswith("/api/jobs/"):
            job_id = unquote(route.removeprefix("/api/jobs/")).strip("/")
            job = LearningRepository(load_config().db_path).get_job(job_id)
            if job is None:
                self.send_error(404, "Job not found")
                return
            self._send_json({"job": job})
            return
        if route == "/api/uploads/recent":
            self._send_json({"uploads": list_recent_uploads()})
            return
        self.send_error(404, "Not found")

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        route = parsed.path
        if route == "/api/upload/textbook":
            self._handle_upload("file", "textbook")
            return
        if route == "/api/upload/exam-paper":
            self._handle_upload("file", "exam_paper")
            return
        if route == "/api/upload/wrong-photo":
            self._handle_upload("file", "wrong_photo")
            return
        if route.startswith("/api/textbooks/") and route.endswith("/revalidate"):
            textbook_id = unquote(
                route.removeprefix("/api/textbooks/").removesuffix("/revalidate").strip("/")
            )
            self._handle_textbook_revalidation(textbook_id)
            return
        if route.startswith("/api/exam-papers/") and route.endswith("/retry"):
            exam_paper_id = unquote(route.removeprefix("/api/exam-papers/").removesuffix("/retry").strip("/"))
            self._handle_exam_retry(exam_paper_id)
            return
        if route.startswith("/api/exam-papers/") and route.endswith("/metadata"):
            exam_paper_id = unquote(
                route.removeprefix("/api/exam-papers/").removesuffix("/metadata").strip("/")
            )
            self._handle_exam_metadata_update(exam_paper_id)
            return
        if route.startswith("/api/reviews/") and route.endswith("/answer"):
            mistake_id = unquote(route.removeprefix("/api/reviews/").removesuffix("/answer").strip("/"))
            self._handle_review_answer(mistake_id)
            return
        if route == "/api/tutor/respond":
            self._handle_tutor_turn()
            return
        if route == "/api/reading/attempt":
            self._handle_reading_attempt()
            return
        if route == "/api/settings/openai-key":
            self._handle_openai_key_setting()
            return
        if route == "/api/settings/provider":
            self._handle_provider_settings()
            return
        if route == "/api/settings/check-connection":
            self._handle_provider_connection_check()
            return
        if route == "/api/settings/subject-prompt":
            self._handle_subject_prompt_setting()
            return
        self.send_error(404, "Not found")

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_html(self, body: str) -> None:
        payload = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, body: dict[str, object], status_code: int = 200) -> None:
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _handle_upload(self, field_name: str, upload_type: str) -> None:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            self.send_error(400, "Empty upload")
            return
        if content_length > MAX_UPLOAD_BYTES:
            self.send_error(413, "Upload too large")
            return

        form = self._parse_multipart(content_length)
        if field_name not in form:
            self.send_error(400, "Missing file field")
            return

        filename, content = form[field_name]
        note = form.get("note", ("", b""))[1].decode("utf-8", errors="ignore")
        field = lambda name, default="": form.get(name, ("", default.encode("utf-8")))[1].decode("utf-8", errors="ignore").strip()
        config = load_config()
        repository = LearningRepository(config.db_path)

        try:
            if upload_type == "textbook":
                record = store_textbook_upload_bytes(filename, content, note=note)
                manifest = split_textbook_pdf(record)
                manifest = resolve_textbook_manifest_metadata(manifest, config)
                manifest = resolve_textbook_manifest_structure(manifest, config)
                sync_textbook_manifests(repository, [manifest])
                self._redirect("/courses")
            elif upload_type == "exam_paper":
                textbook_id = field("textbook_id")
                textbook = repository.get_textbook(textbook_id)
                if textbook is None:
                    raise ValidationError("Please select an imported textbook")
                record = store_exam_paper_upload_bytes(filename, content, note=note)
                metadata = detect_exam_metadata(
                    record.original_filename,
                    [],
                    current_year=datetime.now(timezone.utc).year,
                )
                exam_paper_id = repository.create_exam_paper(
                    exam_paper_id=record.upload_id,
                    textbook_id=textbook_id,
                    exam_name=metadata.exam_name,
                    subject=str(textbook["subject"]),
                    exam_year=metadata.exam_year,
                    region="",
                    source_path=record.stored_path,
                    name_status=metadata.name_status,
                    name_evidence=metadata.name_evidence,
                    year_status=metadata.year_status,
                    year_evidence=metadata.year_evidence,
                )
                job_id = submit_exam_job(exam_paper_id, config)
                self._redirect(f"/exam-paper?id={quote(exam_paper_id)}&job={quote(job_id)}")
            else:
                subject = field("subject")
                occurred_at = field("occurred_at")
                if subject not in {
                    "math", "chinese", "english", "history", "geography", "politics",
                    "physics", "chemistry", "biology", "other",
                }:
                    raise ValidationError("A valid subject is required")
                if not occurred_at:
                    occurred_at = datetime.now(timezone.utc).date().isoformat()
                record = store_wrong_photo_upload_bytes(filename, content, note=note)
                textbook_id = field("textbook_id") or None
                if textbook_id and repository.get_textbook(textbook_id) is None:
                    raise ValidationError("Selected textbook was not found")
                repository.upsert_wrong_photo_source(
                    upload_id=record.upload_id,
                    subject=subject,
                    occurred_at=occurred_at,
                    source_path=record.stored_path,
                    textbook_id=textbook_id,
                )
                submit_wrong_photo_job(record.upload_id, config)
                self._redirect("/mistakes")
        except ValidationError as exc:
            self.send_error(400, str(exc))
        except json.JSONDecodeError:
            self.send_error(400, "Invalid JSON")

    def _handle_exam_retry(self, exam_paper_id: str) -> None:
        config = load_config()
        repository = LearningRepository(config.db_path)
        if repository.get_exam_paper(exam_paper_id) is None:
            self.send_error(404, "Exam paper not found")
            return
        job_id = submit_exam_job(exam_paper_id, config, force=True)
        self._redirect(f"/exam-paper?id={quote(exam_paper_id)}&job={quote(job_id)}")

    def _handle_textbook_revalidation(self, textbook_id: str) -> None:
        if not self._request_is_same_origin():
            self.send_error(403, "Textbook validation requests must come from this local application")
            return
        manifest = get_manifest(textbook_id)
        if manifest is None:
            self.send_error(404, "Textbook manifest not found")
            return
        validated = revalidate_textbook_manifest(manifest)
        repository = LearningRepository(load_config().db_path)
        sync_textbook_manifests(repository, [validated])
        self._redirect(f"/courses?book={quote(textbook_id)}&validated={quote(validated.status)}")

    def _handle_exam_metadata_update(self, exam_paper_id: str) -> None:
        if not self._request_is_same_origin():
            self.send_error(403, "Exam metadata requests must come from this local application")
            return
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0 or content_length > MAX_SETTINGS_BYTES:
            self.send_error(400 if content_length <= 0 else 413, "Invalid exam metadata request")
            return
        form = self._parse_multipart(content_length)
        exam_name = form.get("exam_name", ("", b""))[1].decode("utf-8", errors="ignore").strip()
        year_text = form.get("exam_year", ("", b""))[1].decode("utf-8", errors="ignore").strip()
        if not exam_name or len(exam_name) > 240:
            self.send_error(400, "Exam name is required")
            return
        exam_year: int | None = None
        if year_text:
            try:
                exam_year = int(year_text)
            except ValueError:
                self.send_error(400, "Exam year must be a four-digit year")
                return
            if exam_year < 1980 or exam_year > datetime.now(timezone.utc).year:
                self.send_error(400, "Exam year is outside the supported range")
                return
        repository = LearningRepository(load_config().db_path)
        before = repository.get_exam_paper(exam_paper_id)
        if before is None:
            self.send_error(404, "Exam paper not found")
            return
        repository.update_exam_metadata(
            exam_paper_id,
            exam_name=exam_name,
            exam_year=exam_year,
            name_status="manual_confirmed",
            name_evidence="local_user_edit",
            year_status="manual_confirmed" if exam_year is not None else "unknown",
            year_evidence="local_user_edit" if exam_year is not None else "",
        )
        if exam_year is not None and before.get("exam_year") != exam_year:
            compute_textbook_weights(str(before["textbook_id"]), repository)
        self._redirect(f"/exam-paper?id={quote(exam_paper_id)}&saved=metadata")

    def _handle_review_answer(self, mistake_id: str) -> None:
        content_length = int(self.headers.get("Content-Length", "0"))
        form = self._parse_multipart(content_length)
        answer = form.get("answer", ("", b""))[1].decode("utf-8", errors="ignore").strip()
        result = form.get("result", ("", b""))[1].decode("utf-8", errors="ignore").strip()
        if not answer or result not in {"correct", "incorrect"}:
            self.send_error(400, "Answer and review result are required")
            return
        try:
            LearningRepository(load_config().db_path).record_review(mistake_id, answer, result == "correct")
        except ValueError:
            self.send_error(404, "Mistake not found")
            return
        self._redirect("/review")

    def _handle_openai_key_setting(self) -> None:
        if not self._request_is_same_origin():
            self.send_error(403, "Settings requests must come from this local application")
            return

        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            self.send_error(400, "OpenAI API key is required")
            return
        if content_length > MAX_SETTINGS_BYTES:
            self.send_error(413, "Settings request is too large")
            return

        form = self._parse_multipart(content_length)
        api_key = form.get("openai_api_key", ("", b""))[1].decode("utf-8", errors="ignore")
        try:
            save_local_openai_api_key(api_key)
        except ValueError as exc:
            self.send_error(400, str(exc))
            return
        self._redirect("/settings?saved=openai")

    def _handle_provider_settings(self) -> None:
        if not self._request_is_same_origin():
            self.send_error(403, "Settings requests must come from this local application")
            return
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            self.send_error(400, "Provider settings are required")
            return
        if content_length > MAX_SETTINGS_BYTES:
            self.send_error(413, "Settings request is too large")
            return

        form = self._parse_multipart(content_length)
        field = lambda name: form.get(name, ("", b""))[1].decode("utf-8", errors="ignore").strip()
        provider = field("provider")
        model = field("model")
        openai_key = field("openai_api_key") or None
        google_key = field("google_ai_api_key") or None
        try:
            save_local_llm_settings(
                provider=provider,
                model=model,
                openai_api_key=openai_key,
                google_ai_api_key=google_key,
            )
        except ValueError as exc:
            self.send_error(400, str(exc))
            return
        self._redirect("/settings?saved=provider")

    def _handle_provider_connection_check(self) -> None:
        if not self._request_is_same_origin():
            self.send_error(403, "Settings requests must come from this local application")
            return
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length > MAX_SETTINGS_BYTES:
            self.send_error(413, "Settings request is too large")
            return
        result = check_provider_connection(load_config())
        self._redirect(f"/settings?connection={quote(result.code)}")

    def _handle_subject_prompt_setting(self) -> None:
        if not self._request_is_same_origin():
            self.send_error(403, "Settings requests must come from this local application")
            return
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            self.send_error(400, "Subject prompt settings are required")
            return
        if content_length > MAX_PROMPT_SETTINGS_BYTES:
            self.send_error(413, "Subject prompt request is too large")
            return

        form = self._parse_multipart(content_length)
        subject = form.get("subject", ("", b""))[1].decode("utf-8", errors="ignore").strip()
        prompt_text = form.get("subject_prompt", ("", b""))[1].decode("utf-8", errors="ignore")
        try:
            save_subject_prompt(subject, prompt_text)
        except ValueError as exc:
            self.send_error(400, str(exc))
            return
        self._redirect(f"/settings?subject={quote(subject)}&saved=prompt")

    def _request_is_same_origin(self) -> bool:
        host = self.headers.get("Host", "").strip()
        if not host:
            return False
        source = self.headers.get("Origin", "").strip() or self.headers.get("Referer", "").strip()
        if not source:
            return False
        parsed = urlparse(source)
        return parsed.scheme in {"http", "https"} and parsed.netloc == host

    def _parse_multipart(self, content_length: int) -> dict[str, tuple[str, bytes]]:
        return {
            name: (filename, payload)
            for name, (filename, payload, _content_type) in self._parse_multipart_details(content_length).items()
        }

    def _parse_multipart_details(self, content_length: int) -> dict[str, tuple[str, bytes, str]]:
        content_type = self.headers.get("Content-Type", "")
        body = self.rfile.read(content_length)
        raw_message = f"Content-Type: {content_type}\r\n\r\n".encode("utf-8") + body
        message = BytesParser(policy=default).parsebytes(raw_message)
        fields: dict[str, tuple[str, bytes, str]] = {}
        if not message.is_multipart():
            return fields

        for part in message.iter_parts():
            params = dict(part.get_params(header="content-disposition") or [])
            field_name = params.get("name")
            if not field_name:
                continue
            filename = params.get("filename", "")
            payload = part.get_payload(decode=True) or b""
            fields[field_name] = (filename, payload, part.get_content_type())
        return fields

    def _handle_tutor_turn(self) -> None:
        try:
            payload = self._read_json_body()
            response = answer_tutor_turn(payload, load_config())
            self._send_json(
                {
                    "reply": response.reply,
                    "provider": response.provider,
                    "model": response.model,
                    "status": response.status,
                    "prompt_version": response.prompt_version,
                    "fallback_used": response.fallback_used,
                    "page_number": response.page_number,
                    "answer_status": response.answer_status,
                    "stage_complete": response.stage_complete,
                    "next_stage_kind": response.next_stage_kind,
                    "lesson_complete": response.lesson_complete,
                    "mistake_recorded": response.mistake_recorded,
                    "session_id": response.session_id,
                    "turn_id": response.turn_id,
                    "conversation_available": response.conversation_available,
                    "stage_access": response.stage_access,
                    "preview_evidence": list(response.preview_evidence),
                    "reading_task": response.reading_task,
                    "metadata_status": response.metadata_status,
                }
            )
        except ValidationError as exc:
            self.send_error(400, str(exc))

    def _handle_reading_attempt(self) -> None:
        if not self._request_is_same_origin():
            self.send_error(403, "Reading requests must come from this local application")
            return
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            self.send_error(400, "Reading attempt is empty")
            return
        repository = LearningRepository(load_config().db_path)
        content_type = self.headers.get("Content-Type", "")
        try:
            if content_type.startswith("application/json"):
                payload = self._read_json_body()
                task_id = str(payload.get("reading_task_id") or "").strip()
                transcript = str(payload.get("transcript") or "").strip()
                raw_confidence = payload.get("transcript_confidence")
                try:
                    confidence = None if raw_confidence is None else max(0.0, min(float(raw_confidence), 1.0))
                except (TypeError, ValueError) as exc:
                    raise ValidationError("Reading confidence is invalid") from exc
                result = record_browser_reading_attempt(
                    repository,
                    reading_task_id=task_id,
                    transcript=transcript,
                    transcript_confidence=confidence,
                )
            else:
                if content_length > MAX_READING_AUDIO_BYTES:
                    self.send_error(413, "Reading audio is too large")
                    return
                form = self._parse_multipart_details(content_length)
                task_id = form.get("reading_task_id", ("", b"", "text/plain"))[1].decode(
                    "utf-8", errors="ignore"
                ).strip()
                filename, audio_bytes, mime_type = form.get(
                    "audio", ("", b"", "application/octet-stream")
                )
                result = record_precise_reading_attempt(
                    repository,
                    load_config(),
                    reading_task_id=task_id,
                    audio_bytes=audio_bytes,
                    filename=filename,
                    mime_type=mime_type,
                )
        except ValidationError as exc:
            self._send_json({"status": "invalid_reading_attempt", "message": str(exc)}, 400)
            return
        except ProviderError as exc:
            self._send_json(
                {
                    "status": exc.status,
                    "message": "精确识别暂不可用，请检查 API 设置或稍后重试。",
                },
                503,
            )
            return
        self._send_json({"status": "ok", "result": result})

    def _read_json_body(self) -> dict[str, object]:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            raise ValidationError("Empty JSON body")
        if content_length > MAX_JSON_BYTES:
            raise ValidationError("JSON body too large")
        body = self.rfile.read(content_length)
        parsed = json.loads(body.decode("utf-8"))
        if not isinstance(parsed, dict):
            raise ValidationError("JSON body must be an object")
        return parsed

    def _redirect(self, location: str) -> None:
        self.send_response(303)
        self.send_header("Location", location)
        self.end_headers()

    def _send_lesson_pdf(self, route: str) -> None:
        parts = route.strip("/").split("/")
        if len(parts) != 3:
            self.send_error(404, "Lesson PDF not found")
            return
        _, upload_id, lesson_id = parts
        path = resolve_lesson_pdf(unquote(upload_id), unquote(lesson_id))
        if path is None:
            self.send_error(404, "Lesson PDF not found")
            return
        payload = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _send_lesson_page(self, route: str) -> None:
        parts = route.strip("/").split("/")
        if len(parts) != 4 or not parts[3].endswith(".png"):
            self.send_error(404, "Lesson page not found")
            return
        _, upload_id, lesson_id, page_filename = parts
        try:
            page_number = int(page_filename.removesuffix(".png"))
        except ValueError:
            self.send_error(404, "Lesson page not found")
            return
        path = resolve_lesson_pdf(unquote(upload_id), unquote(lesson_id))
        if path is None:
            self.send_error(404, "Lesson page not found")
            return
        try:
            rendered = render_pdf_page(path, page_number)
        except ValidationError:
            self.send_error(404, "Lesson page not found")
            return
        self.send_response(200)
        self.send_header("Content-Type", "image/png")
        self.send_header("Content-Length", str(len(rendered.content)))
        self.send_header("Cache-Control", "private, max-age=3600")
        self.end_headers()
        self.wfile.write(rendered.content)


def run_server(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True, once: bool = False) -> None:
    recover_background_jobs(load_config())
    server = ThreadingHTTPServer((host, port), StuRequestHandler)
    url = f"http://{host}:{port}"
    print(f"STU dashboard: {url}")

    if once:
        server.server_close()
        return

    if open_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping STU dashboard.")
    finally:
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local STU dashboard.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    run_server(host=args.host, port=args.port, open_browser=not args.no_browser, once=args.once)


if __name__ == "__main__":
    main()
