from typing import Optional
from flask import Response, jsonify, Blueprint, request
from auto_kmdb import chatgpt, db
from auto_kmdb.processors.DescriptionProcessor import (
    DESCRIPTION_CHATGPT_MODEL,
    DESCRIPTION_CHATGPT_WEB_SEARCH,
    DESCRIPTION_PROVIDER,
    build_prompt,
    default_chatgpt_model,
)
from auto_kmdb.utils.preprocess import clear_url
from math import ceil
import logging
from datetime import datetime
import csv
import io
import re
import os


keyword_synonyms: list[dict] = db.get_keyword_synonyms()

api = Blueprint("api", __name__, url_prefix="/api")
all_domains: list[dict] = db.get_all_newspapers()

def is_url(text: str) -> bool:
    """Check if the given text is a URL"""
    url_pattern = re.compile(
        r'^https?://'  # http:// or https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain...
        r'localhost|'  # localhost...
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
        r'(?::\d+)?'  # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE)
    return url_pattern.match(text) is not None

def get_session_id(request) -> Optional[str]:
    return request.headers.get("Authorization")


@api.route("/keyword_synonyms", methods=["GET"])
def get_keyword_synonyms():
    return jsonify(keyword_synonyms), 200


@api.route("/articles_by_day.csv", methods=["GET"])
def get_articles_by_day():
    content: Optional[dict] = request.args
    start: str = content.get("from", "2000-01-01")
    end: str = content.get("to", "2050-01-01")
    newspaper_id: Optional[int] = content.get("newspaper_id", None)
    articles_by_day: list[dict] = db.get_articles_by_day(newspaper_id, start, end)

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=articles_by_day[0].keys())

    writer.writeheader()
    writer.writerows(articles_by_day)

    output.seek(0)
    response = Response(output, mimetype="text/csv")
    response.headers["Content-Disposition"] = "attachment; filename=data.csv"

    return response


@api.route("/articles_by_day", methods=["GET"])
def get_articles_by_day_json():
    content: Optional[dict] = request.args
    start: str = content.get("from", "2000-01-01")
    end: str = content.get("to", "2050-01-01")
    newspaper_id: Optional[int] = content.get("newspaper_id", None)
    articles_by_day: list[dict] = db.get_articles_by_day(newspaper_id, start, end)
    for article in articles_by_day:
        if "date" in article and type(article["date"]) == datetime:
            article["date"] = article["date"].strftime("%Y-%m-%d")
    return jsonify(articles_by_day), 200


@api.route("/article_counts", methods=["POST"])
def api_article_counts():
    session_id: Optional[str] = get_session_id(request)
    if not db.validate_session(session_id):
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    content: Optional[dict] = request.json

    if not content:
        return jsonify({}), 400

    start: str = content.get("from", "2000-01-01")
    end: str = content.get("to", "2050-01-01")
    q: str = content.get("q", "")
    domains: dict = content["domain"]
    domain_ids: list[int] = [domain["id"] for domain in domains] if domains else [-1]
    skip_reasin: int = content.get("skip_reason", -1)
    score_bucket: int = content.get("score_bucket", -1)

    # Check if search term is a URL and clean it
    is_url_search = is_url(q)
    cleaned_url = clear_url(q) if is_url_search else ""

    article_counts = db.get_article_counts(
        domain_ids, "%" + q + "%", start, end, skip_reasin, is_url_search, cleaned_url,
        score_bucket=score_bucket,
    )

    return jsonify(article_counts), 200


@api.route("/article/<int:id>", methods=["GET"])
def api_article(id):
    session_id: Optional[str] = get_session_id(request)
    if not db.validate_session(session_id):
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    article = db.get_article(id)

    return jsonify(article), 200


@api.route("/article_by_url", methods=["POST"])
def api_article_by_url():
    """
    Find an article by its source URL and return it with all articles in its group.
    Expects JSON with 'url' field.
    Returns the main article and all grouped articles.
    """
    session_id: Optional[str] = get_session_id(request)
    if not db.validate_session(session_id):
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    content: Optional[dict] = request.json
    
    if not content or "url" not in content:
        return jsonify({"error": "URL mező hiányzik!"}), 400
    
    source_url: str = content["url"].strip()
    
    if not source_url:
        return jsonify({"error": "Üres URL!"}), 400

    try:
        result = db.find_article_by_url_with_group(source_url)
        if result is None:
            return jsonify({"error": "Nem található cikk ezzel az URL-lel!"}), 404
        return jsonify(result), 200
    except Exception as e:
        logging.error(f"Error finding article by URL: {e}")
        return jsonify({"error": "Hiba a keresés során!"}), 500


