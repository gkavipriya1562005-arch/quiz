from flask import Flask, render_template, redirect, url_for, flash, request, session, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from models import db, User, TeacherApplication, Subject, Quiz, Question, Result
from database import init_db
from datetime import datetime, timedelta
import bcrypt
import json

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///quiz.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'index'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.context_processor
def utility_processor():
    return {'now': datetime.now}

# ==================== HOME & AUTH ROUTES ====================
@app.route('/')
def index():
    subjects = Subject.query.all()
    return render_template('index.html', subjects=subjects)

@app.route('/login', methods=['POST'])
def login():
    email = request.form['email']
    password = request.form['password']
    user = User.query.filter_by(email=email).first()
    
    if user and bcrypt.checkpw(password.encode('utf-8'), user.password.encode('utf-8')):
        if user.role == 'teacher_pending':
            flash('Your teacher application is pending admin approval!', 'warning')
            return redirect(url_for('index'))
        
        login_user(user)
        if user.role == 'admin':
            return redirect(url_for('admin_dashboard'))
        elif user.role == 'teacher':
            return redirect(url_for('teacher_dashboard'))
        else:
            return redirect(url_for('student_dashboard'))
    else:
        flash('Invalid email or password', 'danger')
        return redirect(url_for('index'))

@app.route('/register/student', methods=['POST'])
def register_student():
    name = request.form['name']
    email = request.form['email']
    phone = request.form['phone']
    password = request.form['password']
    
    existing = User.query.filter_by(email=email).first()
    if existing:
        flash('Email already registered!', 'danger')
        return redirect(url_for('index'))
    
    hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
    
    new_student = User(
        name=name,
        email=email,
        phone=phone,
        password=hashed_password.decode('utf-8'),
        role='student'
    )
    
    db.session.add(new_student)
    db.session.commit()
    
    flash('Student registration successful! Please login.', 'success')
    return redirect(url_for('index'))

@app.route('/register/teacher', methods=['POST'])
def register_teacher():
    name = request.form['name']
    email = request.form['email']
    phone = request.form['phone']
    password = request.form['password']
    qualification = request.form['qualification']
    experience = request.form['experience']
    subject_expertise = request.form['subject_expertise']
    
    existing = User.query.filter_by(email=email).first()
    if existing:
        flash('Email already registered!', 'danger')
        return redirect(url_for('index'))
    
    hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
    
    new_teacher = User(
        name=name,
        email=email,
        phone=phone,
        password=hashed_password.decode('utf-8'),
        role='teacher_pending'
    )
    
    db.session.add(new_teacher)
    db.session.flush()
    
    application = TeacherApplication(
        user_id=new_teacher.id,
        qualification=qualification,
        experience=experience,
        subject_expertise=subject_expertise,
        status='pending'
    )
    
    db.session.add(application)
    db.session.commit()
    
    flash('Teacher application submitted! Waiting for admin approval.', 'success')
    return redirect(url_for('index'))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully!', 'info')
    return redirect(url_for('index'))

# ==================== ADMIN ROUTES ====================
@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    total_students = User.query.filter_by(role='student').count()
    total_teachers = User.query.filter_by(role='teacher').count()
    pending_teachers = User.query.filter_by(role='teacher_pending').count()
    total_quizzes = Quiz.query.count()
    total_subjects = Subject.query.count()
    total_results = Result.query.count()
    
    recent_results = Result.query.order_by(Result.completed_at.desc()).limit(10).all()
    
    return render_template('admin/dashboard.html',
                         total_students=total_students,
                         total_teachers=total_teachers,
                         pending_teachers=pending_teachers,
                         total_quizzes=total_quizzes,
                         total_subjects=total_subjects,
                         total_results=total_results,
                         recent_results=recent_results)

@app.route('/admin/approve_teachers')
@login_required
def approve_teachers():
    if current_user.role != 'admin':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    pending_teachers = db.session.query(User, TeacherApplication).join(
        TeacherApplication, User.id == TeacherApplication.user_id
    ).filter(User.role == 'teacher_pending').all()
    
    return render_template('admin/approve_teachers.html', pending_teachers=pending_teachers)

