"""Page rendering for the local STU dashboard."""

from __future__ import annotations

import json
from datetime import date
from html import escape
from urllib.parse import quote

from app.adapters.local_uploads import list_recent_uploads
from app.adapters.textbook_splitter import TextbookManifest, list_textbook_manifests
from app.config import AppConfig, LLM_MODEL_CHOICES, load_config
from app.core.lesson_runtime import build_lesson_teaching_plan, local_pdf_page
from app.core.models import TeachingStage
from app.repositories.learning_repository import LESSON_STAGE_ORDER, LearningRepository
from app.services.mistake_service import list_assessment_mistakes
from app.services.prompt_settings import SUBJECT_PROMPT_KEYS, load_subject_prompt
from app.services.textbook_service import sync_textbook_manifests
from app.i18n.subject_prompt_profiles import SUBJECT_BASE_RULES
from app.ui.icons import feature_icon, icon


PAGE_TITLES = {
    "/dashboard": "总览",
    "/exam-analysis": "重点地图",
    "/exam-papers": "试卷库",
    "/exam-paper": "试卷详情",
    "/exam-weights": "章节权重",
    "/learning": "智能学习",
    "/textbooks": "教材上传",
    "/courses": "课程目录",
    "/preview": "课前检测",
    "/classroom": "开始上课",
    "/assessment": "课后回测",
    "/wrong-book": "错题本",
    "/mistakes": "全部错题",
    "/mistake": "错题详情",
    "/review": "今日复习",
    "/reports": "掌握报告",
    "/settings": "\u8bbe\u7f6e",
}

PRIMARY_WORKSPACES = [
    ("/learning", "learn", "教学"),
    ("/wrong-book", "mistake", "错题本"),
    ("/exam-analysis", "chart", "试卷分析"),
]

WORKSPACE_NAV_ITEMS = {
    "/learning": [
        ("/learning", "教学首页"),
        ("/textbooks", "教材"),
        ("/courses", "课程"),
        ("/classroom", "上课"),
        ("/assessment", "回测"),
        ("/reports", "报告"),
    ],
    "/wrong-book": [
        ("/review", "今日复习"),
        ("/mistakes", "全部错题"),
        ("/wrong-book", "拍照录入"),
    ],
    "/exam-analysis": [
        ("/exam-papers", "试卷库"),
        ("/exam-analysis", "重点地图"),
        ("/exam-weights", "章节权重"),
    ],
}

DASHBOARD_ENTRY_ROUTES = {
    "/wrong-book": "/review",
    "/exam-analysis": "/exam-papers",
}

PARENT_ROUTES = {
    "/learning": "/dashboard",
    "/textbooks": "/learning",
    "/courses": "/learning",
    "/preview": "/courses",
    "/classroom": "/courses",
    "/assessment": "/classroom",
    "/reports": "/assessment",
    "/wrong-book": "/dashboard",
    "/review": "/dashboard",
    "/mistakes": "/wrong-book",
    "/mistake": "/mistakes",
    "/exam-analysis": "/exam-papers",
    "/exam-papers": "/dashboard",
    "/exam-paper": "/exam-papers",
    "/exam-weights": "/exam-papers",
    "/settings": "/dashboard",
}

NAVIGATION_PARENT_ROUTES = {
    "/preview": "/classroom",
    "/mistake": "/mistakes",
    "/exam-paper": "/exam-papers",
}

LESSON_STAGE_GROUPS = (
    ("classroom", "上课", ("preview_guide", "content_explanation")),
    ("assessment", "回测", ("textbook_exercise", "ai_exercise")),
    ("report", "报告", ("learning_report",)),
)

SUBJECT_PROMPT_LABELS = {
    "chinese": "语文",
    "math": "数学",
    "english": "英语",
    "history": "历史",
    "geography": "地理",
    "politics": "政治",
    "physics": "物理",
    "chemistry": "化学",
    "biology": "生物",
    "other": "通用课程",
}

def build_app_model(config: AppConfig | None = None) -> dict[str, object]:
    config = config or load_config()
    manifests = list_textbook_manifests()
    repository = LearningRepository(config.db_path)
    sync_textbook_manifests(repository, manifests)
    return {
        "config": config,
        "repository": repository,
        "dashboard": repository.dashboard_summary(),
        "textbooks": repository.list_textbooks(),
        "exams": repository.list_exam_papers(),
        "weights": repository.latest_weights(),
        "mistakes": list_assessment_mistakes(config.db_path),
        "due_mistakes": repository.list_due_mistakes(),
        "mastery": repository.mastery_summary(),
        "lesson_progress": repository.list_lesson_progress(),
        "uploads": list_recent_uploads(),
        "manifests": manifests,
    }


def render_home_page(model: dict[str, object] | None = None) -> str:
    return render_page("/dashboard", {}, model=model)


def render_page(path: str = "/dashboard", query: dict[str, list[str]] | None = None, model: dict[str, object] | None = None) -> str:
    model = model or build_app_model()
    query = query or {}
    path = path if path in PAGE_TITLES else "/dashboard"
    content = _render_content(path, query, model)
    return _render_shell(path, query, content, model)


def _render_content(path: str, query: dict[str, list[str]], model: dict[str, object]) -> str:
    if path == "/textbooks":
        return _render_textbooks(model)
    if path == "/courses":
        return _render_courses(model)
    if path == "/exam-analysis":
        return _render_exam_analysis(model)
    if path == "/exam-papers":
        return _render_exam_papers(model)
    if path == "/exam-paper":
        return _render_exam_paper(model, query)
    if path == "/exam-weights":
        return _render_exam_weights(model, query)
    if path == "/learning":
        return _render_learning_home(model)
    if path == "/preview":
        return _render_preview(model, query)
    if path == "/classroom":
        return _render_classroom(model, query)
    if path == "/wrong-book":
        return _render_wrong_book(model)
    if path == "/mistakes":
        return _render_mistakes(model, query)
    if path == "/mistake":
        return _render_mistake(model, query)
    if path == "/review":
        return _render_review(model)
    if path == "/assessment":
        return _render_assessment(model, query)
    if path == "/reports":
        return _render_reports(model, query)
    if path == "/settings":
        return _render_settings(model, query)
    return _render_dashboard(model)