@api.route("/articles", methods=["POST"])
def api_articles():
    session_id: Optional[str] = get_session_id(request)
    if not db.validate_session(session_id):
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    content: Optional[dict] = request.json

    if not content:
        return jsonify({}), 400

    page: int = content.get("page", 1)
    status: str = content.get("status", "mixed")
    start: str = content.get("from", "2000-01-01")
    end: str = content.get("to", "2050-01-01")
    q: str = content.get("q", "")
    domains: dict = content["domain"]
    domain_ids: list[int] = [domain["id"] for domain in domains] if domains else [-1]
    reverse: bool = content.get("reverse", False)
    skip_reasin: int = content.get("skip_reason", -1)
    score_bucket: int = content.get("score_bucket", -1)

    # Check if search term is a URL and clean it
    is_url_search = is_url(q)
    cleaned_url = clear_url(q) if is_url_search else ""

    try:
        article_response = db.get_articles(
            page,
            status,
            domain_ids,
            "%" + q + "%",
            start,
            end,
            reverse,
            skip_reasin,
            is_url_search,
            cleaned_url,
            score_bucket=score_bucket,
        )
        if article_response is None:
            return jsonify({"error": "Hiba a lekérés során!"}), 500
        length, articles = article_response
        articles = db.group_articles(articles)

        return jsonify({"pages": ceil(length / 10), "articles": articles}), 200
    except Exception as e:
        logging.error(f"Error fetching articles: {e}")
        return jsonify({"error": "Hiba a lekérés során!"}), 500


@api.route("/annote/negative", methods=["POST"])
def not_corruption():
    session_id: Optional[str] = get_session_id(request)
    user_id: Optional[int | bool] = db.validate_session(session_id)
    if not user_id:
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    content: Optional[dict] = request.json

    if not content:
        return jsonify({}), 400

    id: int = content["id"]
    reason: int = content["reason"]
    db.annote_negative(id, reason, user_id)
    return jsonify({}), 200


@api.route("/annote/force_accept", methods=["POST"])
def force_accept():
    session_id: Optional[str] = get_session_id(request)
    user_id: Optional[int | bool] = db.validate_session(session_id)
    if not user_id:
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    content: Optional[dict] = request.json

    if not content:
        return jsonify({}), 400

    id: int = content["id"]
    db.force_accept_article(id, user_id)
    return jsonify({}), 200


@api.route("/retry_article", methods=["POST"])
def retry_article():
    session_id: Optional[str] = get_session_id(request)
    user_id: Optional[int | bool] = db.validate_session(session_id)
    if not user_id:
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    content: Optional[dict] = request.json

    if not content:
        return jsonify({}), 400

    id: int = content["id"]
    db.retry_article(id)
    return jsonify({}), 200


@api.route("/process_and_accept", methods=["POST"])
def process_and_accept():
    session_id: Optional[str] = get_session_id(request)
    user_id = db.validate_session(session_id)
    if not user_id:
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    content: Optional[dict] = request.json

    if not content:
        return jsonify({}), 400

    article_id: int = content["article_id"]
    db.process_and_accept_article(article_id, user_id)
    return jsonify({}), 200


@api.route("/annote/pick_out", methods=["POST"])
def pick_out():
    session_id: Optional[str] = get_session_id(request)
    user_id: Optional[int | bool] = db.validate_session(session_id)
    if not user_id:
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    content: Optional[dict] = request.json

    if not content:
        return jsonify({}), 400

    id: int = content["id"]
    db.pick_out_article(id, user_id)
    return jsonify({}), 200