@app.route('/admin/approve_teacher/<int:user_id>')
@login_required
def approve_teacher(user_id):
    if current_user.role != 'admin':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    user = User.query.get_or_404(user_id)
    user.role = 'teacher'
    
    application = TeacherApplication.query.filter_by(user_id=user_id).first()
    application.status = 'approved'
    application.reviewed_date = datetime.now()
    
    db.session.commit()
    flash(f'Teacher {user.name} approved successfully!', 'success')
    return redirect(url_for('approve_teachers'))

@app.route('/admin/reject_teacher/<int:user_id>')
@login_required
def reject_teacher(user_id):
    if current_user.role != 'admin':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    user = User.query.get_or_404(user_id)
    application = TeacherApplication.query.filter_by(user_id=user_id).first()
    application.status = 'rejected'
    application.reviewed_date = datetime.now()
    
    db.session.commit()
    flash(f'Teacher {user.name} rejected!', 'warning')
    return redirect(url_for('approve_teachers'))

@app.route('/admin/manage_subjects')
@login_required
def manage_subjects():
    if current_user.role != 'admin':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    subjects = Subject.query.all()
    return render_template('admin/manage_subjects.html', subjects=subjects)

@app.route('/admin/add_subject', methods=['POST'])
@login_required
def add_subject():
    if current_user.role != 'admin':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    name = request.form['name']
    description = request.form['description']
    
    subject = Subject(name=name, description=description)
    db.session.add(subject)
    db.session.commit()
    
    flash('Subject added successfully!', 'success')
    return redirect(url_for('manage_subjects'))

@app.route('/admin/delete_subject/<int:subject_id>')
@login_required
def delete_subject(subject_id):
    if current_user.role != 'admin':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    subject = Subject.query.get_or_404(subject_id)
    db.session.delete(subject)
    db.session.commit()
    
    flash('Subject deleted!', 'success')
    return redirect(url_for('manage_subjects'))

@app.route('/admin/view_results')
@login_required
def admin_view_results():
    if current_user.role != 'admin':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    results = Result.query.order_by(Result.completed_at.desc()).all()
    return render_template('admin/view_results.html', results=results)

# ==================== TEACHER ROUTES ====================
@app.route('/teacher/dashboard')
@login_required
def teacher_dashboard():
    if current_user.role != 'teacher':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    total_quizzes = Quiz.query.filter_by(teacher_id=current_user.id).count()
    total_questions = db.session.query(Question).join(Quiz).filter(Quiz.teacher_id == current_user.id).count()
    total_students_taken = db.session.query(Result.student_id).join(Quiz).filter(Quiz.teacher_id == current_user.id).distinct().count()
    
    recent_quizzes = Quiz.query.filter_by(teacher_id=current_user.id).order_by(Quiz.created_at.desc()).limit(5).all()
    
    return render_template('teacher/dashboard.html',
                         total_quizzes=total_quizzes,
                         total_questions=total_questions,
                         total_students_taken=total_students_taken,
                         recent_quizzes=recent_quizzes)

@app.route('/teacher/create_quiz', methods=['GET', 'POST'])
@login_required
def create_quiz():
    if current_user.role != 'teacher':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        subject_id = request.form['subject_id']
        duration_minutes = int(request.form['duration_minutes'])
        total_marks = int(request.form['total_marks'])
        passing_marks = int(request.form['passing_marks'])
        
        quiz = Quiz(
            title=title,
            description=description,
            subject_id=subject_id,
            teacher_id=current_user.id,
            duration_minutes=duration_minutes,
            total_marks=total_marks,
            passing_marks=passing_marks,
            is_active=True
        )
        
        db.session.add(quiz)
        db.session.commit()
        
        flash('Quiz created! Now add questions.', 'success')
        return redirect(url_for('add_questions', quiz_id=quiz.id))
    
    subjects = Subject.query.all()
    return render_template('teacher/create_quiz.html', subjects=subjects)

