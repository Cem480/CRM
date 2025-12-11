

from datetime import datetime, timedelta, timezone
from sqlalchemy.dialects.postgresql import UUID, INET, JSONB
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import uuid
import enum

db = SQLAlchemy()


# ============================================================================
# ENUMS
# ============================================================================
class CampaignStatus(enum.Enum):
    DRAFT = 'draft'
    SCHEDULED = 'scheduled'
    ACTIVE = 'active'
    PAUSED = 'paused'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'


class CampaignType(enum.Enum):
    EMAIL = 'email'
    SMS = 'sms'
    SOCIAL = 'social'
    PUSH = 'push'


class ContactStatus(enum.Enum):
    ACTIVE = 'active'
    INACTIVE = 'inactive'
    UNSUBSCRIBED = 'unsubscribed'
    BOUNCED = 'bounced'


# ============================================================================
# USER & AUTHENTICATION MODELS
# ============================================================================
class User(db.Model):
    """User model - Stores core user information"""
    __tablename__ = 'users'
    
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=True)
    full_name = db.Column(db.String(255))
    avatar_url = db.Column(db.Text)
    email_verified = db.Column(db.Boolean, default=False)
    role = db.Column(db.String(50), default='marketer')  # admin, marketer, analyst
    
    # Timestamps
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    last_sign_in_at = db.Column(db.DateTime(timezone=True))
    
    # Relationships
    sessions = db.relationship('Session', back_populates='user', cascade='all, delete-orphan')
    campaigns = db.relationship('Campaign', back_populates='created_by_user', cascade='all, delete-orphan')
    segments = db.relationship('Segment', back_populates='created_by_user', cascade='all, delete-orphan')
    
    def set_password(self, password):
        """Hash and set password"""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """Verify password"""
        if not self.password_hash:
            return False
        return check_password_hash(self.password_hash, password)
    
    def update_last_sign_in(self):
        """Update last sign in timestamp"""
        self.last_sign_in_at = datetime.now(timezone.utc)
        db.session.commit()
    
    def to_dict(self, include_sensitive=False):
        """Convert user to dictionary"""
        data = {
            'id': str(self.id),
            'email': self.email,
            'full_name': self.full_name,
            'avatar_url': self.avatar_url,
            'email_verified': self.email_verified,
            'role': self.role,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_sign_in_at': self.last_sign_in_at.isoformat() if self.last_sign_in_at else None
        }
        return data
    
    def __repr__(self):
        return f'<User {self.email}>'


class Session(db.Model):
    """Session model - Stores active user sessions"""
    __tablename__ = 'sessions'
    
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    token_hash = db.Column(db.String(255), unique=True, nullable=False, index=True)
    
    device_info = db.Column(JSONB)
    ip_address = db.Column(INET)
    user_agent = db.Column(db.Text)
    remember_me = db.Column(db.Boolean, default=False)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    last_activity_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    
    user = db.relationship('User', back_populates='sessions')
    
    def is_expired(self):
        """Check if session is expired"""
        return self.expires_at < datetime.now(timezone.utc)
    
    def to_dict(self):
        """Convert session to dictionary"""
        return {
            'id': str(self.id),
            'device_info': self.device_info,
            'ip_address': str(self.ip_address) if self.ip_address else None,
            'remember_me': self.remember_me,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_activity_at': self.last_activity_at.isoformat() if self.last_activity_at else None,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None
        }


class AuditLog(db.Model):
    """Audit Log model - Tracks security and marketing events"""
    __tablename__ = 'audit_log'
    
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    event_type = db.Column(db.String(100), nullable=False, index=True)
    ip_address = db.Column(INET)
    user_agent = db.Column(db.Text)
    event_data = db.Column(JSONB)  # Renamed from 'metadata' (reserved by SQLAlchemy)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)
    
    @staticmethod
    def log_event(event_type, user_id=None, ip_address=None, user_agent=None, event_data=None):
        """Create audit log entry"""
        log = AuditLog(
            event_type=event_type,
            user_id=user_id,
            ip_address=ip_address,
            user_agent=user_agent,
            event_data=event_data
        )
        db.session.add(log)
        db.session.commit()
        return log