@api.route("/annote/positive", methods=["POST"])
@api.route("/change/positive", methods=["POST"])
@api.route("/edit/positive", methods=["POST"])
def annote():
    session_id: Optional[str] = get_session_id(request)
    user_id = db.validate_session(session_id)
    if not user_id:
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    content: Optional[dict] = request.json

    if not content:
        return jsonify({}), 400

    id: int = content["id"]

    correct_annotations: dict[Optional[int], str] = {
        None: "/api/annote/positive",
        1: "/api/edit/positive",
        0: "/api/change/positive",
    }
    annotation_label: Optional[int] = db.get_article_annotation(id)
    if request.path != correct_annotations[annotation_label]:
        return (
            jsonify(
                {
                    "error": "Szerkesztés közben megváltozott a cikk státusza. Kérlek töltsd újra az oldalt!"
                }
            ),
            409,
        )

    content: Optional[dict] = request.json

    if not content:
        return jsonify({}), 400

    url = content["url"]
    title = content["title"]
    description = content["description"]
    text = content["text"]
    persons = content["positive_persons"]
    institutions = content["positive_institutions"]
    places = content["positive_places"]
    others = content["tags"]
    newspaper_id = content["newspaper_id"]
    newspaper_name = content["newspaper_name"]
    is_active = content["active"]
    pub_date = content["pub_date"]
    parsed_date = datetime.strptime(pub_date, "%a, %d %b %Y %H:%M:%S %Z")
    category = 0
    if "category" in content:
        category: int = content["category"]
    file_ids = []
    if "file_ids" in content:
        file_ids: list[int] = content["file_ids"]

    if (
        db.url_exists_in_kmdb(url)
        and request.path == "/api/annote/positive"
    ):
        return (
            jsonify(
                {
                    "error": "Ez a cikk url alapján már szerepel az adatbázisban. Valószínűleg az autokmdb-n kívülről lett hozzáadva."
                }
            ),
            409,
        )

    db.annote_positive(
        id,
        url,
        title,
        title,
        description,
        text,
        persons,
        institutions,
        places,
        newspaper_id,
        newspaper_name,
        user_id,
        is_active,
        category,
        others,
        file_ids,
        parsed_date,
    )
    return jsonify({}), 200


@api.route("/add_url", methods=["POST"])
def add_url():
    # Check authorization: either API key or session
    api_key = request.headers.get("X-API-Key")
    expected_api_key = os.environ.get("API_KEY")

    # Try API key first
    if expected_api_key and api_key == expected_api_key:
        # API key is valid, use a default user_id or skip user_id requirement
        user_id = int(os.environ.get("PROCESS_OLD_USER_ID", 1))
    else:
        # Fall back to session validation
        session_id: Optional[str] = get_session_id(request)
        user_id = db.validate_session(session_id)
        if not user_id:
            return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    content: Optional[dict] = request.json

    if not content:
        return jsonify({}), 400

    url: str = content["url"]
    if len(url) > db.URL_MAX_LENGTH:
        return jsonify({"error": f"Az URL túl hosszú (legfeljebb {db.URL_MAX_LENGTH} karakter)"}), 400
    if db.check_url_exists(url):
        return jsonify({"error": "Cikk már létezik"}), 400
    db.init_news(
        "manual" if not api_key else "api",
        url,
        url,
        content["newspaper_name"],
        content["newspaper_id"],
        user_id,
        None,
    )
    return jsonify({}), 200


@api.route("/all_labels", methods=["GET"])
def all_labels():
    session_id: Optional[str] = get_session_id(request)
    if not db.validate_session(session_id):
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    return (
        jsonify(
            {
                "person": db.get_all_persons_freq(),
                "institution": db.get_all_institutions_freq(),
                "place": db.get_all_places_freq(),
                "keywords": db.get_all_others_freq(),
                "domains": db.get_all_newspapers(),
                "files": db.get_all_files_freq(),
            }
        ),
        200,
    )


@api.route("/similar_institutions", methods=["GET"])
def similar_institutions():
    session_id: Optional[str] = get_session_id(request)
    if not db.validate_session(session_id):
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    name: str = request.args.get("name", "").strip()
    if len(name) < 3:
        return jsonify([]), 200
    return jsonify(db.find_similar_institutions(name, limit=5, min_score=0.7)), 200


@api.route("/domains", methods=["GET"])
def domains():
    session_id: Optional[str] = get_session_id(request)

    return (
        jsonify(
            {
                "domains": all_domains,
            }
        ),
        200,
    )


@api.route("/status")
def hello():
    return "OK"


