from datetime import datetime
from flask_login import UserMixin
from database import db


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)


class Quote(db.Model):
    __tablename__ = "quotes"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    quote_text = db.Column(db.Text, nullable=False)
    author = db.Column(db.String(120), nullable=False, default="Unknown")
    category = db.Column(db.String(60))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    is_favorite = db.Column(db.Boolean, default=False, nullable=False)
    source_api = db.Column(db.String(40))
    __table_args__ = (
        db.UniqueConstraint("user_id", "quote_text", "author", name="uq_user_quote_author"),
    )

    def to_dict(self):
        return {"id": self.id, "quote_text": self.quote_text, "author": self.author,
                "category": self.category, "is_favorite": self.is_favorite,
                "source_api": self.source_api,
                "date": self.created_at.strftime("%Y-%m-%d"),
                "time": self.created_at.strftime("%H:%M:%S")}
