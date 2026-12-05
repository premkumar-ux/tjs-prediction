import os
import logging
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_caching import Cache
from config import config
from models import db

migrate = Migrate()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'info'
cache = Cache()

def create_app(config_name=None):
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')
    
    app = Flask(__name__)
    app.config.from_object(config[config_name])
    
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    
    # Initialize cache
    cache.init_app(app)
    
    setup_logging(app)
    register_routes(app)
    register_cli_commands(app)
    
    @app.context_processor
    def inject_college():
        from models import College
        college = College.get_current()
        if college:
            return {
                'college_name': college.name,
                'college_tagline': college.tagline,
                'college_location': f"{college.address}, {college.city}, {college.state} - {college.pincode}"
            }
        return {
            'college_name': "T.J.S. Engineering College",
            'college_tagline': "Building The Future On A Foundation of Excellence",
            'college_location': "GNT Road, T.J.S. Nagar, Peruvoyal, Thiruvallur - 601206, Tamil Nadu"
        }
    
    with app.app_context():
        db.create_all()
        create_default_users()
    
    return app

def setup_logging(app):
    if not app.debug and not app.testing:
        logging.basicConfig(
            level=getattr(logging, app.config['LOG_LEVEL']),
            format='%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
        )
    app.logger.info('TJS Student Management System startup')

def register_routes(app):
    from routes.main import main_bp
    from routes.api import api_bp
    from routes.auth import auth_bp
    from routes.attendance import attendance_bp
    from routes.assessment import assessment_bp
    from routes.assignments import assignments_bp
    from routes.notifications import notifications_bp
    from routes.reports import reports_bp
    from routes.complaints import complaints_bp
    from routes.dashboard import dashboard_bp
    
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(api_bp, url_prefix='/api')
    app.register_blueprint(attendance_bp, url_prefix='/attendance')
    app.register_blueprint(assessment_bp, url_prefix='/assessment')
    app.register_blueprint(assignments_bp, url_prefix='/assignments')
    app.register_blueprint(notifications_bp, url_prefix='/notifications')
    app.register_blueprint(reports_bp, url_prefix='/reports')
    app.register_blueprint(complaints_bp, url_prefix='/complaints')
    app.register_blueprint(dashboard_bp, url_prefix='/dashboard')

def register_cli_commands(app):
    @app.cli.command('init-db')
    def init_db():
        db.create_all()
        create_default_users()
        print('Database initialized.')

