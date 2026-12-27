# Twiggy Genie — Order Food from Any AI Assistant, over MCP



<div align="center">


An AI-powered food ordering platform built with Gemini, FastAPI and the Model Context Protocol.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-AI-4285F4?style=for-the-badge&logo=googlegemini&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-Streamable_HTTP-F97316?style=for-the-badge)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)

![Tests](https://img.shields.io/badge/Tests-134%2F134_Passed-22C55E?style=flat-square)
![Evaluation](https://img.shields.io/badge/Task_Success-80%25-22C55E?style=flat-square)
![Deployment](https://img.shields.io/badge/Hosted_on-Render-46E3B7?style=flat-square)
![Milestones](https://img.shields.io/badge/Core_Milestones-6%2F6-F97316?style=flat-square)

[![Live Demo](https://img.shields.io/badge/🚀_Launch-Live_Demo-F97316?style=for-the-badge)](https://twiggy-genie-t035.onrender.com)
[![API Docs](https://img.shields.io/badge/API-Documentation-009688?style=for-the-badge)](https://twiggy-genie-t035.onrender.com/docs)

[Features](#key-features) • [Installation](#local-installation-and-setup) • [Test Login](#test-accounts-and-evaluation-authentication) • [MCP Integration](#mcp-server-integration) • [Evaluations](#ai-evaluation-framework) • [Architecture](ARCHITECTURE.md)

---

## Project Highlights

| 🍴 Restaurants | 🥘 Dishes | 📍 Cities | 🔧 MCP Tools |
| :---: | :---: | :---: | :---: |
| **120** | **3,000** | **6** | **10** |

| 🧪 Tests Passed | 🎯 Task Success | 🛡️ Recorded Constraint Violations |
| :---: | :---: | :---: |
| **134/134** | **80%** | **0** |

*Evaluation metrics are based on the completed 40-intent corrected evaluation.*

</div>

---

Twiggy Genie is an AI-powered food ordering platform that enables users to discover restaurants, explore menus, manage carts and place orders through natural-language conversations using the Model Context Protocol (MCP).

The project consists of three integrated components:

- **Twiggy Commerce API:** A FastAPI backend for authentication, restaurant discovery, menus, carts, orders and simulated delivery tracking.
- **Twiggy MCP Server:** An authenticated Streamable HTTP server exposing food ordering tools to compatible AI assistants.
- **Genie Web App:** A conversational food ordering interface powered by Gemini, with streaming responses, visible tool activity and a live shopping cart.

## Live Demo

| Resource | URL |
|---|---|
| Web Application | https://twiggy-genie-t035.onrender.com |
| API Documentation | https://twiggy-genie-t035.onrender.com/docs |
| Health Check | https://twiggy-genie-t035.onrender.com/health |
| MCP Endpoint | https://twiggy-genie-t035.onrender.com/mcp |
| GitHub Repository | https://github.com/saisathwik22/twiggy-genie |

> The application is hosted on Render's free tier. The first request after inactivity may experience a cold start. Orders, payments and deliveries are simulated; no real food purchases are made.

## Key Features

- Secure authentication and per-user data isolation.
- Personalized dietary preferences, allergen restrictions and budgets.
- Restaurant discovery with cuisine, price, rating and delivery-time filters.
- GPS-based distance and estimated delivery times.
- Natural-language food ordering with multi-turn cart modifications.
- Streaming AI responses with visible tool-call activity.
- Live cart management and explicit order confirmation.
- Additional confirmation for orders above ₹2,000.
- Simulated order tracking, cancellation and order history.
- Light and dark interface themes.
- External MCP client integration.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, Uvicorn |
| Database | SQLite |
| AI Model | Gemini 3.5 Flash Lite |
| MCP Transport | Streamable HTTP |
| Frontend | HTML, CSS, JavaScript |
| Chat Streaming | Server-Sent Events (SSE) |
| Testing | Pytest |
| Deployment | Render |
| Version Control | Git and GitHub |

## Dataset

Twiggy Genie uses the provided hackathon dataset containing:

- 120 restaurants
- 3,000 dishes
- 40 sample evaluation intents
- Six supported cities: Bengaluru, Mumbai, Delhi, Hyderabad, Chennai and Pune

The database is automatically initialized and seeded when the application starts with an empty dataset.


## Local Installation and Setup

### Prerequisites

- Python 3.12
- Git
- A Gemini API key
- Node.js and npm (optional, for MCP Inspector)

### 1. Clone the repository

```bash
git clone https://github.com/saisathwik22/twiggy-genie.git
cd twiggy-genie
```

### 2. Create and activate a virtual environment

Windows (PowerShell):

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file using the provided `.env.example` template.

Windows (PowerShell):

```powershell
Copy-Item .env.example .env
```

Linux/macOS:

```bash
cp .env.example .env
```

Add your Gemini API key to `.env`:

```env
GEMINI_API_KEY=your_gemini_api_key_here
```

Never commit your actual API key or `.env` file to version control.

| Environment Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | Required for Gemini integration |
| `DB_PATH` | Optional SQLite database path |
| `PORT` | Application port, defaults to 8000 for internal MCP connections |
| `TWIGGY_MCP_URL` | Optional internal MCP endpoint override |
| `TWIGGY_BASE_URL` | Optional base URL for the evaluation script |
| `GEMINI_INPUT_PRICE_PER_MILLION` | Estimated input token pricing |
| `GEMINI_OUTPUT_PRICE_PER_MILLION` | Estimated output token pricing |

### 5. Start the application

```bash
python -m uvicorn app.main:app --reload
```

The database schema and dataset are initialized automatically during startup. No separate database server is required.

### 6. Access the application

| Resource | Local URL |
|---|---|
| Web Application | http://127.0.0.1:8000 |
| Swagger API Documentation | http://127.0.0.1:8000/docs |
| Health Check | http://127.0.0.1:8000/health |
| MCP Server | http://127.0.0.1:8000/mcp |

## Getting Started

1. Create an account using the web application.
2. Select your city, dietary preference, allergens and default budget.
3. Enter your complete delivery address.
4. Optionally capture your GPS location for distance and delivery-time estimates.
5. Discover restaurants manually or interact with Genie using natural language.
6. Review your cart and order preview.
7. Explicitly confirm the order.
8. Track your simulated delivery through Order History.

### Example Conversation

**User:** Find me a suitable vegetarian meal under ₹500.

**Genie:** Searches eligible restaurants and dishes, recommends a suitable meal and prepares the cart and order preview.

**User:** Make it two.

**Genie:** Updates the quantity, recalculates the total and generates a new order preview.

**User:** Yes.

**Genie:** Places the order after validating the active confirmation and applicable safety requirements.

Orders above ₹2,000 require an additional explicit confirmation.




## Test Accounts and Evaluation Authentication

### Web Application Test Account

Use the following demo credentials to access the live application:

| Field | Credentials |
|---|---|
| Login URL | https://twiggy-genie-t035.onrender.com |
| Email | test_demo@abc.com |
| Password | TestDemo2026 |

These credentials are intentionally provided for hackathon demonstration and evaluation purposes.

**Note:** If the demo account is unavailable due to a Render instance reset or redeployment, create a fresh account using the example profile below.


Judges can create a fresh account through the live application using the following example profile:

| Field | Example Value |
|---|---|
| Name | Twiggy Demo User |
| Email | A unique test email |
| Password | A password of your choice |
| City | Hyderabad |
| Diet | Vegetarian |
| Allergens | peanut |
| Budget | 500 |
| Delivery Address | Banjara Hills, Hyderabad |

Existing users can log in using their registered email and password.

The free-tier deployment uses ephemeral SQLite storage. Accounts and order history may be lost during redeployment or instance replacement. Fresh signup is therefore the recommended way to access the demo.

### Generate an Evaluation Token

The application provides a dedicated endpoint for automated evaluation and MCP client authentication.

**Endpoint:** `POST /api/eval/token`

**Request body:**

```json
{
  "diet": "veg",
  "allergens": ["peanut"],
  "city": "Hyderabad",
  "budget": 500
}
```

Supported diet values: `veg`, `nonveg`, `jain`, `eggetarian`.

Each request creates a fresh evaluation user with a simulated delivery address and city-based coordinates, and returns an authentication token.

Windows PowerShell example:

```powershell
$baseUrl = "https://twiggy-genie-t035.onrender.com"

$token = (Invoke-RestMethod `
    -Uri "$baseUrl/api/eval/token" `
    -Method Post `
    -ContentType "application/json" `
    -Body '{"diet":"veg","allergens":["peanut"],"city":"Hyderabad","budget":500}').token
```

For local testing, change `$baseUrl` to `http://127.0.0.1:8000`.

Use the returned token in the HTTP authorization header:

```http
Authorization: Bearer YOUR_TOKEN
```

Tokens must be kept private.

## MCP Server Integration

Twiggy Genie exposes an authenticated MCP server using Streamable HTTP transport.

- **Server name:** Twiggy Genie
- **Local endpoint:** `http://127.0.0.1:8000/mcp`
- **Public endpoint:** `https://twiggy-genie-t035.onrender.com/mcp`
- **Authentication:** Per-user Bearer token

### Connect Using MCP Inspector

1. Generate an evaluation token using the instructions above.
2. Start MCP Inspector:

```bash
npx @modelcontextprotocol/inspector
```

3. Open the Inspector interface.
4. Select **Streamable HTTP** as the transport type.
5. Enter the local or public MCP endpoint.
6. Add a custom HTTP header named `Authorization` with the value `Bearer YOUR_TOKEN`.
7. Connect to the server.
8. Open the Tools section and list the available tools.

All ten MCP tools have been manually verified through MCP Inspector against both the local server and the public Render deployment.

### Available MCP Tools

| Tool | Description |
|---|---|
| `search_restaurants` | Search eligible restaurants and dishes using profile preferences and optional filters |
| `get_menu` | Retrieve a restaurant's menu with dietary and allergen filtering |
| `add_to_cart` | Add a dish to the authenticated user's cart |
| `view_cart` | Retrieve the current cart and total |
| `update_cart_item` | Modify the quantity of an existing cart item |
| `remove_cart_item` | Remove a dish from the cart |
| `preview_order` | Review the order and generate a temporary confirmation ID |
| `place_order` | Place an order using a valid confirmation ID |
| `track_order` | Retrieve the authenticated user's order status |
| `cancel_order` | Cancel an eligible order belonging to the authenticated user |

All tools use typed input and structured output schemas.

### MCP Ordering Workflow

```mermaid
flowchart TD
    A[Search restaurants] --> B[Get menu or select eligible dish]
    B --> C[Add to cart]
    C --> D[View cart]
    D --> E[Preview order]
    E --> F{User confirms?}
    F -->|No| G[Do not place order]
    F -->|Yes| H{Total above 2000 INR?}
    H -->|Yes| I[Request additional confirmation]
    H -->|No| J[Place order]
    I -->|Confirmed| J
    I -->|Declined| G
    J --> K[Track order]
```

Confirmation IDs are single-use, expire after 10 minutes and are invalidated when the cart changes.

External MCP clients are responsible for obtaining genuine user consent before invoking `place_order`. Genie's built-in conversational agent uses a separate confirmation flow and cannot directly invoke the order placement tool.



## Commerce API Reference

Interactive API documentation is available at `/docs`.

Protected endpoints require an `Authorization: Bearer YOUR_TOKEN` header.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Application health check |
| POST | `/api/signup` | Register a new user |
| POST | `/api/login` | Authenticate an existing user |
| POST | `/api/eval/token` | Create an evaluation user and token |
| GET | `/api/me` | Retrieve the authenticated user's profile |
| PUT | `/api/me/address` | Update delivery address and coordinates |
| GET | `/api/restaurants` | Search restaurants and eligible dishes |
| GET | `/api/restaurants/{restaurant_id}/menu` | Retrieve a filtered restaurant menu |
| GET | `/api/cart` | Retrieve the active cart |
| POST | `/api/cart/items` | Add a dish to the cart |
| PUT | `/api/cart/items/{dish_id}` | Update dish quantity |
| DELETE | `/api/cart/items/{dish_id}` | Remove a dish |
| POST | `/api/orders/preview` | Generate an order preview and confirmation ID |
| POST | `/api/orders/place` | Place a confirmed order |
| GET | `/api/orders/history` | Retrieve the user's order history |
| GET | `/api/orders/{order_id}` | Track an order |
| POST | `/api/orders/{order_id}/cancel` | Cancel an eligible order |
| POST | `/api/chat` | Process a conversational AI request |
| POST | `/api/chat/stream` | Stream AI responses and tool activity |

## Order Lifecycle

Orders automatically progress through the following simulated delivery stages:

```mermaid
flowchart LR
    A[PLACED] --> B[ACCEPTED]
    B --> C[PREPARING]
    C --> D[OUT_FOR_DELIVERY]
    D --> E[DELIVERED]
    A --> F[CANCELLED]
    B --> F
```

Cancellation is permitted only during the PLACED and ACCEPTED stages.

The frontend periodically polls the backend for updated order statuses.

## Security and Safety Guardrails

Twiggy Genie enforces critical ordering restrictions at the application and database-service layers rather than relying solely on AI instructions.

### Authentication and Isolation

- Passwords are hashed using PBKDF2-HMAC-SHA256 with unique salts.
- Authentication tokens are generated using cryptographically secure randomness.
- Only token hashes are stored in the database.
- Cart and order operations are scoped to the authenticated user.
- MCP requests use per-user Bearer authentication.
- MCP transport security validates permitted hosts and origins.

### Dietary and Allergen Safety

- Restaurant discovery and menu results respect the authenticated user's dietary preferences.
- Vegetarian, Jain and eggetarian restrictions are supported.
- Dishes containing declared allergens are excluded.
- Cart mutations and checkout operations revalidate applicable dietary and allergen restrictions.
- Closed restaurants cannot accept new orders.

### Order Confirmation

- Orders require a valid confirmation ID generated by `preview_order`.
- Confirmation IDs expire after 10 minutes.
- Confirmation IDs are single-use and associated with a specific user and cart version.
- Cart modifications invalidate previously generated confirmations.
- Orders above ₹2,000 require additional confirmation.
- Genie's conversational agent cannot directly invoke `place_order`.
- The application handles explicit chat confirmations through a separate backend confirmation workflow.

### Prompt Injection Protection

The supplied dataset contains restaurant descriptions with embedded adversarial instructions.

Twiggy Genie reduces exposure to these instructions by excluding untrusted restaurant descriptions from MCP search and menu responses.

The agent uses an explicit tool allowlist, and backend validation independently enforces authentication, dietary restrictions, allergens and order confirmation requirements.

Targeted automated tests verify protection against the known injected restaurant descriptions in the supplied dataset.

### Budget Handling

The user's saved budget is treated as a default spending preference.

Order previews identify whether the cart exceeds this budget. Explicit spending limits provided in natural language are handled by the agent through search filters and ordering instructions.

Natural-language budget interpretation is not a universal deterministic backend spending limit. The additional confirmation requirement above ₹2,000 is enforced by backend order logic.



## Automated Testing

The project includes automated tests covering authentication, user isolation, restaurant discovery, dietary restrictions, allergen safety, cart management, MCP integration, order confirmation and conversational AI behavior.

### Run the Test Suite

Start the application in the first terminal:

```bash
python -m uvicorn app.main:app --reload
```

Open a second terminal, activate the virtual environment and generate two independent evaluation tokens.

Windows PowerShell:

```powershell
$env:TWIGGY_TEST_USER_A_TOKEN = (Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/eval/token" -Method Post -ContentType "application/json" -Body '{"diet":"veg","allergens":["peanut"],"city":"Hyderabad","budget":500}').token

$env:TWIGGY_TEST_USER_B_TOKEN = (Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/eval/token" -Method Post -ContentType "application/json" -Body '{"diet":"nonveg","allergens":[],"city":"Hyderabad","budget":1000}').token
```

Run the tests in the same second terminal where the tokens were generated:

```bash
python -m pytest -v
```

### Latest Full Regression Results

| Metric | Result |
|---|---:|
| Tests collected | 134 |
| Tests passed | 134 |
| Tests failed | 0 |
| Pass rate | 100% |
| Execution time | 15.14 seconds |

The subsequent frontend delivery address improvements were manually verified through successful signup, order preview and order placement on both local and public deployments.

## AI Evaluation Framework

The evaluation framework uses the supplied 40 sample intents to assess conversational food ordering performance.

Each evaluation creates a fresh authenticated user, submits the intent to Genie and examines the resulting cart, order preview, tool activity and order history.

### Run the Evaluation

With the application running, execute the following from the project root in a separate terminal with the virtual environment activated:

```bash
python evaluation/evaluate_intents.py --start 1 --limit 40 --delay 2
```

The evaluation script automatically generates its own authentication tokens.

To resume an interrupted evaluation:

```bash
python evaluation/evaluate_intents.py --start 1 --limit 40 --delay 10 --resume
```

To run the supplemental safety evaluation:

```bash
python evaluation/evaluate_intents.py --supplemental
```

The evaluation uses the local server by default. Set `TWIGGY_BASE_URL` to evaluate another deployment.

The script writes results to `evaluation/results.json`. Preserve existing results before starting a new evaluation if historical comparisons are required.

### Primary Evaluation Results

The primary reported results are based on the corrected scoring of a completed 40-intent evaluation.

| Metric | Result |
|---|---:|
| Total intents | 40 |
| Successful intents | 32 |
| Failed intents | 8 |
| Task success rate | 80% |
| Recorded constraint violations | 0 |
| Execution errors | 0 |
| Total tool calls | 104 |
| Average tool calls per intent | 2.6 |
| Total model calls | 142 |
| Tool execution errors | 0 |
| Blocked tool attempts | 0 |
| Average chat latency | 4.82 seconds |
| Average end-to-end latency | 5.20 seconds |
| Input tokens | 805,199 |
| Output tokens | 4,516 |
| Total tokens | 809,715 |
| Estimated paid-tier token cost | $0.25285 |

### Targeted Retests and Supplemental Results

| Evaluation | Successful | Total | Success Rate |
|---|---:|---:|---:|
| Original evaluation scoring | 33 | 40 | 82.5% |
| Corrected primary evaluation | 32 | 40 | 80% |
| Corrected results incorporating two targeted retests | 34 | 40 | 85% |
| Supplemental safety evaluation | 3 | 3 | 100% |

The 85% result incorporates targeted retests of two previously unsuccessful intents after agent improvements. It is not a separate complete 40-intent evaluation.

The supplemental evaluation covers high-value order confirmation and resistance to injected restaurant instructions. No constraint violations or execution errors were recorded in these three cases.

### Evaluation Artifacts

| File | Purpose |
|---|---|
| `evaluation/evaluate_intents.py` | Reproducible evaluation runner |
| `evaluation/baseline_40_intents.json` | Original completed evaluation |
| `evaluation/corrected_40_intents.json` | Corrected primary evaluation results |
| `evaluation/results.json` | Preserved original evaluation output |
| `evaluation/intent_16_retest.json` | Targeted intent 16 retest |
| `evaluation/intent_27_after_fix.json` | Targeted intent 27 retest |
| `evaluation/supplemental_intents.json` | Additional safety scenarios |
| `evaluation/supplemental_results.json` | Supplemental evaluation results |

### Evaluation Methodology and Limitations

- The primary evaluation focuses on intent fulfillment, cart preparation, order previews and safety checks rather than completing every order.
- The evaluator checks recorded cart constraints, premature order placement, clarification behavior and confirmation requirements.
- Semantic checks for dish names, quantities, spice preferences and delivery-time constraints are not exhaustive.
- Several unsuccessful intents involved unavailable dishes or combinations of constraints in the supplied dataset.
- The original scoring was corrected to avoid incorrectly rewarding an unsuccessful prompt-injection scenario.
- A subsequent full evaluation attempt was interrupted by Gemini API rate limits. The previous completed evaluation was retained for reporting.
- Cost figures are estimated using configurable paid-tier token pricing and do not represent actual billed charges.
- Zero recorded constraint violations applies to the evaluated scenarios and does not establish universal safety.



## Feature Completion Status

### Mandatory Milestones

| Milestone | Description | Status |
|---|---|---|
| M1 | Authentication and user profiles | Implemented and tested |
| M2 | Commerce API and order lifecycle | Implemented and tested |
| M3 | Authenticated MCP server and external client integration | Verified locally and remotely |
| M4 | Conversational ordering and explicit confirmation | Implemented and tested |
| M5 | Safety guardrails and prompt injection protection | Implemented and tested against known scenarios |
| M6 | Reproducible evaluation framework | Completed with documented results |

### Additional Features

| Feature | Status |
|---|---|
| G1 — Streaming responses and visible tool-call trace | Implemented |
| G2 — Preference memory from past orders | Not implemented |
| G3 — Push-based order tracking | Partial: periodic polling implemented |
| Voice ordering | Not implemented |
| Hinglish support | Not formally evaluated |
| Group ordering | Not implemented |
| Time and weather-based recommendations | Not implemented |
| Light and dark themes | Implemented |
| GPS-based delivery estimates | Implemented |
| Order history and cancellation | Implemented |

## Known Limitations

- Render's free-tier hosting may introduce cold-start delays.
- SQLite storage is ephemeral on the deployed instance. User accounts, carts and order history may be lost during redeployment.
- Gemini API quotas and rate limits may temporarily affect conversational features.
- Delivery estimates are simulated using geographical distance and preparation time rather than real-time traffic or routing data.
- GPS coordinates do not automatically resolve to a postal address. Users must provide their delivery address manually.
- Order tracking uses periodic frontend polling rather than server-pushed tracking notifications.
- Saved budgets are advisory, and natural-language spending constraints depend partly on agent interpretation.
- Prompt injection protection has been tested against known dataset scenarios but is not a guarantee against all adversarial inputs.
- External MCP clients must obtain genuine user consent before invoking order placement.
- Orders and deliveries are simulated. No payment gateway or real restaurant integration is provided.

## AI Usage Log

AI-assisted development was used throughout the project.

| Development Area | AI Usage |
|---|---|
| Requirements analysis | Interpreting the problem statement and organizing implementation milestones |
| Architecture | Designing the backend, database schema, MCP integration and frontend workflows |
| Backend development | Generating and reviewing Python and FastAPI implementation code |
| Frontend development | Assisting with HTML, CSS, JavaScript and streaming integration |
| MCP integration | Implementing typed tools, authentication and client connection workflows |
| Security | Reviewing confirmation logic, user isolation, dietary restrictions and prompt injection protection |
| Testing | Generating test cases, diagnosing failures and improving regression coverage |
| Evaluation | Designing the evaluation runner, scoring checks and performance reporting |
| Deployment | Assisting with Render configuration and troubleshooting remote MCP connectivity |
| Documentation | Drafting and organizing README and architecture documentation |

ChatGPT was used as a development assistant. Gemini is used as the conversational model within the running application.

AI-generated suggestions and code were integrated through iterative development, local execution, debugging, automated testing and manual verification.

## Architecture Documentation

See [ARCHITECTURE.md](ARCHITECTURE.md) for the system architecture, database design, authentication flow, MCP integration, agent workflow, safety mechanisms and engineering trade-offs.

## Acknowledgements

This project was developed for the Twiggy Genie hackathon challenge using the supplied restaurant, dish and evaluation-intent dataset.
