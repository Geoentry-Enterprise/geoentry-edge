"""Configuration settings for GeoEntry Edge API."""

import os

class Config:
    """Base configuration class."""
    
    # Supabase configuration
    # La URL del proyecto no es secreta; la key SIEMPRE debe venir del entorno
    SUPABASE_URL = os.environ.get('SUPABASE_URL', 'https://qhpjsmbgnumbehhxwdrj.supabase.co')
    SUPABASE_KEY = os.environ.get('SUPABASE_KEY')
    
    # Flask configuration
    DEBUG = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    HOST = os.environ.get('HOST', '0.0.0.0')
    PORT = int(os.environ.get('PORT', 5000))
    
    
class DevelopmentConfig(Config):
    """Development configuration."""
    DEBUG = True

class ProductionConfig(Config):
    """Production configuration."""
    DEBUG = False

def get_config():
    """Get configuration based on environment."""
    env = os.environ.get('FLASK_ENV', 'development')
    if env == 'production':
        return ProductionConfig()
    return DevelopmentConfig()
