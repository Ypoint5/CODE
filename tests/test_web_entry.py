from pathlib import Path

from app import web as web_module
from app.adapters import local_uploads
from app.adapters.textbook_splitter import LessonPdf, TextbookManifest
from app.core.models import Subject
from app.core.subject_detection import detect_subject_from_upload
from app.ui.home_page import PAGE_TITLES, render_home_page, render_page
from app.services.llm_provider import ProviderConnectionStatus
from app.web import StuRequestHandler


def _sidebar_markup(html: str) -> str:
    start = html.index('<aside class="app-sidebar"')
    end = html.index("</aside>", start) + len("</aside>")
    return html[start:end]


def _conversation_head_markup(html: str) -> str:
    start = html.index('<div class="conversation-head">')
    end = html.index('<div class="conversation-thread"', start)
    return html[start:end]


def _book_page_stage_markup(html: str) -> str:
    start = html.index('<div class="book-page-stage">')
    end = html.index('</div>\n      </div>', start)
    return html[start:end]


def test_home_page_has_local_upload_forms() -> None:
    html = render_home_page()

    assert "/exam-papers" in html
    assert "/review" in html
    assert "/learning" in html
    assert "试卷分析" in html
    assert "错题本" in html
    assert "教学" in html
    assert html.index("<h3>教学</h3>") < html.index("<h3>错题本</h3>") < html.index("<h3>试卷分析</h3>")


def test_navigation_contains_three_workspace_routes() -> None:
    assert list(PAGE_TITLES) == [
        "/dashboard",
        "/exam-analysis",
        "/exam-papers",
        "/exam-paper",
        "/exam-weights",
        "/learning",
        "/textbooks",
        "/courses",
        "/preview",
        "/classroom",
        "/assessment",
        "/wrong-book",
        "/mistakes",
        "/mistake",
        "/review",
        "/reports",
        "/settings",
    ]


def test_learning_pages_use_section_label_instead_of_numbered_steps() -> None:
    expected = {
        "/textbooks": ("教学", "教材上传"),
        "/courses": ("教学", "课程目录"),
        "/preview": ("教学", "预习引导"),
        "/classroom": ("教学", "预习引导"),
        "/assessment": ("教学", "课本练习"),
        "/wrong-book": ("独立模块", "拍照录入"),
        "/reports": ("教学", "掌握报告"),
    }
    for route, labels in expected.items():
        html = render_page(route)
        for label in labels:
            assert label in html
        assert "第 1 步" not in html
        assert "第 2 步" not in html
        assert "第 4 步" not in html
        assert "第 5 步" not in html


def test_exam_analysis_is_independent_upload_module() -> None:
    html = render_page("/exam-papers")

    assert "独立模块" in html
    assert "试卷库" in html
    assert "/api/upload/exam-paper" in html
    assert "第 3 步" not in html
    assert 'name="exam_name"' not in html
    assert 'name="exam_year"' not in html
    assert 'name="region"' not in html
    assert 'type="checkbox"' not in html
    assert "可能消耗 API token" in html
    assert "上传时间" in html


def test_workspace_navigation_marks_current_page() -> None:
    html = render_page("/exam-papers")
    sidebar = _sidebar_markup(html)

    assert "<a class='active' href='/exam-papers'>试卷库</a>" in sidebar
    assert 'data-navigation-scope="/exam-analysis"' in sidebar
    assert "href='/learning'" not in sidebar
    assert "href='/wrong-book'" not in sidebar


def test_wrong_book_and_exam_navigation_follow_frequency_order() -> None:
    wrong_sidebar = _sidebar_markup(render_page("/review"))
    exam_sidebar = _sidebar_markup(render_page("/exam-papers"))

    assert wrong_sidebar.index("href='/review'") < wrong_sidebar.index("href='/mistakes'") < wrong_sidebar.index("href='/wrong-book'")
    assert exam_sidebar.index("href='/exam-papers'") < exam_sidebar.index("href='/exam-analysis'") < exam_sidebar.index("href='/exam-weights'")


def test_dashboard_sidebar_orders_all_workspaces() -> None:
    sidebar = _sidebar_markup(render_page("/dashboard"))

    assert 'data-navigation-scope="dashboard"' in sidebar
    assert sidebar.index("href='/learning'") < sidebar.index("href='/review'") < sidebar.index("href='/exam-papers'")


