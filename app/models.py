from datetime import datetime
from . import db
from werkzeug.security import generate_password_hash, check_password_hash


class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    accounts = db.relationship('Account', backref='user', lazy=True)

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


class Account(db.Model):
    __tablename__ = 'accounts'
    id = db.Column(db.Integer, primary_key=True)
    account_no = db.Column(db.String(20), unique=True, nullable=False)
    balance = db.Column(db.Float, nullable=False, default=0.0)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)


class Transaction(db.Model):
    __tablename__ = 'transactions'
    id = db.Column(db.Integer, primary_key=True)
    from_account_id = db.Column(db.Integer, db.ForeignKey('accounts.id'), nullable=True)
    to_account_id = db.Column(db.Integer, db.ForeignKey('accounts.id'), nullable=True)
    amount = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


def seed_demo_data():
    """Seed initial demo users and accounts if database is empty."""
    if User.query.first():
        return

    # Users
    alice = User(username='alice')
    alice.set_password('password123')
    bob = User(username='bob')
    bob.set_password('qbank!2025')
    db.session.add_all([alice, bob])
    db.session.flush()  # get IDs

    # Accounts
    a1 = Account(account_no='A001', balance=1200.0, user_id=alice.id)
    a2 = Account(account_no='A002', balance=450.0, user_id=alice.id)
    b1 = Account(account_no='B001', balance=800.0, user_id=bob.id)
    db.session.add_all([a1, a2, b1])

    db.session.commit()