def _render_shell(path: str, query: dict[str, list[str]], content: str, model: dict[str, object]) -> str:
    route_class = f"route-{path.strip('/').replace('/', '-')}"
    sidebar = _render_sidebar(path, query)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>STU 本地学习舱</title>
  <style>
    :root {{
      color-scheme: light;
      --ink: #20313d;
      --muted: #687986;
      --line: #dfe8ea;
      --panel: #ffffff;
      --wash: #f7faf4;
      --blue: #2b7fbd;
      --deep: #1f3a52;
      --green: #2fa66f;
      --yellow: #f4c84f;
      --coral: #f2765d;
      --lavender: #8c7ae6;
      --mint: #e6f8ed;
      --sky: #e7f4ff;
      --shadow: 0 16px 36px rgba(35, 55, 71, .08);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Segoe UI", Arial, sans-serif;
      color: var(--ink);
      background: linear-gradient(180deg, #f8fbff 0, #f6faf3 260px, #f7f8f3 100%);
      letter-spacing: 0;
    }}
    header {{
      background:
        linear-gradient(90deg, rgba(255,255,255,.78) 24px, transparent 24px) 0 0 / 48px 48px,
        linear-gradient(135deg, #e7f5ff 0%, #fff7d6 58%, #ffece6 100%);
      border-bottom: 1px solid var(--line);
      padding: 22px 28px 16px;
    }}
    .topbar {{
      width: min(1180px, calc(100vw - 32px));
      margin: 0 auto;
    }}
    .brand-line {{
      display: grid;
      grid-template-columns: 1fr auto auto;
      gap: 16px;
      align-items: end;
    }}
    .eyebrow {{
      margin: 0 0 5px;
      color: var(--deep);
      font-size: 12px;
      font-weight: 900;
    }}
    .header-subtitle {{
      margin: 7px 0 0;
      max-width: 720px;
      color: #4f6472;
      font-size: 14px;
      line-height: 1.6;
    }}
    .brand-chip {{
      align-self: center;
      border: 1px solid rgba(31, 58, 82, .14);
      border-radius: 8px;
      background: rgba(255,255,255,.72);
      padding: 9px 12px;
      color: var(--deep);
      font-size: 13px;
      font-weight: 900;
      white-space: nowrap;
    }}
    .app-status {{
      align-self: center;
      min-width: 178px;
      border: 1px solid rgba(31, 58, 82, .12);
      border-radius: 8px;
      background: #ffffff;
      padding: 13px 14px;
      box-shadow: 0 12px 28px rgba(35, 55, 71, .08);
    }}
    .app-status strong {{
      display: block;
      color: var(--deep);
      font-size: 13px;
      margin-bottom: 5px;
    }}
    .app-status span {{
      color: var(--green);
      font-size: 14px;
      font-weight: 900;
    }}
    .settings-link {{
      align-self: center;
      text-decoration: none;
      color: var(--deep);
      border: 1px solid rgba(31, 58, 82, .14);
      border-radius: 8px;
      background: #ffffff;
      padding: 13px 14px;
      box-shadow: 0 12px 28px rgba(35, 55, 71, .08);
      font-size: 13px;
      font-weight: 900;
      white-space: nowrap;
    }}
    h1 {{ margin: 0; font-size: 32px; line-height: 1.16; }}
    h2 {{ margin: 0; font-size: 22px; }}
    h3 {{ margin: 0 0 8px; font-size: 16px; }}
    p {{ margin: 0 0 10px; line-height: 1.55; }}
    nav {{
      display: flex;
      flex-wrap: wrap;
      gap: 7px;
      margin-top: 12px;
    }}
    .nav-link {{
      text-decoration: none;
      color: var(--ink);
      background: rgba(255,255,255,.86);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 8px 12px;
      font-weight: 700;
      font-size: 14px;
    }}
    .nav-link.active {{
      background: var(--deep);
      border-color: var(--deep);
      color: #fff;
    }}
    main {{
      width: min(1180px, calc(100vw - 32px));
      margin: 22px auto 54px;
      display: grid;
      gap: 20px;
    }}
    .upload-grid {{
      display: grid;
      grid-template-columns: 1.1fr .9fr;
      gap: 16px;
    }}
    .uploader-card {{
      min-height: 230px;
      background: linear-gradient(180deg, #ffffff 0, #f8fcff 100%);
    }}
    .lesson-thumb {{
      display: grid;
      place-items: center;
      height: 78px;
      border-radius: 8px;
      background: linear-gradient(135deg, #e8f7ff, #fff2c7);
      color: #1f5f86;
      font-size: 24px;
      font-weight: 900;
    }}
    .lesson-card:nth-child(2n) .lesson-thumb {{ background: linear-gradient(135deg, #e9f8ee, #fff2c7); color: #1f7b4f; }}
    .lesson-card:nth-child(3n) .lesson-thumb {{ background: linear-gradient(135deg, #f3efff, #ffe9e4); color: #6a5bc7; }}
    .table-card {{
      display: grid;
      gap: 12px;
      background: #fff;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 16px;
      box-shadow: var(--shadow);
    }}
    .classroom-grid {{
      display: grid;
      grid-template-columns: minmax(0, 1.05fr) minmax(300px, .95fr);
      gap: 16px;
    }}
    .tutor-panel {{
      display: grid;
      gap: 12px;
      align-content: start;
    }}
    .dialogue-card {{
      border-radius: 8px;
      border: 1px solid var(--line);
      background: #fff;
      padding: 14px;
      box-shadow: var(--shadow);
    }}
    .dialogue-card.student {{
      background: #f7fbff;
    }}
    .classroom-runtime {{
      display: grid;
      grid-template-columns: minmax(320px, 1.05fr) minmax(340px, .95fr);
      gap: 16px;
      align-items: start;
    }}
    .pdf-pane, .runtime-pane {{
      display: grid;
      gap: 12px;
      align-content: start;
    }}
    .pdf-toolbar {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
      justify-content: space-between;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
      padding: 10px 12px;
      box-shadow: var(--shadow);
    }}
    .pdf-toolbar strong {{
      color: var(--deep);
      font-size: 14px;
    }}
    .lesson-pdf-frame {{
      min-height: 680px;
    }}
    .session-card {{
      display: grid;
      gap: 10px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
      padding: 14px;
      box-shadow: var(--shadow);
    }}
    .stage-list {{
      display: grid;
      gap: 8px;
    }}
    .stage-control {{
      display: grid;
      grid-template-columns: auto 1fr auto;
      gap: 10px;
      align-items: start;
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fbfdf9;
      color: var(--ink);
      padding: 10px;
      text-align: left;
      cursor: pointer;
      font: inherit;
    }}
    .stage-control.active-stage {{
      border-color: var(--green);
      background: #eefaf3;
      box-shadow: 0 10px 22px rgba(47, 166, 111, .12);
    }}
    .stage-index {{
      display: grid;
      place-items: center;
      width: 30px;
      height: 30px;
      border-radius: 8px;
      background: var(--sky);
      color: #1c5f92;
      font-weight: 900;
    }}
    .stage-page {{
      white-space: nowrap;
      color: var(--muted);
      font-size: 12px;
      font-weight: 800;
    }}
    .voice-panel {{
      display: grid;
      gap: 10px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
      padding: 14px;
      box-shadow: var(--shadow);
    }}
    .voice-actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }}
    .voice-output {{
      min-height: 72px;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
      background: #f8fbff;
      color: var(--ink);
      font-size: 14px;
      line-height: 1.5;
    }}
    .student-turn-input {{
      width: 100%;
      min-height: 86px;
      resize: vertical;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
      color: var(--ink);
      font: inherit;
      line-height: 1.5;
      background: #fffef9;
    }}
    .tutor-reply {{
      background: #fffaf0;
      border-color: rgba(242, 118, 93, .28);
    }}
    .route-classroom main, .route-assessment main {{
      width: min(1520px, calc(100vw - 28px));
      gap: 12px;
      margin-top: 14px;
    }}
    .route-classroom header, .route-assessment header {{ padding: 12px 24px 10px; }}
    .route-classroom .brand-line, .route-assessment .brand-line {{
      grid-template-columns: minmax(0, 1fr) auto;
      align-items: center;
    }}
    .route-classroom .header-subtitle, .route-assessment .header-subtitle,
    .route-classroom .app-status, .route-assessment .app-status {{ display: none; }}
    .route-classroom h1, .route-assessment h1 {{ font-size: 24px; }}
    .route-classroom nav, .route-assessment nav {{ margin-top: 8px; }}
    .route-classroom .page-head, .route-assessment .page-head {{
      border: 0;
      background: transparent;
      box-shadow: none;
      padding: 6px 4px;
    }}
    .learning-workspace {{
      display: grid;
      grid-template-columns: minmax(420px, 1.05fr) minmax(420px, .95fr);
      gap: 12px;
      height: max(680px, calc(100vh - 236px));
      max-height: 920px;
      min-height: 680px;
    }}
    .book-viewer, .conversation-panel {{
      min-width: 0;
      min-height: 0;
      overflow: hidden;
      border: 1px solid #d8e1e5;
      border-radius: 8px;
      background: #fff;
      box-shadow: 0 12px 30px rgba(35, 55, 71, .09);
    }}
    .book-viewer {{
      display: block;
      position: relative;
    }}
    .workspace-toolbar {{
      position: absolute;
      left: 12px;
      right: 12px;
      bottom: 12px;
      z-index: 3;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      min-width: 0;
      min-height: 52px;
      padding: 4px 6px 4px 12px;
      border: 1px solid rgba(255,255,255,.78);
      border-radius: 14px;
      background: rgba(255,255,255,.62);
      box-shadow: 0 8px 22px rgba(31,58,82,.16);
    }}
    .toolbar-title {{
      min-width: 0;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      font-size: 14px;
      font-weight: 800;
    }}
    .page-controls, .conversation-tools, .composer-actions {{
      display: flex;
      align-items: center;
      gap: 7px;
      flex: 0 0 auto;
    }}
    .workspace-toolbar .icon-button {{
      width: 44px;
      height: 44px;
      flex-basis: 44px;
      border-color: rgba(84,112,128,.28);
      background: rgba(255,255,255,.58);
      transition: transform 140ms ease, background-color 140ms ease, border-color 140ms ease;
    }}
    .workspace-toolbar .icon-button:hover,
    .workspace-toolbar .icon-button:focus-visible,
    .workspace-toolbar .icon-button:active {{
      transform: scale(1.08);
      border-color: rgba(72,126,158,.58);
      background: rgba(255,255,255,.94);
    }}
    .workspace-toolbar .icon-button svg {{ width: 20px; height: 20px; }}
    #previousPageButton svg {{ transform: rotate(180deg); }}
    .icon-button {{
      display: inline-grid;
      place-items: center;
      width: 38px;
      height: 38px;
      flex: 0 0 38px;
      border: 1px solid #cfdbe0;
      border-radius: 8px;
      background: #fff;
      color: var(--deep);
      font: 800 20px/1 "Segoe UI Symbol", "Segoe UI", sans-serif;
      cursor: pointer;
    }}
    .icon-button:hover {{ background: #edf7ff; border-color: #90bedd; }}
    .icon-button:disabled {{ color: #aab5bc; background: #f5f7f7; cursor: default; }}
    .page-counter {{
      min-width: 156px;
      color: #526570;
      font-size: 12px;
      font-weight: 800;
      text-align: center;
      white-space: nowrap;
    }}
    .book-page-stage {{
      position: relative;
      display: grid;
      place-items: center;
      min-width: 0;
      min-height: 0;
      overflow: hidden;
      padding: 12px;
      background: #edf0ed;
    }}
    .lesson-page-image {{
      display: block;
      width: auto;
      height: auto;
      max-width: 100%;
      max-height: 100%;
      min-width: 0;
      min-height: 0;
      place-self: center;
      object-fit: contain;
      border: 1px solid #d0d7d7;
      background: #fff;
      box-shadow: 0 7px 22px rgba(31, 58, 82, .14);
    }}
    .page-loading {{
      position: absolute;
      inset: 18px 18px auto auto;
      border-radius: 8px;
      background: rgba(32,49,61,.86);
      color: #fff;
      padding: 6px 9px;
      font-size: 12px;
      font-weight: 800;
    }}
    .page-loading[hidden] {{ display: none; }}
    .conversation-panel {{
      display: grid;
      grid-template-rows: auto minmax(0, 1fr) auto;
    }}
    .conversation-head {{
      display: grid;
      gap: 8px;
      padding: 12px 14px;
      border-bottom: 1px solid var(--line);
      background: #fff;
    }}
    .conversation-title-row {{
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 12px;
      min-width: 0;
    }}
    .conversation-title-row h2 {{
      min-width: 0;
      overflow-wrap: anywhere;
      font-size: 18px;
      line-height: 1.35;
    }}
    .lesson-context {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }}
    .context-chip {{
      border-radius: 8px;
      background: #edf7ff;
      color: #285c80;
      padding: 4px 8px;
      font-size: 12px;
      font-weight: 800;
    }}
    .context-chip.mode {{ background: #e9f8ee; color: #246d4c; }}
    .auto-read-control {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      color: #526570;
      font-size: 12px;
      font-weight: 700;
      white-space: nowrap;
    }}
    .auto-read-control input {{ width: 17px; height: 17px; accent-color: var(--green); }}
    .conversation-thread {{
      min-height: 0;
      overflow-y: auto;
      padding: 18px 16px 22px;
      background: #f7f9f7;
      scroll-behavior: smooth;
    }}
    .chat-row {{
      display: flex;
      gap: 9px;
      align-items: flex-start;
      margin-bottom: 16px;
    }}
    .chat-row.student {{ justify-content: flex-end; }}
    .chat-avatar {{
      display: grid;
      place-items: center;
      width: 32px;
      height: 32px;
      flex: 0 0 32px;
      border-radius: 8px;
      background: #2b7fbd;
      color: #fff;
      font-size: 13px;
      font-weight: 900;
    }}
    .chat-bubble {{
      width: fit-content;
      max-width: min(86%, 720px);
      border: 1px solid #dce5e7;
      border-radius: 8px;
      background: #fff;
      padding: 11px 13px;
      color: var(--ink);
      font-size: 15px;
      line-height: 1.7;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      box-shadow: 0 5px 14px rgba(35,55,71,.05);
    }}
    .chat-row.student .chat-bubble {{
      border-color: #b9d8eb;
      background: #eaf5fc;
    }}
    .chat-bubble.pending {{ color: var(--muted); }}
    .reading-card {{
      margin: 4px 12px 16px 52px;
      padding: 16px;
      border: 1px solid #b9d8ee;
      border-radius: 20px;
      background: linear-gradient(135deg, #f3fbff, #fffaf0);
      box-shadow: 0 10px 24px rgba(40, 91, 120, .08);
    }}
    .reading-card h3 {{ margin: 0 0 6px; }}
    .reading-target {{ margin: 12px 0; padding: 12px 14px; border-radius: 14px; background: #fff; font-size: 1.05rem; line-height: 1.8; }}
    .reading-actions {{ display: flex; flex-wrap: wrap; gap: 8px; }}
    .reading-result {{ margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--line); }}
    .reading-result ul {{ margin: 8px 0 0; padding-left: 20px; }}
    .token-notice {{ padding: 10px 12px; border-radius: 12px; background: #fff8e7; color: #79540a; }}
    .exam-metadata-editor {{ margin: 14px 0; padding: 14px 16px; border: 1px solid var(--line); border-radius: 16px; background: #fff; }}
    .conversation-composer {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 9px;
      align-items: end;
      border-top: 1px solid var(--line);
      padding: 10px 12px 9px;
      background: #fff;
    }}
    .conversation-composer textarea {{
      min-height: 68px;
      max-height: 150px;
      resize: none;
      border-color: #cfdde2;
      background: #fff;
      line-height: 1.5;
    }}
    .send-button {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      min-width: 84px;
      height: 42px;
      border: 0;
      border-radius: 8px;
      background: var(--green);
      color: #fff;
      font: 800 14px/1 "Segoe UI", sans-serif;
      cursor: pointer;
    }}
    .send-button:disabled {{ opacity: .58; cursor: wait; }}
    .conversation-status {{
      grid-column: 1 / -1;
      min-height: 18px;
      color: #657780;
      font-size: 12px;
    }}
    .mistake-empty {{
      border: 1px dashed #b8c9d4;
      border-radius: 8px;
      padding: 24px;
      background: #fbfcfa;
      text-align: center;
    }}
    .tablet-dock {{
      display: none;
    }}
    .tablet-dock a {{
      display: grid;
      gap: 3px;
      place-items: center;
      color: var(--muted);
      text-decoration: none;
      font-size: 12px;
      font-weight: 900;
    }}
    .dock-dot {{
      display: grid;
      place-items: center;
      width: 31px;
      height: 31px;
      border-radius: 8px;
      background: #eef6ff;
      color: #1c5f92;
      font-size: 13px;
      font-weight: 900;
    }}
    .dock-dot .feature-icon {{ width: 22px; height: 22px; }}
    .tablet-dock a.active {{
      color: var(--blue);
    }}
    .tablet-dock a.active .dock-dot {{
      background: var(--blue);
      color: #fff;
    }}
    section {{
      display: grid;
      gap: 14px;
    }}
    .card {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 16px;
      box-shadow: var(--shadow);
    }}
    .hero {{
      display: grid;
      grid-template-columns: 1.3fr .7fr;
      gap: 16px;
      background: linear-gradient(135deg, #fffaf0, #f2fbff);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 22px;
      box-shadow: var(--shadow);
    }}
    .hero-art {{
      min-height: 160px;
      border-radius: 8px;
      background:
        linear-gradient(90deg, rgba(255,255,255,.55) 12px, transparent 12px) 0 0 / 32px 32px,
        linear-gradient(135deg, #fff1b8, #bfe8ff 58%, #ffd0c2);
      position: relative;
      overflow: hidden;
      border: 1px solid rgba(31,58,82,.08);
    }}
    .hero-art::before {{
      content: "";
      position: absolute;
      left: 24px;
      right: 24px;
      bottom: 28px;
      height: 9px;
      background: #203041;
      border-radius: 8px;
      box-shadow: 0 -34px 0 #2f9f72, 0 -68px 0 #ff8a65;
    }}
    .page-head {{
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 14px;
      align-items: center;
      background: linear-gradient(135deg, #fff 0%, #f6fbff 100%);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 18px;
      box-shadow: var(--shadow);
    }}
    .step-badge {{
      display: inline-block;
      width: fit-content;
      border-radius: 8px;
      background: var(--sky);
      color: #1c5f92;
      padding: 5px 9px;
      font-size: 12px;
      font-weight: 900;
      margin-bottom: 8px;
    }}
    .grid-2 {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }}
    .grid-3 {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }}
    .grid-4 {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }}
    .stat {{
      min-height: 92px;
      background: #fff;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 13px;
      box-shadow: var(--shadow);
    }}
    .stat strong {{ display: block; color: var(--muted); font-size: 12px; }}
    .stat span {{ display: block; margin-top: 7px; font-size: 21px; font-weight: 800; }}
    .lesson-card {{
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
      padding: 14px;
      min-height: 152px;
      display: grid;
      align-content: space-between;
      gap: 10px;
      box-shadow: var(--shadow);
    }}
    .lesson-card.ready {{ border-top: 5px solid var(--green); }}
    .lesson-card.needs_review, .lesson-card.needs_manual_toc {{ border-top: 5px solid var(--coral); }}
    .tag {{
      display: inline-block;
      border-radius: 8px;
      padding: 4px 8px;
      background: #eff6ff;
      color: #255985;
      font-size: 12px;
      font-weight: 700;
    }}
    .button {{
      display: inline-block;
      width: fit-content;
      border: 0;
      border-radius: 8px;
      padding: 10px 14px;
      background: var(--blue);
      color: #fff;
      font-weight: 800;
      text-decoration: none;
      cursor: pointer;
    }}
    .button.alt {{ background: var(--green); }}
    .button.warn {{ background: var(--coral); }}
    .button.ghost {{
      background: #fff;
      color: var(--blue);
      border: 1px solid var(--blue);
    }}
    .button:hover {{ filter: brightness(.96); }}
    table {{
      width: 100%;
      border-collapse: separate;
      border-spacing: 0;
      overflow: hidden;
      background: #fff;
      border: 1px solid var(--line);
      border-radius: 8px;
      font-size: 14px;
      box-shadow: var(--shadow);
    }}
    th, td {{ text-align: left; padding: 11px 10px; border-bottom: 1px solid var(--line); vertical-align: top; }}
    tr:last-child td {{ border-bottom: 0; }}
    th {{ color: var(--muted); background: #f8fbf5; font-weight: 800; }}
    form {{
      display: grid;
      gap: 10px;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 16px;
      background: #fff;
      box-shadow: var(--shadow);
    }}
    input[type="file"], input[type="text"], textarea {{
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
      background: #fff;
      font: inherit;
    }}
    textarea {{
      min-height: 80px;
      resize: vertical;
    }}
    input[type="file"]:focus, input[type="text"]:focus, textarea:focus {{
      outline: 3px solid rgba(47,128,194,.18);
      border-color: var(--blue);
    }}
    iframe {{
      width: 100%;
      min-height: 560px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #fff;
      box-shadow: var(--shadow);
    }}
    .meta {{ color: var(--muted); font-size: 13px; }}
    .warn-text {{ color: #9a4a2f; font-weight: 800; }}
    .soft {{
      background: var(--mint);
      border-color: #bdebcf;
    }}
    .callout {{
      background: #fffaf0;
      border-left: 5px solid var(--yellow);
    }}
    .empty-state {{
      background: #fff;
      border: 1px dashed #b8c9d4;
      border-radius: 8px;
      padding: 18px;
      box-shadow: var(--shadow);
    }}
    body {{ background: #f4f7f8; }}
    header {{ padding: 0; background: #fff; position: sticky; top: 0; z-index: 30; }}
    .topbar {{ width: min(1360px, calc(100vw - 32px)); padding: 12px 0; }}
    .brand-line {{ grid-template-columns: auto 1fr auto; align-items: center; gap: 24px; }}
    .route-classroom header, .route-assessment header {{ padding: 0; }}
    .route-classroom .brand-line, .route-assessment .brand-line {{ grid-template-columns: auto 1fr auto; align-items: center; }}
    .brand-home {{ color: var(--ink); text-decoration: none; white-space: nowrap; }}
    .brand-home h1 {{ margin: 0; font-size: 20px; }}
    .brand-home .eyebrow {{ margin: 0 0 2px; color: var(--muted); font-size: 11px; }}
    .settings-link svg {{ width: 19px; height: 19px; flex: 0 0 auto; }}
    .settings-link {{ width: 42px; height: 42px; display: grid; place-items: center; padding: 0; }}
    main {{ width: min(1360px, calc(100vw - 32px)); }}
    .overview-grid, .workspace-grid {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }}
    .workspace-index {{ display: grid; grid-template-columns: minmax(0, 2fr) minmax(300px, 1fr); gap: 14px; align-items: stretch; }}
    .workspace-side-stack {{ display: grid; gap: 14px; }}
    .workspace-card {{ min-width: 0; border: 1px solid var(--line); border-radius: 8px; padding: 18px; background: #fff; }}
    .workspace-card.primary {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) 180px;
      align-items: center;
      gap: 22px;
      min-height: 330px;
      padding: 28px;
      border: 0;
      border-radius: 18px;
      background: linear-gradient(135deg, #dff7ff 0%, #e8f8dc 55%, #fff0c8 100%);
      box-shadow: 0 18px 42px rgba(31, 58, 82, .12);
    }}
    .workspace-card.compact {{ display: grid; grid-template-columns: 84px minmax(0, 1fr); gap: 16px; align-items: center; min-height: 158px; border-radius: 16px; }}
    .workspace-card-copy {{ display: grid; gap: 12px; align-content: center; }}
    .workspace-card-copy h3 {{ margin: 0; font-size: 28px; }}
    .workspace-card.compact .workspace-card-copy {{ gap: 8px; }}
    .workspace-card.compact .workspace-card-copy h3 {{ font-size: 20px; }}
    .feature-plate {{
      display: grid;
      place-items: center;
      width: 168px;
      height: 168px;
      border-radius: 36px;
      background: rgba(255,255,255,.76);
      color: #1977aa;
      box-shadow: inset 0 0 0 1px rgba(31,58,82,.08), 0 12px 28px rgba(31,58,82,.12);
    }}
    .feature-plate.small {{ width: 76px; height: 76px; border-radius: 22px; }}
    .feature-icon {{ width: 96px; height: 96px; display: block; }}
    .feature-plate.small .feature-icon {{ width: 56px; height: 56px; }}
    .workspace-card.mistake .feature-plate {{ color: #2f9b6f; background: #e9f9ef; }}
    .workspace-card.exam .feature-plate {{ color: #d98324; background: #fff2cf; }}
    .section-icon-title {{ display: flex; align-items: center; gap: 12px; }}
    .section-icon-title .feature-plate {{ width: 58px; height: 58px; border-radius: 18px; box-shadow: none; }}
    .section-icon-title .feature-icon {{ width: 42px; height: 42px; }}
    .settings-form {{ display: grid; gap: 14px; }}
    .settings-form input[type="password"], .settings-form select, .settings-form textarea {{ width: 100%; border: 1px solid var(--line); border-radius: 12px; padding: 12px; font: inherit; background: #fff; }}
    .settings-form textarea {{ min-height: 240px; resize: vertical; line-height: 1.65; }}
    .settings-actions {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }}
    .settings-note {{ padding: 12px 14px; border-radius: 12px; background: #f4f8fb; border: 1px solid var(--line); }}
    .speech-rate-row {{ display: grid; grid-template-columns: minmax(180px, 1fr) auto auto; gap: 12px; align-items: center; }}
    .speech-rate-row input[type="range"] {{ width: 100%; accent-color: var(--green); }}
    .speech-rate-value {{ min-width: 58px; color: var(--deep); font-weight: 900; text-align: center; }}
    .settings-saved {{ border-radius: 9px; padding: 10px 12px; background: var(--mint); color: #1f7b4f; font-weight: 800; }}
    .workspace-card.exam {{ border-top: 4px solid #e2b83e; }}
    .workspace-card.mistake {{ border-top: 4px solid #3a9b78; }}
    .workspace-card.learning {{ border-top: 4px solid #2f8fb1; }}
    .workspace-card h3 {{ display: flex; align-items: center; gap: 9px; margin-top: 0; }}
    .workspace-card h3 svg {{ width: 21px; height: 21px; }}
    form h3 {{ display: flex; align-items: center; gap: 8px; }}
    form h3 svg {{ width: 20px; height: 20px; flex: 0 0 auto; }}
    .grid-2 {{ align-items: start; }}
    .metric-row {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin: 16px 0; }}
    .metric-row div {{ min-width: 0; padding: 10px; background: #f5f8f8; border-radius: 6px; }}
    .metric-row strong {{ display: block; font-size: 21px; }}
    .metric-row span {{ display: block; color: var(--muted); font-size: 12px; margin-top: 3px; }}
    .section-title {{ display: flex; align-items: end; justify-content: space-between; gap: 16px; margin: 4px 0 14px; }}
    .section-title h2 {{ margin: 0; font-size: 22px; }}
    .section-title p {{ margin: 4px 0 0; color: var(--muted); }}
    .status-pill {{ display: inline-flex; align-items: center; padding: 4px 7px; border-radius: 999px; background: #edf3f4; color: #536570; font-size: 12px; font-weight: 800; }}
    .status-pill.complete {{ background: #e5f5ec; color: #247652; }}
    .status-pill.failed {{ background: #fff0ed; color: #a14638; }}
    .filter-bar {{ grid-template-columns: repeat(5, minmax(120px, 1fr)) auto; align-items: end; box-shadow: none; margin-bottom: 14px; }}
    select, input[type="date"], input[type="number"] {{ width: 100%; border: 1px solid var(--line); border-radius: 7px; padding: 10px; background: #fff; font: inherit; }}
    label.field {{ display: grid; gap: 5px; color: var(--muted); font-size: 12px; font-weight: 800; }}
    details.evidence {{ border-top: 1px solid var(--line); padding: 10px 0; }}
    details.evidence summary {{ cursor: pointer; font-weight: 800; }}
    .source-note {{ padding: 10px 12px; border-left: 3px solid #72a9bf; background: #f4f9fb; color: #455b68; font-size: 13px; }}
    .question-text {{ white-space: pre-wrap; line-height: 1.75; }}
    .app-shell {{ display: grid; grid-template-columns: 176px minmax(0, 1fr); min-height: 100dvh; }}
    .app-main {{ min-width: 0; }}
    .app-main main {{ width: min(1360px, calc(100vw - 208px)); margin: 22px auto 54px; }}
    .app-sidebar {{
      position: sticky;
      top: 0;
      z-index: 30;
      height: 100dvh;
      display: flex;
      flex-direction: column;
      gap: 16px;
      padding: 18px 12px;
      overflow-y: auto;
      border-right: 1px solid var(--line);
      background: #fff;
      box-shadow: 10px 0 30px rgba(31,58,82,.04);
    }}
    .sidebar-top-row {{ display: grid; gap: 12px; }}
    .sidebar-brand {{ display: flex; align-items: baseline; gap: 6px; padding: 4px 8px 12px; color: var(--ink); text-decoration: none; }}
    .sidebar-brand span {{ color: var(--blue); font-size: 14px; font-weight: 900; }}
    .sidebar-brand strong {{ font-size: 20px; }}
    .sidebar-caption {{ margin: 0; padding: 0 9px; color: var(--muted); font-size: 12px; font-weight: 900; }}
    .sidebar-back, .sidebar-settings, .sidebar-primary-link, .sidebar-module-nav a {{
      min-height: 44px;
      display: flex;
      align-items: center;
      gap: 10px;
      border-radius: 10px;
      color: #536570;
      text-decoration: none;
      font-size: 14px;
      font-weight: 800;
    }}
    .sidebar-back {{ padding: 9px 10px; color: var(--deep); background: #f2f6f7; }}
    .sidebar-back svg {{ width: 18px; height: 18px; transform: rotate(180deg); }}
    .sidebar-context {{ display: flex; align-items: center; gap: 10px; padding: 12px 10px; border-radius: 12px; background: #eaf5fb; color: #155f8c; }}
    .sidebar-context svg {{ width: 22px; height: 22px; }}
    .sidebar-context strong {{ font-size: 17px; }}
    .sidebar-primary-nav, .sidebar-module-nav {{ display: grid; gap: 6px; }}
    .sidebar-primary-link, .sidebar-module-nav a {{ padding: 9px 11px; }}
    .sidebar-primary-link svg {{ width: 20px; height: 20px; }}
    .sidebar-primary-link:hover, .sidebar-module-nav a:hover {{ background: #f3f7f8; }}
    .sidebar-module-nav a.active {{ color: #155f8c; background: #eaf5fb; }}
    .sidebar-settings {{ margin-top: auto; padding: 9px 11px; border: 1px solid var(--line); background: #fff; }}
    .sidebar-settings svg {{ width: 20px; height: 20px; }}
    .route-classroom .app-main main, .route-assessment .app-main main {{
      width: 100%;
      height: 100dvh;
      margin: 0;
      padding: 10px;
    }}
    .route-classroom .learning-workspace, .route-assessment .learning-workspace {{
      grid-template-columns: var(--book-viewer-width, 520px) minmax(420px, 1fr);
      height: calc(100dvh - 20px);
      min-height: 0;
      max-height: none;
      align-items: start;
    }}
    .route-classroom .book-viewer, .route-assessment .book-viewer {{
      width: var(--book-viewer-width, 520px);
      height: var(--book-viewer-height, 740px);
      align-self: start;
    }}
    .route-classroom .book-page-stage, .route-assessment .book-page-stage {{
      width: var(--book-page-width, 518px);
      height: var(--book-page-height, 684px);
      padding: 0;
      background: transparent;
    }}
    .route-classroom .lesson-page-image, .route-assessment .lesson-page-image {{
      width: 100%;
      height: 100%;
      max-width: none;
      max-height: none;
      border: 0;
      box-shadow: none;
    }}
    .route-classroom .conversation-panel, .route-assessment .conversation-panel {{ height: 100%; }}
    .workspace-mode-label {{ display: block; margin-bottom: 3px; color: var(--blue); font-size: 11px; font-weight: 900; }}
    .auto-read-setting {{ border: 1px solid var(--line); border-radius: 10px; padding: 12px; background: #f8fbfb; }}
    .auto-read-setting label {{ display: flex; align-items: center; justify-content: space-between; gap: 16px; cursor: pointer; }}
    .auto-read-setting label span {{ display: grid; gap: 3px; }}
    .auto-read-setting small {{ color: var(--muted); font-weight: 600; }}
    .auto-read-setting input {{ width: 44px; height: 24px; accent-color: var(--green); cursor: pointer; }}
    .auto-read-setting .meta {{ min-height: 20px; margin: 7px 0 0; }}
    .card, .table-card, .page-head, form, .lesson-card, .empty-state {{ border-radius: 18px; }}
    .page-head {{ padding: 22px 24px; background: linear-gradient(135deg, #ffffff, #f2faff 58%, #fff9e8); }}
    .button {{ min-height: 44px; display: inline-flex; align-items: center; gap: 8px; border-radius: 12px; padding: 11px 17px; }}
    .button svg, .text-link svg {{ width: 18px; height: 18px; }}
    .modern-uploader {{ gap: 18px; padding: 24px; border: 1px solid #d8e7e5; background: linear-gradient(145deg, #fff 0%, #f5fbff 54%, #fffaf0 100%); box-shadow: 0 20px 50px rgba(31,58,82,.09); }}
    .uploader-heading {{ display: flex; align-items: center; gap: 14px; }}
    .uploader-heading h2 {{ margin-bottom: 4px; }}
    .textbook-drop-zone {{ position: relative; min-height: 230px; display: grid; place-items: center; align-content: center; gap: 8px; border: 2px dashed #9fc9d8; border-radius: 22px; background: rgba(255,255,255,.78); color: var(--deep); text-align: center; cursor: pointer; transition: border-color .18s ease, background .18s ease, transform .18s ease; }}
    .textbook-drop-zone:hover, .textbook-drop-zone:focus-within, .textbook-drop-zone:focus, .textbook-drop-zone.drag-active {{ outline: none; border-color: var(--green); background: #eefaf3; transform: translateY(-2px); }}
    .textbook-drop-zone strong {{ font-size: 20px; }}
    .textbook-drop-zone > span:not(.drop-zone-icon) {{ color: var(--muted); }}
    .textbook-drop-zone small {{ color: #70818b; }}
    .drop-zone-icon {{ display: grid; place-items: center; width: 66px; height: 66px; border-radius: 20px; background: #e5f5ff; color: #1977aa; }}
    .drop-zone-icon svg {{ width: 34px; height: 34px; }}
    .drop-file-input {{ position: absolute; inset: 0; width: 100%; height: 100%; opacity: 0; cursor: pointer; }}
    .selected-upload {{ display: grid; grid-template-columns: 52px minmax(0, 1fr) auto; gap: 12px; align-items: center; padding: 12px 14px; border: 1px solid #cfe3d7; border-radius: 16px; background: #f0faf4; }}
    .selected-upload[hidden] {{ display: none; }}
    .selected-upload-icon {{ display: grid; place-items: center; width: 52px; height: 52px; border-radius: 15px; background: #fff; color: var(--green); }}
    .selected-upload-icon .feature-icon {{ width: 36px; height: 36px; }}
    .selected-upload > span:nth-child(2) {{ min-width: 0; display: grid; gap: 3px; }}
    .selected-upload strong {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
    .selected-upload small {{ color: var(--muted); }}
    .upload-actions {{ display: flex; justify-content: space-between; gap: 14px; align-items: center; }}
    .upload-actions p {{ margin: 0; }}
    .upload-actions .invalid {{ color: #a14638; font-weight: 800; }}
    .button:disabled {{ opacity: .55; cursor: not-allowed; }}
    .recent-upload-section, .course-library, .completion-report-list {{ display: grid; gap: 14px; }}
    .recent-upload-list {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }}
    .recent-upload-card {{ display: grid; grid-template-columns: 52px minmax(0, 1fr) auto; gap: 12px; align-items: center; padding: 15px; border: 1px solid var(--line); border-radius: 17px; background: #fff; box-shadow: 0 10px 26px rgba(31,58,82,.06); }}
    .recent-upload-icon {{ display: grid; place-items: center; width: 52px; height: 52px; border-radius: 16px; background: #edf8ff; color: var(--blue); }}
    .recent-upload-icon .feature-icon {{ width: 36px; height: 36px; }}
    .recent-upload-copy {{ min-width: 0; display: grid; gap: 4px; }}
    .recent-upload-copy strong {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
    .recent-upload-copy small {{ color: var(--muted); }}
    .recent-upload-card .status-pill svg {{ width: 15px; height: 15px; }}
    .text-link {{ display: inline-flex; align-items: center; gap: 6px; color: var(--blue); font-weight: 900; text-decoration: none; }}
    .book-accordion {{ overflow: hidden; border: 1px solid #dce8e8; border-radius: 20px; background: #fff; box-shadow: 0 14px 36px rgba(31,58,82,.07); }}
    .book-accordion > summary {{ min-height: 92px; display: grid; grid-template-columns: 58px minmax(0, 1fr) minmax(150px, 260px) 34px; gap: 14px; align-items: center; padding: 16px 18px; list-style: none; cursor: pointer; background: linear-gradient(135deg, #fff, #f6fbff); }}
    .book-accordion > summary::-webkit-details-marker {{ display: none; }}
    .book-accordion > summary:focus-visible {{ outline: 3px solid rgba(43,127,189,.25); outline-offset: -3px; }}
    .book-summary-icon {{ display: grid; place-items: center; width: 58px; height: 58px; border-radius: 17px; background: #eaf6ff; color: var(--blue); }}
    .book-summary-icon .feature-icon {{ width: 42px; height: 42px; }}
    .book-summary-copy {{ min-width: 0; display: grid; gap: 5px; }}
    .book-summary-copy strong {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 18px; }}
    .book-summary-copy small {{ color: var(--muted); }}
    .book-summary-progress {{ display: grid; grid-template-columns: minmax(80px, 1fr) auto; gap: 9px; align-items: center; color: var(--muted); font-size: 12px; font-weight: 800; }}
    .book-summary-progress progress {{ width: 100%; height: 9px; appearance: none; border: 0; border-radius: 999px; overflow: hidden; background: #e8efee; }}
    .book-summary-progress progress::-webkit-progress-bar {{ border-radius: 999px; background: #e8efee; }}
    .book-summary-progress progress::-webkit-progress-value {{ border-radius: 999px; background: var(--green); }}
    .book-summary-progress progress::-moz-progress-bar {{ border-radius: 999px; background: var(--green); }}
    .book-chevron {{ display: grid; place-items: center; color: var(--muted); transition: transform .18s ease; }}
    .book-chevron svg {{ width: 22px; height: 22px; }}
    .book-accordion[open] .book-chevron {{ transform: rotate(180deg); }}
    .lesson-progress-list {{ display: grid; gap: 10px; padding: 14px; border-top: 1px solid var(--line); background: #f7faf8; }}
    .lesson-progress-card {{ min-height: 0; display: grid; grid-template-columns: 100px minmax(180px, .72fr) minmax(390px, 1.3fr) auto; gap: 14px; align-items: center; padding: 15px; border: 1px solid #dfe8e8; border-radius: 16px; box-shadow: none; }}
    .lesson-progress-card.progress-complete {{ border-color: #bfe4cd; background: #fbfffc; }}
    .lesson-card-number {{ display: grid; gap: 6px; color: var(--blue); font-size: 16px; font-weight: 900; }}
    .lesson-state {{ display: inline-flex; width: fit-content; border-radius: 999px; padding: 5px 9px; background: #edf4f7; color: #526570; font-size: 11px; font-weight: 900; }}
    .progress-complete .lesson-state, .progress-legacy_complete .lesson-state {{ background: #e5f6ec; color: #237652; }}
    .lesson-card-copy {{ min-width: 0; }}
    .lesson-card-copy h3 {{ margin: 7px 0 4px; font-size: 16px; }}
    .lesson-card-copy p {{ margin: 0; }}
    .lesson-action {{ white-space: nowrap; }}
    .stage-progress {{ display: grid; grid-template-columns: repeat(var(--stage-count, 5), minmax(74px, 1fr)); gap: 6px; }}
    .stage-progress.grouped {{ grid-template-columns: minmax(160px, 2fr) minmax(160px, 2fr) minmax(88px, 1fr); }}
    .stage-group {{ min-width: 0; display: grid; gap: 5px; }}
    .stage-group > strong {{ color: #526570; font-size: 10px; font-weight: 900; }}
    .stage-group-steps {{ display: grid; grid-template-columns: repeat(var(--stage-count, 1), minmax(74px, 1fr)); gap: 6px; }}
    .stage-step {{ min-width: 0; display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 2px 5px; align-items: center; padding: 8px; border: 1px solid #e2e9ea; border-radius: 11px; background: #f7f9f9; color: #6d7d85; font-size: 11px; font-weight: 800; }}
    .stage-step svg {{ width: 14px; height: 14px; }}
    .stage-step > span {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
    .stage-step small {{ grid-column: 1 / -1; color: inherit; font-size: 10px; font-weight: 700; }}
    .stage-step.active {{ border-color: #9bc8e4; background: #eaf6fd; color: #1f6f9e; }}
    .stage-step.complete {{ border-color: #bfe4cd; background: #ebf8f0; color: #247652; }}
    .legacy-progress {{ display: flex; align-items: center; gap: 8px; margin: 0; padding: 10px 12px; border-radius: 11px; background: #eef8f2; color: #247652; font-size: 12px; font-weight: 800; }}
    .legacy-progress svg {{ width: 17px; height: 17px; }}
    .conversation-head .stage-progress {{ margin-top: 2px; }}
    .report-practice-card, .completion-report-card {{ display: grid; gap: 14px; padding: 20px; border: 1px solid var(--line); border-radius: 18px; background: #fff; box-shadow: 0 12px 30px rgba(31,58,82,.06); }}
    .practice-facts, .report-observed-facts {{ display: flex; flex-wrap: wrap; gap: 12px; }}
    .practice-facts p {{ min-width: 150px; display: grid; gap: 3px; margin: 0; padding: 14px; border-radius: 14px; background: #f5f9f8; }}
    .practice-facts strong {{ font-size: 24px; }}
    .practice-facts span, .report-observed-facts {{ color: var(--muted); font-size: 12px; }}
    .completion-report-head {{ display: flex; justify-content: space-between; gap: 16px; align-items: flex-start; }}
    .completion-report-head h3 {{ margin: 7px 0 3px; font-size: 19px; }}
    .report-observed-facts span {{ padding: 7px 10px; border-radius: 10px; background: #f4f7f8; }}
    .route-preview .app-main main {{ width: 100%; height: 100dvh; margin: 0; padding: 10px; }}
    .route-preview .learning-workspace {{ grid-template-columns: var(--book-viewer-width, 520px) minmax(420px, 1fr); height: calc(100dvh - 20px); min-height: 0; max-height: none; align-items: start; }}
    .route-preview .book-viewer {{ width: var(--book-viewer-width, 520px); height: var(--book-viewer-height, 740px); align-self: start; }}
    .route-preview .book-page-stage {{ width: var(--book-page-width, 518px); height: var(--book-page-height, 684px); padding: 0; background: transparent; }}
    .route-preview .lesson-page-image {{ width: 100%; height: 100%; max-width: none; max-height: none; border: 0; box-shadow: none; }}
    .route-preview .conversation-panel {{ height: 100%; }}
    .phone-size-notice {{ display: none; }}
    @media (prefers-reduced-motion: reduce) {{
      .workspace-toolbar .icon-button {{ transition: none; }}
      .workspace-toolbar .icon-button:hover,
      .workspace-toolbar .icon-button:focus-visible,
      .workspace-toolbar .icon-button:active {{ transform: none; }}
    }}
    @media (min-width: 768px) and (max-width: 959px) {{
      .brand-line, .hero, .upload-grid, .classroom-grid, .classroom-runtime, .learning-workspace, .grid-2, .grid-3, .grid-4, .page-head, .workspace-index {{ grid-template-columns: 1fr; }}
      .brand-chip {{ width: fit-content; }}
      .app-status {{ width: fit-content; }}
      body {{ padding-bottom: 86px; }}
      .route-classroom main, .route-assessment main {{ width: min(100% - 20px, 760px); }}
      .route-classroom header, .route-assessment header {{ padding: 10px 14px; }}
      .route-classroom header nav, .route-assessment header nav {{ display: none; }}
      .route-classroom .brand-line, .route-assessment .brand-line {{ grid-template-columns: 1fr; }}
      .route-classroom .eyebrow, .route-assessment .eyebrow {{ margin-bottom: 2px; }}
      .route-classroom h1, .route-assessment h1 {{ font-size: 22px; }}
      .route-classroom .page-head, .route-assessment .page-head {{ padding: 4px 2px 8px; }}
      .learning-workspace {{ height: auto; max-height: none; min-height: 0; }}
      .book-viewer {{ height: 54vh; min-height: 420px; }}
      .conversation-panel {{ height: 72vh; min-height: 560px; }}
      .page-counter {{ min-width: 116px; font-size: 11px; }}
      .conversation-head {{ padding: 11px 12px; }}
      .conversation-title-row {{ align-items: center; }}
      .chat-bubble {{ max-width: 90%; }}
      .tablet-dock {{
        position: fixed;
        left: 10px;
        right: 10px;
        bottom: 10px;
        z-index: 20;
        display: grid;
        grid-template-columns: repeat(6, minmax(0, 1fr));
        gap: 4px;
        border: 1px solid rgba(31,58,82,.12);
        border-radius: 8px;
        background: rgba(255,255,255,.94);
        box-shadow: 0 18px 42px rgba(31,58,82,.22);
        padding: 8px;
      }}
      .route-classroom, .route-assessment {{ padding-bottom: 16px; }}
      .route-classroom .tablet-dock, .route-assessment .tablet-dock {{
        position: static;
        margin: 14px 10px 0;
      }}
      header {{ padding: 18px 16px 14px; }}
      header {{ padding: 0; }}
      .topbar {{ width: 100%; padding: 9px 10px; }}
      .brand-line {{ grid-template-columns: 1fr auto; gap: 8px; }}
      .route-classroom .brand-line, .route-assessment .brand-line {{ grid-template-columns: 1fr auto; }}
      .brand-home .eyebrow {{ display: none; }}
      .brand-home h1 {{ font-size: 17px; }}
      main {{ width: min(100% - 20px, 760px); }}
      .overview-grid, .workspace-grid, .filter-bar {{ grid-template-columns: 1fr; }}
      .workspace-card.primary {{ grid-template-columns: 1fr; min-height: 0; padding: 22px; }}
      .workspace-card.primary .feature-plate {{ width: 118px; height: 118px; border-radius: 28px; justify-self: start; }}
      .workspace-card.primary .feature-icon {{ width: 78px; height: 78px; }}
      .workspace-card.compact {{ grid-template-columns: 72px minmax(0, 1fr); }}
      .feature-plate.small {{ width: 64px; height: 64px; border-radius: 18px; }}
      .feature-plate.small .feature-icon {{ width: 46px; height: 46px; }}
      .speech-rate-row {{ grid-template-columns: 1fr auto; }}
      .speech-rate-row .button {{ grid-column: 1 / -1; }}
      .metric-row {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
      .metric-row div {{ padding: 9px 7px; }}
      .metric-row strong {{ font-size: 19px; }}
      .tablet-dock {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); }}
      .route-classroom .tablet-dock, .route-assessment .tablet-dock {{ display: none; }}
      body {{ padding-bottom: 0; }}
      .route-dashboard {{ padding-bottom: 86px; }}
      .app-shell {{ display: block; min-height: 100dvh; }}
      .app-sidebar {{
        position: sticky;
        top: 0;
        height: auto;
        min-height: 58px;
        display: grid;
        grid-template-columns: minmax(0, 1fr) auto;
        gap: 7px 10px;
        padding: 8px 10px;
        overflow: visible;
        border-right: 0;
        border-bottom: 1px solid var(--line);
        box-shadow: 0 8px 22px rgba(31,58,82,.06);
      }}
      .sidebar-top-row {{ min-width: 0; display: flex; align-items: center; gap: 8px; }}
      .app-sidebar:not([data-navigation-scope="dashboard"]) .sidebar-brand {{ display: none; }}
      .sidebar-brand {{ padding: 5px 3px; }}
      .sidebar-brand strong {{ font-size: 17px; }}
      .sidebar-caption {{ display: none; }}
      .sidebar-back {{ min-height: 42px; flex: 0 0 auto; padding: 8px 10px; }}
      .sidebar-back span {{ font-size: 13px; }}
      .sidebar-context {{ min-width: 0; padding: 8px 9px; background: transparent; }}
      .sidebar-context strong {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 16px; }}
      .sidebar-primary-nav {{ display: none; }}
      .sidebar-module-nav {{ grid-column: 1 / -1; display: flex; gap: 5px; overflow-x: auto; padding-top: 2px; }}
      .sidebar-module-nav a {{ min-height: 38px; flex: 0 0 auto; padding: 7px 10px; font-size: 13px; }}
      .route-classroom .sidebar-module-nav, .route-assessment .sidebar-module-nav {{ display: none; }}
      .sidebar-settings {{ grid-column: 2; grid-row: 1; width: 42px; height: 42px; margin: 0; padding: 0; justify-content: center; }}
      .sidebar-settings span {{ display: none; }}
      .app-main main {{ width: min(100% - 20px, 760px); margin: 14px auto 36px; }}
      .route-classroom .app-main main, .route-assessment .app-main main {{
        width: 100%;
        height: auto;
        min-height: calc(100dvh - 58px);
        margin: 0;
        padding: 8px;
      }}
      .route-classroom .learning-workspace, .route-assessment .learning-workspace {{
        grid-template-columns: 1fr;
        height: auto;
        min-height: 0;
      }}
      .route-classroom .book-viewer, .route-assessment .book-viewer {{
        width: var(--book-viewer-width, 100%);
        height: var(--book-viewer-height, auto);
        min-height: 0;
        max-width: 100%;
        justify-self: center;
      }}
      .route-classroom .book-page-stage, .route-assessment .book-page-stage {{
        width: var(--book-page-width, 100%);
        height: var(--book-page-height, auto);
        max-width: 100%;
      }}
      .route-classroom .conversation-panel, .route-assessment .conversation-panel {{ height: 72vh; min-height: 560px; }}
      .recent-upload-list {{ grid-template-columns: 1fr; }}
      .book-accordion > summary {{ grid-template-columns: 52px minmax(0, 1fr) 32px; }}
      .book-summary-progress {{ grid-column: 2 / 3; }}
      .book-chevron {{ grid-column: 3; grid-row: 1 / 3; }}
      .lesson-progress-card {{ grid-template-columns: 1fr; }}
      .lesson-action {{ justify-self: start; }}
      .route-preview .app-main main {{ width: 100%; height: auto; min-height: calc(100dvh - 58px); margin: 0; padding: 8px; }}
      .route-preview .learning-workspace {{ grid-template-columns: 1fr; height: auto; min-height: 0; }}
      .route-preview .book-viewer {{ width: var(--book-viewer-width, 100%); height: var(--book-viewer-height, auto); min-height: 0; max-width: 100%; justify-self: center; }}
      .route-preview .book-page-stage {{ width: var(--book-page-width, 100%); height: var(--book-page-height, auto); max-width: 100%; }}
      .route-preview .conversation-panel {{ height: 72vh; min-height: 560px; }}
    }}
    @media (min-width: 960px) and (max-width: 1179px) {{
      .app-shell {{ grid-template-columns: 140px minmax(0, 1fr); }}
      .app-sidebar {{ padding: 14px 9px; gap: 12px; }}
      .sidebar-brand {{ padding: 7px 5px 13px; }}
      .sidebar-brand strong {{ font-size: 17px; }}
      .sidebar-caption {{ padding: 0 5px; font-size: 10px; }}
      .sidebar-primary-nav a, .sidebar-module-nav a {{ min-height: 44px; padding: 9px 8px; font-size: 13px; }}
      .sidebar-settings {{ padding: 10px 8px; font-size: 13px; }}
      .app-main main {{ width: min(100% - 20px, 1040px); }}
      .route-classroom .app-main main, .route-assessment .app-main main {{
        width: 100%;
        height: 100dvh;
        margin: 0;
        padding: 8px;
      }}
      .route-classroom .learning-workspace, .route-assessment .learning-workspace {{
        grid-template-columns: var(--book-viewer-width, 430px) minmax(360px, 1fr);
        height: calc(100dvh - 16px);
      }}
      .lesson-progress-card {{ grid-template-columns: 82px minmax(180px, 1fr) auto; }}
      .lesson-progress-card .stage-progress {{ grid-column: 1 / -1; }}
      .route-preview .app-main main {{ width: 100%; height: 100dvh; margin: 0; padding: 8px; }}
      .route-preview .learning-workspace {{ grid-template-columns: var(--book-viewer-width, 430px) minmax(360px, 1fr); height: calc(100dvh - 16px); }}
    }}
    @media (max-width: 767px) {{
      body {{ min-height: 100dvh; padding: 0; background: #f4f7f8; }}
      .app-shell, .tablet-dock {{ display: none; }}
      .phone-size-notice {{
        min-height: 100dvh;
        display: grid;
        place-content: center;
        justify-items: center;
        gap: 12px;
        padding: 28px;
        text-align: center;
      }}
      .phone-size-notice .feature-plate {{ width: 96px; height: 96px; border-radius: 26px; }}
      .phone-size-notice .feature-icon {{ width: 66px; height: 66px; }}
      .phone-size-notice h1 {{ margin: 4px 0 0; color: var(--deep); font-size: 25px; }}
      .phone-size-notice p {{ max-width: 320px; margin: 0; color: var(--muted); font-size: 15px; line-height: 1.7; }}
    }}
  </style>
</head>
<body class="{route_class}">
  <section class="phone-size-notice" role="status" aria-label="设备提示">
    <span class="feature-plate">{feature_icon("textbook")}</span>
    <h1>请使用平板或电脑</h1>
    <p>教材和一对一课堂需要更大的显示空间，手机屏幕暂不提供缩小版课堂。</p>
  </section>
  <div class="app-shell">
    {sidebar}
    <div class="app-main">
      <main>
        {content}
      </main>
    </div>
  </div>
  {_render_tablet_dock(path)}
  {_render_classroom_script()}
</body>
</html>"""


def _render_classroom_script() -> str:
    return """
  <script>
    const lessonConversation = {
      history: [],
      sessionId: "",
      currentPage: 1,
      questionNumber: 0,
      busy: false,
      lastTeacherText: ""
    };

    function workspaceText(root, chinese, english) {
      return root.dataset.uiLanguage === "en" ? english : chinese;
    }

    function lessonStageUrl(root, stageKind, sessionId) {
      const routes = {
        preview_guide: "/classroom",
        content_explanation: "/classroom",
        textbook_exercise: "/assessment",
        ai_exercise: "/assessment",
        learning_report: "/reports"
      };
      const route = routes[stageKind];
      if (!route) return "";
      const url = new URL(route, window.location.origin);
      url.searchParams.set("book", root.dataset.bookId || "");
      url.searchParams.set("lesson", root.dataset.lessonId || "");
      if (stageKind !== "learning_report") url.searchParams.set("stage", stageKind);
      if (sessionId) url.searchParams.set("session", sessionId);
      return url.pathname + url.search;
    }

    function updatePage(pageNumber) {
      const root = document.querySelector(".learning-workspace");
      const image = document.getElementById("lessonPageImage");
      if (!root || !image) return;
      const pageCount = Number(root.dataset.pageCount || "1");
      const pageStart = Number(root.dataset.pageStart || "1");
      const page = Math.min(Math.max(Number(pageNumber) || 1, 1), pageCount);
      const loading = document.getElementById("pageLoadingStatus");
      lessonConversation.currentPage = page;
      if (loading) loading.hidden = false;
      image.setAttribute("src", (image.dataset.baseUrl || "") + "/" + page + ".png");
      image.setAttribute("alt", workspaceText(root, "教材第" + (pageStart + page - 1) + "页", "Textbook page " + (pageStart + page - 1)));
      const counter = document.getElementById("activePdfPage");
      if (counter) {
        counter.textContent = workspaceText(
          root,
          "教材第 " + (pageStart + page - 1) + " 页 · 本课 " + page + "/" + pageCount,
          "Textbook " + (pageStart + page - 1) + " · Lesson " + page + "/" + pageCount
        );
      }
      const previous = document.getElementById("previousPageButton");
      const next = document.getElementById("nextPageButton");
      if (previous) previous.disabled = page <= 1;
      if (next) next.disabled = page >= pageCount;
    }

    let bookFitFrame = 0;

    function fitBookViewer() {
      const root = document.querySelector(".learning-workspace");
      const viewer = document.querySelector(".book-viewer");
      const image = document.getElementById("lessonPageImage");
      if (!root || !viewer || !image || !image.naturalWidth || !image.naturalHeight) return;
      const compactLayout = window.matchMedia("(max-width: 959px)").matches;
      const tabletLayout = window.matchMedia("(max-width: 1179px)").matches;
      const style = window.getComputedStyle(root);
      const gap = Number.parseFloat(style.columnGap || style.gap) || 12;
      const availableWidth = compactLayout
        ? Math.max(240, root.clientWidth - 2)
        : Math.max(240, root.clientWidth - (tabletLayout ? 360 : 420) - gap - 4);
      const availableHeight = compactLayout
        ? Number.POSITIVE_INFINITY
        : Math.max(320, root.clientHeight - 2);
      const scale = Math.min(1, availableWidth / image.naturalWidth, availableHeight / image.naturalHeight);
      const pageWidth = Math.max(1, Math.floor(image.naturalWidth * scale));
      const pageHeight = Math.max(1, Math.floor(image.naturalHeight * scale));
      root.style.setProperty("--book-page-width", pageWidth + "px");
      root.style.setProperty("--book-page-height", pageHeight + "px");
      root.style.setProperty("--book-viewer-width", pageWidth + 2 + "px");
      root.style.setProperty("--book-viewer-height", pageHeight + 2 + "px");
    }

    function scheduleBookViewerFit() {
      window.cancelAnimationFrame(bookFitFrame);
      bookFitFrame = window.requestAnimationFrame(fitBookViewer);
    }

    function appendConversationMessage(role, message, pending = false) {
      const root = document.querySelector(".learning-workspace");
      const thread = document.getElementById("conversationThread");
      if (!root || !thread) return null;
      const row = document.createElement("div");
      row.className = "chat-row " + role;
      const bubble = document.createElement("div");
      bubble.className = "chat-bubble" + (pending ? " pending" : "");
      bubble.textContent = message;
      if (role === "teacher") {
        const avatar = document.createElement("span");
        avatar.className = "chat-avatar";
        avatar.textContent = workspaceText(root, "师", "T");
        row.appendChild(avatar);
        row.appendChild(bubble);
      } else {
        row.appendChild(bubble);
      }
      thread.appendChild(row);
      thread.scrollTop = thread.scrollHeight;
      return bubble;
    }

    const SPEECH_RATE_STORAGE_KEY = "stu.speechRate";
    const AUTO_READ_STORAGE_KEY = "stu.autoRead";

    function clampSpeechRate(value) {
      const rate = Number(value);
      if (!Number.isFinite(rate)) return 0.9;
      return Math.min(1.25, Math.max(0.75, rate));
    }

    function getSpeechRate(root = null) {
      try {
        const storedRate = window.localStorage.getItem(SPEECH_RATE_STORAGE_KEY);
        if (storedRate !== null) return clampSpeechRate(storedRate);
      } catch (error) {
        // Browser privacy settings may disable local storage.
      }
      return root && root.dataset.uiLanguage === "en" ? 0.94 : 0.9;
    }

    function storeSpeechRate(value) {
      const rate = clampSpeechRate(value);
      try {
        window.localStorage.setItem(SPEECH_RATE_STORAGE_KEY, String(rate));
      } catch (error) {
        // Keep the setting usable for the current page when storage is unavailable.
      }
      return rate;
    }

    function getAutoReadEnabled() {
      try {
        return window.localStorage.getItem(AUTO_READ_STORAGE_KEY) !== "false";
      } catch (error) {
        return true;
      }
    }

    function storeAutoReadEnabled(enabled) {
      try {
        window.localStorage.setItem(AUTO_READ_STORAGE_KEY, enabled ? "true" : "false");
      } catch (error) {
        // Keep the selected state for the current settings page when storage is unavailable.
      }
      return enabled;
    }

    function setupSpeechRateSettings() {
      const input = document.getElementById("speechRateInput");
      const output = document.getElementById("speechRateValue");
      const preview = document.getElementById("speechRatePreviewButton");
      const status = document.getElementById("speechRateStatus");
      const autoRead = document.getElementById("autoReadSetting");
      const autoReadStatus = document.getElementById("autoReadStatus");
      if (!input && !autoRead) return;
      if (autoRead) {
        autoRead.checked = getAutoReadEnabled();
        autoRead.addEventListener("change", () => {
          const enabled = storeAutoReadEnabled(autoRead.checked);
          if (autoReadStatus) autoReadStatus.textContent = enabled ? "已开启自动朗读。" : "已关闭自动朗读，可在课堂手动重播。";
        });
      }
      if (!input) return;
      const updateDisplay = (rate) => {
        input.value = rate.toFixed(2);
        if (output) output.textContent = rate.toFixed(2) + "×";
      };
      updateDisplay(getSpeechRate());
      input.addEventListener("input", () => {
        const rate = storeSpeechRate(input.value);
        updateDisplay(rate);
        if (status) status.textContent = "已保存，课堂自动朗读和重播会使用这个语速。";
      });
      if (preview) {
        preview.addEventListener("click", () => {
          if (!("speechSynthesis" in window)) {
            if (status) status.textContent = "当前浏览器不支持语音试听。";
            return;
          }
          window.speechSynthesis.cancel();
          const utterance = new SpeechSynthesisUtterance(preview.dataset.previewText || "你好，我们开始今天的学习。 ");
          utterance.lang = "zh-CN";
          utterance.rate = getSpeechRate();
          window.speechSynthesis.speak(utterance);
          if (status) status.textContent = "正在试听当前语速。";
        });
      }
    }

    function readTeacherReply(text) {
      const root = document.querySelector(".learning-workspace");
      const status = document.getElementById("conversationStatus");
      if (!root || !text) return;
      if (!("speechSynthesis" in window)) {
        if (status) status.textContent = workspaceText(root, "当前浏览器不支持语音朗读。", "Speech playback is unavailable in this browser.");
        return;
      }
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = root.dataset.speechLanguage || "zh-CN";
      utterance.rate = getSpeechRate(root);
      window.speechSynthesis.speak(utterance);
    }

    function startVoiceInput() {
      const root = document.querySelector(".learning-workspace");
      const status = document.getElementById("conversationStatus");
      const input = document.getElementById("studentTextInput");
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!root || !input) return;
      if (!SpeechRecognition) {
        if (status) status.textContent = workspaceText(root, "当前浏览器不支持语音输入，请使用键盘回答。", "Voice input is unavailable. Please type your answer.");
        return;
      }
      const recognition = new SpeechRecognition();
      recognition.lang = root.dataset.speechLanguage || "zh-CN";
      recognition.continuous = false;
      recognition.interimResults = false;
      if (status) status.textContent = workspaceText(root, "正在听，请开始回答……", "Listening...");
      recognition.onresult = (event) => {
        input.value = event.results[0][0].transcript;
        input.focus();
        if (status) status.textContent = workspaceText(root, "已识别，可以检查后发送。", "Voice answer ready. Review it, then send.");
      };
      recognition.onerror = () => {
        if (status) status.textContent = workspaceText(root, "语音输入失败，请再试一次或使用键盘。", "Voice input failed. Try again or type your answer.");
      };
      recognition.start();
    }

    let activeReadingRecorder = null;

    function renderReadingTask(task) {
      const thread = document.getElementById("conversationThread");
      if (!thread || !task || !task.reading_task_id || !task.target_text) return;
      if (thread.querySelector('[data-reading-id="' + task.reading_task_id + '"]')) return;
      const card = document.createElement("section");
      card.className = "reading-card";
      card.dataset.readingTaskId = task.reading_task_id;
      const title = document.createElement("h3");
      title.textContent = "朗读任务 · 内容匹配";
      const note = document.createElement("p");
      note.className = "meta";
      note.textContent = "先听或自己读，再用文字识别检查是否读到原文内容。结果只比较字词和顺序。";
      const target = document.createElement("div");
      target.className = "reading-target";
      target.textContent = task.target_text;
      const actions = document.createElement("div");
      actions.className = "reading-actions";
      const listen = document.createElement("button");
      listen.className = "button secondary";
      listen.type = "button";
      listen.textContent = "听示范";
      listen.addEventListener("click", () => readTeacherReply(task.target_text));
      const browser = document.createElement("button");
      browser.className = "button";
      browser.type = "button";
      browser.textContent = "开始朗读识别";
      browser.addEventListener("click", () => startReadingRecognition(task, card));
      const precise = document.createElement("button");
      precise.className = "button alt";
      precise.type = "button";
      precise.textContent = "精确识别（消耗 API 额度）";
      precise.addEventListener("click", () => togglePreciseReading(task, card, precise));
      actions.append(listen, browser, precise);
      const privacy = document.createElement("p");
      privacy.className = "meta";
      privacy.textContent = "优先尝试设备端识别；部分浏览器可能使用浏览器厂商的语音服务。精确识别只在主动点击时发送本次短音频。";
      const result = document.createElement("div");
      result.className = "reading-result";
      result.hidden = true;
      card.append(title, note, target, actions, privacy, result);
      thread.appendChild(card);
      thread.scrollTop = thread.scrollHeight;
    }

    function startReadingRecognition(task, card) {
      const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
      const result = card.querySelector(".reading-result");
      if (!SpeechRecognition) {
        showReadingMessage(result, "当前浏览器不支持朗读识别，可使用精确识别或继续预习。", []);
        return;
      }
      const recognition = new SpeechRecognition();
      recognition.lang = task.language || "zh-CN";
      recognition.continuous = false;
      recognition.interimResults = false;
      if ("processLocally" in recognition) recognition.processLocally = true;
      showReadingMessage(result, "正在听，请开始朗读……", []);
      recognition.onresult = (event) => {
        const item = event.results[0][0];
        submitReadingTranscript(task, item.transcript || "", item.confidence, card);
      };
      recognition.onerror = () => {
        showReadingMessage(result, "这次没有识别清楚，不会据此判断漏读。可以再读一次。", []);
      };
      recognition.start();
    }

    async function submitReadingTranscript(task, transcript, confidence, card) {
      const result = card.querySelector(".reading-result");
      showReadingMessage(result, "正在进行内容匹配……", []);
      try {
        const response = await fetch("/api/reading/attempt", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({
            reading_task_id: task.reading_task_id,
            transcript: transcript,
            transcript_confidence: Number.isFinite(confidence) ? confidence : null
          })
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.message || "内容匹配失败");
        renderReadingResult(result, data.result);
      } catch (error) {
        showReadingMessage(result, "内容匹配暂不可用，请再试一次或继续预习。", []);
      }
    }

    async function togglePreciseReading(task, card, button) {
      const result = card.querySelector(".reading-result");
      if (activeReadingRecorder) {
        activeReadingRecorder.stop();
        button.disabled = true;
        return;
      }
      if (!navigator.mediaDevices || !window.MediaRecorder) {
        showReadingMessage(result, "当前浏览器不能录制短音频，请使用普通朗读识别。", []);
        return;
      }
      try {
        const stream = await navigator.mediaDevices.getUserMedia({audio: true});
        const chunks = [];
        const recorder = new MediaRecorder(stream);
        activeReadingRecorder = recorder;
        button.textContent = "停止并识别";
        recorder.ondataavailable = (event) => {
          if (event.data && event.data.size) chunks.push(event.data);
        };
        recorder.onstop = async () => {
          activeReadingRecorder = null;
          stream.getTracks().forEach((track) => track.stop());
          button.disabled = false;
          button.textContent = "精确识别（消耗 API 额度）";
          const mime = recorder.mimeType || "audio/webm";
          const blob = new Blob(chunks, {type: mime});
          const form = new FormData();
          form.append("reading_task_id", task.reading_task_id);
          let audioFilename = "reading.webm";
          if (mime.includes("ogg")) audioFilename = "reading.ogg";
          else if (mime.includes("mp4")) audioFilename = "reading.m4a";
          else if (mime.includes("mpeg")) audioFilename = "reading.mp3";
          else if (mime.includes("wav")) audioFilename = "reading.wav";
          form.append("audio", blob, audioFilename);
          showReadingMessage(result, "正在使用 API 转写并进行内容匹配……", []);
          try {
            const response = await fetch("/api/reading/attempt", {method: "POST", body: form});
            const data = await response.json();
            if (!response.ok) throw new Error(data.message || "精确识别失败");
            renderReadingResult(result, data.result);
          } catch (error) {
            showReadingMessage(result, "精确识别暂不可用，请检查 API 设置或稍后重试。", []);
          }
        };
        recorder.start();
        showReadingMessage(result, "正在录音，读完后点击“停止并识别”。", []);
        window.setTimeout(() => {
          if (activeReadingRecorder === recorder && recorder.state === "recording") recorder.stop();
        }, 30000);
      } catch (error) {
        showReadingMessage(result, "没有获得麦克风权限，音频未发送。", []);
      }
    }

    function renderReadingResult(container, result) {
      const transcript = result && result.transcript ? "读到的内容：" + result.transcript : "没有获得可靠转写。";
      const differences = result && Array.isArray(result.differences) ? result.differences : [];
      const heading = result && result.match_status === "low_confidence"
        ? "这次识别不够清楚，不判断漏读。"
        : differences.length ? "可以重点再读这些片段：" : "本次读到的内容与原文顺序基本一致。";
      showReadingMessage(container, transcript + "\\n" + heading, differences);
    }

    function showReadingMessage(container, message, differences) {
      if (!container) return;
      container.hidden = false;
      container.replaceChildren();
      const text = document.createElement("p");
      text.textContent = message;
      container.appendChild(text);
      if (differences && differences.length) {
        const list = document.createElement("ul");
        differences.forEach((item) => {
          const row = document.createElement("li");
          row.textContent = item;
          list.appendChild(row);
        });
        container.appendChild(list);
      }
    }

    async function sendTutorTurn(initialTurn = false) {
      const root = document.querySelector(".learning-workspace");
      const input = document.getElementById("studentTextInput");
      const status = document.getElementById("conversationStatus");
      const sendButton = document.getElementById("sendTutorTurnButton");
      if (!root || !input || lessonConversation.busy) return;
      const answer = initialTurn ? "" : input.value.trim();
      if (!initialTurn && !answer) {
        if (status) status.textContent = workspaceText(root, "请先写下你的回答。", "Please enter your answer first.");
        input.focus();
        return;
      }

      if (!initialTurn) {
        appendConversationMessage("student", answer);
        lessonConversation.history.push({role: "student", text: answer});
        input.value = "";
      }
      lessonConversation.busy = true;
      if (sendButton) sendButton.disabled = true;
      const pending = appendConversationMessage(
        "teacher",
        workspaceText(root, "老师正在结合教材思考……", "The teacher is reading the textbook..."),
        true
      );
      if (status) status.textContent = workspaceText(root, "正在生成下一步引导……", "Preparing the next question...");
      lessonConversation.questionNumber += 1;

      const payload = {
        book_id: root.dataset.bookId || "",
        session_id: lessonConversation.sessionId || root.dataset.sessionId || "",
        lesson_id: root.dataset.lessonId || "",
        lesson_title: root.dataset.lessonTitle || "",
        subject: root.dataset.subject || "",
        lesson_mode: root.dataset.lessonMode || "teaching",
        stage_id: root.dataset.stageId || "",
        stage_kind: root.dataset.stageKind || "preview_guide",
        stage_title: root.dataset.stageTitle || "",
        stage_goal: root.dataset.stageGoal || "",
        learner_action: root.dataset.learnerAction || "",
        question_source: root.dataset.questionSource || "lesson_pdf",
        visible_local_page: lessonConversation.currentPage,
        page_count: Number(root.dataset.pageCount || "1"),
        question_id: (root.dataset.stageKind || "preview_guide") + "-" + lessonConversation.questionNumber,
        conversation_history: lessonConversation.history.slice(-16),
        student_message: answer
      };

      try {
        const response = await fetch("/api/tutor/respond", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify(payload)
        });
        const data = await response.json();
        if (data.conversation_available === false) {
          if (pending) pending.closest(".chat-row")?.remove();
          if (!initialTurn && lessonConversation.history.at(-1)?.role === "student") lessonConversation.history.pop();
          if (!initialTurn) document.querySelector(".chat-row.student:last-of-type")?.remove();
          if (!initialTurn) input.value = answer;
          root.dataset.conversationAvailable = "false";
          input.disabled = true;
          if (sendButton) sendButton.disabled = true;
          const voiceButton = document.getElementById("voiceInputButton");
          const retryButton = document.getElementById("retryTutorConnectionButton");
          const settingsLink = document.getElementById("tutorSettingsLink");
          if (voiceButton) voiceButton.disabled = true;
          if (retryButton) retryButton.hidden = false;
          if (settingsLink) settingsLink.hidden = false;
          if (status) status.textContent = data.status === "quota_limited"
            ? workspaceText(root, "API 计费或额度不可用，对话已停用。", "API billing or quota is unavailable. Conversation is disabled.")
            : workspaceText(root, "API 未连接，对话已停用。", "The API is not connected. Conversation is disabled.");
          return;
        }
        if (!response.ok) throw new Error(data.message || response.statusText);
        if (data.session_id) {
          lessonConversation.sessionId = data.session_id;
          root.dataset.sessionId = data.session_id;
          const url = new URL(window.location.href);
          url.searchParams.set("session", data.session_id);
          window.history.replaceState({}, "", url);
        }
        root.dataset.conversationAvailable = "true";
        const teacherReply = data.reply;
        if (pending) {
          pending.textContent = teacherReply;
          pending.classList.remove("pending");
        }
        lessonConversation.lastTeacherText = teacherReply;
        lessonConversation.history.push({role: "teacher", text: teacherReply});
        const activeStage = document.querySelector('.stage-step[data-stage-kind="' + (root.dataset.stageKind || "") + '"]');
        if (activeStage && !activeStage.classList.contains("complete")) {
          activeStage.classList.remove("not_started");
          activeStage.classList.add(data.stage_complete ? "complete" : "active");
          const stageStatus = activeStage.querySelector("small");
          if (stageStatus) stageStatus.textContent = data.stage_complete ? "已完成" : "进行中";
        }
        if (data.page_number) updatePage(data.page_number);
        if (data.reading_task) renderReadingTask(data.reading_task);
        if (data.mistake_recorded) {
          appendConversationMessage("teacher", workspaceText(root, "这道错题已记入独立错题本，订正后可以再回来复习。", "This incorrect answer has been added to the separate mistake book."));
        }
        if (status) status.textContent = workspaceText(root, "等待你的回答", "Waiting for your answer");
        if (getAutoReadEnabled()) readTeacherReply(teacherReply);
        if (data.stage_complete) {
          const nextStage = data.next_stage_kind || "";
          if (status) status.textContent = workspaceText(root, "本环节已完成，正在保存学习进度……", "This stage is complete. Saving progress...");
          const destination = data.lesson_complete
            ? (root.dataset.reportUrl || "/reports")
            : lessonStageUrl(root, nextStage, data.session_id || lessonConversation.sessionId);
          if (destination) window.setTimeout(() => window.location.assign(destination), 1400);
        }
      } catch (error) {
        if (pending) pending.closest(".chat-row")?.remove();
        if (!initialTurn && lessonConversation.history.at(-1)?.role === "student") lessonConversation.history.pop();
        if (!initialTurn) document.querySelector(".chat-row.student:last-of-type")?.remove();
        if (!initialTurn) input.value = answer;
        root.dataset.conversationAvailable = "false";
        input.disabled = true;
        const voiceButton = document.getElementById("voiceInputButton");
        if (voiceButton) voiceButton.disabled = true;
        if (sendButton) sendButton.disabled = true;
        if (status) status.textContent = workspaceText(root, "API 连接失败，对话已停用。", "API connection failed. Conversation is disabled.");
        const retryButton = document.getElementById("retryTutorConnectionButton");
        const settingsLink = document.getElementById("tutorSettingsLink");
        if (retryButton) retryButton.hidden = false;
        if (settingsLink) settingsLink.hidden = false;
      } finally {
        lessonConversation.busy = false;
        if (sendButton && root.dataset.conversationAvailable !== "false") sendButton.disabled = false;
        const thread = document.getElementById("conversationThread");
        if (thread) thread.scrollTop = thread.scrollHeight;
      }
    }

    function setupTextbookDropUpload() {
      const form = document.getElementById("textbookUploadForm");
      const dropZone = document.getElementById("textbookDropZone");
      const input = document.getElementById("textbookFileInput");
      const clearButton = document.getElementById("clearTextbookFile");
      const filePanel = document.getElementById("selectedTextbookFile");
      const fileName = document.getElementById("selectedTextbookName");
      const fileSize = document.getElementById("selectedTextbookSize");
      const status = document.getElementById("textbookUploadStatus");
      const submit = document.getElementById("textbookUploadButton");
      if (!form || !dropZone || !input || !submit) return;
      const acceptedExtensions = new Set(["pdf", "txt", "md", "doc", "docx"]);
      const maxBytes = 25 * 1024 * 1024;

      const setStatus = (message, invalid = false) => {
        if (!status) return;
        status.textContent = message;
        status.classList.toggle("invalid", invalid);
      };
      const clearFile = () => {
        input.value = "";
        submit.disabled = true;
        if (filePanel) filePanel.hidden = true;
        setStatus("请选择一本教材后再上传。");
      };
      const acceptFile = (file) => {
        const extension = (file.name.split(".").pop() || "").toLowerCase();
        if (!acceptedExtensions.has(extension)) {
          clearFile();
          setStatus("文件格式不支持，请选择 PDF、TXT、MD、DOC 或 DOCX。", true);
          return;
        }
        if (file.size > maxBytes) {
          clearFile();
          setStatus("文件超过 25 MB，请选择更小的教材文件。", true);
          return;
        }
        const transfer = new DataTransfer();
        transfer.items.add(file);
        input.files = transfer.files;
        if (fileName) fileName.textContent = file.name;
        if (fileSize) fileSize.textContent = (file.size / 1024 / 1024).toFixed(2) + " MB";
        if (filePanel) filePanel.hidden = false;
        submit.disabled = false;
        setStatus("教材已选择，确认备注后点击上传教材。");
      };

      input.addEventListener("change", () => {
        if (input.files && input.files.length === 1) acceptFile(input.files[0]);
        else clearFile();
      });
      dropZone.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          input.click();
        }
      });
      ["dragenter", "dragover"].forEach((name) => dropZone.addEventListener(name, (event) => {
        event.preventDefault();
        dropZone.classList.add("drag-active");
      }));
      ["dragleave", "drop"].forEach((name) => dropZone.addEventListener(name, (event) => {
        event.preventDefault();
        dropZone.classList.remove("drag-active");
      }));
      dropZone.addEventListener("drop", (event) => {
        const files = event.dataTransfer && event.dataTransfer.files;
        if (!files || files.length !== 1) {
          clearFile();
          setStatus("一次只能上传一本教材。", true);
          return;
        }
        acceptFile(files[0]);
      });
      if (clearButton) clearButton.addEventListener("click", clearFile);
      form.addEventListener("submit", () => {
        submit.disabled = true;
        submit.textContent = "正在上传并整理……";
        setStatus("正在保存教材并分析课程目录，请保持页面打开。");
      });
    }

    document.addEventListener("DOMContentLoaded", () => {
      setupSpeechRateSettings();
      setupTextbookDropUpload();
      const root = document.querySelector(".learning-workspace");
      if (!root) return;
      lessonConversation.sessionId = root.dataset.sessionId || "";
      lessonConversation.currentPage = Number(root.dataset.initialPage || "1");
      document.querySelectorAll("#conversationThread .chat-row[data-role]").forEach((row) => {
        const bubble = row.querySelector(".chat-bubble");
        if (!bubble) return;
        lessonConversation.history.push({role: row.dataset.role, text: bubble.textContent || ""});
        if (row.dataset.role === "teacher") {
          lessonConversation.lastTeacherText = bubble.textContent || "";
          lessonConversation.questionNumber += 1;
        }
      });
      const image = document.getElementById("lessonPageImage");
      const loading = document.getElementById("pageLoadingStatus");
      if (image) {
        image.addEventListener("load", () => {
          if (loading) loading.hidden = true;
          scheduleBookViewerFit();
        });
        image.addEventListener("error", () => {
          if (loading) loading.textContent = workspaceText(root, "本页加载失败", "Page failed to load");
        });
      }
      updatePage(lessonConversation.currentPage);
      if (image && image.complete) scheduleBookViewerFit();
      if ("ResizeObserver" in window) {
        const observer = new ResizeObserver(scheduleBookViewerFit);
        observer.observe(root);
      } else {
        window.addEventListener("resize", scheduleBookViewerFit);
      }
      const previous = document.getElementById("previousPageButton");
      const next = document.getElementById("nextPageButton");
      const voice = document.getElementById("voiceInputButton");
      const replay = document.getElementById("replayTeacherButton");
      const send = document.getElementById("sendTutorTurnButton");
      const retry = document.getElementById("retryTutorConnectionButton");
      const input = document.getElementById("studentTextInput");
      if (previous) previous.addEventListener("click", () => updatePage(lessonConversation.currentPage - 1));
      if (next) next.addEventListener("click", () => updatePage(lessonConversation.currentPage + 1));
      if (voice) voice.addEventListener("click", startVoiceInput);
      if (replay) replay.addEventListener("click", () => readTeacherReply(lessonConversation.lastTeacherText));
      if (send) send.addEventListener("click", () => sendTutorTurn(false));
      if (retry) retry.addEventListener("click", () => {
        root.dataset.conversationAvailable = "true";
        if (input) input.disabled = false;
        retry.hidden = true;
        sendTutorTurn(true);
      });
      if (input) input.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.shiftKey) {
          event.preventDefault();
          sendTutorTurn(false);
        }
      });
      if (!lessonConversation.history.length) sendTutorTurn(true);
    });
  </script>
    """


def _render_dashboard(model: dict[str, object]) -> str:
    summary: dict[str, object] = model["dashboard"]  # type: ignore[assignment]
    recent = summary.get("recent_session")
    session_label = "暂无课程"
    session_href = "/courses"
    if isinstance(recent, dict):
        session_label = str(recent.get("lesson_title") or "继续上次课程")
        session_href = (
            f"/classroom?book={quote(str(recent.get('textbook_id') or ''))}"
            f"&lesson={quote(str(recent.get('lesson_id') or ''))}&session={quote(str(recent.get('session_id') or ''))}"
        )
    return f"""
    <section class="section-title">
      <div><h2>今天想从哪里开始？</h2><p>教学最常用，其次是错题复习，最后是试卷分析。</p></div>
    </section>
    <section class="workspace-index" aria-label="学习模块索引">
      <article class="workspace-card primary learning">
        <div class="workspace-card-copy">
          <span class="tag">使用频率最高</span>
          <h3>教学</h3>
          <p>选择教材和课程，进入一对一课堂；老师逐题引导，教材同步翻页和朗读。</p>
          <div class="metric-row"><div><strong>{summary['textbook_count']}</strong><span>教材</span></div><div><strong>{'1' if recent else '0'}</strong><span>可续课程</span></div><div><strong>{model['mastery']['answer_count']}</strong><span>已保存回答</span></div></div>
          <div><a class="button" href="{escape(session_href, quote=True)}">{escape(session_label)}</a></div>
        </div>
        <div class="feature-plate">{feature_icon('teaching', '教学')}</div>
      </article>
      <div class="workspace-side-stack">
        <article class="workspace-card compact mistake">
          <div class="feature-plate small">{feature_icon('wrong_book', '错题本')}</div>
          <div class="workspace-card-copy"><h3>错题本</h3><p class="meta">今日待复习 {summary['due_mistake_count']} 道，已掌握 {summary['mastered_mistake_count']} 道。</p><a href="/review">开始今日复习</a></div>
        </article>
        <article class="workspace-card compact exam">
          <div class="feature-plate small">{feature_icon('exam', '试卷分析')}</div>
          <div class="workspace-card-copy"><h3>试卷分析</h3><p class="meta">已分析 {summary['analyzed_exam_count']} 份试卷，形成 {summary['weight_count']} 个重点章节。</p><a href="/exam-papers">打开试卷库</a></div>
        </article>
      </div>
    </section>
    """


def _workspace_active(path: str, root: str) -> bool:
    groups = {
        "/exam-analysis": {"/exam-analysis", "/exam-papers", "/exam-paper", "/exam-weights"},
        "/wrong-book": {"/wrong-book", "/mistakes", "/mistake", "/review"},
        "/learning": {"/learning", "/textbooks", "/courses", "/preview", "/classroom", "/assessment", "/reports"},
    }
    return path in groups[root]


def _workspace_root(path: str) -> str | None:
    for root in WORKSPACE_NAV_ITEMS:
        if _workspace_active(path, root):
            return root
    return None


def _parent_href(path: str, query: dict[str, list[str]]) -> str | None:
    parent = PARENT_ROUTES.get(path)
    if parent is None:
        return None
    if path not in {"/assessment", "/reports"}:
        return parent
    pairs = []
    for name in ("book", "lesson"):
        value = query.get(name, [""])[0]
        if value:
            pairs.append(f"{name}={quote(value)}")
    parent_stage = "content_explanation" if path == "/assessment" else "ai_exercise"
    pairs.append(f"stage={parent_stage}")
    return parent + "?" + "&".join(pairs)


def _render_sidebar(path: str, query: dict[str, list[str]]) -> str:
    root = _workspace_root(path)
    workspace_meta = {href: (icon_name, title) for href, icon_name, title in PRIMARY_WORKSPACES}
    back_href = _parent_href(path, query)
    back_link = (
        f"<a class='sidebar-back' href='{escape(back_href, quote=True)}'>{icon('arrow')}<span>返回上一级</span></a>"
        if back_href
        else ""
    )

    if path == "/dashboard":
        context = '<p class="sidebar-caption">功能索引</p>'
        navigation = "".join(
            f"<a class='sidebar-primary-link' href='{DASHBOARD_ENTRY_ROUTES.get(href, href)}'>{icon(icon_name)}<span>{escape(title)}</span></a>"
            for href, icon_name, title in PRIMARY_WORKSPACES
        )
        navigation = f"<nav class='sidebar-primary-nav' aria-label='学习模块'>{navigation}</nav>"
        scope = "dashboard"
    elif path == "/settings":
        context = f'<div class="sidebar-context">{icon("settings")}<strong>设置</strong></div>'
        navigation = ""
        scope = "settings"
    else:
        icon_name, title = workspace_meta[root or "/learning"]
        context = f'<div class="sidebar-context">{icon(icon_name)}<strong>{escape(title)}</strong></div>'
        links = "".join(
            f"<a class='{'active' if href == NAVIGATION_PARENT_ROUTES.get(path, path) else ''}' href='{href}'>{escape(label)}</a>"
            for href, label in WORKSPACE_NAV_ITEMS[root or "/learning"]
        )
        navigation = f"<nav class='sidebar-module-nav' aria-label='{escape(title)}功能'>{links}</nav>"
        scope = root or "/learning"

    settings_link = (
        ""
        if path == "/settings"
        else f'<a class="sidebar-settings" href="/settings" title="设置">{icon("settings")}<span>设置</span></a>'
    )
    return f"""
    <aside class="app-sidebar" aria-label="应用导航" data-navigation-scope="{escape(scope, quote=True)}">
      <div class="sidebar-top-row">
        <a class="sidebar-brand" href="/dashboard"><span>STU</span><strong>学习舱</strong></a>
        {back_link}
        {context}
      </div>
      {navigation}
      {settings_link}
    </aside>
    """


def _render_tablet_dock(current_path: str) -> str:
    if current_path != "/dashboard":
        return ""
    dock_items = [
        ("/learning", "teaching", "教学"),
        ("/review", "wrong_book", "错题本"),
        ("/exam-papers", "exam", "试卷分析"),
        ("/settings", "settings", "设置"),
    ]
    links = []
    for href, icon_name, label in dock_items:
        root = {"/review": "/wrong-book", "/exam-papers": "/exam-analysis"}.get(href, href)
        active = current_path == href if href == "/settings" else _workspace_active(current_path, root)
        links.append(
            f"<a class='{'active' if active else ''}' href='{href}'>"
            f"<span class='dock-dot'>{feature_icon(icon_name)}</span><span>{label}</span></a>"
        )
    return (
        "<div class='tablet-dock' aria-label='tablet navigation'>"
        + "".join(links)
        + "</div>"
    )


def _page_head(_step: int, title: str, description: str, action_href: str | None = None, action_label: str = "") -> str:
    action = (
        f"<a class='button' href='{escape(action_href, quote=True)}'>{escape(action_label)}</a>"
        if action_href
        else ""
    )
    return f"""
    <section class="page-head">
      <div>
        <span class="step-badge">教学</span>
        <h2>{escape(title)}</h2>
        <p class="meta">{escape(description)}</p>
      </div>
      <div>{action}</div>
    </section>
    """


def _module_head(title: str, description: str, action_href: str | None = None, action_label: str = "") -> str:
    action = (
        f"<a class='button' href='{escape(action_href, quote=True)}'>{escape(action_label)}</a>"
        if action_href
        else ""
    )
    return f"""
    <section class="page-head">
      <div>
        <span class="step-badge">独立模块</span>
        <h2>{escape(title)}</h2>
        <p class="meta">{escape(description)}</p>
      </div>
      <div>{action}</div>
    </section>
    """


def _render_textbooks(model: dict[str, object]) -> str:
    uploads = model["uploads"]  # type: ignore[assignment]
    upload_cards = _render_upload_cards(uploads)
    head = _page_head(
        1,
        "教材上传",
        "导入教材 PDF，系统自动识别课程科目，并按书签或可提取的印刷目录拆成课时 PDF。",
        "/courses",
        "查看课程目录",
    )
    return f"""
    {head}
    <form id="textbookUploadForm" class="uploader-card modern-uploader" method="post" action="/api/upload/textbook" enctype="multipart/form-data">
      <div class="uploader-heading">
        <span class="feature-plate small">{feature_icon('textbook')}</span>
        <div><h2>添加一本教材</h2><p class="meta">拖入文件或点击选择，确认后再上传整理。</p></div>
      </div>
      <label class="textbook-drop-zone" id="textbookDropZone" for="textbookFileInput" tabindex="0">
        <span class="drop-zone-icon">{icon('upload')}</span>
        <strong>把教材拖到这里</strong>
        <span>或点击选择文件</span>
        <small>支持 PDF、TXT、MD、DOC、DOCX，单个文件不超过 25 MB</small>
        <input id="textbookFileInput" class="drop-file-input" type="file" name="file" accept=".pdf,.txt,.md,.doc,.docx" required>
      </label>
      <div class="selected-upload" id="selectedTextbookFile" hidden>
        <span class="selected-upload-icon">{feature_icon('textbook')}</span>
        <span><strong id="selectedTextbookName"></strong><small id="selectedTextbookSize"></small></span>
        <button class="icon-button" id="clearTextbookFile" type="button" aria-label="移除已选择教材">{icon('clear')}</button>
      </div>
      <label class="field" for="textbookUploadNote">教材备注（可选）
        <input id="textbookUploadNote" type="text" name="note" placeholder="例如：六年级上册、鲁教版">
      </label>
      <div class="upload-actions">
        <p class="meta" id="textbookUploadStatus" role="status">请选择一本教材后再上传。</p>
        <button class="button" id="textbookUploadButton" type="submit" disabled>上传教材</button>
      </div>
    </form>
    <section class="recent-upload-section">
      <div class="section-title"><div><h2>最近上传</h2><p>已导入本机的教材记录</p></div><a class="text-link" href="/courses">查看课程目录 {icon('arrow')}</a></div>
      <div class="recent-upload-list">{upload_cards}</div>
    </section>
    """


def _render_courses(model: dict[str, object]) -> str:
    manifests: list[TextbookManifest] = model["manifests"]  # type: ignore[assignment]
    head = _page_head(
        2,
        "课程目录",
        "确认教材拆分结果，选择今天要上的课；课堂会只读取被点击的本节课 PDF。",
        None,
        "",
    )
    if not manifests:
        return f"""
        {head}
        <section class="empty-state">
          <p class="warn-text">还没有可用课程。先上传教材 PDF；没有书签时也会尝试读取印刷目录。</p>
          <a class="button" href="/textbooks">去上传教材</a>
        </section>
        """
    repository = model.get("repository")
    if not isinstance(repository, LearningRepository):
        config = model.get("config")
        repository = LearningRepository(config.db_path if isinstance(config, AppConfig) else load_config().db_path)
    progress_rows = model.get("lesson_progress")
    if not isinstance(progress_rows, list):
        progress_rows = repository.list_lesson_progress()
    progress_map = {
        (str(row["textbook_id"]), str(row["lesson_id"])): row
        for row in progress_rows
        if isinstance(row, dict)
    }
    recent = repository.recent_session()
    recent_book_id = str(recent["textbook_id"]) if recent else manifests[0].upload_id
    if not any(manifest.upload_id == recent_book_id for manifest in manifests):
        recent_book_id = manifests[0].upload_id
    blocks = "".join(
        _render_manifest_courses(manifest, progress_map, manifest.upload_id == recent_book_id)
        for manifest in manifests
    )
    return f"""
    {head}
    <section class="course-library">{blocks}</section>
    """


def _render_exam_analysis(model: dict[str, object]) -> str:
    weights: list[dict[str, object]] = model["weights"]  # type: ignore[assignment]
    exams: list[dict[str, object]] = model["exams"]  # type: ignore[assignment]
    top_rows = "".join(
        f"<tr><td>{escape(str(row['section_title']))}</td><td class='stars'>{'★' * int(row['star_level'])}</td>"
        f"<td>{float(row['normalized_weight']) * 100:.1f}%</td><td>{len(row['evidence'])}</td></tr>"
        for row in weights[:8]
    ) or "<tr><td colspan='4'>暂无已验证的章节权重。上传并完成试卷分析后显示。</td></tr>"
    paper_rows = "".join(
        f"<tr><td><a href='/exam-paper?id={quote(str(row['exam_paper_id']))}'>{escape(str(row['exam_name']))}</a></td>"
        f"<td>{escape(_upload_time_label(row.get('created_at')))}</td><td><span class='status-pill {_status_class(str(row['status']))}'>{_status_label(str(row['status']))}</span></td></tr>"
        for row in exams[:6]
    ) or "<tr><td colspan='3'>暂无试卷。</td></tr>"
    return f"""
    {_module_head('重点地图', '只统计具有明确分值、教材章节和可回溯证据的题目。', '/exam-papers', '上传试卷')}
    <section class="metric-row"><div><strong>{len(exams)}</strong><span>试卷</span></div><div><strong>{sum(row['status'] in {'complete', 'partial'} for row in exams)}</strong><span>已处理</span></div><div><strong>{len(weights)}</strong><span>重点章节</span></div></section>
    <section class="table-card">
      <div class="section-title"><div><h2>当前重点</h2><p>原始权重按试卷年份衰减，再在当前教材内归一化。</p></div><a href="/exam-weights">查看全部证据</a></div>
      <table><thead><tr><th>教材章节</th><th>星级</th><th>归一化权重</th><th>证据题数</th></tr></thead><tbody>{top_rows}</tbody></table>
    </section>
    <section class="table-card">
      <div class="section-title"><div><h2>最近试卷</h2><p>未识别题目和未知分值不会进入权重。</p></div><a href="/exam-papers">打开试卷库</a></div>
      <table><thead><tr><th>考试</th><th>上传时间</th><th>状态</th></tr></thead><tbody>{paper_rows}</tbody></table>
    </section>
    """


def _render_exam_papers(model: dict[str, object]) -> str:
    textbooks: list[dict[str, object]] = model["textbooks"]  # type: ignore[assignment]
    exams: list[dict[str, object]] = model["exams"]  # type: ignore[assignment]
    options = "".join(f"<option value='{escape(str(row['textbook_id']), quote=True)}'>{escape(str(row['title']))}</option>" for row in textbooks)
    rows = "".join(
        f"<tr><td><a href='/exam-paper?id={quote(str(row['exam_paper_id']))}'>{escape(str(row['exam_name']))}</a></td>"
        f"<td>{escape(str(row['textbook_title']))}</td><td>{escape(_upload_time_label(row.get('created_at')))}</td>"
        f"<td>{row['mapped_count']}/{row['question_count']}</td><td>{_status_label(str(row['status']))}</td></tr>"
        for row in exams
    ) or "<tr><td colspan='5'>还没有试卷。请先上传当前教材，再上传对应试卷。</td></tr>"
    disabled = "disabled" if not textbooks else ""
    return f"""
    {_module_head('试卷库', '试卷会在后台完成文字提取、题目切分和教材章节匹配。')}
    <section class="grid-2">
      <form method="post" action="/api/upload/exam-paper" enctype="multipart/form-data">
        <h3>{icon('upload')} 上传试卷</h3>
        <label class="field">对应教材<select name="textbook_id" required>{options}</select></label>
        <label class="field">试卷文件<input type="file" name="file" accept=".pdf,image/*" required></label>
        <label class="field">备注（可选）<input type="text" name="note" placeholder="例如：学校期末测试"></label>
        <p class="token-notice">试卷会按题目进行章节匹配，可能消耗 API token；题目越多，通常消耗越多。</p>
        <button class="button" type="submit" {disabled}>开始分析</button>
        {'<p class="warn-text">请先到教材页面上传当前学习教材。</p>' if not textbooks else ''}
      </form>
      <section class="source-note"><strong>处理说明</strong><p>可提取文字的 PDF 使用本地解析；扫描页使用本地文字识别。只有单道题截图、识别文字和候选章节会发送给大模型。接口不可用时会保留本地结果，可稍后重试。</p></section>
    </section>
    <section class="table-card"><h2>全部试卷</h2><table><thead><tr><th>考试</th><th>教材</th><th>上传时间</th><th>已匹配题目</th><th>状态</th></tr></thead><tbody>{rows}</tbody></table></section>
    """


def _render_exam_paper(model: dict[str, object], query: dict[str, list[str]]) -> str:
    repository = model.get("repository")
    if not isinstance(repository, LearningRepository):
        config = model.get("config")
        repository = LearningRepository(config.db_path if isinstance(config, AppConfig) else load_config().db_path)
    exam_id = query.get("id", [""])[0]
    paper = repository.get_exam_paper(exam_id) if exam_id else None
    if paper is None:
        return f"{_module_head('试卷详情', '没有找到这份试卷。')}<section class='empty-state'><a class='button' href='/exam-papers'>返回试卷库</a></section>"
    questions = repository.list_exam_questions(exam_id)
    job = repository.find_latest_job("exam_analysis", exam_id)
    progress = int(job["progress"]) if job else 0
    retry = ""
    if str(paper["status"]) in {"waiting_model", "partial", "failed"}:
        retry = f"<form method='post' action='/api/exam-papers/{quote(exam_id)}/retry'><button class='button' type='submit'>一键重试未完成分析</button></form>"
    rows = "".join(
        f"<tr><td>{escape(str(q['question_index']))}</td><td>{q['page_number']}</td><td>{escape(str(q['score_points'])) if q['score_points'] is not None else '未知'}</td>"
        f"<td>{escape(str(q['section_title'] or '未识别'))}</td><td>{escape(str(q['score_evidence'] or q['mapping_evidence'] or '无可用证据'))}</td></tr>"
        for q in questions
    ) or "<tr><td colspan='5'>正在等待识别结果。</td></tr>"
    year_value = "" if paper["exam_year"] is None else str(paper["exam_year"])
    year_label = f"{year_value} 年" if year_value else "年份无法确认"
    return f"""
    {_module_head(str(paper['exam_name']), f"{year_label} · 上传于 {_upload_time_label(paper.get('created_at'))} · {paper['textbook_title']}")}
    <section class="metric-row"><div><strong>{progress}%</strong><span>处理进度</span></div><div><strong>{len(questions)}</strong><span>识别题目</span></div><div><strong>{sum(q['mapping_status'] == 'validated_auto' for q in questions)}</strong><span>已验证匹配</span></div></section>
    <details class="exam-metadata-editor"><summary>识别信息</summary>
      <form method="post" action="/api/exam-papers/{quote(exam_id)}/metadata" enctype="multipart/form-data">
        <label class="field">考试名称<input type="text" name="exam_name" value="{escape(str(paper['exam_name']), quote=True)}" required></label>
        <label class="field">实际年份（可选）<input type="number" name="exam_year" min="1980" max="{date.today().year}" value="{escape(year_value, quote=True)}" placeholder="年份无法确认时可留空"></label>
        <button class="button" type="submit">保存识别信息</button>
      </form>
    </details>
    <section class="table-card"><div class="section-title"><div><h2>题目与证据</h2><p><span class="status-pill {_status_class(str(paper['status']))}">{_status_label(str(paper['status']))}</span> 未确认的数据不会进入权重。</p></div>{retry}</div>
    <table><thead><tr><th>题号</th><th>页码</th><th>分值</th><th>教材章节</th><th>证据</th></tr></thead><tbody>{rows}</tbody></table></section>
    """


def _render_exam_weights(model: dict[str, object], query: dict[str, list[str]]) -> str:
    repository: LearningRepository = model["repository"]  # type: ignore[assignment]
    textbook_id = query.get("textbook", [""])[0]
    weights = repository.latest_weights(textbook_id or None)
    blocks = "".join(_render_weight_evidence(row) for row in weights)
    return f"""{_module_head('章节权重', '每个星级都可以展开查看来源试卷、题号、页码和明确分值。')}
    <section class="table-card">{blocks or '<div class="empty-state">暂无有证据支持的章节权重。</div>'}</section>"""


def _render_weight_evidence(row: dict[str, object]) -> str:
    evidence = row.get("evidence") if isinstance(row.get("evidence"), list) else []
    sources = "".join(
        f"<p class='source-note'>{escape(str(item.get('exam_name', '试卷')))} · 第 {item.get('page_number', '?')} 页 · 题 {escape(str(item.get('question_index', '?')))} · {item.get('score_points', '?')} 分</p>"
        for item in evidence if isinstance(item, dict)
    )
    return f"<details class='evidence'><summary>{escape(str(row['section_title']))} · {'★' * int(row['star_level'])} · {float(row['normalized_weight']) * 100:.1f}%</summary>{sources}</details>"


def _render_learning_home(model: dict[str, object]) -> str:
    repository: LearningRepository = model["repository"]  # type: ignore[assignment]
    recent = repository.recent_session()
    continue_link = "/courses"
    continue_label = "选择一节课"
    if recent:
        continue_link = f"/classroom?book={quote(str(recent['textbook_id']))}&lesson={quote(str(recent['lesson_id']))}&session={quote(str(recent['session_id']))}"
        continue_label = f"继续：{recent['lesson_title']}"
    return f"""
    {_module_head('教学', '教材、课堂、课后回测和掌握报告都从这里进入。')}
    <section class="workspace-grid">
      <article class="workspace-card learning"><div class="section-icon-title"><div class="feature-plate">{feature_icon('textbook')}</div><h3>教材与课程</h3></div><p>先导入当前教材，再从拆分后的课程目录选择课时。</p><a class="button" href="/textbooks">管理教材</a></article>
      <article class="workspace-card learning"><div class="section-icon-title"><div class="feature-plate">{feature_icon('class')}</div><h3>一对一课堂</h3></div><p>老师每次只问一个问题，教材按讲解位置自动翻页。</p><a class="button" href="{escape(continue_link, quote=True)}">{escape(continue_label)}</a></article>
      <article class="workspace-card learning"><div class="section-icon-title"><div class="feature-plate">{feature_icon('report')}</div><h3>掌握报告</h3></div><p>报告只统计已保存的课堂回答、回测和错题记录。</p><a class="button" href="/reports">查看报告</a></article>
    </section>"""


def _status_label(status: str) -> str:
    return {"queued": "等待处理", "extracting": "识别中", "mapping": "模型分析中", "complete": "已完成", "partial": "部分完成", "waiting_model": "等待模型", "needs_page_review": "教材页待复核", "split_failed": "拆分验证失败", "needs_manual_toc": "需要课程目录", "failed": "失败", "active": "进行中", "mastered": "已掌握", "reviewing": "复习中", "needs_correction": "待订正"}.get(status, status)


def _status_class(status: str) -> str:
    if status in {"complete", "mastered"}:
        return "complete"
    if status == "failed":
        return "failed"
    return ""


def _upload_time_label(value: object) -> str:
    text = str(value or "")
    if not text:
        return "未知"
    return text[:16].replace("T", " ")


def _render_preview(model: dict[str, object], query: dict[str, list[str]]) -> str:
    preview_query = {**query, "stage": ["preview_guide"]}
    return _render_learning_workspace(model, preview_query, workspace_mode="teaching")


def _render_classroom(model: dict[str, object], query: dict[str, list[str]]) -> str:
    return _render_learning_workspace(model, query, workspace_mode="teaching")


def _render_learning_workspace(
    model: dict[str, object],
    query: dict[str, list[str]],
    workspace_mode: str,
) -> str:
    manifests: list[TextbookManifest] = model["manifests"]  # type: ignore[assignment]
    repository = model.get("repository")
    if not isinstance(repository, LearningRepository):
        config = model.get("config")
        repository = LearningRepository(config.db_path if isinstance(config, AppConfig) else load_config().db_path)
    selected = _select_lesson(manifests, query)
    is_assessment = workspace_mode == "assessment"
    default_stage_kind = {
        "teaching": "preview_guide",
        "assessment": "textbook_exercise",
    }[workspace_mode]
    requested_stage_kind = query.get("stage", [default_stage_kind])[0]
    allowed_stage_kinds = {
        "teaching": {"preview_guide", "content_explanation"},
        "assessment": {"textbook_exercise", "ai_exercise"},
    }[workspace_mode]
    stage_kind = requested_stage_kind if requested_stage_kind in allowed_stage_kinds else default_stage_kind
    title = _stage_label(stage_kind)
    description = "老师会围绕当前教材完成这一学习步骤，并自动保存真实进度。"
    if not selected:
        head = _page_head(0, title, description, "/courses", "选择课程")
        return f"""
        {head}
        <section class="empty-state">
          <p class="warn-text">还没有选择课时。</p>
          <a class="button" href="/courses">打开课程目录</a>
        </section>
        """

    manifest, lesson = selected
    lesson_progress = repository.lesson_progress(manifest.upload_id, lesson.lesson_id)
    current_stage_kind = repository.current_workspace_stage(
        manifest.upload_id, lesson.lesson_id, workspace_mode
    )
    if current_stage_kind in allowed_stage_kinds:
        stage_kind = current_stage_kind
    elif current_stage_kind:
        current_label = _stage_label(current_stage_kind)
        current_url = _lesson_stage_url(manifest.upload_id, lesson.lesson_id, current_stage_kind)
        return f"""
        <section class="stage-locked-state empty-state">
          <span class="tag">{escape(title)} · 未解锁</span>
          <h2>请先完成{escape(current_label)}</h2>
          <p>学习步骤按顺序开放，完成当前步骤后才能进入这里。</p>
          <a class="button" href="{escape(current_url, quote=True)}">返回当前步骤</a>
        </section>
        """
    is_english = manifest.subject.casefold() == "english"
    teaching_plan = build_lesson_teaching_plan(
        lesson_id=lesson.lesson_id,
        lesson_title=lesson.title,
        subject=manifest.subject,
        source_pdf_url=_lesson_pdf_url(manifest.upload_id, lesson.lesson_id),
        page_start=lesson.page_start,
        page_end=lesson.page_end,
    )
    stage = _select_workspace_stage(teaching_plan.sessions, stage_kind)
    page_count = lesson.page_end - lesson.page_start + 1
    first_local_page = local_pdf_page(lesson.page_start, stage.page_number)
    session_id = query.get("session", [""])[0]
    saved_turns = repository.session_turns(session_id) if session_id else []
    if saved_turns:
        first_local_page = min(max(int(saved_turns[-1].get("page_number") or first_local_page), 1), page_count)
    first_original_page = lesson.page_start + first_local_page - 1
    page_base_url = _lesson_page_base_url(manifest.upload_id, lesson.lesson_id)
    report_url = _report_url(manifest.upload_id, lesson.lesson_id)
    workspace_stage_kinds = LESSON_STAGE_GROUPS[1][2] if is_assessment else LESSON_STAGE_GROUPS[0][2]
    stage_progress = _render_stage_progress(lesson_progress, stage_kinds=workspace_stage_kinds)
    if is_english:
        head_title = _stage_label(stage_kind, english=True)
        textbook_label = "Textbook"
        mode_label = head_title
        replay_title = "Read the teacher reply again"
        voice_title = "Answer by voice"
        previous_title = "Previous page"
        next_title = "Next page"
        placeholder = "Answer the teacher in English..."
        send_label = "Send"
        status_text = "The teacher will begin first."
        loading_text = "Loading page"
        page_counter = f"Textbook {first_original_page} · Lesson {first_local_page}/{page_count}"
        ui_language = "en"
        speech_language = "en-US"
    else:
        head_title = _stage_label(stage_kind)
        textbook_label = "本课教材"
        mode_label = head_title
        replay_title = "重新朗读老师回复"
        voice_title = "语音回答"
        previous_title = "上一页"
        next_title = "下一页"
        placeholder = "写下你的回答，按回车发送……"
        send_label = "发送"
        status_text = "老师会先开始提问。"
        loading_text = "正在载入本页"
        page_counter = f"教材第 {first_original_page} 页 · 本课 {first_local_page}/{page_count}"
        ui_language = "zh"
        speech_language = "zh-CN"
    saved_messages = "".join(
        _render_saved_turn(str(turn["role"]), str(turn["text_content"]), ui_language)
        for turn in saved_turns
    )
    return f"""
    <section class="learning-workspace"
      data-context-scope="{escape(teaching_plan.context_scope, quote=True)}"
      data-workspace-mode="{escape(workspace_mode, quote=True)}"
      data-lesson-mode="{'assessment' if is_assessment else 'teaching'}"
      data-session-id="{escape(session_id, quote=True)}"
      data-book-id="{escape(manifest.upload_id, quote=True)}"
      data-lesson-id="{escape(lesson.lesson_id, quote=True)}"
      data-lesson-title="{escape(lesson.title, quote=True)}"
      data-subject="{escape(manifest.subject, quote=True)}"
      data-stage-id="{escape(stage.stage_id, quote=True)}"
      data-stage-kind="{escape(stage.kind.value, quote=True)}"
      data-stage-title="{escape(stage.title, quote=True)}"
      data-stage-goal="{escape(stage.tutor_goal, quote=True)}"
      data-learner-action="{escape(stage.learner_action, quote=True)}"
      data-question-source="{escape(stage.question_source, quote=True)}"
      data-page-start="{lesson.page_start}"
      data-page-count="{page_count}"
      data-initial-page="{first_local_page}"
      data-ui-language="{ui_language}"
      data-speech-language="{speech_language}"
      data-report-url="{escape(report_url, quote=True)}">
      <div class="book-viewer">
        <div class="book-page-stage">
          <img id="lessonPageImage" class="lesson-page-image" src="{page_base_url}/{first_local_page}.png" data-base-url="{page_base_url}" alt="{escape(page_counter, quote=True)}">
          <span class="page-loading" id="pageLoadingStatus" hidden>{escape(loading_text)}</span>
          <div class="workspace-toolbar">
            <span class="toolbar-title">{escape(textbook_label)} · {escape(lesson.title)}</span>
            <div class="page-controls">
              <button class="icon-button" type="button" id="previousPageButton" title="{escape(previous_title, quote=True)}" aria-label="{escape(previous_title, quote=True)}">{icon('arrow')}</button>
              <span class="page-counter" id="activePdfPage">{escape(page_counter)}</span>
              <button class="icon-button" type="button" id="nextPageButton" title="{escape(next_title, quote=True)}" aria-label="{escape(next_title, quote=True)}">{icon('arrow')}</button>
            </div>
          </div>
        </div>
      </div>
      <div class="conversation-panel">
        <div class="conversation-head">
          <div class="conversation-title-row">
            <div><span class="workspace-mode-label">{escape(head_title)}</span><h2>{escape(lesson.title)}</h2></div>
            <div class="conversation-tools">
              <button class="icon-button" type="button" id="replayTeacherButton" title="{escape(replay_title, quote=True)}" aria-label="{escape(replay_title, quote=True)}">&#8635;</button>
            </div>
          </div>
          <div class="lesson-context">
            <span class="context-chip">{escape(_subject_label(manifest.subject))}</span>
            <span class="context-chip mode">{escape(mode_label)}</span>
          </div>
          {stage_progress}
        </div>
        <div class="conversation-thread" id="conversationThread" role="log" aria-live="polite">{saved_messages}</div>
        <div class="conversation-composer">
          <textarea id="studentTextInput" rows="2" placeholder="{escape(placeholder, quote=True)}" aria-label="{escape(placeholder, quote=True)}"></textarea>
          <div class="composer-actions">
            <button class="icon-button" type="button" id="voiceInputButton" title="{escape(voice_title, quote=True)}" aria-label="{escape(voice_title, quote=True)}">话</button>
            <button class="send-button" type="button" id="sendTutorTurnButton"><span>&#8593;</span><span>{escape(send_label)}</span></button>
          </div>
          <div class="conversation-status" id="conversationStatus">{escape(status_text)}</div>
          <div class="conversation-unavailable-actions"><button class="button secondary" type="button" id="retryTutorConnectionButton" hidden>重新检测</button><a class="button" id="tutorSettingsLink" href="/settings" hidden>前往设置</a></div>
        </div>
      </div>
    </section>
    """


def _render_saved_turn(role: str, text: str, ui_language: str) -> str:
    normalized_role = "teacher" if role == "teacher" else "student"
    avatar = f"<span class='chat-avatar'>{'T' if ui_language == 'en' else '师'}</span>" if normalized_role == "teacher" else ""
    return f"<div class='chat-row {normalized_role}' data-role='{normalized_role}'>{avatar}<div class='chat-bubble'>{escape(text)}</div></div>"


def _select_workspace_stage(sessions: tuple, stage_kind: str) -> TeachingStage:
    stages = tuple(stage for session in sessions for stage in session.stages)
    for stage in stages:
        if stage.kind.value == stage_kind:
            return stage
    return stages[0]


def _render_wrong_book(model: dict[str, object]) -> str:
    textbooks: list[dict[str, object]] = model["textbooks"]  # type: ignore[assignment]
    options = "<option value=''>暂不绑定教材</option>" + "".join(
        f"<option value='{escape(str(row['textbook_id']), quote=True)}'>{escape(str(row['title']))}</option>" for row in textbooks
    )
    return f"""
    {_module_head('拍照录入', '照片先在本地识别，再自动匹配教材章节；匹配失败仍保存为待归类。', '/mistakes', '查看全部错题')}
    <section class="grid-2">
      <form method="post" action="/api/upload/wrong-photo" enctype="multipart/form-data">
        <h3>{icon('camera')} 新增错题照片</h3>
        <label class="field">科目<select name="subject" required><option value="math">数学</option><option value="chinese">语文</option><option value="english">英语</option><option value="history">历史</option><option value="geography">地理</option><option value="politics">政治</option><option value="physics">物理</option><option value="chemistry">化学</option><option value="biology">生物</option><option value="other">通用课程</option></select></label>
        <label class="field">发生日期<input type="date" name="occurred_at" value="{date.today().isoformat()}" required></label>
        <label class="field">对应教材<select name="textbook_id">{options}</select></label>
        <label class="field">照片或 PDF<input type="file" name="file" accept="image/*,.pdf" required></label>
        <label class="field">备注<input type="text" name="note" placeholder="例如：期中试卷订正"></label>
        <p class="token-notice">章节匹配可能调用已配置的大模型，并可能消耗 API token；接口不可用时仍会保留原图和本地识别结果。</p>
        <button class="button alt" type="submit">识别并保存</button>
      </form>
      <section class="source-note"><strong>不会丢题</strong><p>本地识别失败或章节无法唯一确认时，原图和记录仍会保留。系统不会用猜测内容替代题目，也不会放入错误章节。</p></section>
    </section>
    """


def _render_mistakes(model: dict[str, object], query: dict[str, list[str]]) -> str:
    repository: LearningRepository = model["repository"]  # type: ignore[assignment]
    filters = {key: values[0] for key, values in query.items() if values and key in {"subject", "month", "source_type", "status", "section_id"}}
    mistakes = repository.list_mistakes(filters)
    rows = "".join(
        f"<tr><td>{_subject_label(str(row['subject']))}</td><td>{escape(str(row['occurred_at'])[:10])}</td>"
        f"<td><a href='/mistake?id={quote(str(row['mistake_id']))}'>{escape(str(row['question_text'])[:80])}</a></td>"
        f"<td>{escape(str(row['section_title'] or '待归类'))}</td><td>{_source_label(str(row['source_type']))}</td><td>{_status_label(str(row['status']))}</td></tr>"
        for row in mistakes
    ) or "<tr><td colspan='6'>没有符合条件的错题。</td></tr>"
    return f"""
    {_module_head('全部错题', '按科目、月份、章节、来源和状态筛选；没有真实记录时保持空白。', '/wrong-book', '拍照录入')}
    <form class="filter-bar" method="get" action="/mistakes">
      <label class="field">科目<select name="subject"><option value="">全部</option><option value="math">数学</option><option value="chinese">语文</option><option value="english">英语</option><option value="history">历史</option><option value="geography">地理</option><option value="politics">政治</option><option value="physics">物理</option><option value="chemistry">化学</option><option value="biology">生物</option><option value="other">通用课程</option></select></label>
      <label class="field">月份<input type="text" name="month" placeholder="2026-07"></label>
      <label class="field">来源<select name="source_type"><option value="">全部</option><option value="assessment">课堂回测</option><option value="exam_paper">试卷分析</option><option value="photo">拍照录入</option></select></label>
      <label class="field">状态<select name="status"><option value="">全部</option><option value="needs_correction">待订正</option><option value="reviewing">复习中</option><option value="mastered">已掌握</option></select></label>
      <label class="field">章节编号<input type="text" name="section_id" placeholder="可选"></label>
      <button class="button" type="submit">筛选</button>
    </form>
    <section class="table-card"><table><thead><tr><th>科目</th><th>时间</th><th>题目</th><th>教材章节</th><th>来源</th><th>状态</th></tr></thead><tbody>{rows}</tbody></table></section>
    """


def _render_mistake(model: dict[str, object], query: dict[str, list[str]]) -> str:
    repository: LearningRepository = model["repository"]  # type: ignore[assignment]
    mistake_id = query.get("id", [""])[0]
    row = repository.get_mistake(mistake_id) if mistake_id else None
    if row is None:
        return f"{_module_head('错题详情', '没有找到这道错题。')}<section class='empty-state'><a class='button' href='/mistakes'>返回全部错题</a></section>"
    return f"""
    {_module_head('错题详情', f"{_subject_label(str(row['subject']))} · {str(row['occurred_at'])[:10]} · {_source_label(str(row['source_type']))}")}
    <section class="grid-2"><article class="workspace-card mistake"><h3>题目原文</h3><p class="question-text">{escape(str(row['question_text']))}</p><p class="meta">教材章节：{escape(str(row['section_title'] or '待归类'))}</p></article>
    <article class="workspace-card mistake"><h3>订正记录</h3><p><strong>错误答案：</strong>{escape(str(row['wrong_answer'] or '暂无数据'))}</p><p><strong>错误原因：</strong>{escape(str(row['error_reason'] or '暂无数据'))}</p><p><strong>订正内容：</strong>{escape(str(row['correction_text'] or '暂无数据'))}</p><p><strong>复习状态：</strong>{_status_label(str(row['status']))}</p></article></section>
    """


def _render_review(model: dict[str, object]) -> str:
    due: list[dict[str, object]] = model["due_mistakes"]  # type: ignore[assignment]
    if not due:
        return f"{_module_head('今日复习', '一次只复习一道题。')}<section class='empty-state'><h3>今天没有到期错题</h3><p>新的真实错题或下一次到期记录会自动出现在这里。</p><a class='button' href='/mistakes'>查看全部错题</a></section>"
    row = due[0]
    return f"""
    {_module_head('今日复习', f"待复习 {len(due)} 道，本页只出现一道题。")}
    <section class="grid-2"><article class="workspace-card mistake"><span class="status-pill">{_subject_label(str(row['subject']))}</span><h3>先自己完成</h3><p class="question-text">{escape(str(row['question_text']))}</p><p class="meta">想一想：题目真正考什么关系？哪个条件最关键？</p></article>
    <form method="post" action="/api/reviews/{quote(str(row['mistake_id']))}/answer" enctype="multipart/form-data"><h3>写下这次答案</h3><textarea name="answer" required placeholder="写出过程，并说明依据"></textarea><div class="grid-2"><button class="button alt" name="result" value="incorrect" type="submit">还不会，明天再练</button><button class="button" name="result" value="correct" type="submit">答对了</button></div><p class="meta">答错后第二天再复习；答对后按 3、7、14、30 天推进。连续两次正确后标记已掌握。</p></form></section>
    """


def _source_label(source: str) -> str:
    return {"assessment": "课堂回测", "exam_paper": "试卷分析", "photo": "拍照录入"}.get(source, source)


def _render_assessment(model: dict[str, object], query: dict[str, list[str]]) -> str:
    return _render_learning_workspace(model, query, workspace_mode="assessment")


def _render_settings(model: dict[str, object], query: dict[str, list[str]]) -> str:
    config: AppConfig = model["config"]  # type: ignore[assignment]
    selected_subject = query.get("subject", ["chinese"])[0]
    if selected_subject not in SUBJECT_PROMPT_KEYS:
        selected_subject = "chinese"
    prompt_document = load_subject_prompt(
        selected_subject,
        built_in=SUBJECT_BASE_RULES[selected_subject],
    )
    openai_state = "已配置" if config.openai_api_key_configured else "未配置"
    google_state = "已配置" if config.google_ai_api_key_configured else "未配置"
    saved_kind = query.get("saved", [""])[0]
    saved_messages = {
        "openai": "OpenAI API Key 已保存到本机配置，页面不会回显密钥。",
        "provider": "大模型服务、模型和新输入的 Key 已安全保存。",
        "prompt": f"{SUBJECT_PROMPT_LABELS[selected_subject]}教学策略 Prompt 已保存为本地文件。",
    }
    saved_notice = (
        f'<p class="settings-saved" role="status">{escape(saved_messages[saved_kind])}</p>'
        if saved_kind in saved_messages
        else ""
    )
    connection_code = query.get("connection", [""])[0]
    connection_messages = {
        "connected": "连接成功，可以使用所选模型。",
        "missing_api_key": "API Key 未配置，请先保存后再检测。",
        "auth_failed": "鉴权失败：API Key 无效或没有访问权限。",
        "quota_limited": "免费额度或付费额度可能已用完，请检查额度与结算状态。",
        "rate_limited": "服务正在限流，请稍后再试。",
        "region_unavailable": "当前账号或地区受到地区限制，暂不能使用该服务。",
        "model_unavailable": "所选模型不存在，或当前账号无权使用。",
        "timeout": "连接检测超时，请检查网络后重试。",
        "unavailable": "服务暂不可用，请稍后重试并检查网络。",
    }
    connection_notice = (
        f'<p class="settings-note" role="status">{escape(connection_messages[connection_code])}</p>'
        if connection_code in connection_messages
        else ""
    )
    provider_options = "".join(
        f'<option value="{value}"{" selected" if config.llm_provider == value else ""}>{label}</option>'
        for value, label in (("openai", "OpenAI"), ("gemini", "Google Gemini"), ("none", "关闭大模型对话"))
    )
    model_options: list[str] = []
    for provider, models in LLM_MODEL_CHOICES.items():
        for model_name in models:
            selected = " selected" if config.llm_model == model_name else ""
            model_options.append(
                f'<option value="{escape(model_name)}" data-provider="{provider}"{selected}>{escape(model_name)}</option>'
            )
    subject_options = "".join(
        f'<option value="{subject}"{" selected" if subject == selected_subject else ""}>{SUBJECT_PROMPT_LABELS[subject]}</option>'
        for subject in SUBJECT_PROMPT_KEYS
    )
    prompt_status = {
        "custom": "本地自定义",
        "default": "内置默认",
        "needs_review": "本地文件无效，已回退内置默认",
    }.get(prompt_document.status, "内置默认")
    return f"""
    <section class="page-head llm-settings-page">
      <div>
        <span class="step-badge">\u8bbe\u7f6e</span>
        <h2>\u5927\u6a21\u578b\u4e0e\u8bed\u97f3\u8bbe\u7f6e</h2>
        <p class="meta">在这里切换服务商、设置本机 API Key、修改各科教学策略和调整老师朗读。密钥不会显示在页面、日志或测试输出中。</p>
      </div>
    </section>
    {saved_notice}
    {connection_notice}
    <section class="grid-2">
      <article class="card settings-form">
        <div class="section-icon-title"><div class="feature-plate">{feature_icon('settings')}</div><div><h3>大模型服务</h3><p><span class="tag">当前：{escape(config.llm_provider)}</span> <span class="tag">{escape(config.llm_model)}</span></p></div></div>
        <form class="settings-form" method="post" action="/api/settings/provider" enctype="multipart/form-data">
          <label class="field" for="llmProvider">服务商
            <select id="llmProvider" name="provider">{provider_options}</select>
          </label>
          <label class="field" for="llmModel">模型
            <select id="llmModel" name="model">{''.join(model_options)}</select>
          </label>
          <label class="field" for="openaiApiKey">OpenAI API Key <span class="tag">{escape(openai_state)}</span>
            <input id="openaiApiKey" type="password" name="openai_api_key" maxlength="8192" autocomplete="off" spellcheck="false" placeholder="留空表示保留现有 OpenAI Key">
          </label>
          <label class="field" for="googleAiApiKey">Google Gemini Key <span class="tag">{escape(google_state)}</span>
            <input id="googleAiApiKey" type="password" name="google_ai_api_key" maxlength="8192" autocomplete="off" spellcheck="false" placeholder="留空表示保留现有 Gemini Key">
          </label>
          <div class="settings-actions"><button class="button" type="submit">保存服务设置</button></div>
        </form>
        <form method="post" action="/api/settings/check-connection" enctype="multipart/form-data">
          <button class="button alt" type="submit">检测连接</button>
        </form>
        <p class="settings-note">检测只读取所选模型的信息，不发送学生回答或教材内容，也不会生成回答。免费额度由服务商账号决定；鉴权失败、限流、地区限制和模型不可用会分别提示。</p>
        <p class="meta">保存位置为被 Git 忽略的 <code>.env.local</code>。页面不会回填现有密钥；操作系统环境变量优先于本地文件。课堂和教材识别使用所选服务商；精确朗读转写仍使用 OpenAI。</p>
      </article>
      <article class="card settings-form">
        <div class="section-icon-title"><div class="feature-plate">{feature_icon('class')}</div><div><h3>老师朗读</h3><p><span class="tag">浏览器语音</span></p></div></div>
        <div class="auto-read-setting">
          <label for="autoReadSetting"><span><strong>自动朗读老师回复</strong><small>关闭后，课堂仍可使用重新朗读按钮。</small></span><input id="autoReadSetting" type="checkbox" role="switch" checked aria-describedby="autoReadStatus"></label>
          <p class="meta" id="autoReadStatus" role="status"></p>
        </div>
        <label class="field" for="speechRateInput">语速</label>
        <div class="speech-rate-row">
          <input id="speechRateInput" type="range" min="0.75" max="1.25" step="0.05" value="0.9" aria-describedby="speechRateHelp speechRateStatus">
          <output class="speech-rate-value" id="speechRateValue" for="speechRateInput">0.90×</output>
          <button class="button alt" id="speechRatePreviewButton" type="button" data-preview-text="你好，我们先看教材，再一起想一想这个问题。">试听</button>
        </div>
        <p class="meta" id="speechRateHelp">朗读开关和语速都会立即保存在当前浏览器。</p>
        <p class="meta" id="speechRateStatus" role="status"></p>
      </article>
    </section>
    <section class="card settings-form">
      <div class="section-icon-title"><div class="feature-plate">{feature_icon('learn')}</div><div><h3>各科教学策略 Prompt</h3><p><span class="tag">{escape(SUBJECT_PROMPT_LABELS[selected_subject])}</span> <span class="tag">{escape(prompt_status)}</span></p></div></div>
      <form class="settings-actions" method="get" action="/settings">
        <label class="field" for="promptSubjectPicker">选择科目
          <select id="promptSubjectPicker" name="subject">{subject_options}</select>
        </label>
        <button class="button alt" type="submit">载入科目</button>
      </form>
      <form class="settings-form" method="post" action="/api/settings/subject-prompt" enctype="multipart/form-data">
        <input type="hidden" name="subject" value="{escape(selected_subject)}">
        <label class="field" for="subjectPrompt">可修改的教学策略
          <textarea id="subjectPrompt" name="subject_prompt" required maxlength="32768" spellcheck="false">{escape(prompt_document.text)}</textarea>
        </label>
        <div class="settings-actions"><button class="button" type="submit">保存 Prompt 到本地</button></div>
      </form>
      <p class="settings-note">可以修改学科教学策略。阶段顺序、教材范围、API 状态、完成标记、防编造规则和朗读安全规则由系统固定，不能在这里修改。</p>
    </section>
    <section class="table-card">
      <h2>当前运行状态</h2>
      <div class="metric-row"><div><strong>{escape(config.llm_provider)}</strong><span>大模型服务</span></div><div><strong>{escape(config.llm_model)}</strong><span>课堂模型</span></div><div><strong>{config.timeout_seconds} 秒</strong><span>请求超时</span></div></div>
      <p class="meta">每次只发送当前课教材片段，字符上限为 {config.llm_context_char_limit}。保存 API Key 不会主动调用外部服务。</p>
    </section>
    <script>
      (() => {{
        const provider = document.getElementById("llmProvider");
        const model = document.getElementById("llmModel");
        if (!provider || !model) return;
        const syncModels = () => {{
          const allowed = Array.from(model.options).filter((option) => option.dataset.provider === provider.value);
          Array.from(model.options).forEach((option) => {{ option.hidden = option.dataset.provider !== provider.value; option.disabled = option.hidden; }});
          if (!allowed.some((option) => option.selected) && allowed.length) allowed[0].selected = true;
        }};
        provider.addEventListener("change", syncModels);
        syncModels();
      }})();
    </script>
    """


def _render_reports(model: dict[str, object], query: dict[str, list[str]]) -> str:
    summary: dict[str, object] = model["mastery"]  # type: ignore[assignment]
    repository = model.get("repository")
    if not isinstance(repository, LearningRepository):
        config = model.get("config")
        repository = LearningRepository(config.db_path if isinstance(config, AppConfig) else load_config().db_path)
    progress_rows = model.get("lesson_progress")
    if not isinstance(progress_rows, list):
        progress_rows = repository.list_lesson_progress()
    visible_progress = [
        row
        for row in progress_rows
        if isinstance(row, dict) and row.get("overall_status") != "not_started"
    ]
    book_id = query.get("book", [""])[0]
    lesson_id = query.get("lesson", [""])[0]
    if book_id and lesson_id:
        selected = [
            row
            for row in visible_progress
            if row.get("textbook_id") == book_id and row.get("lesson_id") == lesson_id
        ]
        if selected:
            visible_progress = selected
    has_data = int(summary["session_count"]) > 0 or int(summary["answer_count"]) > 0 or bool(visible_progress)
    if not has_data:
        return f"{_page_head(5, '掌握报告', '学习总结只根据已保存的回答、错题和复习记录生成。')}<section class='empty-state report-empty'><h3>暂无真实学习记录</h3><p>完成学习环节后，这里会按教材和课时显示学习总结与掌握情况。</p></section>"
    completed_lessons = sum(row.get("overall_status") in {"complete", "legacy_complete"} for row in visible_progress)
    progress_cards = "".join(_render_progress_report_card(row) for row in visible_progress)
    return f"""
    {_page_head(5, '掌握报告', '学习总结由课堂会话、学生回答、回测错题和复习记录实时汇总。')}
    <section class="metric-row report-metrics"><div><strong>{summary['session_count']}</strong><span>课程会话</span></div><div><strong>{completed_lessons}</strong><span>已完成课时</span></div><div><strong>{summary['answer_count']}</strong><span>学生回答</span></div></section>
    <article class="report-practice-card"><div class="section-icon-title"><span class="feature-plate small">{feature_icon('report')}</span><div><h2>练习情况</h2><p class="meta">只汇总已经真实保存的数据</p></div></div><div class="practice-facts"><p><strong>{summary['mistake_count']}</strong><span>记录错题</span></p><p><strong>{summary['mastered_mistakes']}</strong><span>已掌握错题</span></p></div><p class="meta">没有经过真实回答的数据不会生成分数。</p></article>
    <section class="completion-report-list"><div class="section-title"><div><h2>课程完成记录</h2><p>按科目、教材和课时展示五步学习进度</p></div></div>{progress_cards or '<div class="empty-state"><p>暂无分步学习记录。</p></div>'}</section>
    """


def _render_manifest_courses(
    manifest: TextbookManifest,
    progress_map: dict[tuple[str, str], dict[str, object]],
    default_open: bool,
) -> str:
    if manifest.status != "ready":
        report = manifest.split_validation
        unresolved_pages: list[int] = []
        if report is not None:
            unresolved_pages = [
                item.page_number
                for item in report.uncovered_pages
                if item.category in {"teaching", "unknown"}
            ]
        page_message = (
            "未覆盖或待确认页：" + _page_ranges_label(unresolved_pages)
            if unresolved_pages
            else "当前拆分结果尚未通过完整性验证。"
        )
        return f"""
        <details class="book-accordion subject-{escape(manifest.subject, quote=True)}"{' open' if default_open else ''}>
          <summary>
            <span class="book-summary-icon">{feature_icon('textbook')}</span>
            <span class="book-summary-copy"><strong>{escape(manifest.original_filename)}</strong><small>{escape(_subject_label(manifest.subject))} · 教材页完整性待复核</small></span>
            <span class="status-pill">{escape(_status_label(manifest.status))}</span>
            <span class="book-chevron">{icon('chevron')}</span>
          </summary>
          <div class="empty-state textbook-validation-state">
            <h3>教材页完整性待复核</h3>
            <p>{escape(page_message)}</p>
            <p class="meta">教学页或无法确认的页面仍未归属时，课程不会开放；原始 PDF 和候选课时文件会继续保留。</p>
            <form method="post" action="/api/textbooks/{quote(manifest.upload_id)}/revalidate">
              <button class="button" type="submit">重新验证教材页</button>
            </form>
          </div>
        </details>
        """
    lesson_cards = "".join(
        _render_lesson_progress_card(
            manifest,
            lesson,
            index,
            progress_map.get((manifest.upload_id, lesson.lesson_id)),
        )
        for index, lesson in enumerate(manifest.lessons, start=1)
    )
    completed_lessons = sum(
        progress_map.get((manifest.upload_id, lesson.lesson_id), {}).get("overall_status") in {"complete", "legacy_complete"}
        for lesson in manifest.lessons
    )
    return f"""
    <details class="book-accordion subject-{escape(manifest.subject, quote=True)}"{' open' if default_open else ''}>
      <summary>
        <span class="book-summary-icon">{feature_icon('textbook')}</span>
        <span class="book-summary-copy"><strong>{escape(manifest.original_filename)}</strong><small>{escape(_subject_label(manifest.subject))} · {len(manifest.lessons)} 课时 · {completed_lessons} 课已完成</small></span>
        <span class="book-summary-progress"><progress value="{completed_lessons}" max="{max(1, len(manifest.lessons))}" aria-label="已完成 {completed_lessons} 节，共 {len(manifest.lessons)} 节"></progress><span>{completed_lessons}/{len(manifest.lessons)}</span></span>
        <span class="book-chevron">{icon('chevron')}</span>
      </summary>
      <div class="lesson-progress-list">{lesson_cards}</div>
    </details>
    """


def _page_ranges_label(page_numbers: list[int]) -> str:
    if not page_numbers:
        return "无"
    ordered = sorted(set(page_numbers))
    ranges: list[str] = []
    start = previous = ordered[0]
    for page_number in ordered[1:]:
        if page_number == previous + 1:
            previous = page_number
            continue
        ranges.append(str(start) if start == previous else f"{start}-{previous}")
        start = previous = page_number
    ranges.append(str(start) if start == previous else f"{start}-{previous}")
    return "、".join(ranges)


def _render_upload_cards(uploads: list[dict[str, str]]) -> str:
    textbook_uploads = [entry for entry in uploads if str(entry.get("upload_type", "")) == "textbook"]
    return "".join(
        f"<article class='recent-upload-card'><span class='recent-upload-icon'>{feature_icon('textbook')}</span>"
        f"<span class='recent-upload-copy'><strong>{escape(str(entry.get('original_filename', '未命名教材')))}</strong>"
        f"<small>{escape(_subject_label(str(entry.get('subject', ''))))} · {escape(str(entry.get('uploaded_at', ''))[:10])}</small></span>"
        f"<span class='status-pill complete'>{icon('check')} 已上传</span></article>"
        for entry in textbook_uploads[:8]
    ) or "<div class='empty-state'><p>还没有上传记录。</p></div>"


def _render_lesson_progress_card(
    manifest: TextbookManifest,
    lesson,
    index: int,
    progress: dict[str, object] | None,
) -> str:
    overall_status = str(progress.get("overall_status", "not_started")) if progress else "not_started"
    completed_count = int(progress.get("completed_count", 0)) if progress else 0
    next_stage_kind = str(progress.get("next_stage_kind", "preview_guide")) if progress else "preview_guide"
    if overall_status == "legacy_complete":
        state_label = "已完成本课学习（历史记录）"
        action_label = "查看掌握报告"
        action_href = _report_url(manifest.upload_id, lesson.lesson_id)
    elif overall_status == "complete":
        state_label = "已完成本课学习"
        action_label = "查看掌握报告"
        action_href = _report_url(manifest.upload_id, lesson.lesson_id)
    elif overall_status == "active":
        state_label = f"学习中 · 已完成 {completed_count}/5"
        action_label = "继续学习"
        action_href = _lesson_stage_url(manifest.upload_id, lesson.lesson_id, next_stage_kind)
    else:
        state_label = "尚未开始"
        action_label = "开始学习"
        action_href = _lesson_stage_url(manifest.upload_id, lesson.lesson_id, "preview_guide")
    return f"""
    <article class="lesson-card lesson-progress-card progress-{escape(overall_status, quote=True)}">
      <div class="lesson-card-number"><span>第 {index} 课</span><span class="lesson-state">{escape(state_label)}</span></div>
      <div class="lesson-card-copy"><div><span class="tag">{escape(_subject_label(manifest.subject))}</span> <span class="tag">{escape(_status_label(lesson.status))}</span></div><h3>{escape(lesson.title)}</h3><p class="meta">教材第 {lesson.page_start}-{lesson.page_end} 页</p></div>
      {_render_stage_progress(progress, grouped=True)}
      <a class="button lesson-action" href="{escape(action_href, quote=True)}">{escape(action_label)} {icon('arrow')}</a>
    </article>
    """


def _render_stage_progress(
    progress: dict[str, object] | None,
    *,
    stage_kinds: tuple[str, ...] | None = None,
    grouped: bool = False,
) -> str:
    overall_status = str(progress.get("overall_status", "not_started")) if progress else "not_started"
    if overall_status == "legacy_complete":
        return '<p class="legacy-progress">{icon} <span>历史课程已完成，旧记录没有分步数据。</span></p>'.format(icon=icon("check"))
    stored = {
        str(stage.get("kind", "")): str(stage.get("status", "not_started"))
        for stage in (progress.get("stages", []) if progress else [])
        if isinstance(stage, dict)
    }
    def render_stage(kind: str) -> str:
        status = stored.get(kind, "not_started")
        status_label = {"complete": "已完成", "active": "进行中", "not_started": "未开始", "locked": "未解锁"}.get(status, "未开始")
        status_icon = icon("check") if status == "complete" else (icon("clock") if status == "active" else "")
        return (
            f'<span class="stage-step {escape(status, quote=True)}" data-stage-kind="{escape(kind, quote=True)}">'
            f'{status_icon}<span>{escape(_stage_label(kind))}</span><small>{status_label}</small></span>'
        )

    if grouped:
        groups = []
        for group_key, group_label, group_stage_kinds in LESSON_STAGE_GROUPS:
            stages = "".join(render_stage(kind) for kind in group_stage_kinds)
            groups.append(
                f'<section class="stage-group" data-stage-group="{group_key}">'
                f'<strong>{group_label}</strong><div class="stage-group-steps" style="--stage-count:{len(group_stage_kinds)}">'
                f'{stages}</div></section>'
            )
        return f'<div class="stage-progress grouped" aria-label="五步学习进度">{"".join(groups)}</div>'

    visible_stage_kinds = stage_kinds or LESSON_STAGE_ORDER
    rows = "".join(render_stage(kind) for kind in visible_stage_kinds)
    return (
        f'<div class="stage-progress" style="--stage-count:{len(visible_stage_kinds)}" '
        f'aria-label="当前环节学习进度">{rows}</div>'
    )


def _render_progress_report_card(progress: dict[str, object]) -> str:
    overall_status = str(progress.get("overall_status", "active"))
    completed = int(progress.get("completed_count", 0))
    if overall_status == "legacy_complete":
        state = "已完成本课学习（历史记录）"
    elif overall_status == "complete":
        state = "已完成本课学习"
    else:
        state = f"学习中 · 已完成 {completed}/5"
    return f"""
    <article class="completion-report-card">
      <div class="completion-report-head"><div><span class="tag">{escape(_subject_label(str(progress.get('subject', ''))))}</span><h3>{escape(str(progress.get('lesson_title', '未命名课时')))}</h3><p class="meta">{escape(str(progress.get('textbook_title', '')))}</p></div><span class="lesson-state">{escape(state)}</span></div>
      {_render_stage_progress(progress, grouped=True)}
      <div class="report-observed-facts"><span><strong>{int(progress.get('answer_count', 0))}</strong> 学生回答</span><span><strong>{int(progress.get('mistake_count', 0))}</strong> 记录错题</span></div>
    </article>
    """


def _stage_label(stage_kind: str, english: bool = False) -> str:
    labels = {
        "preview_guide": ("预习引导", "Preview Guide"),
        "content_explanation": ("内容讲解", "Content Explanation"),
        "textbook_exercise": ("课本练习", "Textbook Practice"),
        "ai_exercise": ("拓展练习", "Extension Practice"),
        "learning_report": ("学习总结", "Learning Summary"),
    }
    pair = labels.get(stage_kind, (stage_kind, stage_kind))
    return pair[1] if english else pair[0]


def _lesson_stage_url(upload_id: str, lesson_id: str, stage_kind: str) -> str:
    route = {
        "preview_guide": "/classroom",
        "content_explanation": "/classroom",
        "textbook_exercise": "/assessment",
        "ai_exercise": "/assessment",
        "learning_report": "/reports",
    }.get(stage_kind, "/classroom")
    suffix = "" if stage_kind == "learning_report" else f"&stage={quote(stage_kind)}"
    return f"{route}?book={quote(upload_id)}&lesson={quote(lesson_id)}{suffix}"


def _select_lesson(manifests: list[TextbookManifest], query: dict[str, list[str]]):
    if not manifests:
        return None
    book_id = query.get("book", [""])[0]
    lesson_id = query.get("lesson", [""])[0]
    candidates = manifests
    if book_id:
        candidates = [manifest for manifest in manifests if manifest.upload_id == book_id]
    for manifest in candidates:
        for lesson in manifest.lessons:
            if not lesson_id or lesson.lesson_id == lesson_id:
                return manifest, lesson
    return None


def _classroom_url(upload_id: str, lesson_id: str) -> str:
    return f"/classroom?book={quote(upload_id)}&lesson={quote(lesson_id)}"


def _assessment_url(upload_id: str, lesson_id: str) -> str:
    return f"/assessment?book={quote(upload_id)}&lesson={quote(lesson_id)}"


def _report_url(upload_id: str, lesson_id: str) -> str:
    return f"/reports?book={quote(upload_id)}&lesson={quote(lesson_id)}"


def _lesson_pdf_url(upload_id: str, lesson_id: str) -> str:
    return f"/lesson-pdf/{quote(upload_id)}/{quote(lesson_id)}"


def _lesson_page_base_url(upload_id: str, lesson_id: str) -> str:
    return f"/lesson-page/{quote(upload_id)}/{quote(lesson_id)}"


def _subject_label(subject: str) -> str:
    labels = {
        "math": "数学",
        "english": "英语",
        "chinese": "语文",
        "physics": "物理",
        "chemistry": "化学",
        "biology": "生物",
        "history": "历史",
        "geography": "地理",
        "politics": "政治",
        "science": "科学",
        "other": "通用课程",
    }
    normalized = subject.strip().casefold()
    return labels.get(normalized, subject or "未识别")


def _status_label(status: str) -> str:
    labels = {
        "ready": "可上课",
        "needs_review": "需要检查",
        "needs_manual_toc": "需要补充目录",
        "not_pdf": "不是教材文件",
    }
    return labels.get(status.strip().casefold(), status or "未知")