def test_dashboard_uses_quiet_three_workspace_layout() -> None:
    html = render_page("/dashboard")

    for marker in [
        "workspace-index",
        "workspace-card primary learning",
        "workspace-side-stack",
        "workspace-card compact exam",
        "workspace-card compact mistake",
        "app-sidebar",
        "sidebar-primary-nav",
    ]:
        assert marker in html
    assert "feature-icon" in html
    assert "quick-actions" not in html
    assert "mission-board" not in html
    assert "workflow" not in html
    assert "mobile-dock" not in html


def test_dashboard_does_not_render_manual_subject_picker() -> None:
    html = render_page("/dashboard")

    assert "subject-strip" not in html
    assert "subject-pill" not in html


def test_textbook_page_has_upload_forms() -> None:
    html = render_page("/textbooks")
    sidebar = _sidebar_markup(html)

    assert "/api/upload/textbook" in html
    assert 'id="textbookDropZone"' in html
    assert 'id="textbookFileInput"' in html
    assert 'id="textbookUploadButton" type="submit" disabled' in html
    assert "function setupTextbookDropUpload()" in html
    assert "教材如何使用" not in html
    assert "错题照片请到独立的错题整理板块录入" not in html
    assert "/api/upload/wrong-photo" not in html
    assert "href='/wrong-book'" not in sidebar
    assert "href='/exam-analysis'" not in sidebar


