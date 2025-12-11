
import jwt
import secrets
import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from flask import current_app, request
from models.models import db, User, Session, AuditLog


class AuthService:
    """Service class for authentication operations"""
    
    @staticmethod
    def register_user(email, password, full_name=None, role='marketer'):
        """
        Register a new user with email and password
        
        Args:
            email (str): User email
            password (str): User password
            full_name (str): Optional full name
            role (str): User role (admin, marketer, analyst)
            
        Returns:
            tuple: (user_dict, error_message)
        """
        # Validate email
        email = email.lower().strip()
        if not email or '@' not in email:
            return None, "Invalid email address"
        
        # Check if user already exists
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            return None, "Email already registered"
        
        # Validate password
        is_valid, message = AuthService._validate_password(password)
        if not is_valid:
            return None, message
        
        # Create user
        user = User(
            email=email,
            full_name=full_name,
            role=role,
            email_verified=False
        )
        user.set_password(password)
        
        try:
            db.session.add(user)
            db.session.commit()
            
            # Log registration
            AuditLog.log_event(
                event_type='register',
                user_id=user.id,
                ip_address=request.remote_addr if request else None,
                user_agent=request.headers.get('User-Agent') if request else None
            )
            
            return user.to_dict(), None
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Registration error: {str(e)}")
            return None, "Registration failed. Please try again."
    
    @staticmethod
    def login_user(email, password, remember_me=False):
        """
        Authenticate user with email and password
        
        Args:
            email (str): User email
            password (str): User password
            remember_me (bool): Extend session duration
            
        Returns:
            tuple: (token, user_dict, error_message)
        """
        email = email.lower().strip()
        
        # Find user
        user = User.query.filter_by(email=email).first()
        
        if not user or not user.check_password(password):
            # Log failed login
            AuditLog.log_event(
                event_type='failed_login',
                user_id=user.id if user else None,
                ip_address=request.remote_addr if request else None,
                user_agent=request.headers.get('User-Agent') if request else None,
                event_data={'email': email}
            )
            return None, None, "Invalid email or password"
        
        # Update last sign in
        user.update_last_sign_in()
        
        # Create session and generate JWT
        token = AuthService._create_session(user, remember_me=remember_me)
        
        # Log successful login
        AuditLog.log_event(
            event_type='login',
            user_id=user.id,
            ip_address=request.remote_addr if request else None,
            user_agent=request.headers.get('User-Agent') if request else None,
            event_data={'remember_me': remember_me}
        )
        
        return token, user.to_dict(), None
    
    @staticmethod
    def logout_user(token):
        """
        Logout user by invalidating session
        
        Args:
            token (str): JWT token
            
        Returns:
            bool: Success status
        """
        try:
            # Decode token to get session
            payload = jwt.decode(
                token,
                current_app.config['JWT_SECRET_KEY'],
                algorithms=[current_app.config['JWT_ALGORITHM']]
            )
            
            session_id = payload.get('session_id')
            user_id = payload.get('user_id')
            
            # Convert string IDs to UUIDs
            try:
                session_id = uuid.UUID(session_id) if isinstance(session_id, str) else session_id
                user_id = uuid.UUID(user_id) if isinstance(user_id, str) else user_id
            except (ValueError, AttributeError, TypeError):
                return False
            
            # Delete session
            session = Session.query.filter_by(id=session_id).first()
            if session:
                db.session.delete(session)
                db.session.commit()
                
                # Log logout
                AuditLog.log_event(
                    event_type='logout',
                    user_id=user_id,
                    ip_address=request.remote_addr if request else None,
                    user_agent=request.headers.get('User-Agent') if request else None
                )
            
            return True
        except Exception as e:
            current_app.logger.error(f"Logout error: {str(e)}")
            return False
    
    @staticmethod
    def logout_all_sessions(user_id):
        """
        Logout user from all devices
        
        Args:
            user_id (str): User ID
            
        Returns:
            int: Number of sessions deleted
        """
        try:
            # Convert string ID to UUID if needed
            try:
                user_id = uuid.UUID(user_id) if isinstance(user_id, str) else user_id
            except (ValueError, AttributeError, TypeError):
                return 0
            
            sessions = Session.query.filter_by(user_id=user_id).all()
            count = len(sessions)
            
            for session in sessions:
                db.session.delete(session)
            
            db.session.commit()
            
            # Log logout all
            AuditLog.log_event(
                event_type='logout_all',
                user_id=user_id,
                ip_address=request.remote_addr if request else None,
                user_agent=request.headers.get('User-Agent') if request else None,
                event_data={'sessions_count': count}
            )
            
            return count
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Logout all error: {str(e)}")
            return 0
    
    @staticmethod
    def validate_token(token):
        """
        Validate JWT token and return user
        
        Args:
            token (str): JWT token
            
        Returns:
            tuple: (user_dict, session_dict, error_message)
        """
        try:
            # Decode token
            payload = jwt.decode(
                token,
                current_app.config['JWT_SECRET_KEY'],
                algorithms=[current_app.config['JWT_ALGORITHM']]
            )
            
            user_id = payload.get('user_id')
            session_id = payload.get('session_id')
            
            # Convert string IDs to UUIDs
            try:
                user_id = uuid.UUID(user_id) if isinstance(user_id, str) else user_id
                session_id = uuid.UUID(session_id) if isinstance(session_id, str) else session_id
            except (ValueError, AttributeError, TypeError) as e:
                current_app.logger.error(f"Invalid UUID format: {str(e)}")
                return None, None, "Invalid token format"
            
            # Check if session exists and is valid
            session = Session.query.filter_by(id=session_id).first()
            if not session or session.is_expired():
                return None, None, "Session expired"
            
            # Get user
            user = User.query.get(user_id)
            if not user:
                return None, None, "User not found"
            
            # Update last activity
            session.last_activity_at = datetime.now(timezone.utc)
            db.session.commit()
            
            return user.to_dict(), session.to_dict(), None
            
        except jwt.ExpiredSignatureError:
            return None, None, "Token expired"
        except jwt.InvalidTokenError:
            return None, None, "Invalid token"
        except Exception as e:
            current_app.logger.error(f"Token validation error: {str(e)}")
            return None, None, "Token validation failed"
    
    @staticmethod
    def get_user_sessions(user_id):
        """Get all active sessions for a user"""
        try:
            user_id = uuid.UUID(user_id) if isinstance(user_id, str) else user_id
        except (ValueError, AttributeError, TypeError):
            return []
        
        sessions = Session.query.filter_by(user_id=user_id).filter(
            Session.expires_at > datetime.now(timezone.utc)
        ).all()
        return [s.to_dict() for s in sessions]
    
    @staticmethod
    def revoke_session(user_id, session_id):
        """Revoke a specific session"""
        try:
            user_id = uuid.UUID(user_id) if isinstance(user_id, str) else user_id
            session_id = uuid.UUID(session_id) if isinstance(session_id, str) else session_id
        except (ValueError, AttributeError, TypeError):
            return False
        
        session = Session.query.filter_by(id=session_id, user_id=user_id).first()
        if session:
            db.session.delete(session)
            db.session.commit()
            return True
        return False
    
    # ========================================================================
    # PRIVATE HELPER METHODS
    # ========================================================================
    
    @staticmethod
    def _create_session(user, remember_me=False):
        """Create session and generate JWT token"""
        # Determine expiry
        if remember_me:
            expires_at = datetime.now(timezone.utc) + current_app.config['JWT_REFRESH_TOKEN_EXPIRES']
        else:
            expires_at = datetime.now(timezone.utc) + current_app.config['JWT_ACCESS_TOKEN_EXPIRES']
        
        # Generate session token
        session_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(session_token.encode()).hexdigest()
        
        # Create session record
        session = Session(
            user_id=user.id,
            token_hash=token_hash,
            device_info=AuthService._get_device_info(),
            ip_address=request.remote_addr if request else None,
            user_agent=request.headers.get('User-Agent') if request else None,
            remember_me=remember_me,
            expires_at=expires_at
        )
        
        db.session.add(session)
        db.session.commit()
        
        # Generate JWT
        jwt_token = AuthService._generate_jwt(user.id, session.id, expires_at)
        
        return jwt_token
    
    @staticmethod
    def _generate_jwt(user_id, session_id, expires_at=None):
        """Generate JWT token"""
        if expires_at is None:
            expires_at = datetime.now(timezone.utc) + current_app.config['JWT_ACCESS_TOKEN_EXPIRES']
        
        payload = {
            'user_id': str(user_id),
            'session_id': str(session_id),
            'exp': expires_at,
            'iat': datetime.now(timezone.utc)
        }
        
        token = jwt.encode(
            payload,
            current_app.config['JWT_SECRET_KEY'],
            algorithm=current_app.config['JWT_ALGORITHM']
        )
        
        return token
    
    @staticmethod
    def _validate_password(password):
        """Validate password strength"""
        if len(password) < current_app.config['MIN_PASSWORD_LENGTH']:
            return False, f"Password must be at least {current_app.config['MIN_PASSWORD_LENGTH']} characters"
        
        if len(password) > current_app.config['MAX_PASSWORD_LENGTH']:
            return False, f"Password must be less than {current_app.config['MAX_PASSWORD_LENGTH']} characters"
        
        if current_app.config['PASSWORD_REQUIRE_UPPERCASE'] and not any(c.isupper() for c in password):
            return False, "Password must contain at least one uppercase letter"
        
        if current_app.config['PASSWORD_REQUIRE_LOWERCASE'] and not any(c.islower() for c in password):
            return False, "Password must contain at least one lowercase letter"
        
        if current_app.config['PASSWORD_REQUIRE_DIGIT'] and not any(c.isdigit() for c in password):
            return False, "Password must contain at least one digit"
        
        if current_app.config['PASSWORD_REQUIRE_SPECIAL']:
            special_chars = "!@#$%^&*()_+-=[]{}|;:,.<>?"
            if not any(c in special_chars for c in password):
                return False, "Password must contain at least one special character"
        
        return True, None
    
    @staticmethod
    def _get_device_info():
        """Extract device information from request"""
        if not request:
            return {'platform': 'unknown'}
            
        user_agent = request.headers.get('User-Agent', '')
        
        device_info = {
            'user_agent': user_agent,
            'platform': 'unknown'
        }
        
        if 'Mobile' in user_agent or 'Android' in user_agent:
            device_info['platform'] = 'mobile'
        elif 'iPad' in user_agent or 'Tablet' in user_agent:
            device_info['platform'] = 'tablet'
        else:
            device_info['platform'] = 'desktop'
        
        return device_info