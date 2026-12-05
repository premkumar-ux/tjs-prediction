from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date
from enum import Enum

db = SQLAlchemy()

class Role(Enum):
    STUDENT = 'student'
    STAFF = 'staff'
    ADMIN = 'admin'

class AttendanceStatus(Enum):
    PRESENT = 'present'
    ABSENT = 'absent'
    LATE = 'late'
    EXCUSED = 'excused'

class ExamResult(Enum):
    PASS = 'pass'
    FAIL = 'fail'

class ComplaintStatus(Enum):
    PENDING = 'pending'
    IN_PROGRESS = 'in_progress'
    RESOLVED = 'resolved'
    REJECTED = 'rejected'

class AssignmentStatus(Enum):
    PENDING = 'pending'
    SUBMITTED = 'submitted'
    GRADED = 'graded'
    LATE = 'late'
    NOT_SUBMITTED = 'not_submitted'

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.Enum(Role), nullable=False, default=Role.STUDENT)
    full_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    last_login = db.Column(db.DateTime)
    
    student_profile = db.relationship('Student', backref='user', uselist=False, cascade='all, delete-orphan')
    staff_profile = db.relationship('Staff', backref='user', uselist=False, cascade='all, delete-orphan')
    complaints = db.relationship('Complaint', backref='author', lazy=True)
    notifications = db.relationship('Notification', backref='recipient', lazy=True)
    assignments_submitted = db.relationship('AssignmentSubmission', backref='student_user', lazy=True)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def is_student(self):
        return self.role == Role.STUDENT
    
    def is_staff(self):
        return self.role in [Role.STAFF, Role.ADMIN]
    
    def is_admin(self):
        return self.role == Role.ADMIN
    
    def __repr__(self):
        return f'<User {self.username}>'

class Department(db.Model):
    __tablename__ = 'departments'
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(10), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    hod_id = db.Column(db.Integer, db.ForeignKey('staff.id'))
    established_year = db.Column(db.Integer)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    hod = db.relationship('Staff', foreign_keys=[hod_id], backref='headed_department')
    degrees = db.relationship('Degree', backref='department', lazy=True)
    students = db.relationship('Student', backref='department_obj', lazy=True)
    staff = db.relationship('Staff', foreign_keys='Staff.department_id', backref='department_obj', lazy=True)
    subjects = db.relationship('Subject', backref='department_obj', lazy=True)
    
    def __repr__(self):
        return f'<Department {self.code}>'

class Degree(db.Model):
    __tablename__ = 'degrees'
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    short_name = db.Column(db.String(20))
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'), nullable=False)
    duration_years = db.Column(db.Integer, default=4)
    total_semesters = db.Column(db.Integer, default=8)
    eligibility_criteria = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    students = db.relationship('Student', backref='degree_obj', lazy=True)
    
    def __repr__(self):
        return f'<Degree {self.code}>'

class College(db.Model):
    __tablename__ = 'college'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    short_name = db.Column(db.String(50))
    tagline = db.Column(db.String(300))
    address = db.Column(db.Text)
    city = db.Column(db.String(50))
    state = db.Column(db.String(50))
    pincode = db.Column(db.String(10))
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    website = db.Column(db.String(200))
    logo_path = db.Column(db.String(500))
    banner_path = db.Column(db.String(500))
    established_year = db.Column(db.Integer)
    affiliation = db.Column(db.String(200))
    accreditation = db.Column(db.String(500))
    vision = db.Column(db.Text)
    mission = db.Column(db.Text)
    is_autonomous = db.Column(db.Boolean, default=False)
    autonomous_year = db.Column(db.Integer)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    @staticmethod
    def get_current():
        return College.query.filter_by(is_active=True).first()
    
    def __repr__(self):
        return f'<College {self.name}>'

