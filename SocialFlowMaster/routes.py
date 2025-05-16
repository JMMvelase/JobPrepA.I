import os
import time
import json
from datetime import datetime
from flask import render_template, request, redirect, url_for, jsonify, session, flash, send_file
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from app import app, db
from models import User, InterviewType, Question, Interview, Response
from services.interview_service import get_interview_types, get_questions_for_interview, analyze_response, save_interview_results
from services.audio_service import text_to_speech, speech_to_text
from services.openai_service import analyze_interview_response

# Home route
@app.route('/')
def index():
    interview_types = get_interview_types()
    return render_template('index.html', interview_types=interview_types)

# User registration and authentication routes
@app.route('/register', methods=['POST'])
def register():
    username = request.form.get('username')
    email = request.form.get('email')
    password = request.form.get('password')
    
    # Check if user already exists
    existing_user = User.query.filter_by(username=username).first()
    if existing_user:
        flash('Username already exists')
        return redirect(url_for('index'))
    
    existing_email = User.query.filter_by(email=email).first()
    if existing_email:
        flash('Email already in use')
        return redirect(url_for('index'))
    
    # Create new user
    new_user = User(
        username=username,
        email=email,
        password_hash=generate_password_hash(password)
    )
    
    db.session.add(new_user)
    db.session.commit()
    
    session['user_id'] = new_user.id
    flash('Account created successfully')
    return redirect(url_for('index'))

@app.route('/login', methods=['POST'])
def login():
    username = request.form.get('username')
    password = request.form.get('password')
    
    user = User.query.filter_by(username=username).first()
    
    if not user or not check_password_hash(user.password_hash, password):
        flash('Invalid username or password')
        return redirect(url_for('index'))
    
    session['user_id'] = user.id
    flash('Login successful')
    return redirect(url_for('index'))

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('interview_id', None)
    flash('You have been logged out')
    return redirect(url_for('index'))

@app.route('/profile')
def profile():
    if 'user_id' not in session:
        flash('Please login to view your profile')
        return redirect(url_for('index'))
    
    user = User.query.get(session['user_id'])
    interviews = Interview.query.filter_by(user_id=user.id).order_by(Interview.started_at.desc()).all()
    
    return render_template('profile.html', user=user, interviews=interviews)

# Interview routes
@app.route('/start_interview', methods=['POST'])
def start_interview():
    if 'user_id' not in session:
        flash('Please login to start an interview')
        return redirect(url_for('index'))
    
    interview_type_id = request.form.get('interview_type_id')
    
    new_interview = Interview(
        user_id=session['user_id'],
        interview_type_id=interview_type_id,
        started_at=datetime.utcnow()
    )
    
    db.session.add(new_interview)
    db.session.commit()
    
    session['interview_id'] = new_interview.id
    
    return redirect(url_for('conduct_interview'))

@app.route('/interview')
def conduct_interview():
    if 'interview_id' not in session:
        flash('No active interview')
        return redirect(url_for('index'))
    
    interview_id = session['interview_id']
    interview = Interview.query.get(interview_id)
    
    if not interview:
        flash('Interview not found')
        return redirect(url_for('index'))
    
    interview_type = InterviewType.query.get(interview.interview_type_id)
    questions = get_questions_for_interview(interview.interview_type_id)
    
    # Convert questions to serializable format
    serializable_questions = []
    for q in questions:
        serializable_questions.append({
            'id': q.id,
            'text': q.text,
            'category': q.category,
            'difficulty': q.difficulty
        })
    
    # Get response data if available
    responses = Response.query.filter_by(interview_id=interview_id).all()
    response_data = {r.question_id: r for r in responses}
    
    return render_template(
        'interview.html', 
        interview=interview, 
        interview_type=interview_type, 
        questions=serializable_questions,
        responses=response_data
    )

@app.route('/get_question/<int:question_id>')
def get_question(question_id):
    question = Question.query.get_or_404(question_id)
    
    # Generate audio file for the question
    audio_filename = f"question_{question_id}_{int(time.time())}.mp3"
    audio_path = os.path.join(app.config['UPLOAD_FOLDER'], audio_filename)
    text_to_speech(question.text, audio_path)
    
    return jsonify({
        'id': question.id,
        'text': question.text,
        'audio_url': url_for('static', filename=f'uploads/{audio_filename}')
    })

