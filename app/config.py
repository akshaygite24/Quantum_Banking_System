import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key')
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL',
        'sqlite:///' + os.path.join(os.path.dirname(os.path.dirname(__file__)), 'bank.db')
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    # Security policy for BB84/OTP enforcement on API operations
    # Values: 'audit' (log only), 'strict' (block on failure), 'retry_strict' (retry then block)
    SECURITY_POLICY = os.environ.get('SECURITY_POLICY', 'audit')
    # Number of additional attempts for 'retry_strict' (total attempts = 1 + QKD_RETRY_ATTEMPTS)
    QKD_RETRY_ATTEMPTS = int(os.environ.get('QKD_RETRY_ATTEMPTS', '2'))
