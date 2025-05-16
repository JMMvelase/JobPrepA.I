from app import db
from flask_login import UserMixin
from datetime import datetime
import json


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    interviews = db.relationship('Interview', backref='user', lazy=True)
    
    def __repr__(self):
        return f'<User {self.username}>'


class InterviewType(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    
    # Relationships
    questions = db.relationship('Question', backref='interview_type', lazy=True)
    interviews = db.relationship('Interview', backref='type', lazy=True)
    
    def __repr__(self):
        return f'<InterviewType {self.name}>'


class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    interview_type_id = db.Column(db.Integer, db.ForeignKey('interview_type.id'), nullable=False)
    text = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50))  # behavioral, technical, etc.
    difficulty = db.Column(db.Integer)  # 1-5 scale
    keywords = db.Column(db.Text)  # JSON list of keywords to look for
    
    def get_keywords(self):
        if self.keywords:
            return json.loads(self.keywords)
        return []

    def __repr__(self):
        return f'<Question {self.id}: {self.text[:30]}...>'


class Interview(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    interview_type_id = db.Column(db.Integer, db.ForeignKey('interview_type.id'), nullable=False)
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    score = db.Column(db.Float)
    feedback = db.Column(db.Text)
    
    # Relationships
    responses = db.relationship('Response', backref='interview', lazy=True, cascade="all, delete-orphan")
    
    def __repr__(self):
        return f'<Interview {self.id}>'
    
    def is_completed(self):
        return self.completed_at is not None


class Response(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    interview_id = db.Column(db.Integer, db.ForeignKey('interview.id'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'), nullable=False)
    audio_path = db.Column(db.String(255))
    transcription = db.Column(db.Text)
    feedback = db.Column(db.Text)
    score = db.Column(db.Float)  # 0-100 score based on feedback
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    question = db.relationship('Question')
    
    def __repr__(self):
        return f'<Response {self.id}>'
