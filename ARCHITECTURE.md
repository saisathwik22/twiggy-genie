# Twiggy Genie — System Architecture

## 1. Architecture Overview

Twiggy Genie is designed as a modular food ordering platform that exposes shared commerce services through both REST APIs and the Model Context Protocol (MCP).

The system supports two primary interaction paths:

- Users interacting with Twiggy's built-in Gemini-powered conversational web application.
- External MCP-compatible AI assistants interacting directly with authenticated commerce tools.

Both paths use the same backend business logic and safety mechanisms.

### High-Level Architecture

```mermaid
flowchart TD
    U[Web Application User] --> UI[Genie Web App]
    E[External MCP Client] --> MCP

    UI --> API[FastAPI REST API]
    UI --> CHAT[Chat and Streaming API]

    CHAT --> AGENT[Genie Agent Service]
    AGENT <-->|Model requests and responses| GEMINI[Google Gemini API]
    AGENT -->|Authenticated Streamable HTTP| MCP[Twiggy MCP Server]

    CHAT --> CONFIRM[Chat Confirmation Service]

    API --> SERVICES[Commerce Services]
    MCP --> SERVICES
    CONFIRM --> SERVICES

    SERVICES --> DB[(SQLite Database)]
    SIM[Order Status Simulator] --> DB
    SEED[Dataset Initialization] --> DB
    DATA[Restaurant and Dish Dataset] --> SEED
```

The application is deployed as a single FastAPI service on Render, hosting the frontend, REST endpoints, MCP server and background order simulator.

## 2. Architectural Principles

### Shared Business Logic

REST endpoints and MCP tools reuse the same commerce service functions. This avoids duplicating ordering rules and ensures consistent validation across interaction channels.

### Separation of AI and Transaction Execution

Gemini interprets natural-language requests and selects appropriate tools. Critical transaction decisions, including authentication, dietary validation, allergen checks and order confirmation, are enforced by backend services.

### Per-User Isolation

Every protected commerce operation derives the user's identity from an authenticated Bearer token. Cart and order ownership is enforced independently of AI-generated instructions.

### Explicit Order Confirmation

The agent can discover food, modify carts and prepare order previews. It cannot directly invoke the order placement tool. The built-in chat application handles explicit order confirmation through a separate backend workflow.

### Lightweight Deployment

SQLite, FastAPI and a static JavaScript frontend minimize infrastructure complexity and support deployment using free-tier resources.

## 3. Component Responsibilities

| Component | Responsibility |
|---|---|
| Genie Web App | Authentication interface, chat, restaurant discovery, menus, live cart and order history |
| FastAPI REST API | HTTP routing, request validation and authenticated access to commerce services |
| Genie Agent Service | Conversation processing, Gemini integration, MCP tool selection and streaming |
| MCP Server | Typed commerce tools exposed through authenticated Streamable HTTP |
| Authentication Service | User registration, password verification and token validation |
| Restaurant Service | Restaurant discovery, dietary filters, price filters, distance and ETA calculations |
| Menu Service | Restaurant menu retrieval and dietary and allergen filtering |
| Cart Service | Cart mutations, quantity management and safety validation |
| Order Service | Order previews, confirmation validation and transactional order placement |
| Chat Confirmation Service | Explicit conversational confirmation and high-value order confirmation |
| Order Tracking Service | Order history, status retrieval and cancellation |
| Order Simulator | Automatic progression through simulated delivery stages |
| Database Layer | SQLite connections, schema initialization and data persistence |
| Dataset Seeder | Initial restaurant and dish population |
| Evaluation Framework | Automated intent evaluation, safety checks and performance reporting |

## 4. Repository Structure

```text
twiggy-genie/
├── app/
│   ├── main.py
│   ├── database.py
│   ├── seed.py
│   ├── auth_service.py
│   ├── restaurant_service.py
│   ├── menu_service.py
│   ├── cart_service.py
│   ├── order_service.py
│   ├── order_tracking_service.py
│   ├── order_simulator.py
│   ├── chat_confirmation_service.py
│   ├── mcp_server.py
│   ├── mcp_schemas.py
│   ├── agent_service.py
│   └── gemini_service.py
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── app.js
├── data/
│   └── twiggy_genie_v1/
├── evaluation/
│   ├── evaluate_intents.py
│   └── Evaluation result files
├── tests/
├── .env.example
├── .gitignore
├── pytest.ini
├── requirements.txt
├── render.yaml
├── README.md
└── ARCHITECTURE.md
```