def create_default_users():
    from models import User, Role, Student, Staff, Subject, Period, Department, Degree, College, Assignment
    from werkzeug.security import generate_password_hash
    from datetime import time, date, timedelta
    
    if User.query.filter_by(username='admin').first():
        return
    
    # Create College
    college = College(
        name="T.J.S. Engineering College",
        short_name="TJSEC",
        tagline="Building The Future On A Foundation of Excellence",
        address="GNT Road, T.J.S. Nagar",
        city="Peruvoyal",
        state="Tamil Nadu",
        pincode="601206",
        phone="+91-44-27620000",
        email="info@tjs.edu.in",
        website="https://tjs.edu.in",
        established_year=1998,
        affiliation="Anna University",
        accreditation="NAAC A+ Grade, NBA Accredited, Autonomous Status",
        vision="To be a world-class institution in engineering education, research, and innovation.",
        mission="To provide quality technical education, foster research and innovation, and produce socially responsible engineers.",
        is_autonomous=True,
        autonomous_year=2024
    )
    db.session.add(college)
    db.session.commit()
    
    # Create Departments
    departments = [
        Department(code='CSE', name='Computer Science and Engineering', description='Department of Computer Science and Engineering', established_year=1998),
        Department(code='ECE', name='Electronics and Communication Engineering', description='Department of Electronics and Communication Engineering', established_year=1998),
        Department(code='EEE', name='Electrical and Electronics Engineering', description='Department of Electrical and Electronics Engineering', established_year=1998),
        Department(code='MECH', name='Mechanical Engineering', description='Department of Mechanical Engineering', established_year=1998),
        Department(code='CIVIL', name='Civil Engineering', description='Department of Civil Engineering', established_year=1998),
        Department(code='IT', name='Information Technology', description='Department of Information Technology', established_year=2001),
        Department(code='AIML', name='Artificial Intelligence and Machine Learning', description='Department of AI and ML', established_year=2020),
    ]
    for dept in departments:
        db.session.add(dept)
    db.session.commit()
    
    # Create Degrees
    degrees = [
        Degree(code='BTECH_CSE', name='Bachelor of Technology in Computer Science and Engineering', short_name='B.Tech CSE', department_id=departments[0].id, duration_years=4, total_semesters=8),
        Degree(code='BTECH_ECE', name='Bachelor of Technology in Electronics and Communication Engineering', short_name='B.Tech ECE', department_id=departments[1].id, duration_years=4, total_semesters=8),
        Degree(code='BTECH_EEE', name='Bachelor of Technology in Electrical and Electronics Engineering', short_name='B.Tech EEE', department_id=departments[2].id, duration_years=4, total_semesters=8),
        Degree(code='BTECH_MECH', name='Bachelor of Technology in Mechanical Engineering', short_name='B.Tech MECH', department_id=departments[3].id, duration_years=4, total_semesters=8),
        Degree(code='BTECH_CIVIL', name='Bachelor of Technology in Civil Engineering', short_name='B.Tech CIVIL', department_id=departments[4].id, duration_years=4, total_semesters=8),
        Degree(code='BTECH_IT', name='Bachelor of Technology in Information Technology', short_name='B.Tech IT', department_id=departments[5].id, duration_years=4, total_semesters=8),
        Degree(code='BTECH_AIML', name='Bachelor of Technology in Artificial Intelligence and Machine Learning', short_name='B.Tech AIML', department_id=departments[6].id, duration_years=4, total_semesters=8),
    ]
    for deg in degrees:
        db.session.add(deg)
    db.session.commit()
    
    admin = User(
        username='admin',
        email='admin@tjs.edu.in',
        full_name='System Administrator',
        role=Role.ADMIN
    )
    admin.set_password('admin123')
    db.session.add(admin)
    
    staff_user = User(
        username='staff1',
        email='staff1@tjs.edu.in',
        full_name='Dr. Faculty Member',
        role=Role.STAFF,
        phone='9876543210'
    )
    staff_user.set_password('staff123')
    db.session.add(staff_user)
    
    student_user = User(
        username='student1',
        email='student1@tjs.edu.in',
        full_name='John Student',
        role=Role.STUDENT,
        phone='9876543211'
    )
    student_user.set_password('student123')
    db.session.add(student_user)
    
    db.session.commit()
    
    staff = Staff(
        user_id=staff_user.id,
        employee_id='EMP001',
        department_id=departments[0].id,
        designation='Professor',
        qualification='Ph.D. Computer Science',
        specialization='Data Structures and Algorithms',
        experience_years=15,
        date_of_joining=date(2010, 6, 1),
        employment_type='permanent'
    )
    db.session.add(staff)
    db.session.commit()
    
    student = Student(
        user_id=student_user.id,
        register_number='TJS2024CS001',
        department_id=departments[0].id,
        degree_id=degrees[0].id,
        year=2,
        semester=3,
        section='A',
        batch='2024-2028',
        parent_name='Parent Name',
        parent_phone='9876543212',
        parent_email='parent@example.com'
    )
    db.session.add(student)
    
    # Create subjects for CSE department
    subjects_data = [
        {'code': 'CS101', 'name': 'Data Structures', 'department_id': departments[0].id, 'year': 2, 'semester': 3, 'credits': 4, 'staff_id': staff.id},
        {'code': 'CS102', 'name': 'Algorithms', 'department_id': departments[0].id, 'year': 2, 'semester': 3, 'credits': 4, 'staff_id': staff.id},
        {'code': 'CS103', 'name': 'Database Systems', 'department_id': departments[0].id, 'year': 2, 'semester': 3, 'credits': 3, 'staff_id': staff.id},
        {'code': 'CS104', 'name': 'Computer Networks', 'department_id': departments[0].id, 'year': 2, 'semester': 3, 'credits': 3, 'staff_id': staff.id},
        {'code': 'CS105', 'name': 'Operating Systems', 'department_id': departments[0].id, 'year': 2, 'semester': 3, 'credits': 4, 'staff_id': staff.id},
    ]
    
    subjects = []
    for subj_data in subjects_data:
        subj = Subject(**subj_data)
        db.session.add(subj)
        subjects.append(subj)
    
    db.session.commit()
    
    periods_data = [
        {'day': 'Monday', 'period_number': 1, 'start_time': time(9, 0), 'end_time': time(9, 50), 'subject_id': subjects[0].id, 'section': 'A'},
        {'day': 'Monday', 'period_number': 2, 'start_time': time(9, 55), 'end_time': time(10, 45), 'subject_id': subjects[1].id, 'section': 'A'},
        {'day': 'Monday', 'period_number': 3, 'start_time': time(11, 0), 'end_time': time(11, 50), 'subject_id': subjects[2].id, 'section': 'A'},
        {'day': 'Monday', 'period_number': 4, 'start_time': time(11, 55), 'end_time': time(12, 45), 'subject_id': subjects[3].id, 'section': 'A'},
        {'day': 'Monday', 'period_number': 5, 'start_time': time(13, 30), 'end_time': time(14, 20), 'subject_id': subjects[4].id, 'section': 'A'},
        {'day': 'Tuesday', 'period_number': 1, 'start_time': time(9, 0), 'end_time': time(9, 50), 'subject_id': subjects[1].id, 'section': 'A'},
        {'day': 'Tuesday', 'period_number': 2, 'start_time': time(9, 55), 'end_time': time(10, 45), 'subject_id': subjects[2].id, 'section': 'A'},
        {'day': 'Tuesday', 'period_number': 3, 'start_time': time(11, 0), 'end_time': time(11, 50), 'subject_id': subjects[3].id, 'section': 'A'},
        {'day': 'Tuesday', 'period_number': 4, 'start_time': time(11, 55), 'end_time': time(12, 45), 'subject_id': subjects[4].id, 'section': 'A'},
        {'day': 'Tuesday', 'period_number': 5, 'start_time': time(13, 30), 'end_time': time(14, 20), 'subject_id': subjects[0].id, 'section': 'A'},
    ]
    
    for period_data in periods_data:
        period = Period(**period_data)
        db.session.add(period)
    
    # Create sample assignment
    sample_assignment = Assignment(
        subject_id=subjects[0].id,
        title='Data Structures - Assignment 1: Linked Lists Implementation',
        description='Implement a singly linked list with the following operations: insert at beginning, insert at end, insert at position, delete by value, search, display, and reverse. Submit your code with a README explaining the time complexity of each operation.',
        assignment_type='homework',
        max_marks=100,
        weightage=1.0,
        assigned_date=date.today(),
        due_date=date.today() + timedelta(days=7),
        allowed_file_types='pdf,doc,docx,txt,zip,cpp,py,java',
        max_file_size_mb=10,
        created_by=staff.id
    )
    db.session.add(sample_assignment)
    
    db.session.commit()

@login_manager.user_loader
def load_user(user_id):
    from models import User
    return User.query.get(int(user_id))

app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=app.config['DEBUG'])