def test_course_and_classroom_pages_link_to_lesson_pdf() -> None:
    manifest = TextbookManifest(
        upload_id="book-1",
            original_filename="数学教材.pdf",
        subject="math",
        source_pdf_path="data/uploads/textbooks/math.pdf",
        output_dir="data/processed/textbook_lessons/book-1",
        status="ready",
        created_at="2026-07-06T00:00:00+00:00",
        lessons=[
            LessonPdf(
                lesson_id="lesson-001",
                title="第一课",
                page_start=1,
                page_end=3,
                pdf_path="data/processed/textbook_lessons/book-1/lesson-001.pdf",
                status="ready",
            )
        ],
    )
    model = {
        "config": local_uploads.__dict__.get("_unused"),
        "weighted": [],
        "lesson": None,
        "assessment": None,
        "contract": None,
        "mistakes": [],
        "uploads": [],
        "manifests": [manifest],
        "story": None,
    }
    from app.config import load_config
    from app.core.assessment import build_assessment_blueprint
    from app.core.exam_weighting import rank_knowledge_points
    from app.core.lesson_planner import build_lesson_outline
    from app.core.models import ExamSignal, KnowledgePoint
    from app.core.philosophy_story import select_story_spec
    from app.core.socratic_policy import build_socratic_contract

    points = [KnowledgePoint("kp", "Knowledge", Subject.MATH)]
    weighted = rank_knowledge_points([points[0]], [ExamSignal("kp", 2026, "exam")], current_year=2026)
    lesson = build_lesson_outline(Subject.MATH, weighted, "Demo")
    model.update(
        {
            "config": load_config(),
            "weighted": weighted,
            "lesson": lesson,
            "assessment": build_assessment_blueprint(lesson),
            "contract": build_socratic_contract(Subject.MATH),
            "story": select_story_spec(0),
        }
    )

    courses_html = render_page("/courses", model=model)
    classroom_html = render_page("/classroom", {"book": ["book-1"], "lesson": ["lesson-001"]}, model=model)
    explanation_html = render_page(
        "/classroom",
        {"book": ["book-1"], "lesson": ["lesson-001"], "stage": ["content_explanation"]},
        model=model,
    )

    assert "/classroom?book=book-1&amp;lesson=lesson-001&amp;stage=preview_guide" in courses_html
    assert '<details class="book-accordion subject-math" open>' in courses_html
    assert 'book-accordion subject-math" name=' not in courses_html
    assert "五步学习进度" in courses_html
    assert "预习引导" in courses_html
    assert "内容讲解" in courses_html
    assert "课本练习" in courses_html
    assert "拓展练习" in courses_html
    assert "学习总结" in courses_html
    assert 'data-stage-group="classroom"' in courses_html
    assert 'data-stage-group="assessment"' in courses_html
    assert 'data-stage-group="report"' in courses_html
    assert "点击一节课进入课堂" not in courses_html
    assert "下一步：课前检测" not in courses_html
    assessment_html = render_page("/assessment", {"book": ["book-1"], "lesson": ["lesson-001"]}, model=model)

    assert "/lesson-page/book-1/lesson-001/1.png" in classroom_html
    assert 'data-context-scope="lesson_pdf_only"' in classroom_html
    assert 'data-workspace-mode="teaching"' in classroom_html
    assert 'id="lessonPageImage"' in classroom_html
    assert 'id="previousPageButton"' in classroom_html
    assert 'id="nextPageButton"' in classroom_html
    assert 'id="conversationThread"' in classroom_html
    assert 'id="autoReadToggle"' not in classroom_html
    assert 'id="lessonPdfFrame"' not in classroom_html
    assert 'id="voiceInputButton"' in classroom_html
    assert 'id="studentTextInput"' in classroom_html
    assert 'id="sendTutorTurnButton"' in classroom_html
    assert 'data-stage-id="s1-preview"' in classroom_html
    assert 'data-stage-kind="preview_guide"' in classroom_html
    assert 'data-stage-id="s1-preview"' in explanation_html
    assert 'data-stage-kind="preview_guide"' in explanation_html
    assert '<span class="context-chip">数学</span>' in classroom_html
    assert 'class="workspace-next-action"' not in classroom_html
    assert "function fitBookViewer()" in classroom_html
    assert 'root.style.setProperty("--book-page-width"' in classroom_html
    assert "getAutoReadEnabled()" in classroom_html
    assert "/api/tutor/respond" in classroom_html
    assert 'class="stage-locked-state empty-state"' not in assessment_html
    assert "请先完成预习引导" not in assessment_html
    assert 'data-stage-kind="textbook_exercise"' in assessment_html

    classroom_head = _conversation_head_markup(classroom_html)
    assessment_head = assessment_html
    assert "预习引导" in classroom_head
    assert "内容讲解" in classroom_head
    assert "课本练习" not in classroom_head
    assert "拓展练习" not in classroom_head
    assert "学习总结" not in classroom_head
    assert "课本练习" in assessment_head
    assert "拓展练习" in assessment_head
    assert "请先完成预习引导" not in assessment_head
    assert "内容讲解" not in assessment_head
    assert "学习总结" not in assessment_head
    assert "data.conversation_available === false" in classroom_html
    assert 'id="retryTutorConnectionButton"' in classroom_html
    assert 'id="tutorSettingsLink"' in classroom_html
    assert "当前使用本地引导" not in classroom_html
    assert "请先看当前教材页，说出一个你能确定的条件" not in classroom_html
    assert 'pending.closest(".chat-row")?.remove();' in classroom_html
    assert "function renderReadingTask" in classroom_html
    assert "/api/reading/attempt" in classroom_html
    assert "内容匹配" in classroom_html
    assert "发音评分" not in classroom_html
    assert 'transcript + "\\n" + heading' in classroom_html
    assert classroom_html.count("if (voiceButton) voiceButton.disabled = true;") == 2
    assert 'audioFilename = "reading.m4a"' in classroom_html


def test_textbook_controls_float_inside_the_page_without_reducing_fit_height() -> None:
    html = render_page("/classroom")
    stage_markup = _book_page_stage_markup(html)

    assert 'class="workspace-toolbar"' in stage_markup
    assert 'id="previousPageButton"' in stage_markup
    assert 'id="nextPageButton"' in stage_markup
    assert "<svg class='lucide-icon'" in stage_markup
    assert ".workspace-toolbar {" in html
    assert "position: absolute;" in html
    assert "background: rgba(255,255,255,.62);" in html
    assert "transform: scale(1.08);" in html
    assert "@media (prefers-reduced-motion: reduce)" in html
    assert "toolbar.offsetHeight" not in html
    assert 'root.style.setProperty("--book-viewer-height", pageHeight + 2 + "px")' in html