class Student(db.Model):
    __tablename__ = 'students'
    __table_args__ = (
        db.Index('ix_student_dept_year_sec', 'department_id', 'year', 'section'),
        db.Index('ix_student_degree', 'degree_id'),
        db.Index('ix_student_active', 'is_active'),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    register_number = db.Column(db.String(20), unique=True, nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'), nullable=False, index=True)
    degree_id = db.Column(db.Integer, db.ForeignKey('degrees.id'), nullable=False, index=True)
    year = db.Column(db.Integer, nullable=False, index=True)
    semester = db.Column(db.Integer, default=1, index=True)
    section = db.Column(db.String(10), nullable=False, index=True)
    batch = db.Column(db.String(20))
    date_of_birth = db.Column(db.Date)
    gender = db.Column(db.String(10))
    blood_group = db.Column(db.String(5))
    address = db.Column(db.Text)
    city = db.Column(db.String(50))
    state = db.Column(db.String(50))
    pincode = db.Column(db.String(10))
    parent_name = db.Column(db.String(100))
    parent_phone = db.Column(db.String(20))
    parent_email = db.Column(db.String(120))
    parent_occupation = db.Column(db.String(100))
    annual_income = db.Column(db.String(20))
    admission_date = db.Column(db.Date)
    admission_type = db.Column(db.String(30))
    category = db.Column(db.String(20))
    is_active = db.Column(db.Boolean, default=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    attendances = db.relationship('Attendance', backref='student', lazy=True, cascade='all, delete-orphan')
    assessments = db.relationship('Assessment', backref='student', lazy=True, cascade='all, delete-orphan')
    assignment_submissions = db.relationship('AssignmentSubmission', backref='student', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Student {self.register_number}>'

class Staff(db.Model):
    __tablename__ = 'staff'
    __table_args__ = (
        db.Index('ix_staff_dept_active', 'department_id', 'is_active'),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    employee_id = db.Column(db.String(20), unique=True, nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'), nullable=False, index=True)
    designation = db.Column(db.String(50), nullable=False)
    qualification = db.Column(db.String(200))
    specialization = db.Column(db.String(200))
    experience_years = db.Column(db.Integer, default=0)
    date_of_joining = db.Column(db.Date)
    employment_type = db.Column(db.String(20), default='permanent')
    salary_grade = db.Column(db.String(20))
    is_active = db.Column(db.Boolean, default=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # subjects relationship is via backref from Subject.staff
    
    def __repr__(self):
        return f'<Staff {self.employee_id}>'

class Subject(db.Model):
    __tablename__ = 'subjects'
    __table_args__ = (
        db.Index('ix_subject_dept_year_sem', 'department_id', 'year', 'semester'),
        db.Index('ix_subject_staff_active', 'staff_id', 'is_active'),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'), nullable=False, index=True)
    year = db.Column(db.Integer, nullable=False, index=True)
    semester = db.Column(db.Integer, nullable=False, index=True)
    credits = db.Column(db.Integer, default=3)
    staff_id = db.Column(db.Integer, db.ForeignKey('staff.id'), index=True)
    is_active = db.Column(db.Boolean, default=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    staff = db.relationship('Staff', backref='subjects')
    attendances = db.relationship('Attendance', backref='subject', lazy=True)
    assessments = db.relationship('Assessment', backref='subject', lazy=True)
    assignments = db.relationship('Assignment', backref='subject', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Subject {self.code}>'

class Period(db.Model):
    __tablename__ = 'periods'
    __table_args__ = (
        db.Index('ix_period_subject_section', 'subject_id', 'section'),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    day = db.Column(db.String(15), nullable=False, index=True)
    period_number = db.Column(db.Integer, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False, index=True)
    section = db.Column(db.String(10), nullable=False, index=True)
    
    subject = db.relationship('Subject', foreign_keys=[subject_id])
    attendances = db.relationship('Attendance', backref='period', lazy=True)
    
    def __repr__(self):
        return f'<Period {self.day} P{self.period_number}>'

class Attendance(db.Model):
    __tablename__ = 'attendance'
    __table_args__ = (
        db.UniqueConstraint('student_id', 'period_id', 'date', name='unique_attendance'),
        db.Index('ix_attendance_student_date', 'student_id', 'date'),
        db.Index('ix_attendance_subject_date', 'subject_id', 'date'),
        db.Index('ix_attendance_status', 'status'),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False, index=True)
    period_id = db.Column(db.Integer, db.ForeignKey('periods.id'), nullable=False, index=True)
    date = db.Column(db.Date, nullable=False, default=date.today, index=True)
    status = db.Column(db.Enum(AttendanceStatus), nullable=False, default=AttendanceStatus.ABSENT, index=True)
    remarks = db.Column(db.Text)
    marked_by = db.Column(db.Integer, db.ForeignKey('staff.id'))
    marked_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Attendance {self.student_id} - {self.status.value}>'

class Assessment(db.Model):
    __tablename__ = 'assessments'
    __table_args__ = (
        db.Index('ix_assessment_student_date', 'student_id', 'exam_date'),
        db.Index('ix_assessment_subject_date', 'subject_id', 'exam_date'),
        db.Index('ix_assessment_result', 'result'),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False, index=True)
    exam_type = db.Column(db.String(30), nullable=False, index=True)
    exam_name = db.Column(db.String(100), nullable=False)
    max_marks = db.Column(db.Integer, nullable=False)
    obtained_marks = db.Column(db.Integer, nullable=False)
    result = db.Column(db.Enum(ExamResult), nullable=False, index=True)
    exam_date = db.Column(db.Date, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('staff.id'))
    
    def percentage(self):
        return round((self.obtained_marks / self.max_marks) * 100, 2)
    
    def __repr__(self):
        return f'<Assessment {self.exam_name} - {self.obtained_marks}/{self.max_marks}>'

class Notification(db.Model):
    __tablename__ = 'notifications'
    __table_args__ = (
        db.Index('ix_notification_user_read', 'user_id', 'is_read'),
        db.Index('ix_notification_type', 'type'),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    type = db.Column(db.String(30), nullable=False, index=True)
    is_read = db.Column(db.Boolean, default=False, index=True)
    related_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    def __repr__(self):
        return f'<Notification {self.title}>'

class Complaint(db.Model):
    __tablename__ = 'complaints'
    __table_args__ = (
        db.Index('ix_complaint_user_status', 'user_id', 'status'),
        db.Index('ix_complaint_assigned_status', 'assigned_to', 'status'),
        db.Index('ix_complaint_category', 'category'),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False, index=True)
    status = db.Column(db.Enum(ComplaintStatus), default=ComplaintStatus.PENDING, index=True)
    priority = db.Column(db.String(20), default='medium', index=True)
    assigned_to = db.Column(db.Integer, db.ForeignKey('staff.id'), index=True)
    resolution = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    resolved_at = db.Column(db.DateTime)
    
    def __repr__(self):
        return f'<Complaint {self.title} - {self.status.value}>'

class Report(db.Model):
    __tablename__ = 'reports'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    report_type = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    generated_by = db.Column(db.Integer, db.ForeignKey('staff.id'))
    generated_at = db.Column(db.DateTime, default=datetime.utcnow)
    file_path = db.Column(db.String(500))
    
    student = db.relationship('Student', backref='reports')
    
    def __repr__(self):
        return f'<Report {self.title}>'

class Assignment(db.Model):
    __tablename__ = 'assignments'
    __table_args__ = (
        db.Index('ix_assignment_subject_due', 'subject_id', 'due_date'),
        db.Index('ix_assignment_active_due', 'is_active', 'due_date'),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    assignment_type = db.Column(db.String(30), default='homework', index=True)
    max_marks = db.Column(db.Integer, default=100)
    weightage = db.Column(db.Float, default=1.0)
    assigned_date = db.Column(db.Date, nullable=False, default=date.today, index=True)
    due_date = db.Column(db.Date, nullable=False, index=True)
    allowed_file_types = db.Column(db.String(200), default='pdf,doc,docx,txt,zip')
    max_file_size_mb = db.Column(db.Integer, default=10)
    is_active = db.Column(db.Boolean, default=True, index=True)
    created_by = db.Column(db.Integer, db.ForeignKey('staff.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    submissions = db.relationship('AssignmentSubmission', backref='assignment', lazy=True, cascade='all, delete-orphan')
    
    def is_overdue(self):
        return date.today() > self.due_date
    
    def days_remaining(self):
        delta = self.due_date - date.today()
        return delta.days
    
    def __repr__(self):
        return f'<Assignment {self.title}>'

class AssignmentSubmission(db.Model):
    __tablename__ = 'assignment_submissions'
    __table_args__ = (
        db.UniqueConstraint('assignment_id', 'student_id', name='unique_submission'),
        db.Index('ix_submission_assignment_status', 'assignment_id', 'status'),
        db.Index('ix_submission_student_status', 'student_id', 'status'),
    )
    
    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey('assignments.id'), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False, index=True)
    student_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    file_path = db.Column(db.String(500))
    file_name = db.Column(db.String(200))
    file_size = db.Column(db.Integer)
    content = db.Column(db.Text)
    status = db.Column(db.Enum(AssignmentStatus), default=AssignmentStatus.PENDING, index=True)
    obtained_marks = db.Column(db.Float)
    graded_by = db.Column(db.Integer, db.ForeignKey('staff.id'))
    graded_at = db.Column(db.DateTime)
    feedback = db.Column(db.Text)
    is_late = db.Column(db.Boolean, default=False, index=True)
    
    def __repr__(self):
        return f'<AssignmentSubmission {self.assignment_id} - {self.student_id}>'