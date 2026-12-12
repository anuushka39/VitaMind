# VitaMind 

**An AI-powered nutrition assistant that makes tracking your daily food and nutrition as simple as sending a message.**

>VitaMind is a conversational nutrition assistant built with FastAPI, MySQL, Gemini AI, and Telegram. It helps users track their meals, understand their nutritional intake, maintain a history of their food habits, and receive timely reminders and weekly reports.
>Instead of manually entering every meal into a traditional tracking application, users can interact with VitaMind through Telegram by sending a text message or a photo of their food.

![Python](https://img.shields.io/badge/Python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-async-teal)
![MySQL](https://img.shields.io/badge/MySQL-8.0-orange)
![License](https://img.shields.io/badge/license-MIT-green)

Try it out - https://t.me/vitamind_assistant_bot

---

## 1. Project Overview

Tracking daily nutrition can become difficult when users have to manually enter every meal, calculate calories, and remember their daily health goals.

VitaMind aims to make this process easier through a conversational interface.

Users can send meal information or food images through Telegram. The backend processes the information, uses AI-based meal analysis where applicable, and stores the resulting records in a MySQL database.

The stored information can then be used for nutrition tracking, personalized responses, and weekly reports.

**The main idea is simple: track your nutrition through a conversation instead of filling out forms.**

## 2. Key Features

### Meal Tracking
- Log meals through conversational messages.
- Submit food images through Telegram for AI-based analysis.
- Store meal information and nutritional details in the database.
- Retrieve previously recorded meal information.

### AI-Powered Food Analysis
- Uses Google's Gemini API for AI-based food analysis.
- Processes meal images and generates nutritional information.
- Supports conversational responses based on user interactions.

### Conversation History
- Stores user messages and assistant interactions.
- Maintains conversation history in the database.
- Uses previous interactions as context for conversational responses.

### Weekly Nutrition Reports
- Generates weekly nutrition summaries using recorded meal data.
- Calculates average nutritional intake and compares it with available nutrition targets.
- Evaluates data coverage and identifies potential nutritional gaps.
- Uses AI-generated recommendations when applicable.
- Supports downloading reports in PDF format.

### Automated Reminders
- Supports reminders for meals, water, sleep, exercise, and custom activities.
- Checks pending reminders automatically through APScheduler.
- Sends reminder notifications through Telegram.

### Telegram Integration
- Allows users to interact with VitaMind through a Telegram bot.
- Supports text messages and meal-photo submissions.
- Uses Telegram webhooks to deliver incoming messages to the backend.

### Backend Features
- REST APIs built with FastAPI.
- Asynchronous database operations using SQLAlchemy.
- Request rate limiting.
- CORS configuration.
- Centralized database connection management.
- Background scheduling and resource cleanup.

---

## 3. How VitaMind Works

VitaMind follows a simple flow:

1. A user sends a message or meal photo to the Telegram bot.
2. Telegram forwards the incoming update to the backend through a webhook.
3. FastAPI receives and processes the request.
4. The backend identifies the user and retrieves or creates their account.
5. The relevant service processes the message or image.
6. Gemini is used for AI-based analysis when required.
7. The resulting information is stored in MySQL.
8. VitaMind sends a response back to the user through Telegram.

The backend also runs scheduled tasks independently of incoming messages. These tasks check pending reminders and process scheduled notifications.

### Example: Meal Logging

A user sends a photograph of their lunch.

- Telegram forwards the image to VitaMind.
- The webhook receives the image information.
- The backend passes it to the meal-processing service.
- Gemini analyzes the food and estimates nutritional information.
- The meal record is saved in MySQL.
- The user receives a conversational response.

### Example: Weekly Nutrition Report

- The report service retrieves the user's meal records for the selected week.
- It calculates nutritional totals and averages.
- It compares the results with available nutrition targets.
- It evaluates whether enough data is available for a meaningful assessment.
- Recommendations are generated when applicable.
- The report can be returned as a PDF.

---

## 4. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| FastAPI | Backend framework for APIs |
| MySQL | Stores user information, meals, reminders, and conversation data |
| SQLAlchemy | Database interaction and ORM |
| Gemini API | AI-based food and nutrition analysis |
| Telegram Bot API | User interaction and notifications |
| APScheduler | Runs scheduled background tasks |
| Pydantic | Request validation and data handling |
| ReportLab | PDF report generation |
| Uvicorn | Runs the FastAPI application |
| pytest | Automated testing |

---

## 5. Project Structure

The project follows a modular structure to keep API handling, business logic, database operations, and external integrations separate.

```text
VitaMind/
│
├── app/
│   │
│   ├── main.py
│   │
│   ├── core/
│   │   └── config.py
│   │
│   ├── database/
│   │   └── connection.py
│   │
│   ├── models/
│   │
│   ├── schemas/
│   │
│   ├── repositories/
│   │
│   ├── services/
│   │   ├── weekly_reports.py
│   │   └── weekly_report_pdf.py
│   │
│   ├── routes/
│   │   ├── health.py
│   │   ├── users.py
│   │   ├── meals.py
│   │   ├── messages.py
│   │   ├── reminders.py
│   │   └── telegram.py
│   │
│   ├── jobs/
│   │   ├── reminders.py
│   │   └── weekly_reports.py
│   │
│   ├── integrations/
│   │
│   └── middleware/
│       └── rate_limit.py
│
├── tests/
│
├── requirements.txt
├── .env
├── .gitignore
└── README.md
```

*Note: This is a simplified representation of the project structure discussed. Add or remove files to match the actual repository.*

### What do these folders do?

- **core/** – Contains application configuration and settings.
- **database/** – Manages the database engine and database sessions.
- **models/** – Defines database tables using SQLAlchemy.
- **schemas/** – Defines the structure of API requests and responses.
- **repositories/** – Handles database queries and data access.
- **services/** – Contains the main application logic.
- **routes/** – Defines API endpoints and handles incoming requests.
- **jobs/** – Contains scheduled background tasks.
- **integrations/** – Handles communication with external services.
- **middleware/** – Processes requests before they reach the API endpoints.
- **tests/** – Contains automated tests.

---

## 6. System Architecture

VitaMind uses a modular backend architecture. Each component has a specific responsibility.

```mermaid
flowchart TD
    A[User] --> B[Telegram Bot]
    B --> C[Telegram Webhook]
    C --> D[FastAPI Routes]

    D --> E[Services Layer]

    E --> F[Gemini API]
    E --> G[Repositories]
    G --> H[(MySQL Database)]

    E --> I[Telegram Integration]
    I --> B

    J[APScheduler] --> K[Reminder Jobs]
    K --> H
    K --> I

    L[Weekly Report Service] --> H
    L --> M[Report Assessment]
    M --> N[PDF Generator]
```

### Understanding the architecture

![VitaMind System Architecture](docs/architecture.png)

**1. API Layer**

Receives incoming HTTP requests and directs them to the appropriate service.

**2. Service Layer**

Contains the actual application logic, such as processing meals, managing reminders, and generating reports.

**3. Repository Layer**

Handles database queries so that database operations remain separate from business logic.

**4. Database Layer**

Stores application data using MySQL and SQLAlchemy.

**5. Integration Layer**

Connects VitaMind with external services such as Gemini and Telegram.

**6. Scheduler**

Runs background jobs without requiring a user to send a new message.

---

## 7. Installation and Setup

Follow these steps to run VitaMind locally.

### Prerequisites

Make sure you have:

- Python 3.11
- MySQL Server
- Git
- A Gemini API key
- A Telegram bot token

### Step 1: Clone the repository

```bash
git clone https://github.com/anuushka39/Vitamind.git
cd Vitamind
```

### Step 2: Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\activate
```

On macOS or Linux:

```bash
source .venv/bin/activate
```

### Step 3: Install dependencies

```bash
python -m pip install -r requirements.txt
```

### Step 4: Configure environment variables

Create a `.env` file in the project root and add the configuration required by `app/core/config.py`.

Do not upload this file to GitHub.

### Step 5: Configure MySQL

Create a MySQL database and configure its connection details in the environment.

Make sure the database server is running before starting the application.

### Step 6: Run the application

```bash
uvicorn app.main:app --reload
```

The backend should now be available at:

```text
http://127.0.0.1:8000
```

### Step 7: Open API documentation

FastAPI automatically provides interactive API documentation.

Open:

```text
http://127.0.0.1:8000/docs
```

You can use this page to explore and test the available endpoints.

---

## 8. Environment Variables

VitaMind loads its configuration through the application's settings module.

The following are the main configuration values used by the project. Confirm the exact variable names against the current `app/core/config.py` before creating your `.env` file.

| Variable | Purpose |
|---|---|
| `DB_URL` | Database connection URL |
| `DEBUG` | Enables or disables debug mode |
| `GEMINI_API_KEY` | Authenticates requests to Gemini |
| `TELEGRAM_BOT_TOKEN` | Connects the application to the Telegram bot |

Example format:

```env
DB_URL=your_database_connection_url
DEBUG=True
GEMINI_API_KEY=your_gemini_api_key
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
```

Never commit real API keys, database passwords, or bot tokens to version control.

---

## 9. Database Setup

VitaMind uses MySQL as its primary relational database.

SQLAlchemy is used to communicate with the database through Python models and asynchronous database sessions.

The database stores information needed by the application's different features, including:

- User profiles and platform information.
- Meal records and nutritional information.
- Conversation messages.
- Reminders and their delivery status.
- User preferences and nutrition targets, where configured.

### Database connection

The database engine and session factory are configured in:

```text
app/database/connection.py
```

The application uses an asynchronous SQLAlchemy engine and session factory to manage database operations.

### Database models

Models define the structure of the data stored in MySQL.

For example, the Reminder model stores information such as:

- User ID
- Reminder type
- Reminder message
- Scheduled time
- Active or inactive status
- Last sent time

This allows the application to identify pending reminders and manage their delivery.

*Use the project's actual database initialization or migration process when setting up a fresh database. Do not assume that creating the database alone creates all required tables.*

---

## 10. Running the Application

Start the backend from the project root after activating the virtual environment:

```bash
uvicorn app.main:app --reload
```

To run on a specific port:

```bash
uvicorn app.main:app --reload --port 8000
```

The FastAPI application's lifespan manages scheduler startup and shutdown.

The current reminder scheduler checks for due reminders at one-minute intervals.

When the application shuts down, the scheduler is stopped and the database engine is disposed of.

---

## 11. API Documentation

VitaMind exposes API endpoints for its main application features.

The route modules are organized under:

```text
app/routes/
```

The current application registers these route modules:

| Module | Responsibility |
|---|---|
| `health.py` | Application health checks |
| `users.py` | User-related operations |
| `meals.py` | Meal logging and weekly nutrition reports |
| `messages.py` | Message-related operations |
| `reminders.py` | Reminder management |
| `telegram.py` | Telegram integration |

### Weekly Nutrition Report

The meal routes include endpoints for retrieving weekly nutrition reports and downloading them as PDFs.

The PDF endpoint follows this route pattern:

```http
GET /meals/weekly-report/{user_id}/pdf
```

It accepts a `week_start` query parameter to select the report period.

Example:

```text
/meals/weekly-report/1/pdf?week_start=2026-12-07
```

The actual available endpoints, request parameters, and response formats can be explored through:

```text
http://127.0.0.1:8000/docs
```

This documentation is generated automatically from the FastAPI route definitions.

---

## 12. Telegram Integration

Telegram acts as the conversational interface for VitaMind.

The application receives incoming Telegram updates through a webhook endpoint.

### How the integration works

1. A Telegram bot is created using BotFather.
2. The bot token is configured in the backend environment.
3. A public webhook URL is registered with Telegram.
4. Telegram sends incoming updates to the webhook.
5. The backend processes text messages and photo messages.
6. The application sends responses back through the Telegram Bot API.

### Registering a webhook

After deploying the backend to a publicly accessible HTTPS URL, register the webhook using Telegram's Bot API:

```text
https://api.telegram.org/bot<YOUR_BOT_TOKEN>/setWebhook?url=<YOUR_WEBHOOK_URL>
```

Use the actual webhook route defined in the application.

For local development, a public HTTPS tunnel is needed because Telegram cannot send webhook requests directly to `localhost`.

---

## 13. Background Jobs and Scheduling

VitaMind uses APScheduler to run scheduled tasks in the background.

This means certain operations can happen automatically without waiting for a user request.

### Reminder Processing

The reminder job:

1. Checks the database for active reminders.
2. Identifies reminders that are due.
3. Sends the corresponding notification through Telegram.
4. Updates the reminder's delivery information.

The current scheduler checks for due reminders every minute.

### Weekly Nutrition Reports

The weekly report job is designed to:

1. Identify users who have a Telegram account.
2. Calculate the previous reporting period.
3. Generate each user's nutrition report.
4. Convert the report into a PDF.
5. Send the PDF to the user through Telegram.

The report covers the previous Monday through Saturday when the job runs on Sunday.

### Important deployment consideration

The scheduler currently runs inside the FastAPI application process.

Therefore:

- The application must remain running for scheduled jobs to execute.
- Running multiple application instances can cause the same job to execute more than once.
- A separate scheduler process or distributed locking mechanism may be needed as the application scales.

---

## 14. Deployment

VitaMind's deployment must provide a running FastAPI service, database connectivity, and access to the external APIs it uses.

The deployment environment needs:

1. A Python runtime compatible with the project dependencies.
2. A MySQL database accessible from the application.
3. The required environment variables.
4. A public HTTPS URL for Telegram webhook communication.
5. A persistent running application process for scheduled jobs.

### General deployment steps

1. Push the latest code to the GitHub repository.
2. Create a web service on the chosen hosting platform.
3. Connect the GitHub repository.
4. Configure the Python build and start commands according to the project.
5. Add the required