def test_course_page_blocks_non_ready_textbook_and_offers_explicit_revalidation() -> None:
    manifest = TextbookManifest(
        upload_id="book-review",
        original_filename="Needs review.pdf",
        subject="math",
        source_pdf_path="book.pdf",
        output_dir="lessons/book-review",
        status="needs_page_review",
        created_at="2026-07-13T00:00:00+00:00",
        lessons=[LessonPdf("lesson-1", "Lesson", 2, 4, "lesson.pdf", "ready")],
    )
    html = render_page("/courses", model={"manifests": [manifest]})

    assert "教材页完整性待复核" in html
    assert "/api/textbooks/book-review/revalidate" in html
    assert "/classroom?book=book-review" not in html


def test_legacy_preview_route_redirects_to_classroom_preview() -> None:
    handler = StuRequestHandler.__new__(StuRequestHandler)
    redirects: list[str] = []
    html_responses: list[str] = []
    handler.path = "/preview?book=book-1&lesson=lesson-1&session=session-1&stage=content_explanation"
    handler._redirect = redirects.append  # type: ignore[method-assign]
    handler._send_html = html_responses.append  # type: ignore[method-assign]

    handler.do_GET()

    assert redirects == [
        "/classroom?book=book-1&lesson=lesson-1&session=session-1&stage=preview_guide"
    ]
    assert html_responses == []


def test_mastery_report_contains_only_observed_report_content() -> None:
    html = render_page("/reports")

    assert "掌握报告" in html
    assert "学习总结" in html
    assert '<div class="conversation-composer">' not in html
    assert "下一步建议" not in html
    assert "开始下一步" not in html
    assert "先完成到期错题复习" not in html


def test_wrong_book_has_no_demo_mistake_when_real_list_is_empty() -> None:
    html = render_page("/mistakes")

    assert "没有符合条件的错题" in html
    assert "demo-q1" not in html


def test_wrong_book_subject_selector_includes_all_supported_courses() -> None:
    html = render_page("/wrong-book")
    for subject in (
        "math", "chinese", "english", "history", "geography", "politics",
        "physics", "chemistry", "biology", "other",
    ):
        assert f'value="{subject}"' in html


def test_wrong_photo_upload_uses_static_token_notice_without_consent_checkbox() -> None:
    html = render_page("/wrong-book")

    assert 'action="/api/upload/wrong-photo"' in html
    assert 'type="checkbox"' not in html
    assert "可能消耗 API token" in html
    assert "我知道单道题图像" not in html


def test_settings_page_shows_provider_status_without_secret() -> None:
    html = render_page("/settings")

    assert "llm-settings-page" in html
    assert "密钥不会显示在页面" in html
    assert 'action="/api/settings/provider"' in html
    assert 'name="provider"' in html
    assert 'value="openai"' in html
    assert 'value="gemini"' in html
    assert 'type="password" name="openai_api_key"' in html
    assert 'type="password" name="google_ai_api_key"' in html
    assert 'value="gemini-3.5-flash"' in html
    assert 'action="/api/settings/check-connection"' in html
    assert "检测连接" in html
    assert "免费额度" in html
    assert "鉴权" in html
    assert "限流" in html
    assert "地区限制" in html
    assert "精确朗读转写仍使用 OpenAI" in html
    assert 'action="/api/settings/subject-prompt"' in html
    assert 'name="subject_prompt"' in html
    assert 'value="chinese"' in html
    assert 'value="other"' in html
    assert "阶段顺序、教材范围、API 状态、完成标记" in html
    assert 'id="speechRateInput" type="range" min="0.75" max="1.25" step="0.05" value="0.9"' in html
    assert 'id="speechRatePreviewButton"' in html
    assert 'id="autoReadSetting" type="checkbox" role="switch" checked' in html
    assert 'const SPEECH_RATE_STORAGE_KEY = "stu.speechRate"' in html
    assert 'const AUTO_READ_STORAGE_KEY = "stu.autoRead"' in html
    assert 'window.localStorage.setItem(AUTO_READ_STORAGE_KEY' in html
    assert "utterance.rate = getSpeechRate(root);" in html
    assert "OPENAI_API_KEY" not in html
    assert "GOOGLE_AI_API_KEY" not in html
    assert "sk-" not in html