@app.route('/teacher/add_questions/<int:quiz_id>', methods=['GET', 'POST'])
@login_required
def add_questions(quiz_id):
    if current_user.role != 'teacher':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    quiz = Quiz.query.get_or_404(quiz_id)
    
    if quiz.teacher_id != current_user.id:
        flash('You can only modify your own quizzes!', 'danger')
        return redirect(url_for('teacher_dashboard'))
    
    if request.method == 'POST':
        question_text = request.form['question_text']
        option_a = request.form['option_a']
        option_b = request.form['option_b']
        option_c = request.form['option_c']
        option_d = request.form['option_d']
        correct_answer = request.form['correct_answer']
        marks = int(request.form['marks'])
        
        question = Question(
            quiz_id=quiz_id,
            question_text=question_text,
            option_a=option_a,
            option_b=option_b,
            option_c=option_c,
            option_d=option_d,
            correct_answer=correct_answer,
            marks=marks
        )
        
        db.session.add(question)
        db.session.commit()
        
        flash('Question added! Add another or finish.', 'success')
        
        if 'add_another' in request.form:
            return redirect(url_for('add_questions', quiz_id=quiz_id))
        else:
            return redirect(url_for('manage_quizzes'))
    
    questions = Question.query.filter_by(quiz_id=quiz_id).all()
    return render_template('teacher/add_questions.html', quiz=quiz, questions=questions)

@app.route('/teacher/manage_quizzes')
@login_required
def manage_quizzes():
    if current_user.role != 'teacher':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    quizzes = Quiz.query.filter_by(teacher_id=current_user.id).order_by(Quiz.created_at.desc()).all()
    return render_template('teacher/manage_quizzes.html', quizzes=quizzes)

@app.route('/teacher/delete_quiz/<int:quiz_id>')
@login_required
def delete_quiz(quiz_id):
    if current_user.role != 'teacher':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    quiz = Quiz.query.get_or_404(quiz_id)
    
    if quiz.teacher_id != current_user.id:
        flash('You can only delete your own quizzes!', 'danger')
        return redirect(url_for('teacher_dashboard'))
    
    db.session.delete(quiz)
    db.session.commit()
    
    flash('Quiz deleted!', 'success')
    return redirect(url_for('manage_quizzes'))

@app.route('/teacher/toggle_quiz/<int:quiz_id>')
@login_required
def toggle_quiz(quiz_id):
    if current_user.role != 'teacher':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    quiz = Quiz.query.get_or_404(quiz_id)
    
    if quiz.teacher_id != current_user.id:
        flash('You can only modify your own quizzes!', 'danger')
        return redirect(url_for('teacher_dashboard'))
    
    quiz.is_active = not quiz.is_active
    db.session.commit()
    
    flash(f'Quiz {"activated" if quiz.is_active else "deactivated"}!', 'success')
    return redirect(url_for('manage_quizzes'))

@app.route('/teacher/view_results/<int:quiz_id>')
@login_required
def teacher_view_results(quiz_id):
    if current_user.role != 'teacher':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    quiz = Quiz.query.get_or_404(quiz_id)
    
    if quiz.teacher_id != current_user.id:
        flash('You can only view your own quiz results!', 'danger')
        return redirect(url_for('teacher_dashboard'))
    
    results = Result.query.filter_by(quiz_id=quiz_id).order_by(Result.percentage.desc()).all()
    return render_template('teacher/view_results.html', quiz=quiz, results=results)

# ==================== STUDENT ROUTES ====================

