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

class DevelopmentConfig(Config):
    DEBUG = True
    LOG_LEVEL = 'DEBUG'

class ProductionConfig(Config):
    DEBUG = False
    LOG_LEVEL = 'WARNING'

class TestingConfig(Config):
    TESTING = True
    DEBUG = True

config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}