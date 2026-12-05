from .main import main_bp
from .api import api_bp
from .auth import auth_bp
from .attendance import attendance_bp
from .assessment import assessment_bp
from .assignments import assignments_bp
from .notifications import notifications_bp
from .reports import reports_bp
from .complaints import complaints_bp
from .dashboard import dashboard_bp

__all__ = [
    'main_bp',
    'api_bp',
    'auth_bp',
    'attendance_bp',
    'assessment_bp',
    'assignments_bp',
    'notifications_bp',
    'reports_bp',
    'complaints_bp',
    'dashboard_bp'
]