@api.route("/login", methods=["POST"])
def login():
    """
    Authenticate user and create session.
    Expects JSON with 'username' and 'password' fields.
    Sets session cookie on successful authentication.
    """
    content: Optional[dict] = request.json
    
    if not content:
        return jsonify({"error": "Missing request body"}), 400
    
    username: str = content.get("username", "")
    password: str = content.get("password", "")
    
    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400
    
    user_id = db.validate_user_credentials(username, password)
    if not user_id:
        return jsonify({"error": "Invalid credentials"}), 401

    session_id = db.create_user_session(user_id)
    response = jsonify({"success": True, "message": "Login successful", "session_id": session_id})
    return response, 200


@api.route("/descriptions", methods=["GET"])
def api_descriptions():
    session_id: Optional[str] = get_session_id(request)
    if not db.validate_session(session_id):
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    status: str = request.args.get("status", "review")
    page: int = request.args.get("page", 1, type=int)
    if status not in db.DESCRIPTION_LIST_STATUSES:
        return jsonify({"error": "Ismeretlen státusz!"}), 400

    length, descriptions = db.get_descriptions(status, page)
    return jsonify(
        {
            "pages": ceil(length / db.DESCRIPTIONS_PAGE_SIZE),
            "descriptions": descriptions,
            "counts": db.get_description_counts(),
        }
    ), 200


@api.route("/descriptions", methods=["POST"])
def api_add_description():
    session_id: Optional[str] = get_session_id(request)
    user_id = db.validate_session(session_id)
    if not user_id:
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    content: Optional[dict] = request.json

    if not content:
        return jsonify({}), 400

    entity_type: str = content.get("entity_type", "")
    entity_id: int = content.get("entity_id", 0)
    if entity_type not in db.DESCRIPTION_ENTITY_TABLES:
        return jsonify({"error": "Ismeretlen entitás típus!"}), 400

    # The prompt edited on the UI, otherwise it is built when the request is processed.
    custom_system_instruction = str(content.get("system_instruction") or "").strip() or None
    custom_prompt = str(content.get("prompt") or "").strip() or None
    if bool(custom_system_instruction) != bool(custom_prompt):
        return jsonify({"error": "A rendszerprompt és a prompt sem lehet üres!"}), 400

    entity = db.get_description_entity(entity_type, entity_id)
    if entity is None:
        return jsonify({"error": "Nem található az entitás!"}), 404

    id = db.add_description_request(
        entity_type, entity_id, entity["name"], user_id, custom_system_instruction, custom_prompt
    )
    if id is None:
        return jsonify({"error": "Ehhez már van feldolgozás alatt álló vagy ellenőrizendő leírás!"}), 409
    return jsonify({"id": id}), 200


@api.route("/descriptions/prompt", methods=["GET"])
def api_description_prompt():
    """Prompt that would be sent to the model for the entity, without sending it."""
    session_id: Optional[str] = get_session_id(request)
    if not db.validate_session(session_id):
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    entity_type: str = request.args.get("entity_type", "")
    entity_id: int = request.args.get("entity_id", 0, type=int)
    if entity_type not in db.DESCRIPTION_ENTITY_TABLES:
        return jsonify({"error": "Ismeretlen entitás típus!"}), 400

    try:
        built = build_prompt(entity_type, entity_id)
    except ValueError as e:
        return jsonify({"error": str(e)}), 404
    return jsonify(
        {
            "system_instruction": built["system_instruction"],
            "prompt": built["prompt"],
            "web_search": built["web_search"],
            "article_count": len(built["sources"]),
        }
    ), 200


@api.route("/descriptions/<int:id>", methods=["GET"])
def api_description(id):
    session_id: Optional[str] = get_session_id(request)
    if not db.validate_session(session_id):
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    description = db.get_description(id)
    if description is None:
        return jsonify({"error": "Nem található a leírás!"}), 404

    # Accepting overwrites what is in the KMDB now, not what the suggestion was generated from.
    entity = db.get_description_entity(description["entity_type"], description["entity_id"])
    description["current_teaser"] = entity["teaser"] if entity else ""
    description["current_bodytext"] = entity["bodytext"] if entity else ""
    description["url"] = entity["url"] if entity else None
    return jsonify(description), 200


