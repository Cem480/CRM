### Prerequisites

- Python 3.9+
- PostgreSQL 13+
- pip

### 1. Clone and Setup Environment


# Create virtual environment (optional but recommended)
python -m venv venv

# Activate virtual environment
# On Windows PowerShell:
.\venv\Scripts\Activate.ps1
# On Windows CMD:
venv\Scripts\activate.bat
# On Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Database

Create a PostgreSQL database:

```sql
CREATE DATABASE nexus_crm;
```

Update `.env` file (create from `.env.example`):

```env
FLASK_ENV=development
SECRET_KEY=your-secret-key-here
JWT_SECRET_KEY=your-jwt-secret-here
DATABASE_URL=postgresql://username:password@localhost:5432/nexus_crm
```

### 3. Initialize Database

```bash
python init_db.py
```

This creates all tables and adds sample data.

### 4. Run the Application

```bash
python app.py
```

Visit: http://localhost:5000

## 🔐 Default Login Credentials

| Role | Email | Password |
|------|-------|----------|
| Admin | admin@nexuscrm.com | Admin123! |
| Marketer | marketer@nexuscrm.com | Marketer123! |

## 📊 API Endpoints

### Authentication
- `POST /api/auth/register` - Register new user
- `POST /api/auth/login` - Login user
- `POST /api/auth/logout` - Logout user

### Contacts
- `GET /api/contacts` - List contacts
- `POST /api/contacts` - Create contact
- `PUT /api/contacts/<id>` - Update contact
- `DELETE /api/contacts/<id>` - Delete contact

### Segments
- `GET /api/segments` - List segments
- `POST /api/segments` - Create segment
- `GET /api/segments/<id>` - Get segment
- `PUT /api/segments/<id>` - Update segment
- `DELETE /api/segments/<id>` - Delete segment

### Campaigns
- `GET /api/campaigns` - List campaigns
- `POST /api/campaigns` - Create campaign
- `GET /api/campaigns/<id>` - Get campaign
- `PUT /api/campaigns/<id>` - Update campaign
- `DELETE /api/campaigns/<id>` - Delete campaign
- `POST /api/campaigns/<id>/start` - Start campaign
- `POST /api/campaigns/<id>/pause` - Pause campaign
- `POST /api/campaigns/<id>/complete` - Complete campaign

### Analytics
- `GET /api/analytics/overview` - Get overview stats
- `GET /api/analytics/engagement` - Get engagement metrics
- `GET /api/analytics/top-campaigns` - Get top campaigns

