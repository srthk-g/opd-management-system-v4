# OPD Management System v4

A comprehensive hospital management system built with Flask.

## Features
- Patient registration and management
- Doctor appointment booking
- Admin dashboard with bill management
- Email reminders for appointments
- QR code generation for patients
- Inventory management
- Bed allocation system

## Setup

1. Clone the repository
2. Install dependencies: `pip install -r requirements.txt`
3. Set up the database: `python init_db.py`
4. Configure email (see Email Setup below)
5. Run the application: `python app.py`

## Email Setup

Email reminders require SMTP configuration. The system supports Gmail, Outlook, and Yahoo.

### Option 1: Using .env file (Recommended)

1. Edit the `.env` file in the project root:
   ```
   MAIL_USERNAME=your-email@gmail.com
   MAIL_PASSWORD=your-email-password
   ```

2. For Gmail: Use an App Password (not your regular password)
   - Enable 2FA on your Google account
   - Go to Google Account → Security → App passwords
   - Generate a password for "Mail"
   - Use this 16-character password as MAIL_PASSWORD

3. For Outlook/Yahoo: Use your regular password

### Option 2: Environment Variables

Set environment variables before running:
```bash
export MAIL_USERNAME="your-email@gmail.com"
export MAIL_PASSWORD="your-app-password"
python app.py
```

### Option 3: Using the shell script

Run the provided script:
```bash
chmod +x run_with_email.sh
# Edit run_with_email.sh with your credentials
./run_with_email.sh
```

### Testing Email

Run the test script to verify email works:
```bash
python test_email.py
```

## Database

The system uses SQLite. Run `python init_db.py` to set up the database with sample data.

## Default Login Credentials

- **Admin**: username: `admin`, password: `Admin@123`
- **Doctor**: doctor_id: `DOC001`, password: `Doctor@123`
- **Patient**: phone: `9876543210`, password: `Patient@123`
- **Inventory Manager**: username: `inventory`, password: `Inventory@123`

## Usage

1. Start the server: `python app.py`
2. Open http://localhost:5000
3. Login with appropriate credentials
4. Access dashboards and manage appointments

## Email Reminders

Once email is configured:
1. Admin logs in
2. Goes to Admin → Appointments
3. Clicks "Send Reminder" next to any appointment
4. Patient receives email reminder

## Technologies Used

- Flask 3.0.3
- SQLite
- Flask-Mail
- QR Code generation
- HTML/CSS/JavaScript