def test_provider_settings_handler_saves_optional_secret_without_echo(monkeypatch) -> None:
    handler = StuRequestHandler.__new__(StuRequestHandler)
    saved = {}
    redirects: list[str] = []
    errors: list[tuple[int, str]] = []
    handler.headers = {"Content-Length": "200"}
    handler._request_is_same_origin = lambda: True  # type: ignore[method-assign]
    handler._parse_multipart = lambda _length: {  # type: ignore[method-assign]
        "provider": ("", b"gemini"),
        "model": ("", b"gemini-3.5-flash"),
        "google_ai_api_key": ("", b"local-test-secret"),
    }
    handler._redirect = redirects.append  # type: ignore[method-assign]
    handler.send_error = lambda code, message: errors.append((code, message))  # type: ignore[method-assign]
    monkeypatch.setattr(web_module, "save_local_llm_settings", lambda **kwargs: saved.update(kwargs))

    handler._handle_provider_settings()

    assert saved["provider"] == "gemini"
    assert saved["model"] == "gemini-3.5-flash"
    assert saved["google_ai_api_key"] == "local-test-secret"
    assert saved["openai_api_key"] is None
    assert redirects == ["/settings?saved=provider"]
    assert errors == []


def test_connection_check_handler_returns_only_stable_status(monkeypatch) -> None:
    handler = StuRequestHandler.__new__(StuRequestHandler)
    redirects: list[str] = []
    handler.headers = {"Content-Length": "1"}
    handler._request_is_same_origin = lambda: True  # type: ignore[method-assign]
    handler._redirect = redirects.append  # type: ignore[method-assign]
    handler.send_error = lambda *_args: None  # type: ignore[method-assign]
    monkeypatch.setattr(
        web_module,
        "check_provider_connection",
        lambda _config: ProviderConnectionStatus(False, "quota_limited", "private detail"),
    )

    handler._handle_provider_connection_check()

    assert redirects == ["/settings?connection=quota_limited"]
    assert "private detail" not in redirects[0]


def test_subject_prompt_handler_saves_only_allowlisted_subject(monkeypatch) -> None:
    handler = StuRequestHandler.__new__(StuRequestHandler)
    saved = {}
    redirects: list[str] = []
    handler.headers = {"Content-Length": "100"}
    handler._request_is_same_origin = lambda: True  # type: ignore[method-assign]
    handler._parse_multipart = lambda _length: {  # type: ignore[method-assign]
        "subject": ("", b"physics"),
        "subject_prompt": ("", "从现象和变量开始。".encode("utf-8")),
    }
    handler._redirect = redirects.append  # type: ignore[method-assign]
    handler.send_error = lambda *_args: None  # type: ignore[method-assign]
    monkeypatch.setattr(
        web_module,
        "save_subject_prompt",
        lambda subject, text: saved.update(subject=subject, text=text),
    )

    handler._handle_subject_prompt_setting()

    assert saved == {"subject": "physics", "text": "从现象和变量开始。"}
    assert redirects == ["/settings?subject=physics&saved=prompt"]


def test_fixed_parent_navigation_preserves_lesson_context() -> None:
    cases = {
        "/learning": "/dashboard",
        "/textbooks": "/learning",
        "/courses": "/learning",
        "/classroom": "/courses",
        "/wrong-book": "/dashboard",
        "/mistakes": "/wrong-book",
        "/mistake": "/mistakes",
        "/review": "/dashboard",
        "/exam-analysis": "/exam-papers",
        "/exam-papers": "/dashboard",
        "/exam-paper": "/exam-papers",
        "/exam-weights": "/exam-papers",
        "/settings": "/dashboard",
    }
    for route, parent in cases.items():
        sidebar = _sidebar_markup(render_page(route))
        assert f"class='sidebar-back' href='{parent}'" in sidebar

    assessment_sidebar = _sidebar_markup(render_page("/assessment", {"book": ["book-1"], "lesson": ["lesson-1"]}))
    reports_sidebar = _sidebar_markup(render_page("/reports", {"book": ["book-1"], "lesson": ["lesson-1"]}))
    assert "href='/classroom?book=book-1&amp;lesson=lesson-1&amp;stage=content_explanation'" in assessment_sidebar
    assert "href='/assessment?book=book-1&amp;lesson=lesson-1&amp;stage=ai_exercise'" in reports_sidebar