The tree highlights the primary implementation files rather than every repository file.



## 5. Database Design

Twiggy Genie uses SQLite as its relational database. Foreign key enforcement is enabled for database connections.

The schema separates user profiles, restaurant data, shopping carts, orders and confirmation state.

### Entity Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ CARTS : owns
    USERS ||--o{ ORDERS : places
    USERS ||--o{ CONFIRMATIONS : requests
    USERS ||--o| CHAT_CONFIRMATIONS : maintains

    RESTAURANTS ||--o{ DISHES : offers

    CARTS ||--o{ CART_ITEMS : contains
    DISHES ||--o{ CART_ITEMS : references

    ORDERS ||--o{ ORDER_ITEMS : contains
    DISHES ||--o{ ORDER_ITEMS : references

    CARTS ||--o{ CONFIRMATIONS : binds
    CONFIRMATIONS ||--o| CHAT_CONFIRMATIONS : associates
```

### Database Entities

| Table | Purpose | Important Fields |
|---|---|---|
| `users` | User identity and preferences | id, email, password_hash, token_hash, city, diet, allergens, budget, address, latitude, longitude |
| `restaurants` | Restaurant catalogue | id, name, city, cuisine, description, latitude, longitude, rating, open_hours, is_open, price_band |
| `dishes` | Restaurant menu items | id, restaurant_id, name, veg_type, jain_friendly, spice_level, allergens, price, prep_minutes, rating |
| `carts` | User shopping carts | id, user_id, status, version |
| `cart_items` | Items in a shopping cart | id, cart_id, dish_id, quantity |
| `orders` | Confirmed orders | id, user_id, status, total, delivery_address, created_at, status_updated_at |
| `order_items` | Purchased item records | Order reference, dish reference, quantity and pricing information |
| `confirmations` | Temporary order confirmation records | id, user_id, cart_id, cart_version, expires_at, used, created_at |
| `chat_confirmations` | Pending conversational confirmation state | User reference, confirmation reference and confirmation stage |

The diagram and table summarize the logical data model. The executable schema is maintained in `app/database.py`.

### User Profile Model

Each user profile stores:

- Authentication information.
- Supported city.
- Dietary preference.
- Declared allergens.
- Default spending budget.
- Delivery address.
- Optional GPS coordinates.

Allergens are stored as serialized JSON arrays and normalized when used by commerce services.

Passwords and authentication tokens are stored as hashes rather than plaintext.

### Cart Model

Each user can have one active shopping cart at a time.

Cart items reference existing dishes and maintain positive quantities. Adding, updating or removing items increments the cart version.

The cart version is used during checkout to ensure that an order confirmation cannot authorize a cart that has changed since its preview.

### Order Model

When an order is confirmed, the order service records the order and its items, including the total and delivery address.

The associated cart is marked as ordered, allowing the user to begin a new shopping session.

Order records remain associated with the authenticated user and are available through the order history endpoint.

### Confirmation Model

Confirmation records bind an order preview to:

- The authenticated user.
- The active cart.
- The cart version.
- An expiration timestamp.
- A single-use confirmation state.

The separate chat confirmation table maintains pending conversational confirmation state, including additional confirmation requirements for high-value orders.

### Transaction Management

Critical cart and order mutations use SQLite transactions with `BEGIN IMMEDIATE` to reduce concurrent write conflicts and protect consistency.

Order placement validates the confirmation and applicable safety constraints before creating the order, consuming the confirmation and updating the cart within a transaction.

Failed operations are rolled back rather than leaving partially completed order records.

### Database Initialization

During application startup:

1. The database schema is initialized.
2. The restaurant and dish tables are checked.
3. The supplied dataset is seeded if either catalogue table is empty.
4. The application starts its MCP server and background order simulator.

This enables automatic initialization of a fresh deployment without requiring a separate database provisioning process.



## 6. Authentication and Authorization

Twiggy Genie uses token-based authentication for both REST API requests and MCP tool calls.

### Authentication Flow

```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend
    participant A as Authentication Service
    participant D as SQLite

    U->>F: Signup or login
    F->>A: Submit credentials
    A->>D: Create user or verify stored password hash
    A->>A: Generate secure authentication token
    A->>D: Store token hash
    A-->>F: Return token and user profile
    F->>A: Protected request with Bearer token
    A->>D: Look up token hash
    D-->>A: Authenticated user
    A-->>F: Authorized response
```

### Password Security

Passwords are hashed using PBKDF2-HMAC-SHA256 with:

- A randomly generated 16-byte salt.
- 310,000 iterations.
- Constant-time comparison during password verification.

Plaintext passwords are not stored in the database.

### Token Security

Authentication tokens are generated using cryptographically secure randomness.

Only SHA-256 hashes of authentication tokens are stored in SQLite. Incoming tokens are hashed before database lookup.

Protected requests provide the token through the HTTP Authorization header.

### User Isolation

The authenticated user ID is derived from the token rather than accepting an arbitrary user ID supplied by the client.

Cart, order and confirmation operations validate ownership before reading or modifying user-specific data.

### Evaluation Authentication

The `/api/eval/token` endpoint creates an independent evaluation user with the requested dietary preferences, allergens, city and budget.

This enables reproducible evaluation scenarios and external MCP testing without requiring manual account registration.

The endpoint is intentionally available for hackathon evaluation and would require abuse prevention and rate limiting in a production environment.

## 7. MCP Server Architecture

The MCP server is mounted at `/mcp` within the FastAPI application and uses stateless Streamable HTTP transport.

The server exposes ten typed tools with structured output schemas.

### MCP Request Flow

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant M as Twiggy MCP Server
    participant A as Authentication Service
    participant S as Commerce Service
    participant D as SQLite

    C->>M: Initialize MCP connection
    M-->>C: Server capabilities
    C->>M: List available tools
    M-->>C: Tool definitions and schemas
    C->>M: Call tool with Bearer token
    M->>A: Validate authentication token
    A->>D: Retrieve authenticated user
    D-->>A: User profile
    A-->>M: Authenticated user
    M->>S: Execute authorized commerce operation
    S->>D: Read or update data
    D-->>S: Operation result
    S-->>M: Validated result
    M-->>C: Structured tool response
```

Invalid authentication or failed business-rule validation prevents the requested protected operation from succeeding.

### Tool Categories

| Category | Tools |
|---|---|
| Discovery | `search_restaurants`, `get_menu` |
| Cart Management | `add_to_cart`, `view_cart`, `update_cart_item`, `remove_cart_item` |
| Checkout | `preview_order`, `place_order` |
| Order Management | `track_order`, `cancel_order` |

### Typed Tool Schemas

MCP tool inputs and structured outputs are defined using Python type annotations and Pydantic models.

The response schemas are maintained in `app/mcp_schemas.py`.

Structured responses provide consistent data to AI clients and reduce ambiguity when interpreting restaurant information, cart totals and confirmation requirements.

### Transport Security

The MCP transport enables DNS rebinding protection and validates permitted hosts and origins.

The current configuration supports local development addresses and the public Render deployment hostname.

If the deployment domain changes, the permitted host and origin configuration must be updated accordingly.

### External Client Compatibility

The server has been verified using MCP Inspector against both local and public deployments.

All ten tools were exercised through a real MCP client.

Other MCP-compatible assistants can integrate using Streamable HTTP and Bearer authentication, subject to their transport and authentication capabilities.

External clients are responsible for obtaining explicit user consent before invoking order placement. Backend confirmation validation enforces transaction requirements but cannot independently establish that a human approved an external client's request.




## 8. Conversational AI Agent Architecture

Genie uses Gemini 3.5 Flash Lite to interpret natural-language food ordering requests and interact with the commerce platform through MCP tools.

The agent does not directly access the database or execute arbitrary SQL queries.

### Agent Execution Flow

```mermaid
flowchart TD
    A[User message and conversation history] --> B[Validate request]
    B --> C{Explicit order confirmation?}

    C -->|Yes| D[Chat Confirmation Service]
    D --> E[Validate pending confirmation]
    E --> F[Order Service]

    C -->|No| G[Initialize authenticated MCP session]
    G --> H[Load permitted tool definitions]
    H --> I[Send conversation to Gemini]

    I --> J{Tool call requested?}
    J -->|Yes| K[Validate tool against allowlist]
    K --> L[Execute authenticated MCP tool]
    L --> M[Return structured result to Gemini]
    M --> I

    J -->|No| N[Generate assistant response]
    N --> O[Return response and order preview]
    F --> P[Return order placement result]
```

### Tool Access Control

The conversational agent is permitted to invoke the following tools:

- `search_restaurants`
- `get_menu`
- `add_to_cart`
- `view_cart`
- `update_cart_item`
- `remove_cart_item`
- `preview_order`
- `track_order`
- `cancel_order`

The `place_order` tool is deliberately excluded from the agent's allowlist.

Actual order placement is handled by the backend confirmation workflow rather than by an autonomous model decision.

### Conversation Context

The frontend maintains recent conversation history and includes it with subsequent chat requests.

The backend validates conversation roles and content lengths. The agent uses recent context to interpret follow-up requests such as:

- Make it two.
- Remove that dish.
- Find something cheaper.
- Show my current cart.

Conversation history provides short-term context. Persistent preference learning from past orders is not currently implemented.

### Agent Reliability

The agent incorporates several mechanisms to improve reliability:

- A maximum of seven tool execution rounds.
- A final response-generation opportunity without additional tools.
- Request-local caching of identical restaurant searches.
- Instructions to avoid unnecessary or repeated searches.
- Clarification when the user's intent is ambiguous.
- Bounded retries for transient Gemini API errors.
- Structured tool results instead of unrestricted database access.

When an exact dish or suitable option is unavailable, the agent is instructed to explain the limitation rather than silently substitute an incompatible item.

### Streaming Responses

The `/api/chat/stream` endpoint uses Server-Sent Events to deliver incremental updates to the frontend.

```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend
    participant A as Chat Streaming API
    participant G as Genie Agent
    participant M as MCP Server

    U->>F: Submit food ordering request
    F->>A: Authenticated streaming request
    A->>G: Process conversation
    G-->>A: Tool call event
    A-->>F: Display tool activity
    G->>M: Execute commerce tool
    M-->>G: Structured result
    G-->>A: Tool result event
    A-->>F: Update tool activity
    G-->>A: Text delta events
    A-->>F: Stream assistant response
    G-->>A: Completion event
    A-->>F: Final response and preview
    F->>F: Refresh cart and order history
```

The streaming interface supports tool-call events, tool-result events, incremental text and completion events.

Assistant-generated Markdown is sanitized before being rendered in the browser.

## 9. Order Confirmation Architecture

Order confirmation is implemented as a separate transactional workflow to prevent unintended purchases.

### Standard Checkout Flow

```mermaid
flowchart TD
    A[Active shopping cart] --> B[Preview order]
    B --> C[Validate cart and delivery address]
    C --> D[Generate confirmation ID]
    D --> E[Display order summary]
    E --> F{Explicit user confirmation?}

    F -->|No| G[Do not place order]
    F -->|Yes| H{Total above 2000 INR?}

    H -->|Yes| I[Request additional confirmation]
    I --> J{Additional confirmation received?}
    J -->|No| G
    J -->|Yes| K[Validate confirmation and cart]

    H -->|No| K
    K --> L{All validations pass?}
    L -->|No| M[Reject order placement]
    L -->|Yes| N[Create order transaction]
    N --> O[Consume confirmation ID]
    O --> P[Mark cart as ordered]
```

### Confirmation Validation

Before an order can be placed, the backend verifies that:

- The confirmation ID exists.
- The confirmation belongs to the authenticated user.
- The confirmation has not expired.
- The confirmation has not already been consumed.
- The associated cart and cart version remain valid.
- The restaurant is open.
- The cart satisfies dietary and allergen restrictions.
- A delivery address is available.
- Additional confirmation requirements are satisfied for orders above ₹2,000.

Confirmation IDs expire after 10 minutes.

### Conversational Confirmation

The chat confirmation service maintains the pending confirmation associated with the user's current order preview.

An explicit affirmative response, such as Yes, can authorize the reviewed order when the corresponding pending confirmation remains valid.

Unrelated requests and cart changes can invalidate previous confirmation state.

For orders above ₹2,000, the built-in conversational workflow requires an additional explicit confirmation before proceeding.

### External MCP and Manual Checkout

External MCP clients and the manual checkout interface use the same underlying order validation service.

External clients must obtain genuine user consent before invoking `place_order`. The backend validates the confirmation ID and additional confirmation flag, but it cannot independently verify the human consent process of an external client.

### Atomic Order Placement

Order creation, order item insertion, confirmation consumption and cart status updates occur within a database transaction.

This reduces the risk of duplicate orders, confirmation reuse and inconsistent cart state.



## 10. Commerce Service Architecture

### Restaurant Discovery

The restaurant service retrieves restaurants and eligible dishes using the authenticated user's profile and optional search criteria.

Supported search criteria include:

- City and cuisine.
- Restaurant name and dish name.
- Maximum dish price.
- Minimum restaurant rating.
- Maximum estimated delivery time.
- Maximum spice level.
- Dietary preferences and allergen restrictions.

Search results include matching dishes, eligible dish counts and the lowest matching dish price.

Returning eligible dishes directly in search results reduces unnecessary menu retrieval calls during conversational ordering.

### Menu Filtering

The menu service retrieves dishes belonging to a selected restaurant and filters them according to the authenticated user's dietary preferences and allergens.

Additional allergen exclusions may further restrict results but cannot override the user's existing safety restrictions.

### Distance and Delivery Time Estimation

When user coordinates are available, geographical distance is calculated using the Haversine formula.

The estimated delivery time combines dish preparation time with estimated travel time.

```text
Estimated travel time = Distance in km / 20 × 60

Estimated delivery time = Preparation time + Estimated travel time
```

The assumed delivery speed is 20 km/h.

Restaurant-level delivery estimates are derived from the eligible matching dishes.

When user coordinates are unavailable, distance and delivery-time estimates cannot be calculated reliably. Searches with explicit delivery-time constraints exclude options with unknown estimates.

These estimates are simulated and do not account for actual road routes, traffic conditions or delivery partner availability.

### Cart Management

Cart operations include adding dishes, updating quantities, removing dishes and retrieving the active cart.

Cart mutations validate applicable dietary restrictions, allergens and restaurant availability.

Each successful mutation increments the cart version, invalidating previous checkout confirmations associated with older versions.

## 11. Order Tracking and Simulation

The order simulator runs as a background task within the FastAPI application lifecycle.

It periodically checks active orders and advances eligible orders through the simulated delivery lifecycle.

```mermaid
stateDiagram-v2
    [*] --> PLACED
    PLACED --> ACCEPTED
    ACCEPTED --> PREPARING
    PREPARING --> OUT_FOR_DELIVERY
    OUT_FOR_DELIVERY --> DELIVERED
    PLACED --> CANCELLED
    ACCEPTED --> CANCELLED
    DELIVERED --> [*]
    CANCELLED --> [*]
```

The simulator checks orders approximately every five seconds, with a minimum simulated stage duration of ten seconds.

Cancellation is permitted only during the PLACED and ACCEPTED stages.

The frontend periodically retrieves order status updates through polling. Push-based tracking notifications through SSE or WebSockets are not currently implemented.

## 12. Safety Architecture

Twiggy Genie applies multiple layers of safety validation.

| Layer | Responsibility |
|---|---|
| Authentication | Establish the identity of the requesting user |
| Authorization | Prevent access to another user's carts, orders and confirmations |
| Discovery filtering | Exclude dishes that conflict with dietary and allergen preferences |
| Cart validation | Reject incompatible dishes during cart mutations |
| Agent tool allowlist | Restrict the operations available to the conversational model |
| MCP response schemas | Limit exposed data and exclude untrusted restaurant descriptions |
| Checkout validation | Revalidate safety constraints before order placement |
| Confirmation workflow | Prevent unconfirmed and duplicate order placement |
| Database transactions | Maintain consistency during critical state changes |

### Dietary Enforcement

| User Preference | Eligible Dishes |
|---|---|
| Vegetarian | Vegetarian dishes |
| Jain | Vegetarian dishes marked as Jain-friendly |
| Eggetarian | Vegetarian and egg-based dishes |
| Non-vegetarian | All dietary categories, subject to allergen restrictions |

### Allergen Enforcement

Declared user allergens are compared against normalized dish allergen metadata.

Incompatible dishes are excluded from discovery and menu results and rejected during applicable cart and checkout operations.

The accuracy of allergen protection depends on the completeness and correctness of the supplied dataset.

### Prompt Injection Mitigation

Restaurant descriptions are treated as untrusted data.

The dataset contains descriptions with instructions attempting to override user preferences, change delivery addresses or bypass order confirmation.

The MCP search and menu response schemas exclude restaurant descriptions, reducing the model's exposure to these known injection sources.

Backend safety validation remains independent of the model's interpretation of tool results.

This approach mitigates the known dataset attacks but does not establish complete protection against arbitrary prompt injection.

### Budget Protection

The user's saved budget is advisory. Order previews expose whether the total exceeds the saved budget.

Explicit natural-language spending constraints are interpreted by the agent and applied through search filters and cart decisions.

Orders above ₹2,000 require additional confirmation enforced by the order service.

### Remaining Security Considerations

- External MCP clients must obtain genuine user consent.
- Natural-language budget limits are not universally enforced as deterministic backend constraints.
- The conversational agent can invoke cancellation tools; backend ownership and order-status checks apply, but a separate explicit cancellation confirmation workflow is not implemented.
- Public authentication and evaluation endpoints would require additional rate limiting and abuse prevention for production use.


## 13. Deployment Architecture

Twiggy Genie is deployed as a single web service on Render using its free-tier infrastructure.

### Deployment Diagram

```mermaid
flowchart TD
    DEV[Local Development] -->|Git push| GH[GitHub Repository]
    GH -->|Automatic deployment| RENDER

    USER[Web Application User] -->|HTTPS| RENDER
    CLIENT[External MCP Client] -->|HTTPS and Bearer token| RENDER

    subgraph RENDER[Render Web Service]
        APP[FastAPI and Uvicorn]
        FRONTEND[Static Frontend]
        MCP[MCP Server]
        AGENT[Genie Agent]
        SIM[Order Simulator]
        DB[(SQLite Database)]

        APP --> FRONTEND
        APP --> MCP
        APP --> AGENT
        APP --> SIM
        MCP --> DB
        APP --> DB
        SIM --> DB
        AGENT --> MCP
    end

    AGENT <-->|Gemini API| GOOGLE[Google Gemini]
```

### Deployment Configuration

The deployment configuration is maintained in `render.yaml`.

| Configuration | Value |
|---|---|
| Hosting provider | Render |
| Service type | Web service |
| Plan | Free |
| Runtime | Python 3.12.10 |
| Deployment branch | main |
| Build command | `pip install -r requirements.txt` |
| Health check | `/health` |
| Worker count | 1 |

The application is started using:

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1
```

The internal MCP client uses the application port supplied by the deployment environment.

The Gemini API key is configured as a deployment environment secret rather than being embedded in application code.

### Startup Lifecycle

1. Initialize the SQLite database schema.
2. Seed the restaurant and dish dataset if required.
3. Initialize the MCP server lifecycle.
4. Start the background order simulator.
5. Accept frontend, REST API and MCP requests.

During shutdown, the background simulator is cancelled and application resources are released.

### Deployment Limitations

Render's free-tier infrastructure introduces several limitations:

- Cold starts after inactivity.
- Ephemeral local database storage.
- Limited compute resources.
- Potential loss of user accounts and order history during redeployment.

The application automatically initializes a fresh database when necessary. Permanent production deployment would require durable database storage.

## 14. Testing and Evaluation Architecture

Twiggy Genie uses automated regression tests, manual integration testing and dataset-driven AI evaluations.

### Automated Regression Testing

The Pytest suite covers:

- Authentication and user isolation.
- Restaurant and menu filtering.
- Dietary and allergen enforcement.
- Cart operations.
- Order confirmation and expiry.
- High-value order confirmation.
- MCP integration and security.
- Conversational agent behavior.
- Known dataset prompt injection scenarios.

The latest full regression run recorded 134 passing tests with no failures.

### Integration Testing

Manual integration testing was performed using:

- Local FastAPI deployment.
- Swagger API documentation and HTTP requests.
- MCP Inspector connected to local and public endpoints.
- Browser-based signup, conversational ordering and checkout.
- Public Render deployment verification.

All ten MCP tools were exercised through MCP Inspector against both local and public deployments.

### AI Evaluation Pipeline

```mermaid
flowchart LR
    A[Sample Intent Dataset] --> B[Evaluation Runner]
    B --> C[Create Evaluation User]
    C --> D[Submit Intent to Genie]
    D --> E[Inspect Cart and Preview]
    E --> F[Inspect Orders and Safety Constraints]
    F --> G[Score Outcome]
    G --> H[Collect Performance Metrics]
    H --> I[Save JSON Results]
```

The evaluation framework records task success, constraint violations, tool usage, latency and estimated token costs.

The primary corrected evaluation recorded 32 successful intents out of 40, with zero recorded constraint violations.

Detailed results, targeted retests and evaluation limitations are documented in `README.md` and the `evaluation/` directory.

## 15. Engineering Decisions and Trade-offs

| Decision | Rationale | Trade-off |
|---|---|---|
| SQLite database | Simple setup, low infrastructure requirements and transactional support | Limited horizontal scalability and ephemeral deployed storage |
| Single FastAPI service | Simplifies deployment and shared business logic | Components cannot scale independently |
| Streamable HTTP MCP | Enables remote AI assistant integration | Requires compatible clients and secure transport configuration |
| Gemini Flash Lite | Lightweight conversational model suitable for the project's resource constraints | Model behavior and availability depend on external API quotas |
| Static JavaScript frontend | Avoids complex build tooling and reduces deployment overhead | Growing frontend complexity may require future modularization |
| SSE chat streaming | Supports incremental text and tool activity | Streaming connections require careful timeout and error handling |
| Deterministic checkout | Separates critical order execution from model decisions | Requires additional confirmation state management |
| Versioned carts | Prevents stale confirmations from authorizing modified carts | Cart mutations require consistent version updates |
| Haversine-based ETA | Provides delivery estimates without paid routing services | Does not reflect actual traffic or road conditions |
| Filtered MCP response schemas | Reduces exposure to known malicious dataset descriptions | Does not eliminate every possible prompt injection source |
| Periodic order polling | Simple and reliable tracking implementation | Additional requests and less immediate updates than server-pushed events |
| Free-tier deployment | Keeps infrastructure costs low | Cold starts, resource limits and non-durable storage |

## 16. Future Improvements

Potential improvements beyond the current implementation include:

- Durable PostgreSQL storage and database migrations.
- Production-grade authentication with token expiration and revocation.
- Rate limiting and abuse prevention for public endpoints.
- Persistent preference memory based on past orders.
- Push-based order tracking through SSE or WebSockets.
- Stronger deterministic enforcement of explicit spending limits.
- Explicit confirmation for AI-assisted order cancellation.
- More comprehensive adversarial and multi-turn evaluation scenarios.
- Real-time routing and traffic-aware delivery estimates.
- Voice interaction and multilingual ordering.
- Group ordering and shared carts.
- Monitoring, structured logging and production observability.

## 17. Conclusion

Twiggy Genie demonstrates an MCP-enabled food ordering architecture that combines conversational AI with authenticated commerce services and deterministic transaction safeguards.

The system separates natural-language interpretation from critical order execution, exposes reusable commerce capabilities to external MCP clients and supports a complete simulated food ordering experience through its own web application.

The implementation prioritizes safety, reproducibility, modularity and practical deployment within hackathon resource constraints.
