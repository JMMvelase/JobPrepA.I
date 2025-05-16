from models import InterviewType, Question, Interview, Response
from app import db
from sqlalchemy import func
import json

def get_interview_types():
    """Retrieve all available interview types"""
    return InterviewType.query.all()

def get_questions_for_interview(interview_type_id):
    """Retrieve questions for a specific interview type"""
    return Question.query.filter_by(interview_type_id=interview_type_id).all()

def analyze_response(question, transcription, keywords):
    """
    Basic analysis of a user's response
    Returns a tuple of (feedback, score)
    """
    feedback = []
    score = 0
    
    # Check response length
    word_count = len(transcription.split())
    if word_count < 30:
        feedback.append("Your response is quite short. Consider elaborating more.")
        score -= 10
    elif word_count > 300:
        feedback.append("Your response is quite lengthy. Consider being more concise.")
        score -= 5
    else:
        feedback.append("Your response length is appropriate.")
        score += 10
    
    # Check for keywords
    keywords_found = []
    for keyword in keywords:
        if keyword.lower() in transcription.lower():
            keywords_found.append(keyword)
    
    keyword_percentage = len(keywords_found) / len(keywords) if keywords else 0
    
    if keyword_percentage > 0.7:
        feedback.append(f"Excellent: You covered {len(keywords_found)} key points we were looking for.")
        score += 30
    elif keyword_percentage > 0.4:
        feedback.append(f"Good: You mentioned {len(keywords_found)} important points. Consider also discussing: {', '.join(set(keywords) - set(keywords_found))}.")
        score += 20
    else:
        feedback.append(f"You could include more key points in your answer. Consider talking about: {', '.join(set(keywords) - set(keywords_found))}.")
        score += 10
    
    # Starting score is 50 (average)
    final_score = min(100, max(0, 50 + score))
    
    return "\n".join(feedback), final_score

def save_interview_results(interview_id, feedback, score):
    """Save the overall feedback and score for an interview"""
    interview = Interview.query.get(interview_id)
    if interview:
        interview.feedback = feedback
        interview.score = score
        db.session.commit()
        return True
    return False

def get_user_interview_stats(user_id):
    """Get statistics about a user's interview performance"""
    # Total interviews
    total_interviews = Interview.query.filter_by(user_id=user_id).count()
    
    # Completed interviews
    completed_interviews = Interview.query.filter(
        Interview.user_id == user_id,
        Interview.completed_at.isnot(None)
    ).count()
    
    # Average score
    avg_score = db.session.query(func.avg(Interview.score)) \
        .filter(
            Interview.user_id == user_id,
            Interview.score.isnot(None)
        ).scalar() or 0
    
    # Recent interviews
    recent_interviews = Interview.query \
        .filter_by(user_id=user_id) \
        .order_by(Interview.started_at.desc()) \
        .limit(5) \
        .all()
    
    return {
        'total_interviews': total_interviews,
        'completed_interviews': completed_interviews,
        'avg_score': round(avg_score, 1),
        'recent_interviews': recent_interviews
    }
