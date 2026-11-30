import csv, io
from datetime import datetime
from flask import Blueprint, jsonify, request, current_app, Response
from flask_login import current_user, login_required
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError
from database import db
from models import Quote
from services.quote_service import fetch_random_quote

bp = Blueprint("quotes", __name__)

def user_quotes():
    return Quote.query.filter_by(user_id=current_user.id)


@bp.post("/generate")
@login_required
def generate():
    data = fetch_random_quote(current_app.config["API_TIMEOUT"])
    if data:
        q = user_quotes().filter_by(
            quote_text=data["quote_text"], author=data["author"]
        ).first()
        if q:
            q.created_at = datetime.utcnow()   # avoid duplicate rows; bump history time
        else:
            q = Quote(user_id=current_user.id, **data)
            db.session.add(q)
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            return jsonify(error="Could not save the quote."), 500
        return jsonify(quote=q.to_dict(), fallback=False), 201
    # Fallback: reuse a quote already in history (not re-saved)
    q = user_quotes().order_by(func.random()).first()
    if q:
        return jsonify(quote=q.to_dict(), fallback=True,
                       message="Quote services are unreachable; showing a saved quote."), 200
    return jsonify(error="Quote services are unavailable and history is empty."), 503

@bp.get("/history")
@login_required
def history():
    page = max(request.args.get("page", 1, type=int), 1)
    per_page = min(max(request.args.get("per_page", 10, type=int), 1), 50)
    qry = user_quotes()
    s, author, date = (request.args.get(k, "").strip() for k in ("q", "author", "date"))
    if s:
        like = f"%{s}%"
        qry = qry.filter(Quote.quote_text.ilike(like) | Quote.author.ilike(like))
    if author:
        qry = qry.filter(Quote.author == author)
    if date:
        qry = qry.filter(func.date(Quote.created_at) == date)
    if request.args.get("favorites") == "1":
        qry = qry.filter(Quote.is_favorite.is_(True))
    order = Quote.created_at.asc() if request.args.get("order") == "oldest" else Quote.created_at.desc()
    p = qry.order_by(order, Quote.id).paginate(page=page, per_page=per_page, error_out=False)
    return jsonify(items=[q.to_dict() for q in p.items], page=p.page, pages=p.pages, total=p.total)

@bp.delete("/delete/<int:qid>")
@login_required
def delete(qid):
    q = user_quotes().filter_by(id=qid).first()
    if not q:
        return jsonify(error="Quote not found."), 404
    db.session.delete(q); db.session.commit()
    return jsonify(deleted=qid)

@bp.delete("/clear-history")
@login_required
def clear_history():
    n = user_quotes().delete(); db.session.commit()
    return jsonify(deleted=n)

@bp.post("/favorite/<int:qid>")
@login_required
def favorite(qid):
    q = user_quotes().filter_by(id=qid).first()
    if not q:
        return jsonify(error="Quote not found."), 404
    q.is_favorite = not q.is_favorite
    db.session.commit()
    return jsonify(id=q.id, is_favorite=q.is_favorite)

@bp.get("/export/csv")
@login_required
def export_csv():
    qry = user_quotes()
    if request.args.get("favorites") == "1":
        qry = qry.filter(Quote.is_favorite.is_(True))
    buf = io.StringIO(); w = csv.writer(buf)
    w.writerow(["id", "quote", "author", "category", "date", "time", "favorite", "source"])
    for q in qry.order_by(Quote.created_at.desc()):
        d = q.to_dict()
        w.writerow([d["id"], d["quote_text"], d["author"], d["category"] or "",
                    d["date"], d["time"], d["is_favorite"], d["source_api"]])
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=quotes.csv"})

@bp.get("/analytics")
@login_required
def analytics():
    today = datetime.utcnow().strftime("%Y-%m-%d")
    top = (db.session.query(Quote.author, func.count()).filter(
               Quote.user_id == current_user.id).group_by(Quote.author)
           .order_by(func.count().desc()).limit(5).all())
    quotes = user_quotes()
    return jsonify(total=quotes.count(),
                   favorites=quotes.filter_by(is_favorite=True).count(),
                   today=quotes.filter(func.date(Quote.created_at) == today).count(),
                   top_authors=[{"author": a, "count": c} for a, c in top])