@app.route('/submit_response', methods=['POST'])
def submit_response():
    if 'interview_id' not in session:
        return jsonify({'error': 'No active interview'}), 400
    
    interview_id = session['interview_id']
    question_id = request.form.get('question_id')
    audio_data = request.files.get('audio')
    
    if not audio_data:
        return jsonify({'error': 'No audio data provided'}), 400
    
    # Save audio file
    filename = secure_filename(f"response_{interview_id}_{question_id}_{int(time.time())}.webm")
    audio_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    audio_data.save(audio_path)
    
    # Transcribe audio
    try:
        transcription = speech_to_text(audio_path)
    except Exception as e:
        return jsonify({'error': f'Transcription error: {str(e)}'}), 500
    
    # Get the question
    question = Question.query.get(question_id)
    
    # Analyze response using OpenAI
    feedback, score = analyze_interview_response(
        question.text, 
        transcription, 
        question.get_keywords()
    )
    
    # Save response
    response = Response(
        interview_id=interview_id,
        question_id=question_id,
        audio_path=filename,
        transcription=transcription,
        feedback=feedback,
        score=score
    )
    
    db.session.add(response)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'transcription': transcription,
        'feedback': feedback,
        'score': score
    })

@app.route('/complete_interview', methods=['POST'])
def complete_interview():
    if 'interview_id' not in session:
        return jsonify({'error': 'No active interview'}), 400
    
    interview_id = session['interview_id']
    interview = Interview.query.get(interview_id)
    
    if not interview:
        return jsonify({'error': 'Interview not found'}), 404
    
    # Calculate overall score and generate final feedback
    responses = Response.query.filter_by(interview_id=interview_id).all()
    
    if not responses:
        return jsonify({'error': 'No responses found for this interview'}), 400
    
    # Calculate average score
    total_score = sum(r.score for r in responses if r.score is not None)
    average_score = total_score / len(responses) if responses else 0
    
    # Generate overall feedback
    feedback_points = [r.feedback for r in responses if r.feedback]
    overall_feedback = "\n\n".join(feedback_points)
    
    # Update interview record
    interview.completed_at = datetime.utcnow()
    interview.score = average_score
    interview.feedback = overall_feedback
    
    db.session.commit()
    
    # Clear the interview from session
    session.pop('interview_id', None)
    
    return jsonify({
        'success': True,
        'score': average_score,
        'feedback': overall_feedback,
        'redirect': url_for('interview_results', interview_id=interview_id)
    })

@app.route('/interview_results/<int:interview_id>')
def interview_results(interview_id):
    interview = Interview.query.get_or_404(interview_id)
    
    # Check if the current user is the owner of this interview
    if 'user_id' not in session or session['user_id'] != interview.user_id:
        flash('You do not have permission to view these results')
        return redirect(url_for('index'))
    
    interview_type = InterviewType.query.get(interview.interview_type_id)
    responses = Response.query.filter_by(interview_id=interview_id).all()
    
    # Get questions for each response
    questions = {}
    for response in responses:
        questions[response.question_id] = Question.query.get(response.question_id)
    
    return render_template(
        'history.html',
        interview=interview,
        interview_type=interview_type,
        responses=responses,
        questions=questions
    )

@app.route('/get_audio/<path:filename>')
def get_audio(filename):
    return send_file(os.path.join(app.config['UPLOAD_FOLDER'], filename))

