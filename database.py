from models import db, User, Subject
import bcrypt

def init_db():
    db.create_all()
    
    # Create Admin user
    admin = User.query.filter_by(email='admin@quiz.com').first()
    if not admin:
        hashed_password = bcrypt.hashpw('admin123'.encode('utf-8'), bcrypt.gensalt())
        admin = User(
            name='System Admin',
            email='admin@quiz.com',
            phone='1234567890',
            password=hashed_password.decode('utf-8'),
            role='admin'
        )
        db.session.add(admin)
    
    # Add subjects
    if Subject.query.count() == 0:
        subjects = [
            ('Mathematics', 'Algebra, Calculus, Geometry'),
            ('Physics', 'Mechanics, Thermodynamics, Optics'),
            ('Chemistry', 'Organic, Inorganic, Physical'),
            ('Biology', 'Botany, Zoology, Human Anatomy'),
            ('Computer Science', 'Programming, Algorithms, DBMS'),
            ('English', 'Grammar, Literature, Writing'),
            ('History', 'World History, Indian History'),
            ('Geography', 'Physical, Political, Economic'),
        ]
        
        for name, desc in subjects:
            subject = Subject(name=name, description=desc)
            db.session.add(subject)
    
    db.session.commit()