def test_global_tablet_navigation_only_renders_on_dashboard() -> None:
    assert "tablet navigation" in render_page("/dashboard")
    for route in ("/learning", "/wrong-book", "/exam-analysis", "/settings", "/classroom"):
        assert "tablet navigation" not in render_page(route)


def test_responsive_policy_supports_tablets_and_rejects_phone_layouts() -> None:
    html = render_page("/classroom")

    assert "phone-size-notice" in html
    assert "请使用平板或电脑" in html
    assert "@media (max-width: 767px)" in html
    assert "@media (min-width: 768px) and (max-width: 959px)" in html
    assert "@media (min-width: 960px) and (max-width: 1179px)" in html


def test_settings_key_route_requires_same_origin() -> None:
    same_origin = type("Request", (), {"headers": {"Host": "127.0.0.1:8765", "Origin": "http://127.0.0.1:8765"}})()
    cross_origin = type("Request", (), {"headers": {"Host": "127.0.0.1:8765", "Origin": "https://example.com"}})()
    missing_origin = type("Request", (), {"headers": {"Host": "127.0.0.1:8765"}})()

    assert StuRequestHandler._request_is_same_origin(same_origin) is True
    assert StuRequestHandler._request_is_same_origin(cross_origin) is False
    assert StuRequestHandler._request_is_same_origin(missing_origin) is False


def test_detect_subject_from_chinese_filename() -> None:
    assert detect_subject_from_upload("八年级数学上册.pdf") == Subject.MATH
    assert detect_subject_from_upload("中考英语阅读理解.txt") == Subject.ENGLISH


def test_store_textbook_upload_bytes_records_detected_subject(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(local_uploads, "TEXTBOOK_UPLOAD_DIR", tmp_path / "textbooks")
    monkeypatch.setattr(local_uploads, "WRONG_PHOTO_UPLOAD_DIR", tmp_path / "wrong_photos")
    monkeypatch.setattr(local_uploads, "UPLOAD_REGISTRY", tmp_path / "upload_registry.jsonl")

    record = local_uploads.store_textbook_upload_bytes(
        filename="七年级数学教材.txt",
        content="本章学习函数、几何和代数。".encode("utf-8"),
        note="demo",
    )

    assert record.subject == Subject.MATH
    assert Path(record.stored_path).exists()
    assert local_uploads.list_recent_uploads()[0]["subject"] == "math"


def test_store_wrong_photo_upload_bytes_keeps_original_filename(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(local_uploads, "TEXTBOOK_UPLOAD_DIR", tmp_path / "textbooks")
    monkeypatch.setattr(local_uploads, "EXAM_PAPER_UPLOAD_DIR", tmp_path / "exam_papers")
    monkeypatch.setattr(local_uploads, "WRONG_PHOTO_UPLOAD_DIR", tmp_path / "wrong_photos")
    monkeypatch.setattr(local_uploads, "UPLOAD_REGISTRY", tmp_path / "upload_registry.jsonl")

    record = local_uploads.store_wrong_photo_upload_bytes(
        filename="错题-几何.jpg",
        content=b"fake-image-bytes",
        note="angle mistake",
    )

    assert record.original_filename == "错题-几何.jpg"
    assert record.upload_type == "wrong_photo"
    assert Path(record.stored_path).name.endswith(".jpg")


def test_store_exam_paper_upload_bytes_is_independent_upload_type(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(local_uploads, "TEXTBOOK_UPLOAD_DIR", tmp_path / "textbooks")
    monkeypatch.setattr(local_uploads, "EXAM_PAPER_UPLOAD_DIR", tmp_path / "exam_papers")
    monkeypatch.setattr(local_uploads, "WRONG_PHOTO_UPLOAD_DIR", tmp_path / "wrong_photos")
    monkeypatch.setattr(local_uploads, "UPLOAD_REGISTRY", tmp_path / "upload_registry.jsonl")

    record = local_uploads.store_exam_paper_upload_bytes(
        filename="2025 中考数学试卷.pdf",
        content=b"%PDF-demo",
        note="2025 city exam",
    )

    assert record.upload_type == "exam_paper"
    assert Path(record.stored_path).parent == tmp_path / "exam_papers"
    assert local_uploads.list_recent_uploads()[0]["upload_type"] == "exam_paper"