@api.route("/descriptions/<int:id>/accept", methods=["POST"])
def api_accept_description(id):
    session_id: Optional[str] = get_session_id(request)
    user_id = db.validate_session(session_id)
    if not user_id:
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    content: Optional[dict] = request.json

    # The edited HTML, an empty editor still sends an empty paragraph.
    if not content or not db.html_to_text(content.get("description", "")):
        return jsonify({"error": "Üres leírás!"}), 400

    if not db.accept_description(id, content["description"], user_id):
        return jsonify({"error": "A leírás már nem ellenőrizendő, vagy az entitás már nem létezik. Töltsd újra az oldalt!"}), 409
    return jsonify({}), 200


@api.route("/descriptions/<int:id>/reject", methods=["POST"])
def api_reject_description(id):
    session_id: Optional[str] = get_session_id(request)
    user_id = db.validate_session(session_id)
    if not user_id:
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    if not db.reject_description(id, user_id):
        return jsonify({"error": "A leírás már nem ellenőrizendő. Töltsd újra az oldalt!"}), 409
    return jsonify({}), 200


@api.route("/descriptions/<int:id>/retry", methods=["POST"])
def api_retry_description(id):
    session_id: Optional[str] = get_session_id(request)
    user_id = db.validate_session(session_id)
    if not user_id:
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    if not db.requeue_description(id, user_id):
        return jsonify({"error": "Ez a leírás nem generálható újra. Töltsd újra az oldalt!"}), 409
    return jsonify({}), 200


def chatgpt_status() -> dict:
    status = {
        "provider": DESCRIPTION_PROVIDER,
        "web_search": DESCRIPTION_CHATGPT_WEB_SEARCH,
        "model": chatgpt.chosen_model() or DESCRIPTION_CHATGPT_MODEL or None,
        "default_model": DESCRIPTION_CHATGPT_MODEL or None,
        "models": None,
        **chatgpt.status(),
    }
    if status["connected"] and status["plan_usage"]:
        try:
            models = chatgpt.list_models()
            status["default_model"] = default_chatgpt_model()
            status["model"] = status["model"] or status["default_model"]
            # The configured or the chosen model may not be listed, but it is still offered.
            for slug in dict.fromkeys([status["default_model"], status["model"]]):
                if all(m["slug"] != slug for m in models):
                    models = [*models, {"slug": slug, "display_name": slug}]
            status["models"] = models
        except Exception as e:
            logging.warning(f"Could not list the ChatGPT models: {e}")
    return status


@api.route("/chatgpt/model", methods=["POST"])
def api_chatgpt_model():
    session_id: Optional[str] = get_session_id(request)
    if not db.validate_session(session_id):
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    content: dict = request.json or {}
    model = content.get("model")
    try:
        default = default_chatgpt_model()
        if model != default and all(m["slug"] != model for m in chatgpt.list_models()):
            return jsonify({"error": f"Ez a modell nem érhető el a ChatGPT fiókkal: {model}"}), 400
    except (chatgpt.ChatGPTUnavailable, ValueError) as e:
        return jsonify({"error": f"Nem sikerült lekérni a ChatGPT modelleket: {e}"}), 503
    # Choosing the default is not kept, so a later change of DESCRIPTION_CHATGPT_MODEL applies.
    chatgpt.choose_model(None if model == default else model)
    return jsonify(chatgpt_status()), 200


@api.route("/chatgpt", methods=["GET"])
def api_chatgpt_status():
    session_id: Optional[str] = get_session_id(request)
    if not db.validate_session(session_id):
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401
    return jsonify(chatgpt_status()), 200


@api.route("/chatgpt/login", methods=["POST"])
def api_chatgpt_login():
    session_id: Optional[str] = get_session_id(request)
    if not db.validate_session(session_id):
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    content: dict = request.json or {}
    return jsonify({"url": chatgpt.start_login(bool(content.get("new_account")))}), 200


@api.route("/chatgpt/callback", methods=["POST"])
def api_chatgpt_callback():
    session_id: Optional[str] = get_session_id(request)
    if not db.validate_session(session_id):
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    content: dict = request.json or {}
    try:
        chatgpt.finish_login(content.get("url", ""))
    except chatgpt.LoginError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify(chatgpt_status()), 200


@api.route("/chatgpt/logout", methods=["POST"])
def api_chatgpt_logout():
    session_id: Optional[str] = get_session_id(request)
    if not db.validate_session(session_id):
        return jsonify({"error": "Nem vagy bejelentkezve!"}), 401

    revoked = chatgpt.logout()
    return jsonify({**chatgpt_status(), "revoked": revoked}), 200
