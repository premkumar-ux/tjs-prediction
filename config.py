import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-change-in-production')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    UPLOAD_FOLDER = BASE_DIR / 'data'
    MODEL_FOLDER = BASE_DIR / 'ml'
    
    MODEL_PATH = MODEL_FOLDER / 'model.pkl'
    SCALER_PATH = MODEL_FOLDER / 'scaler.pkl'
    
    FEATURES = [
        'age', 'gender', 'parent_education', 'study_hours', 'attendance',
        'previous_grade', 'internet_access', 'extracurricular', 'family_income'
    ]
    
    TARGET_CLASSES = ['Low Risk', 'Medium Risk', 'High Risk']
    
    COLLEGE_NAME = "T.J.S. Engineering College"
    COLLEGE_TAGLINE = "Building The Future On A Foundation of Excellence"
    COLLEGE_LOCATION = "GNT Road, T.J.S. Nagar, Peruvoyal, Thiruvallur - 601206, Tamil Nadu"
    
    LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')
    
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', f'sqlite:///{BASE_DIR / "app.db"}')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    WTF_CSRF_ENABLED = True
    
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    
    # Cache configuration
    CACHE_TYPE = os.environ.get('CACHE_TYPE', 'SimpleCache')
    CACHE_REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
    CACHE_DEFAULT_TIMEOUT = 300
    CACHE_KEY_PREFIX = 'tjs_'

class DevelopmentConfig(Config):
    DEBUG = True
    LOG_LEVEL = 'DEBUG'
    CACHE_TYPE = 'SimpleCache'

class ProductionConfig(Config):
    DEBUG = False
    LOG_LEVEL = 'WARNING'
    CACHE_TYPE = 'RedisCache'

class TestingConfig(Config):
    TESTING = True
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    CACHE_TYPE = 'SimpleCache'

config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}