@app.route('/student/dashboard')
@login_required
def student_dashboard():

    if current_user.role != 'student':

        if current_user.role == 'admin':
            return redirect(url_for('admin_dashboard'))

        elif current_user.role == 'teacher':
            return redirect(url_for('teacher_dashboard'))

    # Available quizzes
    available_quizzes = Quiz.query.filter_by(is_active=True).all()

    # Completed quizzes
    completed_quizzes = Result.query.filter_by(
        student_id=current_user.id
    ).all()

    # Completed quiz ids
    completed_ids = []

    for result in completed_quizzes:
        completed_ids.append(result.quiz_id)

    # Dashboard counts
    total_quizzes = len(available_quizzes)

    total_completed = len(completed_quizzes)

    # Average score
    average_score = 0

    if total_completed > 0:

        total_percentage = 0

        for result in completed_quizzes:
            total_percentage += result.percentage

        average_score = total_percentage / total_completed

    return render_template(
        'student/dashboard.html',

        available_quizzes=available_quizzes,

        completed_quizzes=completed_quizzes,

        completed_ids=completed_ids,

        total_quizzes=total_quizzes,

        total_completed=total_completed,

        average_score=average_score
    )

@app.route('/student/take_quiz/<int:quiz_id>', methods=['GET', 'POST'])
@login_required
def take_quiz(quiz_id):
    if current_user.role != 'student':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    quiz = Quiz.query.get_or_404(quiz_id)
    questions = Question.query.filter_by(quiz_id=quiz_id).all()
    
    # Check if already taken
    existing_result = Result.query.filter_by(student_id=current_user.id, quiz_id=quiz_id).first()
    if existing_result:
        flash('You have already taken this quiz!', 'warning')
        return redirect(url_for('student_dashboard'))
    
    if not quiz.is_active:
        flash('This quiz is not active!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    if request.method == 'POST':
        score = 0
        answers = {}
        
        for question in questions:
            answer = request.form.get(f'question_{question.id}')
            answers[str(question.id)] = answer
            
            if answer and answer.upper() == question.correct_answer:
                score += question.marks
        
        percentage = (score / quiz.total_marks) * 100
        status = 'pass' if percentage >= quiz.passing_marks else 'fail'
        
        result = Result(
            student_id=current_user.id,
            quiz_id=quiz_id,
            score=score,
            total_marks=quiz.total_marks,
            percentage=percentage,
            status=status,
            answers=json.dumps(answers)
        )
        
        db.session.add(result)
        db.session.commit()
        
        flash(f'Quiz completed! Your score: {score}/{quiz.total_marks} ({percentage:.1f}%)', 'success')
        return redirect(url_for('view_result', result_id=result.id))
    
    return render_template('student/take_quiz.html', quiz=quiz, questions=questions)

@app.route('/student/view_result/<int:result_id>')
@login_required
def view_result(result_id):
    if current_user.role != 'student':
        flash('Access denied!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    result = Result.query.get_or_404(result_id)
    
    if result.student_id != current_user.id:
        flash('You can only view your own results!', 'danger')
        return redirect(url_for('student_dashboard'))
    
    quiz = Quiz.query.get(result.quiz_id)
    questions = Question.query.filter_by(quiz_id=quiz.id).all()
    answers = json.loads(result.answers) if result.answers else {}
    
    return render_template('student/view_result.html', result=result, quiz=quiz, questions=questions, answers=answers)

@app.route('/student/my_results')
@login_required
def my_results():
    if current_user.role != 'student':
        return redirect(url_for('student_dashboard'))
    
    results = Result.query.filter_by(student_id=current_user.id).order_by(Result.completed_at.desc()).all()
    return render_template('student/my_results.html', results=results)

@app.route('/student/leaderboard')
@login_required
def leaderboard():
    leaderboard_data = db.session.query(
        User.name,
        db.func.count(Result.id).label('quizzes_taken'),
        db.func.avg(Result.percentage).label('avg_percentage'),
        db.func.sum(Result.score).label('total_score')
    ).join(Result).filter(User.role == 'student').group_by(User.id).order_by(db.desc('avg_percentage')).limit(50).all()
    
    return render_template('student/leaderboard.html', leaderboard=leaderboard_data)

if __name__ == '__main__':
    with app.app_context():
        init_db()
    app.run(debug=True)
    