# Setup default data for the application
@app.route('/setup_defaults', methods=['GET'])
def setup_defaults():
    # Check if we already have interview types
    if InterviewType.query.count() > 0:
        # Clean up by removing all existing data and recreating it
        Question.query.delete()
        InterviewType.query.delete()
        db.session.commit()
    
    # Create interview types
    types = [
        {
            'name': 'Software Engineering', 
            'description': 'Technical and behavioral questions for software engineering roles'
        },
        {
            'name': 'Product Management', 
            'description': 'Questions focused on product strategy, execution, and leadership'
        },
        {
            'name': 'Data Science', 
            'description': 'Technical questions about statistics, machine learning, and data analysis'
        },
        {
            'name': 'Behavioral Interview', 
            'description': 'General behavioral questions applicable to most roles'
        },
        {
            'name': 'Most Common Questions', 
            'description': 'The most frequently asked interview questions across all job types'
        }
    ]
    
    for t in types:
        type_obj = InterviewType(name=t['name'], description=t['description'])
        db.session.add(type_obj)
    
    db.session.commit()
    
    # Add sample questions
    questions = [
        # Software Engineering questions
        {
            'type': 'Software Engineering',
            'text': 'Tell me about a complex technical challenge you faced and how you solved it.',
            'category': 'behavioral',
            'difficulty': 3,
            'keywords': json.dumps(['challenge', 'problem-solving', 'technical', 'solution', 'teamwork'])
        },
        {
            'type': 'Software Engineering',
            'text': 'Explain the concept of object-oriented programming and its principles.',
            'category': 'technical',
            'difficulty': 3,
            'keywords': json.dumps(['encapsulation', 'inheritance', 'polymorphism', 'abstraction', 'classes', 'objects'])
        },
        {
            'type': 'Software Engineering',
            'text': 'How would you approach debugging a complex issue in production?',
            'category': 'technical',
            'difficulty': 4,
            'keywords': json.dumps(['logging', 'monitoring', 'reproduction', 'root cause', 'testing', 'debugging'])
        },
        {
            'type': 'Software Engineering',
            'text': 'What is your experience with CI/CD pipelines?',
            'category': 'technical',
            'difficulty': 3,
            'keywords': json.dumps(['continuous integration', 'continuous deployment', 'automation', 'testing', 'delivery', 'pipeline'])
        },
        {
            'type': 'Software Engineering',
            'text': 'How do you ensure code quality in your projects?',
            'category': 'technical',
            'difficulty': 3,
            'keywords': json.dumps(['code review', 'testing', 'linting', 'documentation', 'coding standards', 'refactoring'])
        },
        
        # Product Management questions
        {
            'type': 'Product Management',
            'text': 'How do you prioritize features for a product roadmap?',
            'category': 'technical',
            'difficulty': 3,
            'keywords': json.dumps(['prioritization', 'stakeholders', 'value', 'metrics', 'user feedback', 'business goals'])
        },
        {
            'type': 'Product Management',
            'text': 'Describe a time when you had to make a difficult product decision with limited data.',
            'category': 'behavioral',
            'difficulty': 4,
            'keywords': json.dumps(['decision-making', 'uncertainty', 'data', 'risk', 'outcome', 'process'])
        },
        {
            'type': 'Product Management',
            'text': 'How do you balance customer needs with business objectives?',
            'category': 'technical',
            'difficulty': 4,
            'keywords': json.dumps(['customer-centric', 'business goals', 'trade-offs', 'value proposition', 'ROI', 'strategy'])
        },
        {
            'type': 'Product Management',
            'text': 'Describe your approach to gathering and incorporating user feedback.',
            'category': 'technical',
            'difficulty': 3,
            'keywords': json.dumps(['user research', 'interviews', 'surveys', 'analytics', 'usability testing', 'iteration'])
        },
        
        # Data Science questions
        {
            'type': 'Data Science',
            'text': 'Explain the difference between supervised and unsupervised learning with examples.',
            'category': 'technical',
            'difficulty': 3,
            'keywords': json.dumps(['supervised', 'unsupervised', 'labeled data', 'clustering', 'classification', 'regression'])
        },
        {
            'type': 'Data Science',
            'text': 'How would you handle missing data in a dataset?',
            'category': 'technical',
            'difficulty': 3,
            'keywords': json.dumps(['imputation', 'mean', 'median', 'deletion', 'modeling', 'missing at random'])
        },
        {
            'type': 'Data Science',
            'text': 'How do you communicate complex data insights to non-technical stakeholders?',
            'category': 'behavioral',
            'difficulty': 3,
            'keywords': json.dumps(['visualization', 'storytelling', 'simplification', 'business impact', 'communication', 'translation'])
        },
        {
            'type': 'Data Science',
            'text': 'Describe a time when your data analysis led to an important business decision.',
            'category': 'behavioral',
            'difficulty': 4,
            'keywords': json.dumps(['analysis', 'impact', 'decision-making', 'results', 'business value', 'metrics'])
        },
        
        # Behavioral Interview questions
        {
            'type': 'Behavioral Interview',
            'text': 'Tell me about a time when you had to work with a difficult team member.',
            'category': 'behavioral',
            'difficulty': 2,
            'keywords': json.dumps(['conflict', 'communication', 'resolution', 'teamwork', 'collaboration', 'compromise'])
        },
        {
            'type': 'Behavioral Interview',
            'text': 'Describe a situation where you failed and what you learned from it.',
            'category': 'behavioral',
            'difficulty': 3,
            'keywords': json.dumps(['failure', 'learning', 'growth', 'reflection', 'adaptation', 'improvement'])
        },
        {
            'type': 'Behavioral Interview',
            'text': 'How do you handle working under pressure or with tight deadlines?',
            'category': 'behavioral',
            'difficulty': 2,
            'keywords': json.dumps(['pressure', 'deadlines', 'stress', 'prioritization', 'time management', 'focus'])
        },
        {
            'type': 'Behavioral Interview',
            'text': 'Tell me about a time you demonstrated leadership skills.',
            'category': 'behavioral',
            'difficulty': 3,
            'keywords': json.dumps(['leadership', 'initiative', 'guidance', 'responsibility', 'direction', 'influence'])
        },
        {
            'type': 'Behavioral Interview',
            'text': 'How do you handle receiving negative feedback?',
            'category': 'behavioral',
            'difficulty': 2,
            'keywords': json.dumps(['feedback', 'growth', 'criticism', 'improvement', 'openness', 'reflection'])
        },
        
        # Most Common Questions
        {
            'type': 'Most Common Questions',
            'text': 'Tell me about yourself.',
            'category': 'behavioral',
            'difficulty': 1,
            'keywords': json.dumps(['background', 'experience', 'skills', 'relevant', 'concise', 'value'])
        },
        {
            'type': 'Most Common Questions',
            'text': 'Why are you interested in this position?',
            'category': 'behavioral',
            'difficulty': 2,
            'keywords': json.dumps(['motivation', 'interest', 'company knowledge', 'role fit', 'career goals', 'passion'])
        },
        {
            'type': 'Most Common Questions',
            'text': 'What are your greatest strengths?',
            'category': 'behavioral',
            'difficulty': 2,
            'keywords': json.dumps(['strengths', 'self-awareness', 'relevant skills', 'examples', 'achievements', 'value'])
        },
        {
            'type': 'Most Common Questions',
            'text': 'What is your greatest weakness?',
            'category': 'behavioral',
            'difficulty': 3,
            'keywords': json.dumps(['self-awareness', 'improvement', 'learning', 'honesty', 'development', 'growth'])
        },
        {
            'type': 'Most Common Questions',
            'text': 'Where do you see yourself in five years?',
            'category': 'behavioral',
            'difficulty': 2,
            'keywords': json.dumps(['career goals', 'ambition', 'development', 'realistic', 'commitment', 'growth'])
        },
        {
            'type': 'Most Common Questions',
            'text': 'Describe a challenge you faced at work and how you dealt with it.',
            'category': 'behavioral',
            'difficulty': 3,
            'keywords': json.dumps(['problem-solving', 'challenge', 'action', 'result', 'learning', 'initiative'])
        },
        {
            'type': 'Most Common Questions',
            'text': 'Why should we hire you?',
            'category': 'behavioral',
            'difficulty': 3,
            'keywords': json.dumps(['value proposition', 'unique skills', 'fit', 'contribution', 'achievements', 'differentiators'])
        }
    ]
    
    for q in questions:
        type_obj = InterviewType.query.filter_by(name=q['type']).first()
        if type_obj:
            question_obj = Question(
                interview_type_id=type_obj.id,
                text=q['text'],
                category=q['category'],
                difficulty=q['difficulty'],
                keywords=q['keywords']
            )
            db.session.add(question_obj)
    
    db.session.commit()
    
    return jsonify({'message': 'Default data created successfully'})