# ============================================================================
# MARKETING AUTOMATION MODELS
# ============================================================================
class Contact(db.Model):
    """Contact model - Stores customer/lead information"""
    __tablename__ = 'contacts'
    
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    first_name = db.Column(db.String(100))
    last_name = db.Column(db.String(100))
    phone = db.Column(db.String(20))
    company = db.Column(db.String(255))
    job_title = db.Column(db.String(255))
    
    # Status
    status = db.Column(db.Enum(ContactStatus), default=ContactStatus.ACTIVE)
    
    # Demographics for Segmentation
    country = db.Column(db.String(100))
    city = db.Column(db.String(100))
    age_group = db.Column(db.String(20))  # '18-24', '25-34', etc.
    
    # Behavior Data
    lead_score = db.Column(db.Integer, default=0)
    total_purchases = db.Column(db.Numeric(10, 2), default=0)
    last_purchase_date = db.Column(db.DateTime(timezone=True))
    website_visits = db.Column(db.Integer, default=0)
    email_opens = db.Column(db.Integer, default=0)
    email_clicks = db.Column(db.Integer, default=0)
    
    # Custom attributes
    custom_fields = db.Column(JSONB, default={})
    tags = db.Column(JSONB, default=[])
    
    # Timestamps
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    segment_memberships = db.relationship('SegmentMembership', back_populates='contact', cascade='all, delete-orphan')
    campaign_sends = db.relationship('CampaignSend', back_populates='contact', cascade='all, delete-orphan')
    
    @property
    def full_name(self):
        """Get full name"""
        parts = [self.first_name, self.last_name]
        return ' '.join(filter(None, parts)) or self.email
    
    def to_dict(self):
        """Convert contact to dictionary"""
        return {
            'id': str(self.id),
            'email': self.email,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'full_name': self.full_name,
            'phone': self.phone,
            'company': self.company,
            'job_title': self.job_title,
            'status': self.status.value if self.status else None,
            'country': self.country,
            'city': self.city,
            'lead_score': self.lead_score,
            'total_purchases': float(self.total_purchases) if self.total_purchases else 0,
            'email_opens': self.email_opens,
            'email_clicks': self.email_clicks,
            'tags': self.tags,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
    
    def __repr__(self):
        return f'<Contact {self.email}>'


class Segment(db.Model):
    """Segment model - Groups contacts based on criteria"""
    __tablename__ = 'segments'
    
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    
    # Dynamic vs Static segment
    is_dynamic = db.Column(db.Boolean, default=True)
    
    # Filter criteria for dynamic segments (JSON)
    criteria = db.Column(JSONB, default={})
    # Example: {"country": "USA", "lead_score_min": 50, "tags": ["premium"]}
    
    # Stats
    contact_count = db.Column(db.Integer, default=0)
    
    # Ownership
    created_by = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='SET NULL'))
    
    # Timestamps
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    created_by_user = db.relationship('User', back_populates='segments')
    memberships = db.relationship('SegmentMembership', back_populates='segment', cascade='all, delete-orphan')
    campaigns = db.relationship('Campaign', back_populates='target_segment')
    
    def update_contact_count(self):
        """Update the contact count for this segment"""
        self.contact_count = SegmentMembership.query.filter_by(segment_id=self.id).count()
        db.session.commit()
    
    def to_dict(self):
        """Convert segment to dictionary"""
        return {
            'id': str(self.id),
            'name': self.name,
            'description': self.description,
            'is_dynamic': self.is_dynamic,
            'criteria': self.criteria,
            'contact_count': self.contact_count,
            'created_by': str(self.created_by) if self.created_by else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
    
    def __repr__(self):
        return f'<Segment {self.name}>'


class SegmentMembership(db.Model):
    """Segment Membership - Links contacts to segments"""
    __tablename__ = 'segment_memberships'
    
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    segment_id = db.Column(UUID(as_uuid=True), db.ForeignKey('segments.id', ondelete='CASCADE'), nullable=False)
    contact_id = db.Column(UUID(as_uuid=True), db.ForeignKey('contacts.id', ondelete='CASCADE'), nullable=False)
    added_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    
    # Relationships
    segment = db.relationship('Segment', back_populates='memberships')
    contact = db.relationship('Contact', back_populates='segment_memberships')
    
    __table_args__ = (
        db.UniqueConstraint('segment_id', 'contact_id', name='uq_segment_contact'),
    )


class Campaign(db.Model):
    """Campaign model - Marketing campaigns"""
    __tablename__ = 'campaigns'
    
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    
    # Campaign Type and Status
    campaign_type = db.Column(db.Enum(CampaignType), default=CampaignType.EMAIL)
    status = db.Column(db.Enum(CampaignStatus), default=CampaignStatus.DRAFT)
    
    # Target Segment
    segment_id = db.Column(UUID(as_uuid=True), db.ForeignKey('segments.id', ondelete='SET NULL'))
    
    # Email Content
    subject = db.Column(db.String(255))
    content_html = db.Column(db.Text)
    content_text = db.Column(db.Text)
    from_name = db.Column(db.String(255))
    from_email = db.Column(db.String(255))
    
    # Scheduling
    scheduled_at = db.Column(db.DateTime(timezone=True))
    started_at = db.Column(db.DateTime(timezone=True))
    completed_at = db.Column(db.DateTime(timezone=True))
    
    # Budget
    budget = db.Column(db.Numeric(10, 2), default=0)
    spent = db.Column(db.Numeric(10, 2), default=0)
    
    # Metrics
    total_sent = db.Column(db.Integer, default=0)
    total_delivered = db.Column(db.Integer, default=0)
    total_opens = db.Column(db.Integer, default=0)
    total_clicks = db.Column(db.Integer, default=0)
    total_conversions = db.Column(db.Integer, default=0)
    total_unsubscribes = db.Column(db.Integer, default=0)
    total_bounces = db.Column(db.Integer, default=0)
    revenue_generated = db.Column(db.Numeric(10, 2), default=0)
    
    # Ownership
    created_by = db.Column(UUID(as_uuid=True), db.ForeignKey('users.id', ondelete='SET NULL'))
    
    # Timestamps
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    created_by_user = db.relationship('User', back_populates='campaigns')
    target_segment = db.relationship('Segment', back_populates='campaigns')
    sends = db.relationship('CampaignSend', back_populates='campaign', cascade='all, delete-orphan')
    
    @property
    def open_rate(self):
        """Calculate open rate percentage"""
        if self.total_delivered == 0:
            return 0
        return round((self.total_opens / self.total_delivered) * 100, 2)
    
    @property
    def click_rate(self):
        """Calculate click rate percentage"""
        if self.total_delivered == 0:
            return 0
        return round((self.total_clicks / self.total_delivered) * 100, 2)
    
    @property
    def conversion_rate(self):
        """Calculate conversion rate percentage"""
        if self.total_clicks == 0:
            return 0
        return round((self.total_conversions / self.total_clicks) * 100, 2)
    
    @property
    def roi(self):
        """Calculate Return on Investment"""
        if float(self.spent or 0) == 0:
            return 0
        return round(((float(self.revenue_generated or 0) - float(self.spent or 0)) / float(self.spent)) * 100, 2)
    
    def to_dict(self):
        """Convert campaign to dictionary"""
        return {
            'id': str(self.id),
            'name': self.name,
            'description': self.description,
            'campaign_type': self.campaign_type.value if self.campaign_type else None,
            'status': self.status.value if self.status else None,
            'segment_id': str(self.segment_id) if self.segment_id else None,
            'segment_name': self.target_segment.name if self.target_segment else None,
            'subject': self.subject,
            'from_name': self.from_name,
            'from_email': self.from_email,
            'scheduled_at': self.scheduled_at.isoformat() if self.scheduled_at else None,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'budget': float(self.budget) if self.budget else 0,
            'spent': float(self.spent) if self.spent else 0,
            'total_sent': self.total_sent,
            'total_delivered': self.total_delivered,
            'total_opens': self.total_opens,
            'total_clicks': self.total_clicks,
            'total_conversions': self.total_conversions,
            'total_unsubscribes': self.total_unsubscribes,
            'revenue_generated': float(self.revenue_generated) if self.revenue_generated else 0,
            'open_rate': self.open_rate,
            'click_rate': self.click_rate,
            'conversion_rate': self.conversion_rate,
            'roi': self.roi,
            'created_by': str(self.created_by) if self.created_by else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
    
    def __repr__(self):
        return f'<Campaign {self.name}>'


class CampaignSend(db.Model):
    """Campaign Send - Individual email sends tracking"""
    __tablename__ = 'campaign_sends'
    
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    campaign_id = db.Column(UUID(as_uuid=True), db.ForeignKey('campaigns.id', ondelete='CASCADE'), nullable=False)
    contact_id = db.Column(UUID(as_uuid=True), db.ForeignKey('contacts.id', ondelete='CASCADE'), nullable=False)
    
    # Status
    sent_at = db.Column(db.DateTime(timezone=True))
    delivered_at = db.Column(db.DateTime(timezone=True))
    opened_at = db.Column(db.DateTime(timezone=True))
    clicked_at = db.Column(db.DateTime(timezone=True))
    converted_at = db.Column(db.DateTime(timezone=True))
    bounced_at = db.Column(db.DateTime(timezone=True))
    unsubscribed_at = db.Column(db.DateTime(timezone=True))
    
    # Tracking
    open_count = db.Column(db.Integer, default=0)
    click_count = db.Column(db.Integer, default=0)
    
    # Error tracking
    error_message = db.Column(db.Text)
    
    # Relationships
    campaign = db.relationship('Campaign', back_populates='sends')
    contact = db.relationship('Contact', back_populates='campaign_sends')
    
    __table_args__ = (
        db.UniqueConstraint('campaign_id', 'contact_id', name='uq_campaign_contact'),
    )
    
    def to_dict(self):
        """Convert to dictionary"""
        return {
            'id': str(self.id),
            'campaign_id': str(self.campaign_id),
            'contact_id': str(self.contact_id),
            'contact_email': self.contact.email if self.contact else None,
            'sent_at': self.sent_at.isoformat() if self.sent_at else None,
            'delivered_at': self.delivered_at.isoformat() if self.delivered_at else None,
            'opened_at': self.opened_at.isoformat() if self.opened_at else None,
            'clicked_at': self.clicked_at.isoformat() if self.clicked_at else None,
            'converted_at': self.converted_at.isoformat() if self.converted_at else None,
            'open_count': self.open_count,
            'click_count': self.click_count
        }


class MarketingAnalytics(db.Model):
    """Marketing Analytics - Daily aggregated metrics"""
    __tablename__ = 'marketing_analytics'
    
    id = db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    date = db.Column(db.Date, nullable=False, index=True)
    
    # Overall metrics
    total_contacts = db.Column(db.Integer, default=0)
    new_contacts = db.Column(db.Integer, default=0)
    active_campaigns = db.Column(db.Integer, default=0)
    
    # Email metrics
    emails_sent = db.Column(db.Integer, default=0)
    emails_delivered = db.Column(db.Integer, default=0)
    emails_opened = db.Column(db.Integer, default=0)
    emails_clicked = db.Column(db.Integer, default=0)
    
    # Revenue metrics
    total_revenue = db.Column(db.Numeric(10, 2), default=0)
    marketing_spend = db.Column(db.Numeric(10, 2), default=0)
    conversions = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    
    __table_args__ = (
        db.UniqueConstraint('date', name='uq_analytics_date'),
    )
    
    @property
    def email_open_rate(self):
        if self.emails_delivered == 0:
            return 0
        return round((self.emails_opened / self.emails_delivered) * 100, 2)
    
    @property
    def email_click_rate(self):
        if self.emails_delivered == 0:
            return 0
        return round((self.emails_clicked / self.emails_delivered) * 100, 2)
    
    @property
    def roi(self):
        if float(self.marketing_spend or 0) == 0:
            return 0
        return round(((float(self.total_revenue or 0) - float(self.marketing_spend or 0)) / float(self.marketing_spend)) * 100, 2)
    
    def to_dict(self):
        return {
            'date': self.date.isoformat() if self.date else None,
            'total_contacts': self.total_contacts,
            'new_contacts': self.new_contacts,
            'active_campaigns': self.active_campaigns,
            'emails_sent': self.emails_sent,
            'emails_delivered': self.emails_delivered,
            'emails_opened': self.emails_opened,
            'emails_clicked': self.emails_clicked,
            'email_open_rate': self.email_open_rate,
            'email_click_rate': self.email_click_rate,
            'total_revenue': float(self.total_revenue) if self.total_revenue else 0,
            'marketing_spend': float(self.marketing_spend) if self.marketing_spend else 0,
            'conversions': self.conversions,
            'roi': self.roi
        }